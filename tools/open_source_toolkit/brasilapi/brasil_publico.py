"""Consulta pontual de dados públicos: BrasilAPI, sem dependências externas."""
import datetime as dt
import hashlib
import http.client
import json
import re
import sys
import urllib.error
import urllib.request

BASE = "https://brasilapi.com.br/api/"
TIMEOUT = 12  # limite de espera de E/S, não um prazo total
MAX_BYTES = 512_000
USAGE = "uso: python brasil_publico.py municipios RN | ddd 84 | feriados AAAA"


class ConsultaError(Exception):
    pass


class SemRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ConsultaError("redirecionamento bloqueado")


def endpoint(tipo, valor):
    if (tipo, valor) == ("municipios", "RN"):
        return BASE + "ibge/municipios/v1/RN"
    if (tipo, valor) == ("ddd", "84"):
        return BASE + "ddd/v1/84"
    if tipo == "feriados" and isinstance(valor, str) and re.fullmatch(r"20[0-9]{2}", valor):
        return BASE + "feriados/v1/" + valor
    raise ConsultaError("consulta fora do escopo permitido")


def objeto_sem_duplicatas(pares):
    resultado = {}
    for chave, valor in pares:
        if chave in resultado:
            raise ConsultaError("JSON contém chave duplicada")
        resultado[chave] = valor
    return resultado


def constante_invalida(_):
    raise ConsultaError("JSON contém número não finito")


def texto(valor):
    if not isinstance(valor, str) or not valor.strip() or len(valor) > 256:
        raise ConsultaError("esquema de resposta inválido")
    if not valor.isprintable():
        raise ConsultaError("esquema de resposta inválido")
    return valor


def lista(dados):
    if not isinstance(dados, list) or not dados or len(dados) > 10000:
        raise ConsultaError("esquema de resposta inválido")
    return dados


def normalizar(tipo, valor, dados):
    if tipo == "municipios":
        resultado, usados = [], set()
        for linha in lista(dados):
            if not isinstance(linha, dict):
                raise ConsultaError("esquema de resposta inválido")
            nome, codigo = texto(linha.get("nome")), texto(linha.get("codigo_ibge"))
            # Documentação do endpoint também exemplifica códigos de localidade de 9 dígitos.
            if not re.fullmatch(r"24[0-9]{5}(?:[0-9]{2})?", codigo) or codigo in usados:
                raise ConsultaError("código IBGE fora do escopo RN ou repetido")
            usados.add(codigo)
            resultado.append({"nome": nome, "codigo_ibge": codigo})
        return resultado
    if tipo == "ddd":
        if not isinstance(dados, dict) or dados.get("state") != "RN":
            raise ConsultaError("UF inesperada no DDD 84")
        cidades = [texto(c) for c in lista(dados.get("cities"))]
        if len(set(c.casefold() for c in cidades)) != len(cidades):
            raise ConsultaError("cidades repetidas na resposta")
        return {"state": "RN", "cities": cidades}
    resultado, usados = [], set()
    for linha in lista(dados):
        if not isinstance(linha, dict):
            raise ConsultaError("esquema de resposta inválido")
        data, nome, classe = (texto(linha.get(k)) for k in ("date", "name", "type"))
        try:
            parsed = dt.date.fromisoformat(data)
        except ValueError as e:
            raise ConsultaError("data de feriado inválida") from e
        if data != parsed.isoformat() or str(parsed.year) != valor:
            raise ConsultaError("data fora do ano solicitado")
        chave = (data, nome, classe)
        if chave in usados:
            raise ConsultaError("feriado repetido na resposta")
        usados.add(chave)
        resultado.append({"date": data, "name": nome, "type": classe})
    return resultado


def consultar(tipo, valor, *, opener=None):
    url = endpoint(tipo, valor)  # rejeita entradas não permitidas antes de qualquer rede
    if opener is None:
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), SemRedirect())
    req = urllib.request.Request(url, method="GET", headers={
        "Accept": "application/json", "Accept-Encoding": "identity",
        "User-Agent": "ConsultaPontual/1.0"
    })
    try:
        with opener.open(req, timeout=TIMEOUT) as resposta:
            if resposta.status != 200 or resposta.geturl() != url:
                raise ConsultaError("status ou destino inesperado")
            if resposta.headers.get_content_type() != "application/json":
                raise ConsultaError("tipo de resposta não é JSON")
            charset = resposta.headers.get_content_charset()
            if charset and charset.lower() not in ("utf-8", "utf8"):
                raise ConsultaError("charset inesperado")
            encoding = resposta.headers.get("Content-Encoding", "identity").lower()
            if encoding != "identity":
                raise ConsultaError("codificação de resposta inesperada")
            tamanho = resposta.headers.get("Content-Length")
            if tamanho is not None and (
                len(tamanho) > 9 or not re.fullmatch(r"[0-9]+", tamanho)
                or int(tamanho) > MAX_BYTES
            ):
                raise ConsultaError("tamanho de resposta inválido")
            raw = resposta.read(MAX_BYTES + 1)
            if len(raw) > MAX_BYTES or (tamanho is not None and len(raw) != int(tamanho)):
                raise ConsultaError("resposta excede limite ou está incompleta")
    except urllib.error.HTTPError as exc:
        raise ConsultaError(f"HTTP {exc.code}; consulta encerrada sem repetir") from exc
    except (urllib.error.URLError, http.client.HTTPException, TimeoutError, OSError) as exc:
        raise ConsultaError("falha de rede; consulta encerrada sem repetir") from exc
    try:
        dados = json.loads(raw.decode("utf-8", errors="strict"),
                           object_pairs_hook=objeto_sem_duplicatas,
                           parse_constant=constante_invalida)
    except (UnicodeError, ValueError, RecursionError) as exc:
        raise ConsultaError("JSON/UTF-8 inválido") from exc
    payload = normalizar(tipo, valor, dados)
    return {
        "source": url,
        "observed_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "sha256": hashlib.sha256(raw).hexdigest(),
        "payload": payload,
    }


def main(argv=None, *, opener=None):
    args = list(sys.argv[1:] if argv is None else argv)
    if args in (["-h"], ["--help"]):
        print(USAGE)
        return 0
    if len(args) != 2:
        print(USAGE, file=sys.stderr)
        return 2
    try:
        print(json.dumps(consultar(*args, opener=opener), ensure_ascii=True, indent=2))
        return 0
    except ConsultaError as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
