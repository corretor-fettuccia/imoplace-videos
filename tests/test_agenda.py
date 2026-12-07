"""5.0.0: regras da agenda (flag, horário, 30 dias, preço, vendido, notícia uma vez)."""
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from videos import agenda, noticia, textos  # noqa: E402

B = agenda.BRASILIA
AGORA = datetime(2026, 12, 8, 12, 0, tzinfo=B)
SITE = "https://imoplace.com.br"


def imovel(video=None, **kw):
    base = {"id": "7", "url": f"{SITE}/imoveis/casa-7/", "preco": 250000, "disponibilidade": "in_stock", "imagens": []}
    if video is not None:
        base["video"] = video
    base.update(kw)
    return base


class Agenda(unittest.TestCase):
    def test_sem_flag_sem_video(self):
        self.assertEqual(agenda.pendentes_imoveis([imovel(), imovel({"gerar": False})], {}, AGORA), [])

    def test_agora_e_agendado(self):
        self.assertEqual(agenda.pendentes_imoveis([imovel({"gerar": True, "quando": "agora"})], {}, AGORA)[0][1], "novo")
        futuro = {"gerar": True, "quando": "agendado", "agendadoEm": "2026-12-08T15:00:00-03:00"}
        self.assertEqual(agenda.pendentes_imoveis([imovel(futuro)], {}, AGORA), [])
        passado = dict(futuro, agendadoEm="2026-12-08T11:30:00-03:00")
        self.assertEqual(len(agenda.pendentes_imoveis([imovel(passado)], {}, AGORA)), 1)

    def test_vendido_nao_entra(self):
        self.assertEqual(agenda.pendentes_imoveis([imovel({"gerar": True}, disponibilidade="sold")], {}, AGORA), [])

    def test_trinta_dias_e_preco(self):
        it = imovel({"gerar": True, "quando": "agora"})
        recente = {it["url"]: {"preco": "R$ 250.000", "data": "2026-11-20", "momento": "2026-11-20T10:00-03:00"}}
        self.assertEqual(agenda.pendentes_imoveis([it], recente, AGORA), [])
        antigo = {it["url"]: {"preco": "R$ 250.000", "data": "2026-11-01"}}
        self.assertIn("30 dias", agenda.pendentes_imoveis([it], antigo, AGORA)[0][1])
        mudou = {it["url"]: {"preco": "R$ 260.000,00", "data": "2026-12-07"}}
        self.assertEqual(agenda.pendentes_imoveis([it], mudou, AGORA)[0][1], "preço mudou")

    def test_reagendado_depois_da_ultima_postagem(self):
        it = imovel({"gerar": True, "quando": "agendado", "agendadoEm": "2026-12-08T09:00:00-03:00"})
        reg = {it["url"]: {"preco": "R$ 250.000", "data": "2026-12-05", "momento": "2026-12-05T10:00-03:00"}}
        self.assertEqual(agenda.pendentes_imoveis([it], reg, AGORA)[0][1], "novo agendamento")

    def test_noticia_uma_vez(self):
        art = {"codigo": "teste-nabcdefabcdef", "capa": "https://x/a.jpg", "video": {"gerar": True, "quando": "agora"}}
        p = agenda.pendentes_noticias([art], {}, AGORA, SITE)
        self.assertEqual(p[0][0]["url"], f"{SITE}/noticias/teste-nabcdefabcdef/")
        reg = {p[0][0]["url"]: {"data": "2026-12-01", "momento": "2026-12-01T10:00-03:00"}}
        self.assertEqual(agenda.pendentes_noticias([art], reg, AGORA, SITE), [])
        self.assertEqual(agenda.pendentes_noticias([dict(art, capa="")], {}, AGORA, SITE), [])


class Textos(unittest.TestCase):
    def test_hashtags_e_legenda_da_noticia_sem_contato(self):
        art = {"titulo": "T", "resumo": "R", "codigo": "t-nabcdefabcdef", "tags": ["Mercado imobiliário", "TR"], "categoria": "Financiamento"}
        leg = textos.legenda_noticia(art, {"whatsapp": "(51) 99811-1078"})
        self.assertIn("#mercadoimobiliario", leg)
        self.assertIn("/noticias/t-nabcdefabcdef/", leg)
        self.assertNotIn("99811", leg)

    def test_gancho_e_palavra_chave(self):
        self.assertEqual(noticia.gancho("x\n## Tem IPCA no financiamento?\ny\n## Outro título aqui"), "Tem IPCA no financiamento?")
        self.assertEqual(noticia.gancho("sem subtítulo"), "")
        self.assertEqual(noticia.palavra_chave("Entenda como a TR corrige", ["MCMV", "TR"]), "TR")


if __name__ == "__main__":
    unittest.main()
