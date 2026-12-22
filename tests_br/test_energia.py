"""Saídas do passo energia (pipeline_br/energia_br.py): só roda se os arquivos gerados existirem."""
import json
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "web" / "data"
IDS = {"gd_kw_mil_hab", "gd_sistemas_mil_hab", "gd_crescimento", "gd_parcela_residencial", "tarifa_residencial",
       "consumo_mwh_hab_uf", "consumo_residencial_uf", "irradiacao_solar", "vento_100m"}


def _load(n):
    p = WEB / f"{n}.json"
    return json.load(open(p)) if p.exists() else None


def test_lentes_energia():
    ld = _load("lenses")
    got = {l["id"]: l for l in ld["lenses"] if l.get("group") == "energia"}
    if not got:
        pytest.skip("passo energia não rodou")
    assert IDS <= set(got)
    assert any(g["id"] == "energia" for g in ld["groups"])
    sol = [v for v in got["irradiacao_solar"]["values"] if v is not None]
    assert 3.0 < min(sol) and max(sol) < 7.0  # kWh/m²/dia no Brasil
    cr = [v for v in got["gd_crescimento"]["values"] if v is not None]
    assert min(cr) >= 0


def test_counties_energia_soma_igual_base():
    c = _load("counties")
    if "gd_kw" not in c["columns"]:
        pytest.skip("passo energia não rodou")
    j = c["columns"].index("gd_kw")
    tot = sum(r[j] or 0 for r in c["rows"])
    conf = Path(__file__).resolve().parents[1] / "raw_energia" / "gd_totais.json"
    if conf.exists():
        base = sum(v["kw"] for v in json.load(open(conf))["por_tipo"].values())
        assert abs(tot - base) / base < 1e-4
    jt = c["columns"].index("tarifa_residencial")
    t = [r[jt] for r in c["rows"] if r[jt] is not None]
    assert len(t) > 5500 and 0.3 < min(t) and max(t) < 2.0


def test_usinas_planejadas():
    d = _load("energia_usinas")
    if d is None:
        pytest.skip("passo energia não rodou")
    assert d["version"] == 1 and d["sources"] == ["aneel_siga_futuras"]
    assert d["n"] == len(d["usinas"]) > 1000
    assert all(u["mw"] > 0 and u["fase"] != "Operação" for u in d["usinas"])
    mws = [u["mw"] for u in d["usinas"]]
    assert mws == sorted(mws, reverse=True)
