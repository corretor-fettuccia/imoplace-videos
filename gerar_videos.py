"""Gera vídeos verticais (Reels/TikTok) dos imóveis publicados no imoplace.com.br.

Exemplos:
  python gerar_videos.py                      # próximo imóvel que ainda não tem vídeo
  python gerar_videos.py --limite 4           # até 4 imóveis
  python gerar_videos.py --url https://imoplace.com.br/imoveis/...-1052/
  python gerar_videos.py --registrar          # anota no controle para não repetir por 30 dias
  python gerar_videos.py --demo               # vídeo de teste com fotos fictícias, sem internet
"""

import argparse
import json
import random
import shutil
import sys
import tempfile
from pathlib import Path

from videos import audio, coleta, controle, marca, narracao, render, textos

RAIZ = Path(__file__).resolve().parent
MAX_FOTOS_PADRAO = 8


def carregar_config():
    return json.loads((RAIZ / "config.json").read_text(encoding="utf-8"))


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


def gerar_um(imovel, fotos, config, saida, sem_voz=False):
    """Gera o MP4 e a legenda do post. Devolve (caminho do vídeo, música usada)."""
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


def demo(config, saida, sem_voz):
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
    args = ap.parse_args()

    config = carregar_config()
    if args.voz:
        config["voz"] = args.voz
    marca.preparar(config)
    saida = Path(args.saida)
    if args.demo:
        demo(config, saida, args.sem_voz)
        return 0

    gerados = 0
    for imovel in escolher_imoveis(config, args.url, args.limite):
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
