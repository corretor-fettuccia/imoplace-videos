"""Vídeo de chamada das notícias (9:16): só a imagem de capa, texto animado, narração e trilha de notícias.

Cenas (o tempo de cada uma acompanha a narração):
  1. Abertura   — barra laranja varre a tela, capa com zoom lento, selo da categoria e título palavra por palavra.
  2. Destaque   — a capa encolhe até um cartão no topo; a descrição entra em blocos, com a palavra-chave em laranja.
  3. Gancho     — (só se a matéria tiver um subtítulo ##) empurrão para cima e a pergunta palavra por palavra.
  4. Fechamento — círculo laranja abre e revela o slogan, o logo e o site. Sem telefone: notícia é informação.

Textos ficam na área segura de Reels, Facebook, TikTok e Shorts (longe da base e da lateral direita).
"""

import math
import re
import subprocess
import tempfile
import unicodedata
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from . import narracao, textos

RAIZ = Path(__file__).resolve().parent.parent
FONTES = RAIZ / "assets" / "fonts"
W, H, FPS = 1080, 1920, 30
NAVY = (11, 47, 102)
ORANGE = (247, 132, 30)
CYAN = (0, 160, 208)
WHITE = (255, 255, 255)
L, R, TOP, BOT = 84, 180, 168, 396   # área segura
SLOGAN = "Os melhores negócios nascem de análises minuciosas."
CHAMADA = "Se informe mais no Imoplace."


def _f(nome, tam):
    try:
        return ImageFont.truetype(str(FONTES / nome), tam)
    except OSError:
        return ImageFont.truetype("DejaVuSans-Bold.ttf", tam)


MS9 = lambda s: _f("Montserrat-Black.ttf", s)       # noqa: E731
MS8 = lambda s: _f("Montserrat-ExtraBold.ttf", s)   # noqa: E731
INTER = lambda s: _f("Inter-SemiBold.otf", s)       # noqa: E731
INTERB = lambda s: _f("Inter-Bold.otf", s)          # noqa: E731


def ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def ease_io(x):
    x = max(0.0, min(1.0, x))
    return 3 * x * x - 2 * x * x * x


def back(x):
    x = max(0.0, min(1.0, x))
    c = 1.70158
    return 1 + (c + 1) * (x - 1) ** 3 + c * (x - 1) ** 2


def _sem_acento(s):
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn").lower()


# ---------------------------------------------------------------- textos da matéria
def gancho(corpo):
    """Primeiro subtítulo (## …) da matéria; prefere o que termina em '?'. Vazio = sem cena de gancho."""
    subs = [m.strip() for m in re.findall(r"^\s*##\s+(.+?)\s*$", corpo or "", flags=re.M)]
    subs = [s for s in subs if 3 <= len(s.split()) <= 9]
    perguntas = [s for s in subs if s.endswith("?")]
    return (perguntas or subs or [""])[0]


def palavra_chave(texto, tags):
    """Primeira tag (de uma ou duas palavras) que aparece no texto, para destacar em laranja."""
    alvo = _sem_acento(texto)
    for t in tags or []:
        t = t.strip()
        if t and len(t.split()) <= 2 and re.search(r"(?<!\w)" + re.escape(_sem_acento(t)) + r"(?!\w)", alvo):
            return t
    return ""


def _marcar(palavras, chave):
    """[(palavra, destaque?)] marcando as palavras que formam a palavra-chave."""
    n = len(chave.split()) if chave else 0
    alvo = [_sem_acento(re.sub(r"[^\w]", "", p)) for p in chave.split()] if chave else []
    saida, i = [], 0
    limpas = [_sem_acento(re.sub(r"[^\w]", "", p)) for p in palavras]
    while i < len(palavras):
        if n and limpas[i:i + n] == alvo:
            saida += [(p, True) for p in palavras[i:i + n]]
            i += n
        else:
            saida.append((palavras[i], False))
            i += 1
    return saida


def roteiro(artigo):
    """Textos de cada cena (o que aparece e o que é narrado)."""
    titulo = artigo.get("titulo", "").strip()
    desc = (artigo.get("seoDescricao") or artigo.get("resumo") or "").strip()
    if len(desc) > 170:
        desc = desc[:170].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    tags = artigo.get("tags") or []
    g = gancho(artigo.get("corpo", ""))
    return {
        "categoria": (artigo.get("categoria") or "Notícias").upper()[:24],
        "titulo": titulo, "descricao": desc, "gancho": g,
        "chave_desc": palavra_chave(desc, tags), "chave_gancho": palavra_chave(g, tags) if g else "",
    }


# ---------------------------------------------------------------- desenho
def capa_reserva(destino, config):
    """Capa de marca para quando o site de origem bloqueia a foto da notícia (ex.: 403 da Caixa).
    Fundo azul da marca em degradê com o logo no centro; o vídeo segue normalmente."""
    w, h = 1600, 1000
    topo, base = (1, 69, 155), (8, 30, 70)
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        k = y / (h - 1)
        cor = tuple(int(topo[i] + (base[i] - topo[i]) * k) for i in range(3))
        for x in range(w):
            px[x, y] = cor
    logo_path = config.get("_logo") or str(Path(__file__).resolve().parent.parent / "assets" / "logo.png")
    try:
        logo = Image.open(logo_path).convert("RGBA")
        # o logo vem em fundo branco: deixa o quase-branco transparente para assentar no azul
        logo.putdata([(r, g, b, 0) if min(r, g, b) > 238 else (r, g, b, a) for r, g, b, a in logo.getdata()])
        lw = int(w * 0.15)   # pequeno: o vídeo recorta a capa em 9:16 e em cartão 16:10
        logo = logo.resize((lw, int(logo.height * lw / logo.width)), Image.LANCZOS)
        img.paste(logo, ((w - logo.width) // 2, (h - logo.height) // 2), logo)
    except Exception as erro:  # sem logo, fica só o fundo
        print(f"  capa reserva sem logo ({erro})")
    destino = Path(destino)
    img.save(destino, quality=90)
    return destino


def _capa(caminho):
    img = Image.open(caminho)
    img = ImageOps.exif_transpose(img).convert("RGB")
    return img


def _cover_at(capa, w, h, zoom=1.0, dx=0):
    cw, ch = capa.size
    sc = max(w / cw, h / ch) * zoom
    rw, rh = max(w, int(cw * sc)), max(h, int(ch * sc))
    big = capa.resize((rw, rh), Image.BILINEAR)
    x = max(0, min(rw - w, (rw - w) // 2 + int(dx)))
    y = (rh - h) // 2
    return big.crop((x, y, x + w, y + h))


def _degrade(h, inicio=0.0, alfa_max=235):
    g = Image.new("RGBA", (W, h))
    d = ImageDraw.Draw(g)
    for y in range(h):
        k = y / h
        d.line([(0, y), (W, y)], fill=(10, 25, 48, int(alfa_max * min(1, max(0, k - inicio) / 0.55))))
    return g


def _sprites(spans, fonte, largura, entrelinha, sombra=True):
    """Palavras posicionadas: [(imagem, x, y)] + número de linhas."""
    dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
    esp = dd.textlength(" ", font=fonte)
    linhas, atual, larg = [], [], 0
    for p, cor in spans:
        lp = dd.textlength(p, font=fonte)
        if atual and larg + esp + lp > largura:
            linhas.append(atual)
            atual, larg = [], 0
        larg += (esp if atual else 0) + lp
        atual.append((p, cor, lp))
    if atual:
        linhas.append(atual)
    asc, desc = fonte.getmetrics()
    out = []
    for li, linha in enumerate(linhas):
        x = 0
        for p, cor, lp in linha:
            pad = 30
            im = Image.new("RGBA", (int(lp) + pad * 2, asc + desc + pad * 2), (0, 0, 0, 0))
            if sombra:
                sh = Image.new("RGBA", im.size, (0, 0, 0, 0))
                ImageDraw.Draw(sh).text((pad, pad + 6), p, font=fonte, fill=(0, 0, 0, 150))
                im = Image.alpha_composite(im, sh.filter(ImageFilter.GaussianBlur(14)))
            ImageDraw.Draw(im).text((pad, pad), p, font=fonte, fill=cor + (255,))
            out.append((im, x - pad, li * entrelinha - pad))
            x += lp + esp
    return out, len(linhas)


def _colar(base, im, x, y, a):
    if a <= 0:
        return
    if a < 1:
        im = im.copy()
        im.putalpha(im.getchannel("A").point(lambda v: int(v * a)))
    base.alpha_composite(im, (int(x), int(y)))


class VideoNoticia:
    """quadro(t) desenha o vídeo; os tempos vêm da narração de cada cena (durs)."""

    def __init__(self, rot, capa, logo, durs):
        self.r, self.capa, self.logo = rot, capa, logo.convert("RGBA")
        d1, d2, d3, d4 = durs
        self.v1, self.v2, self.v3, self.v4 = 0.9, 0.45, 0.5, 0.6          # atraso da voz em cada cena
        self.s1 = max(4.2, self.v1 + d1 + 0.6)
        self.tr12 = 0.6
        self.s2 = max(5.0, self.v2 + d2 + 0.7)
        self.tem3 = bool(rot["gancho"])
        self.tr23 = 0.4 if self.tem3 else 0.0
        self.s3 = max(3.6, self.v3 + d3 + 0.6) if self.tem3 else 0.0
        self.tr34 = 0.5
        self.s4 = max(4.0, self.v4 + d4 + 1.2)
        self.d = durs
        # instantes de início
        self.i2 = self.s1 + self.tr12
        self.i3 = self.i2 + self.s2 + self.tr23
        self.i4 = self.i3 + self.s3 + self.tr34
        self.total = self.i4 + self.s4
        self.degrade = _degrade(1380)

        # cena 1
        palavras = rot["titulo"].split()
        n_laranja = 2 if len(palavras) >= 5 else 1
        spans = [(p, ORANGE if i >= len(palavras) - n_laranja else WHITE) for i, p in enumerate(palavras)]
        tam = 81
        while True:
            self.t1, n = _sprites(spans, MS9(tam), W - L - R, int(tam * 1.15))
            if n <= 3 or tam <= 60:
                break
            tam -= 6
        self.t1lh, self.t1n = int(tam * 1.15), n
        self.t1y = H - BOT - n * self.t1lh
        self.f_pill = INTERB(36)

        # cena 2
        self.f2a, self.f2b, self.f2c = MS8(40), MS8(64), INTER(48)
        dd = ImageDraw.Draw(Image.new("RGB", (1, 1)))
        self.l2a = textos_quebrados(rot["titulo"], self.f2a, W - L - R, dd)[:3]
        frase = rot["descricao"]
        corte = re.split(r"(?<=[.!?…])\s+|\s+e\s+(?=o |a |os |as )", frase, maxsplit=1)
        forte, resto = (corte[0], frase[len(corte[0]):].strip()) if len(frase.split()) > 9 else (frase, "")
        self.l2b = [_marcar(linha, rot["chave_desc"]) for linha in
                    [l.split() for l in textos_quebrados(forte, self.f2b, W - L - R, dd)][:4]]
        self.l2c = textos_quebrados(resto, self.f2c, W - L - R, dd)[:4]

        # cena 3
        if self.tem3:
            spans3 = [(p, ORANGE if m else WHITE) for p, m in _marcar(rot["gancho"].split(), rot["chave_gancho"])]
            tam = 90
            while True:
                self.q3, n = _sprites(spans3, MS9(tam), W - L - R, int(tam * 1.15))
                if n <= 3 or tam <= 60:
                    break
                tam -= 6
            self.q3lh, self.q3n = int(tam * 1.15), n
        self.f3k, self.f3c = INTERB(45), INTER(54)

        # cena 4
        self.f4a, self.f4b, self.f4c = MS8(62), INTER(50), MS9(64)
        self.l4 = textos_quebrados(SLOGAN, self.f4a, W - 2 * 130, dd)

    # ---------------------------------------------------------------- cenas
    def _cena1(self, t, base):
        base.paste(_cover_at(self.capa, W, H, 1.0 + 0.07 * t / max(self.s1, 1)), (0, 0))
        base.alpha_composite(self.degrade, (0, H - 1380))
        d = ImageDraw.Draw(base)
        if t < 0.55:
            x0 = int(-W + 2 * W * ease_io(t / 0.55))
            d.rectangle([x0, 0, x0 + W, H], fill=ORANGE + (255,))
        k = ease((t - 0.45) / 0.35)
        if k > 0:
            txt = self.r["categoria"]
            tw = d.textlength(txt, font=self.f_pill)
            x, y = L - (1 - k) * 60, self.t1y - 96
            d.rounded_rectangle([x, y, x + tw + 36, y + 60], 10, fill=CYAN + (int(255 * k),))
            d.text((x + 18, y + 30), txt, font=self.f_pill, fill=(4, 32, 43, int(255 * k)), anchor="lm")
        passo = max(0.12, min(0.32, (self.d[0] * 0.85) / max(1, len(self.t1))))
        for i, (im, x, y) in enumerate(self.t1):
            k = ease((t - self.v1 + 0.1 - i * passo) / 0.35)
            _colar(base, im, L + x, self.t1y + y + (1 - k) * 50, k)

    def _cena2(self, t, base, tr=1.0):
        d = ImageDraw.Draw(base)
        base.paste(Image.new("RGB", (W, H), NAVY), (0, 0))
        card = (L, TOP, W - R, TOP + 540)
        k = ease_io(tr)
        x0, y0 = card[0] * k, card[1] * k
        x1, y1 = W + (card[2] - W) * k, H + (card[3] - H) * k
        cw, ch = max(2, int(x1 - x0)), max(2, int(y1 - y0))
        cov = _cover_at(self.capa, cw, ch, 1.07 + 0.04 * max(0, t) / 6, dx=-40 * max(0, t) / 6).convert("RGBA")
        if tr < 1:
            g = _degrade(ch).resize((cw, ch))
            g.putalpha(g.getchannel("A").point(lambda v: int(v * (1 - k))))
            cov.alpha_composite(g)
        rad = int(48 * k)
        mask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, cw - 1, ch - 1], rad, fill=255)
        if k > 0.5:
            d.rounded_rectangle([x0 - 9, y0 - 9, x1 + 9, y1 + 9], rad + 9, fill=WHITE + (int(255 * min(1, (k - .5) * 2)),))
        base.paste(cov, (int(x0), int(y0)), mask)
        if tr < 1:
            return
        y = card[3] + 66
        a = ease((t - 0.1) / 0.4)
        for ln in self.l2a:
            d.text((L, y), ln, font=self.f2a, fill=(127, 211, 238, int(255 * a)))
            y += 52
        y += 34
        n = len(self.l2b) + len(self.l2c)
        passo = max(0.35, min(0.8, (self.d[1] * 0.8) / max(1, n)))
        esp = d.textlength(" ", font=self.f2b)
        for li, linha in enumerate(self.l2b):
            k2 = ease((t - self.v2 - li * passo) / 0.4)
            x = L - (1 - k2) * 80
            for p, destaque in linha:
                lp = d.textlength(p, font=self.f2b)
                cor = WHITE
                if destaque:
                    hk = ease((t - self.v2 - li * passo - 0.35) / 0.3)
                    d.rectangle([x - 10, y + 4, x - 10 + (lp + 20) * hk, y + 78], fill=ORANGE + (int(255 * k2),))
                    cor = (26, 18, 3) if hk > 0.5 else WHITE
                d.text((x, y), p, font=self.f2b, fill=cor + (int(255 * k2),))
                x += lp + esp + (12 if destaque else 0)
            y += 82
        y += 26
        for lj, ln in enumerate(self.l2c):
            k3 = ease((t - self.v2 - (len(self.l2b) + lj) * passo) / 0.4)
            d.text((L, y + (1 - k3) * 30), ln, font=self.f2c, fill=(255, 255, 255, int(215 * k3)))
            y += 66
        by = H - BOT
        d.rounded_rectangle([L, by, W - R, by + 18], 9, fill=(255, 255, 255, 46))
        p = max(0.0, min(1.0, t / self.s2))
        d.rounded_rectangle([L, by, L + (W - L - R) * p, by + 18], 9, fill=ORANGE + (255,))

    def _cena3(self, t, base):
        base.paste(_cover_at(self.capa, W, H, 1.18 - 0.06 * t / max(self.s3, 1)), (0, 0))
        base.alpha_composite(Image.new("RGBA", (W, H), NAVY + (212,)))
        d = ImageDraw.Draw(base)
        bloco = 100 + self.q3n * self.q3lh + 40 + 58 + 70
        y = TOP + (H - TOP - BOT - bloco) // 2
        rot = "VOCÊ SABIA?"
        d.text((L, y), rot[:int(len(rot) * max(0, min(1, (t - 0.1) / 0.5)))], font=self.f3k, fill=ORANGE + (255,))
        y += 100
        passo = max(0.1, min(0.25, (self.d[2] * 0.6) / max(1, len(self.q3))))
        for i, (im, x, yy) in enumerate(self.q3):
            k = back((t - self.v3 - i * passo) / 0.4)
            a = max(0, min(1, (t - self.v3 - i * passo) / 0.25))
            if a <= 0:
                continue
            sc = 0.6 + 0.4 * k
            im2 = im.resize((max(1, int(im.width * sc)), max(1, int(im.height * sc))), Image.BILINEAR)
            _colar(base, im2, L + x + (im.width - im2.width) / 2, y + yy + (im.height - im2.height) / 2, a)
        y += self.q3n * self.q3lh + 40
        k = ease((t - self.v3 - 0.9) / 0.4)
        d.rounded_rectangle([L, y, L + 192 * k, y + 18], 9, fill=CYAN + (255,))
        y += 58
        a = ease((t - self.v3 - self.d[2] * 0.6) / 0.4)
        d.text((L, y + (1 - a) * 30), "A resposta está na matéria.", font=self.f3c, fill=(255, 255, 255, int(220 * a)))

    def _cena4(self, t, base):
        base.paste(Image.new("RGB", (W, H), NAVY), (0, 0))
        d = ImageDraw.Draw(base)
        cx, cy = W // 2, TOP + 330
        k = back(t / 0.5)
        r = int(198 * max(0.01, k))
        d.ellipse([cx - r - 12, cy - r - 12, cx + r + 12, cy + r + 12], fill=ORANGE + (255,))
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=WHITE + (255,))
        lw = max(1, int(276 * max(0.01, k)))
        lh = max(1, int(lw * self.logo.height / self.logo.width))
        base.alpha_composite(self.logo.resize((lw, lh)), (cx - lw // 2, cy - lh // 2))
        y = cy + 270
        for li, ln in enumerate(self.l4):
            a = ease((t - self.v4 - li * 0.3) / 0.4)
            palavras = ln.split()
            larg = d.textlength(ln, font=self.f4a)
            x = cx - larg / 2
            for p in palavras:
                cor = ORANGE if _sem_acento(p).startswith("minuciosa") else WHITE
                d.text((x, y + (1 - a) * 30), p, font=self.f4a, fill=cor + (int(255 * a),))
                x += d.textlength(p + " ", font=self.f4a)
            y += 80
        y += 50
        a = ease((t - self.v4 - self.d[3] * 0.55) / 0.4)
        d.text((cx, y), "Se informe mais no", font=self.f4b, fill=(255, 255, 255, int(215 * a)), anchor="mt")
        a = ease((t - self.v4 - self.d[3] * 0.7) / 0.4)
        d.text((cx, y + 70 + (1 - a) * 20), "imoplace.com.br", font=self.f4c, fill=(255, 255, 255, int(255 * a)), anchor="mt")

    # ---------------------------------------------------------------- linha do tempo
    def quadro(self, t):
        base = Image.new("RGBA", (W, H), NAVY + (255,))
        fim2 = self.i2 + self.s2
        if t < self.s1:
            self._cena1(t, base)
        elif t < self.i2:
            self._cena2(0, base, tr=(t - self.s1) / self.tr12)
        elif t < fim2:
            self._cena2(t - self.i2, base)
        elif self.tem3 and t < self.i3:
            k = ease_io((t - fim2) / self.tr23)
            a = Image.new("RGBA", (W, H))
            self._cena2(self.s2, a)
            b = Image.new("RGBA", (W, H))
            self._cena3(0, b)
            raio = int(18 * math.sin(k * math.pi))
            if raio:
                a = a.filter(ImageFilter.BoxBlur(raio))
            base.alpha_composite(a, (0, int(-H * k)))
            base.alpha_composite(b, (0, int(H * (1 - k))))
        elif self.tem3 and t < self.i3 + self.s3:
            self._cena3(t - self.i3, base)
        elif t < self.i4:
            ini = self.i3 + self.s3 if self.tem3 else fim2
            if self.tem3:
                self._cena3(self.s3, base)
            else:
                self._cena2(self.s2, base)
            k = ease_io((t - ini) / self.tr34)
            rmax = int(math.hypot(W, H) / 2) + 20
            r1, r2 = int(rmax * min(1, k * 1.25)), int(rmax * max(0, k * 1.25 - 0.25))
            m = Image.new("L", (W, H), 0)
            ImageDraw.Draw(m).ellipse([W / 2 - r1, H / 2 - r1, W / 2 + r1, H / 2 + r1], fill=255)
            base.paste(Image.new("RGBA", (W, H), ORANGE + (255,)), (0, 0), m)
            if r2 > 0:
                n4 = Image.new("RGBA", (W, H))
                self._cena4(0, n4)
                m2 = Image.new("L", (W, H), 0)
                ImageDraw.Draw(m2).ellipse([W / 2 - r2, H / 2 - r2, W / 2 + r2, H / 2 + r2], fill=255)
                base.paste(n4, (0, 0), m2)
        else:
            self._cena4(t - self.i4, base)
        return base.convert("RGB")

    def inicios_voz(self):
        """Instante em que cada trecho da narração começa no vídeo."""
        return [self.v1, self.i2 + self.v2, (self.i3 + self.v3) if self.tem3 else None, self.i4 + self.v4]


def textos_quebrados(texto, fonte, largura, dd):
    linhas, atual = [], []
    for p in (texto or "").split():
        teste = " ".join(atual + [p])
        if atual and dd.textlength(teste, font=fonte) > largura:
            linhas.append(" ".join(atual))
            atual = [p]
        else:
            atual.append(p)
    if atual:
        linhas.append(" ".join(atual))
    return linhas


def _renderizar(video, saida_mudo):
    p = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                          "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                          "-crf", "20", "-pix_fmt", "yuv420p", saida_mudo], stdin=subprocess.PIPE)
    for n in range(int(round(video.total * FPS))):
        p.stdin.write(video.quadro(n / FPS).tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise RuntimeError("ffmpeg falhou ao gerar o vídeo da notícia")
    return video.total


def _mixar(mudo, saida, total, vozes, musica):
    """vozes = [(arquivo, início)]; música baixa enquanto a voz fala e some no fim."""
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-i", mudo]
    filtros, rotulos = [], []
    for i, (arq, ini) in enumerate(vozes, start=1):
        cmd += ["-i", arq]
        filtros.append(f"[{i}:a]adelay={int(ini * 1000)}:all=1,volume=1.3,apad[v{i}]")
        rotulos.append(f"[v{i}]")
    if musica:
        idx = len(vozes) + 1
        cmd += ["-stream_loop", "-1", "-i", str(musica)]
        filtros.append(f"[{idx}:a]atrim=0:{total:.2f},asetpts=N/SR/TB,volume=0.22,"
                       f"afade=t=in:d=0.3,afade=t=out:st={max(total - 1.2, 0):.2f}:d=1.2[mus]")
        rotulos.append("[mus]")
    if not rotulos:
        filtros.append(f"anullsrc=r=44100:cl=stereo,atrim=0:{total:.2f}[a]")
    else:
        filtros.append("".join(rotulos) + f"amix=inputs={len(rotulos)}:normalize=0:duration=longest[a]")
    cmd += ["-filter_complex", ";".join(filtros), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "192k", "-t", f"{total:.2f}", "-movflags", "+faststart", saida]
    subprocess.run(cmd, check=True)


def gerar(artigo, caminho_capa, config, saida, musica=None, sem_voz=False, voz=None):
    """Gera noticia-<codigo>.mp4 e a legenda. Devolve o caminho do vídeo."""
    rot = roteiro(artigo)
    pron, so_voz = config.get("pronuncia"), config.get("pronuncia_so_voz")
    falas = [rot["titulo"], rot["descricao"],
             (rot["gancho"] + " A resposta está na matéria.") if rot["gancho"] else "",
             SLOGAN + " " + CHAMADA]
    falas = [textos.so_voz(textos.para_fala(f, pron), so_voz) if f else "" for f in falas]
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        durs, arquivos = [], []
        for i, fala in enumerate(falas):
            if not fala:
                durs.append(0.0)
                arquivos.append(None)
                continue
            if sem_voz:
                durs.append(0.42 * len(fala.split()))
                arquivos.append(None)
            else:
                mp3 = tmp / f"voz{i}.mp3"
                _, dur = narracao.gerar_narracao(fala, voz, config.get("velocidade_voz", "+5%"), str(mp3))
                durs.append(dur)
                arquivos.append(str(mp3))
        capa = _capa(caminho_capa)
        logo = Image.open(config.get("_logo") or RAIZ / "assets" / "logo.png")
        video = VideoNoticia(rot, capa, logo, durs)
        mudo = tmp / "mudo.mp4"
        total = _renderizar(video, str(mudo))
        vozes = [(a, ini) for a, ini in zip(arquivos, video.inicios_voz()) if a and ini is not None]
        saida.mkdir(parents=True, exist_ok=True)
        arquivo = saida / f"noticia-{artigo['codigo']}.mp4"
        _mixar(str(mudo), str(arquivo), total, vozes, musica)
    (saida / f"noticia-{artigo['codigo']}-legenda.txt").write_text(textos.legenda_noticia(artigo, config), encoding="utf-8")
    print(f"  pronto: {arquivo} ({total:.1f} s)")
    return arquivo
