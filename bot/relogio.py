import asyncio
import logging
from datetime import datetime, timedelta, timezone
from time import monotonic

import discord

from paineis import AZUL, VERDE, Painel, SEM_MENCOES, aviso

BRASILIA = timezone(timedelta(hours=-3), "Brasília")
DURACAO = 5 * 60
DIAS = ("Segunda-feira", "Terça-feira", "Quarta-feira", "Quinta-feira", "Sexta-feira", "Sábado", "Domingo")
MESES = ("janeiro", "fevereiro", "março", "abril", "maio", "junho",
         "julho", "agosto", "setembro", "outubro", "novembro", "dezembro")
ativos = {}
log = logging.getLogger(__name__)


def agora():
    return datetime.now(BRASILIA)


def painel_data():
    hoje = agora()
    extenso = f"{DIAS[hoje.weekday()]}, {hoje.day} de {MESES[hoje.month - 1]} de {hoje.year}."
    return Painel("📅 Data de hoje", f"# {hoje:%d/%m/%Y}\n{extenso}")


def painel_hora(concluido=False):
    estado = "✅ Concluído" if concluido else "🟢 Ao vivo por 5 minutos"
    titulo = "🕐 Última atualização" if concluido else "🕐 Horário atual"
    return Painel(titulo, f"# {agora():%H:%M:%S}\n🇧🇷 Horário de Brasília\n-# {estado}",
                  cor=AZUL if concluido else VERDE)


async def atualizar(interacao):
    # O tempo monotônico controla o prazo. Cada edição lê a hora real sem acumular atrasos.
    inicio = monotonic()
    proximo = 1
    try:
        while True:
            await asyncio.sleep(max(0, inicio + proximo - monotonic()))
            concluido = proximo >= DURACAO or monotonic() - inicio >= DURACAO
            try:
                await interacao.edit_original_response(view=painel_hora(concluido), allowed_mentions=SEM_MENCOES)
            except (discord.NotFound, discord.Forbidden):
                return
            except discord.HTTPException as erro:
                if erro.status < 500 or concluido:
                    log.warning("Não foi possível atualizar o relógio no canal %s (%s)", interacao.channel_id, erro.status)
                    return
            if concluido:
                return
            proximo = min(DURACAO, max(proximo + 1, int(monotonic() - inicio) + 1))
    finally:
        ativos.pop(interacao.channel_id, None)


async def iniciar(interacao):
    canal = interacao.channel_id
    if canal in ativos:
        return await aviso(interacao, "Já há um relógio ao vivo neste canal. Aguarde a conclusão para iniciar outro.")
    ativos[canal] = None
    try:
        await interacao.response.send_message(view=painel_hora(), allowed_mentions=SEM_MENCOES)
        ativos[canal] = asyncio.create_task(atualizar(interacao))
    except BaseException:
        ativos.pop(canal, None)
        raise
