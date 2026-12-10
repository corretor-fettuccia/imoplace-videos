"""LinkedIn: só notícias, texto com escape e envio em partes."""
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import publicar  # noqa: E402
from videos import linkedin  # noqa: E402


def resp(status=200, corpo=None, **cab):
    return mock.Mock(status_code=status, ok=status < 400, headers=cab, text="", json=lambda: corpo or {})


class LinkedIn(unittest.TestCase):
    def setUp(self):
        for p in (mock.patch.dict(os.environ, {"LINKEDIN_TOKEN": "t"}), mock.patch.object(linkedin.time, "sleep")):
            p.start()
            self.addCleanup(p.stop)

    def test_escape(self):
        self.assertEqual(linkedin.escapar("Alta (7,63%) #itbi a_b #1"), r"Alta \(7,63%\) #itbi a\_b #1")
        self.assertEqual(linkedin.escapar("nota # solta"), r"nota \# solta")

    def test_versoes_viram_o_ano(self):
        self.assertEqual(linkedin.versoes(date(2027, 1, 5))[:2], ["202612", "202611"])

    def test_fluxo(self):
        inicio = {"value": {"video": "urn:li:video:1", "uploadToken": "", "uploadInstructions": [
            {"firstByte": 0, "lastByte": 3, "uploadUrl": "u1"}, {"firstByte": 4, "lastByte": 5, "uploadUrl": "u2"}]}}
        with tempfile.TemporaryDirectory() as tmp:
            v = Path(tmp) / "noticia-x.mp4"
            v.write_bytes(b"abcdef")
            with mock.patch.object(linkedin.requests, "get", side_effect=[resp(corpo={"sub": "eu"}), resp(corpo={"status": "AVAILABLE"})]), \
                    mock.patch.object(linkedin.requests, "put", side_effect=[resp(ETag='"p1"'), resp(ETag="p2")]) as put, \
                    mock.patch.object(linkedin.requests, "post", side_effect=[
                        resp(426), resp(corpo=inicio), resp(), resp(201, **{"x-restli-id": "urn:li:share:9"})]) as post:
                self.assertEqual(linkedin.publicar(v, "Título (novo)\n\nhttps://x/\n"), "urn:li:share:9")
        self.assertEqual([c.kwargs["data"] for c in put.call_args_list], [b"abcd", b"ef"])
        self.assertEqual(post.call_args_list[2].kwargs["json"]["finalizeUploadRequest"]["uploadedPartIds"], ["p1", "p2"])
        self.assertEqual(post.call_args.kwargs["json"]["author"], "urn:li:person:eu")

    def test_so_noticias(self):
        with tempfile.TemporaryDirectory() as tmp:
            for n in ("imovel-1.mp4", "noticia-a.mp4"):
                (Path(tmp) / n).write_bytes(b"x")
            with mock.patch.object(sys, "argv", ["publicar.py", "--pasta", tmp, "--redes", "linkedin"]), \
                    mock.patch.object(publicar, "anotar"), \
                    mock.patch.object(linkedin, "publicar", return_value="1") as pub:
                self.assertEqual(publicar.main(), 0)
        self.assertEqual([c.args[0].name for c in pub.call_args_list], ["noticia-a.mp4"])


if __name__ == "__main__":
    unittest.main()
