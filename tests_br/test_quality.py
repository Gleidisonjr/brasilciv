import json
from pathlib import Path

import pytest

import quality

WEB = Path(__file__).resolve().parents[1] / "web" / "data"


def fails(lines):
    return [m for lvl, m in lines if lvl == "FAIL"]


@pytest.mark.skipif(not (WEB / "world.json").exists(), reason="rode o build antes")
def test_web_data_has_no_failures():
    assert fails(quality.check_web()) == []


@pytest.mark.skipif(not quality.DB.exists(), reason="rode o warehouse antes")
def test_warehouse_has_no_failures():
    assert fails(quality.check_warehouse()) == []


def test_lens_check_catches_bad_values():
    w = {"grid": {"cols": 2, "rows": 1}, "owner": [0, -1]}
    lenses = {"groups": [{"id": "g"}], "lenses": [
        {"id": "x", "group": "g", "format": "pct", "scale": "linear", "domain": [0, 1], "values": [1.5, 0.2], "source": "s"}]}
    msgs = fails(quality.check_lenses(lenses, w, [{"id": "s"}]))
    assert any("fora do Brasil" in m for m in msgs)
    assert any("0..1" in m for m in msgs)


def test_nation_reference_flags_wrong_total():
    w = {"states": [{"abbr": "AC"}]}
    states = [{"abbr": "AC", "population": 1.0, "gdp": 1.0, "label": {}}]
    nation = {"year": 2021, "nation": {"population": 1.0, "gdp": 1.0, "yields": {"food": 1}}, "yields": [{"key": "food"}]}
    assert any("IBGE" in m for m in fails(quality.check_states_nation(states, nation, w)))


def test_infrastructure_links_must_be_neighbours():
    w = {"grid": {"cols": 10, "rows": 10}}
    assert fails(quality.check_infrastructure({"roads": [[0, 1, 0, None]], "rail": []}, w)) == []
    assert fails(quality.check_infrastructure({"roads": [[0, 55, 0, None]], "rail": []}, w))
