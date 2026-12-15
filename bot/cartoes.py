import asyncio
import logging
import math
import random
from io import BytesIO
from pathlib import Path

import discord
from discord import ui

import dados
from paineis import AMARELO, AZUL, SEM_MENCOES, VERDE, VERMELHO, Painel, aviso, texto

SITE = "https://gabriel-silira.github.io/hoody-bot/site/"
GITHUB = "https://github.com/gabriel-silira"
IMAGENS = Path(__file__).resolve().parent / "images"
ICONES = {"github": "💻", "instagram": "📷"}
log = logging.getLogger(__name__)


async def carregar_icones(bot):
    try:
        existentes = {e.name: e for e in await bot.fetch_application_emojis()}
    except discord.HTTPException:
        log.warning("Não foi possível consultar os emojis do Hoody.")
        return
    for marca in ICONES:
        nome = f"hoody_{marca}"
        try:
            emoji = existentes.get(nome)
            if emoji is None:
                emoji = await bot.create_application_emoji(name=nome, image=(IMAGENS / f"{marca}.png").read_bytes())
            ICONES[marca] = emoji
            log.info("Ícone do Hoody disponível · %s", nome)
        except (discord.HTTPException, OSError):
            log.warning("Não foi possível carregar o ícone %s.", nome)


def link(rotulo, emoji, url):
    return ui.Button(label=rotulo, emoji=emoji, url=url)


def boas_vindas(interacao):
    nome = texto(interacao.user.display_name)
    painel = Painel(f"👋 Olá, {nome}!", "Eu sou o Hoody, um bot brasileiro feito para a sua comunidade.",
                    imagem=interacao.client.user.display_avatar.url)
    painel.secao(ui.ActionRow(link("Meu site", "🌐", SITE), link("Meus comandos", "📘", SITE + "comandos.html")))
    return painel


def desenvolvedor():
    painel = Painel("💻 Desenvolvedor", "**SLRDev**\nDiscord · `oliveira__.`", imagem=GITHUB + ".png?size=128")
    painel.secao(ui.ActionRow(
        link("GitHub", ICONES["github"], GITHUB),
        link("oliveiraslr", ICONES["instagram"], "https://www.instagram.com/oliveiraslr/"),
        link("WebNest", ICONES["instagram"], "https://www.instagram.com/webnest.br/"),
    ))
    return painel


async def enviar_site(interacao):
    painel = Painel("🌐 Site oficial do Hoody", "Conheça o Hoody e descubra o que ele pode fazer no seu servidor.")
    anexos = {}
    if interacao.app_permissions.attach_files:
        anexos["file"] = discord.File(IMAGENS / "Banner&Avatar.png", filename="hoody.png")
        painel.caixa.add_item(ui.MediaGallery().add_item(media="attachment://hoody.png", description="Banner do Hoody"))
    painel.secao(ui.ActionRow(link("Acessar site", "🌐", SITE), link("Ver comandos", "📘", SITE + "comandos.html")))
    await interacao.response.send_message(view=painel, allowed_mentions=SEM_MENCOES, **anexos)


def servidores(bot):
    total = len(bot.guilds)
    unidade = "servidor" if total == 1 else "servidores"
    painel = Painel("🌎 Servidores", f"Atualmente, o Hoody está presente em\n# {total} {unidade}")
    convite = discord.utils.oauth_url(bot.application_id)
    painel.secao(ui.ActionRow(link("Adicionar ao servidor", "➕", convite)))
    return painel


class PainelDoAutor(Painel):
    def __init__(self, pedido, titulo, corpo, rotulo, emoji, *, cor=AZUL, imagem=None):
        self.autor = pedido.user.id
        self.origem = pedido
        self.titulo = titulo
        super().__init__(titulo, corpo, cor=cor, imagem=imagem, timeout=300)
        self.botao = ui.Button(label=rotulo, emoji=emoji, style=discord.ButtonStyle.primary)
        self.botao.callback = self.atualizar
        self.secao(ui.ActionRow(self.botao))

    async def interaction_check(self, clique):
        if clique.user.id != self.autor:
            await aviso(clique, "Só quem usou o comando pode atualizar este painel.")
            return False
        return True

    async def on_timeout(self):
        self.botao.disabled = True
        try:
            await self.origem.edit_original_response(view=self, allowed_mentions=SEM_MENCOES)
        except discord.HTTPException:
            pass


class Repetivel(PainelDoAutor):
    def __init__(self, pedido, titulo, gerar, rotulo, emoji, *, imagem=None, rodape=None):
        self.gerar = gerar
        corpo, cor = gerar()
        super().__init__(pedido, titulo, corpo, rotulo, emoji, cor=cor, imagem=imagem)
        if rodape:
            self.caixa.add_item(ui.TextDisplay(f"-# {rodape}"))

    async def atualizar(self, clique):
        corpo, cor = self.gerar()
        self.cabecalho.content = f"## {self.titulo}\n{corpo}"
        self.caixa.accent_colour = cor
        await clique.response.edit_message(view=self, allowed_mentions=SEM_MENCOES)
        self.origem = clique


class Sorteio(PainelDoAutor):
    def __init__(self, pedido, lados=None):
        self.lados = lados
        self.midia = f"d{lados}" if lados else "moeda"
        self.jogadas = 0
        self.em_andamento = False
        if lados:
            super().__init__(pedido, f"🎲 Dado de {lados} lados", "", "Rolar novamente", "🎲")
        else:
            super().__init__(pedido, "🪙 Cara ou coroa", "", "Jogar novamente", "🔄")

    def animacao(self, anexar):
        contador = f"-# Jogada nº {self.jogadas + 1}"
        if anexar:
            painel = Painel(self.titulo, contador)
            painel.caixa.add_item(ui.MediaGallery().add_item(
                media=f"attachment://{self.midia}.gif", description="Dado girando" if self.lados else "Moeda girando"))
        else:
            acao = "Rolando o dado…" if self.lados else "Jogando a moeda…"
            painel = Painel(self.titulo, f"**{acao}**\n{contador}")
        botao = ui.Button(label="Rolando…" if self.lados else "Jogando…", emoji="⏳", disabled=True)
        painel.secao(ui.ActionRow(botao))
        # Somente o painel de resultado precisa receber interações.
        painel.stop()
        return painel

    def resultado(self, valor, anexar):
        contador = f"-# Jogada nº {self.jogadas}"
        cor = VERDE if valor == self.lados else AZUL
        self.montar(self.titulo, contador if anexar else f"# {valor}\n{contador}", cor=cor)
        if anexar:
            self.caixa.add_item(ui.MediaGallery().add_item(media=f"attachment://{self.midia}.png",
                                                          description=f"Resultado da jogada · {valor}"))
        self.secao(ui.ActionRow(self.botao))

    async def mostrar_giro(self, clique, gif):
        animacao = self.animacao(gif is not None)
        arquivos = [gif] if gif else []
        if self.jogadas:
            await clique.response.edit_message(view=animacao, attachments=arquivos, allowed_mentions=SEM_MENCOES)
        else:
            await clique.response.send_message(view=animacao, files=arquivos, allowed_mentions=SEM_MENCOES)

    async def atualizar(self, clique):
        if self.em_andamento:
            return await clique.response.defer()
        self.em_andamento = True
        try:
            anexar = clique.app_permissions.attach_files
            valor = random.randint(1, self.lados) if self.lados else random.choice(("Cara", "Coroa"))
            gif = None
            try:
                if anexar:
                    if self.lados:
                        giro, final = map(BytesIO, await asyncio.to_thread(dados.animacao, self.lados, valor))
                    else:
                        giro = IMAGENS / f"{valor.lower()}.gif"
                        final = IMAGENS / f"{valor.lower()}.png"
                    gif = discord.File(giro, filename=f"{self.midia}.gif")
                await self.mostrar_giro(clique, gif)
            except (discord.Forbidden, OSError):
                if not anexar or clique.response.is_done():
                    raise
                anexar = False
                await self.mostrar_giro(clique, None)
            self.origem = clique
            await asyncio.sleep(2.0)
            self.jogadas += 1
            self.resultado(valor, anexar)
            try:
                # A imagem final mantém a face sorteada mesmo se o cliente repetir o GIF.
                anexos = []
                if anexar:
                    anexos.append(discord.File(final, filename=f"{self.midia}.png"))
                await clique.edit_original_response(view=self, attachments=anexos, allowed_mentions=SEM_MENCOES)
            except discord.NotFound:
                self.stop()
            except (discord.HTTPException, OSError):
                self.resultado(valor, False)
                await clique.edit_original_response(view=self, attachments=[], allowed_mentions=SEM_MENCOES)
        finally:
            self.em_andamento = False


async def jogar(interacao, lados=None):
    await Sorteio(interacao, lados).atualizar(interacao)


def colecao(interacao, itens, *, piadas=False):
    anterior = None

    def sortear():
        nonlocal anterior
        opcoes = [item for item in itens if item != anterior]
        anterior = random.choice(opcoes or itens)
        return anterior, AZUL

    if piadas:
        return Repetivel(interacao, "😂 Piada do Hoody", sortear, "Outra piada", "😂", rodape="🇧🇷 Exclusivo do Hoody")
    return Repetivel(interacao, "💡 Você sabia?", sortear, "Outra curiosidade", "🔄",
                     imagem=interacao.client.user.display_avatar.url)


def latencia(interacao):
    def medir():
        valor = interacao.client.latency
        if not math.isfinite(valor):
            return "Aguardando a conexão com o Discord.", AMARELO
        ms = round(valor * 1000)
        if ms < 100:
            nivel, cor = "🟢 Excelente", VERDE
        elif ms < 200:
            nivel, cor = "🔵 Boa", AZUL
        elif ms < 300:
            nivel, cor = "🟡 Regular", AMARELO
        else:
            nivel, cor = "🔴 Alta", VERMELHO
        return f"# {ms} ms\n{nivel}", cor
    return Repetivel(interacao, "📡 Latência", medir, "Atualizar", "🔄")
