"""Um conceito, um número: falha se dois arquivos de web/data derem valores diferentes para a mesma coisa.

A lista comentada, com fonte e ano de cada número, está em docs/metodologia/numeros-de-referencia.md. Ao atualizar uma
fonte (RAIS de outro ano, PIB novo), mude o número aqui E na tabela do documento: um dos testes confere os dois."""
import json
import re
from functools import lru_cache

import pytest

from conftest import ROOT

WEB = ROOT / "web" / "data"
DOC = ROOT / "docs" / "metodologia" / "numeros-de-referencia.md"

# conceito → valor nacional publicado no site
REFERENCIA = {
    "populacao_2026": 214_211_951,
    "populacao_censo_2022": 203_080_756,
    "pib_2023": 10_943_345_438_880,
    "pib_per_capita_2023": 53_886.67,
    "empregos_formais_2025": 59_967_880,
    "desocupacao_pnad": 0.051,
    "desocupacao_censo_2022": 0.0567,
}


@lru_cache(None)
def j(nome):
    p = WEB / f"{nome}.json"
    if not p.exists():
        pytest.skip(f"{p.name} não gerado")
    return json.loads(p.read_text(encoding="utf-8"))


@lru_cache(None)
def coluna(nome):
    c = j("counties")
    i = c["columns"].index(nome)
    return {r[0]: r[i] for r in c["rows"]}


def soma(nome):
    return sum(v for v in coluna(nome).values() if v is not None)


@lru_cache(None)
def lente(id_):
    return next(x for x in j("lenses")["lenses"] if x["id"] == id_)


def iguais(valores, esperado, tol=1e-9):
    ruins = {k: v for k, v in valores.items() if v is None or abs(v - esperado) > tol * abs(esperado)}
    assert not ruins, f"esperado {esperado:,}; diferentes: {ruins}"


def test_populacao():
    n = j("nation")["nation"]
    iguais({"nation": n["population"], "municípios": soma("population"), "estados": sum(s["population"] for s in j("states")),
            "demografia": j("demografia")["brasil"]["pop2026"]}, REFERENCIA["populacao_2026"])
    iguais({"municípios": soma("pop_censo2022"), "demografia": j("demografia")["brasil"]["pop2022"],
            "linha do tempo": j("timeseries")["nation"]["pop"][-1]}, REFERENCIA["populacao_censo_2022"], 1e-7)


def test_pib_e_pib_per_capita():
    n = j("nation")["nation"]
    iguais({"nation": n["gdp"], "municípios": soma("gdp"), "estados": sum(s["gdp"] for s in j("states"))}, REFERENCIA["pib_2023"])
    pc = REFERENCIA["pib_per_capita_2023"]
    # a soma das populações implícitas (PIB ÷ PIB per capita publicado) devolve o per capita oficial do Brasil
    pib, inc = coluna("gdp"), coluna("income")
    impl = sum(v for v in pib.values() if v) / sum(pib[g] / inc[g] for g in pib if inc[g])
    iguais({"nation": n["gdp_per_capita"], "municípios": impl}, pc, 1e-6)
    ts = j("timeseries")
    real = ts["nation"]["pib"][-1] * 1e6 / ts["nation"]["pop"][-1]
    iguais({"linha do tempo ÷ deflator": real / ts["deflator"]["2023"]}, pc, 1e-4)
    for s in j("states"):
        p = WEB / "relatorio" / f"{s['abbr']}.json"
        if p.exists():
            iguais({s["abbr"]: s["gdp_per_capita"]}, json.loads(p.read_text())["estado"]["pibpc23"], 1e-6)


def test_uma_so_lente_de_pib_per_capita_e_de_emprego():
    L = j("lenses")
    ids = {x["id"] for x in L["lenses"]}
    for velho, novo in L["aliases"].items():
        assert velho not in ids and novo in ids, f"{velho} → {novo}"
    assert not [x["id"] for x in L["lenses"] if "de 2025 por habitante" in x["unit"]], "valor em reais constantes só na linha do tempo"
    assert "emprego_rais_2025_microdados" not in j("counties")["columns"]


def test_empregos_formais():
    n, t, r = j("nation")["nation"], j("trabalho")["rais"], j("regional")
    iguais({"barra do topo": n["formal_jobs"], "setores da barra": sum(n["jobs"].values()), "municípios": soma("vinculos_rais_2025"),
            "estados": sum(s["formal_jobs"] for s in j("states")), "painel Trabalho": t["brasil"]["vinculos"],
            "painel Trabalho, UFs": sum(u["vinculos"] for u in t["uf"].values()), "painel Regional": r["validacao"]["2025"]["usado"],
            "Regional por seção": sum(j("regional_mun")["nat2025"])}, REFERENCIA["empregos_formais_2025"])
    # setor, sexo e escolaridade do painel Trabalho usam a base com abandonados: tem de estar dito no arquivo
    b = t["base"]
    assert b["texto"] and b["vinculos_base"] - b["vinculos_oficial"] == b["abandonados"] > 0
    assert sum(s["brasil"]["vinculos"] for s in t["setor"]) == pytest.approx(b["vinculos_base"], rel=1e-3)


def test_desocupacao():
    n = j("nation")["nation"]
    serie = next(s for s in j("conjuntura")["series"] if s["id"] == "desocupacao")["ultimo"]
    assert n["unemployment"] == pytest.approx(serie["valor"] / 100) == REFERENCIA["desocupacao_pnad"]
    assert str(n["unemployment_year"]) == serie["data"][:4] and n["unemployment_period"] in n["unemployment_label"]
    assert n["unemployment_censo2022"] == REFERENCIA["desocupacao_censo_2022"]
    for x in [*j("states"), *j("cities")]:
        assert x["unemployment"] == x["unemployment_censo2022"] and x["unemployment_year"] == 2022


def test_financas_municipais_iguais_nos_paineis():
    a, b = coluna("receita_corrente"), coluna("receita_corrente_pc")
    r = j("receitas")
    i = {k: q for q, k in enumerate(r["colunas"])}
    comuns = [g for g, v in r["municipios"].items() if a.get(g) and b.get(g)]
    assert len(comuns) > 5000
    # as duas coletas do SICONFI são de dias diferentes: poucas prefeituras retificaram a declaração entre elas
    fora = [g for g in comuns if r["municipios"][g][i["ano"]] == 2025 and abs(r["municipios"][g][i["total"]] / a[g] - 1) > 0.001]
    assert len(fora) <= 0.02 * len(comuns), f"{len(fora)} prefeituras com receita diferente entre Finanças e Receitas"
    gasto = j("gasto")["totais"]
    iguais({"educação": soma("gasto_educacao_2025")}, gasto["educacao"], 1e-6)
    iguais({"saúde": soma("gasto_saude_2025")}, gasto["saude"], 1e-6)


def test_exportacoes():
    br = j("comex")["brasil"]
    for col, fl, per in (("exportacoes_2025", "exp", "2025"), ("exportacoes_2026", "exp", "2026"),
                         ("importacoes_2025", "imp", "2025"), ("importacoes_2026", "imp", "2026")):
        # o total do Brasil inclui o que o ComexStat não atribui a nenhum município (menos de 0,01%)
        assert 0 <= br[fl][per] - soma(col) < 1e-4 * br[fl][per], col


def test_boa_esperanca_do_norte():
    g = "5101837"
    assert coluna("population")[g] == 5983 and coluna("vinculos_rais_2025")[g] > 0
    for k in ("gdp", "income", "pop_censo2022", "obitos_2025", "leitos_hosp"):  # sem dado próprio: vazio, nunca zero
        assert coluna(k)[g] is None, k


def test_documento_traz_os_mesmos_numeros():
    txt = re.sub(r"[.\s]", "", DOC.read_text(encoding="utf-8"))
    for k, v in REFERENCIA.items():
        if v < 1:
            s = f"{v * 100:.2f}".rstrip("0").replace(".", ",") + "%"
        else:
            s = f"{v:.2f}".replace(".", ",") if isinstance(v, float) else str(v)
        assert s in txt, f"{k}: {s} não está em {DOC.name}"
