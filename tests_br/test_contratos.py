"""Contratos Pandera de web/data (pipeline_br/contratos.py): passam nos dados versionados e pegam dados quebrados."""

import pytest

pa = pytest.importorskip("pandera")
from pandera.errors import SchemaErrors  # noqa: E402

import contratos  # noqa: E402


@pytest.fixture(scope="module")
def dados():
    dfs = contratos.frames()
    if "municipios" not in dfs:
        pytest.skip("rode o build antes")
    w = contratos._load("world", contratos.WEB)
    lj = contratos._load("lenses", contratos.WEB)
    sch = contratos.schemas(set(dfs["fontes"]["id"]), w["grid"]["cols"] * w["grid"]["rows"], {g["id"] for g in lj["groups"]})
    return dfs, sch


def test_contratos_passam_nos_dados_versionados():
    assert [m for lvl, m in contratos.validar() if lvl == "FAIL"] == []


def test_contrato_municipios_pega_codigo_e_uf_invalidos(dados):
    dfs, sch = dados
    df = dfs["municipios"].copy()
    df.loc[0, "geoid"] = "123"
    df.loc[1, "state"] = "XX"
    df.loc[2, "population"] = -5.0
    with pytest.raises(SchemaErrors) as e:
        sch["municipios"].validate(df, lazy=True)
    cols = set(e.value.failure_cases["column"])
    assert {"geoid", "state", "population"} <= cols


def test_contrato_municipios_pega_numero_de_linhas(dados):
    dfs, sch = dados
    with pytest.raises(SchemaErrors):
        sch["municipios"].validate(dfs["municipios"].iloc[:-1], lazy=True)


def test_contrato_campos_exige_fonte_registrada(dados):
    dfs, sch = dados
    df = dfs["campos"].copy()
    df.loc[5, "source"] = "fonte_inexistente"
    with pytest.raises(SchemaErrors):
        sch["campos"].validate(df, lazy=True)


def test_contrato_lentes_log_com_dominio_positivo(dados):
    dfs, sch = dados
    df = dfs["lentes"].copy()
    i = df.index[df["scale"] == "log"][0]
    df.loc[i, "domain_min"] = 0.0
    with pytest.raises(SchemaErrors):
        sch["lentes"].validate(df, lazy=True)


def test_contrato_fontes_exige_url(dados):
    dfs, sch = dados
    df = dfs["fontes"].copy()
    df.loc[0, "homepage"] = "sem url"
    with pytest.raises(SchemaErrors):
        sch["fontes"].validate(df, lazy=True)
