"""Relatório em PDF: arquivos web/data/relatorio/<UF>.json (passo "relatorio")."""
import json
from pathlib import Path

import pytest

D = Path(__file__).resolve().parents[1] / "web" / "data" / "relatorio"
UFS = sorted(p.stem for p in D.glob("*.json"))


def test_27_ufs():
    assert len(UFS) == 27


@pytest.mark.parametrize("uf", UFS)
def test_uf(uf):
    d = json.load(open(D / f"{uf}.json"))
    n = len(d["years"])
    assert d["years"][0] == 2002 and d["years"][-1] == 2023
    mun = d["municipios"]
    assert len(mun) == d["n_uf"] or abs(len(mun) - d["n_uf"]) <= 1
    # estado = soma dos municípios (R$ mil), ano a ano
    for i in range(n):
        s = sum(m["pib"][i] for m in mun.values() if m["pib"][i] is not None)
        assert abs(s - d["estado"]["pib"][i]) <= 2 * len(mun)
    for c, m in mun.items():
        assert len(m["pib"]) == n and len(m["pop"]) == n
        assert c[:1] in "12345" and len(c) == 7
        if "pct_br" in m:
            assert 0 < m["pct_br"] <= 1 and 1 <= m["rank_br"] <= d["n_br"] and 1 <= m["rank_uf"] <= d["n_uf"]
        if "vab" in m:
            v = m["vab"]
            tot = sum(v[k] or 0 for k in ("agro", "industria", "servicos", "adm_publica")) + v["impostos"]
            assert abs(tot - v["pib"]) <= max(5, 1e-3 * v["pib"])
    assert d["pibpc23_mediana"]["brasil"] > 0 and 1 <= d["estado"]["rank_pibpc"] <= 27
    # nenhuma coluna de previsão no relatório
    assert "prev" not in json.dumps(d)
