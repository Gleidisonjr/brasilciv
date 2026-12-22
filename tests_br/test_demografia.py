"""Conferências do passo demografia contra totais oficiais (só roda se web/data/demografia.json existir)."""
import json
from pathlib import Path

import pytest

WEB = Path(__file__).resolve().parents[1] / "web" / "data"
D = WEB / "demografia.json"
pytestmark = pytest.mark.skipif(not D.exists(), reason="demografia.json não gerado")


def test_totais_censo():
    d = json.loads(D.read_text())
    h, m = d["brasil"]["piramide"]["2022"]
    assert sum(h) + sum(m) == 203_080_756          # Censo 2022
    if "2010" in d["brasil"]["piramide"]:
        h, m = d["brasil"]["piramide"]["2010"]
        assert sum(h) + sum(m) == 190_755_799      # Censo 2010
    assert d["brasil"]["ind2022"]["envelhecimento"] == 55.2   # divulgado pelo IBGE


def test_saldos_fecham():
    d = json.loads(D.read_text())
    for ano in ("2022", "2010"):
        rows = [u[f"mig{ano}"] for u in d["ufs"] if f"mig{ano}" in u]
        if rows:
            assert sum(r["saldo"] for r in rows) == 0
            assert sum(r["imigrantes"] for r in rows) == sum(r["emigrantes"] for r in rows)


def test_piramides_municipais():
    p = json.loads((WEB / "demografia_piramides.json").read_text())
    assert len(p["mun"]) == 5570
    assert sum(sum(v[:42]) for v in p["mun"].values()) == 203_080_756
