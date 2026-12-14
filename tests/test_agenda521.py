"""5.2.1: 1019 publicado em repetição (centavos no preço) e 1069 sem vídeo novo (narração nova)."""
import sys
import unittest
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from videos import agenda  # noqa: E402

B = agenda.BRASILIA
AGORA = datetime(2026, 12, 14, 12, 30, tzinfo=B)
URL = "https://imoplace.com.br/imoveis/area-rural-sentinela-do-sul-1019/"


class Agenda521(unittest.TestCase):
    def test_centavos_nao_repetem_o_video(self):
        item = {"id": "1019", "url": URL, "preco": 425531.91, "disponibilidade": "in_stock",
                "video": {"gerar": True, "quando": "agendado", "agendadoEm": "2026-12-13T11:00:00-03:00"}}
        pub = {URL: {"preco": "R$ 425.532", "momento": "2026-12-14T12:18-03:00", "data": "2026-12-14"}}
        self.assertEqual(agenda.preco_txt(item), "R$ 425.532")
        self.assertEqual(agenda.pendentes_imoveis([item], pub, AGORA), [])

    def test_preco_mudou_de_verdade(self):
        item = {"id": "1019", "url": URL, "preco": 399000, "video": {"gerar": True, "quando": "agora"}}
        pub = {URL: {"preco": "R$ 425.532", "momento": "2026-12-14T12:18-03:00"}}
        self.assertEqual(agenda.pendentes_imoveis([item], pub, AGORA)[0][1], "preço mudou")

    def test_narracao_nova_gera_um_video_e_para(self):
        url = "https://imoplace.com.br/imoveis/terreno-1069/"
        item = {"id": "1069", "url": url, "preco": 127200.0,
                "video": {"gerar": True, "quando": "agora", "narracao2": "Cansou de dividir espaço?"}}
        antigo = {url: {"preco": "R$ 127.200", "momento": "2026-12-10T15:28-03:00", "data": "2026-12-10"}}
        self.assertEqual(agenda.pendentes_imoveis([item], antigo, AGORA)[0][1], "narração do 2º slide mudou")
        feito = {url: dict(antigo[url], momento="2026-12-14T12:35-03:00", narracao2="Cansou de dividir espaço?")}
        self.assertEqual(agenda.pendentes_imoveis([item], feito, AGORA), [])

    def test_sem_narracao_continua_como_antes(self):
        url = "https://imoplace.com.br/imoveis/casa-7/"
        item = {"id": "7", "url": url, "preco": 250000, "video": {"gerar": True, "quando": "agora"}}
        pub = {url: {"preco": "R$ 250.000", "momento": "2026-12-10T15:28-03:00"}}
        self.assertEqual(agenda.pendentes_imoveis([item], pub, AGORA), [])


if __name__ == "__main__":
    unittest.main()
