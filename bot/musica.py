import asyncio
import logging
import time
from collections import deque
from importlib.metadata import version
from io import BytesIO
from itertools import islice

import discord
from discord import app_commands, ui
from PIL import Image, ImageDraw

from audio import Audio, ErroMusica, Faixa, buscar, do_anexo
from paineis import AMARELO, AZUL, SEM_MENCOES, VERDE, Painel, aviso, texto
from playlists import importar_playlist

HISTORICO = 25
POR_PAGINA = 25
INTERVALO_POSICAO = 1
log = logging.getLogger(__name__)
DAVEY = version("davey")


async def verificar_voz(voz, membro):
    if not voz or not voz.is_connected():
        raise ErroMusica("A conexão de voz foi interrompida.")
    estado = membro.voice
    if estado and (estado.mute or estado.suppress):
        raise ErroMusica("O servidor silenciou o Hoody. Libere a fala dele no canal de voz.")
    if estado and estado.self_mute:
        raise ErroMusica("O Hoody está com o microfone desativado. Use `/leave` e depois `/join`.")

    # O discord.py 2.7 pode sinalizar conexão antes de a sessão DAVE estar pronta.
    conexao = getattr(voz, "_connection", None)
    if getattr(conexao, "dave_protocol_version", 0):
        try:
            async with asyncio.timeout(10):
                while conexao.dave_protocol_version and not conexao.can_encrypt and voz.is_connected():
                    await asyncio.sleep(0.1)
        except TimeoutError as exc:
            log.warning("Sessão de voz incompleta (discord.py %s, davey %s)", discord.__version__, DAVEY)
            raise ErroMusica("Entrei no canal, mas o Discord não concluiu a conexão de áudio. "
                             f"Versões para diagnóstico · discord.py {discord.__version__}, davey {DAVEY}.") from exc
    if not voz.is_connected():
        raise ErroMusica("A conexão de voz foi interrompida.")


def canal_de_voz(interacao):
    canal = interacao.user.voice and interacao.user.voice.channel
    if not isinstance(canal, discord.VoiceChannel):
        raise ErroMusica("Entre em um canal de voz comum para usar os controles de música.")
    voz = interacao.guild.voice_client
    if voz and voz.channel != canal:
        raise ErroMusica("Entre no mesmo canal de voz do Hoody para controlar a reprodução.")
    return canal


def tempo(segundos):
    minutos, segundos = divmod(segundos, 60)
    return f"{minutos}:{segundos:02}"


def barra_progresso(posicao: int, duracao: int) -> discord.File:
    largura, altura = 960, 20
    limite = round(largura * max(0, min(posicao, duracao)) / duracao)
    imagem = Image.new("RGBA", (largura, altura))
    desenho = ImageDraw.Draw(imagem)
    desenho.rounded_rectangle((0, 0, largura - 1, altura - 1), altura // 2, fill="#464953")
    if limite:
        desenho.rounded_rectangle((0, 0, limite - 1, altura - 1), min(altura, limite) // 2, fill="#438AFE")
    arquivo = BytesIO()
    imagem.save(arquivo, format="PNG")
    arquivo.seek(0)
    return discord.File(arquivo, filename="progresso.png")


def painel_fila(player, pagina=0):
    painel = Painel("📋 Fila de músicas", f"**Agora** · {texto(player.atual.titulo[:150])}", timeout=300)
    if not player.fila:
        painel.secao("Fila vazia · Use `/music` para adicionar músicas.")
        return painel

    total = len(player.fila)
    paginas = (total + POR_PAGINA - 1) // POR_PAGINA
    pagina = min(max(pagina, 0), paginas - 1)
    inicio = pagina * POR_PAGINA
    linhas = [f"**A seguir · {total}**"]
    tamanho = 90
    for numero, faixa in enumerate(islice(player.fila, inicio, inicio + POR_PAGINA), inicio + 1):
        nome = texto(" ".join(faixa.titulo.split()))
        if len(nome) > tamanho:
            nome = nome[:tamanho - 1].rstrip("\\") + "…"
        duracao = f" · {tempo(faixa.duracao)}" if faixa.duracao else ""
        linhas.append(f"{numero}. {nome}{duracao}")
    painel.secao("\n".join(linhas))
    if paginas > 1:
        sessao = player.sessao

        def navegar(rotulo, destino):
            botao = ui.Button(label=rotulo, disabled=not 0 <= destino < paginas)

            async def clicar(interacao):
                try:
                    canal_de_voz(interacao)
                    if not player.atual or player.sessao != sessao:
                        raise ErroMusica("Esta fila já terminou.")
                    await interacao.response.edit_message(view=painel_fila(player, destino),
                                                          allowed_mentions=SEM_MENCOES)
                except ErroMusica as exc:
                    await aviso(interacao, str(exc))

            botao.callback = clicar
            return botao

        painel.secao(f"Página {pagina + 1} de {paginas}",
                     ui.ActionRow(navegar("Anterior", pagina - 1), navegar("Próxima", pagina + 1)))
    return painel


class Controles(Painel):
    def __init__(self, player, *, anexar=True):
        super().__init__("Reprodutor", "")
        self.player = player
        self.botoes = {}
        self.renderizar(anexar)

    def renderizar(self, anexar):
        player = self.player
        faixa = player.atual
        pausado = player.voz.is_paused()
        titulo = "⏸️ Em pausa" if pausado else "🎧 Tocando agora"
        nome = texto(faixa.titulo[:150])
        capa = None
        if faixa.video:
            nome = f"[{nome}]({faixa.video})"
            capa = f"https://i.ytimg.com/vi/{faixa.video.split('=')[-1]}/hqdefault.jpg"
        detalhes = f"**{nome}**\nPedido por <@{faixa.autor}> · {player.voz.channel.mention}"
        if faixa.spotify:
            detalhes += f"\n[Faixa no Spotify]({faixa.spotify}) · Áudio do YouTube"
        self.montar(titulo, detalhes, cor=AMARELO if pausado else AZUL, imagem=capa)
        self.base = self.cabecalho.content
        self.barra = None
        if faixa.duracao:
            self.base += f"\nDuração **{tempo(faixa.duracao)}** · "
            # Fora da seção com a capa, a galeria usa toda a largura interna do cartão.
            if anexar:
                self.barra = ui.MediaGallery().add_item(
                    media="attachment://progresso.png", description="Progresso da música"
                )
            else:
                self.barra = ui.TextDisplay("")
            self.caixa.add_item(self.barra)
        else:
            self.base += "\n"
        self.atualizar_posicao()
        fila = player.fila
        resumo = f"**A seguir · {len(fila)}**" if fila else "Fila vazia · Use `/music` para adicionar músicas."
        for indice, item in enumerate(islice(fila, 3), start=1):
            resumo += f"\n{indice}. {texto(item.titulo[:75])}"
        self.secao(resumo)

        def botao(acao, emoji, rotulo, estilo=discord.ButtonStyle.secondary, desativado=False):
            # Preserve o objeto registrado no discord.py e seu custom_id durante toda a sessão.
            if acao in self.botoes:
                item = self.botoes[acao]
                item.emoji, item.label, item.style, item.disabled = emoji, rotulo, estilo, desativado
                return item
            item = ui.Button(emoji=emoji, label=rotulo, style=estilo, disabled=desativado)

            async def clicar(interacao):
                await interacao.response.defer()
                try:
                    async with player.trava:
                        canal_de_voz(interacao)
                        if (player.painel is not self or not player.atual or player.saindo
                                or not player.voz or not player.voz.is_connected()):
                            raise ErroMusica("Este painel mudou. Use os controles da mensagem atualizada.")
                        if acao == "fila":
                            await interacao.followup.send(
                                view=painel_fila(player), ephemeral=True, allowed_mentions=SEM_MENCOES
                            )
                            return
                        await player.controlar(acao)
                        await player.atualizar()
                except ErroMusica as exc:
                    await aviso(interacao, str(exc))
                except Exception:
                    log.exception("Erro no controle %s do servidor %s", acao, player.servidor.id)
                    await aviso(interacao, "Não consegui concluir essa ação. Tente de novo.")
            item.callback = clicar
            self.botoes[acao] = item
            return item

        self.secao(
            ui.ActionRow(
                botao("voltar", "⏪", "10 s"),
                botao("avancar", "⏩", "10 s"),
            ),
            ui.ActionRow(
                botao("pausa", "▶️" if pausado else "⏸️", "Retomar" if pausado else "Pausar", discord.ButtonStyle.primary),
                botao("fila", "📋", "Fila"),
            ),
            ui.ActionRow(
                botao("anterior", "⏮️", "Anterior", desativado=not player.historico),
                botao("loop", "🔂", "Repetindo" if player.loop else "Repetir",
                      discord.ButtonStyle.success if player.loop else discord.ButtonStyle.secondary),
                botao("proxima", "⏭️", "Próxima", desativado=not fila),
            )
        )

    def atualizar_posicao(self):
        posicao = self.player.audio.posicao
        duracao = self.player.atual.duracao
        if duracao:
            posicao = min(posicao, duracao)
        conteudo = f"{self.base}Posição **{tempo(posicao)}**"
        if conteudo == self.cabecalho.content:
            return False
        self.cabecalho.content = conteudo
        self.posicao = posicao
        if isinstance(self.barra, ui.TextDisplay):
            cheios = 44 * posicao // duracao
            self.barra.content = "`" + "█" * cheios + "░" * (44 - cheios) + "`"
        return True

    def arquivos(self):
        if isinstance(self.barra, ui.MediaGallery):
            return [barra_progresso(self.posicao, self.player.atual.duracao)]
        return []


class FaixaIndisponivel(ErroMusica):
    """Falha da faixa que permite tentar a seguinte sem perder a sessão."""


class Player:
    def __init__(self, servidor):
        self.servidor = servidor
        self.trava = asyncio.Lock()
        self.edicao = asyncio.Lock()
        self.fila = deque()
        self.historico = deque(maxlen=HISTORICO)
        self.atual: Faixa | None = None
        self.audio: Audio | None = None
        self.loop = False
        self.painel = None
        self.mensagem = None
        self.relogio = None
        self.previa = None
        self.busca_previa = None
        self.sessao = 0
        self.saindo = False

    @property
    def voz(self):
        return self.servidor.voice_client

    async def conectar(self, canal):
        permissoes = canal.permissions_for(self.servidor.me)
        if not (permissoes.connect and permissoes.speak):
            raise ErroMusica("Preciso das permissões Conectar e Falar nesse canal.")
        if not self.voz:
            try:
                await canal.connect(self_deaf=True, timeout=20)
            except (TimeoutError, discord.DiscordException, RuntimeError, OSError) as exc:
                raise ErroMusica("Não consegui entrar no canal. Confira as permissões e as dependências de voz.") from exc
        if not self.voz or not self.voz.is_connected():
            raise ErroMusica("A conexão de voz ainda não está pronta. Tente de novo.")

    async def atualizar(self, canal=None, fim="Fila concluída"):
        async with self.edicao:
            await self._publicar(canal, fim)

    async def _publicar(self, canal, fim):
        if self.relogio:
            self.relogio.cancel()
            self.relogio = None
        destino = self.mensagem.channel if self.mensagem else canal
        anexar = bool(destino and destino.permissions_for(self.servidor.me).attach_files)
        if self.atual:
            if self.painel:
                self.painel.renderizar(anexar)
            else:
                self.painel = Controles(self, anexar=anexar)
        elif self.painel:
            self.painel.stop()
            self.painel = None
        painel = self.painel or Painel(fim, "Use `/music` para iniciar outra faixa.")
        if self.mensagem:
            try:
                await self.mensagem.edit(view=painel, attachments=self.painel.arquivos() if self.painel else [],
                                         allowed_mentions=SEM_MENCOES)
            except (discord.NotFound, discord.Forbidden):
                canal = canal or destino
                if self.painel:
                    self.painel.stop()
                    self.painel = Controles(self, anexar=canal.permissions_for(self.servidor.me).attach_files)
                self.mensagem = None
            except discord.HTTPException:
                log.warning("Falha temporária ao editar o painel no servidor %s", self.servidor.id)
        if self.painel and not self.mensagem and canal:
            try:
                self.mensagem = await canal.send(view=self.painel, files=self.painel.arquivos(),
                                                 allowed_mentions=SEM_MENCOES)
            except discord.HTTPException as exc:
                self.painel.stop()
                self.painel = None
                raise ErroMusica("Não consegui enviar o painel. Confira se posso enviar mensagens aqui.") from exc
        if not self.painel:
            self.mensagem = None
        elif self.mensagem and not self.voz.is_paused():
            self.relogio = asyncio.create_task(self._acompanhar_posicao())
        self._antecipar_proxima()

    async def _acompanhar_posicao(self):
        # Reutiliza os mesmos controles para não invalidar cliques durante a edição.
        proxima = time.monotonic() + INTERVALO_POSICAO
        while True:
            await asyncio.sleep(max(0, proxima - time.monotonic()))
            # Uma edição lenta da barra não deve bloquear a voz nem atrasar os cliques.
            agora = time.monotonic()
            proxima += INTERVALO_POSICAO
            if proxima <= agora:
                proxima = agora + INTERVALO_POSICAO
            if self.trava.locked() or self.edicao.locked():
                continue
            async with self.edicao:
                if not self.voz or not self.audio or not self.mensagem or self.voz.is_paused():
                    return
                if not self.painel.atualizar_posicao():
                    continue
                try:
                    await self.mensagem.edit(view=self.painel, attachments=self.painel.arquivos(),
                                             allowed_mentions=SEM_MENCOES)
                except (discord.NotFound, discord.Forbidden):
                    self.painel.stop()
                    self.painel = None
                    self.mensagem = None
                    return
                except discord.HTTPException:
                    log.warning("Falha ao atualizar posição no servidor %s", self.servidor.id)

    def _antecipar_proxima(self):
        # Só resolva o próximo link. O FFmpeg continua reservado à faixa em uso.
        proxima = self.fila[0] if self.atual and self.fila and not self.saindo else None
        if proxima is self.previa:
            return
        if self.busca_previa:
            self.busca_previa.cancel()
        self.previa = self.busca_previa = None
        if proxima and not proxima.url:
            self.previa = proxima
            self.busca_previa = asyncio.create_task(self._preparar_link(proxima))

    async def _preparar_link(self, faixa):
        try:
            return await self._resolver(faixa)
        except FaixaIndisponivel:
            return None  # Tente outra vez quando chegar a vez da faixa.

    async def _resolver(self, faixa):
        try:
            if faixa.video and (not faixa.url or time.monotonic() - faixa.obtida > 7200):
                renovada = await buscar(faixa.video, faixa.autor)
                renovada.spotify = faixa.spotify
                faixa = renovada
            elif not faixa.url and faixa.spotify:
                encontrada = await buscar(f"{faixa.titulo} official audio", faixa.autor, pesquisa=True)
                encontrada.spotify = faixa.spotify
                faixa = encontrada
        except ErroMusica as exc:
            raise FaixaIndisponivel(str(exc)) from exc
        return faixa

    async def tocar(self, faixa, inicio=0, pausado=False):
        evento = asyncio.get_running_loop()
        voz = self.voz
        await verificar_voz(voz, self.servidor.me)
        if faixa is self.previa:
            faixa = await self.busca_previa or faixa
            self.previa = self.busca_previa = None
        faixa = await self._resolver(faixa)
        try:
            audio = Audio(faixa, inicio)
        except (discord.ClientException, OSError, RuntimeError) as exc:
            raise ErroMusica("Não consegui iniciar o FFmpeg. Confira a instalação.") from exc

        def terminou(erro):
            evento.call_soon_threadsafe(asyncio.create_task, self.finalizar(audio, erro))

        # Só substitua a fonte atual após receber áudio da nova faixa.
        try:
            try:
                await audio.preparar()
            except ErroMusica as exc:
                raise FaixaIndisponivel(str(exc)) from exc
            await verificar_voz(voz, self.servidor.me)
        except BaseException:
            await asyncio.to_thread(audio.cleanup)
            raise
        voz.stop()
        try:
            voz.play(audio, after=terminou)
        except discord.ClientException as exc:
            audio.cleanup()
            raise ErroMusica("Falha ao iniciar o áudio no canal de voz.") from exc
        self.audio = audio
        self.atual = faixa
        if pausado:
            voz.pause()

    async def tocar_proxima(self, fila):
        while fila:
            # O comando /leave não precisa esperar a busca de uma lista inteira indisponível.
            if self.saindo:
                raise ErroMusica("A reprodução está sendo encerrada.")
            try:
                await self.tocar(fila[0])
            except FaixaIndisponivel:
                fila.popleft()
                continue
            fila.popleft()
            return
        raise ErroMusica("Nenhuma das músicas restantes está disponível para reprodução.")

    async def adicionar(self, faixas, canal):
        pendentes = deque(faixas)
        iniciou = self.atual is None
        if iniciou:
            if len(pendentes) == 1:
                await self.tocar(pendentes.popleft())
            else:
                await self.tocar_proxima(pendentes)
        self.fila.extend(pendentes)
        try:
            await self.atualizar(canal)
        except ErroMusica:
            for _ in pendentes:
                self.fila.pop()
            if iniciou:
                self.voz.stop()
                self.atual = self.audio = None
            raise
        return len(pendentes) + int(iniciou)

    async def finalizar(self, audio, erro):
        async with self.trava:
            # A fonte antiga também sinaliza o fim após uma troca ou salto de 10 s.
            if audio is not self.audio:
                return
            falhou = erro is not None or not audio.pacotes
            if falhou:
                log.warning("Falha de voz no servidor %s após %s pacotes (%s)",
                            self.servidor.id, audio.pacotes, type(erro).__name__ if erro else "sem áudio")
            if self.loop and not falhou:
                try:
                    await self.tocar(self.atual)
                except ErroMusica:
                    falhou = True
                else:
                    await self.atualizar()
                    return
            if not falhou:
                self.historico.append(self.atual)
            self.audio = self.atual = None
            if self.fila:
                try:
                    await self.tocar_proxima(self.fila)
                except ErroMusica:
                    falhou = True
            if not self.atual:
                self.loop = False
                self.historico.clear()
            await self.atualizar(fim="Falha ao reproduzir o áudio" if falhou else "Fila concluída")

    async def controlar(self, acao):
        if acao == "pausa":
            if self.voz.is_paused():
                self.voz.resume()
            else:
                self.voz.pause()
        elif acao == "loop":
            self.loop = not self.loop
        elif acao in ("voltar", "avancar"):
            posicao = max(0, self.audio.posicao + (10 if acao == "avancar" else -10))
            if self.atual.duracao and posicao >= self.atual.duracao:
                raise ErroMusica("Faltam 10 segundos ou menos para o fim da faixa.")
            await self.tocar(self.atual, posicao, self.voz.is_paused())
        elif acao == "anterior" and self.historico:
            anterior = self.atual
            await self.tocar(self.historico[-1])
            self.historico.pop()
            self.fila.appendleft(anterior)
        elif acao == "proxima" and self.fila:
            anterior = self.atual
            try:
                await self.tocar_proxima(self.fila)
            except ErroMusica:
                await self.atualizar()
                raise
            self.historico.append(anterior)

    async def limpar(self):
        self.sessao += 1
        self.fila.clear()
        self.historico.clear()
        self.loop = False
        self.audio = self.atual = None
        await self.atualizar(fim="Reprodução encerrada")


players: dict[int, Player] = {}


def obter(servidor):
    if servidor.id not in players:
        players[servidor.id] = Player(servidor)
    return players[servidor.id]


@app_commands.command(description="Entra no seu canal de voz")
@app_commands.guild_only()
async def join(interact: discord.Interaction):
    await interact.response.defer(ephemeral=True, thinking=True)
    player = obter(interact.guild)
    try:
        async with player.trava:
            canal = canal_de_voz(interact)
            await player.conectar(canal)
            await verificar_voz(player.voz, interact.guild.me)
            if player.atual:
                await player.atualizar(interact.channel)
    except ErroMusica as exc:
        return await aviso(interact, str(exc))
    await interact.followup.send(view=Painel("Conectado", f"{canal.mention} · Use `/music` para tocar.", cor=VERDE), ephemeral=True)


@app_commands.command(description="Toca ou enfileira uma música, um arquivo ou uma lista pública")
@app_commands.guild_only()
@app_commands.describe(song="Nome da música, vídeo do YouTube ou faixa do Spotify",
                       file="Arquivo de áudio em MP3, OGG, WAV, M4A ou FLAC",
                       playlist="Lista pública do YouTube ou Spotify com até 100 músicas por pedido")
@app_commands.checks.cooldown(1, 3, key=lambda i: (i.guild_id, i.user.id))
async def music(interact: discord.Interaction, song: app_commands.Range[str, 1, 300] = None,
                file: discord.Attachment = None, playlist: app_commands.Range[str, 1, 1000] = None):
    await interact.response.defer(ephemeral=True, thinking=True)
    player = obter(interact.guild)
    sessao = player.sessao
    try:
        canal = canal_de_voz(interact)
        if sum(bool(campo) for campo in (song, file, playlist)) != 1:
            raise ErroMusica("Escolha apenas um campo por pedido. Use `song`, `file` ou `playlist`.")
        if not interact.app_permissions.send_messages:
            raise ErroMusica("Preciso de permissão para enviar o painel neste canal de texto.")
        autor = interact.user.id
        lista = await importar_playlist(playlist, autor) if playlist else None
        if lista:
            faixas = lista.faixas
        else:
            faixas = [await do_anexo(file, autor) if file else await buscar(song, autor)]
        async with player.trava:
            if sessao != player.sessao or canal != canal_de_voz(interact):
                raise ErroMusica("O canal ou a sessão mudou durante a busca. Faça o pedido novamente.")
            await player.conectar(canal)
            iniciou = player.atual is None
            adicionadas = await player.adicionar(faixas, interact.channel)
            if lista:
                titulo = "Lista adicionada"
                quantidade = "1 música adicionada" if adicionadas == 1 else f"{adicionadas} músicas adicionadas"
                resumo = f"**{texto(lista.nome[:150])}**\n{quantidade} · {len(player.fila)} na fila"
                ignoradas = lista.ignoradas + len(faixas) - adicionadas
                if ignoradas:
                    resumo += f"\nItens indisponíveis ou incompatíveis · {ignoradas}"
                if lista.aviso:
                    resumo += f"\n{lista.aviso}"
            else:
                titulo = "Reprodução iniciada" if iniciou else f"Na fila · posição {len(player.fila)}"
                resumo = texto(faixas[0].titulo[:150])
            resumo += f"\n[Abrir painel]({player.mensagem.jump_url})"
            ouvinte = interact.user.voice
            if ouvinte and ouvinte.deaf:
                resumo += "\n⚠️ O servidor desativou sua audição. Peça ajuda a um moderador."
            elif ouvinte and ouvinte.self_deaf:
                resumo += "\n⚠️ Sua audição está desativada. Clique no ícone de fones no Discord para ouvir."
    except ErroMusica as exc:
        return await aviso(interact, str(exc))
    await interact.followup.send(view=Painel(titulo, resumo, cor=VERDE), ephemeral=True, allowed_mentions=SEM_MENCOES)


@music.error
async def erro_musica(interact, erro):
    if isinstance(erro, app_commands.CommandOnCooldown):
        return await aviso(interact, "Espere alguns segundos antes de pedir outra música.")
    raise erro


@app_commands.command(description="Encerra a reprodução, limpa a fila e sai do canal")
@app_commands.guild_only()
async def leave(interact: discord.Interaction):
    await interact.response.defer(ephemeral=True, thinking=True)
    player = obter(interact.guild)
    try:
        canal_de_voz(interact)
        if not player.voz:
            raise ErroMusica("Não estou em um canal de voz.")
        player.saindo = True
        try:
            async with player.trava:
                canal_de_voz(interact)
                voz = player.voz
                if not voz:
                    raise ErroMusica("Já saí do canal de voz.")
                voz.stop()
                await player.limpar()
                await voz.disconnect(force=True)
        finally:
            player.saindo = False
    except ErroMusica as exc:
        return await aviso(interact, str(exc))
    await interact.followup.send(view=Painel("Desconectado", "Saí do canal e limpei a fila."), ephemeral=True)


async def on_voice_state_update(member, before, after):
    if member != member.guild.me or not before.channel or after.channel:
        return
    player = players.get(member.guild.id)
    if player:
        async with player.trava:
            if not player.voz or not player.voz.is_connected():
                await player.limpar()


async def on_guild_remove(guild):
    player = players.pop(guild.id, None)
    if player:
        async with player.trava:
            await player.limpar()
