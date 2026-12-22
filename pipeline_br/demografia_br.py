"""Brasil: demografia observada e benefícios do INSS (tools/coleta_demografia.py → raw_demografia/).

Tudo aqui é descritivo: contagens oficiais e razões simples entre elas. Nada de projeção ou modelo.
  1. Estrutura etária (Censo 2022 e 2010, universo): pirâmide por sexo e grupo de 5 anos, índice de envelhecimento,
     razão de dependência, população de 5 anos ou mais.
  2. Crescimento observado: Censo 2010 → Censo 2022 (taxa geométrica anual); a estimativa de 2026 é mostrada ao lado,
     sem taxa, porque parte de uma base ajustada (ver docs/metodologia/demografia.md).
  3. Migração de data fixa (Censo 2022, amostra; Censo 2010 para comparação): imigrantes por município, matriz
     origem × destino entre UFs (saldo e taxa líquida por UF), principal UF de origem de cada município.
  4. Benefícios do INSS por município (Ministério da Previdência, dezembro de 2025 e total pago em 2025).

Saídas: colunas e lentes novas em counties.json/lenses.json, fontes em sources.json, web/data/demografia.json
(UFs, Brasil, fluxos) e web/data/demografia_piramides.json (pirâmide de cada município, carregada sob demanda).
Metodologia: docs/metodologia/demografia.md.
"""

from __future__ import annotations

import hashlib
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF  # noqa: E402

RD, RN, WEB = ROOT / "raw_demografia", ROOT / "raw_new", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
COL = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_demografia.py"
SIDRA = "https://sidra.ibge.gov.br/tabela/"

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
pop26 = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}
cell_of = {r[ci["geoid"]]: r[ci["cell"]] for r in cdoc["rows"]}
name_of = {r[ci["geoid"]]: r[ci["name"]] for r in cdoc["rows"]}
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}
SIGLA = {k: v[0] for k, v in UF.items()}
NOME2COD = {v[1]: k for k, v in UF.items()}
CAPITAL = {"11": "1100205", "12": "1200401", "13": "1302603", "14": "1400100", "15": "1501402", "16": "1600303", "17": "1721000",
           "21": "2111300", "22": "2211001", "23": "2304400", "24": "2408102", "25": "2507507", "26": "2611606", "27": "2704302",
           "28": "2800308", "29": "2927408", "31": "3106200", "32": "3205309", "33": "3304557", "35": "3550308", "41": "4106902",
           "42": "4205407", "43": "4314902", "50": "5002704", "51": "5103403", "52": "5208707", "53": "5300108"}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fileinfo(name, url):
    p = RD / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols, fields, lenses, NEW = {}, [], [], []


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "demografia", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


def r1(x, d=1):
    return None if x is None else round(x, d)


def div(a, b, scale=1.0, d=4):
    return round(a / b * scale, d) if b else None


OUT = {"vintage": "Censos 2010 e 2022 (IBGE), estimativa 2026 (IBGE), benefícios do INSS 2025 (MPS)",
       "metodologia": "docs/metodologia/demografia.md", "brasil": {}, "ufs": [], "fluxos": {}}

# =================================================================================================================
# 1. Estrutura etária
GRUPOS = ["0 a 4 anos", "5 a 9 anos", "10 a 14 anos", "15 a 19 anos", "20 a 24 anos", "25 a 29 anos", "30 a 34 anos",
          "35 a 39 anos", "40 a 44 anos", "45 a 49 anos", "50 a 54 anos", "55 a 59 anos", "60 a 64 anos", "65 a 69 anos",
          "70 a 74 anos", "75 a 79 anos", "80 a 84 anos", "85 a 89 anos", "90 a 94 anos", "95 a 99 anos", "100 anos ou mais"]
ROT = ["0–4", "5–9", "10–14", "15–19", "20–24", "25–29", "30–34", "35–39", "40–44", "45–49", "50–54", "55–59", "60–64",
       "65–69", "70–74", "75–79", "80–84", "85–89", "90–94", "95–99", "100+"]
JOVENS, ATIVOS, IDOSOS = range(0, 3), range(3, 13), range(13, 21)   # 0–14, 15–64, 65+


def le_idade(path):
    """CSV (cod, Sexo, grupo, valor) → {geoid: (homens[21], mulheres[21])}. Grupos fora da lista são ignorados."""
    if not path.exists():
        return None
    d = pd.read_csv(path, dtype={"cod": str})
    gcol = [c for c in d.columns if c not in ("cod", "Sexo", "valor")][0]
    d = d[d[gcol].isin(GRUPOS)]
    if d.empty:
        return None
    d["g"] = d[gcol].map({g: i for i, g in enumerate(GRUPOS)})
    d["valor"] = d["valor"].fillna(0).astype(int)
    out = {}
    for (cod, sexo), grp in d.groupby(["cod", "Sexo"]):
        v = out.setdefault(cod, ([0] * 21, [0] * 21))[0 if sexo == "Homens" else 1]
        for g, x in zip(grp["g"], grp["valor"]):
            v[g] += int(x)
    return out


def indicadores(h, m):
    t = [a + b for a, b in zip(h, m)]
    j, a, i = sum(t[k] for k in JOVENS), sum(t[k] for k in ATIVOS), sum(t[k] for k in IDOSOS)
    return {"pop": sum(t), "pop5": sum(t) - t[0], "jovens": j, "ativos": a, "idosos": i,
            "envelhecimento": div(i, j, 100, 1), "dependencia": div(j + i, a, 100, 1),
            "dep_jovens": div(j, a, 100, 1), "dep_idosos": div(i, a, 100, 1), "razao_sexo": div(sum(h), sum(m), 100, 1)}


def soma_pir(pirs, keys):
    h, m = [0] * 21, [0] * 21
    for k in keys:
        if k in pirs:
            for g in range(21):
                h[g] += pirs[k][0][g]
                m[g] += pirs[k][1][g]
    return h, m


P22 = le_idade(RD / "idade22_n6.csv")
P10 = le_idade(RD / "idade10_n6.csv")
if P10 is not None and abs(sum(sum(h) + sum(m) for h, m in P10.values()) - 190_755_799) > 1000:
    print("AVISO: Censo 2010 por idade não soma 190.755.799; bloco de 2010 ignorado")
    P10 = None
assert P22 is not None, "raw_demografia/idade22_n6.csv ausente"
I22 = {k: indicadores(*v) for k, v in P22.items()}
I10 = {k: indicadores(*v) for k, v in P10.items()} if P10 else {}
tot22 = sum(x["pop"] for x in I22.values())
print(f"Censo 2022 por idade: {len(I22)} municípios, {tot22:,} pessoas (oficial 203.080.756)")
assert tot22 == 203_080_756

BR22 = indicadores(*soma_pir(P22, P22))
print(f"Brasil 2022: envelhecimento {BR22['envelhecimento']} (IBGE divulgou 55,2), dependência {BR22['dependencia']}")
OUT["brasil"]["piramide"] = {"grupos": ROT, "2022": list(soma_pir(P22, P22))}
OUT["brasil"]["ind2022"] = BR22
if P10:
    BR10 = indicadores(*soma_pir(P10, P10))
    OUT["brasil"]["piramide"]["2010"] = list(soma_pir(P10, P10))
    OUT["brasil"]["ind2010"] = BR10
    print(f"Brasil 2010: envelhecimento {BR10['envelhecimento']} (IBGE: 30,7), dependência {BR10['dependencia']}")

add_col("envelhecimento_2022", "Índice de envelhecimento (2022)", "float", "idosos 65+ por 100 jovens de 0–14", "ibge_censo2022_idade",
        "Pessoas de 65 anos ou mais para cada 100 de 0 a 14 anos (Censo 2022, universo).",
        {k: v["envelhecimento"] for k, v in I22.items()})
add_col("dependencia_2022", "Razão de dependência (2022)", "float", "dependentes por 100 de 15–64", "ibge_censo2022_idade",
        "(Pessoas de 0 a 14 + 65 anos ou mais) ÷ pessoas de 15 a 64 anos × 100 (Censo 2022, universo).",
        {k: v["dependencia"] for k, v in I22.items()})
add_col("idosos_65_2022", "Pessoas de 65+ (2022)", "pct", "da população", "ibge_censo2022_idade",
        "Parcela da população com 65 anos ou mais (Censo 2022, universo).", {k: div(v["idosos"], v["pop"]) for k, v in I22.items()})
add_lens("envelhecimento_2022", "Índice de envelhecimento (2022)", "🧓", "l-age", "idosos por 100 jovens", "float", "age", "neutral",
         "ibge_censo2022_idade", "Pessoas de 65 anos ou mais para cada 100 crianças e adolescentes de 0 a 14 anos, no Censo 2022. "
         "Acima de 100, há mais idosos que jovens.",
         ratio_lens({k: v["idosos"] for k, v in I22.items()}, {k: v["jovens"] for k, v in I22.items()}, scale=100, digits=1, min_den=50))
add_lens("dependencia_2022", "Razão de dependência (2022)", "👪", "l-people", "por 100 em idade ativa", "float", "age", "neutral",
         "ibge_censo2022_idade", "Crianças (0–14) mais idosos (65+) para cada 100 pessoas de 15 a 64 anos, no Censo 2022.",
         ratio_lens({k: v["jovens"] + v["idosos"] for k, v in I22.items()}, {k: v["ativos"] for k, v in I22.items()}, scale=100, digits=1,
                    min_den=100))
if P10:
    add_col("envelhecimento_2010", "Índice de envelhecimento (2010)", "float", "idosos 65+ por 100 jovens de 0–14", "ibge_censo2010",
            "Pessoas de 65 anos ou mais para cada 100 de 0 a 14 anos (Censo 2010, universo).",
            {k: v["envelhecimento"] for k, v in I10.items()})
    add_col("dependencia_2010", "Razão de dependência (2010)", "float", "dependentes por 100 de 15–64", "ibge_censo2010",
            "(0 a 14 + 65 anos ou mais) ÷ 15 a 64 anos × 100 (Censo 2010, universo).", {k: v["dependencia"] for k, v in I10.items()})

# pirâmides de cada município (arquivo à parte, carregado só quando o painel pede)
pir = {"grupos": ROT, "ordem": "homens 2022 (21 grupos), mulheres 2022, homens 2010, mulheres 2010", "mun": {}}
for k, (h, m) in P22.items():
    row = h + m
    if P10 and k in P10:
        row += P10[k][0] + P10[k][1]
    pir["mun"][k] = row
json.dump(pir, open(WEB / "demografia_piramides.json", "w"), separators=(",", ":"))

# =================================================================================================================
# 2. Crescimento observado 2010 → 2022 → 2026
T1 = 12.0                      # 01/08/2010 → 01/08/2022 (datas de referência dos censos)
# A estimativa de 2026 NÃO entra numa taxa de crescimento: o IBGE a calcula a partir da população de 2022 ajustada pela
# cobertura do Censo (Projeções 2024), não da contagem do Censo; a diferença 2022→2026 mistura crescimento e esse ajuste.


def taxa(p1, p0, t):
    return round((p1 / p0) ** (1 / t) - 1, 5) if p0 and p1 else None


p22 = {k: v["pop"] for k, v in I22.items()}
p10 = {k: v["pop"] for k, v in I10.items()}
add_col("pop_censo2010", "População (Censo 2010)", "int", "habitantes", "ibge_censo2010", "População residente no Censo 2010 (universo).", p10)
add_col("cresc_pop_2010_2022", "Crescimento anual 2010–2022", "pct", "ao ano", "ibge_censo2022_idade",
        "Taxa geométrica anual: (pop. 2022 ÷ pop. 2010)^(1/12) − 1, com os dois censos.",
        {k: taxa(p22[k], p10.get(k), T1) for k in p22 if p10.get(k)})
if p10:
    a, b = spread({k: p22[k] for k in p22 if k in p10}), spread({k: p10[k] for k in p22 if k in p10})
    vals = [round((a[i] / b[i]) ** (1 / T1) - 1, 4) if owner[i] >= 0 and b[i] > 200 else None for i in range(grid.size)]
    add_lens("cresc_pop_2010_2022", "Crescimento da população 2010–2022", "📈", "l-density", "ao ano", "pct", "density", "neutral",
             "ibge_censo2022_idade", "Taxa geométrica anual de crescimento entre os Censos de 2010 e 2022 (população do hex nos dois censos).",
             vals, domain=[-0.015, 0.03],
             note="Municípios criados depois de 2010 ficam de fora. Taxa negativa = a população diminuiu.")
print(f"Brasil: crescimento 2010–2022 {taxa(tot22, sum(p10.values()), T1) if p10 else None} ao ano (IBGE: 0,52%)")

# =================================================================================================================
# 3. Migração de data fixa
def le(nome):
    p = RD / f"{nome}.csv"
    return pd.read_csv(p, dtype={"cod": str}) if p.exists() else None


NAO_UF = {"Total", "Brasil sem especificação", "Exterior", "Sem declaração"}


def matriz(df):
    """CSV de destino (cod UF) × lugar de residência 5 anos antes → {(origem, destino): pessoas} só entre UFs."""
    lug = [c for c in df.columns if c.startswith("Lugar")][0]
    od = {}
    for cod, lugar, v in zip(df["cod"], df[lug], df["valor"]):
        if lugar in NAO_UF or v != v or not v:
            continue
        od[(NOME2COD[lugar], str(cod))] = int(v)
    extra = {}
    for cod, lugar, v in zip(df["cod"], df[lug], df["valor"]):
        if lugar in ("Exterior", "Total"):
            extra.setdefault(str(cod), {})[lugar] = int(v) if v == v else 0
    return od, extra


ufpop5 = {}
for ano, P in (("2022", P22), ("2010", P10)):
    if not P:
        continue
    for uf in UF:
        h, m = soma_pir(P, [k for k in P if k[:2] == uf])
        ufpop5[(ano, uf)] = indicadores(h, m)

mig = {}
for ano, nome in (("2022", "mig22_uf_od"), ("2010", "mig10_uf_od")):
    df = le(nome)
    if df is None:
        continue
    od, extra = matriz(df)
    imig, emig = defaultdict(int), defaultdict(int)
    for (o, d), v in od.items():
        imig[d] += v
        emig[o] += v
    saldo = {uf: imig[uf] - emig[uf] for uf in UF}
    assert sum(saldo.values()) == 0
    mig[ano] = {"imig": imig, "emig": emig, "saldo": saldo, "exterior": {uf: extra.get(uf, {}).get("Exterior", 0) for uf in UF}}
    top = sorted(od.items(), key=lambda kv: -kv[1])[:30]
    OUT["fluxos"][ano] = [{"de": SIGLA[o], "para": SIGLA[d], "pessoas": v, "cell_de": cell_of.get(CAPITAL[o]), "cell_para": cell_of.get(CAPITAL[d])}
                          for (o, d), v in top]
    print(f"Migração {ano}: {sum(imig.values()):,} migrantes entre UFs; maior fluxo {SIGLA[top[0][0][0]]}→{SIGLA[top[0][0][1]]} {top[0][1]:,}")

# municípios: imigrantes (não moravam no município 5 anos antes) ÷ população de 5 anos ou mais
for ano, nome, I in (("2022", "mig22_imig_n6", I22), ("2010", "mig10_imig_n6", I10)):
    df = le(nome)
    if df is None or not I:
        continue
    im = {c: int(v) for c, v in zip(df["cod"], df["valor"]) if v == v}
    src = "ibge_censo2022_migracao" if ano == "2022" else "ibge_censo2010"
    add_col(f"imigrantes_{ano}", f"Chegaram nos últimos 5 anos ({ano})", "int", "pessoas de 5 anos ou mais", src,
            f"Pessoas de 5 anos ou mais que não moravam no município 5 anos antes do Censo {ano} (migração de data fixa, amostra).", im)
    add_col(f"taxa_imigracao_{ano}", f"Taxa de imigração ({ano})", "pct", "da população de 5 anos ou mais", src,
            f"Imigrantes de data fixa ÷ população de 5 anos ou mais (Censo {ano}).",
            {c: div(v, I[c]["pop5"]) for c, v in im.items() if c in I and I[c]["pop5"]})
    if ano == "2022":
        add_lens("imigracao_2022", "Recém-chegados (Censo 2022)", "🧳", "l-foreign-born", "da população de 5+ anos", "pct", "foreign_born",
                 "neutral", "ibge_censo2022_migracao",
                 "Pessoas de 5 anos ou mais que moravam em outro município (ou país) 5 anos antes do Censo 2022 ÷ população de 5 anos ou mais.",
                 ratio_lens(im, {k: v["pop5"] for k, v in I.items()}, digits=3, min_den=200),
                 note="Só mede quem chegou; o Censo 2022 ainda não publicou quantos saíram de cada município.")

# principal UF de origem dos imigrantes interestaduais de cada município (2022)
df = le("mig22_mun_origem")
if df is not None:
    lug = [c for c in df.columns if c.startswith("Lugar")][0]
    d = df[~df[lug].isin(NAO_UF)].dropna(subset=["valor"])
    inter = d.groupby("cod")["valor"].sum()
    ext = df[df[lug] == "Exterior"].set_index("cod")["valor"].fillna(0)
    best = d.sort_values("valor", ascending=False).drop_duplicates("cod").set_index("cod")
    orig = {}
    for c, row in best.iterrows():
        n = inter.get(c, 0)
        if n >= 30:   # com menos de 30 pessoas a amostra não sustenta "principal origem"
            orig[c] = f"{SIGLA[NOME2COD[row[lug]]]} ({row['valor'] / n:.0%})"
    add_col("imigrantes_outra_uf_2022", "Chegaram de outra UF (2022)", "int", "pessoas de 5 anos ou mais", "ibge_censo2022_migracao",
            "Pessoas de 5 anos ou mais que moravam em outra UF 5 anos antes do Censo 2022.", {c: int(v) for c, v in inter.items()})
    add_col("imigrantes_exterior_2022", "Chegaram do exterior (2022)", "int", "pessoas de 5 anos ou mais", "ibge_censo2022_migracao",
            "Pessoas de 5 anos ou mais que moravam fora do Brasil 5 anos antes do Censo 2022.", {c: int(v) for c, v in ext.items()})
    add_col("origem_principal_2022", "Principal UF de origem (2022)", "text", "", "ibge_censo2022_migracao",
            "UF de onde veio a maior parte dos que chegaram de outra UF nos 5 anos antes do Censo 2022, com a parcela entre eles "
            "(só para municípios com 30 ou mais imigrantes interestaduais).", orig)

# =================================================================================================================
# 4. Benefícios do INSS (2025)
INSS = {}
fx = RD / "ben_municipios_especie_2025.xlsx"
if fx.exists():
    x = pd.ExcelFile(fx)
    COLS = ["aposentadorias", "apos_idade", "apos_invalidez", "apos_tempo", "pensoes", "auxilios", "outros_prev", "previdenciarios",
            "assistenciais", "total"]

    def folha(nome, n_extra=0):
        d = x.parse(nome, header=None, skiprows=7)
        d = d[d[1].astype(str).str.fullmatch(r"\d{7}(\.0)?")]
        d.index = d[1].astype(str).str[:7]
        d = d.iloc[:, 3:13 + n_extra].apply(pd.to_numeric, errors="coerce")
        d.columns = COLS + (["pop2025"] if n_extra else [])
        return d

    qtd, val_ano, val_dez = folha("Qtd_dez2025", 1), folha("Valor_Total_2025"), folha("Valor_R$_dez25")
    brasil = x.parse("Valor_Total_2025", header=None)
    br_row = brasil[brasil[0].astype(str).str.strip().str.upper() == "BRASIL"].iloc[0]
    print(f"INSS: {len(qtd)} municípios; {qtd['total'].sum():,.0f} benefícios em dez/2025; R$ {val_ano['total'].sum() / 1e9:,.1f} bi pagos em 2025 "
          f"(linha BRASIL do arquivo: R$ {float(br_row[12]) / 1e9:,.1f} bi)")
    pib = pd.read_csv(RN / "pib_municipios_2023.csv", dtype={"cod": str}).set_index("cod")["pib"] * 1000   # R$ mil → R$
    INSS = {"qtd": qtd, "ano": val_ano, "pib": pib}
    q = {k: int(v) for k, v in qtd["total"].items() if v == v}
    va = {k: float(v) for k, v in val_ano["total"].items() if v == v}
    pp = {k: float(v) for k, v in qtd["pop2025"].items() if v == v and v > 0}
    add_col("inss_beneficios_dez2025", "Benefícios do INSS (dez/2025)", "int", "benefícios", "mps_inss_municipios",
            "Benefícios emitidos pelo INSS em dezembro de 2025 (previdenciários + assistenciais, como o BPC).", q)
    add_col("inss_aposentadorias_dez2025", "Aposentadorias do INSS (dez/2025)", "int", "benefícios", "mps_inss_municipios",
            "Aposentadorias (idade, invalidez e tempo de contribuição) emitidas em dezembro de 2025.",
            {k: int(v) for k, v in qtd["aposentadorias"].items() if v == v})
    add_col("inss_bpc_dez2025", "Benefícios assistenciais (dez/2025)", "int", "benefícios", "mps_inss_municipios",
            "Benefícios assistenciais e de legislação específica (sobretudo o BPC/LOAS) emitidos em dezembro de 2025.",
            {k: int(v) for k, v in qtd["assistenciais"].items() if v == v})
    add_col("inss_valor_2025", "Valor pago pelo INSS em 2025", "money", "R$", "mps_inss_municipios",
            "Soma do valor líquido dos benefícios emitidos de janeiro a dezembro de 2025.", va)
    add_col("inss_benef_100hab_2025", "Benefícios do INSS por 100 habitantes", "float", "por 100 hab.", "mps_inss_municipios",
            "Benefícios emitidos em dez/2025 ÷ população estimada de 2025 (a mesma do arquivo do Ministério) × 100.",
            {k: div(q[k], pp[k], 100, 1) for k in q if k in pp})
    add_col("inss_valor_hab_2025", "INSS pago por habitante (2025)", "money", "R$ por habitante", "mps_inss_municipios",
            "Valor pago em 2025 ÷ população estimada de 2025.", {k: round(va[k] / pp[k]) for k in va if k in pp})
    add_col("inss_pct_pib", "INSS pago em 2025 ÷ PIB 2023", "pct", "do PIB", "mps_inss_municipios",
            "Valor pago em 2025 (R$ correntes) ÷ PIB municipal de 2023 (R$ correntes, último publicado). Anos diferentes: compara "
            "tamanhos, não é uma participação exata.", {k: div(va[k], float(pib[k])) for k in va if k in pib.index and pib[k] > 0})
    add_lens("inss_benef_hab_2025", "Benefícios do INSS (dez/2025)", "🧾", "l-veterans", "por 100 habitantes", "float", "veterans", "neutral",
             "mps_inss_municipios", "Benefícios emitidos pelo INSS em dezembro de 2025 (aposentadorias, pensões, auxílios e BPC) por 100 habitantes.",
             ratio_lens(q, pp, scale=100, digits=1, min_den=200))
    add_lens("inss_pct_pib", "INSS em relação ao PIB", "💵", "l-income", "do PIB (2025 ÷ 2023)", "pct", "income", "neutral",
             "mps_inss_municipios", "Valor pago pelo INSS em 2025 ÷ PIB municipal de 2023 (último publicado), somando os municípios do hex.",
             [min(v, 1.0) if v is not None else None for v in ratio_lens(va, {k: float(pib[k]) for k in va if k in pib.index}, digits=3, min_den=1e6)],
             note="Anos diferentes (benefícios de 2025, PIB de 2023): a razão fica um pouco acima da que seria com o PIB de 2025. "
                  "Cortado em 100% nos raros hexes em que passa disso.")

# =================================================================================================================
# 5. Tabela das UFs e Brasil
for uf, (sig, nome) in UF.items():
    keys = [k for k in p22 if k[:2] == uf]
    i22 = ufpop5[("2022", uf)]
    i10 = ufpop5.get(("2010", uf))
    p26 = sum(pop26.get(k, 0) for k in pop26 if k[:2] == uf)
    row = {"uf": sig, "nome": nome, "cod": uf, "cell": cell_of.get(CAPITAL[uf]),
           "pop2010": i10["pop"] if i10 else None, "pop2022": i22["pop"], "pop2026": p26,
           "cresc_2010_2022": taxa(i22["pop"], i10["pop"], T1) if i10 else None,
           "envelhecimento2022": i22["envelhecimento"], "dependencia2022": i22["dependencia"],
           "envelhecimento2010": i10["envelhecimento"] if i10 else None, "dependencia2010": i10["dependencia"] if i10 else None,
           "piramide2022": list(soma_pir(P22, keys)), "piramide2010": list(soma_pir(P10, keys)) if P10 else None}
    for ano in ("2022", "2010"):
        if ano in mig and ("2022" == ano or i10):
            base = (i22 if ano == "2022" else i10)["pop5"]
            M = mig[ano]
            row[f"mig{ano}"] = {"imigrantes": M["imig"][uf], "emigrantes": M["emig"][uf], "saldo": M["saldo"][uf],
                                "taxa_liquida": round(M["saldo"][uf] / base * 1000, 1), "do_exterior": M["exterior"][uf]}
    if INSS:
        km = [k for k in INSS["qtd"].index if k[:2] == uf]
        qq, vv = float(INSS["qtd"].loc[km, "total"].sum()), float(INSS["ano"].loc[km, "total"].sum())
        pp_ = float(INSS["qtd"].loc[km, "pop2025"].sum())
        pb = float(INSS["pib"].reindex(km).sum())
        row["inss"] = {"beneficios_dez2025": int(qq), "valor_2025": round(vv), "por_100hab": round(qq / pp_ * 100, 1),
                       "valor_hab": round(vv / pp_), "pct_pib": round(vv / pb, 4)}
    OUT["ufs"].append(row)

b = OUT["brasil"]
b["pop2022"], b["pop2026"] = tot22, sum(pop26.values())
if p10:
    b["pop2010"] = sum(p10.values())
    b["cresc_2010_2022"] = taxa(tot22, b["pop2010"], T1)
if INSS:
    qq, vv, pp_ = float(INSS["qtd"]["total"].sum()), float(INSS["ano"]["total"].sum()), float(INSS["qtd"]["pop2025"].sum())
    b["inss"] = {"beneficios_dez2025": int(qq), "valor_2025": round(vv), "por_100hab": round(qq / pp_ * 100, 1), "valor_hab": round(vv / pp_),
                 "pct_pib": round(vv / float(INSS["pib"].sum()), 4)}
for ano in mig:
    b[f"migrantes_interestaduais_{ano}"] = sum(mig[ano]["imig"].values())
json.dump(OUT, open(WEB / "demografia.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("UFs com maior saldo 2022:", sorted(((r["uf"], r["mig2022"]["saldo"]) for r in OUT["ufs"]), key=lambda t: -t[1])[:4],
      "menor:", sorted(((r["uf"], r["mig2022"]["saldo"]) for r in OUT["ufs"]), key=lambda t: t[1])[:3])

# =================================================================================================================
# fontes
NEW.append({"id": "ibge_censo2022_idade", "title": "Censo Demográfico 2022: população por sexo e grupos de idade (universo)", "publisher": "IBGE",
            "homepage": SIDRA + "10089", "license": "Dados públicos (IBGE)", "vintage": "2022 (data de referência 31/07/2022)",
            "description": "Tabela 10089 do SIDRA: população residente por sexo e grupo de 5 anos de idade em cada município (soma 203.080.756).",
            "used_for": ["Pirâmides etárias", "Índice de envelhecimento e razão de dependência", "Crescimento 2010–2022"],
            "files": [fileinfo("idade22_n6.csv", "https://apisidra.ibge.gov.br/values/t/10089/n6/all/v/93/p/all/c2/4,5/c58/all")]})
NEW.append({"id": "ibge_censo2022_migracao", "title": "Censo Demográfico 2022: migração de data fixa (amostra)", "publisher": "IBGE",
            "homepage": SIDRA + "10160", "license": "Dados públicos (IBGE)", "vintage": "2022 (residência 5 anos antes da data de referência)",
            "description": "Tabelas 10160 (pessoas de 5 anos ou mais que não residiam no município 5 anos antes) e 10159 (que não residiam "
                           "na UF, por lugar de residência 5 anos antes), por município e UF.",
            "used_for": ["Taxa de imigração", "Saldo migratório das UFs", "Principal UF de origem", "Maiores fluxos"],
            "files": [fileinfo(f, SIDRA + t) for f, t in (("mig22_imig_n6.csv", "10160"), ("mig22_uf_od.csv", "10159"),
                                                          ("mig22_mun_origem.csv", "10159")) if (RD / f).exists()]})
f10 = [(f, t) for f, t in (("idade10_n6.csv", "3107"), ("mig10_imig_n6.csv", "3207"), ("mig10_uf_od.csv", "3206")) if (RD / f).exists()]
NEW.append({"id": "ibge_censo2010", "title": "Censo Demográfico 2010: idade (universo) e migração de data fixa (amostra)", "publisher": "IBGE",
            "homepage": SIDRA + "3107", "license": "Dados públicos (IBGE)", "vintage": "2010 (residência em 31/07/2005)",
            "description": "Tabelas 3107 (população por sexo e grupos de idade, Sinopse), 3207 e 3206 (migração de data fixa): a comparação com 2022.",
            "used_for": ["Comparação 2010 × 2022"], "files": [fileinfo(f, SIDRA + t) for f, t in f10]})
if INSS:
    NEW.append({"id": "mps_inss_municipios", "title": "Benefícios emitidos pelo INSS nos municípios (2025)", "publisher": "Ministério da Previdência Social (CGEET/DRGPS/SRGPS), dados do INSS",
                "homepage": "https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/dados-estatisticos-previdencia-social-e-inss",
                "license": "Dados públicos", "vintage": "dezembro de 2025 e total de 2025 (consulta de 22/05/2026)",
                "description": "Quantidade e valor dos benefícios emitidos por município, por grupo de espécie (aposentadorias, pensões, "
                               "auxílios, assistenciais). A planilha de 2026 ainda não foi publicada (o arquivo do ano sai no ano seguinte).",
                "used_for": ["Benefícios por habitante", "INSS em relação ao PIB"],
                "files": [fileinfo(f, "https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/arquivos/" + f)
                          for f in ("ben_municipios_especie_2025.xlsx", "ben_municipios_clientela_2025.xlsx")]})

# --- gravar ------------------------------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "demografia" for g in ld["groups"]):
    ld["groups"].append({"id": "demografia", "name": "População e previdência", "icon": "g-people"})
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

for s in NEW:
    s["description"] += f" Coleta: {COL}."
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes, {len(fields)} colunas de municípios, {len(NEW)} fontes")
