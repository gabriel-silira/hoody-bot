"""Aplica números às faces projetadas de cada quadro do giro 3D."""

import json
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image

PASTA = Path(__file__).resolve().parent / "images" / "dados"
LARGURA, ALTURA = 198, 114


@lru_cache(maxsize=1)
def _numeros():
    # As dez primeiras linhas são azuis. As dez seguintes são prateadas.
    with Image.open(PASTA / "numeros.png") as atlas:
        return tuple(atlas.crop((x, y, x + LARGURA, y + ALTURA)).convert("RGBA")
                     for y in range(0, atlas.height, ALTURA) for x in range(0, atlas.width, LARGURA))


@lru_cache(maxsize=2)
def _modelo(lados):
    modelo = json.loads((PASTA / f"d{lados}.json").read_bytes())
    return (PASTA / f"d{lados}.gif").read_bytes(), modelo


def _numeracao(lados, valor):
    # A face de índice zero termina de frente. Cada valor aparece uma única vez.
    numeros = list(range(1, lados + 1))
    numeros[0], numeros[valor - 1] = valor, 1
    if lados == 20 and valor not in (1, lados):
        numeros[-1], numeros[-valor] = numeros[-valor], numeros[-1]
    return numeros


def _projetar(quadro, face, valor):
    indice, x, y, largura, altura, proporcao, a, b, c, d, e, f, g, h = face
    textura = _numeros()[valor - 1 + (100 if indice == 0 else 0)]
    # A matriz inversa leva cada pixel até as coordenadas locais da face.
    # Preserve a proporção do número mesmo quando ele tem três dígitos.
    largura_texto = 75 if valor < 10 else 129 if valor < 100 else LARGURA
    sy = max(ALTURA, largura_texto * proporcao)
    sx = sy / proporcao
    cx, cy = LARGURA / 2, ALTURA / 2
    # Projete em dobro para suavizar o contorno dos números nas faces inclinadas.
    matriz = ((sx*a + cx*g)/2, (sx*b + cx*h)/2, sx*c + cx,
              (sy*d + cy*g)/2, (sy*e + cy*h)/2, sy*f + cy, g/2, h/2)
    camada = textura.transform((largura*2, altura*2), Image.Transform.PERSPECTIVE, matriz,
                               Image.Resampling.BILINEAR)
    camada = camada.resize((largura, altura), Image.Resampling.LANCZOS)
    quadro.paste(camada, (x, y), camada)


@lru_cache(maxsize=8)
def animacao(lados, valor):
    """Devolve o GIF sem repetição e o PNG do último quadro, prontos para o Discord."""
    if lados not in (6, 20, 100) or not 1 <= valor <= lados:
        raise ValueError("Dado ou resultado inválido.")
    if lados == 6:
        # Cada resultado do D6 tem um ângulo de chegada próprio.
        gif = (PASTA / f"d6-{valor}.gif").read_bytes()
        png = BytesIO()
        with Image.open(BytesIO(gif)) as giro:
            giro.seek(giro.n_frames - 1)
            giro.convert("RGB").quantize(256).save(png, "PNG")
        return gif, png.getvalue()
    base, modelo = _modelo(lados)
    numeros = _numeracao(lados, valor)
    quadros = []
    duracoes = []
    with Image.open(BytesIO(base)) as giro:
        paleta = Image.new("P", (1, 1))
        paleta.putpalette(giro.getpalette())
        for i, faces in enumerate(modelo["quadros"]):
            giro.seek(i)
            duracoes.append(giro.info["duration"])
            if i == len(modelo["quadros"]) - 1:
                # A face parada usa mais tons para preservar o relevo em prata.
                paleta.putpalette(modelo["paleta_final"])
            quadro = giro.convert("RGB")
            for face in faces:
                _projetar(quadro, face, numeros[face[0]])
            quadros.append(quadro.quantize(palette=paleta, dither=Image.Dither.NONE))
    gif, png = BytesIO(), BytesIO()
    quadros[0].save(gif, "GIF", save_all=True, append_images=quadros[1:], optimize=True,
                    duration=duracoes, disposal=1)
    quadros[-1].save(png, "PNG")
    return gif.getvalue(), png.getvalue()
