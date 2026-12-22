"""Carga do projeto dbt (pipeline_br/dbt_carga.py): o esquema `web` reflete web/data e é genérico nos campos."""

import json

import duckdb
import pytest

import dbt_carga


@pytest.fixture(scope="module")
def con():
    if not (dbt_carga.WEB / "counties.json").exists():
        pytest.skip("rode o build antes")
    c = duckdb.connect()
    dbt_carga.carregar_web(c)
    yield c
    c.close()


def test_todas_as_colunas_de_counties_viram_colunas(con):
    doc = json.loads((dbt_carga.WEB / "counties.json").read_text())
    cols = [r[0] for r in con.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='web' "
                                      "AND table_name='municipios' ORDER BY ordinal_position").fetchall()]
    assert cols == doc["columns"]
    assert con.execute("SELECT count(*) FROM web.municipios").fetchone()[0] == len(doc["rows"])
    assert con.execute("SELECT count(*) FROM web.municipios_campos").fetchone()[0] == len(doc["fields"])


def test_tipos_seguem_o_formato_do_campo(con):
    tipos = dict(con.execute("SELECT column_name, data_type FROM information_schema.columns "
                             "WHERE table_schema='web' AND table_name='municipios'").fetchall())
    assert tipos["geoid"] == "VARCHAR" and tipos["population"] == "DOUBLE"


def test_hexes_cobrem_a_grade(con):
    w = json.loads((dbt_carga.WEB / "world.json").read_text())
    assert con.execute("SELECT count(*) FROM web.hexes").fetchone()[0] == w["grid"]["cols"] * w["grid"]["rows"]
