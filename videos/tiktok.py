"""Envio de vídeos para o TikTok (Content Posting API).

1) Tenta a PUBLICAÇÃO DIRETA, com a legenda (texto do -legenda.txt). Precisa do
   escopo video.publish. Enquanto o app não for aprovado pelo TikTok, o vídeo sai
   privado e só funciona se a conta estiver no modo privado.
2) Se a publicação direta não for permitida, envia como RASCUNHO (caixa de
   entrada do app do TikTok); aí a legenda é colada à mão.

Secrets: TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET e TIKTOK_REFRESH_TOKEN (gerado
na página de conexão). Opcional: TIKTOK_MODO=rascunho força o rascunho.

O TikTok troca o refresh token a cada renovação e o antigo para de valer. Por isso
o novo é gravado de volta no Secret, com o SECRETS_TOKEN (token do GitHub restrito
a este repositório, com permissão Secrets: Read and write).
"""

import os
import subprocess
import time

import requests

API = "https://open.tiktokapis.com/v2"
ESCOPO = "user.info.basic,video.publish,video.upload"
LIMITE_LEGENDA = 2200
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


def _gravar_secret(nome, valor):
    """Grava um Secret do repositório pelo gh (o valor vai pela entrada padrão, fora do log)."""
    repo = os.environ.get("GITHUB_REPOSITORY", "").strip()
    gh_token = os.environ.get("SECRETS_TOKEN", "").strip()
    if not repo or not gh_token:
        raise RuntimeError("TikTok: falta o Secret SECRETS_TOKEN, usado para guardar a chave nova do TikTok")
    for tentativa in range(3):
        try:
            r = subprocess.run(["gh", "secret", "set", nome, "--repo", repo], input=valor, text=True,
                               capture_output=True, timeout=60, env={**os.environ, "GH_TOKEN": gh_token})
            if r.returncode == 0:
                return
            erro = r.stderr.strip()[:200]
        except subprocess.TimeoutExpired:
            erro = "tempo esgotado"
        if tentativa < 2:
            time.sleep(3)
    raise RuntimeError(f"TikTok: não consegui gravar o Secret {nome} (confira o SECRETS_TOKEN): {erro}")


_acesso = None  # uma renovação por execução, mesmo com vários vídeos


def _access_token():
    global _acesso
    if _acesso is None:
        _acesso = _renovar()
    return _acesso


def _renovar():
    chave, segredo, refresh = credenciais()
    # Testa a gravação ANTES de renovar: renovar sem conseguir guardar a chave nova perde a conexão.
    _gravar_secret("TIKTOK_ULTIMA_RENOVACAO", time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    resp = _token({"client_key": chave, "client_secret": segredo,
                   "grant_type": "refresh_token", "refresh_token": refresh})
    novo = (resp.get("refresh_token") or "").strip()
    if novo and novo != refresh:
        try:
            _gravar_secret("TIKTOK_REFRESH_TOKEN", novo)
            print("  TikTok: chave renovada e guardada nos Secrets")
        except RuntimeError as e:  # o acesso atual ainda serve para publicar agora
            print(f"::error::{e}. Refaça a conexão do TikTok antes do próximo envio.")
    dias = int(resp.get("refresh_expires_in") or 0) // 86400
    if dias and dias < 30:
        print(f"  TikTok: a conexão vence em {dias} dias; gere um novo TIKTOK_REFRESH_TOKEN na página de conexão.")
    return resp["access_token"]


def _erro(resp, r):
    e = (resp or {}).get("error") or {}
    return f"{e.get('message') or r.text[:200]} ({e.get('code') or r.status_code})"


class DiretoNaoPermitido(Exception):
    """A publicação direta não está liberada (escopo ou app ainda sem aprovação)."""


def _ok(resp, r):
    return r.ok and (resp.get("error") or {}).get("code", "ok") == "ok"


def _privacidade(cab):
    r = requests.post(f"{API}/post/publish/creator_info/query/", headers=cab, timeout=60)
    resp = r.json() if r.content else {}
    if not _ok(resp, r):
        raise DiretoNaoPermitido(f"TikTok (dados da conta): {_erro(resp, r)}")
    opcoes = (resp.get("data") or {}).get("privacy_level_options") or []
    for nivel in ("PUBLIC_TO_EVERYONE", "FOLLOWER_OF_CREATOR", "MUTUAL_FOLLOW_FRIENDS", "SELF_ONLY"):
        if nivel in opcoes:
            return nivel
    raise DiretoNaoPermitido("TikTok: a conta não informou opções de privacidade")


def _partes(tamanho):
    if tamanho <= 64 * MB:
        return tamanho, 1
    pedaco = 10 * MB
    return pedaco, tamanho // pedaco  # o último pedaço leva o resto


def _iniciar(cab, caminho_video, legenda):
    """Abre o envio: direto com legenda, ou rascunho. Devolve (publish_id, upload_url, modo)."""
    tamanho = caminho_video.stat().st_size
    pedaco, partes = _partes(tamanho)
    fonte = {"source": "FILE_UPLOAD", "video_size": tamanho,
             "chunk_size": pedaco, "total_chunk_count": partes}
    if os.environ.get("TIKTOK_MODO", "").strip().lower() != "rascunho":
        try:
            info = {"title": (legenda or "").strip()[:LIMITE_LEGENDA],
                    "privacy_level": _privacidade(cab),
                    "disable_comment": False, "disable_duet": False, "disable_stitch": False}
            r = requests.post(f"{API}/post/publish/video/init/", headers=cab, timeout=60,
                              json={"post_info": info, "source_info": fonte})
            resp = r.json() if r.content else {}
            if not _ok(resp, r):
                raise DiretoNaoPermitido(f"TikTok (publicação direta): {_erro(resp, r)}")
            return resp["data"]["publish_id"], resp["data"]["upload_url"], "direto"
        except DiretoNaoPermitido as e:
            print(f"  {e}")
            print("  TikTok: publicação direta não liberada; enviando como rascunho")
    r = requests.post(f"{API}/post/publish/inbox/video/init/", headers=cab, timeout=60,
                      json={"source_info": fonte})
    resp = r.json() if r.content else {}
    if not _ok(resp, r):
        raise RuntimeError(f"TikTok (início do envio): {_erro(resp, r)}")
    return resp["data"]["publish_id"], resp["data"]["upload_url"], "rascunho"


def publicar(caminho_video, legenda=""):
    token = _access_token()
    tamanho = caminho_video.stat().st_size
    pedaco, partes = _partes(tamanho)
    cab = {"Authorization": f"Bearer {token}", "Content-Type": "application/json; charset=UTF-8"}
    publish_id, upload_url, modo = _iniciar(cab, caminho_video, legenda)
    print(f"  TikTok: modo {modo}")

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
    print("  TikTok: enviado, mas ainda processando; confira o app em alguns minutos")
    return publish_id
