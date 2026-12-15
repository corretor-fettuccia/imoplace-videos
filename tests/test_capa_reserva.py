"""Capa da marca quando o site de origem bloqueia a foto da notícia."""
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image

import gerar_videos
from videos import noticia


class CapaReserva(unittest.TestCase):
    def test_gera_imagem_com_logo(self):
        with tempfile.TemporaryDirectory() as tmp:
            destino = noticia.capa_reserva(Path(tmp) / "c.jpg", {})
            img = Image.open(destino)
            self.assertEqual(img.size, (1600, 1000))
            # centro tem o logo (não é a cor lisa do fundo)
            self.assertNotEqual(img.getpixel((800, 500)), img.getpixel((40, 500)))

    def test_navegador_falha_devolve_vazio(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("requests.get", side_effect=Exception("403")):
            self.assertEqual(gerar_videos.baixar_capa_navegador("https://exemplo.gov.br/a.jpg", Path(tmp)), [])

    def test_navegador_ok_grava_arquivo(self):
        resp = mock.Mock(content=b"img", headers={"content-type": "image/jpeg"})
        resp.raise_for_status = lambda: None
        with tempfile.TemporaryDirectory() as tmp, mock.patch("requests.get", return_value=resp) as g:
            r = gerar_videos.baixar_capa_navegador("https://exemplo.gov.br/x/a.jpg", Path(tmp))
            self.assertEqual(r[0].read_bytes(), b"img")
            self.assertEqual(g.call_args.kwargs["headers"]["Referer"], "https://exemplo.gov.br/")


if __name__ == "__main__":
    unittest.main()
