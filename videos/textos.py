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


def ler_pronuncia(arquivo):
    """Lê o pronuncia.txt. Devolve (trocas na voz e na legenda, trocas só na voz)."""
    dados = arquivo.read_bytes()
    try:
        conteudo = dados.decode("utf-8-sig")
    except UnicodeDecodeError:  # salvo pelo Bloco de Notas antigo
        conteudo = dados.decode("cp1252", errors="replace")
    extenso, voz = {}, {}
    destino = voz
    for n, linha in enumerate(conteudo.splitlines(), start=1):
        linha = linha.strip()
        if not linha or linha.startswith("#"):
            continue
        if linha.startswith("[") and linha.endswith("]"):
            destino = extenso if "LEGENDA" in linha.upper() else voz
            continue
        escrita, _, falada = (x.strip() for x in linha.partition("="))
        if not escrita or not re.search(r"\w", falada):  # linha errada não derruba o vídeo
            print(f"  {arquivo.name}: linha {n} ignorada (use: palavra = como falar): {linha}")
            continue
        destino[escrita] = falada
    return extenso, voz


def _trocar(texto, trocas, proibido_depois, ignorar_caixa):
    """Troca tudo de uma vez, a expressão mais longa primeiro, só em palavra inteira."""
    if not trocas:
        return texto
    chave = str.lower if ignorar_caixa else str
    mapa = {chave(k): v for k, v in trocas.items()}
    partes = []
    for k in sorted(trocas, key=len, reverse=True):
        if k[0].isdigit():
            antes = r"(?<![\w.,/])"
        elif k[0].isalpha():
            antes = r"(?<![^\W\d_])(?<!/)"  # aceita número colado: 159m²
        else:
            antes = ""
        partes.append(antes + re.escape(k) + proibido_depois)

    def troca(m):
        anterior = texto[m.start() - 1:m.start()]
        colado = anterior.isdigit() or (anterior.isalnum() and not m.group(0)[0].isalnum())
        return (" " if colado else "") + mapa[chave(m.group(0))]

    return re.sub("|".join(partes), troca, texto, flags=re.IGNORECASE if ignorar_caixa else 0)


def para_fala(texto, pronuncia):
    """Troca siglas por extenso só na narração (POA -> Porto Alegre)."""
    return _trocar(texto, pronuncia, r"(?![\w/])", False)


def so_voz(texto, trocas):
    """Troca palavras só no áudio (Imoplace -> Imopleice), sem diferenciar maiúsculas."""
    return _trocar(texto, trocas, r"(?!\w)", True)


def _nucleo(texto):
    return "".join(c for c in texto.lower() if c.isalnum())


def legenda_escrita(palavras, trocas):
    """Na legenda da tela, volta o que foi falado para a escrita certa, mesmo com várias palavras."""
    volta = sorted(((f, e) for e, f in (trocas or {}).items()), key=lambda x: -len(_nucleo(x[0])))
    saida, i = [], 0
    while i < len(palavras):
        for falada, escrita in volta:
            alvo, junto, j = _nucleo(falada), "", i
            while j < len(palavras) and len(junto) < len(alvo):
                junto += _nucleo(palavras[j]["texto"])
                j += 1
            if junto == alvo:
                fim = re.search(r"[.,!?;:]*$", palavras[j - 1]["texto"]).group(0)
                saida.append(dict(palavras[i], texto=escrita + fim, fim=palavras[j - 1]["fim"]))
                i = j
                break
        else:
            p = dict(palavras[i])
            for falada, escrita in volta:  # imopleice.com.br -> Imoplace.com.br
                if " " not in falada:
                    p["texto"] = re.sub(rf"\b{re.escape(falada)}\b", lambda m: escrita, p["texto"], flags=re.IGNORECASE)
            saida.append(p)
            i += 1
    return saida


def texto_narracao(imovel, pronuncia=None):
    titulo = para_fala(limpar_titulo(imovel.get("titulo_seo", "")), pronuncia)
    n = valor_numerico(imovel.get("preco"))
    falado = valor_falado(n) if n else None
    if falado:
        return f"{titulo}. Por {falado}. Veja no Imoplace."
    return f"{titulo}. Consulte o valor no Imoplace."


def texto_segunda(texto, pronuncia=None):
    """5.2.0: narração do 2º slide (texto livre do CORE) pronta para a voz.

    Tira marcações que a voz leria (**, ##, travessão de lista) e transforma quebras de linha em pausas."""
    linhas = []
    for linha in str(texto or "").replace("\r", "\n").split("\n"):
        linha = re.sub(r"^\s*(#+|[-*•])\s+", "", linha).replace("**", "").strip()
        if linha:
            linhas.append(linha if linha[-1] in ".!?:;," else linha + ".")
    return para_fala(re.sub(r"\s+", " ", " ".join(linhas)).strip(), pronuncia)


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
