"""Leitura do sitemap e das páginas de imóveis do imoplace.com.br (somente leitura)."""

import re
import xml.etree.ElementTree as ET
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

CABECALHOS = {"User-Agent": "Mozilla/5.0 (compatible; imoplace-videos/1.0)"}
NS = {
    "s": "http://www.sitemaps.org/schemas/sitemap/0.9",
    "image": "http://www.google.com/schemas/sitemap-image/1.1",
}

# Na página do imóvel o valor aparece logo ACIMA do rótulo ("65.0 m²" / "Área total").
ROTULOS = {
    "área total": "area",
    "área privativa": "area_privativa",
    "área útil": "area_privativa",
    "tipo": "tipo",
    "dormitórios": "dormitorios",
    "quartos": "dormitorios",
    "suítes": "suites",
    "vagas": "vagas",
    "banheiros": "banheiros",
    "venda": "preco",
    "aluguel": "preco_aluguel",
    "bairro": "bairro",
    "cidade": "cidade",
}


def baixar(url, timeout=30):
    r = requests.get(url, headers=CABECALHOS, timeout=timeout)
    r.raise_for_status()
    return r


def ler_sitemap(url):
    """Devolve [{url, lastmod, imagens}] do sitemap (aceita sitemap index)."""
    raiz = ET.fromstring(baixar(url).content)
    if raiz.tag.endswith("sitemapindex"):
        itens = []
        for loc in raiz.findall("s:sitemap/s:loc", NS):
            itens += ler_sitemap(loc.text.strip())
        return itens
    itens = []
    for u in raiz.findall("s:url", NS):
        loc = (u.findtext("s:loc", default="", namespaces=NS) or "").strip()
        lastmod = (u.findtext("s:lastmod", default="", namespaces=NS) or "").strip()
        imagens = [i.text.strip() for i in u.findall("image:image/image:loc", NS) if i.text]
        itens.append({"url": loc, "lastmod": lastmod, "imagens": imagens})
    return itens


def eh_imovel(url):
    if "/imoveis/" not in url or not re.search(r"-\d+/?$", url):
        return False
    return "/novo-imovel-" not in url  # rascunho padrão do painel


def codigo_do_imovel(url):
    m = re.search(r"-(\d+)/?$", url)
    return m.group(1) if m else re.sub(r"\W+", "-", url)[-40:]


def _valor_valido(chave, valor):
    v = valor.lower()
    if valor in ("—", "-", "–", ""):
        return False
    if chave in ("area", "area_privativa"):
        return "m²" in v or "m2" in v
    if chave in ("preco", "preco_aluguel"):
        return "r$" in v or "consulta" in v
    if chave in ("dormitorios", "suites", "vagas", "banheiros"):
        return bool(re.search(r"\d", v))
    return len(valor) <= 40


def ler_imovel(url, imagens_sitemap=None):
    sopa = BeautifulSoup(baixar(url).text, "html.parser")

    titulo = ""
    if sopa.title and sopa.title.string:
        titulo = sopa.title.string.strip()
    og_titulo = sopa.find("meta", attrs={"property": "og:title"})
    if not titulo and og_titulo:
        titulo = og_titulo.get("content", "").strip()

    imagens = list(imagens_sitemap or [])
    if not imagens:
        og_img = sopa.find("meta", attrs={"property": "og:image"})
        if og_img and og_img.get("content"):
            imagens.append(og_img["content"])
        for img in sopa.find_all("img"):
            src = img.get("src") or img.get("data-src") or ""
            if "/imagens/" in src:
                src = urljoin(url, src)
                if src not in imagens:
                    imagens.append(src)

    for t in sopa(["script", "style", "noscript", "svg"]):
        t.decompose()
    linhas = [l.strip() for l in sopa.get_text("\n").split("\n") if l.strip()]

    dados = {}
    for i, linha in enumerate(linhas):
        chave = ROTULOS.get(linha.lower())
        if chave and i > 0 and chave not in dados:
            valor = linhas[i - 1]
            if valor.lower() not in ROTULOS and _valor_valido(chave, valor):
                dados[chave] = valor

    if "preco" not in dados:
        # Só o valor do próprio anúncio (topo da página). Nunca procurar "R$" no resto da página: a tabela
        # de imóveis relacionados e a descrição têm valores que não são deste imóvel.
        destaque = sopa.select_one(".fi-valor .price")
        m = re.search(r"R\$\s?[\d\.]+(?:,\d{2})?", destaque.get_text(" ") if destaque else "")
        if m:
            dados["preco"] = m.group(0)

    return {
        "url": url,
        "codigo": codigo_do_imovel(url),
        "titulo_seo": titulo,
        "imagens": imagens,
        **dados,
    }
