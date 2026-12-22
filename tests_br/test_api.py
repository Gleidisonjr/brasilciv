"""API estática (pipeline_br/api_br.py) gerada a partir de um recorte do web/data real, lida pelo pacote brasilciv."""

import csv
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "pipeline_br"))
sys.path.insert(0, str(ROOT / "pacote" / "src"))
import api_br  # noqa: E402

DATA = ROOT / "web" / "data"
pytestmark = pytest.mark.skipif(not (DATA / "counties.json").exists(), reason="web/data ausente")


@pytest.fixture(scope="module")
def api(tmp_path_factory):
    web = tmp_path_factory.mktemp("web")
    (web / "data").mkdir()
    c = json.loads((DATA / "counties.json").read_text("utf-8"))
    gi, si = c["columns"].index("geoid"), c["columns"].index("state")
    c["rows"] = [r for r in c["rows"] if r[si] in ("MT", "AC")]
    (web / "data" / "counties.json").write_text(json.dumps(c, ensure_ascii=False), "utf-8")
    for n in ("lenses.json", "sources.json"):
        shutil.copy(DATA / n, web / "data" / n)
    idx = api_br.build(web, log=lambda m: None)
    return web / "api" / "v1", idx, c


def test_catalogo_segue_counties_fields(api):
    out, idx, c = api
    keys = [f["key"] for f in c["fields"] if f["key"] not in api_br.ID_COLS | api_br.MAP_COLS]
    assert [m["id"] for m in idx["indicadores"]] == keys          # sem lista fixa: tudo que está em fields
    src = {s["id"] for s in json.loads((DATA / "sources.json").read_text("utf-8"))}
    for m in idx["indicadores"]:
        assert m["fonte"] in src and m["natureza"] in ("oficial", "calculo", "estimativa")
        assert (out / "indicadores" / f"{m['id']}.json").exists() and (out / "indicadores" / f"{m['id']}.csv").exists()
    assert idx["n_municipios"] == len(c["rows"]) == len(list((out / "municipios").glob("*.json")))
    assert sorted(p.stem for p in (out / "ufs").glob("*.json")) == ["AC", "MT"]
    for a, k in idx["apelidos"].items():
        assert k in keys and a not in keys


def test_valores_batem_com_counties(api):
    out, idx, c = api
    cols = c["columns"]
    row = next(r for r in c["rows"] if r[0] == "5103403")
    mun = json.loads((out / "municipios" / "5103403.json").read_text("utf-8"))
    for k, v in mun["valores"].items():
        assert v == row[cols.index(k)]
    with open(out / "indicadores" / "population.csv", encoding="utf-8") as f:
        rd = {r["geoid"]: r["valor"] for r in csv.DictReader(f)}
    assert len(rd) == len(c["rows"])
    j = cols.index("population")
    assert all(rd[r[0]] == ("" if r[j] is None else str(r[j])) for r in c["rows"])


def test_uf_soma_so_contagens(api):
    out, idx, c = api
    mt = json.loads((out / "ufs" / "MT.json").read_text("utf-8"))
    fmt = {m["id"]: m["formato"] for m in idx["indicadores"]}
    for k, st in mt["estatisticas"].items():
        assert ("soma" in st) == (fmt[k] in api_br.ADDITIVE and st["n_com_dado"] > 0)
    j = c["columns"].index("population")
    assert mt["estatisticas"]["population"]["soma"] == sum(r[j] or 0 for r in c["rows"] if r[2] == "MT")


def test_parquet_e_openapi(api):
    pq = pytest.importorskip("pyarrow.parquet")
    out, idx, c = api
    t = pq.read_table(out / "brasilciv.parquet")
    assert t.column_names[:6] == ["geoid", "municipio", "uf", "indicador", "ano", "valor"]
    assert t.num_rows == idx["arquivos"]["parquet_linhas"]
    spec = json.loads((out / "openapi.json").read_text("utf-8"))
    assert spec["openapi"].startswith("3.1")
    enum = spec["paths"]["/indicadores/{id}.json"]["get"]["parameters"][0]["schema"]["enum"]
    assert enum == [m["id"] for m in idx["indicadores"]]


def test_pacote_le_a_api(api, tmp_path):
    pytest.importorskip("pandas")
    import brasilciv as bc
    out, idx, c = api
    bc.configurar(url=out.as_uri() + "/", cache=tmp_path / "cache")
    try:
        assert bc.versao()["versao_dados"] == idx["versao_dados"]
        df = bc.indicador("pib_per_capita")
        assert df.attrs["id"] == "income" and len(df) == len(c["rows"])
        assert bc.municipio("5103403").set_index("id").at["income", "valor"] == \
            df.set_index("geoid").at["5103403", "valor"]
        assert set(bc.uf("MT")["id"]) <= set(bc.indicadores()["id"])
        assert len(bc.fontes()) > 0
    finally:
        bc.configurar(url="https://gleidisonjr.github.io/brasilciv/api/v1/", cache=Path.home() / ".cache" / "brasilciv")
