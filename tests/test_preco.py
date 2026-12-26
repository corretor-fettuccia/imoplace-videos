"""Imóvel sem valor (pré-lançamento) não pode herdar o valor dos imóveis relacionados."""

import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from videos import coleta, textos  # noqa: E402

PAGINA = """<html><head><title>Hi Canoas | Imoplace</title></head><body><main>
<div class="faixa-info"><div class="fi-valor"><b class="price">{valor}</b></div></div>
<p>Entrada a partir de R$ 20.000</p>
<table class="un-tabela"><tr><td>Mezzano</td><td class="un-valor">R$ 500.000</td></tr></table>
</main></body></html>"""


def ler(valor):
    with mock.patch.object(coleta, "baixar", return_value=mock.Mock(text=PAGINA.format(valor=valor))):
        return coleta.ler_imovel("https://imoplace.com.br/imoveis/hi-canoas-1082/", ["x.jpg"])


class Preco(unittest.TestCase):
    def test_sob_consulta_nao_inventa_valor(self):
        imovel = ler("Sob consulta")
        self.assertFalse(imovel.get("preco"))
        self.assertEqual(textos.texto_narracao(imovel), "Hi Canoas. Consulte o valor no Imoplace.")
        self.assertEqual(textos.preco_tela(imovel), "Consulte o valor")
        self.assertNotIn("R$", " ".join(textos.etiquetas(imovel)) + textos.legenda_post(imovel, {}))

    def test_valor_do_anuncio(self):
        self.assertEqual(ler("R$ 425.532")["preco"], "R$ 425.532")


if __name__ == "__main__":
    unittest.main()
