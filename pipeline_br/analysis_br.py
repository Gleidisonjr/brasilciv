"""Brasil: análises (série 2002–2023, tipos de município, LISA, convergência) → lentes extras e timeseries.json.

Roda DEPOIS de econ_br.py (que reescreve lenses.json e sources.json): acrescenta o grupo de lentes "Análises"
(sempre substitui as lentes desse grupo, então pode rodar de novo) e escreve web/data/timeseries.json para a
extensão da linha do tempo (web/js/ext/timeline). Antes, rode analysis/build_dataset.py.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "analysis"))
import lib  # noqa: E402

WEB = ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
owner = W["owner"]
SIZE = len(owner)
mun_ids = W["mun_ids"]
US_RAMPS = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}

# participação de cada município em cada hex (treliça de 4 km, igual ao econ_br) e município majoritário do hex
tot = Counter()
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
major = {}
for cell, cnt in W["cell_mun_pts"].items():
    if not cnt:
        continue
    major[cell] = mun_ids[cnt.most_common(1)[0][0]]
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
land = [i for i in range(SIZE) if owner[i] >= 0]


def r(v, d=3):
    return None if v is None or (isinstance(v, float) and not math.isfinite(v)) else round(v, d)


def pct_dom(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None and math.isfinite(x))
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]]


def by_major(series: pd.Series):
    """Valor do município que ocupa a maior parte de cada hex."""
    out = []
    for i in range(SIZE):
        v = series.get(major.get(i)) if owner[i] >= 0 else None
        out.append(None if v is None or (isinstance(v, float) and not math.isfinite(v)) else int(v))
    return out


# --- 1. série por hex, cidade, estado e país -------------------------------------------------------------------------
P = lib.panel()
years = list(range(lib.FIRST, lib.LAST + 1))
pib = P.pivot(index="cod", columns="ano", values="pib_real")
pop = P.pivot(index="cod", columns="ano", values="pop")
sect = {k: P.pivot(index="cod", columns="ano", values=k + "_real") for k in ("agro", "ind", "serv", "adm")}

cell_pib = np.zeros((SIZE, len(years)))
cell_pop = np.zeros((SIZE, len(years)))
for cod, lst in share.items():
    if cod not in pib.index:
        continue
    a = pib.loc[cod].reindex(years).to_numpy(float)
    b = pop.loc[cod].reindex(years).to_numpy(float)
    ok = np.isfinite(a) & np.isfinite(b)
    for cell, f in lst:
        cell_pib[cell, ok] += a[ok] * f
        cell_pop[cell, ok] += b[ok] * f
with np.errstate(divide="ignore", invalid="ignore"):
    cell_pc = np.where(cell_pop > 50, cell_pib / cell_pop, np.nan)
pc_dom = pct_dom([v for v in cell_pc[land].ravel()])
growth_cells = cell_pc[:, -1] / cell_pc[:, 0] - 1
gr_all = []
for k in range(1, len(years)):
    gr_all += list((cell_pc[land, k] / cell_pc[land, 0] - 1))
gr_dom = pct_dom(gr_all, 0.03, 0.97)

cities = json.load(open(WEB / "cities.json"))
states = json.load(open(WEB / "states.json"))


def agg(members):
    mem = [c for c in members if c in pib.index]
    out = {"pop": [], "pib": [], "agro": [], "ind": [], "serv": [], "adm": []}
    for y in years:
        out["pop"].append(int(pop.loc[mem, y].sum()))
        out["pib"].append(round(pib.loc[mem, y].sum() / 1e6))
        for k in ("agro", "ind", "serv", "adm"):
            v = sect[k].loc[mem, y]
            out[k].append(None if v.isna().all() else round(v.sum() / 1e6))
    return out


ts_cities = {c["id"]: agg(c["counties"] + ([c["id"]] if c["id"].isdigit() and c["id"] not in c["counties"] else [])) for c in cities}
ts_states = {s["abbr"]: agg([c for c in pib.index if c[:2] == s["fips"]]) for s in states}
ts_nation = agg(list(pib.index))
defl = pd.read_csv(lib.DATA / "ipca_anual.csv", index_col=0)["fator_para_2025"]
timeseries = {
    "version": 1, "years": years, "price_year": lib.PRICE_YEAR, "last_sectors": lib.LAST_SECTORS,
    "sources": ["ibge_pib_serie", "ibge_ipca"],
    "units": {"pib": "milhões de reais de 2025", "pop": "habitantes", "pibpc": "reais de 2025 por habitante"},
    "deflator": {str(y): round(float(defl[y]), 4) for y in years},
    "note": (f"PIB dos Municípios do IBGE, {lib.FIRST}–{lib.LAST}, em reais médios de {lib.PRICE_YEAR}: cada ano é multiplicado pela "
             f"razão entre a média do IPCA (número-índice, SIDRA tabela 1737) de {lib.PRICE_YEAR} e a do ano. Para 2022 e 2023 o IBGE "
             f"divulgou só o PIB e o PIB per capita (nota técnica 02/2024): os setores param em {lib.LAST_SECTORS}. A população é a que o "
             f"IBGE usou no PIB per capita (estimativas até 2021, Censo 2022 depois)."),
    "domain": {"pibpc": [round(pc_dom[0]), round(pc_dom[1])], "growth": [round(gr_dom[0], 3), round(gr_dom[1], 3)]},
    "cells": land,
    "pibpc": [[None if not math.isfinite(v) else int(round(v)) for v in cell_pc[land, k]] for k in range(len(years))],
    "cities": ts_cities, "states": ts_states, "nation": ts_nation,
}
json.dump(timeseries, open(WEB / "timeseries.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- 2–4. tipos de município, LISA e convergência ------------------------------------------------------------------
# Análises além do descritivo (k-means, LISA, convergência β) ficam ARQUIVADAS: só rodam com BRASILCIV_AVANCADO=1.
# Decisão de dez/2026: por ora o site mostra só análise descritiva.
AVANCADO = os.environ.get("BRASILCIV_AVANCADO") == "1"
# --- ------------------------------------------------------------------
if AVANCADO:
    lab, prof, scores, k = lib.run_clusters()
    F = lib.features()
    mg_pc, _, lisa_pc = lib.lisa(np.log(F["pibpc"]))
    mg_idh, _, lisa_idh = lib.lisa(F["idhm"])
    conv = lib.convergence()

    CL_COLORS = {"Metrópoles e grandes centros urbanos": "#9887ef", "Polos industriais e extrativos": "#e76624",
                 "Agronegócio rico": "#d28e05", "Municípios da floresta": "#0aac23",
                 "Pobres e dependentes do setor público": "#e24d8b", "Cidades médias de serviços": "#338ced",
                 "Interior agropecuário": "#00a888", "Interior de economia mista": "#8fa6bd"}
    order = list(prof.sort_values("pibpc_mediano", ascending=False).index)
    cats = []
    for n in order:
        base = n.split(" (")[0]
        p = prof.loc[n]
        cats.append({"id": len(cats), "name": n, "color": CL_COLORS.get(base, "#8fa6bd"),
                     "description": f"{int(p['municipios'])} municípios, {p['pop'] / 1e6:.1f} milhões de habitantes; PIB per capita mediano de R$ {p['pibpc_mediano'] / 1e3:.1f} mil (2023, R$ de 2025)".replace(".", ",", 1)})
    cidx = {c["name"]: c["id"] for c in cats}
    sil = float(scores.loc[scores.k == k, "silhouette"].iloc[0])
    LISA_ORDER = ["Polo rico (alto-alto)", "Bolsão de pobreza (baixo-baixo)", "Rico cercado de pobres (alto-baixo)",
                  "Pobre cercado de ricos (baixo-alto)", "Não significativo"]
    LISA_COL = ["#d7301f", "#2c7bb6", "#fdae61", "#abd9e9", "#4a4f57"]
    lcats = [{"id": i, "name": n, "color": c} for i, (n, c) in enumerate(zip(LISA_ORDER, LISA_COL))]
    lidx = {n: i for i, n in enumerate(LISA_ORDER)}


def fmt(x, d=2):
    return f"{x:.{d}f}".replace(".", ",")


new = []


def lens(id_, name, icon, emoji, unit, fmt_, scale, values, desc, ramp=None, categories=None, higher="neutral", note=None, source="ibge_pib_serie", domain=None):
    L = {"id": id_, "group": "analysis", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt_,
         "scale": scale, "higher_is": higher, "source": source, "description": desc,
         "values": [None if owner[i] < 0 else values[i] for i in range(SIZE)]}
    if categories:
        L.update(categories=categories, ramp=[c["color"] for c in categories], domain=[0, len(categories) - 1])
    else:
        L["ramp"] = ramp
        L["domain"] = domain or [r(x, 4) for x in pct_dom([v for v in L["values"] if v is not None])]
    if note:
        L["note"] = note
    new.append(L)


lens("pibpc_2023", f"PIB per capita {lib.LAST}", "l-income", "💵", f"R$ de {lib.PRICE_YEAR} por habitante", "usd", "log",
     [None if not math.isfinite(v) else round(v) for v in cell_pc[:, -1]],
     f"PIB de {lib.LAST} (o ano mais recente do PIB dos Municípios do IBGE) dividido pela população do Censo 2022, em reais de {lib.PRICE_YEAR} "
     f"(IPCA). Use a Linha do tempo no topo para ver cada ano desde {lib.FIRST}.", ramp=US_RAMPS["income"], higher="good",
     note="PIB por habitante não é renda: mede onde a produção acontece.")
lens("growth_pibpc", f"Crescimento real {lib.FIRST}–{lib.LAST}", "l-income", "📈", "ao ano", "pct", "linear",
     [None if not (owner[i] >= 0 and math.isfinite(growth_cells[i]) and growth_cells[i] > -1) else r((1 + growth_cells[i]) ** (1 / (lib.LAST - lib.FIRST)) - 1, 4) for i in range(SIZE)],
     f"Crescimento médio anual do PIB per capita real (R$ de {lib.PRICE_YEAR}) entre {lib.FIRST} e {lib.LAST}, somando os municípios do hex.",
     ramp=["#5e1742", "#a83f5f", "#d9836b", "#f2d0a0", "#9fd38a", "#2f9e5b"], higher="good")
if AVANCADO:
    lens("tipos", "Tipos de município", "g-people", "🧩", "grupo (k-means)", "category", "linear",
         by_major(lab.map(cidx)),
         f"Agrupamento k-means de {len(lab)} municípios em {k} tipos por 10 variáveis padronizadas: PIB per capita {lib.LAST} (log), peso de agro, indústria, "
         f"serviços e setor público ({lib.LAST_SECTORS}), IDHM, densidade (log) e parcelas de floresta, agropecuária e área urbana. k = {k} tem a maior "
         f"silhueta entre 4 e 8 ({fmt(sil)}). Cada hex mostra o tipo do município que ocupa a maior parte dele.",
         categories=cats, source="analise_brasilciv")
    lens("lisa_pibpc", "Polos e bolsões: PIB per capita", "g-prosperity", "🎯", "LISA (p < 0,05)", "category", "linear",
         by_major(lisa_pc.map(lidx)),
         f"Moran local (LISA) do log do PIB per capita {lib.LAST}, com os 8 vizinhos mais próximos de cada sede e 999 permutações. "
         f"Moran global I = {fmt(mg_pc.I, 3)} (p = {fmt(mg_pc.p_sim, 3)}): municípios ricos ficam perto de ricos e pobres perto de pobres.",
         categories=lcats, source="analise_brasilciv", note="Associação espacial, não causa. Valores do município que ocupa a maior parte do hex.")
    lens("lisa_idhm", "Polos e bolsões: IDHM", "l-bachelors", "🎯", "LISA (p < 0,05)", "category", "linear",
         by_major(lisa_idh.map(lidx)),
         f"Moran local (LISA) do IDHM 2010, com os 8 vizinhos mais próximos e 999 permutações. Moran global I = {fmt(mg_idh.I, 3)} (p = {fmt(mg_idh.p_sim, 3)}).",
         categories=lcats, source="analise_brasilciv", note="IDHM do Censo 2010: o novo, com o Censo 2022, ainda não está disponível aqui.")

L = json.load(open(WEB / "lenses.json"))
L["lenses"] = [l for l in L["lenses"] if l.get("group") != "analysis"] + new
L["groups"] = [g for g in L["groups"] if g["id"] != "analysis"] + [{"id": "analysis", "name": "Análises"}]
L["analysis"] = {
    "pib_real_growth": r(ts_nation["pib"][-1] / ts_nation["pib"][0] - 1, 3),
    "pibpc_real_growth": r((ts_nation["pib"][-1] / ts_nation["pop"][-1]) / (ts_nation["pib"][0] / ts_nation["pop"][0]) - 1, 3),
    "years": [lib.FIRST, lib.LAST], "price_year": lib.PRICE_YEAR,
}
if AVANCADO:
    L["analysis"].update({
        "moran_pibpc": r(mg_pc.I, 3), "moran_pibpc_p": r(mg_pc.p_sim, 3), "moran_idhm": r(mg_idh.I, 3), "moran_idhm_p": r(mg_idh.p_sim, 3),
        "k": k, "silhouette": r(sil, 3), "beta": r(conv["beta"], 4), "beta_se": r(float(conv["model"].bse["ly0"]), 4),
        "beta_uf": r(conv["beta_uf"], 4), "half_life": r(conv["half_life"], 1), "r2": r(conv["model"].rsquared, 3),
        "sigma_first": r(float(conv["sigma"][lib.FIRST]), 3), "sigma_last": r(float(conv["sigma"][lib.LAST]), 3),
        "lisa_counts": {k_: int(v_) for k_, v_ in lisa_pc.value_counts().items()},
    })
txt = json.dumps(L, ensure_ascii=False, separators=(",", ":"), default=lambda o: o.item() if hasattr(o, "item") else str(o))
(WEB / "lenses.json").write_text(txt)


def fileinfo(path: Path, url: str):
    return {"file": path.name, "url": url, "retrieved": "2026-12-21", "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


RA = ROOT / "raw_analysis"
GH = "https://raw.githubusercontent.com"
S = [s for s in json.load(open(WEB / "sources.json")) if s["id"] not in ("ibge_pib_serie", "ibge_ipca", "analise_brasilciv")]
S += [
    {"id": "ibge_pib_serie", "title": "PIB dos Municípios, séries 2002–2009 e 2010–2023", "publisher": "IBGE (espelhos no GitHub)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html",
     "license": "Dados públicos do IBGE", "vintage": "2002–2023 (divulgação de dez/2025)",
     "description": "PIB e valor adicionado por setor de cada município, ano a ano. Para 2022 e 2023 o IBGE divulgou só o PIB e o PIB per capita (nota técnica 02/2024 do Sistema de Contas Nacionais).",
     "used_for": ["Linha do tempo", "Lentes de análise"],
     "files": [fileinfo(RA / "pib_2002_2009.xls", f"{GH}/danielnrocha/Convergencia_PIB_Municipios/master/PIB%20dos%20Municipios%20-%20base%20de%20dados%202002-2009.xls"),
               fileinfo(RA / "pib_2010_2023.parquet", f"{GH}/edilton-bs/analise_PIB_municipios/main/pib_municipios.parquet")]},
    {"id": "ibge_ipca", "title": "IPCA, número-índice (SIDRA tabela 1737)", "publisher": "IBGE, via santannaf/ipca-sidra-go",
     "homepage": "https://sidra.ibge.gov.br/tabela/1737", "license": "Dados públicos do IBGE", "vintage": "dez/1979 a set/2026",
     "description": f"Deflator: valores de cada ano multiplicados pela razão entre a média anual do índice em {lib.PRICE_YEAR} e no ano.",
     "used_for": ["Valores reais da linha do tempo"], "files": [fileinfo(RA / "ipca_sidra_1737.csv", f"{GH}/santannaf/ipca-sidra-go/master/output/ipca_historico.csv")]},
    {"id": "analise_brasilciv", "title": "Análises do brasilciv (k-means, LISA, convergência)", "publisher": "este projeto",
     "homepage": "https://github.com/Gleidisonjr/brasilciv/tree/main/analysis", "license": "MIT", "vintage": f"{lib.FIRST}–{lib.LAST}",
     "description": "Agrupamento k-means (scikit-learn), Moran global e local (PySAL esda) e regressões de convergência (statsmodels); código e notebooks na pasta analysis/.",
     "used_for": ["Lentes de análise"], "files": []},
]
if not AVANCADO:
    S = [x for x in S if x["id"] != "analise_brasilciv"]
json.dump(S, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"timeseries.json {(WEB / 'timeseries.json').stat().st_size // 1024} kB; lentes novas: {[l['id'] for l in new]}; avançado={AVANCADO}")
print(json.dumps(L["analysis"], ensure_ascii=False))
