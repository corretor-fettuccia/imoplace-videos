"""Textos do vídeo: título limpo, valor falado, narração, etiquetas e legenda do post."""

import re
import unicodedata


def limpar_titulo(titulo):
    """Tira o nome do site e troca pipes por vírgula, para a voz não ler o símbolo."""
    partes = [p.strip() for p in re.split(r"\s*\|\s*", titulo or "") if p.strip()]
    partes = [p for p in partes if "imoplace" not in p.lower()] or partes[:1]
    return ", ".join(partes)


def valor_numerico(preco):
    m = re.search(r"R\$\s*([\d\.]+)", preco or "")
    if not m:
        return None
    try:
        return int(m.group(1).replace(".", ""))
    except ValueError:
        return None


def valor_falado(n):
    """250000 -> '250 mil reais'; 1250000 -> '1 milhão e 250 mil reais'."""
    milhoes, resto = divmod(n, 1_000_000)
    mil, unidades = divmod(resto, 1000)
    partes = []
    if milhoes:
        partes.append(f"{milhoes} {'milhão' if milhoes == 1 else 'milhões'}")
    if mil:
        partes.append(f"{mil} mil")
    if unidades:
        partes.append(str(unidades))
    if not partes:
        return None
    return " e ".join(partes) + " reais"


def valor_curto(n):
    """Para a tela: 250000 -> 'R$ 250 mil'; 1250000 -> 'R$ 1,25 mi'."""
    if n >= 1_000_000:
        txt = f"{n / 1_000_000:.2f}".rstrip("0").rstrip(".").replace(".", ",")
        return f"R$ {txt} mi"
    if n >= 1000 and n % 1000 == 0:
        return f"R$ {n // 1000} mil"
    return "R$ " + f"{n:,}".replace(",", ".")


def para_fala(texto, pronuncia):
    """Troca siglas por extenso só na narração (POA -> Porto Alegre)."""
    for sigla, extenso in (pronuncia or {}).items():
        texto = re.sub(rf"(?<![\w/]){re.escape(sigla)}(?![\w/])", extenso, texto)
    return texto


def so_voz(texto, trocas):
    """Troca palavras só no áudio (Imoplace -> Imopleice), sem diferenciar maiúsculas."""
    for escrita, falada in (trocas or {}).items():
        texto = re.sub(rf"\b{re.escape(escrita)}\b", falada, texto, flags=re.IGNORECASE)
    return texto


def legenda_escrita(palavras, trocas):
    """Na legenda da tela, volta a palavra falada para a escrita certa."""
    volta = {falada.lower(): escrita for escrita, falada in (trocas or {}).items()}
    for p in palavras:
        nucleo = p["texto"].strip(".,!?;:")
        if nucleo.lower() in volta:
            p["texto"] = p["texto"].replace(nucleo, volta[nucleo.lower()])
    return palavras


def texto_narracao(imovel, pronuncia=None):
    titulo = para_fala(limpar_titulo(imovel.get("titulo_seo", "")), pronuncia)
    n = valor_numerico(imovel.get("preco"))
    falado = valor_falado(n) if n else None
    if falado:
        return f"{titulo}. Por {falado}. Veja no Imoplace."
    return f"{titulo}. Consulte o valor no Imoplace."


def _numero(txt):
    m = re.search(r"\d+", txt or "")
    return int(m.group(0)) if m else None


def _area(txt):
    m = re.search(r"([\d\.,]+)\s*m", txt or "")
    if not m:
        return None
    v = m.group(1).replace(".", "").replace(",", ".") if "," in m.group(1) else m.group(1)
    try:
        v = float(v)
    except ValueError:
        return None
    return f"{int(round(v))} m²"


def etiquetas(imovel):
    """Um dado por etiqueta, mostradas uma por foto."""
    itens = []
    titulo = (imovel.get("titulo_seo") or "").lower()
    if imovel.get("tipo"):
        itens.append(imovel["tipo"])
    if "mobiliad" in titulo:
        itens.append("Mobiliado")
    area = _area(imovel.get("area_privativa") or imovel.get("area"))
    if area:
        itens.append(area)
    d = _numero(imovel.get("dormitorios"))
    if d:
        itens.append(f"{d} dormitório{'s' if d > 1 else ''}")
    s = _numero(imovel.get("suites"))
    if s:
        itens.append(f"{s} suíte{'s' if s > 1 else ''}")
    v = _numero(imovel.get("vagas"))
    if v:
        itens.append(f"{v} vaga{'s' if v > 1 else ''}")
    if imovel.get("bairro"):
        itens.append(imovel["bairro"])
    n = valor_numerico(imovel.get("preco"))
    if n:
        itens.append(valor_curto(n))
    return itens or ["Imoplace"]


def linhas_ficha(imovel):
    """Linhas do cartão de dados (sem valor, que vai em destaque)."""
    linhas = []
    tipo_area = [x for x in (imovel.get("tipo"), _area(imovel.get("area_privativa") or imovel.get("area"))) if x]
    if tipo_area:
        linhas.append(" · ".join(tipo_area))
    comodos = []
    d, v = _numero(imovel.get("dormitorios")), _numero(imovel.get("vagas"))
    if d:
        comodos.append(f"{d} dorm.")
    s = _numero(imovel.get("suites"))
    if s:
        comodos.append(f"{s} suíte{'s' if s > 1 else ''}")
    if v:
        comodos.append(f"{v} vaga{'s' if v > 1 else ''}")
    if comodos:
        linhas.append(" · ".join(comodos))
    local = [x for x in (imovel.get("bairro"), imovel.get("cidade")) if x]
    if local:
        linhas.append(", ".join(local))
    return linhas


def preco_tela(imovel):
    n = valor_numerico(imovel.get("preco"))
    return valor_curto(n) if n else "Consulte o valor"


def legenda_post(imovel, config):
    titulo = limpar_titulo(imovel.get("titulo_seo", ""))
    linhas = [titulo, ""]
    n = valor_numerico(imovel.get("preco"))
    if n:
        linhas.append(f"Valor: {valor_curto(n)}")
    for l in linhas_ficha(imovel):
        linhas.append(l)
    if imovel.get("codigo"):
        linhas.append(f"Código do imóvel: {imovel['codigo']}")
    linhas += ["", "Veja todas as fotos e simule o financiamento:", imovel["url"]]
    if config.get("whatsapp"):
        linhas.append(f"WhatsApp: {config['whatsapp']}")
    linhas.append("")
    linhas.append(" ".join(hashtags_imovel(imovel, config)))
    return "\n".join(linhas).strip() + "\n"


def hashtag(texto):
    """'Mercado imobiliário' -> '#mercadoimobiliario' (sem acento, espaço ou símbolo)."""
    s = "".join(c for c in unicodedata.normalize("NFD", str(texto or "")) if unicodedata.category(c) != "Mn")
    s = re.sub(r"[^0-9a-zA-Z]+", "", s).lower()
    return f"#{s}" if 2 <= len(s) <= 40 and not s.isdigit() else ""


def _juntar(*grupos, limite=12):
    vistas, saida = set(), []
    for grupo in grupos:
        for t in grupo:
            h = t if str(t).startswith("#") else hashtag(t)
            if h and h not in vistas:
                vistas.add(h)
                saida.append(h)
    return saida[:limite]


def hashtags_imovel(imovel, config):
    """Tipo, cidade, bairro e grupos (condomínio, empreendimento…) do imóvel + as fixas do config."""
    cat = imovel.get("catalogo") or {}
    loc = cat.get("localizacao") or {}
    especificas = [imovel.get("tipo") or cat.get("tipo"), loc.get("cidade") or imovel.get("cidade"),
                   loc.get("bairro") or imovel.get("bairro")] + [g.get("nome") for g in cat.get("grupos") or []]
    return _juntar([x for x in especificas if x], config.get("hashtags", []))


def legenda_noticia(artigo, config):
    """Post da notícia: título, chamada curta, link da matéria e hashtags das palavras-chave. Sem contato."""
    base = (config.get("site_url") or "https://imoplace.com.br").rstrip("/")
    url = artigo.get("url") or f"{base}/noticias/{artigo['codigo']}/"
    resumo = (artigo.get("resumo") or artigo.get("seoDescricao") or "").strip()
    linhas = [artigo.get("titulo", "").strip(), ""]
    if resumo:
        linhas += [resumo, ""]
    linhas += ["Leia a matéria completa:", url, ""]
    linhas.append(" ".join(_juntar(artigo.get("tags") or [], [artigo.get("categoria") or ""],
                                   config.get("hashtags_noticias", ["#imoplace", "#mercadoimobiliario"]))))
    return "\n".join(linhas).strip() + "\n"
