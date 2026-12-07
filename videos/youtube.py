"""Envio de vídeos para o YouTube (Shorts) pela YouTube Data API v3.

Secrets: YT_CLIENT_ID, YT_CLIENT_SECRET e YT_REFRESH_TOKEN (gerado na página
de conexão: https://<usuário>.github.io/imoplace-videos/conectar/).

Atenção: enquanto o projeto do Google Cloud não passar pela auditoria da API do
YouTube, todo vídeo enviado fica travado como Privado.
"""

import os
import re

import requests

TOKEN_URL = "https://oauth2.googleapis.com/token"
UPLOAD_URL = "https://www.googleapis.com/upload/youtube/v3/videos"
ESCOPO = "https://www.googleapis.com/auth/youtube.upload"


def credenciais():
    cid = os.environ.get("YT_CLIENT_ID", "").strip()
    segredo = os.environ.get("YT_CLIENT_SECRET", "").strip()
    refresh = os.environ.get("YT_REFRESH_TOKEN", "").strip()
    return cid, segredo, refresh


def configurado():
    return all(credenciais())


def _access_token():
    cid, segredo, refresh = credenciais()
    r = requests.post(TOKEN_URL, timeout=60, data={
        "client_id": cid, "client_secret": segredo,
        "refresh_token": refresh, "grant_type": "refresh_token"})
    dados = r.json() if r.content else {}
    if not r.ok or "access_token" not in dados:
        dica = ""
        if dados.get("error") == "invalid_grant":
            dica = (" A autorização venceu ou foi revogada: gere um novo YT_REFRESH_TOKEN na página de conexão"
                    " (e deixe a tela de consentimento do Google em produção, senão vence em 7 dias).")
        raise RuntimeError(f"YouTube (login): {dados.get('error_description') or dados.get('error') or r.status_code}.{dica}")
    return dados["access_token"]


def _limpar(texto):
    return re.sub(r"[<>]", "", texto or "").strip()


def publicar(caminho_video, legenda):
    linhas = [l for l in (legenda or "").splitlines()]
    titulo = _limpar(linhas[0] if linhas else caminho_video.stem)
    sufixo = " #Shorts"
    titulo = (titulo[:100 - len(sufixo)].rstrip() + sufixo) if titulo else "Imóvel à venda #Shorts"
    descricao = _limpar(legenda)[:4900]
    tags = [t.lstrip("#") for t in re.findall(r"#\w+", legenda or "")][:15]

    token = _access_token()
    tamanho = caminho_video.stat().st_size
    r = requests.post(UPLOAD_URL, timeout=60,
                      params={"uploadType": "resumable", "part": "snippet,status"},
                      headers={"Authorization": f"Bearer {token}",
                               "X-Upload-Content-Type": "video/mp4",
                               "X-Upload-Content-Length": str(tamanho)},
                      json={"snippet": {"title": titulo, "description": descricao,
                                        "tags": tags, "categoryId": "22",
                                        "defaultLanguage": "pt-BR"},
                            "status": {"privacyStatus": "public",
                                       "selfDeclaredMadeForKids": False}})
    if not r.ok or "Location" not in r.headers:
        raise RuntimeError(f"YouTube (início do envio): {_erro(r)}")
    with open(caminho_video, "rb") as f:
        r = requests.put(r.headers["Location"], data=f, timeout=900,
                         headers={"Authorization": f"Bearer {token}",
                                  "Content-Type": "video/mp4",
                                  "Content-Length": str(tamanho)})
    if not r.ok:
        raise RuntimeError(f"YouTube (envio): {_erro(r)}")
    dados = r.json()
    status = (dados.get("status") or {}).get("privacyStatus")
    if status and status != "public":
        print(f"  YouTube: o vídeo ficou como '{status}' (projeto ainda sem auditoria da API do YouTube)")
    return dados.get("id")


def _erro(r):
    try:
        e = r.json().get("error", {})
        return f"{e.get('message')} (código {e.get('code')})"
    except ValueError:
        return r.text[:300]
