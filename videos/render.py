"""Monta o vídeo vertical quadro a quadro (Pillow) e envia para o FFmpeg.

Cenas: fotos (deslize lento + troca rápida com desfoque de movimento),
ficha com os dados e fechamento com a marca.
"""

import math
import subprocess
from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H, FPS = 1080, 1920, 30
TOPO_SEGURO, BASE_SEGURA = 250, H - 350
MARGEM = 72
TROCA = 0.3          # duração da troca rápida entre cenas (s)
DESLIZE_MAX = 460    # quanto a foto horizontal anda durante a cena (px)
ZOOM_VERTICAL = 0.06

PASTA_FONTES = Path(__file__).resolve().parent.parent / "assets" / "fonts"
ARQ_FONTES = {
    "extra": "Inter-ExtraBold.otf",
    "bold": "Inter-Bold.otf",
    "semi": "Inter-SemiBold.otf",
    "medio": "Inter-Medium.otf",
}


@lru_cache(maxsize=64)
def fonte(peso, tamanho):
    caminho = PASTA_FONTES / ARQ_FONTES[peso]
    try:
        return ImageFont.truetype(str(caminho), tamanho)
    except OSError:
        try:
            return ImageFont.truetype("DejaVuSans-Bold.ttf", tamanho)
        except OSError:
            return ImageFont.load_default(tamanho)


def cor(hexa, alfa=255):
    hexa = hexa.lstrip("#")
    return tuple(int(hexa[i:i + 2], 16) for i in (0, 2, 4)) + (alfa,)


def suave(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def quebrar(texto, f, largura, max_linhas=3):
    palavras, linhas, atual = texto.split(), [], ""
    for p in palavras:
        teste = f"{atual} {p}".strip()
        if f.getlength(teste) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    if len(linhas) > max_linhas:
        linhas = linhas[:max_linhas]
        while f.getlength(linhas[-1] + "…") > largura and " " in linhas[-1]:
            linhas[-1] = linhas[-1].rsplit(" ", 1)[0]
        linhas[-1] += "…"
    return linhas


def texto_sombra(desenho, xy, texto, f, preenchimento, alfa=255, anchor="la"):
    x, y = xy
    desenho.text((x + 3, y + 4), texto, font=f, fill=(0, 0, 0, int(110 * alfa / 255)), anchor=anchor)
    desenho.text((x, y), texto, font=f, fill=preenchimento[:3] + (alfa,), anchor=anchor)


# ---------------------------------------------------------------- fotos

def preparar_foto(caminho):
    img = ImageOps.exif_transpose(Image.open(caminho)).convert("RGB")
    horizontal = img.width > img.height * 1.05
    if horizontal:
        escala = H / img.height
        if img.width * escala < W + 40:
            escala = (W + 40) / img.width
    else:
        escala = max(W / img.width, H / img.height) * (1 + ZOOM_VERTICAL)
    img = img.resize((round(img.width * escala), round(img.height * escala)), Image.LANCZOS)
    return {"img": img, "horizontal": horizontal}


def quadro_foto(foto, p):
    """p de 0 a 1: progresso da cena da foto."""
    img = foto["img"]
    if foto["horizontal"]:
        faixa = img.width - W
        andar = min(faixa, DESLIZE_MAX)
        x = (faixa - andar) / 2 + andar * p
        y = (img.height - H) / 2
        return img.crop((round(x), round(y), round(x) + W, round(y) + H))
    cw = min(W * (1 + ZOOM_VERTICAL) / (1 + ZOOM_VERTICAL * p), img.width)
    ch = min(H * (1 + ZOOM_VERTICAL) / (1 + ZOOM_VERTICAL * p), img.height)
    cx, cy = img.width / 2, img.height / 2
    caixa = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return img.resize((W, H), Image.BILINEAR, box=caixa)


def troca_rapida(a, b, q):
    """A sai pela esquerda, B entra pela direita, com desfoque horizontal no meio."""
    s = round(suave(q) * W)
    quadro = Image.new("RGB", (W, H))
    quadro.paste(a, (-s, 0))
    quadro.paste(b, (W - s, 0))
    forca = math.sin(math.pi * min(max(q, 0), 1))
    if forca > 0.05:
        fator = 1 + 28 * forca
        pequeno = quadro.resize((max(8, round(W / fator)), H), Image.BILINEAR)
        quadro = pequeno.resize((W, H), Image.BILINEAR)
    return quadro


def camada_degrade():
    camada = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    topo = 320
    for y in range(topo):
        d.line([(0, y), (W, y)], fill=(0, 0, 0, int(130 * (1 - y / topo) ** 1.6)))
    inicio = int(H * 0.52)
    for y in range(inicio, H):
        a = (y - inicio) / (H - inicio)
        d.line([(0, y), (W, y)], fill=(0, 0, 0, int(215 * a ** 1.3)))
    return camada


# ---------------------------------------------------------------- vídeo

ENTRADA_VOZ_2 = 0.35    # 5.2.0: a fala do 2º slide começa logo depois da troca de cena (s)
FOLGA_VOZ = 0.6         # tempo na tela depois que a fala termina (s)


class Video:
    def __init__(self, imovel, fotos, palavras, narr_inicio, narr_dur, config, segunda=None):
        """segunda (5.2.0): {"palavras", "dur"} da narração do segundo slide; None = comportamento anterior."""
        self.cfg = config
        self.destaque = cor(config.get("cor_destaque", "#F5B700"))
        self.texto_destaque = cor(config.get("cor_texto_destaque", "#111111"))
        # tom mais claro da cor da marca, para texto sobre fundo escuro
        lum = 0.299 * self.destaque[0] + 0.587 * self.destaque[1] + 0.114 * self.destaque[2]
        self.destaque_claro = self.destaque if lum >= 140 else \
            tuple(round(c + (255 - c) * 0.5) for c in self.destaque[:3]) + (255,)
        self.titulo = imovel["titulo_limpo"]
        self.codigo = str(imovel.get("codigo", ""))
        self.site = config.get("site_exibido", "imoplace.com.br")
        self.etiquetas = imovel["etiquetas"]
        self.preco = imovel["preco_tela"]
        self.linhas_ficha = imovel["linhas_ficha"]
        self.fotos = [preparar_foto(f) for f in fotos]
        self.palavras = [dict(p, inicio=p["inicio"] + narr_inicio, fim=p["fim"] + narr_inicio, parte=1) for p in palavras]
        self.degrade = camada_degrade()

        n = len(self.fotos)
        precisa = narr_inicio + narr_dur + 0.8
        por_foto = max(2.3, min(3.0, precisa / n))
        self.inicio_voz2 = None
        if segunda:
            # 5.2.0: 1º slide = hero (título, como antes); 2º slide = narração livre do CORE.
            # Cada slide fica na tela o tempo previsto ou, se a fala for maior, até ela terminar.
            slide1 = max(por_foto, narr_inicio + narr_dur + FOLGA_VOZ)
            self.inicio_voz2 = slide1 + ENTRADA_VOZ_2
            slide2 = max(por_foto, ENTRADA_VOZ_2 + segunda["dur"] + FOLGA_VOZ)
            self.cenas = [{"tipo": "foto", "i": 0, "dur": slide1}, {"tipo": "foto", "i": 1 % n, "dur": slide2}]
            self.cenas += [{"tipo": "foto", "i": i, "dur": por_foto} for i in range(2, n)]
            self.palavras += [dict(p, inicio=p["inicio"] + self.inicio_voz2, fim=p["fim"] + self.inicio_voz2, parte=2)
                              for p in segunda["palavras"]]
        else:
            if por_foto * n < precisa:
                por_foto = precisa / n
            self.cenas = [{"tipo": "foto", "i": i, "dur": por_foto} for i in range(n)]
        self.grupos = self._agrupar_legenda()
        self.cenas += [{"tipo": "ficha", "dur": 4.5}, {"tipo": "fim", "dur": 3.5}]
        t = 0.0
        for c in self.cenas:
            c["inicio"] = t
            t += c["dur"]
        self.total = t
        fundo = self.fotos[-1]
        base = quadro_foto(fundo, 1.0).filter(ImageFilter.GaussianBlur(28))
        self.fundo_ficha = Image.blend(base, Image.new("RGB", (W, H), (0, 0, 0)), 0.55)
        self._ultimo = {}
        self._preparar_logo(config.get("_logo"))

    def _circulo(self, img, diametro, fundo=None, folga=0):
        """Recorta em círculo com anel na cor da marca."""
        d = diametro
        base = Image.new("RGBA", (d, d), fundo or (0, 0, 0, 0))
        if folga:
            img = img.copy()
            img.thumbnail((d - 2 * folga, d - 2 * folga), Image.LANCZOS)
            base.alpha_composite(img, ((d - img.width) // 2, (d - img.height) // 2))
        else:
            base = ImageOps.fit(img, (d, d), Image.LANCZOS)
        mascara = Image.new("L", (d * 4, d * 4), 0)
        ImageDraw.Draw(mascara).ellipse((0, 0, d * 4 - 1, d * 4 - 1), fill=255)
        base.putalpha(mascara.resize((d, d), Image.LANCZOS))
        anel = Image.new("RGBA", (d + 20, d + 20), (0, 0, 0, 0))
        ImageDraw.Draw(anel).ellipse((0, 0, d + 19, d + 19), fill=(255, 255, 255, 255))
        anel.alpha_composite(base, (10, 10))
        return anel

    def _preparar_logo(self, caminho):
        """Fechamento: logo e foto do corretor em círculos que se cruzam."""
        fundo = self.cfg.get("cor_fundo_final")
        self.fundo_fim = cor(fundo)[:3] if fundo and fundo != "auto" else self.destaque[:3]
        claro = 0.299 * self.fundo_fim[0] + 0.587 * self.fundo_fim[1] + 0.114 * self.fundo_fim[2] > 150
        self.tinta_fim = (28, 28, 30) if claro and not fundo else (255, 255, 255)
        self.fundo_fim_claro = claro
        self.circ_logo = self.circ_foto = None
        if caminho:
            logo = Image.open(caminho).convert("RGBA")
            self.circ_logo = self._circulo(logo, 300, fundo=(255, 255, 255, 255), folga=42)
        foto_cfg = self.cfg.get("foto_corretor") or ""
        foto_arq = Path(foto_cfg)
        if foto_cfg and not foto_arq.is_absolute():
            foto_arq = PASTA_FONTES.parent.parent / foto_arq
        if foto_cfg and foto_arq.exists():
            foto = ImageOps.exif_transpose(Image.open(foto_arq)).convert("RGBA")
            self.circ_foto = self._circulo(foto, 300)
        self.cartao = self.circ_logo or self.circ_foto  # há algo para animar?

    # legenda palavra por palavra, em grupos curtos
    def _agrupar_legenda(self):
        f = fonte("extra", 66)
        grupos, atual = [], []
        for p in self.palavras:
            teste = " ".join(x["texto"] for x in atual + [p])
            if atual and (f.getlength(teste) > W - 2 * MARGEM or len(atual) >= 4
                          or atual[-1]["texto"].endswith((".", ",", "!", "?"))
                          or atual[-1].get("parte") != p.get("parte")):
                grupos.append(atual)
                atual = []
            atual.append(p)
        if atual:
            grupos.append(atual)
        return grupos

    def _cena_em(self, t):
        for c in self.cenas:
            if t < c["inicio"] + c["dur"]:
                return c
        return self.cenas[-1]

    def _base(self, cena, u):
        if cena["tipo"] == "foto":
            return quadro_foto(self.fotos[cena["i"]], min(u / cena["dur"], 1.0))
        if cena["tipo"] == "ficha":
            return self.fundo_ficha.copy()
        return Image.new("RGB", (W, H), self.fundo_fim)

    def quadro(self, t):
        cena = self._cena_em(t)
        u = t - cena["inicio"]
        idx = self.cenas.index(cena)
        if idx > 0 and u < TROCA:
            anterior = self.cenas[idx - 1]
            chave = id(anterior)
            if chave not in self._ultimo:
                self._ultimo = {chave: self._base(anterior, anterior["dur"])}
            base = troca_rapida(self._ultimo[chave], self._base(cena, u), u / TROCA)
        else:
            base = self._base(cena, u)

        quadro = base.convert("RGBA")
        if cena["tipo"] == "foto":
            quadro.alpha_composite(self.degrade)
        camada = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(camada)
        entrada = suave((u - TROCA * 0.6) / 0.35) if idx > 0 else 1.0

        if cena["tipo"] == "foto":
            self._logo(d)
            if t < 1.9:
                self._gancho(d, t)
            self._etiqueta(d, cena, u, entrada)
            self._legenda(d, t)
        elif cena["tipo"] == "ficha":
            self._logo(d)
            self._ficha(d, u)
        else:
            self._fechamento(d, u)
        self._progresso(d, t, cena["tipo"] == "fim")
        if cena["tipo"] == "fim" and self.cartao is not None:
            self._colar_logo(quadro, u)
        quadro.alpha_composite(camada)
        return quadro.convert("RGB")

    # ------------------------------------------------------- elementos

    def _progresso(self, d, t, sobre_cor):
        y, x0, x1 = 120, MARGEM, W - MARGEM
        if sobre_cor:
            trilho, cheio = self.tinta_fim + (50,), self.destaque
        else:
            trilho, cheio = (255, 255, 255, 70), self.destaque
        d.rounded_rectangle((x0, y, x1, y + 6), 3, fill=trilho)
        d.rounded_rectangle((x0, y, x0 + max(6, (x1 - x0) * min(t / self.total, 1)), y + 6), 3, fill=cheio)

    def _faixa(self):
        partes = []
        if self.cfg.get("whatsapp"):
            partes.append(self.cfg["whatsapp"])
        if self.codigo:
            partes.append(f"Cód. {self.codigo}")
        partes.append(self.site)
        return "  |  ".join(partes)

    def _logo(self, d):
        """Faixa do topo: WhatsApp | código | site (diminui a fonte se não couber)."""
        texto = self._faixa()
        tamanho = 34
        while tamanho > 22 and fonte("bold", tamanho).getlength(texto) > W - 2 * MARGEM:
            tamanho -= 1
        texto_sombra(d, (W / 2, 172), texto, fonte("bold", tamanho), (255, 255, 255), 240, anchor="mm")

    def _gancho(self, d, t):
        alfa = int(255 * suave(t / 0.35) * (1 - suave((t - 1.45) / 0.4)))
        if alfa <= 0:
            return
        f = fonte("extra", 74)
        linhas = quebrar(self.titulo, f, W - 2 * MARGEM - 30, 3)
        y = TOPO_SEGURO + 40 + int(24 * (1 - suave(t / 0.4)))
        altura = len(linhas) * 88
        d.rounded_rectangle((MARGEM, y + 6, MARGEM + 10, y + altura - 10), 5,
                            fill=self.destaque[:3] + (alfa,))
        for i, linha in enumerate(linhas):
            texto_sombra(d, (MARGEM + 34, y + i * 88), linha, f, (255, 255, 255), alfa)

    def _etiqueta(self, d, cena, u, entrada):
        if not self.etiquetas:
            return
        texto = self.etiquetas[cena["i"] % len(self.etiquetas)]
        aparece = suave((u - 0.25) / 0.3) * (1 - suave((u - cena["dur"] + 0.15) / 0.15))
        if aparece <= 0:
            return
        f = fonte("bold", 42)
        larg = f.getlength(texto) + 56
        y = 1215 + int(28 * (1 - aparece))
        a = int(255 * aparece)
        d.rounded_rectangle((MARGEM, y, MARGEM + larg, y + 74), 37, fill=self.destaque[:3] + (a,))
        d.text((MARGEM + 28, y + 37), texto, font=f, fill=self.texto_destaque[:3] + (a,), anchor="lm")

    def _legenda(self, d, t):
        grupo = None
        for i, g in enumerate(self.grupos):
            prox = self.grupos[i + 1][0]["inicio"] if i + 1 < len(self.grupos) else g[-1]["fim"] + 0.5
            if i + 1 < len(self.grupos) and self.grupos[i + 1][0].get("parte") != g[-1].get("parte"):
                prox = min(prox, g[-1]["fim"] + 0.5)   # 5.2.0: a legenda do hero não fica parada até a 2ª fala
            if g[0]["inicio"] - 0.05 <= t < prox:
                grupo = g
                break
        if not grupo:
            return
        f = fonte("extra", 66)
        espaco = f.getlength(" ")
        larguras = [f.getlength(p["texto"]) for p in grupo]
        total = sum(larguras) + espaco * (len(grupo) - 1)
        x = (W - total) / 2
        y = 1410
        surge = suave((t - grupo[0]["inicio"] + 0.05) / 0.15)
        for p, larg in zip(grupo, larguras):
            ativa = p["inicio"] <= t < max(p["fim"], p["inicio"] + 0.12)
            falada = t >= p["inicio"]
            preenche = (255, 255, 255)
            alfa = int(255 * surge * (1.0 if falada or ativa else 0.55))
            yy = y - (6 if ativa else 0)
            texto_sombra(d, (x, yy), p["texto"], f, preenche, alfa, anchor="lm")
            x += larg + espaco

    def _ficha(self, d, u):
        def entra(ordem):
            return suave((u - 0.15 - ordem * 0.3) / 0.35)

        x0, x1 = 110, W - 110
        topo, base = 640, 1290
        a = entra(0)
        d.rounded_rectangle((x0, topo + int(30 * (1 - a)), x1, base + int(30 * (1 - a))), 36,
                            fill=(12, 12, 14, int(170 * a)))
        d.rounded_rectangle((x0, topo + int(30 * (1 - a)), x1, topo + 10 + int(30 * (1 - a))), 5,
                            fill=self.destaque[:3] + (int(255 * a),))
        cx = W / 2
        a = entra(0.5)
        d.text((cx, 760 + int(20 * (1 - a))), "VALOR", font=fonte("semi", 34),
               fill=(255, 255, 255, int(170 * a)), anchor="mm")
        a = entra(1)
        f_preco = fonte("extra", 104 if len(self.preco) <= 12 else 78)
        d.text((cx, 870 + int(20 * (1 - a))), self.preco, font=f_preco,
               fill=(255, 255, 255, int(255 * a)), anchor="mm")
        f = fonte("semi", 46)
        y = 1010
        for i, linha in enumerate(self.linhas_ficha[:3]):
            a = entra(2 + i)
            d.text((cx, y + i * 82 + int(20 * (1 - a))), linha, font=f,
                   fill=(255, 255, 255, int(235 * a)), anchor="mm")

    CENTRO_Y = 620

    def _colar_logo(self, quadro, u):
        """Logo vem da direita, foto vem da esquerda; cruzam no meio e param lado a lado."""
        p = suave((u - 0.1) / 1.0)
        if p <= 0:
            return
        dois = self.circ_logo is not None and self.circ_foto is not None
        alvo_logo = W / 2 - 175 if dois else W / 2
        alvo_foto = W / 2 + 175 if dois else W / 2
        desenhos = []
        if self.circ_logo is not None:
            x = (W + 260) + (alvo_logo - (W + 260)) * p
            desenhos.append((self.circ_logo, x))
        if self.circ_foto is not None:
            x = -260 + (alvo_foto + 260) * p
            desenhos.append((self.circ_foto, x))
        for img, cx in desenhos:  # a foto passa por cima do logo no cruzamento
            quadro.alpha_composite(img, (round(cx - img.width / 2), round(self.CENTRO_Y - img.height / 2)))

    def _fechamento(self, d, u):
        def entra(ordem):
            return suave((u - 0.9 - ordem * 0.15) / 0.35)

        tinta = self.tinta_fim
        cx = W / 2
        y = 880 if self.cartao is not None else 700
        itens = [(self.site, fonte("extra", 84), y, 255)]
        y += 115
        itens.append((self.cfg.get("corretor", ""), fonte("bold", 52), y, 255))
        if self.cfg.get("whatsapp"):
            y += 66
            itens.append((self.cfg["whatsapp"], fonte("bold", 46), y, 255))
        if self.cfg.get("creci"):
            y += 58
            itens.append((f"CRECI {self.cfg['creci']}", fonte("medio", 38), y, 200))
        linha_div = y + 52
        y += 140
        itens.append(("Simule seu financiamento", fonte("extra", 56), y, 255))
        if self.codigo:
            itens.append((f"Código do imóvel: {self.codigo}", fonte("semi", 44), y + 78, 225))
        for ordem, (texto, f, yy, alfa) in enumerate(itens):
            if not texto:
                continue
            a = entra(ordem)
            pos = (cx, yy + int(26 * (1 - a)))
            if tinta == (255, 255, 255) and self.fundo_fim_claro:  # sombra leve só em fundo claro
                d.text((pos[0], pos[1] + 2), texto, font=f, fill=(120, 70, 0, int(70 * a)), anchor="mm")
            d.text(pos, texto, font=f, fill=tinta + (int(alfa * a),), anchor="mm")
        a = entra(3)
        d.rounded_rectangle((cx - 60, linha_div, cx + 60, linha_div + 6), 3, fill=self.destaque[:3] + (int(255 * a),))


def renderizar(video, saida_mudo):
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", saida_mudo]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    try:
        for n in range(round(video.total * FPS)):
            proc.stdin.write(video.quadro(n / FPS).tobytes())
    finally:
        proc.stdin.close()
        proc.wait()
    if proc.returncode:
        raise RuntimeError("FFmpeg falhou ao gerar o vídeo")
    return video.total
