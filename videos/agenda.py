"""Agenda dos vídeos (5.0.0): o que já pode ir para as redes, lido dos catálogos públicos do site.

Regras combinadas com o Roberto:
- Só entra imóvel ou notícia com a opção "Gerar vídeo" marcada no CORE (desmarcado = sem vídeo).
- Só depois que a página está no site (o catálogo público só lista o que já foi publicado).
- "Publicar agora": sai na primeira verificação depois da publicação. "Agendado": quando chegar a data e hora.
- Imóvel: publica de novo a cada 30 dias (o preço pode mudar), ou antes se o preço mudar. Vendido não entra.
- Notícia: uma vez só; publica de novo apenas se for reagendada para depois da última postagem.

Sem dependências fora da biblioteca padrão: roda antes de instalar FFmpeg e afins.
"""

import json
import urllib.request
from datetime import datetime, timedelta, timezone

BRASILIA = timezone(timedelta(hours=-3))
CABECALHOS = {"User-Agent": "Mozilla/5.0 (compatible; imoplace-videos/5.0)"}


def agora():
    return datetime.now(BRASILIA)


def _json(url):
    req = urllib.request.Request(f"{url}?v={int(datetime.now().timestamp())}", headers=CABECALHOS)
    with urllib.request.urlopen(req, timeout=40) as r:
        return json.loads(r.read().decode("utf-8"))


def carregar(site):
    """(imóveis, notícias) dos catálogos públicos. Falha em um deles não derruba o outro."""
    site = site.rstrip("/")
    try:
        imoveis = _json(f"{site}/catalogo.json").get("imoveis") or []
    except Exception as erro:
        print(f"Catálogo de imóveis indisponível: {erro}")
        imoveis = []
    try:
        noticias = _json(f"{site}/noticias/catalogo.json").get("artigos") or []
    except Exception as erro:
        print(f"Catálogo de notícias indisponível: {erro}")
        noticias = []
    return imoveis, noticias


def _data(v):
    """ISO com ou sem fuso; sem fuso = horário de Brasília."""
    if not v:
        return None
    try:
        d = datetime.fromisoformat(str(v).replace("Z", "+00:00"))
    except ValueError:
        return None
    return d if d.tzinfo else d.replace(tzinfo=BRASILIA)


def liberado(video, momento):
    """Opção marcada e horário alcançado. Devolve (sim/não, quando passou a valer)."""
    v = video if isinstance(video, dict) else {}
    if not v.get("gerar"):
        return False, None
    if v.get("quando") == "agendado":
        quando = _data(v.get("agendadoEm"))
        if quando is None:
            return False, None
        return quando <= momento, quando
    return True, None


def _ultimo(registro):
    """Momento da última postagem registrada (registros antigos só têm a data)."""
    if not registro:
        return None
    return _data(registro.get("momento")) or _data((registro.get("data") or "") + "T00:00:00")


def preco_txt(item):
    """Valor como o site mostra: arredondado para reais (425531,91 -> 'R$ 425.532')."""
    p = item.get("preco")
    if isinstance(p, (int, float)) and p > 0:
        return "R$ " + f"{int(round(p)):,}".replace(",", ".")
    return ""


def narracao2(item):
    """5.2.1: texto do 2º slide marcado no CORE ('' sem texto)."""
    v = item.get("video") if isinstance(item.get("video"), dict) else {}
    return str(v.get("narracao2") or "").strip() if v.get("gerar") else ""


def preco_mudou(registrado, atual):
    """5.2.1: compara em reais, com folga de R$ 1 (centavos arredondados não contam como mudança)."""
    a, b = _so_digitos(registrado), _so_digitos(atual)
    if not a or not b:
        return False
    return abs(int(a) - int(b)) > 1


def pendentes_imoveis(catalogo, publicados, momento, dias=30):
    saida = []
    for item in catalogo:
        url = item.get("url") or ""
        if not url or item.get("disponibilidade") == "sold":
            continue
        ok, agendado = liberado(item.get("video"), momento)
        if not ok:
            continue
        reg = publicados.get(url)
        ultimo = _ultimo(reg)
        if not reg:
            motivo = "novo"
        elif agendado and ultimo and agendado > ultimo:
            motivo = "novo agendamento"
        elif preco_mudou(reg.get("preco"), preco_txt(item)):
            motivo = "preço mudou"
        elif narracao2(item) != str(reg.get("narracao2") or "").strip():
            motivo = "narração do 2º slide mudou"
        elif ultimo is None or momento - ultimo >= timedelta(days=dias):
            motivo = f"mais de {dias} dias"
        else:
            continue
        saida.append((item, motivo))
    return saida


def pendentes_noticias(catalogo, publicados, momento, site):
    saida = []
    for art in catalogo:
        if not art.get("capa"):
            continue
        ok, agendado = liberado(art.get("video"), momento)
        if not ok:
            continue
        url = f"{site.rstrip('/')}/noticias/{art['codigo']}/"
        reg = publicados.get(url)
        if reg:
            ultimo = _ultimo(reg)
            if not (agendado and ultimo and agendado > ultimo):
                continue
            motivo = "novo agendamento"
        else:
            motivo = "nova"
        saida.append((dict(art, url=url), motivo))
    return saida


def _so_digitos(v):
    """'R$ 250.000,00' e 'R$ 250.000' -> '250000' (ignora centavos)."""
    return "".join(c for c in str(v or "").split(",")[0] if c.isdigit())


def tem_pendencia(site, publicados, dias=30):
    imoveis, noticias = carregar(site)
    m = agora()
    a = pendentes_imoveis(imoveis, publicados, m, dias)
    b = pendentes_noticias(noticias, publicados, m, site)
    return a, b


if __name__ == "__main__":
    # Verificação rápida (antes de instalar o resto): escreve tem=sim/nao para o GitHub Actions.
    import os
    import sys
    from pathlib import Path

    raiz = Path(__file__).resolve().parent.parent
    config = json.loads((raiz / "config.json").read_text(encoding="utf-8"))
    try:
        publicados = json.loads((raiz / "dados" / "publicados.json").read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        publicados = {}
    a, b = tem_pendencia(config.get("site_url", "https://imoplace.com.br"), publicados, config.get("dias_para_repetir", 30))
    for item, motivo in a:
        print(f"imóvel {item.get('id')}: {motivo}")
    for art, motivo in b:
        print(f"notícia {art.get('codigo')}: {motivo}")
    if not a and not b:
        print("Nada na agenda agora.")
    saida = os.environ.get("GITHUB_OUTPUT")
    if saida:
        with open(saida, "a", encoding="utf-8") as f:
            f.write(f"tem={'sim' if (a or b) else 'nao'}\n")
    sys.exit(0)
