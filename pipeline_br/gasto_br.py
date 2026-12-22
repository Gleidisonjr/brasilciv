"""Brasil: gasto público municipal em educação e saúde, lado a lado com resultados (análise só descritiva).

Dados coletados pelo GitHub Actions (tools/coleta_gasto.py, branches coleta-gasto-*) em raw_gasto/:
- SICONFI/DCA Anexo I-E (Tesouro Nacional): despesa liquidada por função — 10 Saúde e 12 Educação — de 2025
  (2024 quando a prefeitura não entregou a DCA de 2025), e receita corrente do Anexo I-C do mesmo ano.
- Censo Escolar (INEP, microdados): matrículas da educação básica na rede municipal.
Resultados já existentes no counties.json: IDEB 2023 (more), mortalidade infantil 2025 (social), leitos (coleta).
População do mesmo ano da DCA: estimativas do IBGE (raw_more/pop_idade_ibge_2010_2025.parquet).

Só estatística descritiva: razões (R$ por habitante, por aluno, % da receita), medianas e quartis dentro de grupos
de porte populacional. Nenhum modelo, regressão ou inferência. Metodologia em docs/metodologia/gasto.md.

Saídas: lentes (grupo "gasto"), colunas no counties.json, web/data/gasto.json (painel web/js/ext/gasto/), fonte nova.
"""

from __future__ import annotations

import hashlib
import json
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.core.hexgrid import HexGrid  # noqa: E402

RG, WEB = ROOT / "raw_gasto", ROOT / "web" / "data"
if not sorted(RG.glob("dca_funcao_*.csv")):
    print("gasto: raw_gasto/dca_funcao_*.csv ausente, pulando")
    sys.exit(0)

W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]

# --- parcelas município → hex (as mesmas do econ_br) ---------------------------------------------------------------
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
GEOS = [r[ci["geoid"]] for r in cdoc["rows"]]
ROW = {r[ci["geoid"]]: r for r in cdoc["rows"]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3):
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > 0 else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fileinfo(name, url):
    p = RG / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols, fields, lenses = {}, [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "gasto", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


# =================================================================================================================
# 1. Despesa por função (DCA I-E) e receita corrente (DCA I-C)
SCF = sorted(RG.glob("dca_funcao_*.csv"))
sc = pd.concat([pd.read_csv(f, dtype={"cod": str}) for f in SCF])
sc = sc[sc.ano.notna() & sc.cod.isin(set(GEOS))].copy()
for c in sc.columns:
    if c not in ("cod", "ano"):
        sc[c] = pd.to_numeric(sc[c], errors="coerce").fillna(0.0)
sc["ano"] = sc["ano"].astype(int)
ANO = int(sc.ano.mode()[0])
ANT = sc[sc.ano != ANO].cod.tolist()  # municípios que usam a DCA do ano anterior
D = {r["cod"]: r for r in sc.to_dict("records")}

# População do mesmo ano da DCA (estimativas do IBGE)
pp = pd.read_parquet(ROOT / "raw_more" / "pop_idade_ibge_2010_2025.parquet", columns=["cod_mun", "ano", "populacao"],
                     filters=[("ano", "in", [ANO - 1, ANO])])
POP = pp.groupby(["cod_mun", "ano"]).populacao.sum().to_dict()
pop_fb = {g: ROW[g][ci["population"]] for g in GEOS}


def pop_de(g, ano):
    return POP.get((g, ano)) or pop_fb.get(g)


educ, saude, rec, popd, anod = {}, {}, {}, {}, {}
for g, r in D.items():
    anod[g] = r["ano"]
    popd[g] = pop_de(g, r["ano"])
    if r.get("f12_liq", 0) > 0:
        educ[g] = r["f12_liq"]
    if r.get("f10_liq", 0) > 0:
        saude[g] = r["f10_liq"]
    rl = r.get("rec_corr", 0) - r.get("rec_corr_ded", 0)
    if rl > 0:
        rec[g] = rl

# 2. Matrículas da rede municipal (Censo Escolar)
mat, MANO = {}, None
cp = RG / "censo_matriculas.csv"
if cp.exists():
    cm = pd.read_csv(cp, dtype={"CO_MUNICIPIO": str})
    MANO = int(cm.ano.iloc[0])
    mat = {c: float(v) for c, v in zip(cm.CO_MUNICIPIO, cm.qt_mat_bas_municipal) if c in ROW and v > 0}

# Indicadores de gasto
educ_hab = {g: educ[g] / popd[g] for g in educ if popd.get(g)}
saude_hab = {g: saude[g] / popd[g] for g in saude if popd.get(g)}
educ_aluno = {g: educ[g] / mat[g] for g in educ if mat.get(g)}
pe = {g: educ[g] / rec[g] for g in educ if g in rec}
ps = {g: saude[g] / rec[g] for g in saude if g in rec}
# razão > 100% da receita corrente indica dado inconsistente na declaração: fica de fora das lentes e do painel
INCONS = sorted({g for g, v in pe.items() if v > 1} | {g for g, v in ps.items() if v > 1})
pct_educ = {g: v for g, v in pe.items() if v <= 1}
pct_saude = {g: v for g, v in ps.items() if v <= 1}

# 3. Resultados (já no counties.json)
def colv(key):
    j = ci.get(key)
    return {} if j is None else {g: ROW[g][j] for g in GEOS if ROW[g][j] is not None}


ideb = colv("ideb_2023")
mort = colv("mortalidade_infantil_2025")
nasc = colv("nascidos_2025")
leit = colv("leitos_hosp")
leitos_mil = {g: leit[g] / pop_fb[g] * 1000 for g in leit if pop_fb.get(g)}

# 4. Grupos de porte (população do ano da DCA; estimativa 2026 onde não houver DCA)
GRUPOS = [("ate5", "Até 5 mil hab.", 0, 5000), ("5a20", "5 a 20 mil", 5000, 20000), ("20a50", "20 a 50 mil", 20000, 50000),
          ("50a100", "50 a 100 mil", 50000, 100000), ("100a500", "100 a 500 mil", 100000, 500000),
          ("500mais", "Mais de 500 mil", 500000, math.inf)]


def grupo_de(p):
    for gid, _, lo, hi in GRUPOS:
        if lo <= p < hi:
            return gid
    return None


grupo = {g: grupo_de(popd.get(g) or pop_fb[g]) for g in GEOS if (popd.get(g) or pop_fb.get(g))}
UFD = {g: ROW[g][ci["state"]] for g in GEOS}

MET = [  # chave, rótulo, unidade, formato, maior é, tipo, dados, fonte
    ("educ_hab", "Gasto em educação por habitante", "R$/hab.", "money", "neutral", "gasto", educ_hab, "stn_siconfi_funcao"),
    ("educ_aluno", "Gasto em educação por aluno da rede municipal", "R$/aluno", "money", "neutral", "gasto", educ_aluno, "stn_siconfi_funcao"),
    ("pct_educ", "Educação / receita corrente", "%", "pct", "neutral", "gasto", pct_educ, "stn_siconfi_funcao"),
    ("saude_hab", "Gasto em saúde por habitante", "R$/hab.", "money", "neutral", "gasto", saude_hab, "stn_siconfi_funcao"),
    ("pct_saude", "Saúde / receita corrente", "%", "pct", "neutral", "gasto", pct_saude, "stn_siconfi_funcao"),
    ("ideb", "IDEB 2023 (anos iniciais, rede municipal)", "nota 0–10", "float", "good", "resultado", ideb, "inep_ideb"),
    ("mort_inf", "Mortalidade infantil 2025", "por mil nascidos vivos", "float", "bad", "resultado", mort, "sim_obitos"),
    ("leitos_mil", "Leitos hospitalares por mil hab.", "leitos/mil hab.", "float", "good", "resultado", leitos_mil, "cnes_leitos"),
]


def quartis(vals):
    s = pd.Series(vals, dtype=float)
    if s.empty:
        return None
    q = s.quantile([0.25, 0.5, 0.75])
    return {"n": int(s.size), "p25": round(float(q[0.25]), 4), "p50": round(float(q[0.5]), 4), "p75": round(float(q[0.75]), 4)}


def quartil_no_grupo(d):
    """Quartil (1 = 25% menores … 4 = 25% maiores) de cada município dentro do seu grupo de porte: posição pela ordem."""
    out = {}
    by = defaultdict(list)
    for g, v in d.items():
        if grupo.get(g):
            by[grupo[g]].append((v, g))
    for _, lst in by.items():
        lst.sort()
        n = len(lst)
        menores = 0  # empates ficam no mesmo quartil: i = quantos municípios do grupo têm valor estritamente menor
        for i, (v, g) in enumerate(lst):
            if i and v > lst[i - 1][0]:
                menores = i
            out[g] = min(4, int(4 * menores / n) + 1)
    return out


QUART = {}
for m in MET:
    QUART[m[0]] = quartil_no_grupo(m[6])

resumo = {"brasil": {}, "grupo": {}, "uf": {}}
for m in MET:
    k, d = m[0], m[6]
    resumo["brasil"][k] = quartis(list(d.values()))
    for gid, *_ in GRUPOS:
        resumo["grupo"].setdefault(gid, {})[k] = quartis([v for g, v in d.items() if grupo.get(g) == gid])
    for uf in sorted(set(UFD.values())):
        resumo["uf"].setdefault(uf, {})[k] = quartis([v for g, v in d.items() if UFD[g] == uf])

# --- conferência com os totais -------------------------------------------------------------------------------------
TE, TS = sum(educ.values()), sum(saude.values())
print(f"DCA {ANO} I-E: {len(D)} municípios ({len(ANT)} com {ANO - 1}); educação R$ {TE / 1e9:.1f} bi, saúde R$ {TS / 1e9:.1f} bi; "
      f"{len(INCONS)} com % da receita > 100% (excluídos)")
print(f"matrículas rede municipal ({MANO}): {sum(mat.values()) / 1e6:.2f} mi em {len(mat)} municípios")
for m in MET:
    b = resumo["brasil"][m[0]]
    print(f"  {m[0]:11s} n={b['n']:5d}  p25={b['p25']:.3f}  mediana={b['p50']:.3f}  p75={b['p75']:.3f}")

# --- colunas e lentes ---------------------------------------------------------------------------------------------
lab = f"DCA {ANO}"
nota_ant = f"{len(ANT)} municípios usam a DCA de {ANO - 1} por falta da de {ANO}; sem dado onde a prefeitura não declarou."
add_col(f"gasto_educacao_{ANO}", f"Despesa com educação ({lab})", "money", "R$", "stn_siconfi_funcao",
        f"Despesa liquidada na função 12 – Educação, {lab} (SICONFI, Anexo I-E).", educ)
add_col(f"gasto_saude_{ANO}", f"Despesa com saúde ({lab})", "money", "R$", "stn_siconfi_funcao",
        f"Despesa liquidada na função 10 – Saúde, {lab} (SICONFI, Anexo I-E).", saude)
add_col("gasto_dca_ano", "Ano da DCA usada no gasto", "int", "ano", "stn_siconfi_funcao",
        f"Exercício da DCA usada nas colunas de gasto: {ANO}, ou {ANO - 1} quando a de {ANO} não foi entregue.", anod)
add_col("gasto_educ_hab", f"Gasto em educação por habitante ({lab})", "money", "R$ por hab.", "stn_siconfi_funcao",
        "Despesa liquidada em educação ÷ população estimada (IBGE) do mesmo ano. Cálculo do projeto.", educ_hab)
add_col("gasto_saude_hab", f"Gasto em saúde por habitante ({lab})", "money", "R$ por hab.", "stn_siconfi_funcao",
        "Despesa liquidada em saúde ÷ população estimada (IBGE) do mesmo ano. Cálculo do projeto.", saude_hab)
if mat:
    add_col(f"matriculas_municipais_{MANO}", f"Matrículas na rede municipal ({MANO})", "int", "matrículas", "inep_censo_escolar",
            f"Matrículas da educação básica em escolas municipais, Censo Escolar {MANO} (INEP).", mat)
    add_col("gasto_educ_aluno", f"Gasto em educação por aluno ({lab})", "money", "R$ por aluno", "stn_siconfi_funcao",
            f"Despesa liquidada em educação ÷ matrículas da rede municipal (Censo Escolar {MANO}). Cálculo do projeto.", educ_aluno)
add_col("gasto_pct_educ", f"Educação / receita corrente ({lab})", "pct", None, "stn_siconfi_funcao",
        "Despesa liquidada em educação ÷ receita corrente líquida de deduções. Não é o índice constitucional de 25%.", pct_educ)
add_col("gasto_pct_saude", f"Saúde / receita corrente ({lab})", "pct", None, "stn_siconfi_funcao",
        "Despesa liquidada em saúde ÷ receita corrente líquida de deduções. Não é o índice constitucional de 15%.", pct_saude)
add_col("porte_grupo", "Grupo de porte populacional", "text", None, "ibge_pop_idade",
        "Faixa de população usada para comparar municípios parecidos: até 5 mil, 5–20 mil, 20–50 mil, 50–100 mil, 100–500 mil, mais de 500 mil.",
        {g: next(l for i, l, *_ in GRUPOS if i == v) for g, v in grupo.items()})

add_lens("gasto_educ_hab", f"Gasto em educação por habitante ({ANO})", "📚", "i-education", "R$ por hab.", "money", "bachelors",
         "neutral", "stn_siconfi_funcao",
         f"Despesa liquidada das prefeituras na função Educação ({lab}, SICONFI) ÷ população estimada do IBGE. Dado oficial dividido pelo projeto.",
         ratio_lens(educ, popd, digits=0), scale="log", note=nota_ant)
add_lens("gasto_saude_hab", f"Gasto em saúde por habitante ({ANO})", "🩺", "i-health", "R$ por hab.", "money", "amenities",
         "neutral", "stn_siconfi_funcao",
         f"Despesa liquidada das prefeituras na função Saúde ({lab}, SICONFI) ÷ população estimada do IBGE. Dado oficial dividido pelo projeto.",
         ratio_lens(saude, popd, digits=0), scale="log", note=nota_ant)
if mat:
    add_lens("gasto_educ_aluno", f"Gasto em educação por aluno ({ANO})", "🎒", "i-education", "R$ por aluno", "money", "bachelors",
             "neutral", "stn_siconfi_funcao",
             f"Despesa liquidada em Educação ({lab}) ÷ matrículas da rede municipal (Censo Escolar {MANO}). Cálculo do projeto.",
             ratio_lens(educ, mat, digits=0), scale="log",
             note="Inclui gastos que não são por aluno (transporte, merenda, inativos em alguns casos); compare municípios parecidos.")
add_lens("gasto_pct_educ", f"Educação / receita corrente ({ANO})", "🏫", "i-education", "da receita corrente", "pct", "bachelors",
         "neutral", "stn_siconfi_funcao",
         f"Despesa liquidada em Educação ÷ receita corrente líquida ({lab}). Referência: a Constituição exige 25% da receita de impostos "
         "e transferências — base diferente desta.", ratio_lens({g: educ[g] for g in pct_educ}, rec, digits=3), domain=[0.1, 0.45],
         note="Não é o índice oficial de aplicação mínima (SIOPE); serve só para comparar municípios.")
add_lens("gasto_pct_saude", f"Saúde / receita corrente ({ANO})", "🏥", "i-health", "da receita corrente", "pct", "amenities",
         "neutral", "stn_siconfi_funcao",
         f"Despesa liquidada em Saúde ÷ receita corrente líquida ({lab}). Referência: a LC 141/2012 exige 15% da receita de impostos "
         "e transferências — base diferente desta.", ratio_lens({g: saude[g] for g in pct_saude}, rec, digits=3), domain=[0.1, 0.45],
         note="Não é o índice oficial de aplicação mínima (SIOPS); serve só para comparar municípios.")

# --- gasto.json (painel) ------------------------------------------------------------------------------------------
keys = [m[0] for m in MET]
rows = []
for g in GEOS:
    if g not in grupo:
        continue
    r = ROW[g]
    vals = [None if (v := m[6].get(g)) is None else round(float(v), 4) for m in MET]
    qs = [QUART[k].get(g) for k in keys]
    rows.append([g, r[ci["name"]], r[ci["state"]], grupo[g], popd.get(g) or pop_fb[g], anod.get(g)] + vals + qs)
out = {
    "vintage": f"{lab} (ou {ANO - 1}); Censo Escolar {MANO}; IDEB 2023; SIM/SINASC 2025; CNES",
    "ano_dca": ANO,
    "nota": "Análise descritiva: razões, medianas e quartis. Não mede eficiência nem causa; municípios diferem em muitas outras coisas.",
    "grupos": [{"id": i, "label": l} for i, l, *_ in GRUPOS],
    "metricas": [{"key": m[0], "label": m[1], "unit": m[2], "format": m[3], "higher_is": m[4], "tipo": m[5], "source": m[7]} for m in MET],
    "columns": ["geoid", "name", "uf", "grupo", "pop", "ano_dca"] + keys + [f"q_{k}" for k in keys],
    "rows": rows,
    "resumo": resumo,
    "inconsistentes": INCONS,
    "totais": {"educacao": round(TE), "saude": round(TS), "municipios_dca": len(D), "municipios_ano_anterior": len(ANT),
               "matriculas_municipais": round(sum(mat.values())), "ano_matriculas": MANO},
}
json.dump(out, open(WEB / "gasto.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- gravar lentes, colunas, fontes ---------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(gr["id"] == "gasto" for gr in ld["groups"]):
    ld["groups"].append({"id": "gasto", "name": "Gasto público e resultados"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_gasto.py"
NEW = [{"id": "stn_siconfi_funcao", "title": f"Despesa municipal por função (SICONFI, {lab})",
        "publisher": "Secretaria do Tesouro Nacional (SICONFI)", "homepage": "https://siconfi.tesouro.gov.br/", "license": "Dados públicos",
        "vintage": lab, "description": "Declaração de Contas Anuais (DCA) de cada prefeitura: Anexo I-E (despesa por função, coluna "
        "Despesas Liquidadas, funções 10 Saúde e 12 Educação) e Anexo I-C (receitas correntes), pela API de dados abertos do SICONFI.",
        "used_for": ["Lentes e painel de gasto em educação e saúde"],
        "files": [fileinfo(f.name, "https://apidatalake.tesouro.gov.br/ords/siconfi/tt/dca") for f in SCF]}]
if mat:
    NEW.append({"id": "inep_censo_escolar", "title": f"Censo Escolar da Educação Básica {MANO} (microdados)", "publisher": "INEP/MEC",
                "homepage": "https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar",
                "license": "Dados públicos", "vintage": str(MANO),
                "description": "Matrículas da educação básica (QT_MAT_BAS) somadas por município e dependência administrativa; usada a rede "
                "municipal (TP_DEPENDENCIA = 3). Download com verificação TLS desligada (cadeia de certificados incompleta no servidor do INEP).",
                "used_for": ["Gasto em educação por aluno"], "files": [fileinfo("censo_matriculas.csv", json.load(open(RG / "coleta_censo.json"))["url"])]})
for s in NEW:
    s["description"] += f" Coleta: {WF}."
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes, gasto.json com {len(rows)} municípios")
