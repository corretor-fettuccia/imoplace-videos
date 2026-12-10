"""Limpeza da mídia já publicada e anotação de falhas."""
import json
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import limpar_videos  # noqa: E402
import publicar  # noqa: E402

AGORA = datetime(2026, 12, 10, 18, 0, tzinfo=timezone.utc)  # 15:00 em Brasília


def nomes(registro, enviado="2026-12-01T00:00:00Z"):
    arqs = [{"id": i, "name": n, "size": 1, "updated_at": enviado} for i, n in enumerate(("a.mp4", "a-legenda.txt"))]
    return [x["name"] for x in limpar_videos.vencidos(arqs, {"u": dict(registro, video="a.mp4")}, AGORA)]


class Limpeza(unittest.TestCase):
    R = [{"rede": "facebook"}]

    def test_24_horas(self):
        self.assertEqual(nomes({"momento": "2026-12-09T15:00-03:00", "redes": self.R}), ["a.mp4"])
        self.assertEqual(nomes({"momento": "2026-12-09T15:01-03:00", "redes": self.R}), [])

    def test_falha_segura_7_dias(self):
        r = {"redes": self.R, "falhas": ["tiktok"]}
        self.assertEqual(nomes(dict(r, momento="2026-12-08T15:00-03:00")), [])
        self.assertEqual(nomes(dict(r, momento="2026-12-03T15:00-03:00")), ["a.mp4", "a-legenda.txt"])

    def test_nunca_publicado_fica(self):
        self.assertEqual(nomes({"momento": "2026-11-01T15:00-03:00", "redes": []}), [])

    def test_video_refeito_agora_fica(self):
        self.assertEqual(nomes({"momento": "2026-12-01T15:00-03:00", "redes": self.R}, "2026-12-10T17:00:00Z"), [])

    def test_anota_falha_e_limpa_no_reenvio(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "p.json"
            arq.write_text(json.dumps({"u": {"video": "a.mp4", "redes": []}}))
            with mock.patch.object(publicar, "PUBLICADOS", arq):
                publicar.anotar_falha("a.mp4", "tiktok")
                self.assertEqual(json.loads(arq.read_text())["u"]["falhas"], ["tiktok"])
                publicar.anotar("a.mp4", "tiktok", "1")
                self.assertNotIn("falhas", json.loads(arq.read_text())["u"])


if __name__ == "__main__":
    unittest.main()
