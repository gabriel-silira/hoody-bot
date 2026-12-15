import asyncio
from datetime import timedelta

import discord
from discord import app_commands, ui

from paineis import AMARELO, AZUL, SEM_MENCOES, VERDE, VERMELHO, Painel, aviso, texto

MAX_MINUTOS = 28 * 24 * 60
PERMISSOES = {
    "ban": "ban_members",
    "unban": "ban_members",
    "kick": "kick_members",
    "timeout": "moderate_members",
}


def impedimento(servidor, autor, alvo, acao, minutos=None):
    bot = servidor.me
    permissao = PERMISSOES[acao]
    if not autor or not getattr(autor.guild_permissions, permissao):
        return "Você não tem permissão para realizar essa ação."
    if not bot or not getattr(bot.guild_permissions, permissao):
        return "Falta a permissão de moderação correspondente no cargo do Hoody."
    if acao == "unban":
        # Um usuário banido está fora do servidor e não tem cargos para comparar.
        return None
    if alvo.id in (autor.id, bot.id, servidor.owner_id):
        return "Você não pode selecionar a si mesmo, o Hoody ou o dono do servidor."
    if autor.id != servidor.owner_id and autor.top_role <= alvo.top_role:
        return "Seu cargo precisa estar acima do cargo do membro."
    if bot.top_role <= alvo.top_role:
        return "O cargo do Hoody precisa estar acima do cargo do membro."
    if acao == "timeout":
        if not 0 <= minutos <= MAX_MINUTOS:
            return "Use de 0 a 40.320 minutos (28 dias)."
        if alvo.guild_permissions.administrator:
            return "Administradores não podem receber um timeout."


class Confirmacao(Painel):
    def __init__(self, pedido, alvo, motivo, acao, minutos):
        self.pedido = pedido
        self.alvo = alvo
        self.acao = acao
        self.timeout_original = alvo.timed_out_until if acao == "timeout" else None
        self.motivo = motivo
        self.minutos = minutos
        self.encerrada = False
        if acao == "ban":
            titulo, self.resultado, self.cor = "Banir", "Banimento aplicado", VERMELHO
        elif acao == "kick":
            titulo, self.resultado, self.cor = "Expulsar", "Membro expulso", VERMELHO
        elif acao == "unban":
            titulo, self.resultado, self.cor = "Desbanir", "Banimento removido", VERDE
        elif minutos == 0:
            titulo, self.resultado, self.cor = "Remover timeout", "Timeout removido", VERDE
        else:
            titulo, self.resultado, self.cor = "Aplicar timeout", "Timeout aplicado", AZUL

        pessoa = "Usuário" if acao == "unban" else "Membro"
        campo = {"unban": "Motivo do desbanimento", "kick": "Motivo da expulsão"}.get(acao, "Motivo")
        self.resumo = f"**{pessoa}** · {alvo.mention} ({alvo.id})"
        if minutos:
            self.resumo += f"\n**Duração** · {minutos} min"
        self.resumo += f"\n**{campo}** · {texto(motivo)}"
        if acao == "ban":
            self.resumo += "\n**Exclusão de mensagens** · Últimas 24 horas"
        self.avatar = alvo.display_avatar.url
        super().__init__(f"{titulo}?", self.resumo, cor=AMARELO, imagem=self.avatar, timeout=60)
        desfazer = acao == "unban" or (acao == "timeout" and minutos == 0)
        confirmar = ui.Button(label=titulo, style=discord.ButtonStyle.success if desfazer else discord.ButtonStyle.danger)
        cancelar = ui.Button(label="Cancelar")
        confirmar.callback = self.confirmar
        cancelar.callback = self.cancelar
        self.secao("-# Só você pode confirmar. Este pedido expira em 60 segundos.", ui.ActionRow(confirmar, cancelar))

    async def interaction_check(self, interacao):
        if interacao.user.id != self.pedido.user.id:
            await aviso(interacao, "Somente quem solicitou a ação pode confirmar ou cancelar.")
            return False
        if self.encerrada:
            await aviso(interacao, "Este pedido já foi encerrado.")
            return False
        self.encerrada = True
        self.stop()
        return True

    async def on_timeout(self):
        if not self.encerrada:
            self.encerrada = True
            try:
                await self.pedido.edit_original_response(view=Painel("Pedido expirado", "Nenhuma ação foi aplicada."))
            except discord.HTTPException:
                pass

    async def cancelar(self, interacao):
        await interacao.response.edit_message(view=Painel("Pedido cancelado", "Nenhuma ação foi aplicada."))

    async def confirmar(self, interacao):
        await interacao.response.defer()
        servidor = interacao.guild
        try:
            if self.acao == "unban":
                autor = await servidor.fetch_member(interacao.user.id)
                alvo = self.alvo
            else:
                autor, alvo = await asyncio.gather(
                    servidor.fetch_member(interacao.user.id), servidor.fetch_member(self.alvo.id)
                )
            erro = impedimento(servidor, autor, alvo, self.acao, self.minutos)
            if not erro and self.acao == "timeout" and alvo.timed_out_until != self.timeout_original:
                erro = "O timeout mudou desde o pedido. Confira o estado atual e tente novamente."
            if not erro:
                if self.acao == "ban":
                    await alvo.ban(reason=self.motivo, delete_message_seconds=86400)
                elif self.acao == "kick":
                    await alvo.kick(reason=self.motivo)
                elif self.acao == "unban":
                    try:
                        await servidor.unban(alvo, reason=self.motivo)
                    except discord.NotFound:
                        erro = "Não encontrei um banimento ativo para esse usuário."
                else:
                    duracao = timedelta(minutes=self.minutos) if self.minutos else None
                    await alvo.timeout(duracao, reason=self.motivo)
        except discord.NotFound:
            erro = "Um dos membros já saiu do servidor."
        except discord.Forbidden:
            erro = "O Discord negou a ação. Confira as permissões e a hierarquia de cargos."
        except discord.HTTPException:
            erro = "Não consegui confirmar o resultado no Discord. Confira o membro antes de tentar de novo."
        if erro:
            await interacao.edit_original_response(view=Painel("Falha na moderação", erro, cor=AMARELO))
            return

        painel = Painel(self.resultado, self.resumo, cor=self.cor, imagem=self.avatar)
        painel.secao(f"**Moderador** · {autor.mention}")
        await interacao.edit_original_response(view=Painel(self.resultado, "Ação concluída.", cor=VERDE))
        await interacao.followup.send(view=painel, ephemeral=False, allowed_mentions=SEM_MENCOES)


async def solicitar(interacao, alvo, motivo, acao, minutos=None):
    erro = impedimento(interacao.guild, interacao.user, alvo, acao, minutos)
    if erro:
        return await aviso(interacao, erro)
    painel = Confirmacao(interacao, alvo, motivo.strip() or "Não especificado", acao, minutos)
    await interacao.response.send_message(view=painel, ephemeral=True, allowed_mentions=SEM_MENCOES)


@app_commands.command(description="Confirma e aplica um banimento")
@app_commands.guild_only()
@app_commands.default_permissions(ban_members=True)
@app_commands.checks.has_permissions(ban_members=True)
@app_commands.describe(member="Membro a banir", reason="Motivo do banimento")
async def ban(interact: discord.Interaction, member: discord.Member,
              reason: app_commands.Range[str, 1, 512] = "Não especificado"):
    await solicitar(interact, member, reason, "ban")


@app_commands.command(description="Remove o banimento de um usuário após confirmação")
@app_commands.guild_only()
@app_commands.default_permissions(ban_members=True)
@app_commands.checks.has_permissions(ban_members=True)
@app_commands.describe(user="Usuário a desbanir", reason="Motivo do desbanimento")
async def unban(interact: discord.Interaction, user: discord.User,
                reason: app_commands.Range[str, 1, 512] = "Não especificado"):
    await solicitar(interact, user, reason, "unban")


@app_commands.command(description="Expulsa um membro sem bani-lo após confirmação")
@app_commands.guild_only()
@app_commands.default_permissions(kick_members=True)
@app_commands.checks.has_permissions(kick_members=True)
@app_commands.describe(member="Membro a expulsar", reason="Motivo da expulsão")
async def kick(interact: discord.Interaction, member: discord.Member,
               reason: app_commands.Range[str, 1, 512] = "Não especificado"):
    await solicitar(interact, member, reason, "kick")


@app_commands.command(description="Aplica ou remove um timeout após confirmação")
@app_commands.guild_only()
@app_commands.default_permissions(moderate_members=True)
@app_commands.checks.has_permissions(moderate_members=True)
@app_commands.describe(
    member="Membro que vai receber o timeout ou sair dele",
    minutes="De 1 a 40.320 minutos ou 0 para remover o timeout",
    reason="Motivo para aplicar ou remover o timeout",
)
async def timeout(interact: discord.Interaction, member: discord.Member,
                  minutes: app_commands.Range[int, 0, MAX_MINUTOS],
                  reason: app_commands.Range[str, 1, 512] = "Não especificado"):
    await solicitar(interact, member, reason, "timeout", minutes)


@ban.error
@kick.error
@unban.error
@timeout.error
async def erro_moderacao(interacao, erro):
    if isinstance(erro, app_commands.MissingPermissions):
        return await aviso(interacao, "Você não tem permissão para realizar essa ação.")
    raise erro
