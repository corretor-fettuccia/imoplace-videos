"""Renovação da chave do TikTok (o refresh token muda a cada uso)."""
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from videos import tiktok  # noqa: E402

AMB = {"TIKTOK_CLIENT_KEY": "k", "TIKTOK_CLIENT_SECRET": "s", "TIKTOK_REFRESH_TOKEN": "velho",
       "GITHUB_REPOSITORY": "dono/repo", "SECRETS_TOKEN": "gh"}
RESP = {"access_token": "acesso", "refresh_token": "novo", "refresh_expires_in": 31536000}


class Renovacao(unittest.TestCase):
    def setUp(self):
        tiktok._acesso = None
        for p in (mock.patch.dict(os.environ, AMB), mock.patch.object(tiktok.time, "sleep")):
            p.start()
            self.addCleanup(p.stop)

    def test_guarda_a_chave_nova_e_renova_uma_vez_so(self):
        with mock.patch.object(tiktok, "_token", return_value=RESP) as token, \
                mock.patch.object(tiktok.subprocess, "run", return_value=mock.Mock(returncode=0)) as run:
            self.assertEqual(tiktok._access_token(), "acesso")
            self.assertEqual(tiktok._access_token(), "acesso")
        token.assert_called_once()
        self.assertEqual([c.args[0][3] for c in run.call_args_list],
                         ["TIKTOK_ULTIMA_RENOVACAO", "TIKTOK_REFRESH_TOKEN"])
        self.assertEqual(run.call_args.kwargs["input"], "novo")
        self.assertNotIn("novo", run.call_args.args[0])

    def test_sem_permissao_de_gravar_nao_gasta_a_chave(self):
        falha = mock.Mock(returncode=1, stderr="HTTP 403")
        with mock.patch.object(tiktok, "_token") as token, \
                mock.patch.object(tiktok.subprocess, "run", return_value=falha):
            with self.assertRaises(RuntimeError):
                tiktok._access_token()
        token.assert_not_called()

    def test_sem_secrets_token_nao_gasta_a_chave(self):
        with mock.patch.dict(os.environ, {"SECRETS_TOKEN": ""}), mock.patch.object(tiktok, "_token") as token:
            with self.assertRaises(RuntimeError):
                tiktok._access_token()
        token.assert_not_called()


if __name__ == "__main__":
    unittest.main()
