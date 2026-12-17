import asyncio
import json
import subprocess
import unittest
from array import array
from datetime import datetime, timedelta
from pathlib import Path
from types import SimpleNamespace as Dados
from unittest.mock import AsyncMock, Mock, patch

import discord
import imageio_ffmpeg
from discord.http import handle_message_parameters
from PIL import Image

import cartoes
import dados
import hoodybot
import moderacao
import musica
import playlists
import relogio
from paineis import AMARELO, AZUL, VERDE, VERMELHO
from audio import Audio, ErroMusica, Faixa, buscar, consulta, dados_spotify, do_anexo, link_spotify


def interacao(guild, usuario):
    canal = Dados(permissions_for=Mock(return_value=discord.Permissions(attach_files=True)))
    canal.send = AsyncMock(return_value=Dados(channel=canal, edit=AsyncMock(), jump_url="https://discord.com/"))
    return Dados(
        guild=guild, user=usuario,
        channel_id=123, client=Dados(application_id=1000, guilds=[guild], latency=0.042,
                                     user=Dados(display_avatar=Dados(url="https://cdn.discordapp.com/avatar.png"))),
        response=Dados(send_message=AsyncMock(), defer=AsyncMock(), edit_message=AsyncMock(), is_done=lambda: False),
        edit_original_response=AsyncMock(), followup=Dados(send=AsyncMock()),
        channel=canal,
        app_permissions=discord.Permissions(send_messages=True),
    )


class Comandos(unittest.TestCase):
    def test_barra_proporcional_e_limitada(self):
        for posicao, largura in [(0, 0), (102, 480), (205, 960)]:
            arquivo = musica.barra_progresso(posicao, 204)
            with Image.open(arquivo.fp) as imagem:
                self.assertEqual(imagem.size, (960, 20))
                azuis = sum(imagem.getpixel((x, 10))[:3] == (67, 138, 254) for x in range(960))
                self.assertEqual(azuis, largura)
            arquivo.close()

    def test_dependencias_de_voz(self):
        self.assertEqual((discord.__version__, musica.DAVEY), ("2.7.1", "0.1.7"))

    def test_registro(self):
        tree = hoodybot.bot.tree
        comandos = {c.name: c.to_dict(tree) for c in tree.get_commands()}
        self.assertEqual(set(comandos), {
            "ban", "unban", "kick", "timeout", "join", "music", "leave",
            "hoody", "coinflip", "d6", "d20", "d100", "piadas", "help", "site", "dev",
            "servers", "info", "ping", "date", "time",
        })
        campos = {
            "ban": ["member", "reason"],
            "unban": ["user", "reason"],
            "kick": ["member", "reason"],
            "timeout": ["member", "minutes", "reason"],
            "music": ["song", "file", "playlist"],
        }
        for nome, opcoes in campos.items():
            self.assertEqual([o["name"] for o in comandos[nome]["options"]], opcoes)
        self.assertEqual(comandos["unban"]["options"][1]["description"], "Motivo do desbanimento")
        self.assertEqual(comandos["ban"]["options"][1]["description"], "Motivo do banimento")
        for nome in ("music", "join", "leave", "timeout", "ban", "unban", "kick"):
            self.assertFalse(comandos[nome]["dm_permission"])
        tempo = comandos["timeout"]["options"][1]
        self.assertEqual((tempo["min_value"], tempo["max_value"]), (0, 40320))

    def test_origens(self):
        self.assertEqual(consulta("lofi"), "ytsearch1:lofi")
        self.assertEqual(consulta("https://youtu.be/abcdefghijk?t=20"), "https://www.youtube.com/watch?v=abcdefghijk")
        for url in ("https://example.org", "file:///audio", "https://youtube.com/playlist?list=abc"):
            with self.assertRaises(ErroMusica):
                consulta(url)


class Interface(unittest.IsolatedAsyncioTestCase):
    async def test_ajuda_cobre_todos_os_comandos(self):
        i = interacao(Dados(), Dados())
        await hoodybot.ajuda.callback(i)
        resposta = i.response.send_message.await_args.kwargs
        self.assertFalse(resposta.get("ephemeral", False))
        dados = handle_message_parameters(**resposta).payload
        self.assertTrue(dados["flags"] & 32768)
        self.assertNotIn("embeds", dados)
        partes = dados["components"][0]["components"]
        self.assertIn("21 comandos", partes[0]["content"])
        secoes = [parte for parte in partes if parte["type"] == 9]
        self.assertEqual(len(secoes), 4)
        resumo = "\n".join(secao["components"][0]["content"] for secao in secoes)
        self.assertNotIn(".piada", resumo)
        detalhes = []
        for secao, categoria in zip(secoes, ("Moderação", "Música", "Entretenimento", "Utilidades")):
            self.assertIn(categoria, secao["components"][0]["content"])
            self.assertEqual(secao["accessory"]["label"], "Detalhes")
            clique = interacao(i.guild, Dados())
            botao = next(item for item in resposta["view"].walk_children()
                         if isinstance(item, discord.ui.Button) and item.custom_id == secao["accessory"]["custom_id"])
            await botao.callback(clique)
            privado = clique.response.send_message.await_args.kwargs
            self.assertTrue(privado["ephemeral"])
            self.assertIn(categoria, privado["view"].cabecalho.content)
            detalhes.extend(item.content for item in privado["view"].walk_children()
                            if isinstance(item, discord.ui.TextDisplay))
        ajuda = "\n".join(detalhes)
        for comando in hoodybot.bot.tree.get_commands():
            self.assertEqual(resumo.count(f"`/{comando.name}`"), 1)
            self.assertEqual(ajuda.count(f"**/{comando.name}**"), 1)
        self.assertIn("/unban user:", ajuda)
        self.assertIn("/timeout member:@usuário minutes:5 reason:", ajuda)
        self.assertIn("Para remover um timeout, use:\n`/timeout member:@usuário minutes:0`", ajuda)
        self.assertIn("**/piadas** · Exclusivo do Hoody", ajuda)
        self.assertNotIn(".piada", ajuda)

    async def test_botao_antigo_de_ajuda_abre_utilidades(self):
        botao = next(item for item in hoodybot.central_ajuda().walk_children()
                     if isinstance(item, discord.ui.Button) and item.custom_id == "hoody:ajuda:informacoes")
        clique = interacao(Dados(), Dados())
        await botao.callback(clique)
        resposta = clique.response.send_message.await_args.kwargs
        self.assertTrue(resposta["ephemeral"])
        self.assertIn("Utilidades", resposta["view"].cabecalho.content)
        self.assertIn("**/info**", resposta["view"].cabecalho.content)

    async def test_ajuda_music_explica_os_tres_campos_antes_de_leave(self):
        texto = hoodybot.detalhes_ajuda("musica").cabecalho.content
        inicio = texto.index("**/music**")
        trecho = texto[inicio:texto.index("**/leave**", inicio)]
        self.assertIn("um campo por pedido", trecho)
        self.assertIn("`/music song:nome da música`", trecho)
        self.assertIn("`/music file:arquivo.mp3`", trecho)
        for campo, instrucao in [
            ("song", "nome da música"),
            ("file", "Anexe um arquivo de áudio"),
            ("playlist", "lista pública do YouTube ou Spotify"),
        ]:
            self.assertIn(f"`{campo}`", trecho)
            self.assertIn(instrucao, trecho)
            self.assertIn(f"`/music {campo}:", trecho)
        self.assertIn("100 músicas", trecho)

    async def test_ajuda_aceita_cliques_de_mensagens_anteriores_ao_reinicio(self):
        from discord.ui.view import ViewStore

        mensagem = hoodybot.central_ajuda(timeout=300)
        botao = next(item for item in mensagem.walk_children() if isinstance(item, discord.ui.Button))
        registro = ViewStore(Mock())
        persistente = hoodybot.central_ajuda()
        self.assertTrue(persistente.is_persistent())
        registro.add_view(persistente)
        clique = interacao(Dados(), Dados())
        clique.message = Dados(id=100)
        clique.data = {"custom_id": botao.custom_id, "component_type": 2}
        tarefas = []
        with patch.object(registro, "add_task", side_effect=tarefas.append):
            registro.dispatch_view(2, botao.custom_id, clique)
            self.assertEqual(len(tarefas), 1)
            await tarefas[0]
        self.assertTrue(clique.response.send_message.await_args.kwargs["ephemeral"])

    async def test_piadas_usa_a_colecao_original(self):
        i = interacao(Dados(), Dados(id=1))
        comando = hoodybot.bot.tree.get_command("piadas")
        await comando.callback(i)
        i.response.send_message.assert_awaited_once()
        painel = i.response.send_message.await_args.kwargs["view"]
        piada = painel.cabecalho.content.split("\n", 1)[1]
        self.assertIn(piada, hoodybot.piadas_p)
        await painel.botao.callback(i)
        outra = painel.cabecalho.content.split("\n", 1)[1]
        self.assertNotEqual(outra, piada)
        self.assertIn(outra, hoodybot.piadas_p)

    async def test_comando_de_texto_oculto(self):
        bot = hoodybot.bot
        comando = bot.get_command("piada")
        self.assertEqual(bot.command_prefix, ".")
        self.assertTrue(comando.hidden)
        self.assertIsNone(bot.tree.get_command("piada"))
        ctx = Dados(send=AsyncMock())
        await comando.callback(ctx)
        ctx.send.assert_awaited_once_with("carrascosa")

    async def test_data_brasileira(self):
        i = interacao(Dados(), Dados())
        with patch("relogio.agora", return_value=datetime(2026, 12, 15, tzinfo=relogio.BRASILIA)):
            await hoodybot.data.callback(i)
        texto = i.response.send_message.await_args.kwargs["view"].cabecalho.content
        self.assertIn("15/12/2026", texto)
        self.assertIn("Terça-feira, 15 de dezembro de 2026.", texto)


class Cartoes(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.i = interacao(Dados(), Dados(id=1, display_name="Teste", mention="<@1>"))
        self.espera = self.enterContext(patch("cartoes.asyncio", wraps=asyncio, sleep=AsyncMock())).sleep

    async def executar(self, nome):
        await hoodybot.bot.tree.get_command(nome).callback(self.i)
        if nome in ("coinflip", "d6", "d20", "d100"):
            return self.i.edit_original_response.await_args.kwargs["view"]
        return self.i.response.send_message.await_args.kwargs["view"]

    async def test_comandos_v2(self):
        for nome in ("hoody", "coinflip", "d6", "d20", "d100", "piadas", "dev", "site", "servers", "info", "ping", "date"):
            with self.subTest(nome=nome):
                await self.executar(nome)
                args = self.i.response.send_message.await_args.kwargs
                with handle_message_parameters(**args) as params:
                    dados = params.payload or json.loads(params.multipart[0]["value"])
                    self.assertTrue(dados["flags"] & 32768)
                    self.assertEqual(dados["components"][0]["type"], 17)
                    self.assertNotIn("embeds", dados)

    async def test_site_com_e_sem_anexos(self):
        painel = await self.executar("site")
        self.assertNotIn("attachment://", str(painel.to_components()))
        self.i.app_permissions.attach_files = True
        painel = await self.executar("site")
        with handle_message_parameters(**self.i.response.send_message.await_args.kwargs) as params:
            self.assertEqual(params.files[0].filename, "hoody.png")
            self.assertEqual(params.files[0].fp.read(), (cartoes.IMAGENS / "HoodyBanner.png").read_bytes())
            self.assertIn("attachment://hoody.png", str(painel.to_components()))
        self.assertEqual([b.label for b in painel.caixa.children[-1].children], ["Acessar site", "Ver comandos"])

    async def test_dev_rotulos_destinos_e_icones(self):
        github = discord.PartialEmoji(name="hoody_github", id=111)
        instagram = discord.PartialEmoji(name="hoody_instagram", id=222)
        bot = Dados(fetch_application_emojis=AsyncMock(return_value=[github]),
                    create_application_emoji=AsyncMock(return_value=instagram))
        with patch.dict(cartoes.ICONES):
            await cartoes.carregar_icones(bot)
            bot.create_application_emoji.assert_awaited_once()
            self.assertEqual(bot.create_application_emoji.await_args.kwargs["name"], "hoody_instagram")
            painel = await self.executar("dev")
        botoes = painel.to_components()[0]["components"][-1]["components"]
        self.assertEqual([(b["label"], b["url"], b["emoji"]["id"]) for b in botoes], [
            ("GitHub", "https://github.com/gabriel-silira", 111),
            ("oliveiraslr", "https://www.instagram.com/oliveiraslr/", 222),
            ("WebNest", "https://www.instagram.com/webnest.br/", 222),
        ])

    async def test_repetir_so_pelo_autor_e_expirar(self):
        for nome in ("coinflip", "d6", "d20", "d100", "piadas", "info", "ping"):
            with self.subTest(nome=nome):
                painel = await self.executar(nome)
                self.assertEqual(painel.timeout, 300)
                outro = interacao(self.i.guild, Dados(id=2))
                self.assertFalse(await painel.interaction_check(outro))
                self.assertTrue(outro.response.send_message.await_args.kwargs["ephemeral"])
                clique = interacao(self.i.guild, self.i.user)
                self.assertTrue(await painel.interaction_check(clique))
                await painel.botao.callback(clique)
                clique.response.send_message.assert_not_awaited()
                if isinstance(painel, cartoes.Sorteio):
                    self.assertIs(clique.edit_original_response.await_args.kwargs["view"], painel)
                    clique.edit_original_response.reset_mock()
                else:
                    self.assertIs(clique.response.edit_message.await_args.kwargs["view"], painel)
                await painel.on_timeout()
                self.assertTrue(painel.botao.disabled)
                clique.edit_original_response.assert_awaited_once()

    async def test_dados_valor_maximo(self):
        for lados in (6, 20, 100):
            with patch("cartoes.random.randint", side_effect=[lados, 1]) as sortear:
                painel = await self.executar(f"d{lados}")
                sortear.assert_called_once_with(1, lados)
                self.assertEqual(painel.to_components()[0]["accent_color"], VERDE)
                await painel.botao.callback(self.i)
                self.assertEqual(painel.to_components()[0]["accent_color"], AZUL)
                self.assertIn("# 1", painel.cabecalho.content)

    async def test_gifs_da_moeda_terminam_na_face_sorteada(self):
        self.i.app_permissions.attach_files = True
        painel = None
        for n, face in enumerate(("Coroa", "Coroa", "Coroa", "Cara"), 1):
            with patch("cartoes.random.choice", return_value=face) as sorteio:
                if painel is None:
                    painel = await self.executar("coinflip")
                    giro = self.i.response.send_message.await_args.kwargs
                else:
                    await painel.botao.callback(self.i)
                    giro = self.i.response.edit_message.await_args.kwargs
                sorteio.assert_called_once_with(("Cara", "Coroa"))
            self.assertIn(f"Jogada nº {n}", giro["view"].cabecalho.content)
            self.assertTrue(giro["view"].caixa.children[-1].children[0].disabled)
            self.assertFalse(painel.botao.disabled)
            self.assertEqual(painel.cabecalho.content, f"## 🪙 Cara ou coroa\n-# Jogada nº {n}")
            final = self.i.edit_original_response.await_args.kwargs
            with handle_message_parameters(**giro) as inicio, handle_message_parameters(**final) as fim:
                self.assertEqual(inicio.files[0].filename, "moeda.gif")
                self.assertEqual(fim.files[0].filename, "moeda.png")
                with Image.open(inicio.files[0].fp) as gif, Image.open(fim.files[0].fp) as png:
                    self.assertTrue(gif.is_animated)
                    self.assertNotIn("loop", gif.info)
                    gif.seek(gif.n_frames - 1)
                    self.assertEqual(gif.convert("RGB").tobytes(), png.convert("RGB").tobytes())
                    with Image.open(cartoes.IMAGENS / f"{face.lower()}.png") as esperado:
                        self.assertEqual(png.convert("RGB").tobytes(), esperado.convert("RGB").tobytes())
        self.i.response.send_message.assert_awaited_once()
        self.assertEqual(self.i.response.edit_message.await_count, 3)
        self.assertEqual(self.i.edit_original_response.await_count, 4)

    def test_numeracao_dos_dados(self):
        for lados in (20, 100):
            for valor in range(1, lados + 1):
                faces = dados._numeracao(lados, valor)
                self.assertEqual(faces[0], valor)
                self.assertEqual(sorted(faces), list(range(1, lados + 1)))
                if lados == 20:
                    self.assertTrue(all(a + b == 21 for a, b in zip(faces, reversed(faces))))

    async def test_dados_gifs_e_contador(self):
        self.i.app_permissions.attach_files = True
        for lados in (6, 20, 100):
            nome = f"d{lados}"
            for n, valor in enumerate((3, 3, lados), 1):
                with patch("cartoes.random.randint", return_value=valor) as sorteio:
                    if n == 1:
                        painel = await self.executar(nome)
                        giro = self.i.response.send_message.await_args.kwargs
                    else:
                        await painel.botao.callback(self.i)
                        giro = self.i.response.edit_message.await_args.kwargs
                    sorteio.assert_called_once_with(1, lados)
                self.assertIn(f"Jogada nº {n}", painel.cabecalho.content)
                self.assertNotIn(f"\n# {valor}", painel.cabecalho.content)
                self.assertIn(f"attachment://{nome}.gif", str(giro["view"].to_components()))
                self.assertIn(f"attachment://{nome}.png", str(painel.to_components()))
                self.assertIn(f"Resultado da jogada · {valor}", str(painel.to_components()))
                final = self.i.edit_original_response.await_args.kwargs
                with handle_message_parameters(**giro) as inicio, handle_message_parameters(**final) as fim:
                    self.assertEqual(inicio.files[0].filename, f"{nome}.gif")
                    self.assertEqual(fim.files[0].filename, f"{nome}.png")
                    with Image.open(inicio.files[0].fp) as gif, Image.open(fim.files[0].fp) as png:
                        self.assertTrue(gif.is_animated)
                        self.assertNotIn("loop", gif.info)
                        self.assertEqual(gif.size, (720, 360))
                        self.assertEqual(png.size, gif.size)
                        self.assertEqual(gif.n_frames, 19 if lados == 100 else 23)
                        self.assertEqual(gif.info["duration"], 60 if lados == 100 else 50)
                        gif.seek(gif.n_frames - 1)
                        self.assertEqual(gif.info["duration"], 400)
                        self.assertEqual(gif.convert("RGB").tobytes(), png.convert("RGB").tobytes())

    async def test_moeda_sem_anexos_e_clique_duplo(self):
        painel = await self.executar("coinflip")
        self.assertRegex(painel.cabecalho.content, r"# (Cara|Coroa)")
        outro = interacao(self.i.guild, self.i.user)
        async def durante_giro(segundos):
            await painel.botao.callback(outro)
        self.espera.side_effect = durante_giro
        with patch("cartoes.random.choice", return_value="Coroa") as sorteio:
            await painel.botao.callback(self.i)
        sorteio.assert_called_once()
        outro.response.defer.assert_awaited_once()
        self.assertEqual(painel.jogadas, 2)
        self.assertIn("# Coroa", painel.cabecalho.content)

    async def test_falha_ao_exibir_face_preserva_resultado(self):
        self.i.app_permissions.attach_files = True
        self.i.edit_original_response.side_effect = [discord.HTTPException(Dados(status=503, reason="erro"), "erro"), None]
        with patch("cartoes.random.choice", return_value="Cara") as sorteio:
            painel = await self.executar("coinflip")
        sorteio.assert_called_once()
        self.assertIn("# Cara", painel.cabecalho.content)
        self.assertEqual(painel.jogadas, 1)
        self.assertEqual(self.i.edit_original_response.await_args.kwargs["attachments"], [])
        self.i.response.send_message.await_args.kwargs["files"][0].close()
        self.i.edit_original_response.await_args_list[0].kwargs["attachments"][0].close()

    async def test_ping_muda_classificacao(self):
        painel = await self.executar("ping")
        for ms, nivel, cor in [(99, "Excelente", VERDE), (100, "Boa", AZUL), (200, "Regular", AMARELO), (300, "Alta", VERMELHO)]:
            self.i.client.latency = ms / 1000
            await painel.botao.callback(self.i)
            self.assertIn(nivel, painel.cabecalho.content)
            self.assertEqual(painel.to_components()[0]["accent_color"], cor)

    async def test_relogio_por_cinco_minutos(self):
        inicio = datetime(2026, 12, 15, 23, 59, 59, tzinfo=relogio.BRASILIA)
        segundos = 0
        async def esperar(intervalo):
            nonlocal segundos
            segundos += intervalo
        with patch("relogio.monotonic", side_effect=lambda: segundos), \
             patch("relogio.asyncio.sleep", side_effect=esperar), \
             patch("relogio.agora", side_effect=lambda: inicio + timedelta(seconds=segundos)):
            painel = await self.executar("time")
            self.assertTrue(handle_message_parameters(view=painel).payload["flags"] & 32768)
            self.assertIn("23:59:59", painel.cabecalho.content)
            duplicada = interacao(self.i.guild, Dados(id=2))
            await relogio.iniciar(duplicada)
            self.assertTrue(duplicada.response.send_message.await_args.kwargs["ephemeral"])
            await relogio.ativos[self.i.channel_id]
        edicoes = self.i.edit_original_response.await_args_list
        self.assertEqual(len(edicoes), 300)
        self.assertIn("00:00:00", edicoes[0].kwargs["view"].cabecalho.content)
        fim = edicoes[-1].kwargs["view"]
        self.assertIn("00:04:59", fim.cabecalho.content)
        self.assertIn("Concluído", fim.cabecalho.content)
        self.assertFalse(fim.is_dispatchable())
        self.assertNotIn(self.i.channel_id, relogio.ativos)

    async def test_relogio_para_se_apagar_mensagem(self):
        self.i.edit_original_response.side_effect = discord.NotFound(Dados(status=404, reason="Not Found"), "apagada")
        with patch("relogio.asyncio.sleep", new_callable=AsyncMock):
            await self.executar("time")
            await relogio.ativos[self.i.channel_id]
        self.i.edit_original_response.assert_awaited_once()
        self.assertNotIn(self.i.channel_id, relogio.ativos)


class Spotify(unittest.IsolatedAsyncioTestCase):
    codigo = "0VjIjW4GlUZAMYd2vXMi3b"
    link = "https://open.spotify.com/track/" + codigo

    def test_links_de_faixa(self):
        for link in (self.link + "?si=abc", f"spotify:track:{self.codigo}",
                     f"<https://open.spotify.com/intl-pt/track/{self.codigo}?si=abc>",
                     f"open.spotify.com/embed/track/{self.codigo}"):
            self.assertEqual(link_spotify(link), self.link)
        self.assertIsNone(link_spotify("https://open.spotify.com.exemplo.org/track/" + self.codigo))
        for tipo in ("playlist", "album", "artist"):
            with self.assertRaises(ErroMusica):
                link_spotify(self.link.replace("/track/", f"/{tipo}/"))

    async def test_busca_por_artista_e_nome(self):
        entidade = {"title": "Exemplo", "artists": [{"name": "Artista"}]}
        dados = {"props": {"pageProps": {"state": {"data": {"entity": entidade}}}}}
        pagina = '<script id="__NEXT_DATA__">' + json.dumps(dados) + '</script>'
        resposta = AsyncMock()
        resposta.__aenter__.return_value.text.return_value = pagina
        resultado = Faixa("Artista - Exemplo", "audio", 2, 120)
        with patch("aiohttp.ClientSession.get", return_value=resposta), \
             patch("audio._extrair", return_value=resultado) as extrair:
            faixa = await buscar(self.link, 2)
        extrair.assert_called_once_with("Artista - Exemplo official audio", 2, pesquisa=True)
        self.assertEqual(faixa.spotify, self.link)

    async def test_link_curto(self):
        curto, pagina = AsyncMock(), AsyncMock()
        curto.__aenter__.return_value.json.return_value = {"iframe_url": self.link.replace("/track/", "/embed/track/")}
        pagina.__aenter__.return_value.text.return_value = "<title>Nome - Artista | Spotify</title>"
        with patch("aiohttp.ClientSession.get", side_effect=[curto, pagina]):
            self.assertEqual(await dados_spotify("https://spotify.link/abc"), (self.link, "Nome - Artista"))

    async def test_faixa_indisponivel(self):
        pagina = AsyncMock()
        pagina.__aenter__.return_value.text.return_value = "<title>Spotify</title>"
        with patch("aiohttp.ClientSession.get", return_value=pagina), self.assertRaises(ErroMusica):
            await buscar(self.link, 2)


class Playlists(unittest.IsolatedAsyncioTestCase):
    link = "https://open.spotify.com/playlist/37i9dQZEVXbMDoHDwVN2tF"

    async def test_spotify_pagina_404_com_http_200(self):
        dados = {"props": {"pageProps": {"status": 404, "title": "Not found"}}}
        resposta = AsyncMock()
        resposta.__aenter__.return_value.text.return_value = (
            '<script id="__NEXT_DATA__">' + json.dumps(dados) + '</script>')
        with patch("aiohttp.ClientSession.get", return_value=resposta) as get:
            with self.assertRaisesRegex(ErroMusica, "modo público") as erro:
                await playlists.importar_playlist(self.link + "?si=teste&pt=privado", 3)
        self.assertNotIn("pt=", str(erro.exception))
        self.assertNotIn("privado", str(get.call_args))

    async def test_spotify_falha_de_conexao_e_lista_vazia(self):
        with patch("playlists.embed_spotify", side_effect=TimeoutError):
            with self.assertRaisesRegex(ErroMusica, "conexão"):
                await playlists.importar_playlist(self.link, 3)
        with patch("playlists.embed_spotify", return_value=(self.link, {"trackList": []}, "")):
            with self.assertRaisesRegex(ErroMusica, "vazia"):
                await playlists.importar_playlist(self.link, 3)

    async def test_youtube_ordem_repetidas_e_privadas(self):
        video = {"id": "abcdefghijk", "title": "Teste", "duration": 75}
        entradas = [video, None, dict(video, availability="private"), dict(video, title="Segunda"), video]
        with patch.object(playlists.yt_dlp, "YoutubeDL") as ydl:
            extrair = ydl.return_value.__enter__.return_value.extract_info
            extrair.return_value = {"title": "Lista", "entries": entradas}
            lista = await playlists.importar_playlist("https://music.youtube.com/watch?v=abcdefghijk&list=PL_teste&index=2", 3)
            extrair.assert_called_once_with("https://www.youtube.com/playlist?list=PL_teste", download=False)
        self.assertEqual([f.titulo for f in lista.faixas], ["Teste", "Segunda", "Teste"])
        self.assertEqual(lista.ignoradas, 2)
        self.assertTrue(all(f.url is None for f in lista.faixas))

    async def test_rejeita_links_invalidos(self):
        for entrada in ("teste", "https://exemplo.com/?list=PLfoo", "https://www.youtube.com/watch?v=abcdefghijk",
                        "https://youtube.com/playlist?list=RD1234", Spotify.link):
            with self.assertRaises(ErroMusica):
                await playlists.importar_playlist(entrada, 3)

    async def test_spotify_previa(self):
        item = {"uri": "spotify:track:" + Spotify.codigo, "title": "Exemplo", "subtitle": "Artista", "duration": 123000}
        entidade = {"name": "Lista", "trackList": [item] * 99 + [{"uri": "spotify:episode:123"}]}
        with patch("playlists.embed_spotify", return_value=(self.link, entidade, "")):
            lista = await playlists.importar_playlist(self.link + "?si=123", 4)
        self.assertEqual(len(lista.faixas), 99)
        self.assertEqual(lista.ignoradas, 1)
        self.assertIn("100", lista.aviso)
        self.assertEqual(lista.faixas[0].duracao, 123)
        self.assertEqual(lista.faixas[0].spotify, Spotify.link)

    async def test_spotify_121_limita_as_primeiras_100_sem_login(self):
        itens = [{"uri": f"spotify:track:{n:022}", "title": f"Música {n}", "subtitle": "Banda"}
                 for n in range(1, 122)]
        with patch("playlists.embed_spotify", return_value=(self.link, {"trackList": itens}, "")), \
             patch("aiohttp.ClientSession.post") as post:
            lista = await playlists.importar_playlist(self.link, 4)
        post.assert_not_called()
        self.assertEqual([f.titulo for f in lista.faixas], [f"Banda - Música {n}" for n in range(1, 101)])
        self.assertEqual(lista.ignoradas, 0)
        self.assertIn("100", lista.aviso)

    async def test_youtube_121_limita_as_primeiras_100(self):
        entradas = [{"id": f"{n:011}", "title": str(n)} for n in range(1, 122)]
        with patch.object(playlists.yt_dlp, "YoutubeDL") as ydl:
            ydl.return_value.__enter__.return_value.extract_info.return_value = {
                "availability": "public", "entries": entradas, "playlist_count": 121}
            lista = await playlists.importar_playlist("https://youtube.com/playlist?list=PL_teste", 3)
        self.assertEqual(ydl.call_args.args[0]["playlistend"], 100)
        self.assertEqual([f.titulo for f in lista.faixas], [str(n) for n in range(1, 101)])
        self.assertEqual(lista.ignoradas, 0)
        self.assertIn("100", lista.aviso)

    async def test_rejeita_playlists_nao_publicas(self):
        entidade = {"isPrivate": True, "trackList": []}
        with patch("playlists.embed_spotify", return_value=(self.link, entidade, "")):
            with self.assertRaisesRegex(ErroMusica, "pública"):
                await playlists.importar_playlist(self.link, 4)
        for acesso in ("private", "unlisted", "needs_auth"):
            with patch.object(playlists.yt_dlp, "YoutubeDL") as ydl:
                ydl.return_value.__enter__.return_value.extract_info.return_value = {"availability": acesso}
                with self.assertRaisesRegex(ErroMusica, "pública"):
                    await playlists.importar_playlist("https://youtube.com/playlist?list=PL_teste", 3)


def anexo(dados, nome="Exemplo.MP3"):
    return Dados(filename=nome, content_type="audio/mpeg",
                 url="https://cdn.discordapp.com/ephemeral-attachments/1/2/audio.mp3?ex=123",
                 read=AsyncMock(return_value=dados))


class Anexos(unittest.IsolatedAsyncioTestCase):
    async def test_playlist_com_botoes_do_discord_e_thread_de_voz(self):
        # Exercita o registro de componentes, o FFmpeg e o player da biblioteca sem conectar ao Discord.
        from discord.ui.view import ViewStore

        class Voz:
            play = discord.VoiceClient.play
            stop = discord.VoiceClient.stop
            pause = discord.VoiceClient.pause
            resume = discord.VoiceClient.resume
            is_playing = discord.VoiceClient.is_playing
            is_paused = discord.VoiceClient.is_paused
            _player = None

        voz = Voz()
        voz.channel = Mock(spec=discord.VoiceChannel, mention="<#4>")
        voz.client = Dados(loop=asyncio.get_running_loop())
        voz.ws = Dados(speak=AsyncMock())
        voz.is_connected = Mock(return_value=True)
        voz.send_audio_packet = Mock()
        guild = Dados(id=32, me=Dados(voice=None), voice_client=voz)
        usuario = Dados(id=2, voice=Dados(channel=voz.channel, deaf=False, self_deaf=False))
        i = interacao(guild, usuario)
        p = musica.obter(guild)
        self.addCleanup(musica.players.clear)
        mp3 = await asyncio.to_thread(subprocess.check_output, [
            imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=40", "-f", "mp3", "pipe:1",
        ])
        fontes = [await do_anexo(anexo(mp3, nome), 2) for nome in ("Um.mp3", "Dois.mp3")]
        lista = playlists.Playlist("Lista", [Faixa(nome, None, 2, spotify=Spotify.link) for nome in ("Um", "Dois")])
        registro = ViewStore(Mock())
        mensagem = i.channel.send.return_value
        mensagem.id = 123
        tarefas = []

        async def editar(view, **kwargs):
            registro.remove_message_tracking(mensagem.id)
            registro.add_view(view, mensagem.id)
            if registro.is_message_tracked(mensagem.id):
                registro.update_from_message(mensagem.id, view.to_components())
            return mensagem

        i.channel.send.side_effect = mensagem.edit.side_effect = editar

        async def clicar(acao):
            clique = interacao(guild, usuario)
            clique.message, clique.data = mensagem, {"custom_id": ids[acao], "component_type": 2}
            registro.dispatch_view(2, ids[acao], clique)
            self.assertTrue(tarefas, acao)
            await asyncio.wait_for(tarefas.pop(), 5)
            clique.response.defer.assert_awaited_once()
            clique.response.send_message.assert_not_awaited()

        try:
            with patch("musica.importar_playlist", return_value=lista), \
                 patch("musica.buscar", side_effect=fontes) as resolver, \
                 patch.object(registro, "add_task", side_effect=tarefas.append):
                await musica.music.callback(i, playlist=Playlists.link)
                ids = {acao: botao.custom_id for acao, botao in p.painel.botoes.items()}
                await asyncio.wait_for(p.busca_previa, 2)
                await clicar("pausa")
                self.assertTrue(voz.is_paused())
                await asyncio.sleep(0.08)
                pacotes = p.audio.pacotes
                await asyncio.sleep(0.08)
                self.assertEqual(p.audio.pacotes, pacotes)
                await clicar("avancar")
                self.assertEqual(p.audio.posicao, 10)
                self.assertTrue(voz.is_paused())
                await clicar("voltar")
                self.assertEqual(p.audio.posicao, 0)
                await clicar("pausa")
                self.assertTrue(voz.is_playing())
                await clicar("proxima")
                self.assertIs(p.atual, fontes[1])
                self.assertEqual(resolver.await_count, 2)
                await clicar("pausa")
                self.assertTrue(voz.is_paused())
                await clicar("anterior")
                self.assertIs(p.atual, fontes[0])
                self.assertTrue(voz.is_playing())
        finally:
            thread = voz._player
            voz.stop()
            await p.limpar()
            if thread:
                await asyncio.to_thread(thread.join, 3)

    async def test_origem_externa(self):
        arquivo = anexo(b"")
        arquivo.url = "https://example.org/teste.mp3"
        with self.assertRaisesRegex(ErroMusica, "origem"):
            await do_anexo(arquivo, 5)
        arquivo.read.assert_not_awaited()

    async def test_vazio(self):
        with self.assertRaisesRegex(ErroMusica, "vazio"):
            await do_anexo(anexo(b"", "audio"), 5)

    async def test_mp3_corrompido(self):
        faixa = await do_anexo(anexo(b"sem musica"), 5)
        self.assertIsNone(faixa.duracao)
        audio = Audio(faixa)
        self.addCleanup(audio.cleanup)
        with self.assertRaisesRegex(ErroMusica, "anexo"):
            await audio.preparar()

    async def test_mp3_temporario_opus_e_salto(self):
        mp3 = await asyncio.to_thread(subprocess.check_output, [
            imageio_ffmpeg.get_ffmpeg_exe(), "-loglevel", "error", "-f", "lavfi",
            "-i", "sine=frequency=440:duration=12", "-f", "mp3", "pipe:1",
        ])
        arquivo = anexo(mp3)
        faixa = await do_anexo(arquivo, 5)
        self.assertTrue(Path(faixa.url).is_file())
        self.assertEqual(faixa.duracao, 12)
        for inicio in (0, 10):
            audio = Audio(faixa, inicio)
            try:
                await audio.preparar()
                self.assertEqual(audio.pacotes, 0)
                decoder = discord.opus.Decoder()
                sinal = array("h")
                for _ in range(50):
                    sinal.frombytes(decoder.decode(audio.read()))
                self.assertEqual(len(sinal), 96000)
                self.assertGreater(max(map(abs, sinal)), 500)
                self.assertEqual(audio.posicao, inicio + 1)
            finally:
                audio.cleanup()
        arquivo.read.assert_awaited_once()

        # Usa a thread real do discord.py e intercepta apenas o transporte para o canal.
        audio = Audio(faixa, 11)
        await audio.preparar()
        cliente = Mock(client=Dados(loop=asyncio.get_running_loop()), ws=Dados(speak=AsyncMock()))
        cliente.is_connected.return_value = True
        cliente.is_playing.return_value = False
        terminou = Mock()
        discord.VoiceClient.play(cliente, audio, after=terminou)
        await asyncio.to_thread(cliente._player.join, 5)
        self.assertFalse(cliente._player.is_alive())
        terminou.assert_called_once_with(None)
        self.assertGreaterEqual(cliente.send_audio_packet.call_count, 50)
        decoder = discord.opus.Decoder()
        sinal = array("h")
        for chamada in cliente.send_audio_packet.call_args_list[:50]:
            self.assertFalse(chamada.kwargs["encode"])
            sinal.frombytes(decoder.decode(chamada.args[0]))
        self.assertGreater(max(map(abs, sinal)), 500)


class Moderacao(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.guild = Dados(owner_id=1, unban=AsyncMock())
        def membro(id):
            return Dados(
                id=id, guild=self.guild, top_role=id, mention=f"<@{id}>", timed_out_until=None,
                display_avatar=Dados(url="https://cdn.discordapp.com/avatar.png"),
                guild_permissions=discord.Permissions(ban_members=True, moderate_members=True, kick_members=True),
                ban=AsyncMock(), timeout=AsyncMock(), kick=AsyncMock(),
            )
        self.alvo, self.autor, self.guild.me = membro(2), membro(3), membro(4)
        self.banido = Dados(id=123, mention="<@123>", display_avatar=self.alvo.display_avatar)
        self.guild.fetch_member = AsyncMock(side_effect=lambda id: self.autor if id == 3 else self.alvo)
        self.i = interacao(self.guild, self.autor)

    async def pedido(self, nome, minutos=None):
        comando = hoodybot.bot.tree.get_command(nome)
        if nome == "timeout":
            await comando.callback(self.i, self.alvo, minutos, "spam")
        elif nome == "unban":
            await comando.callback(self.i, self.banido, "Recurso aceito")
        else:
            await comando.callback(self.i, self.alvo, "spam")
        args = self.i.response.send_message.await_args.kwargs
        self.assertTrue(args["ephemeral"])
        view = args["view"]
        self.assertTrue(handle_message_parameters(view=view).payload["flags"] & 32768)
        self.assertEqual(view.timeout, 60)
        self.assertEqual(view.to_components()[0]["components"][0]["type"], 9)
        self.alvo.ban.assert_not_awaited()
        self.alvo.timeout.assert_not_awaited()
        self.alvo.kick.assert_not_awaited()
        self.guild.unban.assert_not_awaited()
        return view

    async def clicar(self, view, indice=0, usuario=None):
        clique = interacao(self.guild, usuario or self.autor)
        if await view.interaction_check(clique):
            await view.caixa.children[-1].children[indice].callback(clique)
        return clique

    async def test_botoes_e_titulos_em_portugues(self):
        for nome, minutos, botao in [
            ("ban", None, "Banir"),
            ("unban", None, "Desbanir"),
            ("kick", None, "Expulsar"),
            ("timeout", 5, "Aplicar timeout"),
            ("timeout", 0, "Remover timeout"),
        ]:
            with self.subTest(nome=nome, minutos=minutos):
                view = await self.pedido(nome, minutos)
                self.assertEqual([b.label for b in view.caixa.children[-1].children], [botao, "Cancelar"])
                self.assertEqual(view.cabecalho.content.splitlines()[0], f"## {botao}?")

    async def test_desbanir_exibe_motivo_correto(self):
        view = await self.pedido("unban")
        self.assertNotIn("Exclusão de mensagens", view.resumo)
        clique = await self.clicar(view)
        self.guild.fetch_member.assert_awaited_once_with(self.autor.id)
        self.guild.unban.assert_awaited_once_with(self.banido, reason="Recurso aceito")
        args = clique.followup.send.await_args.kwargs
        self.assertFalse(args["ephemeral"])
        self.assertTrue(handle_message_parameters(view=args["view"]).payload["flags"] & 32768)
        cabecalho = args["view"].cabecalho.content
        self.assertIn("Banimento removido", cabecalho)
        self.assertIn("**Motivo do desbanimento** · Recurso aceito", cabecalho)

    async def test_expulsar_so_pelo_autor_uma_vez(self):
        self.autor.guild_permissions.ban_members = False
        view = await self.pedido("kick")
        self.assertNotIn("Exclusão de mensagens", view.resumo)
        await self.clicar(view, usuario=self.alvo)
        self.alvo.kick.assert_not_awaited()
        clique = await self.clicar(view)
        await self.clicar(view)
        self.alvo.kick.assert_awaited_once_with(reason="spam")
        self.alvo.ban.assert_not_awaited()
        args = clique.followup.send.await_args.kwargs
        self.assertFalse(args["ephemeral"])
        self.assertIn("**Motivo da expulsão** · spam", args["view"].cabecalho.content)

    async def test_cancelar_e_expirar_kick_e_unban(self):
        for nome in ("kick", "unban"):
            view = await self.pedido(nome)
            clique = await self.clicar(view, 1)
            clique.response.edit_message.assert_awaited_once()
            await self.clicar(view)
            view = await self.pedido(nome)
            await view.on_timeout()
            await self.clicar(view)
        self.alvo.kick.assert_not_awaited()
        self.guild.unban.assert_not_awaited()

    async def test_revalidar_cargo_e_permissoes(self):
        for obj, atributo, valor, nome in [
            (self.alvo, "top_role", self.autor.top_role, "kick"),
            (self.autor, "guild_permissions", discord.Permissions(ban_members=True), "kick"),
            (self.guild.me, "guild_permissions", discord.Permissions(kick_members=True), "unban"),
        ]:
            view = await self.pedido(nome)
            with patch.object(obj, atributo, valor):
                clique = await self.clicar(view)
            clique.followup.send.assert_not_awaited()
            clique.edit_original_response.assert_awaited_once()
        self.alvo.kick.assert_not_awaited()
        self.guild.unban.assert_not_awaited()

    async def test_banimento_inexistente(self):
        view = await self.pedido("unban")
        self.guild.unban.side_effect = discord.NotFound(Dados(status=404, reason="Not Found"), "Unknown Ban")
        clique = await self.clicar(view)
        clique.followup.send.assert_not_awaited()
        painel = clique.edit_original_response.await_args.kwargs["view"]
        self.assertIn("banimento ativo", painel.cabecalho.content)

    async def test_timeout(self):
        view = await self.pedido("timeout", 40320)
        self.assertTrue(await view.interaction_check(self.i))
        await view.confirmar(self.i)
        self.alvo.timeout.assert_awaited_once_with(timedelta(days=28), reason="spam")
        self.assertIn("Timeout aplicado", self.i.followup.send.await_args.kwargs["view"].cabecalho.content)
        self.assertFalse(self.i.followup.send.await_args.kwargs["ephemeral"])
        self.assertFalse(await view.interaction_check(self.i))

    async def test_remocao(self):
        await (await self.pedido("timeout", 0)).confirmar(self.i)
        self.alvo.timeout.assert_awaited_once_with(None, reason="spam")
        self.assertIn("Timeout removido", self.i.followup.send.await_args.kwargs["view"].cabecalho.content)

    async def test_ban(self):
        view = await self.pedido("ban")
        self.assertFalse(await view.interaction_check(interacao(self.guild, self.alvo)))
        self.assertTrue(await view.interaction_check(self.i))
        await view.confirmar(self.i)
        self.alvo.ban.assert_awaited_once_with(reason="spam", delete_message_seconds=86400)

    async def test_revalidacao(self):
        view = await self.pedido("ban")
        self.autor.guild_permissions.ban_members = False
        await view.confirmar(self.i)
        self.alvo.ban.assert_not_awaited()
        self.i.followup.send.assert_not_awaited()

    async def test_timeout_alterado_por_outro_moderador(self):
        view = await self.pedido("timeout", 0)
        self.alvo.timed_out_until = discord.utils.utcnow() + timedelta(minutes=20)
        await view.confirmar(self.i)
        self.alvo.timeout.assert_not_awaited()
        self.i.followup.send.assert_not_awaited()

    async def test_cancelar_e_expirar(self):
        view = await self.pedido("timeout", 20)
        await view.cancelar(self.i)
        self.i.response.edit_message.assert_awaited_once()
        await (await self.pedido("ban")).on_timeout()
        self.i.edit_original_response.assert_awaited_once()
        self.alvo.ban.assert_not_awaited()
        self.alvo.timeout.assert_not_awaited()

    async def test_hierarquia_e_limites(self):
        for minutos in (-1, 40321):
            self.assertTrue(moderacao.impedimento(self.guild, self.autor, self.alvo, "timeout", minutos))
        self.alvo.top_role = self.autor.top_role
        self.assertTrue(moderacao.impedimento(self.guild, self.autor, self.alvo, "ban"))


class Musica(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.canal = Mock(spec=discord.VoiceChannel)
        self.canal.mention = "<#4>"
        self.canal.permissions_for.return_value = discord.Permissions(connect=True, speak=True)
        self.voz = Mock(channel=self.canal, disconnect=AsyncMock())
        self.voz.is_paused.return_value = False
        self.guild = Dados(id=8, me=Dados(voice=None), voice_client=self.voz)
        self.i = interacao(self.guild, Dados(id=2, voice=Dados(channel=self.canal, deaf=False, self_deaf=False)))
        self.p = musica.obter(self.guild)
        self.addCleanup(musica.players.clear)
        fonte = patch.object(musica, "Audio", side_effect=lambda faixa, inicio: Dados(
            posicao=inicio, pacotes=100, preparar=AsyncMock(), cleanup=Mock()))
        fonte.start()
        self.addCleanup(fonte.stop)
        self.a = Faixa("Faixa 1", "audio", 2, 180, "https://www.youtube.com/watch?v=abcdefghijk")
        self.b = Faixa("Faixa 2", "audio", 2, 200)
        await self.p.tocar(self.a)
        self.p.fila.append(self.b)
        await self.p.atualizar(self.i.channel)

    async def test_painel_v2(self):
        dados = handle_message_parameters(view=self.p.painel).payload
        self.assertTrue(dados["flags"] & 32768)
        self.assertNotIn("embeds", dados)
        partes = dados["components"][0]["components"]
        self.assertEqual([p["type"] for p in partes[:3]], [9, 12, 14])
        self.assertEqual(partes[1]["items"][0]["media"]["url"], "attachment://progresso.png")
        self.assertNotIn("%", self.p.painel.cabecalho.content)
        linhas = [r["components"] for r in partes if r["type"] == 1]
        self.assertEqual([[b["label"] for b in linha] for linha in linhas], [
            ["10 s", "10 s"], ["Pausar", "Fila"], ["Anterior", "Repetir", "Próxima"]
        ])
        self.assertEqual([b["emoji"]["name"] for b in linhas[0]], ["⏪", "⏩"])
        self.assertTrue(linhas[2][0]["disabled"])
        await self.p.painel.botoes["pausa"].callback(self.i)
        self.voz.pause.assert_called_once()
        self.p.mensagem.edit.assert_awaited_once()

    async def test_barra_sem_permissao_para_anexar(self):
        self.i.channel.permissions_for.return_value = discord.Permissions(attach_files=False)
        await self.p.atualizar()
        self.assertEqual(self.p.mensagem.edit.await_args.kwargs["attachments"], [])
        self.assertIsInstance(self.p.painel.barra, discord.ui.TextDisplay)
        self.assertNotIn("%", self.p.painel.barra.content)

    async def test_spotify_exibe_origem_e_video(self):
        self.p.atual.spotify = Spotify.link
        await self.p.atualizar()
        for link in (Spotify.link, self.p.atual.video):
            self.assertIn(link, self.p.painel.cabecalho.content)

    async def test_saltos_editam_posicao_sem_mensagem_extra(self):
        self.p.audio.posicao = 56
        for acao, posicao, segundos in [("avancar", "1:06", 66), ("voltar", "0:56", 56)]:
            botao = self.p.painel.botoes[acao]
            await botao.callback(self.i)
            painel = self.p.mensagem.edit.await_args.kwargs["view"]
            self.assertIn(f"Duração **3:00** · Posição **{posicao}**", painel.cabecalho.content)
            self.assertEqual(painel.posicao, segundos)
            self.assertNotIn("%", painel.cabecalho.content)
            with handle_message_parameters(**self.p.mensagem.edit.await_args.kwargs) as params:
                dados = json.loads(params.multipart[0]["value"])
                self.assertEqual(len(dados["attachments"]), 1)
                self.assertEqual(dados["attachments"][0]["filename"], "progresso.png")
        self.i.followup.send.assert_not_awaited()
        self.i.response.send_message.assert_not_awaited()
        self.i.channel.send.assert_awaited_once()

    async def test_relogio_desconta_latencia_e_ignora_atrasos(self):
        self.p.relogio.cancel()
        self.assertEqual(musica.INTERVALO_POSICAO, 1)
        relogio = Dados(agora=0.0)
        esperas = []
        edicoes = []

        async def esperar(segundos):
            esperas.append(segundos)
            relogio.agora += segundos
            self.p.audio.posicao = int(relogio.agora)
            if len(esperas) == 4:
                self.voz.is_paused.return_value = True

        async def editar(**kwargs):
            edicoes.append(relogio.agora)
            relogio.agora += 2.5 if len(edicoes) == 2 else 0.25

        self.p.mensagem.edit.side_effect = editar
        with patch.object(musica, "time", Dados(monotonic=lambda: relogio.agora)), \
             patch.object(musica.asyncio, "sleep", esperar):
            await self.p._acompanhar_posicao()
        self.assertEqual(esperas, [1, 0.75, 0, 0.75])
        self.assertEqual(edicoes, [1, 2, 4.5])
        self.assertIn("Posição **0:04**", self.p.painel.cabecalho.content)

    async def test_relogio_preserva_botoes_e_para_na_pausa(self):
        with patch.object(musica, "INTERVALO_POSICAO", 0.01):
            await self.p.atualizar()
            painel = self.p.painel
            editou = asyncio.Event()
            self.p.mensagem.edit.side_effect = lambda **kwargs: editou.set()
            self.p.audio.posicao = 12
            await asyncio.wait_for(editou.wait(), timeout=2)
            self.assertIs(self.p.painel, painel)
            self.assertIn("Posição **0:12**", painel.cabecalho.content)
            self.assertEqual(painel.posicao, 12)
            self.voz.is_paused.return_value = True
            await self.p.atualizar()
            self.assertIsNone(self.p.relogio)
            self.assertIn("Posição **0:12**", self.p.painel.cabecalho.content)
            self.assertEqual(self.p.painel.posicao, 12)
            self.voz.is_paused.return_value = False
            await self.p.atualizar()
            self.assertIsNotNone(self.p.relogio)
            await self.p.limpar()
            self.assertIsNone(self.p.relogio)

    async def test_pausa_durante_upload_da_barra(self):
        enviando, liberar, pausou = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def editar(**kwargs):
            enviando.set()
            await liberar.wait()

        self.voz.pause.side_effect = pausou.set
        self.p.mensagem.edit.side_effect = editar
        self.p.audio.posicao = 6
        self.p.relogio.cancel()
        with patch.object(musica, "INTERVALO_POSICAO", 0.01):
            self.p.relogio = asyncio.create_task(self.p._acompanhar_posicao())
            await asyncio.wait_for(enviando.wait(), 2)
            clique = asyncio.create_task(self.p.painel.botoes["pausa"].callback(self.i))
            try:
                await asyncio.wait_for(pausou.wait(), 1)
            finally:
                liberar.set()
                await clique

    async def test_erro_transitorio_preserva_controles(self):
        anterior = self.p.painel
        self.p.mensagem.edit.side_effect = discord.HTTPException(Mock(status=503), "falha")
        with self.assertLogs("musica", level="WARNING"):
            await self.p.atualizar()
        self.assertIs(self.p.painel, anterior)
        self.assertFalse(anterior.is_finished())
        self.p.mensagem.edit.side_effect = None
        await anterior.botoes["pausa"].callback(self.i)
        self.voz.pause.assert_called_once()

    async def test_recria_player_apagado_com_controles_ativos(self):
        anterior = self.p.painel
        self.p.mensagem.edit.side_effect = discord.NotFound(Mock(status=404), "apagado")
        await self.p.atualizar()
        novo = self.i.channel.send.await_args.kwargs["view"]
        self.assertTrue(anterior.is_finished())
        self.assertFalse(novo.is_finished())
        self.assertIs(self.p.painel, novo)

    async def test_posicao_sem_duracao(self):
        self.p.atual.duracao = None
        self.p.atual.video = None
        self.p.audio.posicao = 63
        await self.p.atualizar()
        self.assertIn("Posição **1:03**", self.p.painel.cabecalho.content)
        self.assertNotIn("Duração", self.p.painel.cabecalho.content)
        self.assertNotIn("%", self.p.painel.cabecalho.content)

    async def test_barra_reinicia_ao_trocar_de_musica(self):
        self.p.audio.posicao = 90
        self.p.painel.atualizar_posicao()
        self.assertEqual(self.p.painel.posicao, 90)
        await self.p.painel.caixa.children[-1].children[2].callback(self.i)
        self.assertEqual(self.p.painel.posicao, 0)
        self.assertIn("Faixa 2", self.p.painel.cabecalho.content)

    async def test_botao_fila_mostra_todas_em_privado(self):
        for n in range(3, 27):
            self.p.fila.append(Faixa(f"Faixa {n}", "audio", 2))
        botao = self.p.painel.botoes["fila"]
        self.assertEqual(botao.label, "Fila")
        await botao.callback(self.i)
        resposta = self.i.followup.send.await_args.kwargs
        self.assertTrue(resposta["ephemeral"])
        conteudo = str(resposta["view"].to_components())
        self.assertIn("Agora** · Faixa 1", conteudo)
        self.assertIn("1. Faixa 2 · 3:20", conteudo)
        self.assertIn("25. Faixa 26", conteudo)
        self.assertEqual(len(self.p.fila), 25)
        self.p.mensagem.edit.assert_not_awaited()
        self.p.fila.clear()
        await botao.callback(self.i)
        self.assertIn("Fila vazia", str(self.i.followup.send.await_args.kwargs["view"].to_components()))

    async def test_outro_canal(self):
        self.i.user.voice.channel = Mock(spec=discord.VoiceChannel)
        await self.p.painel.botoes["pausa"].callback(self.i)
        self.voz.pause.assert_not_called()
        self.i.response.send_message.assert_awaited_once()

    async def test_playlist_acrescenta_sem_interromper_e_pagina(self):
        faixas = [Faixa(f"Som {n}", None, 2, video="https://youtu.be/abcdefghijk") for n in range(1, 101)]
        self.voz.play.reset_mock()
        with patch("musica.importar_playlist", return_value=playlists.Playlist("Lista", faixas, aviso=playlists.AVISO_LIMITE)), \
             patch("musica.buscar") as buscar_audio:
            await musica.music.callback(self.i, playlist=Playlists.link)
            buscar_audio.assert_not_awaited()
        self.voz.play.assert_not_called()
        self.assertIs(self.p.atual, self.a)
        self.assertEqual(list(self.p.fila), [self.b, *faixas])
        resposta = self.i.followup.send.await_args.kwargs["view"]
        self.assertIn("100 músicas adicionadas", resposta.cabecalho.content)
        self.assertIn(playlists.AVISO_LIMITE, resposta.cabecalho.content)
        self.assertFalse(resposta.is_dispatchable())
        self.i.edit_original_response.assert_not_awaited()
        painel = musica.painel_fila(self.p)
        self.assertIn("Página 1 de 5", str(painel.to_components()))
        await painel.caixa.children[-1].children[1].callback(self.i)
        segundo = self.i.response.edit_message.await_args.kwargs["view"]
        self.assertIn("26. Som 25", str(segundo.to_components()))
        self.assertIn("101. Som 100", str(musica.painel_fila(self.p, 4).to_components()))

    async def test_playlist_inicia_primeira_disponivel_e_resolve_uma_por_vez(self):
        await self.p.limpar()
        faixas = [Faixa(f"Artista - Som {n}", None, 2, spotify=Spotify.link) for n in range(3)]
        with patch("musica.importar_playlist", return_value=playlists.Playlist("Lista", faixas)), \
             patch("musica.buscar", side_effect=[ErroMusica("indisponível"), self.a, self.b]) as resolver:
            await musica.music.callback(self.i, playlist=Playlists.link)
            self.assertEqual(resolver.await_count, 2)
            self.assertIs(self.p.atual, self.a)
            self.assertEqual(self.a.spotify, Spotify.link)
            self.assertEqual(list(self.p.fila), faixas[2:])
            await self.p.finalizar(self.p.audio, None)
            self.assertIs(self.p.atual, self.b)
            resolver.assert_awaited_with("Artista - Som 2 official audio", 2, pesquisa=True)

    async def test_playlist_exige_um_campo_e_preserva_fila(self):
        with patch("musica.importar_playlist") as importar:
            await musica.music.callback(self.i, song="nome", playlist=Playlists.link)
            importar.assert_not_awaited()
        self.assertEqual(list(self.p.fila), [self.b])

    async def test_leave_interrompe_sequencia_de_faixas_indisponiveis(self):
        buscando = asyncio.Event()
        liberar = asyncio.Event()

        async def falhar(*args, **kwargs):
            buscando.set()
            await liberar.wait()
            raise ErroMusica("indisponível")

        item = Faixa("Indisponível", None, 2, spotify=Spotify.link)
        self.p.fila.clear()
        self.p.fila.extend([item] * 100)
        with patch("musica.buscar", side_effect=falhar) as resolver:
            fim = asyncio.create_task(self.p.finalizar(self.p.audio, None))
            await asyncio.wait_for(buscando.wait(), timeout=2)
            saida = asyncio.create_task(musica.leave.callback(self.i))
            await asyncio.sleep(0)
            liberar.set()
            await asyncio.gather(fim, saida)
        resolver.assert_awaited_once()
        self.assertFalse(self.p.fila)
        self.assertFalse(self.p.saindo)

    async def test_salto_e_fim_antigo(self):
        antiga = self.p.audio
        self.voz.is_paused.return_value = True
        await self.p.controlar("avancar")
        self.assertEqual(self.p.audio.posicao, 10)
        self.voz.pause.assert_called_once()
        await self.p.finalizar(antiga, None)
        self.assertIs(self.p.atual, self.a)
        await self.p.controlar("voltar")
        self.assertEqual(self.p.audio.posicao, 0)

    async def test_loop_e_historico(self):
        await self.p.controlar("loop")
        await self.p.finalizar(self.p.audio, None)
        self.assertIs(self.p.atual, self.a)
        await self.p.controlar("proxima")
        self.assertIs(self.p.atual, self.b)
        await self.p.controlar("anterior")
        self.assertIs(self.p.atual, self.a)
        with self.assertLogs("musica", level="WARNING"):
            await self.p.finalizar(self.p.audio, RuntimeError())
        self.assertIs(self.p.atual, self.b)

    async def test_fila_e_saida(self):
        outra = musica.obter(Dados(id=9))
        await musica.music.callback(self.i, file=anexo(b"mp3"))
        self.assertEqual(len(self.p.fila), 2)
        caminho = Path(self.p.fila[-1].url)
        self.assertFalse(outra.fila)
        await self.p.finalizar(self.p.audio, None)
        self.assertIs(self.p.atual, self.b)
        await musica.leave.callback(self.i)
        self.voz.disconnect.assert_awaited_once()
        self.assertFalse(self.p.fila)
        self.assertIsNone(self.p.atual)
        self.assertIsNone(self.p.painel)
        self.assertFalse(caminho.exists())

    async def test_anexo_invalido_nao_entra_na_fila(self):
        await musica.music.callback(self.i, file=Dados(filename="demo.txt", content_type="text/plain"))
        self.assertEqual(list(self.p.fila), [self.b])

    async def test_sem_audio_preserva_faixa_anterior(self):
        self.voz.play.reset_mock()
        self.voz.stop.reset_mock()
        falha = Dados(preparar=AsyncMock(side_effect=ErroMusica("sem áudio")), cleanup=Mock())
        with patch.object(musica, "Audio", return_value=falha):
            with self.assertRaises(ErroMusica):
                await self.p.controlar("proxima")
        self.voz.play.assert_not_called()
        self.voz.stop.assert_not_called()
        falha.cleanup.assert_called_once()
        self.assertIs(self.p.atual, self.a)

    async def test_silenciado(self):
        self.guild.me.voice = Dados(mute=True, suppress=False, self_mute=False)
        with self.assertRaisesRegex(ErroMusica, "silenciou"):
            await self.p.tocar(self.b)

    async def test_aviso_privado_para_ouvinte(self):
        self.i.user.voice.self_deaf = True
        await musica.music.callback(self.i, file=anexo(b"mp3"))
        resposta = self.i.followup.send.await_args.kwargs
        self.assertTrue(resposta["ephemeral"])
        self.assertIn("fones", str(resposta["view"].to_components()))

    async def test_aguarda_sessao_de_voz(self):
        conexao = Dados(dave_protocol_version=1, can_encrypt=False)
        self.voz._connection = conexao
        asyncio.get_running_loop().call_soon(setattr, conexao, "can_encrypt", True)
        await self.p.tocar(self.b)
        self.assertTrue(conexao.can_encrypt)

    async def test_join_nao_confirma_sessao_incompleta(self):
        self.voz._connection = Dados(dave_protocol_version=1, can_encrypt=False)
        self.i.response.is_done = lambda: True
        with patch.object(musica.asyncio, "sleep", side_effect=TimeoutError), self.assertLogs("musica"):
            await musica.join.callback(self.i)
        self.i.followup.send.assert_awaited_once()
        painel = str(self.i.followup.send.await_args.kwargs["view"].to_components())
        self.assertIn("não concluiu", painel)
        self.assertNotIn("Conectado", painel)

    async def test_fim_da_fila(self):
        self.p.fila.clear()
        await self.p.finalizar(self.p.audio, None)
        self.assertIsNone(self.p.painel)
        self.assertIsNone(self.p.atual)
        self.assertIsNone(self.p.mensagem)
