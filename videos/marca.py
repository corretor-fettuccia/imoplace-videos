"""Logo e cores da marca: baixa o logo do site e tira dele a cor de destaque."""

import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image

from . import coleta

COR_RESERVA = "#2B2B2B"  # usada só se o logo não puder ser lido
RAIZ = Path(__file__).resolve().parent.parent


def _hex(rgb):
    return "#" + "".join(f"{c:02X}" for c in rgb)


def cor_dominante(logo):
    """Cor mais frequente do logo, ignorando transparente, branco e cinza."""
    pequeno = logo.convert("RGBA")
    pequeno.thumbnail((200, 200))
    contagem = Counter()
    for r, g, b, a in pequeno.getdata():
        if a < 128 or min(r, g, b) > 225 or max(r, g, b) - min(r, g, b) < 30:
            continue
        contagem[(r // 8 * 8, g // 8 * 8, b // 8 * 8)] += 1
    if not contagem:
        return None
    alvo = contagem.most_common(1)[0][0]
    # média dos pixels desse grupo, para a cor ficar fiel
    grupo = [(r, g, b) for r, g, b, a in pequeno.getdata()
             if a >= 128 and (r // 8 * 8, g // 8 * 8, b // 8 * 8) == alvo]
    return tuple(round(sum(c[i] for c in grupo) / len(grupo)) for i in range(3))


def cor_escura(logo):
    """Cor escura e saturada mais frequente do logo (ex.: o azul-marinho)."""
    pequeno = logo.convert("RGBA")
    pequeno.thumbnail((200, 200))
    contagem = Counter()
    for r, g, b, a in pequeno.getdata():
        if a < 128 or max(r, g, b) - min(r, g, b) < 25 or luminancia((r, g, b)) > 110:
            continue
        contagem[(r // 8 * 8, g // 8 * 8, b // 8 * 8)] += 1
    if not contagem:
        return None
    alvo = contagem.most_common(1)[0][0]
    grupo = [(r, g, b) for r, g, b, a in pequeno.getdata()
             if a >= 128 and (r // 8 * 8, g // 8 * 8, b // 8 * 8) == alvo]
    return tuple(round(sum(c[i] for c in grupo) / len(grupo)) for i in range(3))


def luminancia(rgb):
    r, g, b = rgb[:3]
    return 0.299 * r + 0.587 * g + 0.114 * b


def preparar(config):
    """Preenche config com _logo (caminho), cor_destaque e cor_texto_destaque."""
    logo = None
    local = RAIZ / "assets" / "logo.png"
    if local.exists():
        logo = local
    elif config.get("logo_url"):
        try:
            dados = coleta.baixar(config["logo_url"], timeout=30).content
            destino = Path(tempfile.gettempdir()) / "imoplace-logo.png"
            destino.write_bytes(dados)
            Image.open(destino).verify()
            logo = destino
        except Exception as erro:
            print(f"Logo não carregou ({erro}); o fechamento usa o nome do site em texto.")
    config["_logo"] = str(logo) if logo else ""

    if config.get("cor_destaque", "auto") == "auto":
        cor = cor_dominante(Image.open(logo)) if logo else None
        config["cor_destaque"] = _hex(cor) if cor else COR_RESERVA
        print(f"Cor de destaque: {config['cor_destaque']}" + (" (tirada do logo)" if cor else " (reserva)"))
    if config.get("cor_fundo_final", "auto") == "auto":
        escura = cor_escura(Image.open(logo)) if logo else None
        config["cor_fundo_final"] = _hex(escura) if escura else "#1B2A4A"
        print(f"Fundo do último quadro: {config['cor_fundo_final']}" + (" (tirado do logo)" if escura else " (reserva)"))
    rgb = tuple(int(config["cor_destaque"].lstrip("#")[i:i + 2], 16) for i in (0, 2, 4))
    config.setdefault("cor_texto_destaque", "#111111" if luminancia(rgb) > 160 else "#FFFFFF")
