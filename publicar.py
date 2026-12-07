"""Publica os vídeos de saida/ na página do Facebook e no Instagram (Reels) pela API da Meta.

Os vídeos precisam estar num link público (o workflow coloca no GitHub Pages).
Sem as chaves META_TOKEN, FB_PAGE_ID e IG_USER_ID nos Secrets, não faz nada.

  python publicar.py --base-url https://usuario.github.io/imoplace-videos/v
"""

import argparse
import json
import os
import sys
import time
from datetime import date
from pathlib import Path

import requests

API = "https://graph.facebook.com/v21.0"
API_VIDEO = "https://graph-video.facebook.com/v21.0"
RAIZ = Path(__file__).resolve().parent
PUBLICADOS = RAIZ / "dados" / "publicados.json"


def erro_meta(r):
    try:
        e = r.json().get("error", {})
        return f"{e.get('message')} (código {e.get('code')})"
    except ValueError:
        return r.text[:300]


def esperar_link(url, minutos=6):
    """O GitHub Pages leva um pouco para servir o arquivo novo."""
    fim = time.time() + minutos * 60
    while time.time() < fim:
        try:
            r = requests.head(url, timeout=20, allow_redirects=True)
            if r.status_code == 200:
                return True
        except requests.RequestException:
            pass
        time.sleep(15)
    return False


def token_da_pagina(page_id, token):
    """Para postar na Página, a Meta exige o token DA PÁGINA, não o do usuário/app.
    Troca o META_TOKEN pelo token da Página; se não conseguir, usa o próprio META_TOKEN."""
    try:
        r = requests.get(f"{API}/{page_id}", timeout=60,
                         params={"fields": "access_token", "access_token": token})
    except requests.RequestException as e:
        print(f"  Facebook: não consegui buscar o token da Página ({e}); usando o META_TOKEN")
        return token
    if r.ok and r.json().get("access_token"):
        return r.json()["access_token"]
    print(f"  Facebook: não consegui o token da Página ({erro_meta(r)}); usando o META_TOKEN")
    return token


def publicar_facebook(page_id, token, video_url, legenda):
    r = requests.post(f"{API_VIDEO}/{page_id}/videos", timeout=300, data={
        "file_url": video_url, "description": legenda, "access_token": token})
    if not r.ok:
        msg = f"Facebook: {erro_meta(r)}"
        if "permission" in msg.lower() or "(código 100)" in msg or "(código 200)" in msg:
            msg += ("\n  Dica: no Meta Business Suite, atribua o usuário do token à Página com"
                    " permissão de Conteúdo e gere o token com pages_manage_posts,"
                    " pages_read_engagement e publish_video.")
        raise RuntimeError(msg)
    return r.json().get("id")


def publicar_instagram(ig_id, token, video_url, legenda):
    r = requests.post(f"{API}/{ig_id}/media", timeout=120, data={
        "media_type": "REELS", "video_url": video_url, "caption": legenda,
        "share_to_feed": "true", "access_token": token})
    if not r.ok:
        raise RuntimeError(f"Instagram (envio): {erro_meta(r)}")
    container = r.json()["id"]
    for _ in range(60):  # até 10 minutos processando
        s = requests.get(f"{API}/{container}", timeout=60,
                         params={"fields": "status_code,status", "access_token": token}).json()
        if s.get("status_code") == "FINISHED":
            break
        if s.get("status_code") in ("ERROR", "EXPIRED"):
            raise RuntimeError(f"Instagram (processamento): {s.get('status')}")
        time.sleep(10)
    else:
        raise RuntimeError("Instagram: o vídeo demorou demais para processar")
    r = requests.post(f"{API}/{ig_id}/media_publish", timeout=120,
                      data={"creation_id": container, "access_token": token})
    if not r.ok:
        raise RuntimeError(f"Instagram (publicação): {erro_meta(r)}")
    return r.json().get("id")


def anotar(video, rede, id_post):
    try:
        dados = json.loads(PUBLICADOS.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return
    for registro in dados.values():
        if registro.get("video") == video:
            redes = [x for x in registro.get("redes", []) if x.get("rede") != rede]
            redes.append({"rede": rede, "id": id_post, "data": date.today().isoformat()})
            registro["redes"] = redes
    PUBLICADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", required=True, help="endereço público da pasta com os vídeos")
    ap.add_argument("--pasta", default=str(RAIZ / "saida"))
    ap.add_argument("--redes", default="facebook,instagram")
    args = ap.parse_args()

    token = os.environ.get("META_TOKEN", "").strip()
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    ig_id = os.environ.get("IG_USER_ID", "").strip()
    if not token:
        print("Sem META_TOKEN nos Secrets: nada foi publicado.")
        return 0
    redes = {r.strip() for r in args.redes.split(",") if r.strip()}
    print(f"Publicando em: {', '.join(sorted(redes))}")

    token_fb = token_da_pagina(page_id, token) if ("facebook" in redes and page_id) else token

    falhas = 0
    for video in sorted(Path(args.pasta).glob("*.mp4")):
        legenda_arq = video.with_name(video.stem + "-legenda.txt")
        legenda = legenda_arq.read_text(encoding="utf-8") if legenda_arq.exists() else ""
        url = f"{args.base_url.rstrip('/')}/{video.name}"
        print(f"{video.name}: {url}")
        if not esperar_link(url):
            print("  o link público não respondeu; pulando")
            falhas += 1
            continue
        if "facebook" in redes and page_id:
            try:
                id_post = publicar_facebook(page_id, token_fb, url, legenda)
                print(f"  Facebook: publicado ({id_post})")
                anotar(video.name, "facebook", id_post)
            except Exception as e:
                print(f"  {e}")
                falhas += 1
        if "instagram" in redes and ig_id:
            try:
                id_post = publicar_instagram(ig_id, token, url, legenda)
                print(f"  Instagram: publicado ({id_post})")
                anotar(video.name, "instagram", id_post)
            except Exception as e:
                print(f"  {e}")
                falhas += 1
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
