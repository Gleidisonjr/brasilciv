"""Temas das lentes (pipeline_br/temas_br.py): nada fica sem tema, sem texto ou com valor alterado."""
import copy
import json
import re

import pytest

import temas_br as T
from conftest import ROOT

LENTES = ROOT / "web" / "data" / "lenses.json"


@pytest.fixture(scope="module")
def doc():
    if not LENTES.exists():
        pytest.skip("rode o build antes")
    return json.loads(LENTES.read_text(encoding="utf-8"))


def test_temas_do_menu(doc):
    assert [g["id"] for g in doc["groups"]] == list(T.GRUPOS)
    assert all(g["name"] and g["icon"] and g["description"] for g in doc["groups"])


def test_destaques_vem_primeiro_e_sao_de_1_a_3_por_tema(doc):
    for g in doc["groups"]:
        d = [bool(x.get("destaque")) for x in doc["lenses"] if x["group"] == g["id"]]
        assert 1 <= sum(d) <= 3 and d == sorted(d, reverse=True), g["id"]


def test_nomes_curtos_e_unicos(doc):
    nomes = [x["name"] for x in doc["lenses"]]
    assert len(set(nomes)) == len(nomes)
    assert [n for n in (x["nome_curto"] for x in doc["lenses"]) if len(n) > 50] == []


def test_descricao_responde_as_quatro_perguntas(doc):
    for x in doc["lenses"]:
        assert re.search(r"^.{20,}Conta.*: .+ Período: .+\. Fonte: .+\.$", x["description"]), x["id"]


def test_reaplicar_nao_muda_nada(doc):
    antes = copy.deepcopy(doc)
    assert T.aplica(doc) == antes


def test_lente_sem_texto_derruba_o_passo(doc):
    with pytest.raises(SystemExit, match="lente_nova"):
        T.aplica({**doc, "lenses": doc["lenses"] + [{**doc["lenses"][0], "id": "lente_nova"}]})


def test_periodo_sai_do_nome_dado_pelo_passo_de_origem():
    assert T.periodo_do_nome("Homicídios (2025)") == "2025"
    assert T.periodo_do_nome("Recém-chegados (Censo 2022)") == "2022"
    assert T.periodo_do_nome("Vegetação nativa (MapBiomas)") is None
