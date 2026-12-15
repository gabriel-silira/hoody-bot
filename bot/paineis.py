import discord
from discord import ui

AZUL = 0x438AFE
VERDE = 0x27AE82
VERMELHO = 0xE34B53
AMARELO = 0xF2AE43
SEM_MENCOES = discord.AllowedMentions.none()


def texto(valor: str) -> str:
    return discord.utils.escape_markdown(discord.utils.escape_mentions(valor))


class Painel(ui.LayoutView):
    def __init__(self, titulo, corpo, *, cor=AZUL, imagem=None, timeout=None):
        super().__init__(timeout=timeout)
        self.montar(titulo, corpo, cor=cor, imagem=imagem)

    def montar(self, titulo, corpo, *, cor=AZUL, imagem=None):
        self.clear_items()
        self.cabecalho = ui.TextDisplay(f"## {titulo}\n{corpo}")
        topo = self.cabecalho
        if imagem:
            topo = ui.Section(topo, accessory=ui.Thumbnail(imagem))
        self.caixa = ui.Container(topo, accent_colour=cor)
        self.add_item(self.caixa)

    def secao(self, *itens):
        self.caixa.add_item(ui.Separator())
        for item in itens:
            self.caixa.add_item(ui.TextDisplay(item) if isinstance(item, str) else item)


async def aviso(interacao, mensagem):
    enviar = interacao.followup.send if interacao.response.is_done() else interacao.response.send_message
    await enviar(view=Painel("Atenção", mensagem, cor=AMARELO), ephemeral=True, allowed_mentions=SEM_MENCOES)
