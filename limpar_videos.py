"""Apaga da página de downloads (release "videos") a mídia que já foi publicada.

- Vídeo: 24 horas depois de publicado; 7 dias se alguma rede falhou (dá tempo de reenviar).
- Legenda (.txt): 7 dias, porque é colada à mão nos rascunhos do TikTok.
- Vídeo sem nenhuma publicação registrada não é apagado.
Só mexe na release: os posts das redes e o controle (dados/publicados.json) ficam como estão.

  python limpar_videos.py            # só mostra o que sairia
  python limpar_videos.py --apagar   # apaga de verdade
"""

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

PUBLICADOS = Path(__file__).resolve().parent / "dados" / "publicados.json"
BRASILIA = timezone(timedelta(hours=-3))
PRAZO_VIDEO = timedelta(hours=24)
PRAZO_LONGO = timedelta(days=7)


def _quando(texto):
    d = datetime.fromisoformat(texto.replace("Z", "+00:00"))
    return d if d.tzinfo else d.replace(tzinfo=BRASILIA)


def _publicado_em(registro):
    if registro.get("momento"):
        return _quando(registro["momento"])
    return _quando(registro["data"] + "T23:59:59")  # registro antigo, sem hora: conta do fim do dia


def vencidos(arquivos, publicados, agora):
    """Arquivos da release que já podem sair."""
    por_video = {r["video"]: r for r in publicados.values() if r.get("video") and r.get("redes")}
    saida = []
    for arq in arquivos:
        nome = arq["name"]
        if nome.endswith("-legenda.txt"):
            video, legenda = nome[:-len("-legenda.txt")] + ".mp4", True
        elif nome.endswith(".mp4"):
            video, legenda = nome, False
        else:
            continue
        registro = por_video.get(video)
        if not registro:
            continue
        prazo = PRAZO_LONGO if legenda or registro.get("falhas") else PRAZO_VIDEO
        # Conta do mais recente: publicação ou envio do arquivo (o vídeo pode ter sido refeito).
        base = max(_publicado_em(registro), _quando(arq["updated_at"]))
        if agora - base >= prazo:
            saida.append(arq)
    return saida


def _gh(*args):
    return subprocess.run(["gh", "api", *args], capture_output=True, text=True, timeout=120)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apagar", action="store_true")
    args = ap.parse_args()
    repo = os.environ["GITHUB_REPOSITORY"]
    r = _gh(f"repos/{repo}/releases/tags/videos", "--jq", ".id")
    if r.returncode:
        print(f"Não consegui ler a release: {r.stderr.strip()[:200]}")
        return 1
    r = _gh("--paginate", f"repos/{repo}/releases/{r.stdout.strip()}/assets?per_page=100",
            "--jq", ".[] | {id, name, size, updated_at} | tojson")
    if r.returncode:
        print(f"Não consegui listar os arquivos: {r.stderr.strip()[:200]}")
        return 1
    arquivos = [json.loads(x) for x in r.stdout.splitlines() if x.strip()]
    publicados = json.loads(PUBLICADOS.read_text(encoding="utf-8"))
    lista = vencidos(arquivos, publicados, datetime.now(timezone.utc))
    falhas = 0
    for arq in lista:
        if args.apagar:
            # Pelo id: se o vídeo foi refeito nesse meio-tempo, o novo tem outro id e não é tocado.
            r = _gh("-X", "DELETE", f"repos/{repo}/releases/assets/{arq['id']}")
            if r.returncode and "404" not in r.stderr:
                print(f"  não apagou {arq['name']}: {r.stderr.strip()[:200]}")
                falhas += 1
                continue
        print(f"  {'apagado' if args.apagar else 'sairia'}: {arq['name']}")
    mb = sum(a["size"] for a in lista) / 1024 / 1024
    print(f"{len(lista)} de {len(arquivos)} arquivo(s), {mb:.1f} MB{'' if args.apagar else ' (simulação)'}")
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
