"""Cliente da API estática do brasilciv (só biblioteca padrão + pandas)."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import time
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

import pandas as pd

URL_PADRAO = "https://gleidisonjr.github.io/brasilciv/api/v1/"
_UA = "brasilciv-python/0.1 (+https://github.com/Gleidisonjr/brasilciv)"

_cfg: dict[str, Any] = {
    "url": os.environ.get("BRASILCIV_API_URL", URL_PADRAO),
    "cache": Path(os.environ.get("BRASILCIV_CACHE", Path.home() / ".cache" / "brasilciv")),
    "ttl": 24 * 3600,      # por quanto tempo o index.json em cache vale antes de perguntar à API se há versão nova
    "timeout": 60,
}
_mem: dict[str, Any] = {}


def configurar(url: str | None = None, cache: str | os.PathLike | None = None, ttl: int | None = None,
               timeout: int | None = None) -> dict:
    """Troca a URL base da API, a pasta de cache, a validade do índice em cache (s) ou o timeout (s)."""
    if url is not None:
        _cfg["url"] = url
    if cache is not None:
        _cfg["cache"] = Path(cache)
    if ttl is not None:
        _cfg["ttl"] = int(ttl)
    if timeout is not None:
        _cfg["timeout"] = int(timeout)
    _mem.clear()
    return {k: (str(v) if isinstance(v, Path) else v) for k, v in _cfg.items()}


def limpar_cache() -> None:
    """Apaga o cache local (todas as versões)."""
    shutil.rmtree(_cfg["cache"], ignore_errors=True)
    _mem.clear()


def _download(path: str) -> bytes:
    url = _cfg["url"].rstrip("/") + "/" + path
    req = urllib.request.Request(url, headers={"User-Agent": _UA})
    try:
        with urllib.request.urlopen(req, timeout=_cfg["timeout"]) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        if e.code == 404:
            raise KeyError(f"não encontrado na API: {path}") from None
        raise
    except urllib.error.URLError as e:
        if isinstance(e.reason, FileNotFoundError):   # file:// local
            raise KeyError(f"não encontrado na API: {path}") from None
        raise


def _index() -> dict:
    if "index" in _mem:
        return _mem["index"]
    f = Path(_cfg["cache"]) / "index.json"
    idx = None
    if f.exists() and time.time() - f.stat().st_mtime < _cfg["ttl"]:
        idx = json.loads(f.read_text("utf-8"))
    else:
        try:
            data = _download("index.json")
            idx = json.loads(data)
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_bytes(data)
        except (OSError, urllib.error.URLError):
            if not f.exists():
                raise
            idx = json.loads(f.read_text("utf-8"))   # sem rede: usa o último índice baixado
    _mem["index"] = idx
    return idx


def _get(path: str) -> bytes:
    """Arquivo da API, guardado em cache na pasta da versão de dados atual."""
    f = Path(_cfg["cache"]) / _index()["versao_dados"] / path
    if f.exists():
        return f.read_bytes()
    data = _download(path)
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_bytes(data)
    return data


def _json(path: str):
    return json.loads(_get(path))


def versao() -> dict:
    """Versão da API e dos dados, data de geração e edição das fontes."""
    from . import __version__
    i = _index()
    return {"pacote": __version__, "api": i.get("api"), "versao_dados": i["versao_dados"],
            "gerado_em": i.get("gerado_em"), "edicao": i.get("edicao"), "n_municipios": i.get("n_municipios"),
            "n_indicadores": i.get("n_indicadores"), "url": _cfg["url"]}


def indicadores(busca: str | None = None) -> pd.DataFrame:
    """Catálogo de indicadores (um por linha). ``busca`` filtra por trecho do id, nome ou descrição."""
    df = pd.DataFrame(_index()["indicadores"])
    if busca:
        b = busca.lower()
        mask = df[["id", "nome", "descricao"]].fillna("").apply(lambda c: c.str.lower().str.contains(b, regex=False))
        df = df[mask.any(axis=1)]
    return df.reset_index(drop=True)


def resolver(nome: str) -> str:
    """id canônico a partir de um id ou apelido (ex.: 'pib_per_capita' → 'income')."""
    i = _index()
    ids = {m["id"] for m in i["indicadores"]}
    if nome in ids:
        return nome
    al = i.get("apelidos", {})
    if nome in al:
        return al[nome]
    parecidos = sorted(x for x in ids | set(al) if nome.lower() in x)[:8]
    raise KeyError(f"indicador desconhecido: {nome!r}" + (f"; parecidos: {parecidos}" if parecidos else ""))


def indicador(nome: str) -> pd.DataFrame:
    """Valor de um indicador em cada município: colunas geoid, municipio, uf, valor.

    Os metadados (unidade, ano, fonte, natureza...) ficam em ``df.attrs``."""
    doc = _json(f"indicadores/{resolver(nome)}.json")
    df = pd.DataFrame(doc.pop("linhas"), columns=doc.pop("colunas"))
    if doc.get("tipo") == "numero":
        df["valor"] = pd.to_numeric(df["valor"])
    df.attrs.update(doc)
    return df


def municipio(geoid: str | int) -> pd.DataFrame:
    """Todos os indicadores de um município (código IBGE de 7 dígitos), com metadados."""
    g = str(geoid).strip()
    if not re.fullmatch(r"\d{7}", g):
        raise ValueError("use o código IBGE de 7 dígitos, ex.: '5103403' (Cuiabá)")
    doc = _json(f"municipios/{g}.json")
    cat = indicadores().set_index("id")
    cols = ["nome", "unidade", "formato", "ano", "fonte", "natureza"]
    rows = [{"id": k, "valor": v, **{c: cat.at[k, c] if k in cat.index else None for c in cols}}
            for k, v in doc["valores"].items()]
    df = pd.DataFrame(rows, columns=["id", "nome", "valor", "unidade", "formato", "ano", "fonte", "natureza"])
    df.attrs.update({k: v for k, v in doc.items() if k != "valores"})
    return df


def uf(sigla: str) -> pd.DataFrame:
    """Estatísticas descritivas dos municípios de uma UF (n, n_com_dado, mínimo, mediana, máximo; soma só para
    contagens). Não são totais oficiais da UF: veja ``df.attrs['nota']``."""
    doc = _json(f"ufs/{sigla.strip().upper()}.json")
    df = pd.DataFrame.from_dict(doc.pop("estatisticas"), orient="index")
    df.index.name = "id"
    cat = indicadores().set_index("id")
    df.insert(0, "nome", cat["nome"].reindex(df.index))
    df.attrs.update(doc)
    return df.reset_index()


def municipios() -> pd.DataFrame:
    """Lista de municípios (geoid, nome, uf)."""
    doc = _json("municipios.json")
    return pd.DataFrame(doc["linhas"], columns=doc["colunas"])


def fontes() -> pd.DataFrame:
    """Fontes oficiais: id, título, publicador, edição, página, licença e descrição."""
    df = pd.DataFrame(_json("fontes.json"))
    keep = [c for c in ("id", "title", "publisher", "vintage", "homepage", "license", "description") if c in df]
    return df[keep].rename(columns={"title": "titulo", "publisher": "publicador", "vintage": "edicao",
                                    "homepage": "url", "license": "licenca", "description": "descricao"})


def tabela() -> pd.DataFrame:
    """Tabela longa completa (geoid, municipio, uf, indicador, ano, valor, valor_texto, unidade, fonte, natureza).
    Precisa de pyarrow (``pip install brasilciv[parquet]``)."""
    return pd.read_parquet(io.BytesIO(_get("brasilciv.parquet")))
