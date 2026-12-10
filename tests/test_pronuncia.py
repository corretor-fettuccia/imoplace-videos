"""Biblioteca de pronúncia (pronuncia.txt)."""
import sys
import tempfile
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ))
from videos import narracao, textos  # noqa: E402

EXTENSO, VOZ = textos.ler_pronuncia(RAIZ / "pronuncia.txt")


def falar(titulo, preco=None):
    return textos.so_voz(textos.texto_narracao({"titulo_seo": titulo, "preco": preco}, EXTENSO), VOZ)


def tela(fala):
    return " ".join(p["texto"] for p in textos.legenda_escrita(narracao.tempos_estimados(fala, 10), VOZ))


class Pronuncia(unittest.TestCase):
    def test_imoplace(self):
        for nome in ("imoplace", "Imoplace", "ImoPlace", "IMOPLACE"):
            self.assertEqual(textos.so_voz(nome, VOZ), "Imopleice")
        self.assertEqual(tela("Veja no Imopleice."), "Veja no Imoplace.")
        self.assertEqual(tela("Imopleice.com.br"), "Imoplace.com.br")

    def test_titulos_reais(self):
        self.assertEqual(falar("Sala Comercial 42m² Auxiliadora POA | Ed. Time Tower | ImoPlace", "R$ 250.000"),
                         "Sala Comercial 42 metros quadrados Auxiliadora Porto Alegre, Edifício Taime Táuer. "
                         "Por 250 mil reais. Veja no Imopleice.")
        self.assertIn("R$ 719 por mês Minha Casa Minha Vida",
                      falar("Las Palmas Canoas | Apartamentos a partir de R$ 719/mês MCMV | ImoPlace"))
        self.assertIn("Terreno 10 por 20 a 650 metros da BR-386",
                      falar("Terreno 10x20 a 650m da BR-386 em Nova Santa Rita-RS| 70mil | ImoPlace"))
        self.assertIn("Terreno 1.909 metros quadrados", falar("Terreno 1.909 m² à Venda"))

    def test_tela_mantem_a_escrita(self):
        self.assertEqual(tela("Edifício Taime Táuer. Posso usar o éfi, gê, tê, éssí?"),
                         "Edifício Time Tower. Posso usar o FGTS?")
        ps = textos.legenda_escrita(narracao.tempos_estimados("o éfi, gê, tê, éssí hoje", 10), VOZ)
        self.assertEqual([p["texto"] for p in ps], ["o", "FGTS", "hoje"])
        self.assertAlmostEqual(ps[1]["fim"], ps[2]["inicio"])

    def test_sigla_com_virgula(self):
        fala = textos.so_voz("O SFH vai acabar? Entenda o ITBI.", VOZ)
        self.assertEqual(fala, "O éssi, éfi, agá vai acabar? Entenda o hitêbêhii.")
        self.assertEqual(tela(fala), "O SFH vai acabar? Entenda o ITBI.")

    def test_sac_e_price(self):
        fala = textos.so_voz("SAC e Price no financiamento. Sacada com vista.", VOZ)
        self.assertEqual(fala, "saqui e praice no financiamento. Sacada com vista.")
        self.assertEqual(tela(fala), "SAC e Price no financiamento. Sacada com vista.")

    def test_so_palavra_inteira(self):
        self.assertEqual(textos.para_fala("Apartamento Dormitório CURSO", EXTENSO), "Apartamento Dormitório CURSO")
        self.assertEqual(textos.so_voz("110x20 e 1650m", VOZ), "110x20 e 1650m")

    def test_linha_errada_e_arquivo_do_bloco_de_notas(self):
        with tempfile.TemporaryDirectory() as tmp:
            arq = Path(tmp) / "pronuncia.txt"
            arq.write_bytes("[SÓ NA VOZ]\r\nSY = éssi ípsilon\r\nsem igual\r\nvazia =\r\n# X = y\r\n".encode("cp1252"))
            self.assertEqual(textos.ler_pronuncia(arq), ({}, {"SY": "éssi ípsilon"}))


if __name__ == "__main__":
    unittest.main()
