import discord
from discord.ext import commands
from dotenv import load_dotenv
import os
from piadas import piadas_p
from infos import infos_b
from paineis import Painel, SEM_MENCOES

import cartoes
import moderacao
import musica
import relogio

intents = discord.Intents.all()
intents.message_content = True
intents.members = True

class Hoody(commands.Bot):
    async def setup_hook(self):
        self.add_view(central_ajuda())
        await cartoes.carregar_icones(self)
        print("Ícones do /dev disponíveis ·", ", ".join(k for k, v in cartoes.ICONES.items() if isinstance(v, discord.Emoji)))
        sincronizados = await self.tree.sync()
        print(f"{len(sincronizados)} comandos sincronizados")


bot = Hoody(command_prefix=".", intents=intents, help_command=None)
for comando in (moderacao.ban, moderacao.unban, moderacao.kick, moderacao.timeout,
                musica.join, musica.music, musica.leave):
    bot.tree.add_command(comando)
bot.add_listener(musica.on_voice_state_update)
bot.add_listener(musica.on_guild_remove)


@bot.event
async def on_ready():
    print(f"Hoody conectado como {bot.user}")
    print(f"Voz · discord.py {discord.__version__} · davey {musica.DAVEY}")


@bot.tree.command(description="Receba uma saudação do Hoody")
async def hoody(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.boas_vindas(interact), allowed_mentions=SEM_MENCOES)


@bot.tree.command(name="coinflip", description="Sorteia cara ou coroa")
async def moeda(interact: discord.Interaction):
    await cartoes.jogar(interact)


@bot.tree.command(description="Rola um dado de 6 lados")
async def d6(interact: discord.Interaction):
    await cartoes.jogar(interact, 6)


@bot.tree.command(description="Rola um dado de 20 lados")
async def d20(interact: discord.Interaction):
    await cartoes.jogar(interact, 20)


@bot.tree.command(description="Rola um dado de 100 lados")
async def d100(interact: discord.Interaction):
    await cartoes.jogar(interact, 100)


@bot.command(name="piada", hidden=True)
async def piada(ctx):
    await ctx.send("carrascosa")


@bot.tree.command(name="piadas", description="Exclusivo do Hoody · Conta uma piada aleatória da nossa coleção")
async def piadas(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.colecao(interact, piadas_p, piadas=True),
                                         allowed_mentions=SEM_MENCOES)


@bot.tree.command(name="dev", description="Mostra quem criou o Hoody")
async def criador(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.desenvolvedor())


@bot.tree.command(description="Mostra o endereço do site do Hoody")
async def site(interact: discord.Interaction):
    await cartoes.enviar_site(interact)


@bot.tree.command(name="servers", description="Mostra em quantos servidores o Hoody está presente")
async def servidores(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.servidores(interact.client))


@bot.tree.command(name="info", description="Mostra uma curiosidade sobre o Hoody")
async def curiosidade(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.colecao(interact, infos_b), allowed_mentions=SEM_MENCOES)


@bot.tree.command(name="ping", description="Mostra a latência do Hoody em milissegundos")
async def latencia(interact: discord.Interaction):
    await interact.response.send_message(view=cartoes.latencia(interact))


@bot.tree.command(name="date", description="Mostra a data de hoje no horário de Brasília")
async def data(interact: discord.Interaction):
    await interact.response.send_message(view=relogio.painel_data())


@bot.tree.command(name="time", description="Mostra o horário de Brasília ao vivo por 5 minutos")
async def hora(interact: discord.Interaction):
    await relogio.iniciar(interact)


CATEGORIAS_AJUDA = {
    "moderacao": ("🛡️ Moderação", ("ban", "unban", "kick", "timeout")),
    "musica": ("🎧 Música", ("join", "music", "leave")),
    "entretenimento": ("🎲 Entretenimento", ("hoody", "coinflip", "d6", "d20", "d100", "piadas")),
    "utilidades": ("🧰 Utilidades", ("help", "site", "dev", "servers", "info", "ping", "date", "time")),
}

EXEMPLOS_AJUDA = {
    "ban": "`/ban member:@usuário reason:ameaças`",
    "unban": "`/unban user:@usuário reason:recurso aceito`",
    "kick": "`/kick member:@usuário reason:ofensas`",
    "timeout": "`/timeout member:@usuário minutes:5 reason:mensagens repetidas`",
    "music": (
        "Escolha **um campo por pedido**.\n\n"
        "**`song`** · Digite o nome da música ou cole o link de um vídeo do YouTube ou de uma faixa do Spotify.\n"
        "`/music song:nome da música`\n\n"
        "**`file`** · Anexe um arquivo de áudio em MP3, OGG, WAV, M4A ou FLAC pelo Discord.\n"
        "`/music file:arquivo.mp3`\n\n"
        "**`playlist`** · Cole o link de uma lista pública do YouTube ou Spotify. "
        "O Hoody considera as primeiras 100 músicas.\n"
        "`/music playlist:<link da playlist>`"
    ),
}

DICAS_AJUDA = {
    "moderacao": (
        "Você tem 60 segundos para confirmar ou cancelar no painel privado.\n"
        "Para remover um timeout, use:\n"
        "`/timeout member:@usuário minutes:0`"
    ),
    "musica": (
        "O áudio das faixas do Spotify vem do YouTube.\n\n"
        "Use o painel para pausar, retomar, avançar ou voltar 10 segundos, trocar de faixa ou repetir a música. "
        "Toque em **📋 Fila** para consultar a lista em privado."
    ),
}


def detalhes_ajuda(categoria):
    titulo, nomes = CATEGORIAS_AJUDA[categoria]
    linhas = []
    for nome in nomes:
        comando = bot.tree.get_command(nome)
        linha = f"**/{nome}** · {comando.description}"
        if nome in EXEMPLOS_AJUDA:
            linha += f"\n{EXEMPLOS_AJUDA[nome]}"
        linhas.append(linha)
    painel = Painel(titulo, "\n\n".join(linhas))
    if categoria in DICAS_AJUDA:
        painel.secao(DICAS_AJUDA[categoria])
    return painel


def central_ajuda(*, timeout=None):
    total = sum(len(nomes) for _, nomes in CATEGORIAS_AJUDA.values())
    painel = Painel("📘 Central de ajuda",
                    f"**{total} comandos** · Toque em **Detalhes** para ver as instruções em privado.",
                    timeout=timeout)
    for categoria, (titulo, nomes) in CATEGORIAS_AJUDA.items():
        # O Discord guarda este identificador nos botões de mensagens já enviadas.
        id_botao = "informacoes" if categoria == "utilidades" else categoria
        botao = discord.ui.Button(label="Detalhes", custom_id=f"hoody:ajuda:{id_botao}")

        async def abrir(clique, chave=categoria):
            await clique.response.send_message(view=detalhes_ajuda(chave), ephemeral=True,
                                               allowed_mentions=SEM_MENCOES)

        botao.callback = abrir
        comandos = " ".join(f"`/{nome}`" for nome in nomes)
        painel.secao(discord.ui.Section(f"### {titulo}\n{comandos}", accessory=botao))
    return painel


@bot.tree.command(name="help", description="Mostra todos os comandos e como usá-los")
async def ajuda(interact: discord.Interaction):
    # Após 5 minutos, a central registrada em setup_hook assume os cliques desta mensagem.
    await interact.response.send_message(view=central_ajuda(timeout=300), allowed_mentions=SEM_MENCOES)


if __name__ == "__main__":
    load_dotenv()
    token = os.getenv("TOKEN")
    if not token:
        raise SystemExit("Defina TOKEN no arquivo bot/.env antes de iniciar o Hoody.")
    bot.run(token)
