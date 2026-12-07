"""Narração com Edge TTS, com o tempo de cada palavra para a legenda."""

import asyncio
import json
import subprocess


def duracao(arquivo):
    saida = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", arquivo],
        capture_output=True, text=True, check=True,
    ).stdout
    return float(json.loads(saida)["format"]["duration"])


async def _gerar(texto, voz, velocidade, mp3):
    import edge_tts

    comunicar = edge_tts.Communicate(texto, voz, rate=velocidade, boundary="WordBoundary")
    palavras = []
    with open(mp3, "wb") as f:
        async for parte in comunicar.stream():
            if parte["type"] == "audio":
                f.write(parte["data"])
            elif parte["type"] == "WordBoundary":
                inicio = parte["offset"] / 1e7
                palavras.append({"texto": parte["text"], "inicio": inicio,
                                 "fim": inicio + parte["duration"] / 1e7})
    return palavras


def tempos_estimados(texto, dur):
    """Divide a duração pelas palavras, proporcional ao tamanho (quando não há tempos reais)."""
    palavras = texto.split()
    total = sum(len(p) + 1 for p in palavras) or 1
    t, saida = 0.0, []
    for p in palavras:
        d = dur * (len(p) + 1) / total
        saida.append({"texto": p, "inicio": t, "fim": t + d})
        t += d
    return saida


def gerar_narracao(texto, voz, velocidade, mp3):
    """Devolve (palavras, duração). Lança erro se o Edge TTS falhar."""
    palavras = asyncio.run(_gerar(texto, voz, velocidade, mp3))
    dur = duracao(mp3)
    if not palavras:
        palavras = tempos_estimados(texto, dur)
    return palavras, dur
