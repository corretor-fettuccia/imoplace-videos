"""Gera uma amostra em MP3 de cada voz do Edge TTS, para comparar.

  python testar_vozes.py                         # todas as vozes pt-BR
  python testar_vozes.py --idioma pt             # pt-BR e pt-PT
  python testar_vozes.py --texto "Outro texto" --velocidade +10%
"""

import argparse
import asyncio
from pathlib import Path

import edge_tts

from gerar_videos import carregar_config
from videos import textos

TEXTO_PADRAO = ("Apartamento mobiliado com 2 dormitórios, no bairro Petrópolis, em Porto Alegre. "
                "Por 250 mil reais. Veja no Imopleice.")


async def principal(args):
    config = carregar_config()
    original = args.texto
    args.texto = textos.so_voz(textos.para_fala(original, config.get("pronuncia")), config.get("pronuncia_so_voz"))
    print(f"texto falado: {args.texto}")
    vozes = [v for v in await edge_tts.list_voices() if v["Locale"].lower().startswith(args.idioma.lower())]
    pasta = Path(args.saida)
    pasta.mkdir(parents=True, exist_ok=True)
    linhas = []
    for v in sorted(vozes, key=lambda x: x["ShortName"]):
        nome = v["ShortName"]
        destino = pasta / f"{nome}.mp3"
        try:
            await edge_tts.Communicate(args.texto, nome, rate=args.velocidade).save(str(destino))
        except Exception as erro:
            print(f"{nome}: falhou ({erro})")
            continue
        genero = "feminina" if v.get("Gender") == "Female" else "masculina"
        linhas.append(f"{nome}  ({genero}, {v['Locale']})")
        print(f"{nome}: ok")
    (pasta / "TEXTO-FALADO.txt").write_text(
        f"Você escreveu:\n{original}\n\nA voz leu (com o pronuncia.txt):\n{args.texto}\n", encoding="utf-8")
    (pasta / "LISTA-DE-VOZES.txt").write_text(
        "Para usar uma voz, copie o nome para o campo \"voz\" do config.json\n"
        "ou para o campo \"Voz\" do Run workflow.\n\n" + "\n".join(linhas) + "\n", encoding="utf-8")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--texto", default=TEXTO_PADRAO)
    ap.add_argument("--idioma", default="pt-BR")
    ap.add_argument("--velocidade", default="+5%")
    ap.add_argument("--saida", default="vozes")
    asyncio.run(principal(ap.parse_args()))
