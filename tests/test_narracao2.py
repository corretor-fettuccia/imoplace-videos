"""5.2.0: narração do segundo slide nos vídeos de imóveis."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PIL import Image  # noqa: E402

import gerar_videos  # noqa: E402
from videos import narracao, render, textos  # noqa: E402

IMOVEL = {"titulo_limpo": "Casa", "etiquetas": ["Casa"], "preco_tela": "R$ 250 mil", "linhas_ficha": [], "codigo": "7"}


def falas(texto, dur):
    return narracao.tempos_estimados(texto, dur)


class Narracao2(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.fotos = []
        for i in range(5):
            p = Path(cls.tmp.name) / f"f{i}.jpg"
            Image.new("RGB", (400, 300), (i * 40, 80, 120)).save(p)
            cls.fotos.append(p)

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def video(self, dur1, segunda=None, fotos=None):
        return render.Video(IMOVEL, fotos or self.fotos, falas("Casa em Canoas. Por 250 mil reais.", dur1), 1.0, dur1, {},
                            segunda=segunda)

    def test_sem_texto_nada_muda(self):
        v = self.video(5.0)
        self.assertIsNone(v.inicio_voz2)
        self.assertEqual([c["dur"] for c in v.cenas], [2.3] * 5 + [4.5, 3.5])

    def test_fala_curta_usa_o_tempo_previsto(self):
        v = self.video(1.0, {"palavras": falas("Entrada facilitada.", 1.2), "dur": 1.2})
        self.assertEqual(v.cenas[1]["dur"], 2.3)
        self.assertEqual([c["i"] for c in v.cenas[:5]], [0, 1, 2, 3, 4])

    def test_fala_longa_estende_o_segundo_slide_e_o_video(self):
        curto = self.video(5.0, {"palavras": falas("Entrada.", 1.0), "dur": 1.0})
        longo = self.video(5.0, {"palavras": falas("texto " * 80, 30.0), "dur": 30.0})
        s1, s2 = longo.cenas[0], longo.cenas[1]
        self.assertGreaterEqual(s1["dur"], 1.0 + 5.0)                      # o hero termina no 1º slide
        self.assertAlmostEqual(longo.inicio_voz2, s2["inicio"] + render.ENTRADA_VOZ_2)
        fim_fala = longo.inicio_voz2 + 30.0
        self.assertLess(fim_fala, s2["inicio"] + s2["dur"])                # o 2º slide acompanha a fala até o fim
        self.assertAlmostEqual(longo.total - curto.total, s2["dur"] - curto.cenas[1]["dur"])
        ultima = max(p["fim"] for p in longo.palavras)
        self.assertEqual(longo._cena_em(ultima - 0.01)["i"], 1)

    def test_legenda_nao_mistura_as_falas(self):
        v = self.video(2.0, {"palavras": falas("Entrada facilitada hoje", 2.0), "dur": 2.0})
        for g in v.grupos:
            self.assertEqual(len({p["parte"] for p in g}), 1)

    def test_uma_foto_so(self):
        v = self.video(2.0, {"palavras": falas("Entrada.", 1.0), "dur": 1.0}, fotos=self.fotos[:1])
        self.assertEqual([c["i"] for c in v.cenas if c["tipo"] == "foto"], [0, 0])

    def test_texto_para_a_voz(self):
        t = textos.texto_segunda("## Condições\n- Entrada de **R$ 20 mil**\nParcelas a partir de R$ 1.500\n\n")
        self.assertEqual(t, "Condições. Entrada de R$ 20 mil. Parcelas a partir de R$ 1.500.")
        self.assertEqual(textos.texto_segunda("Próximo ao metrô!"), "Próximo ao metrô!")

    def test_texto_vem_do_catalogo_so_com_o_video_marcado(self):
        com = {"catalogo": {"video": {"gerar": True, "narracao2": " Entrada facilitada. "}}}
        self.assertEqual(gerar_videos.narracao_segunda(com), "Entrada facilitada.")
        self.assertEqual(gerar_videos.narracao_segunda({"catalogo": {"video": {"gerar": False, "narracao2": "x"}}}), "")
        self.assertEqual(gerar_videos.narracao_segunda({}), "")

    def test_link_avulso_acha_o_item_do_catalogo(self):
        im = gerar_videos.anexar_catalogo({"url": "https://imoplace.com.br/imoveis/casa-7"},
                                          [{"url": "https://imoplace.com.br/imoveis/casa-7/", "video": {"gerar": True}}])
        self.assertTrue(im["catalogo"]["video"]["gerar"])


if __name__ == "__main__":
    unittest.main()
