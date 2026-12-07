"""Arquivo de controle: o que já virou vídeo e qual música foi usada por último."""

import json
import random
from datetime import date, datetime
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PUBLICADOS = RAIZ / "dados" / "publicados.json"
MUSICAS_USADAS = RAIZ / "dados" / "musicas.json"
PASTA_MUSICAS = RAIZ / "musicas"
EXTENSOES_AUDIO = {".mp3", ".m4a", ".aac", ".wav", ".ogg"}


def _ler(caminho, padrao):
    try:
        return json.loads(caminho.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return padrao


def _gravar(caminho, dados):
    caminho.parent.mkdir(parents=True, exist_ok=True)
    caminho.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def precisa_de_video(imovel, dias_para_repetir):
    """Novo, preço mudou, ou passou do prazo de repetição."""
    registro = _ler(PUBLICADOS, {}).get(imovel["url"])
    if not registro:
        return True, "novo"
    if (registro.get("preco") or "") != (imovel.get("preco") or ""):
        return True, "preço mudou"
    try:
        feito = datetime.fromisoformat(registro["data"]).date()
    except (KeyError, ValueError):
        return True, "sem data"
    if (date.today() - feito).days >= dias_para_repetir:
        return True, f"mais de {dias_para_repetir} dias"
    return False, ""


def registrar(imovel, arquivo_video, musica):
    dados = _ler(PUBLICADOS, {})
    dados[imovel["url"]] = {
        "codigo": imovel.get("codigo"),
        "titulo": imovel.get("titulo_seo"),
        "preco": imovel.get("preco") or "",
        "data": date.today().isoformat(),
        "video": arquivo_video,
        "musica": musica,
        "redes": [],
    }
    _gravar(PUBLICADOS, dict(sorted(dados.items())))


def sortear_musica():
    """Sorteia uma música da pasta, evitando as usadas nos últimos vídeos."""
    musicas = sorted(p for p in PASTA_MUSICAS.iterdir() if p.suffix.lower() in EXTENSOES_AUDIO) \
        if PASTA_MUSICAS.exists() else []
    if not musicas:
        return None
    recentes = _ler(MUSICAS_USADAS, [])
    evitar = set(recentes[-min(3, len(musicas) - 1):]) if len(musicas) > 1 else set()
    opcoes = [m for m in musicas if m.name not in evitar] or musicas
    escolhida = random.choice(opcoes)
    _gravar(MUSICAS_USADAS, (recentes + [escolhida.name])[-20:])
    return escolhida
