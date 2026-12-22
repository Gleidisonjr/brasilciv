"""Biblioteca comum dos passos (pipeline_br/comum.py), com números pequenos que dá para conferir à mão."""
import doctest
import json

import pytest

import comum
from comum import Nomes, monta_lente, norm, parcelas, pct_rank, ratio_lens, spread

# mapa de brinquedo: 3 hexágonos; o município A ocupa o 0 (75%) e o 1 (25%); o B, só o 1; o 2 fica fora do Brasil
PARTES = {"A": [(0, 0.75), (1, 0.25)], "B": [(1, 1.0)]}
DONO = [0, 0, -1]


def test_exemplos_das_docstrings():
    r = doctest.testmod(comum)
    assert r.attempted >= 8 and r.failed == 0


def test_parcelas_somam_um_e_principal_e_o_de_mais_pontos():
    partes, principal = parcelas({0: {0: 30}, 1: {0: 10, 1: 50}, 2: {}}, ["A", "B"])
    assert partes == PARTES
    assert principal == {0: "A", 1: "B"}


def test_spread_preserva_o_total_e_ignora_vazio_e_desconhecido():
    v = spread({"A": 100, "B": 40, "C": None, "Z": 999}, PARTES, 3)
    assert v == [75.0, 65.0, 0.0] and sum(v) == 140


def test_ratio_lens_e_media_ponderada_nao_media_simples():
    # hex 1: (25 + 0) ÷ (250 + 750) = 2,5%; a média simples de 10% e 0% daria 5%
    assert ratio_lens({"A": 100, "B": 0}, {"A": 1000, "B": 750}, PARTES, DONO) == [0.1, 0.025, None]


def test_ratio_lens_escala_minimo_e_subtracao():
    num, den = {"A": 12}, {"A": 10, "B": 1e9}  # B não tem numerador: também sai do denominador
    assert ratio_lens(num, den, PARTES, DONO, scale=100, digits=0) == [120.0, 120.0, None]
    assert ratio_lens(num, den, PARTES, DONO, minus=1, digits=2) == [0.2, 0.2, None]
    assert ratio_lens(num, den, PARTES, DONO, min_den=5) == [1.2, None, None]


def test_pct_rank_ignora_extremos_e_vazios():
    assert pct_rank([None, *range(101)]) == [2, 98]
    assert pct_rank([None]) == [0, 1]


def test_norm_e_busca_por_nome():
    assert norm("Santa Bárbara d'Oeste") == norm("SANTA BARBARA D OESTE") == "SANTABARBARADOESTE"
    n = Nomes({("RN", "ACU"): "2400208", ("MT", "CUIABA"): "5103403"})
    assert n.find("RN", "ASSU") == "2400208"          # nome alternativo
    assert n.find("MT", "CUIABAA") == "5103403"       # parecido
    assert n.find("MT", "SINOP") is None              # longe demais
    assert n.find("RN", "CUIABA") is None             # outra UF


def test_monta_lente_log_ignora_zero_e_respeita_piso():
    lente = monta_lente("x", "g", "X", "🔹", "i", "un", "float", "income", "good", "f", "d", [0, 0.001, 5, None], "log", piso_log=0.01)
    assert lente["domain"][0] == 0.01
    assert isinstance(lente["ramp"], list) and "note" not in lente
    cat = monta_lente("c", "g", "C", "🔹", "i", "un", "category", None, "neutral", "f", "d", [0, 1],
                      categories=[{"id": 0, "name": "a", "color": "#000"}, {"id": 1, "name": "b", "color": "#fff"}])
    assert cat["domain"] == [0, 1] and cat["ramp"] == ["#000", "#fff"]


def test_fontes_sao_trocadas_sem_duplicar(tmp_path, monkeypatch):
    monkeypatch.setattr(comum, "WEB", tmp_path)
    comum.grava_json("sources", [{"id": "a", "v": 1}, {"id": "velha", "v": 1}])
    for _ in range(2):
        comum.grava_fontes([{"id": "a", "v": 2}], remover=("velha",))
    assert json.loads((tmp_path / "sources.json").read_text()) == [{"id": "a", "v": 2}]


def test_fileinfo(tmp_path):
    p = tmp_path / "x.csv"
    p.write_bytes(b"abc")
    f = comum.fileinfo(p, "https://exemplo", "2026-12-22")
    assert (f["file"], f["bytes"], f["retrieved"]) == ("x.csv", 3, "2026-12-22")
    assert f["sha256"].startswith("ba7816bf")


def test_secoes_cnae_cobrem_as_divisoes_sem_repetir():
    div = [d for v in comum.SECOES_CNAE.values() for d in v[2]]
    assert len(div) == len(set(div)) == len(comum.SECAO_DA_DIVISAO) == 87


@pytest.mark.skipif(not (comum.ROOT / "raw_conjuntura" / "sidra_6381.csv").exists(), reason="sem raw_conjuntura/")
def test_desocupacao_brasil():
    d = comum.desocupacao_brasil()
    assert 0 < d["taxa"] < 0.3 and str(d["ano"]) in d["periodo"]


@pytest.mark.skipif(not list((comum.ROOT / "raw_regional2").glob("rais_2025_*.csv")), reason="sem raw_regional2/")
def test_rais_oficial_2025_bate_com_o_sumario_do_mte():
    assert sum(sum(v.values()) for v in comum.rais_oficial_2025().values()) == 59_970_945
