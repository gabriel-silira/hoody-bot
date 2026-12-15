"""Lê a ordem e os metadados da lista sem abrir um stream por música."""

import asyncio
import re
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

import aiohttp
import yt_dlp

from audio import ErroMusica, Faixa, embed_spotify, link_spotify

LIMITE_PLAYLIST = 100
AVISO_LIMITE = f"O Hoody considera apenas as primeiras {LIMITE_PLAYLIST} músicas de cada lista."


@dataclass
class Playlist:
    nome: str
    faixas: list[Faixa]
    ignoradas: int = 0
    aviso: str = ""


def link_youtube(entrada):
    entrada = entrada.strip().strip("<>")
    url = urlsplit(entrada if "://" in entrada else "//" + entrada)
    if url.scheme not in ("", "https", "http") or url.netloc.lower() not in {
        "youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com", "youtu.be",
    }:
        raise ErroMusica("Use um link de lista do YouTube ou do Spotify.")
    codigo = parse_qs(url.query).get("list", [""])[0]
    if not re.fullmatch(r"[A-Za-z0-9_-]{2,100}", codigo):
        raise ErroMusica("O link do YouTube precisa conter o código da lista (list=…).")
    if codigo.startswith("RD") or codigo in ("LL", "WL"):
        raise ErroMusica("Escolha uma lista compartilhável com ordem fixa. Listas automáticas e pessoais não são aceitas.")
    return "https://www.youtube.com/playlist?list=" + codigo


def _youtube(link, autor):
    opcoes = {
        "extract_flat": "in_playlist", "skip_download": True, "quiet": True,
        "no_warnings": True, "cachedir": False, "socket_timeout": 12,
        "retries": 1, "extractor_retries": 1, "playlistend": LIMITE_PLAYLIST,
    }
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        dados = ydl.extract_info(link, download=False)
        if dados.get("availability") not in (None, "public"):
            raise ErroMusica("Use uma lista pública do YouTube.")
        lista = Playlist(dados.get("title") or "Lista do YouTube", [])
        for indice, item in enumerate(dados.get("entries") or ()):
            if indice >= LIMITE_PLAYLIST:
                break
            if (not item or not re.fullmatch(r"[\w-]{11}", item.get("id") or "", re.ASCII)
                    or item.get("availability") in {"private", "premium_only", "subscriber_only", "needs_auth"}
                    or item.get("title") in {"[Private video]", "[Deleted video]"}
                    or item.get("live_status") in {"is_live", "is_upcoming"}):
                lista.ignoradas += 1
                continue
            video = "https://www.youtube.com/watch?v=" + item["id"]
            duracao = int(item["duration"]) if item.get("duration") else None
            lista.faixas.append(Faixa(item.get("title") or "Vídeo do YouTube", None, autor, duracao, video))
        total = dados.get("playlist_count")
        if isinstance(total, int):
            lista.ignoradas = max(lista.ignoradas, min(total, LIMITE_PLAYLIST) - len(lista.faixas))
        if len(lista.faixas) + lista.ignoradas >= LIMITE_PLAYLIST:
            lista.aviso = AVISO_LIMITE
    return lista


def _faixa_spotify(item, autor):
    if not item or item.get("is_local") or item.get("is_playable") is False or item.get("isPlayable") is False:
        return None
    codigo = re.fullmatch(r"spotify:track:([A-Za-z0-9]{22})", item.get("uri") or "")
    nome = item.get("title") or item.get("name")
    artistas = item.get("subtitle") or ", ".join(a["name"] for a in item.get("artists", []) if a.get("name"))
    if not codigo or not nome or not artistas:
        return None
    ms = item.get("duration_ms") or item.get("duration")
    titulo = " ".join(f"{artistas} - {nome}".split())
    return Faixa(titulo, None, autor, round(ms / 1000) if ms else None,
                 spotify="https://open.spotify.com/track/" + codigo[1])


async def _spotify(link, autor):
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), raise_for_status=True) as sessao:
        try:
            link, entidade, _ = await embed_spotify(sessao, link, "playlist")
            if not entidade:
                # O player às vezes devolve uma página vazia (HTTP 200) para uma lista pública válida.
                await asyncio.sleep(0.5)
                link, entidade, _ = await embed_spotify(sessao, link, "playlist")
        except aiohttp.ClientResponseError as exc:
            if exc.status == 429:
                raise ErroMusica("O Spotify limitou as consultas. Aguarde um pouco e tente de novo.") from exc
            if exc.status not in (401, 403, 404):
                raise ErroMusica("O Spotify não respondeu normalmente. Tente mais tarde.") from exc
            entidade = None
        if not link.startswith("https://open.spotify.com/playlist/"):
            raise ErroMusica("Copie o link completo da lista no Spotify.")
        itens = (entidade or {}).get("trackList")
        if (not isinstance(itens, list) or entidade.get("isPrivate") or entidade.get("public") is False
                or entidade.get("isPublic") is False):
            raise ErroMusica("O Spotify não exibiu essa lista no modo público. "
                             "Confira se o link é de uma lista pública.")
        lista = Playlist(entidade.get("name") or "Lista do Spotify", [])
        if len(itens) >= LIMITE_PLAYLIST:
            lista.aviso = AVISO_LIMITE
        for item in itens[:LIMITE_PLAYLIST]:
            faixa = _faixa_spotify(item, autor)
            if faixa:
                lista.faixas.append(faixa)
            else:
                lista.ignoradas += 1
        return lista


_importacoes = asyncio.Semaphore(3)


async def importar_playlist(entrada, autor):
    try:
        async with _importacoes, asyncio.timeout(180):
            link = link_spotify(entrada, "playlist")
            if link:
                lista = await _spotify(link, autor)
            else:
                lista = await asyncio.to_thread(_youtube, link_youtube(entrada), autor)
    except (aiohttp.ClientConnectionError, TimeoutError) as exc:
        raise ErroMusica("A conexão com o serviço de música falhou. Tente novamente em alguns instantes.") from exc
    except (yt_dlp.utils.YoutubeDLError, aiohttp.ClientError, OSError, ValueError, KeyError, TypeError) as exc:
        raise ErroMusica("Não consegui ler a lista. Confira o link e se a lista está acessível.") from exc
    if not lista.faixas:
        raise ErroMusica("Essa lista está vazia ou não tem músicas disponíveis.")
    return lista
