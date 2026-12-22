"""comex.json: totais conferidos com a API oficial do ComexStat e coerência interna das somas."""
import json
from pathlib import Path

import pytest

P = Path(__file__).resolve().parents[1] / "web" / "data" / "comex.json"
doc = json.loads(P.read_text()) if P.exists() else None
pytestmark = pytest.mark.skipif(doc is None, reason="comex.json não gerado")


def test_totais_batem_com_api():
    for c in doc["brasil"]["conferencia"]:
        assert c["oficial_api"], c
        assert abs(c["dif_pct"]) < 0.01, c


def test_fator_agregado_soma_o_total():
    b = doc["brasil"]
    for k, f in b["fator"].items():
        assert abs(sum(f.values()) - b["exp"][k]) <= 1e-6 * b["exp"][k] + 10


def test_municipios_coerentes():
    for g, m in doc["mun"].items():
        assert len(g) == 7
        for key in ("x25", "x26"):
            if key in m:
                china, ndest, maior, hhi = m[key][:4]
                tot = m["e"][0 if key == "x25" else 2]
                assert 0 <= china <= tot + 1
                assert maior is None or 0 < maior <= 1
                assert hhi is None or 0 < hhi <= 10000
                assert abs(sum(m[key][4:]) - tot) <= 1e-6 * tot + 10


def test_rotas_tem_posicao():
    r = doc["rotas"]
    for k, arcs in r["arcos"].items():
        assert arcs
        for urf, pais, v in arcs:
            assert urf in r["urfs"] and pais in r["paises"] and v > 0
