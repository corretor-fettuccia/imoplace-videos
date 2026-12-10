"""Publica os vídeos de saida/ no Facebook, Instagram (Reels), YouTube (Shorts) e TikTok (rascunho).

Facebook e Instagram baixam o vídeo de um link público (o workflow coloca no GitHub Pages);
YouTube e TikTok recebem o arquivo direto. Rede sem chaves nos Secrets é pulada.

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

from videos import linkedin, tiktok, youtube

API = "https://graph.facebook.com/v21.0"
API_VIDEO = "https://graph-video.facebook.com/v21.0"
RAIZ = Path(__file__).resolve().parent
PUBLICADOS = RAIZ / "dados" / "publicados.json"
NOMES = {"facebook": "Facebook", "instagram": "Instagram", "youtube": "YouTube", "tiktok": "TikTok", "linkedin": "LinkedIn"}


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
            falhas = [x for x in registro.pop("falhas", []) if x != rede]
            if falhas:
                registro["falhas"] = falhas
    PUBLICADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def anotar_falha(video, rede):
    """Guarda a rede que falhou: a limpeza segura o vídeo por mais tempo, para dar para reenviar."""
    try:
        dados = json.loads(PUBLICADOS.read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError):
        return
    for registro in dados.values():
        if registro.get("video") == video:
            registro["falhas"] = sorted({*registro.get("falhas", []), rede})
    PUBLICADOS.write_text(json.dumps(dados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--base-url", default="", help="endereço público da pasta com os vídeos (Facebook/Instagram)")
    ap.add_argument("--pasta", default=str(RAIZ / "saida"))
    ap.add_argument("--redes", default="facebook,instagram,youtube,tiktok,linkedin")
    args = ap.parse_args()

    token = os.environ.get("META_TOKEN", "").strip()
    page_id = os.environ.get("FB_PAGE_ID", "").strip()
    ig_id = os.environ.get("IG_USER_ID", "").strip()
    redes = {r.strip() for r in args.redes.split(",") if r.strip()}

    # Cada rede só entra se tiver as chaves; sem chave, avisa e pula (não é erro).
    ativas = set()
    for rede, ok, falta in (
        ("facebook", token and page_id, "META_TOKEN e FB_PAGE_ID"),
        ("instagram", token and ig_id, "META_TOKEN e IG_USER_ID"),
        ("youtube", youtube.configurado(), "YT_CLIENT_ID, YT_CLIENT_SECRET e YT_REFRESH_TOKEN"),
        ("tiktok", tiktok.configurado(), "TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET e TIKTOK_REFRESH_TOKEN"),
        ("linkedin", linkedin.configurado(), "LINKEDIN_TOKEN"),
    ):
        if rede not in redes:
            continue
        if ok:
            ativas.add(rede)
        else:
            print(f"{NOMES[rede]}: sem {falta} nos Secrets; pulando.")
    if not ativas:
        print("Nenhuma rede com chaves configuradas: nada foi publicado.")
        return 0
    print(f"Publicando em: {', '.join(sorted(ativas))}")

    precisa_link = bool(ativas & {"facebook", "instagram"})
    if precisa_link and not args.base_url:
        print("Facebook/Instagram precisam do link público (--base-url); pulando essas redes.")
        ativas -= {"facebook", "instagram"}
        precisa_link = False
    token_fb = token_da_pagina(page_id, token) if "facebook" in ativas else token

    falhas = 0
    for video in sorted(Path(args.pasta).glob("*.mp4")):
        legenda_arq = video.with_name(video.stem + "-legenda.txt")
        legenda = legenda_arq.read_text(encoding="utf-8") if legenda_arq.exists() else ""
        print(video.name)
        tarefas = []
        if precisa_link:
            url = f"{args.base_url.rstrip('/')}/{video.name}"
            print(f"  link público: {url}")
            if esperar_link(url):
                if "facebook" in ativas:
                    tarefas.append(("facebook", "Facebook", lambda: publicar_facebook(page_id, token_fb, url, legenda)))
                if "instagram" in ativas:
                    tarefas.append(("instagram", "Instagram", lambda: publicar_instagram(ig_id, token, url, legenda)))
            else:
                print("  o link público não respondeu; Facebook e Instagram pulados")
                falhas += 1
                for rede in sorted(ativas & {"facebook", "instagram"}):
                    anotar_falha(video.name, rede)
        if "youtube" in ativas:
            tarefas.append(("youtube", "YouTube", lambda: youtube.publicar(video, legenda)))
        if "tiktok" in ativas:
            tarefas.append(("tiktok", "TikTok", lambda: tiktok.publicar(video, legenda)))
        if "linkedin" in ativas and video.name.startswith("noticia-"):  # LinkedIn: só as notícias
            tarefas.append(("linkedin", "LinkedIn", lambda: linkedin.publicar(video, legenda)))
        for rede, nome, fazer in tarefas:
            try:
                id_post = fazer()
                print(f"  {nome}: publicado ({id_post})")
                anotar(video.name, rede, id_post)
            except Exception as e:
                print(f"  {e}")
                falhas += 1
                anotar_falha(video.name, rede)
    return 1 if falhas else 0


if __name__ == "__main__":
    sys.exit(main())
