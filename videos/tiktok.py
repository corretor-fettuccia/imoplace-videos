"""Envio de vídeos para o TikTok como RASCUNHO (Content Posting API, caixa de entrada).

O vídeo chega nas notificações do app do TikTok; lá você coloca a legenda (o texto
do -legenda.txt), escolhe uma música do TikTok se quiser e publica.

Secrets: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET e TIKTOK_REFRESH_TOKEN (gerado
na página de conexão; vale 1 ano). Escopo do app: video.upload.
"""

import os
import time

import requests

API = "https://open.tiktokapis.com/v2"
ESCOPO = "user.info.basic,video.upload"
MB = 1024 * 1024


def credenciais():
    chave = os.environ.get("TIKTOK_CLIENT_KEY", "").strip()
    segredo = os.environ.get("TIKTOK_CLIENT_SECRET", "").strip()
    refresh = os.environ.get("TIKTOK_REFRESH_TOKEN", "").strip()
    return chave, segredo, refresh


def configurado():
    return all(credenciais())


def _token(dados):
    r = requests.post(f"{API}/oauth/token/", timeout=60, data=dados,
                      headers={"Content-Type": "application/x-www-form-urlencoded"})
    resp = r.json() if r.content else {}
    if not r.ok or "access_token" not in resp:
        raise RuntimeError(f"TikTok (login): {resp.get('error_description') or resp.get('error') or r.status_code}")
    return resp


def _access_token():
    chave, segredo, refresh = credenciais()
    resp = _token({"client_key": chave, "client_secret": segredo,
                   "grant_type": "refresh_token", "refresh_token": refresh})
    dias = int(resp.get("refresh_expires_in") or 0) // 86400
    if dias and dias < 30:
        print(f"  TikTok: a conexão vence em {dias} dias; gere um novo TIKTOK_REFRESH_TOKEN na página de conexão.")
    return resp["access_token"]


def _erro(resp, r):
    e = (resp or {}).get("error") or {}
    return f"{e.get('message') or r.text[:200]} ({e.get('code') or r.status_code})"


def publicar(caminho_video, legenda=""):
    token = _access_token()
    tamanho = caminho_video.stat().st_size
    if tamanho <= 64 * MB:
        pedaco, partes = tamanho, 1
    else:
        pedaco = 10 * MB
        partes = tamanho // pedaco  # o último pedaço leva o resto
    cab = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}
    r = requests.post(f"{API}/post/publish/inbox/video/init/", headers=cab, timeout=60, json={
        "source_info": {"source": "FILE_UPLOAD", "video_size": tamanho,
                        "chunk_size": pedaco, "total_chunk_count": partes}})
    resp = r.json() if r.content else {}
    if not r.ok or (resp.get("error") or {}).get("code", "ok") != "ok":
        raise RuntimeError(f"TikTok (início do envio): {_erro(resp, r)}")
    publish_id = resp["data"]["publish_id"]
    upload_url = resp["data"]["upload_url"]

    with open(caminho_video, "rb") as f:
        for i in range(partes):
            inicio = i * pedaco
            fim = tamanho - 1 if i == partes - 1 else inicio + pedaco - 1
            f.seek(inicio)
            corpo = f.read(fim - inicio + 1)
            r = requests.put(upload_url, data=corpo, timeout=600, headers={
                "Content-Type": "video/mp4", "Content-Length": str(len(corpo)),
                "Content-Range": f"bytes {inicio}-{fim}/{tamanho}"})
            if r.status_code not in (200, 201, 206):
                raise RuntimeError(f"TikTok (envio do arquivo): HTTP {r.status_code} {r.text[:200]}")

    for _ in range(30):  # até ~5 minutos
        s = requests.post(f"{API}/post/publish/status/fetch/", headers=cab, timeout=60,
                          json={"publish_id": publish_id})
        dados = (s.json() if s.content else {}).get("data") or {}
        status = dados.get("status")
        if status in ("SEND_TO_USER_INBOX", "PUBLISH_COMPLETE"):
            return publish_id
        if status == "FAILED":
            raise RuntimeError(f"TikTok (processamento): {dados.get('fail_reason')}")
        time.sleep(10)
    print("  TikTok: enviado, mas ainda processando; confira as notificações do app em alguns minutos")
    return publish_id
