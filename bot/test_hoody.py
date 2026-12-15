import asyncio
import json
import subprocess
import unittest
from array import array
from pathlib import Path
from types import SimpleNamespace as Dados
from unittest.mock import AsyncMock, Mock, patch

import discord
import imageio_ffmpeg
from discord.http import handle_message_parameters
from PIL import Image

import hoodybot
import musica
import playlists
from audio import Audio, ErroMusica, Faixa, buscar, consulta, dados_spotify, do_anexo, link_spotify


def interacao(guild, usuario):
    canal = Dados(permissions_for=Mock(return_value=discord.Permissions(attach_files=True)))
    canal.send = AsyncMock(return_value=Dados(channel=canal, edit=AsyncMock(), jump_url="https://discord.com/"))
    return Dados(
        guild=guild, user=usuario,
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
        for nome in ("music", "join", "leave"):
            self.assertFalse(tree.get_command(nome).to_dict(tree)["dm_permission"])
        opcoes = tree.get_command("music").to_dict(tree)["options"]
        self.assertEqual([o["name"] for o in opcoes], ["song", "file", "playlist"])

    def test_origens(self):
        self.assertEqual(consulta("lofi"), "ytsearch1:lofi")
        self.assertEqual(consulta("https://youtu.be/abcdefghijk?t=20"), "https://www.youtube.com/watch?v=abcdefghijk")
        for url in ("https://example.org", "file:///audio", "https://youtube.com/playlist?list=abc"):
            with self.assertRaises(ErroMusica):
                consulta(url)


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
        self.assertEqual([len(r["components"]) for r in partes if r["type"] == 1], [4, 3])
        self.assertTrue(partes[-1]["components"][0]["disabled"])
        self.assertEqual([b["label"] for r in partes if r["type"] == 1 for b in r["components"]],
                         ["10 s", "Pausar", "10 s", "Fila", "Anterior", "Repetir", "Próxima"])
        pausa = self.p.painel.caixa.children[-2].children[1]
        await pausa.callback(self.i)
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
        for indice, posicao, segundos in [(2, "1:06", 66), (0, "0:56", 56)]:
            botao = self.p.painel.caixa.children[-2].children[indice]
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
        botao = self.p.painel.caixa.children[-2].children[3]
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
        await self.p.painel.caixa.children[-2].children[1].callback(self.i)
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
