"""Testes offline; fixtures sintéticas no formato da documentação BrasilAPI."""
import contextlib
import hashlib
import io
import json
import socket
import unittest
import urllib.error
from email.message import Message
from unittest.mock import patch

import brasil_publico as bp


class Resposta:
    def __init__(self, raw, url, status=200, headers=None):
        self.raw, self.url, self.status = raw, url, status
        self.headers = Message()
        for key, val in (headers or {"Content-Type": "application/json; charset=UTF-8"}).items():
            self.headers[key] = val

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def geturl(self):
        return self.url

    def read(self, tamanho):
        return self.raw[:tamanho]


class Opener:
    def __init__(self, raw, **kw):
        self.raw, self.kw, self.calls = raw, kw, []

    def open(self, req, timeout):
        self.calls.append((req.full_url, req.get_method(), timeout))
        kw = dict(self.kw)
        landed = kw.pop("landed", req.full_url)
        return Resposta(self.raw, landed, **kw)


class Offline(unittest.TestCase):
    def setUp(self):
        self.patch = patch("socket.create_connection", side_effect=AssertionError("rede proibida"))
        self.patch.start()
        self.addCleanup(self.patch.stop)
        self.patch2 = patch("socket.socket.connect", side_effect=AssertionError("rede proibida"))
        self.patch2.start()
        self.addCleanup(self.patch2.stop)

    def run_payload(self, tipo, valor, dado):
        raw = json.dumps(dado, ensure_ascii=False).encode("utf-8")
        opener = Opener(raw)
        result = bp.consultar(tipo, valor, opener=opener)
        self.assertEqual(result["sha256"], hashlib.sha256(raw).hexdigest())
        self.assertTrue(result["observed_utc"].endswith("+00:00"))
        self.assertEqual(opener.calls, [(bp.endpoint(tipo, valor), "GET", bp.TIMEOUT)])
        self.assertEqual(result["source"], bp.endpoint(tipo, valor))
        return result["payload"]

    def test_municipios(self):
        # Formato nome/codigo_ibge, documentação pages/docs/doc/ibge.json; exemplo de RN sintético.
        self.assertEqual(self.run_payload("municipios", "RN", [
            {"nome": "Natal", "codigo_ibge": "2408102", "extra": "não exportar"},
            {"nome": "São José", "codigo_ibge": "241234505"},
        ]), [{"nome": "Natal", "codigo_ibge": "2408102"},
             {"nome": "São José", "codigo_ibge": "241234505"}])

    def test_ddd(self):
        self.assertEqual(self.run_payload("ddd", "84", {"state": "RN", "cities": ["NATAL"]}),
                         {"state": "RN", "cities": ["NATAL"]})

    def test_feriados(self):
        # Formato date/name/type; exemplo sintético, não valida calendário legal.
        d = [{"date": "2026-01-01", "name": "Confraternização", "type": "national"}]
        self.assertEqual(self.run_payload("feriados", "2026", d), d)

    def test_input_sem_rede(self):
        for tipo, valor in (("municipios", "SP"), ("ddd", "849"), ("feriados", "2026?x"),
                            ("feriados", "２０２６"), ("cep", "12345678"), ("https://x", "84")):
            with self.subTest(tipo=tipo, valor=valor):
                op = Opener(b"[]")
                with self.assertRaises(bp.ConsultaError):
                    bp.consultar(tipo, valor, opener=op)
                self.assertEqual(op.calls, [])

    def test_redirecionamento(self):
        with self.assertRaises(bp.ConsultaError):
            bp.SemRedirect().redirect_request(None, None, 302, "", {}, "https://evil.invalid/")
        with self.assertRaises(bp.ConsultaError):
            bp.consultar("ddd", "84", opener=Opener(b"{}", landed="https://evil.invalid/"))

    def test_status(self):
        for status in (201, 302, 429, 500):
            with self.subTest(status=status), self.assertRaises(bp.ConsultaError):
                bp.consultar("ddd", "84", opener=Opener(b"{}", status=status))

    def test_header(self):
        for headers in (
            {"Content-Type": "text/html"},
            {"Content-Type": "application/json; charset=iso-8859-1"},
            {"Content-Type": "application/json", "Content-Encoding": "gzip"},
            {"Content-Type": "application/json", "Content-Length": "x"},
            {"Content-Type": "application/json", "Content-Length": str(bp.MAX_BYTES + 1)},
            {"Content-Type": "application/json", "Content-Length": "10"},
        ):
            with self.subTest(headers=headers), self.assertRaises(bp.ConsultaError):
                bp.consultar("ddd", "84", opener=Opener(b"{}", headers=headers))

    def test_oversize(self):
        with self.assertRaises(bp.ConsultaError):
            bp.consultar("ddd", "84", opener=Opener(b"x" * (bp.MAX_BYTES + 1)))

    def test_json_utf8(self):
        for raw in (b"\xff", b"{", b'{"state":"RN","state":"SP","cities":["NATAL"]}',
                    b'{"state":"RN","cities":["NATAL"],"x":NaN}'):
            with self.subTest(raw=raw), self.assertRaises(bp.ConsultaError):
                bp.consultar("ddd", "84", opener=Opener(raw))

    def test_esquema(self):
        for tipo, valor, obj in (
            ("municipios", "RN", []),
            ("municipios", "RN", [{"nome": "Natal", "codigo_ibge": 2408102}]),
            ("municipios", "RN", [{"nome": "Outra UF", "codigo_ibge": "421870705"}]),
            ("ddd", "84", {"state": "SP", "cities": ["NATAL"]}),
            ("ddd", "84", {"state": "RN", "cities": [1]}),
            ("ddd", "84", {"state": "RN", "cities": ["NATAL", "natal"]}),
            ("feriados", "2026", [{"date": "2027-01-01", "name": "x", "type": "national"}]),
            ("feriados", "2026", [{"date": "2026-02-31", "name": "x", "type": "national"}]),
        ):
            with self.subTest(tipo=tipo, objeto=obj), self.assertRaises(bp.ConsultaError):
                bp.consultar(tipo, valor, opener=Opener(json.dumps(obj).encode()))

    def test_falha_http_sem_retry(self):
        op = Opener(b"")
        with patch.object(op, "open", side_effect=urllib.error.HTTPError(
            bp.endpoint("ddd", "84"), 429, "Too Many Requests", {}, None
        )) as chamada:
            with self.assertRaisesRegex(bp.ConsultaError, "HTTP 429"):
                bp.consultar("ddd", "84", opener=op)
            self.assertEqual(chamada.call_count, 1)

    def test_cli_sucesso_e_erro(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            self.assertEqual(bp.main(["ddd", "84"], opener=Opener(
                b'{"state":"RN","cities":["NATAL"]}')), 0)
        self.assertEqual(err.getvalue(), "")
        self.assertEqual(json.loads(out.getvalue())["payload"]["state"], "RN")
        for args, op in ((["cep", "12345678"], Opener(b"{}")), (["ddd", "84"], Opener(b"{")), ([], Opener(b""))):
            out, err = io.StringIO(), io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                self.assertNotEqual(bp.main(args, opener=op), 0)
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue().strip())


if __name__ == "__main__":
    unittest.main()
