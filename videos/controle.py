"""Arquivo de controle: o que já virou vídeo e qual música foi usada por último."""

import json
import random
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent
PUBLICADOS = RAIZ / "dados" / "publicados.json"
MUSICAS_USADAS = RAIZ / "dados" / "musicas.json"
PASTA_MUSICAS = RAIZ / "musicas"
PASTA_MUSICAS_NOTICIAS = RAIZ / "musicas-noticias"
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


def _momento():
    return datetime.now(timezone(timedelta(hours=-3))).isoformat(timespec="minutes")


def ler_publicados():
    return _ler(PUBLICADOS, {})


def registrar(imovel, arquivo_video, musica):
    dados = _ler(PUBLICADOS, {})
    dados[imovel["url"]] = {
        "tipo": "imovel",
        "codigo": imovel.get("codigo"),
        "titulo": imovel.get("titulo_seo"),
        "preco": imovel.get("preco") or "",
        "data": date.today().isoformat(),
        "momento": _momento(),
        "video": arquivo_video,
        "musica": musica,
        "redes": [],
    }
    video = (imovel.get("catalogo") or {}).get("video") or {}
    narracao = str(video.get("narracao2") or "").strip() if video.get("gerar") else ""
    if narracao:   # 5.2.1: a agenda refaz o vídeo só se esse texto mudar
        dados[imovel["url"]]["narracao2"] = narracao
    _gravar(PUBLICADOS, dict(sorted(dados.items())))


def registrar_noticia(artigo, arquivo_video, musica):
    dados = _ler(PUBLICADOS, {})
    dados[artigo["url"]] = {
        "tipo": "noticia",
        "codigo": artigo.get("codigo"),
        "titulo": artigo.get("titulo"),
        "data": date.today().isoformat(),
        "momento": _momento(),
        "video": arquivo_video,
        "musica": musica,
        "redes": [],
    }
    _gravar(PUBLICADOS, dict(sorted(dados.items())))


def sortear_musica(pasta=None):
    """Sorteia uma música da pasta, evitando as usadas nos últimos vídeos.
    Notícias usam musicas-noticias/ (estilo breaking news); pasta vazia = músicas gerais."""
    pasta = pasta or PASTA_MUSICAS
    musicas = sorted(p for p in pasta.iterdir() if p.suffix.lower() in EXTENSOES_AUDIO) \
        if pasta.exists() else []
    if not musicas and pasta != PASTA_MUSICAS:
        return sortear_musica()
    if not musicas:
        return None
    recentes = _ler(MUSICAS_USADAS, [])
    evitar = set(recentes[-min(3, len(musicas) - 1):]) if len(musicas) > 1 else set()
    opcoes = [m for m in musicas if m.name not in evitar] or musicas
    escolhida = random.choice(opcoes)
    _gravar(MUSICAS_USADAS, (recentes + [escolhida.name])[-20:])
    return escolhida
