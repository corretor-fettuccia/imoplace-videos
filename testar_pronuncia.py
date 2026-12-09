"""Gera um MP3 por voz com cada palavra do pronuncia.txt falada antes e depois da troca."""

import time
from pathlib import Path

import edge_tts

from gerar_videos import carregar_config


def falar(texto, voz, velocidade, destino, tentativas=4):
    for n in range(1, tentativas + 1):
        try:
            edge_tts.Communicate(texto, voz, rate=velocidade).save_sync(str(destino))
            return
        except Exception as erro:  # o Edge TTS às vezes fecha a conexão
            print(f"{voz}: tentativa {n} falhou ({erro})")
            if n == tentativas:
                raise
            time.sleep(15 * n)


def main():
    config = carregar_config()
    trocas = {**config["pronuncia_so_voz"], **config["pronuncia"]}
    pasta = Path("pronuncia")
    pasta.mkdir(exist_ok=True)
    falas, lista = [], []
    for n, (escrita, falada) in enumerate(trocas.items(), start=1):
        # unidades coladas em número são testadas com um número na frente
        antes, depois = (f"159{escrita}", f"159 {falada}") if escrita in ("m²", "/mês") else (escrita, falada)
        falas.append(f"Número {n}. Antes: {antes}. Depois: {depois}.")
        lista.append(f"{n}. {antes}  ->  {depois}")
    (pasta / "LISTA.txt").write_text("\n".join(lista) + "\n", encoding="utf-8")
    for voz in config["vozes"]:
        destino = pasta / f"{voz}.mp3"
        falar("\n".join(falas), voz, config.get("velocidade_voz", "+5%"), destino)
        print(f"{destino}: ok")


if __name__ == "__main__":
    main()
