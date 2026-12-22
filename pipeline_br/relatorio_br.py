"""Dados do relatório municipal em PDF (web/js/ext/relatorio): série do PIB 2002–2023 e estrutura setorial do VAB.

Entradas:
  analysis/data/pib_municipios_2002_2023.parquet  passo "series" (PIB dos Municípios 2002–2023, IBGE; fator IPCA)
  raw_relatorio/pib_setores_2021_2023.csv          tools/coleta_relatorio.py (SIDRA 5938: PIB, impostos e VAB por
                                                   atividade de 2021–2023, R$ mil, via GitHub Actions)
Saídas:
  web/data/relatorio/<UF>.json  um arquivo por UF (só é baixado quando alguém gera um relatório):
      PIB nominal (R$ mil) e população usada pelo IBGE no per capita, 2002–2023, de cada município, da UF e do Brasil;
      VAB por setor do ano mais recente com setores; posição do PIB per capita 2023 no Brasil e na UF.
  web/data/sources.json         fonte "ibge_pib_setores" (SIDRA 5938)

Conferências (falham o passo se não baterem): SIDRA 2021 × espelho 2021 por município; SIDRA 2023 × espelho 2023;
soma dos setores + impostos = PIB; soma dos municípios = PIB do Brasil publicado nas Contas Regionais.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WEB = ROOT / "web" / "data"
OUT = WEB / "relatorio"
RR = ROOT / "raw_relatorio"
OUT.mkdir(parents=True, exist_ok=True)

ser = pd.read_parquet(ROOT / "analysis" / "data" / "pib_municipios_2002_2023.parquet")
ser["cod"] = ser["cod"].astype(str)
YEARS = sorted(int(y) for y in ser["ano"].unique())
defl = ser.groupby("ano")["fator_para_2025"].first()

# --- setores (SIDRA 5938) ---------------------------------------------------------------------------------------
setf = RR / "pib_setores_2021_2023.csv"
SECT = ["vab_agro", "vab_industria", "vab_servicos", "vab_adm_publica"]
st = pd.read_csv(setf, dtype={"cod": str})
st["ano"] = st["ano"].astype(int)
SECTOR_YEAR = int(st.dropna(subset=SECT)["ano"].max())
print("setores: anos", sorted(st.ano.unique()), "→ último com setores:", SECTOR_YEAR)

# conferência 1: SIDRA 2021 e 2023 × espelho (PIB total, R$ mil)
for ano in (2021, 2023):
    a = st[st.ano == ano].set_index("cod")["pib"]
    b = ser[ser.ano == ano].set_index("cod")["pib"] / 1000
    j = pd.concat([a, b], axis=1, keys=["sidra", "espelho"]).dropna()
    rel = ((j.sidra - j.espelho).abs() / j.espelho).max()
    print(f"PIB {ano}: {len(j)} municípios em comum; maior diferença relativa SIDRA × espelho = {rel:.2e}")
    assert len(j) >= 5560 and rel < 1e-3, "SIDRA e espelho divergem"
# conferência 2: setores + impostos = PIB
s = st[st.ano == SECTOR_YEAR].copy()
gap = ((s[SECT].sum(axis=1) + s["impostos"] - s["pib"]).abs() / s["pib"]).max()
print(f"{SECTOR_YEAR}: maior |Σ setores + impostos − PIB| / PIB = {gap:.2e}")
assert gap < 1e-3
sect = s.set_index("cod")

# conferência 3: soma do Brasil (PIB 2023 nominal, R$ trilhões). Contas Regionais 2023: R$ 10,9 trilhões.
br23 = ser[ser.ano == 2023]["pib"].sum() / 1e12
print(f"Brasil 2023, soma dos municípios: R$ {br23:.3f} trilhões")
assert 10.8 < br23 < 11.1

# --- série por município ----------------------------------------------------------------------------------------
ser["pib_mil"] = ser["pib"] / 1000
piv_pib = ser.pivot(index="cod", columns="ano", values="pib_mil").reindex(columns=YEARS)
piv_pop = ser.pivot(index="cod", columns="ano", values="pop").reindex(columns=YEARS)
uf_of = ser.groupby("cod")["uf"].last()
name_of = ser.groupby("cod")["nome"].last()


def arr(v, nd=0):
    return [None if (x is None or not np.isfinite(x)) else (round(float(x), nd) if nd else int(round(float(x)))) for x in v]


# PIB per capita 2023 publicado pelo IBGE e posições
pc = ser[ser.ano == 2023].set_index("cod")["pibpc"].dropna()
rank_br = pc.rank(ascending=False, method="min").astype(int)
pct_br = pc.rank(pct=True, method="max")  # fração dos municípios com PIB per capita ≤ o do município (1 = maior)
pib23 = ser[ser.ano == 2023].set_index("cod")["pib"].dropna()
rank_pib = pib23.rank(ascending=False, method="min").astype(int)
rank_uf = pc.groupby(uf_of.reindex(pc.index)).rank(ascending=False, method="min").astype(int)
n_uf = uf_of.reindex(pc.index).value_counts()

# crescimento real 2010–2023 (fator IPCA; mesma deflação para todos os anos → razão real)
def cagr(row, y0, y1):
    a, b = row.get(y0), row.get(y1)
    if a is None or b is None or not (a > 0 and b > 0):
        return None
    return (b * defl[y1] / (a * defl[y0])) ** (1 / (y1 - y0)) - 1


g = {c: cagr(piv_pib.loc[c], 2010, 2023) for c in piv_pib.index}
gs = pd.Series(g, dtype=float).dropna()
g_rank = gs.rank(ascending=False, method="min").astype(int)
g_pct = gs.rank(pct=True, method="max")


def sectors(df):
    return {k.replace("vab_", ""): round(float(df[k].sum()), 0) for k in SECT} | {"impostos": round(float(df["impostos"].sum()), 0), "pib": round(float(df["pib"].sum()), 0)}


nat_pib = piv_pib.sum(axis=0, min_count=1)
nat_pop = piv_pop.sum(axis=0, min_count=1)
BR = {"pib": arr(nat_pib.values), "pop": arr(nat_pop.values), "vab": sectors(sect)}

# UF: totais e posição entre as 27
uf_pib23 = piv_pib[2023].groupby(uf_of).sum()
uf_pop23 = piv_pop[2023].groupby(uf_of).sum()
uf_pc = (uf_pib23 * 1000 / uf_pop23)
uf_rank = uf_pc.rank(ascending=False, method="min").astype(int)
ufg = {u: cagr(piv_pib[uf_of == u].sum(axis=0, min_count=1), 2010, 2023) for u in uf_pc.index}
ufg_rank = pd.Series(ufg).rank(ascending=False, method="min").astype(int)

REG = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
reg_of = pd.Series({c: REG[c[0]] for c in piv_pib.index})
REGIAO = {}
for rg in REG.values():
    cs = reg_of[reg_of == rg].index
    REGIAO[rg] = {"nome": rg, "pib": arr(piv_pib.loc[cs].sum(axis=0, min_count=1).values),
                  "pop": arr(piv_pop.loc[cs].sum(axis=0, min_count=1).values), "vab": sectors(sect[sect.index.isin(cs)])}

files = {}
for uf in sorted(uf_of.unique()):
    cods = sorted(uf_of[uf_of == uf].index)
    munis = {}
    for c in cods:
        m = {"nome": name_of[c], "pib": arr(piv_pib.loc[c].values), "pop": arr(piv_pop.loc[c].values)}
        if c in sect.index:
            r = sect.loc[c]
            m["vab"] = {k.replace("vab_", ""): (None if pd.isna(r[k]) else round(float(r[k]), 0)) for k in SECT} | {
                "impostos": round(float(r["impostos"]), 0), "pib": round(float(r["pib"]), 0)}
        if c in pc.index:
            m["pibpc23"] = round(float(pc[c]), 2)
            m["rank_br"], m["rank_uf"] = int(rank_br[c]), int(rank_uf[c])
            m["pct_br"] = round(float(pct_br[c]), 4)
        if c in rank_pib.index:
            m["rank_pib_br"] = int(rank_pib[c])
        if c in gs.index:
            m["cresc_10_23"] = round(float(gs[c]), 5)
            m["cresc_rank_br"] = int(g_rank[c])
            m["cresc_pct_br"] = round(float(g_pct[c]), 4)
        munis[c] = m
    sub = sect[sect.index.isin(cods)]
    doc = {
        "version": 2, "uf": uf, "years": YEARS, "price_year": 2025,
        "deflator": {str(y): round(float(defl[y]), 6) for y in YEARS},
        "sector_year": SECTOR_YEAR, "units": {"pib": "R$ mil correntes", "pop": "habitantes (população usada pelo IBGE no PIB per capita)",
                                             "vab": f"R$ mil correntes de {SECTOR_YEAR}"},
        "n_br": int(len(pc)), "n_uf": int(n_uf.get(uf, 0)), "n_br_cresc": int(len(gs)),
        "pibpc23_mediana": {"brasil": round(float(pc.median()), 2), "uf": round(float(pc[pc.index.isin(cods)].median()), 2)},
        "brasil": BR, "regiao": REGIAO[REG[cods[0][0]]],
        "estado": {"pib": arr(piv_pib.loc[cods].sum(axis=0, min_count=1).values), "pop": arr(piv_pop.loc[cods].sum(axis=0, min_count=1).values),
                   "vab": sectors(sub), "pibpc23": round(float(uf_pc[uf]), 2), "rank_pibpc": int(uf_rank[uf]),
                   "cresc_10_23": round(float(ufg[uf]), 5), "cresc_rank": int(ufg_rank[uf])},
        "municipios": munis,
    }
    p = OUT / f"{uf}.json"
    json.dump(doc, open(p, "w"), ensure_ascii=False, separators=(",", ":"))
    files[uf] = p.stat().st_size
print(f"web/data/relatorio: {len(files)} UFs, {sum(files.values()) // 1024} kB no total (maior {max(files.values()) // 1024} kB)")

# --- fonte ------------------------------------------------------------------------------------------------------
src = json.load(open(WEB / "sources.json"))
src = [x for x in src if x["id"] != "ibge_pib_setores"]
cj = json.load(open(RR / "coleta.json"))
src.append({
    "id": "ibge_pib_setores", "title": "PIB dos Municípios: valor adicionado bruto por atividade, 2021–2023 (SIDRA, tabela 5938)",
    "publisher": "IBGE, API de agregados (coletado via GitHub Actions)",
    "homepage": "https://sidra.ibge.gov.br/tabela/5938",
    "license": "Dados públicos do IBGE",
    "vintage": f"PIB dos Municípios {SECTOR_YEAR} (divulgação de dez/2025)",
    "description": ("PIB, impostos líquidos de subsídios e valor adicionado bruto da agropecuária, indústria, serviços (exceto "
                    "administração pública) e administração pública de cada município, a preços correntes (R$ mil). "
                    "Conferido contra o espelho 2010–2023 (diferença < 0,1%) e Σ setores + impostos = PIB."),
    "used_for": ["Relatório municipal em PDF (estrutura setorial)"],
    "files": [{"file": "pib_setores_2021_2023.csv", "url": cj.get("setores", {}).get("url", ""), "retrieved": "2026-12-21",
               "bytes": setf.stat().st_size, "sha256": hashlib.sha256(setf.read_bytes()).hexdigest()}],
})
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("sources.json: + ibge_pib_setores")
