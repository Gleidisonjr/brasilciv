import json
from pathlib import Path

import pytest

F = Path(__file__).resolve().parents[1] / "web" / "data" / "conjuntura.json"
UFS = {"RO", "AC", "AM", "RR", "PA", "AP", "TO", "MA", "PI", "CE", "RN", "PB", "PE", "AL", "SE", "BA", "MG", "ES", "RJ",
       "SP", "PR", "SC", "RS", "MS", "MT", "GO", "DF"}

pytestmark = pytest.mark.skipif(not F.exists(), reason="rode o passo conjuntura antes")


@pytest.fixture(scope="module")
def doc():
    return json.loads(F.read_text())


def test_estrutura(doc):
    ids = {s["id"] for s in doc["series"]}
    assert set(doc["cartoes"]) <= ids
    for g in doc["graficos"]:
        assert set(g["series"]) <= ids
        assert len({next(s["unidade"].replace(" a.a.", "") for s in doc["series"] if s["id"] == i) for i in g["series"]}) == 1, g["id"]
    for s in doc["series"]:
        assert len(s["datas"]) == len(s["valores"]) > 0
        assert s["datas"] == sorted(s["datas"])
        assert s["ultimo"]["data"] == s["datas"][-1]
        assert s["fonte"] and s["url"].startswith("http")


def test_sem_projecoes(doc):
    txt = json.dumps([s["id"] + s["nome"] for s in doc["series"]] + [u["id"] + u["nome"] for u in doc["uf"]]).lower()
    for w in ("focus", "expectativa", "projeç", "previs"):
        assert w not in txt


def test_ufs(doc):
    for u in doc["uf"]:
        assert set(u["valores"]) <= UFS, u["id"]
        assert all(len(v) == len(u["datas"]) for v in u["valores"].values())
    d = next(u for u in doc["uf"] if u["id"] == "desocupacao_uf")
    assert len(d["valores"]) == 27
    c = next(u for u in doc["uf"] if u["id"] == "caged_uf")
    assert len(c["valores"]) == 27 and c["datas"][0] == "2020-01"


def test_caged_brasil_igual_soma_ufs(doc):
    br = next(s for s in doc["series"] if s["id"] == "caged")
    uf = next(u for u in doc["uf"] if u["id"] == "caged_uf")
    for i, d in enumerate(uf["datas"]):
        soma = sum(v[i] or 0 for v in uf["valores"].values())
        assert abs(br["valores"][br["datas"].index(d)] - soma) <= 10000, d
