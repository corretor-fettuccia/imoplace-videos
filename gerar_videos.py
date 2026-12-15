"""Gera vídeos verticais (Reels/TikTok) dos imóveis publicados no imoplace.com.br.

Exemplos:
  python gerar_videos.py                      # próximo imóvel que ainda não tem vídeo
  python gerar_videos.py --limite 4           # até 4 imóveis
  python gerar_videos.py --url https://imoplace.com.br/imoveis/...-1052/
  python gerar_videos.py --registrar          # anota no controle para não repetir por 30 dias
  python gerar_videos.py --demo               # vídeo de teste com fotos fictícias, sem internet
  python gerar_videos.py --agenda --registrar  # 5.0.0: o que o CORE marcou para vídeo e já chegou a hora
"""

import argparse
import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

from videos import agenda, audio, coleta, controle, marca, narracao, noticia, render, textos

RAIZ = Path(__file__).resolve().parent
MAX_FOTOS_PADRAO = 8


def carregar_config():
    config = json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))
    arquivo = RAIZ / "pronuncia.txt"
    if arquivo.exists():
        config["pronuncia"], config["pronuncia_so_voz"] = textos.ler_pronuncia(arquivo)
    return config


def baixar_fotos(urls, pasta, maximo):
    caminhos = []
    for i, url in enumerate(urls):
        if len(caminhos) >= maximo:
            break
        try:
            r = coleta.baixar(url, timeout=40)
        except Exception as erro:  # foto quebrada não derruba o vídeo
            print(f"  foto ignorada ({erro}): {url}")
            continue
        destino = pasta / f"foto_{i:02d}{Path(url.split('?')[0]).suffix or '.jpg'}"
        destino.write_bytes(r.content)
        caminhos.append(destino)
    return caminhos


NAVEGADOR = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                  "Chrome/131.0 Safari/537.36",
    "Accept": "image/avif,image/webp,image/apng,image/*,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9",
}


def baixar_capa_navegador(url, pasta):
    """2ª tentativa da capa da notícia com cabeçalho de navegador (alguns sites oficiais bloqueiam robôs)."""
    import requests
    from urllib.parse import urlsplit
    if not url:
        return []
    partes = urlsplit(url)
    try:
        r = requests.get(url, headers={**NAVEGADOR, "Referer": f"{partes.scheme}://{partes.netloc}/"}, timeout=40)
        r.raise_for_status()
        if not r.headers.get("content-type", "image").startswith("image"):
            raise ValueError(f"não é imagem ({r.headers.get('content-type')})")
    except Exception as erro:
        print(f"  capa também falhou como navegador ({erro})")
        return []
    destino = pasta / f"capa{Path(partes.path).suffix or '.jpg'}"
    destino.write_bytes(r.content)
    return [destino]


def narracao_segunda(imovel):
    """5.2.0: texto do 2º slide marcado no CORE (vem no catálogo público). Vazio = comportamento anterior."""
    video = (imovel.get("catalogo") or {}).get("video") or {}
    return str(video.get("narracao2") or "").strip() if video.get("gerar") else ""


def anexar_catalogo(imovel, catalogo):
    """Liga o imóvel lido da página ao item do catálogo (para links avulsos e o modo sitemap)."""
    if imovel.get("catalogo"):
        return imovel
    alvo = imovel.get("url", "").rstrip("/")
    for item in catalogo or []:
        if (item.get("url") or "").rstrip("/") == alvo:
            imovel["catalogo"] = item
            break
    return imovel


def _falar(texto, config, tmp, nome, sem_voz):
    """Devolve (palavras, duração, mp3 ou None)."""
    if sem_voz:
        palavras = narracao.tempos_estimados(texto, 0.42 * len(texto.split()))
        return palavras, palavras[-1]["fim"], None
    voz = config.get("_voz_sorteada") or _voz(config)
    config["_voz_sorteada"] = voz   # as duas falas do vídeo com a mesma voz
    mp3 = tmp / nome
    palavras, dur = narracao.gerar_narracao(texto, voz, config.get("velocidade_voz", "+5%"), str(mp3))
    return palavras, dur, mp3


def gerar_um(imovel, fotos, config, saida, sem_voz=False):
    """Gera o MP4 e a legenda do post. Devolve (caminho do vídeo, música usada)."""
    if narracao_segunda(imovel):
        return gerar_com_segunda(imovel, fotos, config, saida, sem_voz)
    imovel["titulo_limpo"] = textos.limpar_titulo(imovel.get("titulo_seo", ""))
    imovel["etiquetas"] = textos.etiquetas(imovel)
    imovel["preco_tela"] = textos.preco_tela(imovel)
    imovel["linhas_ficha"] = textos.linhas_ficha(imovel)
    trocas_voz = config.get("pronuncia_so_voz")
    fala = textos.so_voz(textos.texto_narracao(imovel, config.get("pronuncia")), trocas_voz)
    print(f"  narração: {fala}")

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        mp3 = tmp / "narracao.mp3"
        if sem_voz:
            palavras = narracao.tempos_estimados(fala, 0.42 * len(fala.split()))
            dur_voz, arquivo_voz = palavras[-1]["fim"], None
        else:
            voz = config.get("voz") or random.choice(config.get("vozes") or ["pt-BR-FranciscaNeural"])
            print(f"  voz: {voz}")
            palavras, dur_voz = narracao.gerar_narracao(
                fala, voz, config.get("velocidade_voz", "+5%"), str(mp3))
            arquivo_voz = str(mp3)
        palavras = textos.legenda_escrita(palavras, trocas_voz)

        inicio_voz = 1.0
        video = render.Video(imovel, fotos, palavras, inicio_voz, dur_voz, config)
        mudo = tmp / "mudo.mp4"
        total = render.renderizar(video, str(mudo))

        musica = controle.sortear_musica()
        print(f"  música: {musica.name if musica else 'nenhuma (pasta musicas/ vazia)'}")
        saida.mkdir(parents=True, exist_ok=True)
        nome = f"imovel-{imovel['codigo']}"
        arquivo = saida / f"{nome}.mp4"
        audio.mixar(str(mudo), str(arquivo), total, arquivo_voz, inicio_voz, dur_voz, musica)

    (saida / f"{nome}-legenda.txt").write_text(textos.legenda_post(imovel, config), encoding="utf-8")
    print(f"  pronto: {arquivo} ({total:.1f} s)")
    return arquivo, (musica.name if musica else None)


def gerar_com_segunda(imovel, fotos, config, saida, sem_voz=False):
    """5.2.0: 1º slide narra o hero (como antes); 2º slide narra o texto do CORE e fica na tela até a fala acabar."""
    imovel["titulo_limpo"] = textos.limpar_titulo(imovel.get("titulo_seo", ""))
    imovel["etiquetas"] = textos.etiquetas(imovel)
    imovel["preco_tela"] = textos.preco_tela(imovel)
    imovel["linhas_ficha"] = textos.linhas_ficha(imovel)
    trocas_voz = config.get("pronuncia_so_voz")
    fala = textos.so_voz(textos.texto_narracao(imovel, config.get("pronuncia")), trocas_voz)
    fala2 = textos.so_voz(textos.texto_segunda(narracao_segunda(imovel), config.get("pronuncia")), trocas_voz)
    print(f"  narração: {fala}")
    print(f"  narração do 2º slide: {fala2}")
    config.pop("_voz_sorteada", None)

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        palavras, dur_voz, mp3 = _falar(fala, config, tmp, "narracao.mp3", sem_voz)
        palavras2, dur_voz2, mp3_2 = _falar(fala2, config, tmp, "narracao2.mp3", sem_voz)
        if config.get("_voz_sorteada"):
            print(f"  voz: {config['_voz_sorteada']}")
        palavras = textos.legenda_escrita(palavras, trocas_voz)
        palavras2 = textos.legenda_escrita(palavras2, trocas_voz)

        inicio_voz = 1.0
        video = render.Video(imovel, fotos, palavras, inicio_voz, dur_voz, config,
                             segunda={"palavras": palavras2, "dur": dur_voz2})
        print(f"  2º slide: fala de {dur_voz2:.1f} s a partir de {video.inicio_voz2:.1f} s; "
              f"slide de {video.cenas[1]['dur']:.1f} s")
        mudo = tmp / "mudo.mp4"
        total = render.renderizar(video, str(mudo))

        arquivo_voz, dur_total_voz = None, video.inicio_voz2 - inicio_voz + dur_voz2
        if mp3 and mp3_2:
            arquivo_voz = tmp / "vozes.wav"
            audio.juntar_vozes(mp3, mp3_2, video.inicio_voz2 - inicio_voz, arquivo_voz)
            arquivo_voz = str(arquivo_voz)

        musica = controle.sortear_musica()
        print(f"  música: {musica.name if musica else 'nenhuma (pasta musicas/ vazia)'}")
        saida.mkdir(parents=True, exist_ok=True)
        nome = f"imovel-{imovel['codigo']}"
        arquivo = saida / f"{nome}.mp4"
        audio.mixar(str(mudo), str(arquivo), total, arquivo_voz, inicio_voz, dur_total_voz, musica)

    (saida / f"{nome}-legenda.txt").write_text(textos.legenda_post(imovel, config), encoding="utf-8")
    print(f"  pronto: {arquivo} ({total:.1f} s)")
    return arquivo, (musica.name if musica else None)


def escolher_imoveis(config, urls, limite):
    if urls:
        for url in urls:
            yield coleta.ler_imovel(url)
        return
    itens = [i for i in coleta.ler_sitemap(config["sitemap"]) if coleta.eh_imovel(i["url"])]
    print(f"{len(itens)} imóveis no sitemap")
    feitos = 0
    for item in itens:
        if feitos >= limite:
            return
        try:
            imovel = coleta.ler_imovel(item["url"], item["imagens"])
        except Exception as erro:
            print(f"  não consegui ler {item['url']}: {erro}")
            continue
        precisa, motivo = controle.precisa_de_video(imovel, config.get("dias_para_repetir", 30))
        if precisa:
            print(f"- {item['url']} ({motivo})")
            feitos += 1
            yield imovel


def _voz(config):
    return config.get("voz") or random.choice(config.get("vozes") or ["pt-BR-FranciscaNeural"])


def rodar_agenda(config, saida, limite, registrar, sem_voz=False):
    """5.0.0: só o que tem a opção de vídeo marcada no CORE, já está no site e chegou a hora."""
    site = config.get("site_url", "https://imoplace.com.br").rstrip("/")
    imoveis, noticias = agenda.tem_pendencia(site, controle.ler_publicados(), config.get("dias_para_repetir", 30))
    fila = [("noticia", a, m) for a, m in noticias] + [("imovel", i, m) for i, m in imoveis]
    print(f"Agenda: {len(noticias)} notícia(s) e {len(imoveis)} imóvel(is) liberados; limite {limite}.")
    gerados = 0
    for tipo, item, motivo in fila:
        if gerados >= limite:
            print("Limite desta execução atingido; o restante sai na próxima.")
            break
        try:
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                if tipo == "noticia":
                    print(f"Notícia {item['codigo']} ({motivo}): {item.get('titulo')}")
                    capa = baixar_fotos([item["capa"]], tmp, 1) or baixar_capa_navegador(item["capa"], tmp)
                    if not capa:
                        print("  capa bloqueada pelo site de origem; usando a capa da marca")
                        capa = [noticia.capa_reserva(tmp / "capa_reserva.jpg", config)]
                    musica = controle.sortear_musica(controle.PASTA_MUSICAS_NOTICIAS)
                    print(f"  música: {musica.name if musica else 'nenhuma'}")
                    arquivo = noticia.gerar(item, capa[0], config, saida, musica=musica, sem_voz=sem_voz, voz=_voz(config))
                    if registrar:
                        controle.registrar_noticia(item, arquivo.name, musica.name if musica else None)
                else:
                    print(f"Imóvel {item['id']} ({motivo}): {item.get('titulo')}")
                    fotos_url = [f"{site}/{img['arquivo']}" for img in item.get("imagens") or [] if img.get("arquivo")]
                    imovel = coleta.ler_imovel(item["url"], fotos_url)
                    imovel["catalogo"] = item
                    imovel["preco"] = imovel.get("preco") or agenda.preco_txt(item)
                    fotos = baixar_fotos(imovel["imagens"], tmp, config.get("max_fotos", MAX_FOTOS_PADRAO))
                    if not fotos:
                        print("  nenhuma foto baixou, pulando")
                        continue
                    arquivo, musica = gerar_um(imovel, fotos, config, saida, sem_voz=sem_voz)
                    if registrar:
                        controle.registrar(imovel, arquivo.name, musica)
            gerados += 1
        except Exception as erro:   # um item com problema não segura os outros
            print(f"  erro, pulando: {erro}")
    print(f"{gerados} vídeo(s) gerado(s) pela agenda")
    return 0


def demo(config, saida, sem_voz, narracao2=""):
    from PIL import Image, ImageDraw

    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        cores = [((52, 73, 94), (189, 195, 199)), ((120, 66, 18), (243, 156, 18)),
                 ((22, 96, 136), (133, 193, 233)), ((30, 132, 73), (171, 235, 198)),
                 ((99, 57, 116), (215, 189, 226))]
        fotos = []
        for i, (c1, c2) in enumerate(cores):
            w, h = (1600, 1200) if i != 3 else (1200, 1600)
            img = Image.new("RGB", (w, h))
            d = ImageDraw.Draw(img)
            for x in range(w):
                k = x / w
                d.line([(x, 0), (x, h)], fill=tuple(int(c1[j] + (c2[j] - c1[j]) * k) for j in range(3)))
            for x in range(0, w, 160):
                d.line([(x, 0), (x, h)], fill=(255, 255, 255), width=3)
            d.text((60, 60), f"FOTO {i + 1}", fill=(255, 255, 255), font=render.fonte("extra", 90))
            caminho = tmp / f"foto{i}.jpg"
            img.save(caminho, quality=90)
            fotos.append(caminho)
        imovel = {
            "url": "https://imoplace.com.br/imoveis/exemplo-0000/", "codigo": "1052",
            "titulo_seo": "Apartamento Mobiliado 2 Dormitórios em Petrópolis | ImoPlace",
            "tipo": "Apartamento", "area": "65.0 m²", "dormitorios": "2", "vagas": "1",
            "bairro": "Petrópolis", "cidade": "Porto Alegre", "preco": "R$ 250.000",
        }
        if narracao2:   # 5.2.0: simula a narração do 2º slide vinda do CORE
            imovel["catalogo"] = {"video": {"gerar": True, "quando": "agora", "narracao2": narracao2}}
        gerar_um(imovel, fotos, config, saida, sem_voz=sem_voz)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", action="append", help="link de um imóvel (pode repetir)")
    ap.add_argument("--limite", type=int, default=1, help="quantos vídeos gerar a partir do sitemap")
    ap.add_argument("--registrar", action="store_true", help="anota no controle para não repetir")
    ap.add_argument("--saida", default=str(RAIZ / "saida"))
    ap.add_argument("--demo", action="store_true", help="vídeo de teste com fotos fictícias")
    ap.add_argument("--sem-voz", action="store_true", help="não chama o Edge TTS (só para teste)")
    ap.add_argument("--voz", help="força uma voz do Edge TTS (sem isso, sorteia entre as de 'vozes')")
    ap.add_argument("--narracao2", default="", help="5.2.0: com --demo, texto narrado no 2º slide")
    ap.add_argument("--agenda", action="store_true", help="5.0.0: imóveis e notícias marcados para vídeo no CORE")
    args = ap.parse_args()

    config = carregar_config()
    if args.voz:
        config["voz"] = args.voz
    marca.preparar(config)
    saida = Path(args.saida)
    if args.demo:
        demo(config, saida, args.sem_voz, args.narracao2)
        return 0
    if args.agenda and not args.url:
        return rodar_agenda(config, saida, args.limite, args.registrar, args.sem_voz)

    gerados = 0
    catalogo, _ = agenda.carregar(config.get("site_url", "https://imoplace.com.br"))   # 5.2.0: narração do 2º slide
    for imovel in escolher_imoveis(config, args.url, args.limite):
        anexar_catalogo(imovel, catalogo)
        print(f"Imóvel {imovel['codigo']}: {imovel.get('titulo_seo')}")
        if not imovel["imagens"]:
            print("  sem fotos, pulando")
            continue
        with tempfile.TemporaryDirectory() as tmp:
            fotos = baixar_fotos(imovel["imagens"], Path(tmp), config.get("max_fotos", MAX_FOTOS_PADRAO))
            if not fotos:
                print("  nenhuma foto baixou, pulando")
                continue
            arquivo, musica = gerar_um(imovel, fotos, config, saida, sem_voz=args.sem_voz)
        if args.registrar:
            controle.registrar(imovel, arquivo.name, musica)
        gerados += 1

    print(f"{gerados} vídeo(s) gerado(s)")
    return 0 if gerados or not args.url else 1


if __name__ == "__main__":
    sys.exit(main())
