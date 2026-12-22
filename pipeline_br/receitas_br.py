"""Brasil: de onde vem o dinheiro de cada prefeitura (composição da receita corrente) e quanto dela vem do ISS e da
cota-parte do ICMS, os dois tributos que o IBS da reforma tributária (EC 132/2023, LC 214/2025) vai substituir.

Análise só DESCRITIVA: valores declarados pelas prefeituras ao Tesouro, divididos pela população e pela receita
corrente, e comparados com a mediana da UF, do porte populacional e do Brasil. Nada aqui estima ganho ou perda com a
reforma. Metodologia: docs/metodologia/receitas.md.

Fonte: SICONFI, DCA Anexo I-C de 2025 (2024 onde a prefeitura não entregou a de 2025), coletada pelo GitHub Actions
com tools/coleta_receitas.py (arquivos em raw_receitas/). População: estimativas do IBGE de 1º/7 do mesmo ano
(SIDRA 6579, raw_ia/populacao_2024_2025.csv).

Saídas: lentes no grupo "Economia" (lenses.json), colunas novas no counties.json, web/data/receitas.json (composição
completa e medianas para o painel web/js/ext/receitas) e a fonte stn_siconfi_receitas no sources.json.
"""

from __future__ import annotations

import hashlib
import json
import pickle
import statistics
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.core.hexgrid import HexGrid  # noqa: E402

RR, WEB = ROOT / "raw_receitas", ROOT / "web" / "data"
POPF = ROOT / "raw_ia" / "populacao_2024_2025.csv"
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_receitas.py"
DOC = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/receitas.md"

FILES = sorted(RR.glob("receitas_dca_*.csv"))
if not FILES:
    print("receitas: raw_receitas/receitas_dca_*.csv ausente, pulando")
    sys.exit(0)

W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner, mun_ids = W["owner"], W["mun_ids"]
tot = defaultdict(int)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
cdoc = json.load(open(WEB / "counties.json"))
ci = {k: j for j, k in enumerate(cdoc["columns"])}
for r in cdoc["rows"]:
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
UF_OF = {r[ci["geoid"]]: r[ci["state"]] for r in cdoc["rows"]}
GEOS = set(UF_OF)
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3):
    """Razão por hex: soma dos numeradores ÷ soma dos denominadores dos municípios que tocam o hex."""
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > 0 else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]]


# --- 1. dados brutos --------------------------------------------------------------------------------------------
df = pd.concat([pd.read_csv(f, dtype={"cod": str}) for f in FILES])
df = df[df.ano.notna() & df.cod.isin(GEOS)].drop_duplicates("cod").fillna(0.0)
df["ano"] = df.ano.astype(int)
pop = pd.read_csv(POPF, dtype={"cod": str})
POP = {(c, int(a)): float(p) for c, a, p in zip(pop.cod, pop.ano, pop["pop"])}


def liq(r, k):
    """Valor líquido: receita bruta realizada − deduções (FUNDEB e outras: restituições etc.)."""
    return r.get(k, 0.0) - r.get(k + "_dfundeb", 0.0) - r.get(k + "_doutras", 0.0)


# Componentes da receita corrente (ordem das barras). grupo: própria / União / estado / educação e saúde / outras.
COMP = [
    ("iptu", "IPTU", "propria", "Imposto sobre a propriedade predial e territorial urbana (municipal)."),
    ("iss", "ISS", "propria", "Imposto sobre serviços (municipal). Será extinto em 2033 e substituído pelo IBS."),
    ("itbi", "ITBI", "propria", "Imposto sobre a transmissão de imóveis entre vivos (municipal)."),
    ("irrf", "IR retido na fonte", "propria",
     "Imposto de renda que a própria prefeitura retém de salários e pagamentos que faz; pertence ao município (art. 158, I, CF)."),
    ("taxas", "Taxas", "propria", "Taxas de fiscalização (poder de polícia) e de serviços prestados."),
    ("icms", "Cota-parte do ICMS", "estado",
     "25% do ICMS arrecadado pelo estado, repassado aos municípios (art. 158, IV, CF). O ICMS será extinto em 2033."),
    ("ipva", "Cota-parte do IPVA", "estado", "50% do IPVA dos veículos licenciados no município (art. 158, III, CF)."),
    ("fpm", "FPM", "uniao", "Fundo de Participação dos Municípios: parcela do IR e do IPI arrecadados pela União (art. 159, I, CF)."),
    ("sus", "SUS (União e estado)", "vinculada", "Repasses fundo a fundo do Sistema Único de Saúde, da União e do estado."),
    ("fundeb", "Fundeb", "vinculada",
     "Retorno do Fundeb (fundo estadual da educação básica) e complementação da União; só pode ser gasto em educação."),
    ("outras", "Outras receitas correntes", "outras",
     "Tudo o mais: demais transferências (royalties, ITR, salário-educação, assistência social…), contribuições "
     "(previdência própria, iluminação pública), receita patrimonial, de serviços, multas etc."),
]
IDS = [c[0] for c in COMP]
PROPRIA = ["iptu", "iss", "itbi", "irrf", "taxas"]

rows = {}
for r in df.to_dict("records"):
    total = liq(r, "rec_corr")
    p = POP.get((r["cod"], r["ano"]))
    if total <= 0 or not p:
        continue
    v = {k: liq(r, k) for k in ("iptu", "iss", "itbi", "irrf", "taxas", "icms", "ipva", "fpm")}
    v["sus"] = liq(r, "sus_uniao") + liq(r, "sus_estado")
    v["fundeb"] = liq(r, "fundeb") + liq(r, "fundeb_uniao")
    v["outras"] = total - sum(v.values())
    rows[r["cod"]] = {"ano": r["ano"], "pop": p, "total": total, "icms_bruto": r.get("icms", 0.0), **v}

n_ano = defaultdict(int)
for x in rows.values():
    n_ano[x["ano"]] += 1
ANO = max(n_ano, key=n_ano.get)
neg = [g for g, x in rows.items() if x["outras"] < -0.01 * x["total"]]
print(f"receitas: {len(rows)} municípios com DCA ({dict(sorted(n_ano.items()))}); {len(GEOS) - len(rows)} sem dados; "
      f"{len(neg)} com 'outras' negativa (>1% da receita)")
T = {k: sum(x[k] for x in rows.values()) for k in IDS + ["total"]}
print("totais (R$ bi): " + ", ".join(f"{k} {T[k] / 1e9:.1f}" for k in IDS + ["total"]))


# --- 2. porte populacional e medianas -------------------------------------------------------------------------------
PORTES = [(0, 5e3, "até 5 mil hab."), (5e3, 10e3, "5 a 10 mil"), (10e3, 20e3, "10 a 20 mil"), (20e3, 50e3, "20 a 50 mil"),
          (50e3, 100e3, "50 a 100 mil"), (100e3, 500e3, "100 a 500 mil"), (500e3, 1e12, "mais de 500 mil")]


def porte(p):
    return next(i for i, (a, b, _) in enumerate(PORTES) if a <= p < b)


def ind(x):
    """Indicadores de um município: R$ por habitante e % da receita corrente de cada componente, e as lentes."""
    out = {f"{k}_pc": x[k] / x["pop"] for k in IDS}
    out.update({f"{k}_pct": x[k] / x["total"] for k in IDS})
    out["total_pc"] = x["total"] / x["pop"]
    out["propria_pc"] = sum(x[k] for k in PROPRIA) / x["pop"]
    out["propria_pct"] = sum(x[k] for k in PROPRIA) / x["total"]
    out["iss_icms_pct"] = (x["iss"] + x["icms"]) / x["total"]
    out["iss_icms_pc"] = (x["iss"] + x["icms"]) / x["pop"]
    return out


IND = {g: ind(x) for g, x in rows.items()}
KEYS = list(next(iter(IND.values())).keys())


def medianas(geos):
    geos = [g for g in geos if g in IND]
    return {"n": len(geos), **{k: round(statistics.median(IND[g][k] for g in geos), 4) for k in KEYS}} if geos else None


by_uf, by_porte = defaultdict(list), defaultdict(list)
for g, x in rows.items():
    by_uf[UF_OF[g]].append(g)
    by_porte[porte(x["pop"])].append(g)
MED = {"brasil": medianas(list(rows)), "uf": {u: medianas(gs) for u, gs in sorted(by_uf.items())},
       "porte": [medianas(by_porte[i]) for i in range(len(PORTES))]}
print(f"mediana Brasil: ISS {MED['brasil']['iss_pct']:.1%}, ICMS {MED['brasil']['icms_pct']:.1%}, "
      f"FPM {MED['brasil']['fpm_pct']:.1%}, receita própria R$ {MED['brasil']['propria_pc']:.0f}/hab.")


# --- 3. receitas.json para o painel ---------------------------------------------------------------------------------
out = {
    "vintage": f"DCA {ANO}", "ano": ANO, "anos": {str(a): n for a, n in sorted(n_ano.items())},
    "fonte": "stn_siconfi_receitas", "metodologia": DOC,
    "componentes": [{"id": k, "nome": n, "grupo": g, "descricao": d} for k, n, g, d in COMP],
    "portes": [p[2] for p in PORTES],
    "colunas": ["ano", "pop", "total"] + IDS + ["icms_bruto"],
    # geoid → [ano, população, receita corrente líquida, componentes líquidos em R$ (ordem de COMP), ICMS bruto]
    "municipios": {g: [x["ano"], round(x["pop"]), round(x["total"])] + [round(x[k]) for k in IDS] + [round(x["icms_bruto"])]
                   for g, x in sorted(rows.items())},
    "medianas": MED,
    "totais_brasil": {k: round(v) for k, v in T.items()},
}
json.dump(out, open(WEB / "receitas.json", "w"), ensure_ascii=False, separators=(",", ":"))


# --- 4. colunas e lentes --------------------------------------------------------------------------------------------
lab = f"DCA {ANO}"
na = sum(n for a, n in n_ano.items() if a != ANO)
fields, cols, lenses = [], {}, []


def add_col(key, label, fmt, unit, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": "stn_siconfi_receitas",
                   "description": desc})


NOTE = (f"Dado declarado pela prefeitura ao Tesouro (SICONFI). {na} municípios usam a DCA de {ANO - 1} por falta da de {ANO}; "
        f"{len(GEOS) - len(rows)} sem dados. Descritivo: não estima efeito da reforma tributária.")


def add_lens(id_, name, emoji, unit, fmt, ramp, desc, vals, scale="linear", domain=None, higher="neutral"):
    d = domain or pct_rank([v for v in vals if v is not None and (scale != "log" or v > 0)])
    lenses.append({"id": id_, "group": "economy", "name": name, "icon": "i-public-admin", "emoji": emoji, "unit": unit,
                   "format": fmt, "scale": scale, "higher_is": higher, "source": "stn_siconfi_receitas", "ramp": US[ramp],
                   "domain": [round(d[0], 4), round(d[1], 4)], "description": desc, "values": vals, "note": NOTE})


TOT = {g: x["total"] for g, x in rows.items()}
POPD = {g: x["pop"] for g, x in rows.items()}
ISS = {g: x["iss"] for g, x in rows.items()}
ICMS = {g: x["icms"] for g, x in rows.items()}
FPM = {g: x["fpm"] for g, x in rows.items()}
PROP = {g: sum(x[k] for k in PROPRIA) for g, x in rows.items()}
BOTH = {g: x["iss"] + x["icms"] for g, x in rows.items()}

add_col("receita_iss_pct", f"Peso do ISS na receita corrente ({lab})", "pct", None,
        f"ISS líquido de restituições ÷ receita corrente líquida da prefeitura, {lab} (SICONFI, Anexo I-C).",
        {g: round(IND[g]["iss_pct"], 4) for g in rows})
add_col("receita_icms_pct", f"Peso da cota-parte do ICMS ({lab})", "pct", None,
        f"Cota-parte do ICMS, líquida da retenção para o Fundeb, ÷ receita corrente líquida, {lab} (SICONFI).",
        {g: round(IND[g]["icms_pct"], 4) for g in rows})
add_col("receita_iss_icms_pct", f"ISS + cota-parte do ICMS na receita ({lab})", "pct", None,
        f"Soma do ISS e da cota-parte do ICMS (os dois tributos que o IBS substituirá até 2033) ÷ receita corrente líquida, {lab}.",
        {g: round(IND[g]["iss_icms_pct"], 4) for g in rows})
add_col("receita_fpm_pct", f"Peso do FPM na receita ({lab})", "pct", None,
        f"Fundo de Participação dos Municípios, líquido da retenção para o Fundeb, ÷ receita corrente líquida, {lab}.",
        {g: round(IND[g]["fpm_pct"], 4) for g in rows})
add_col("receita_propria_pc", f"Receita tributária própria por habitante ({lab})", "money", "R$ por hab.",
        f"IPTU + ISS + ITBI + IR retido na fonte + taxas, líquidos de restituições, ÷ população estimada (IBGE) do mesmo ano, {lab}.",
        {g: round(IND[g]["propria_pc"], 2) for g in rows})
add_col("receita_corrente_pc", f"Receita corrente líquida por habitante ({lab})", "money", "R$ por hab.",
        f"Receitas correntes menos deduções (Fundeb, restituições) ÷ população estimada (IBGE) do mesmo ano, {lab}.",
        {g: round(IND[g]["total_pc"], 2) for g in rows})
add_col("receita_dca_ano", "Ano da DCA usada (receitas)", "int", None,
        f"Exercício da Declaração de Contas Anuais usada nas colunas de receita: {ANO}, ou {ANO - 1} onde faltou a de {ANO}.",
        {g: x["ano"] for g, x in rows.items()})
add_col("porte_populacional", "Porte populacional", "text", None,
        "Faixa de população (estimativa IBGE do ano da DCA) usada para comparar municípios parecidos.",
        {g: PORTES[porte(x["pop"])][2] for g, x in rows.items()})

add_lens("receita_iss_pct", f"Peso do ISS na receita ({ANO})", "🧾", "da receita corrente", "pct", "income",
         f"Quanto da receita corrente da prefeitura vem do ISS ({lab}, SICONFI). O ISS será extinto em 2033 e substituído pelo IBS "
         "(EC 132/2023).", ratio_lens(ISS, TOT), domain=[0, 0.2])
add_lens("receita_icms_pct", f"Peso da cota-parte do ICMS ({ANO})", "🏷️", "da receita corrente", "pct", "income",
         f"Quanto da receita corrente da prefeitura vem da cota-parte do ICMS repassada pelo estado ({lab}, SICONFI). O ICMS será "
         "extinto em 2033; a cota-parte passa a ser do IBS estadual.", ratio_lens(ICMS, TOT), domain=[0, 0.4])
add_lens("receita_iss_icms_pct", f"ISS + ICMS na receita ({ANO})", "🔄", "da receita corrente", "pct", "income",
         f"Parcela da receita corrente que hoje vem dos dois tributos que o IBS vai substituir: ISS e cota-parte do ICMS ({lab}). "
         "Mostra a exposição atual, não o efeito da reforma.", ratio_lens(BOTH, TOT), domain=[0.05, 0.5])
add_lens("receita_propria_pc", f"Receita tributária própria por habitante ({ANO})", "🏛️", "R$ por hab.", "float", "income",
         f"IPTU, ISS, ITBI, IR retido e taxas arrecadados pela própria prefeitura, por habitante ({lab}, SICONFI).",
         ratio_lens(PROP, POPD, digits=1), scale="log", higher="good")
add_lens("receita_fpm_pct", f"Dependência do FPM ({ANO})", "🔗", "da receita corrente", "pct", "poverty",
         f"Quanto da receita corrente da prefeitura vem do Fundo de Participação dos Municípios ({lab}, SICONFI). Alto nos "
         "municípios pequenos, que arrecadam pouco por conta própria.", ratio_lens(FPM, TOT), domain=[0, 0.6], higher="bad")

ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        cdoc["fields"][j] = f
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))


def fileinfo(p, url):
    return {"file": p.name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


SRC = {"id": "stn_siconfi_receitas", "title": f"Composição da receita municipal (SICONFI, {lab}, Anexo I-C)",
       "publisher": "Secretaria do Tesouro Nacional (SICONFI)", "homepage": "https://siconfi.tesouro.gov.br/",
       "license": "Dados públicos", "vintage": f"{lab} ({na} municípios com DCA {ANO - 1})",
       "description": ("Declaração de Contas Anuais, Anexo I-C (receitas orçamentárias por natureza), de cada prefeitura pela API "
                       "de dados abertos do SICONFI: IPTU, ISS, ITBI, IR retido, taxas, cotas-partes do ICMS e do IPVA, FPM, SUS "
                       "e Fundeb, líquidos de deduções. Dado declarado pela prefeitura; os percentuais e valores por habitante "
                       f"são cálculo deste projeto (metodologia: {DOC}). Coleta: {WF}."),
       "used_for": ["Painel Receitas e reforma tributária", "Lentes de peso do ISS e do ICMS, receita própria e dependência do FPM"],
       "files": [fileinfo(f, "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca") for f in FILES]}
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] != SRC["id"]] + [SRC]
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"receitas: {len(lenses)} lentes, {len(fields)} colunas, receitas.json com {len(rows)} municípios")
