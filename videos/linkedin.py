"""Publica os vídeos das notícias no perfil pessoal do LinkedIn (Videos API + Posts API).

Secret: LINKEDIN_TOKEN, gerado em linkedin.com/developers/tools/oauth/token-generator com
os escopos openid, profile e w_member_social. Vale 60 dias; o LinkedIn não renova sozinho.
"""

import os
import re
import time
from datetime import date

import requests

API = "https://api.linkedin.com"
LIMITE_TEXTO = 3000
RESERVADOS = re.compile(r"#\w+|[\\|{}@\[\]()<>#*_~]")


def configurado():
    return bool(os.environ.get("LINKEDIN_TOKEN", "").strip())


def _erro(r):
    try:
        e = r.json()
    except ValueError:
        return f"HTTP {r.status_code} {r.text[:200]}"
    return f"{e.get('message') or e.get('code') or r.text[:200]} ({r.status_code})"


def _conferir(r, etapa):
    if r.status_code == 401:
        raise RuntimeError("LinkedIn: a conexão venceu (dura 60 dias); gere um novo LINKEDIN_TOKEN")
    if not r.ok:
        raise RuntimeError(f"LinkedIn ({etapa}): {_erro(r)}")
    return r


def escapar(texto):
    """O LinkedIn corta o texto em parênteses e afins sem barra; as #hashtags ficam como estão."""
    return RESERVADOS.sub(lambda m: m[0] if len(m[0]) > 1 and "_" not in m[0] else re.sub(r"([#_\\|{}@\[\]()<>*~])", r"\\\1", m[0]), texto)


def versoes(hoje=None):
    """A API tem versão por mês e aposenta as antigas: tenta da mais nova para trás."""
    hoje = hoje or date.today()
    n = hoje.year * 12 + hoje.month - 1
    return [f"{(n - i) // 12}{(n - i) % 12 + 1:02d}" for i in range(1, 8)]


def _iniciar(cab, dono, tamanho):
    for versao in versoes():
        cab["LinkedIn-Version"] = versao
        r = requests.post(f"{API}/rest/videos?action=initializeUpload", headers=cab, timeout=60,
                          json={"initializeUploadRequest": {"owner": dono, "fileSizeBytes": tamanho,
                                                            "uploadCaptions": False, "uploadThumbnail": False}})
        if r.status_code != 426:  # 426 = versão inexistente ou aposentada
            break
    return _conferir(r, "início do envio").json()["value"]


def _esperar(cab, video):
    for _ in range(30):  # até ~5 minutos
        r = requests.get(f"{API}/rest/videos/{requests.utils.quote(video, safe='')}", headers=cab, timeout=60)
        if r.status_code == 403:  # sem permissão de consulta: dá um tempo para processar e segue
            time.sleep(45)
            return
        status = r.json().get("status") if r.ok else None
        if status == "AVAILABLE":
            return
        if status == "PROCESSING_FAILED":
            raise RuntimeError(f"LinkedIn (processamento): {r.json().get('processingFailureReason')}")
        time.sleep(10)
    raise RuntimeError("LinkedIn: o vídeo demorou demais para processar")


def publicar(caminho_video, legenda=""):
    token = os.environ["LINKEDIN_TOKEN"].strip()
    cab = {"Authorization": f"Bearer {token}", "X-Restli-Protocol-Version": "2.0.0"}
    eu = _conferir(requests.get(f"{API}/v2/userinfo", headers=cab, timeout=60), "perfil").json()
    dono = f"urn:li:person:{eu['sub']}"
    envio = _iniciar(cab, dono, caminho_video.stat().st_size)

    partes = []
    with open(caminho_video, "rb") as f:
        for parte in envio["uploadInstructions"]:
            f.seek(parte["firstByte"])
            r = requests.put(parte["uploadUrl"], data=f.read(parte["lastByte"] - parte["firstByte"] + 1), timeout=600,
                             headers={"Authorization": f"Bearer {token}", "Content-Type": "application/octet-stream"})
            partes.append(_conferir(r, "envio do arquivo").headers["ETag"].strip('"'))
    _conferir(requests.post(f"{API}/rest/videos?action=finalizeUpload", headers=cab, timeout=60,
                            json={"finalizeUploadRequest": {"video": envio["video"], "uploadToken": envio.get("uploadToken", ""),
                                                            "uploadedPartIds": partes}}), "fim do envio")
    _esperar(cab, envio["video"])

    texto = (legenda or "").strip()[:LIMITE_TEXTO]
    titulo = (texto.splitlines() or [caminho_video.stem])[0][:200]
    r = requests.post(f"{API}/rest/posts", headers=cab, timeout=60, json={
        "author": dono, "commentary": escapar(texto), "visibility": "PUBLIC",
        "distribution": {"feedDistribution": "MAIN_FEED", "targetEntities": [], "thirdPartyDistributionChannels": []},
        "content": {"media": {"title": titulo, "id": envio["video"]}},
        "lifecycleState": "PUBLISHED", "isReshareDisabledByAuthor": False})
    return _conferir(r, "publicação").headers.get("x-restli-id")
