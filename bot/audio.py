import asyncio
import json
import os
import re
import shutil
import tempfile
import time
import weakref
from dataclasses import dataclass, field
from html import unescape
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

import aiohttp
import discord
import imageio_ffmpeg
import mutagen
import yt_dlp


class ErroMusica(Exception):
    """Erro que pode ser exibido a quem pediu a música."""


@dataclass
class Faixa:
    titulo: str
    url: str | None
    autor: int
    duracao: int | None = None
    video: str | None = None
    obtida: float = field(default_factory=time.monotonic)
    local: bool = False
    spotify: str | None = None


def link_spotify(entrada: str, tipo="track") -> str | None:
    entrada = entrada.strip().strip("<>")
    if entrada.startswith(f"spotify:{tipo}:"):
        entrada = f"open.spotify.com/{tipo}/" + entrada.removeprefix(f"spotify:{tipo}:")
    aviso = ("Envie o link de uma lista pública do Spotify ou do YouTube." if tipo == "playlist" else
             "Envie o link de uma faixa do Spotify. Para tocar várias músicas, use o campo `playlist`.")
    if not re.match(r"^(?:https?://)?(?:open\.spotify\.com|spotify\.link)/", entrada, re.I):
        if entrada.startswith("spotify:"):
            raise ErroMusica(aviso)
        return None
    url = urlsplit(entrada if "://" in entrada else "//" + entrada)
    if url.netloc.lower() == "spotify.link" and re.fullmatch(r"/[a-zA-Z0-9_-]+/?", url.path):
        return "https://spotify.link" + url.path
    faixa = re.fullmatch(r"/(?:intl-[a-zA-Z-]+/)?(?:embed/)?" + tipo + r"/([a-zA-Z0-9]{22})/?", url.path)
    if not faixa:
        raise ErroMusica(aviso)
    return f"https://open.spotify.com/{tipo}/" + faixa[1]


async def embed_spotify(sessao, link, tipo):
    if link.startswith("https://spotify.link/"):
        async with sessao.get("https://open.spotify.com/oembed", params={"url": link},
                              allow_redirects=False) as resposta:
            dados = await resposta.json()
        link = link_spotify(dados.get("iframe_url", ""), tipo)
        if not link or not link.startswith(f"https://open.spotify.com/{tipo}/"):
            raise ErroMusica("Não reconheci o link curto. Copie o link completo no Spotify.")
    endereco = link.replace(f"/{tipo}/", f"/embed/{tipo}/")
    async with sessao.get(endereco, allow_redirects=False) as resposta:
        html = await resposta.text()
    script = re.search(r'<script\b[^>]*\bid="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    # O player do Spotify também responde HTTP 200 para páginas de erro sem "state".
    pagina = json.loads(script[1])["props"]["pageProps"] if script else {}
    entidade = (pagina.get("state") or {}).get("data", {}).get("entity")
    if not entidade and pagina.get("status") in (429, "429"):
        raise ErroMusica("O Spotify limitou as consultas. Aguarde um pouco e tente de novo.")
    return link, entidade, html


async def dados_spotify(link: str) -> tuple[str, str]:
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=10), raise_for_status=True) as sessao:
            link, entidade, html = await embed_spotify(sessao, link, "track")
        if entidade:
            artistas = ", ".join(a["name"] for a in entidade["artists"] if a.get("name"))
            titulo = entidade.get("title") or entidade.get("name")
            if artistas and titulo:
                return link, f"{artistas} - {titulo}"
        titulo = re.search(r"<title[^>]*>([^<]+?)\s*\|\s*Spotify</title>", html, re.I)
        if titulo and " - " in titulo[1]:
            return link, unescape(titulo[1]).strip()
    except (aiohttp.ClientError, TimeoutError, ValueError, KeyError, TypeError, AttributeError) as exc:
        raise ErroMusica("Não consegui consultar essa faixa no Spotify. Tente pelo nome e artista.") from exc
    raise ErroMusica("O Spotify não informou o nome e o artista. Tente pelo nome da música.")


def consulta(entrada: str) -> str:
    entrada = entrada.strip()
    if not entrada:
        raise ErroMusica("Informe o nome da música ou um link do YouTube.")
    if not re.match(r"^(?:https?://|//|(?:www\.|m\.|music\.)?youtube\.com/|youtu\.be/)", entrada, re.I):
        if "://" in entrada:
            raise ErroMusica("Use um vídeo do YouTube, uma faixa do Spotify ou pesquise pelo nome.")
        return "ytsearch1:" + entrada

    url = urlsplit(entrada if "://" in entrada or entrada.startswith("//") else "//" + entrada)
    partes = url.path.strip("/").split("/")
    video = ""
    if url.netloc.lower() == "youtu.be":
        video = partes[0]
    elif url.netloc.lower() in ("youtube.com", "www.youtube.com", "music.youtube.com", "m.youtube.com"):
        if url.path == "/watch":
            video = parse_qs(url.query).get("v", [""])[0]
        elif len(partes) == 2 and partes[0] in ("shorts", "embed", "live"):
            video = partes[1]
    if not re.fullmatch(r"[\w-]{11}", video, re.ASCII):
        raise ErroMusica("Envie um vídeo do YouTube, uma faixa do Spotify ou pesquise pelo nome.")
    return "https://www.youtube.com/watch?v=" + video


FORMATOS = {
    "audio/mpeg": ".mp3", "audio/mp3": ".mp3", "audio/ogg": ".ogg",
    "audio/wav": ".wav", "audio/x-wav": ".wav", "audio/mp4": ".m4a",
    "audio/x-m4a": ".m4a", "audio/flac": ".flac", "audio/x-flac": ".flac",
}


def duracao_anexo(caminho: Path) -> int | None:
    try:
        audio = mutagen.File(caminho)
        segundos = getattr(getattr(audio, "info", None), "length", 0)
        if segundos and segundos > 0:
            return max(1, round(segundos))
    except (mutagen.MutagenError, OSError, ValueError, OverflowError):
        # O FFmpeg ainda pode reproduzir arquivos sem metadados válidos.
        return None
    return None


async def do_anexo(arquivo: discord.Attachment, autor: int) -> Faixa:
    nome = arquivo.filename.strip()
    extensao = Path(nome).suffix.lower()
    if extensao not in FORMATOS.values():
        tipo = (arquivo.content_type or "").split(";")[0].strip().lower()
        extensao = FORMATOS.get(tipo)
    if not extensao:
        raise ErroMusica("Anexe um áudio em MP3, OGG, WAV, M4A ou FLAC.")

    # O Discord também usa URLs temporárias para anexos de comandos de barra.
    url = urlsplit(arquivo.url)
    if url.scheme != "https" or url.netloc.lower() not in {"cdn.discordapp.com", "media.discordapp.net"}:
        raise ErroMusica("Não reconheci a origem do anexo. Envie o arquivo diretamente pelo Discord.")
    try:
        dados = await asyncio.wait_for(arquivo.read(), timeout=60)
    except (discord.HTTPException, aiohttp.ClientError, OSError) as exc:
        raise ErroMusica("Não consegui ler o anexo no Discord. Reenvie o arquivo e tente novamente.") from exc
    if not dados:
        raise ErroMusica("O arquivo de áudio está vazio.")
    try:
        pasta = tempfile.TemporaryDirectory(prefix="hoody-audio-")
        caminho = Path(pasta.name) / ("faixa" + extensao)
        faixa = Faixa(nome, str(caminho), autor, local=True)
        # A fila, o histórico e o FFmpeg compartilham a mesma faixa.
        weakref.finalize(faixa, pasta.cleanup)
        await asyncio.to_thread(caminho.write_bytes, dados)
        faixa.duracao = await asyncio.to_thread(duracao_anexo, caminho)
    except OSError as exc:
        raise ErroMusica("Não consegui preparar o anexo no armazenamento temporário do bot.") from exc
    return faixa


def _extrair(entrada, autor, *, pesquisa=False):
    opcoes = {
        "format": "bestaudio[protocol=https]/best[protocol=https]",
        "quiet": True, "no_warnings": True, "noplaylist": True,
        "socket_timeout": 10, "retries": 1, "extractor_retries": 1,
        "cachedir": False, "js_runtimes": {"node": {}, "deno": {}},
    }
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        alvo = "ytsearch1:" + entrada if pesquisa else consulta(entrada)
        dados = ydl.extract_info(alvo, download=False)
    if dados and "entries" in dados:
        dados = next(iter(dados["entries"]), None)
    if not dados or not dados.get("url") or dados.get("is_live"):
        raise ErroMusica("Não encontrei uma faixa disponível. Escolha um vídeo gravado.")
    url = urlsplit(dados["url"])
    if url.scheme != "https" or not (url.hostname or "").endswith(".googlevideo.com"):
        raise ErroMusica("O YouTube não forneceu uma fonte de áudio compatível.")
    return Faixa(dados["title"], dados["url"], autor, int(dados["duration"]) if dados.get("duration") else None,
                 "https://www.youtube.com/watch?v=" + dados["id"])


_buscas = asyncio.Semaphore(3)


async def buscar(entrada, autor, *, pesquisa=False):
    try:
        async with _buscas:
            link = None if pesquisa else link_spotify(entrada)
            if link:
                link, nome = await dados_spotify(link)
                entrada = f"{nome} official audio"
            faixa = await asyncio.wait_for(
                asyncio.to_thread(_extrair, entrada, autor, pesquisa=pesquisa or bool(link)), timeout=45
            )
            faixa.spotify = link
            return faixa
    except (yt_dlp.utils.YoutubeDLError, TimeoutError, ValueError, KeyError, OSError) as exc:
        raise ErroMusica("Não consegui abrir essa música no YouTube. Tente outro vídeo ou anexe o áudio.") from exc


class Audio(discord.FFmpegOpusAudio):
    """Cada pacote Opus contém 20 ms. A contagem para enquanto a voz está pausada."""

    def __init__(self, faixa, inicio=0):
        self.inicio = inicio
        self.pacotes = 0
        self._primeiro = None
        # Mantém o arquivo disponível até o FFmpeg fechar, inclusive após um salto.
        self._faixa = faixa
        if faixa.local:
            antes = "-nostdin -protocol_whitelist file -format_whitelist mp3,ogg,wav,mov,flac"
        else:
            antes = (
                "-nostdin -protocol_whitelist https,tls,tcp -rw_timeout 15000000 "
                "-reconnect 1 -reconnect_streamed 1 -reconnect_delay_max 5"
            )
        if inicio:
            antes += f" -ss {int(inicio)}"
        with open(os.devnull, "wb") as erros:
            super().__init__(
                faixa.url, executable=shutil.which("ffmpeg") or imageio_ffmpeg.get_ffmpeg_exe(),
                before_options=antes, options="-map 0:a:0 -vn -frame_duration 20 -page_duration 20000", stderr=erros,
            )

    def _ler_opus(self):
        pacote = super().read()
        while pacote.startswith((b"OpusHead", b"OpusTags")):
            pacote = super().read()
        return pacote

    async def preparar(self):
        try:
            self._primeiro = await asyncio.wait_for(asyncio.to_thread(self._ler_opus), timeout=20)
        except TimeoutError as exc:
            raise ErroMusica("A fonte demorou demais para enviar áudio. Tente outra faixa.") from exc
        except (OSError, discord.oggparse.OggError) as exc:
            raise ErroMusica("Não consegui decodificar o áudio desta faixa.") from exc
        if not self._primeiro:
            if self.inicio:
                raise ErroMusica("Não consegui ir até essa posição na música.")
            if self._faixa.local:
                raise ErroMusica("O FFmpeg não encontrou áudio reproduzível no anexo. Confira o arquivo.")
            raise ErroMusica("O YouTube não forneceu áudio reproduzível. Tente outro vídeo ou anexe um MP3.")

    def read(self):
        pacote = self._primeiro or self._ler_opus()
        self._primeiro = None
        if pacote:
            self.pacotes += 1
        return pacote

    def cleanup(self):
        saida = getattr(self, "_stdout", None)
        super().cleanup()
        if saida:
            saida.close()
        self._faixa = None

    @property
    def posicao(self):
        return self.inicio + self.pacotes // 50
