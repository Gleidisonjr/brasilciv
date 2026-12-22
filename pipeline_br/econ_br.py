"""Brasil: municípios, cidades (regiões metropolitanas), estados, país, lentes, recursos e fontes.

Lê pipeline_br/_cache/world.pkl (de world_br.py) e os arquivos em raw/, e escreve em web/data/:
counties.json, cities.json, states.json, nation.json, lenses.json, resources.json, sources.json
nos contratos do usaciv (docs/DATA_CONTRACTS.md). Valores em reais correntes (R$), não em milhares.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

import xlrd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from pipeline.build.states import label_anchor  # noqa: E402
from world_br import Albers, MapProj, UF  # noqa: E402
import comum  # noqa: E402

RAW = ROOT / "raw"
WEB = ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
pj = W["proj"]
proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
owner, water = W["owner"], W["water"]
states = W["states"]
uf_abbr = [UF[c][0] for c in states]
HEX_AREA = 3 * math.sqrt(3) / 2 * grid.radius ** 2
YEAR = 2023  # [newdata] ano do PIB total (IBGE, PIB dos Municípios 2023)
VAB_YEAR = 2021  # valor adicionado por setor: em 2022 e 2023 o IBGE só divulgou o PIB total e o per capita dos municípios
RAIS_YEAR = 2025  # empregos formais: definição oficial do MTE (comum.rais_oficial_2025)
POP_YEAR = 2026  # [newdata] estimativa de população do IBGE (TCU 2026)
RN = ROOT / "raw_new"


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# --- municípios ---------------------------------------------------------------------------------------------------
mun_ids = W["mun_ids"]
mun_idx = {g: k for k, g in enumerate(mun_ids)}

vab21 = {r["cod"]: r for r in csv.DictReader(open(RAW / "pib_municipios_2021.csv", encoding="utf-8"))}
# [newdata] PIB 2023 (total), estimativa de população 2026, Censo 2022 e CEMPRE 2024, RAIS 2024 por setor
pib23 = {r["cod"]: r for r in csv.DictReader(open(RN / "pib_municipios_2023.csv", encoding="utf-8"))}
indic = {r["cod"]: r for r in csv.DictReader(open(RN / "indicadores_municipios.csv", encoding="utf-8"))}
rais_rows = list(csv.DictReader(open(RN / "rais_2024_setores.csv", encoding="utf-8")))
JOB_KEYS = [k for k in rais_rows[0] if k != "cod"]
rais24 = {r["cod"]: sum(int(r[k]) for k in JOB_KEYS) for r in rais_rows}  # só a coluna formal_jobs (inclui abandonados)
rais25 = comum.rais_oficial_2025()  # códigos de 6 dígitos
idh = {}
for r in csv.DictReader(open(RAW / "ipea_idh.csv", encoding="utf-8-sig")):
    v = num(r.get("idh"))
    if v:
        idh[r["Código"]] = v
seat = {}
for r in csv.DictReader(open(RAW / "mun.csv", encoding="utf-8")):
    seat[r["codigo_ibge"]] = (float(r["longitude"]), float(r["latitude"]), r["capital"] == "1", r["nome"])

PERFIS = {"agro": ("Agropecuário", "vab_agro"), "ind": ("Industrial", "vab_industria"), "serv": ("Serviços", "vab_servicos"),
          "adm": ("Setor público", "vab_adm_publica")}
nat_vab = {k: sum(num(r[c]) or 0 for r in vab21.values()) for k, (_, c) in PERFIS.items()}


def perfil_de(r):
    """Setor em que o município é mais especializado: maior (participação no VAB dele ÷ participação no VAB do Brasil)."""
    v = {k: num(r[c]) or 0.0 for k, (_, c) in PERFIS.items()}
    t, tn = sum(v.values()), sum(nat_vab.values())
    return PERFIS[max(v, key=lambda k: v[k] / t / (nat_vab[k] / tn))][0] if t > 0 else None


# População do PIB per capita: o IBGE divide o PIB de 2023 pela população do Censo 2022 (nos limites municipais da época).
# Aqui ela é recuperada como PIB ÷ PIB per capita publicado; somada, dá 203.080.756 (o Censo 2022) e o PIB per capita do
# Brasil fica em R$ 53.886,67, o valor oficial. É o denominador de hexes, cidades, UFs e Brasil.
M = {}  # cod → dict
for cod in sorted(set(pib23) | set(indic)):
    if cod not in seat:
        continue
    lon, lat, cap, nome = seat[cod]
    x, y = proj(lon, lat)
    p23, v21 = pib23.get(cod), vab21.get(cod, {})
    # Boa Esperança do Norte (MT, 5101837), instalado em 2025: tem população estimada e empregos, mas nem PIB 2023 nem
    # Censo 2022 próprios (estão em Sorriso e Nova Ubiratã). "sem_pib" deixa o PIB vazio na tabela em vez de zero.
    pib_ = num(p23["pib"]) * 1000 if p23 else 0.0
    pc = num(p23["pib_per_capita_ibge"]) if p23 else None
    M[cod] = {
        "cod": cod, "name": nome, "uf": UF[cod[:2]][0], "x": float(x), "y": float(y), "state_capital": cap,
        # população = estimativa 2026; PIB = 2023; valor adicionado por setor = 2021
        "pop": num(indic.get(cod, {}).get("populacao_estimada")) or num((p23 or {}).get("populacao")) or 0.0,
        "pib": pib_, "sem_pib": p23 is None, "pib_pc_ibge": pc, "pop_pc": pib_ / pc if pc else 0.0,
        "jobs": rais25.get(cod[:6], {}), "jobs24": rais24.get(cod), "ind_": indic.get(cod, {}),
        **{k: (num(v21.get(c)) or 0.0) * 1000 for k, c in (("agro", "vab_agro"), ("ind", "vab_industria"), ("serv", "vab_servicos"),
                                                          ("adm", "vab_adm_publica"), ("imp", "impostos"))},
        "idh": idh.get(cod), "perfil": perfil_de(v21) if v21 else None,
    }
print(len(M), "municípios com dados;", sum(1 for c in M if c not in mun_idx), "sem polígono (vão pela sede)")


def land_cell_near(x, y, want_state=None, max_ring=3):
    c = grid.cell_at(x, y)
    if c >= 0 and owner[c] >= 0 and (want_state is None or owner[c] == want_state):
        return c
    best, bd = -1, 1e18
    for cc in range(grid.size):
        if owner[cc] < 0 or (want_state is not None and owner[cc] != want_state):
            continue
        cx, cy = grid.center(*grid.col_row(cc))
        d = (cx - x) ** 2 + (cy - y) ** 2
        if d < bd:
            best, bd = cc, d
    return best


# participação de cada município em cada hex (pela treliça de 4 km)
share = defaultdict(list)  # cod → [(cell, frac)]
tot = Counter()
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
for cod, m in M.items():
    if not share.get(cod):
        st = states.index(cod[:2]) if cod[:2] in states else None
        share[cod] = [(land_cell_near(m["x"], m["y"], st), 1.0)]
    m["cell"] = land_cell_near(m["x"], m["y"], states.index(cod[:2]))
mun_area = {g: a for g, a in zip(mun_ids, W["mun_area"])}

# --- agregados por hex --------------------------------------------------------------------------------------------
KEYS = ("pop", "pop_pc", "pib", "agro", "ind", "serv", "adm")
cellv = {k: [0.0] * grid.size for k in KEYS}
cell_area = [0.0] * grid.size
cell_idh = [0.0] * grid.size
cell_idh_w = [0.0] * grid.size
cell_perfil = [Counter() for _ in range(grid.size)]
# [newdata] somas por hex dos indicadores do Censo 2022, CEMPRE 2024 e RAIS 2024
XK = ["ocupados_14_mais", "desocupados_14_mais", "forca_de_trabalho_14_mais", "ocupados_com_rendimento", "superior_completo",
      "pessoas_18_mais", "internet_domicilio", "moradores_10_mais", "esgoto_rede", "agua_rede_geral", "domicilios_total",
      "alfabetizados_15_mais", "pessoas_15_mais", "pessoal_ocupado_empresas", "assalariados_empresas", "populacao_censo_2022"]
cellx = {k: [0.0] * grid.size for k in XK + ["massa_rend", "massa_sal"]}
def xval(m, k):
    return num(m["ind_"].get(k)) or 0.0
for cod, m in M.items():
    for cell, f in share[cod]:
        if cell < 0:
            continue
        for k in KEYS:
            cellv[k][cell] += m[k] * f
        cell_area[cell] += mun_area.get(cod, 0) * f
        if m["idh"]:
            cell_idh[cell] += m["idh"] * m["pop"] * f
            cell_idh_w[cell] += m["pop"] * f
        if m["perfil"]:
            cell_perfil[cell][m["perfil"]] += m["pib"] * f
        for k in XK:  # [newdata]
            cellx[k][cell] += xval(m, k) * f
        cellx["massa_rend"][cell] += xval(m, "rendimento_medio_trabalho") * xval(m, "ocupados_com_rendimento") * f
        cellx["massa_sal"][cell] += xval(m, "salario_medio_empresas") * xval(m, "assalariados_empresas") * f


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    if not v:
        return [0, 1]
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]]


def r3(v, d=3):
    return None if v is None else round(v, d)


US = {l["id"]: l for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}
lenses = []


def add_lens(id_, group, name, icon, emoji, unit, fmt, scale, ramp_of, higher, source, desc, values, note=None,
             domain=None, categories=None):
    vals = [None if owner[i] < 0 else values[i] for i in range(grid.size)]
    L = {"id": id_, "group": group, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt,
         "scale": scale, "higher_is": higher, "source": source, "description": desc, "values": vals}
    if categories:
        L["categories"] = categories
        L["ramp"] = [c["color"] for c in categories]
        L["domain"] = [0, len(categories) - 1]
    else:
        L["ramp"] = US[ramp_of]["ramp"] if ramp_of in US else ramp_of
        d = domain or pct_rank([v for v in vals if v is not None and (v > 0 or scale != "log")])
        if scale == "log":
            d = [max(d[0], 1e-3), d[1]]
        L["domain"] = [r3(d[0], 4), r3(d[1], 4)]
    if note:
        L["note"] = note
    lenses.append(L)


dens = [cellv["pop"][i] / cell_area[i] if cell_area[i] > 0 else None for i in range(grid.size)]
add_lens("density", "people", "População", "l-people", "👥", "hab. / km²", "int", "log", "density", "neutral", "ibge_pib",
         "Habitantes por km². A população de cada município (estimativa IBGE de 2026) é espalhada pelos hexes na proporção da área do município que cada hex cobre. As cores vão do 2º ao 98º percentil dos hexes.",
         [None if d is None else round(d, 1) for d in dens])
pibpc = [cellv["pib"][i] / cellv["pop_pc"][i] if cellv["pop_pc"][i] > 50 else None for i in range(grid.size)]
add_lens("income", "prosperity", "PIB per capita", "l-income", "💵", "R$ por habitante (2023)", "usd", "log", "income", "good", "ibge_pib",
         "PIB municipal de 2023 dividido pela população que o IBGE usa no cálculo oficial (Censo 2022), em reais de 2023, sem correção pela inflação. Num hex com vários municípios, soma os PIBs e divide pela soma das populações. Brasil: R$ 53.887. Cidades com refinarias, mineração ou grandes usinas aparecem muito acima da renda real dos moradores.",
         [None if v is None else round(v) for v in pibpc],
         note="PIB por habitante não é renda: mede onde a produção acontece, não o bolso de quem mora ali.")
idhv = [cell_idh[i] / cell_idh_w[i] if cell_idh_w[i] > 0 else None for i in range(grid.size)]
add_lens("idhm", "prosperity", "IDHM", "l-bachelors", "🎓", "índice (0 a 1)", "float", "linear", "bachelors", "good", "ipea_idhm",
         "Índice de Desenvolvimento Humano Municipal (Atlas do Desenvolvimento Humano, Censo 2010): média dos municípios do hex ponderada pela população.",
         [r3(v) for v in idhv], note="Dados do Censo 2010; o novo IDHM com o Censo 2022 ainda não está aqui.")
vab = [cellv["agro"][i] + cellv["ind"][i] + cellv["serv"][i] + cellv["adm"][i] for i in range(grid.size)]
for key, lid, name, emoji, icon, ramp in (("agro", "agro_share", "Peso do agro", "🌾", "l-farmland", "farmland"),
                                          ("ind", "industry_share", "Peso da indústria", "⚙️", "i-manufacturing", "commute"),
                                          ("serv", "services_share", "Peso dos serviços", "🏪", "i-retail", "broadband"),
                                          ("adm", "government_share", "Peso do setor público", "🏛️", "i-public_admin", "homeownership")):
    add_lens(lid, "economy", name, icon, emoji, "do valor adicionado", "pct", "linear", ramp, "neutral", "ibge_pib",
             f"Participação de {name.split(' do ')[-1].split(' da ')[-1].split(' dos ')[-1]} no valor adicionado bruto dos municípios do hex (IBGE, PIB dos Municípios {VAB_YEAR}, o último ano que o IBGE divulgou por setor).",
             # VAB industrial negativo (ex.: Cachoeira Dourada-GO, hidrelétrica) pode empurrar a razão para fora de 0..1
             [r3(min(1.0, max(0.0, cellv[key][i] / vab[i])), 4) if vab[i] > 0 else None for i in range(grid.size)])
PERF = [("Agropecuário", "agro", "#7fbf3f"), ("Industrial", "industrial", "#d9823b"),  # [newdata] perfis 2023 (ver newdata_br.py)
        ("Serviços", "services", "#4fa3e0"), ("Setor público", "public", "#b07ce0")]
pidx = {p[0]: k for k, p in enumerate(PERF)}
add_lens("perfil", "economy", "Perfil econômico", "g-prosperity", "🧭", "categoria", "category", "linear", None, "neutral", "ibge_pib",
         "Perfil do município de maior PIB no hex: o setor em que ele é mais especializado (participação no valor adicionado ÷ participação no Brasil), com o valor adicionado de 2021.",
         [pidx[c.most_common(1)[0][0]] if c else None for c in cell_perfil],
         categories=[{"id": i, "name": n, "color": c} for n, i, c in PERF])
# [newdata] lentes do Censo 2022, CEMPRE 2024 e RAIS 2024 -------------------------------------------------
def ratio_lens(a, b, mult=1.0, minb=1.0):
    return [r3(mult * cellx[a][i] / cellx[b][i], 4) if cellx[b][i] >= minb else None for i in range(grid.size)]
add_lens("unemployment", "prosperity", "Desocupação", "unemployment", "😐", "da força de trabalho", "pct", "linear", "poverty", "bad", "ibge_censo2022",
         "Pessoas de 14 anos ou mais desocupadas ÷ força de trabalho, no Censo 2022 (somadas pelos municípios do hex).",
         ratio_lens("desocupados_14_mais", "forca_de_trabalho_14_mais", minb=50))
add_lens("work_income", "prosperity", "Rendimento do trabalho", "l-income", "💼", "R$ por mês", "usd", "log", "home", "good", "ibge_censo2022",
         "Rendimento nominal médio mensal de todos os trabalhos das pessoas ocupadas com rendimento, Censo 2022 (média ponderada pelos ocupados).",
         [round(cellx["massa_rend"][i] / cellx["ocupados_com_rendimento"][i]) if cellx["ocupados_com_rendimento"][i] >= 20 else None for i in range(grid.size)],
         note="Média de 2022, em reais da época; não é mediana.")
add_lens("bachelors", "knowledge", "Ensino superior", "l-bachelors", "🎓", "dos adultos 18+", "pct", "linear", "bachelors", "good", "ibge_censo2022",
         "Pessoas de 18 anos ou mais com ensino superior completo ÷ pessoas de 18 anos ou mais, Censo 2022.",
         ratio_lens("superior_completo", "pessoas_18_mais", minb=50))
add_lens("broadband", "knowledge", "Internet em casa", "l-broadband", "📶", "dos moradores 10+", "pct", "linear", "broadband", "good", "ibge_censo2022",
         "Moradores de 10 anos ou mais em domicílios com acesso à internet ÷ moradores de 10 anos ou mais, Censo 2022.",
         ratio_lens("internet_domicilio", "moradores_10_mais", minb=50))
add_lens("sewer", "life", "Esgoto por rede", "l-home", "🚰", "dos domicílios", "pct", "linear", "uninsured", "good", "ibge_censo2022",
         "Domicílios ocupados ligados à rede geral de esgoto ÷ domicílios ocupados, Censo 2022.",
         ratio_lens("esgoto_rede", "domicilios_total", minb=20))
KG = [("Tropical (A)", "tropical", "#2f9e5b"), ("Árido e semiárido (B)", "arid", "#d9a441"), ("Temperado (C)", "temperate", "#7aa6d6")]
add_lens("climate", "land", "Clima (Köppen)", "g-land", "🌦️", "grupo climático", "category", "linear", None, "neutral", "koppen",
         "Grupo climático de Köppen-Geiger mais comum entre os pontos do hex (Beck et al. 2018, 1 km).",
         [(c - 1) if c and 1 <= c <= 3 else None for c in W["cell_climate"]],
         categories=[{"id": i, "name": n, "color": c} for n, i, c in KG])
pctw = W["pct"]
for lid, name, keys, emoji in (("forest", "Floresta", ("forest",), "🌲"), ("farmland", "Agropecuária (terra)", ("crop", "pasture"), "🚜"),
                               ("developed", "Área urbana", ("developed",), "🏙️")):
    add_lens(lid, "land", name, f"l-{lid}", emoji, "da área do hex", "pct", "linear", lid, "neutral", "modis_igbp",
             f"Parcela dos pontos do hex classificados como {name.lower()} no MODIS MCD12C1 (IGBP, 2019).",
             [r3(sum(pctw[k][i] for k in keys) / 100, 2) for i in range(grid.size)])
json.dump({"vintage": "IBGE PIB dos Municípios 2023 · Censo 2022 · RAIS 2025", "groups": [  # [newdata]
    {"id": "people", "name": "Pessoas"}, {"id": "prosperity", "name": "Prosperidade"}, {"id": "knowledge", "name": "Conhecimento"},
    {"id": "life", "name": "Vida diária"},
    {"id": "economy", "name": "Economia"}, {"id": "land", "name": "Terra"}],
    # lentes eliminadas por repetirem outra → a que ficou (links antigos #lens=… continuam abrindo)
    "aliases": {"pibpc_2023": "income", "formal_jobs": "empregos_hab_2025"}, "lenses": lenses},
    open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(lenses), "lentes")

# --- cidades: regiões metropolitanas, RIDEs e aglomerações urbanas; municípios grandes fora delas ---------------
groups = {}
book = xlrd.open_workbook(RAW / "Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls")
for sh, code_col, name_col in ((0, 6, 7), (1, 6, 7)):
    s = book.sheet_by_index(sh)
    for r in range(1, s.nrows):
        row = s.row_values(r)
        gid, gname, cod = str(row[code_col]), str(row[name_col]), str(row[12])[:7]
        if cod not in M:
            continue
        key = ("RM" if sh == 0 else "AU") + gid
        g = groups.setdefault(key, {"name": gname, "members": set()})
        g["members"].add(cod)
# [rm2025] composição atualizada para 2025 (IBGE, 29/07/2026): aplica a diferença em relação a 2021
for line in open(RAW / "rm_2025_diff.txt", encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    f = line.rstrip("\n").split("|")
    if f[0] == "DEL":
        groups.pop(f[1], None)
    elif f[0] == "NEW":
        groups[f[1]] = {"name": f[2].strip(), "members": {c for c in f[3].split(",") if c in M}}
    elif f[0] == "CHG" and f[1] in groups:
        g = groups[f[1]]
        g["name"] = f[2].strip()
        g["members"] |= {c for c in f[3][1:].split(",") if c in M}
        g["members"] -= set(f[4][1:].split(","))
grouped = {}
cities_src = []
for key, g in sorted(groups.items(), key=lambda kv: -sum(M[c]["pop"] for c in kv[1]["members"])):
    mem = [c for c in g["members"] if c not in grouped]
    if not mem:
        continue
    popt = sum(M[c]["pop"] for c in mem)
    caps = [c for c in mem if M[c]["state_capital"]]
    princ = max(caps or mem, key=lambda c: M[c]["pop"])
    if popt < 150000:
        continue
    for c in mem:
        grouped[c] = key
    cities_src.append({"id": key, "members": mem, "principal": princ, "full": g["name"], "metro": True})
for cod, m in M.items():
    if cod in grouped:
        continue
    if m["pop"] >= 80000 or m["state_capital"]:
        cities_src.append({"id": cod, "members": [cod], "principal": cod, "full": f"{m['name']} ({m['uf']})", "metro": False})
print(len(cities_src), "cidades;", sum(c["metro"] for c in cities_src), "regiões metropolitanas e aglomerações")


def economy(members):
    pop, pop_pc = sum(M[c]["pop"] for c in members), sum(M[c]["pop_pc"] for c in members)
    s = {k: sum(M[c][k] for c in members) for k in ("pib", "agro", "ind", "serv", "adm", "imp")}
    idw = [(M[c]["idh"], M[c]["pop"]) for c in members if M[c]["idh"]]
    # empregos formais (RAIS 2025, oficial) por setor; ocupados e desocupação (Censo 2022); rendimento (Censo 2022)
    jobs = {k: sum(M[c]["jobs"].get(k, 0) for c in members) for k in JOB_KEYS}
    X = lambda k: sum(num(M[c]["ind_"].get(k)) or 0.0 for c in members)
    forca, deso, ocr = X("forca_de_trabalho_14_mais"), X("desocupados_14_mais"), X("ocupados_com_rendimento")
    massa = sum((num(M[c]["ind_"].get("rendimento_medio_trabalho")) or 0) * (num(M[c]["ind_"].get("ocupados_com_rendimento")) or 0) for c in members)
    sup, p18 = X("superior_completo"), X("pessoas_18_mais")
    return {
        "population": pop, "employed": round(X("ocupados_14_mais")) or None,
        "yields": {"food": jobs["agriculture"], "production": jobs["manufacturing"] + jobs["construction"] + jobs["mining"],
                   "gold": round(s["pib"]), "science": jobs["professional"] + jobs["information"], "culture": jobs["arts"]},
        "jobs": jobs, "formal_jobs": sum(jobs.values()), "jobs_year": RAIS_YEAR,
        "median_income": None, "median_rent": None, "home_value": None,
        # Censo 2022, a única fonte por município. No Brasil (nation.json) "unemployment" é a PNAD Contínua, mais recente;
        # para comparar um lugar com o Brasil use sempre unemployment_censo2022, que existe nos três arquivos.
        "unemployment": round(deso / forca, 4) if forca else None, "unemployment_year": 2022,
        "unemployment_label": "Desocupação (Censo 2022)", "unemployment_censo2022": round(deso / forca, 4) if forca else None,
        "work_income": round(massa / ocr) if ocr else None, "bachelors": round(sup / p18, 4) if p18 else None,
        "rent_burden": None, "gdp": round(s["pib"]), "gdp_year": YEAR,
        "gdp_per_capita": round(s["pib"] / pop_pc, 2) if pop_pc else None, "gdp_per_capita_year": YEAR,
        "gdp_by_industry": {"agriculture": round(s["agro"]), "industry": round(s["ind"]), "services": round(s["serv"]),
                            "government": round(s["adm"]), "taxes": round(s["imp"])},
        "gdp_by_industry_year": VAB_YEAR, "population_year": POP_YEAR,
        "gdp_undisclosed": None, "gdp_estimated": None, "growth": None, "growth_years": None,
        "idhm": round(sum(a * b for a, b in idw) / sum(b for _, b in idw), 3) if idw else None,
    }


# hex de cada cidade e pegada (hexes onde a maioria dos pontos da treliça cai em municípios membros)
cell_maj = {}
for cell, cnt in W["cell_mun_pts"].items():
    if cnt:
        tot_c = sum(cnt.values())
        cell_maj[cell] = (cnt, tot_c)
used_cells = set()
cities = []
for cs in sorted(cities_src, key=lambda c: -sum(M[x]["pop"] for x in c["members"])):
    p = M[cs["principal"]]
    memset = {mun_idx[c] for c in cs["members"] if c in mun_idx}
    foot = []
    for cell, (cnt, tc) in cell_maj.items():
        if sum(n for m, n in cnt.items() if m in memset) * 2 >= tc:
            foot.append(cell)
    cell = p["cell"]
    if cell in used_cells:
        cand = sorted((c for c in foot + [n for n in grid.neighbours(cell)] if owner[c] >= 0 and c not in used_cells),
                      key=lambda c: math.dist(grid.center(*grid.col_row(c)), (p["x"], p["y"])))
        if cand:
            cell = cand[0]
    used_cells.add(cell)
    foot = sorted(set(foot) | {cell})
    ufs = sorted({M[c]["uf"] for c in cs["members"]})
    e = economy(cs["members"])
    cities.append({
        "id": cs["id"], "name": p["name"], "full": cs["full"], "states": ufs, "metro": cs["metro"],
        "capital": cs["principal"] == "5300108" or "5300108" in cs["members"],
        "state_capital": any(M[c]["state_capital"] for c in cs["members"]),
        "x": round(p["x"], 1), "y": round(p["y"], 1), "cell": cell, **e,
        "counties": sorted(c for c in cs["members"] if c in mun_idx), "pop_series": None, "footprint": foot,
        "municipalities": len(cs["members"]),
    })
cities.sort(key=lambda c: -c["population"])
RK = ["population", "gdp", "gdp_per_capita", "growth", "food", "production", "gold", "science", "culture"]


def val(c, k):
    if k == "gdp_per_capita":
        return c["gdp_per_capita"]
    if k in ("population", "gdp", "growth"):
        return c[k]
    return c["yields"].get(k)


for k in RK:
    vs = sorted((c for c in cities if val(c, k) is not None), key=lambda c: (-val(c, k), -c["population"]))
    for r, c in enumerate(vs, 1):
        c.setdefault("ranks", {})[k] = r
    for c in cities:
        c.setdefault("ranks", {}).setdefault(k, None)
for c in cities:
    peers = sorted((o for o in cities if o is not c), key=lambda o: abs(math.log(o["population"] / c["population"])))
    c["peers"] = [o["id"] for o in peers[:5]]
json.dump(cities, open(WEB / "cities.json", "w"), ensure_ascii=False, separators=(",", ":"))
city_of_mun = {}
for c in cities:
    for g in c["counties"]:
        city_of_mun.setdefault(g, c["id"])

# --- recursos: usinas (ANEEL SIGA) ---------------------------------------------------------
RT = [
    ("hydro", "Hidrelétrica", "energy", "💧", "r-hydro", "#4fa3e0", 300, "site", "Usinas hidrelétricas de 300 MW ou mais."),
    ("nuclear", "Usina nuclear", "energy", "☢️", "r-nuclear", "#e8d44d", 0, "site", "Todas as usinas nucleares (Angra 1 e 2)."),
    ("gas_plant", "Termelétrica a gás", "energy", "🔥", "r-gas-plant", "#e38b4f", 300, "site", "Termelétricas a gás natural de 300 MW ou mais."),
    ("coal_plant", "Termelétrica a carvão", "energy", "🏭", "r-coal-plant", "#6b6b6b", 200, "site", "Termelétricas a carvão de 200 MW ou mais."),
    ("oil_plant", "Termelétrica a óleo", "energy", "🛢️", "r-oil", "#8a6d4a", 200, "site", "Termelétricas a óleo combustível ou diesel de 200 MW ou mais."),
    ("biomass", "Biomassa", "energy", "🌿", "l-farmland", "#8fbf4f", 200, "hex", "Usinas de biomassa (quase todas de bagaço de cana) somadas por hex, com 200 MW ou mais no hex."),
    ("wind", "Parque eólico", "energy", "🌬️", "r-wind", "#bfe3f2", 150, "hex", "Parques eólicos somados por hex, com 150 MW ou mais no hex."),
    ("solar", "Usina solar", "energy", "☀️", "r-solar", "#f2c94c", 30, "hex", "Usinas solares somadas por hex, com 30 MW ou mais no hex."),
]
# [aneel] Usinas em operação do SIGA/ANEEL (21/12/2026), já filtradas e somadas no navegador do usuário: usinas
# grandes como pontos (S) e eólicas, solares e biomassa somadas em células de ~0,45° (C). Ver raw/aneel_siga.txt.
SIGA = RAW / "aneel_siga.txt"  # gerado por sources.reduce_siga()
CT = {"w": "wind", "s": "solar", "b": "biomass"}
items = []
hexsum = defaultdict(lambda: [0.0, 0, None, 0.0])
rinfo = {t[0]: t for t in RT}
for line in open(SIGA, encoding="utf-8"):
    if line.startswith("#") or not line.strip():
        continue
    f = line.rstrip("\n").split("|")
    if f[0] == "S":
        _, t, name, mw, lat, lon, yr, muni = f
        mw, lat, lon = float(mw), float(lat), float(lon)
        x, y = proj(lon, lat)
        cell = land_cell_near(float(x), float(y))
        if mw < rinfo[t][6]:
            continue
        items.append({"type": t, "name": name, "x": round(float(x), 1), "y": round(float(y), 1), "cell": cell,
                      "value": round(mw), "detail": " · ".join(p for p in (f"desde {yr}" if yr else "", muni) if p),
                      "state": uf_abbr[owner[cell]], "cbsa": city_of_mun.get(mun_ids[W["county"][cell]]) if W["county"][cell] >= 0 else None})
    else:
        _, k, mw, lat, lon, n, big = f
        t, mw, n = CT[k], float(mw), int(n)
        x, y = proj(float(lon), float(lat))
        cell = land_cell_near(float(x), float(y))
        h = hexsum[(t, cell)]
        h[0] += mw
        h[1] += n
        if h[2] is None or mw > h[3]:
            h[2], h[3] = big, mw
for (t, cell), (mw, n, big, _) in hexsum.items():
    if mw < rinfo[t][6]:
        continue
    cx, cy = grid.center(*grid.col_row(cell))
    items.append({"type": t, "name": big if n == 1 else f"{big} e mais {n - 1}", "x": round(cx, 1), "y": round(cy, 1), "cell": cell,
                  "value": round(mw), "detail": f"{n} usina{'s' if n > 1 else ''} no hex", "state": uf_abbr[owner[cell]],
                  "cbsa": city_of_mun.get(mun_ids[W["county"][cell]]) if W["county"][cell] >= 0 else None})
order = {t[0]: k for k, t in enumerate(RT)}
items.sort(key=lambda it: (order[it["type"]], -it["value"]))
types = [{"id": t[0], "name": t[1], "category": t[2], "emoji": t[3], "icon": t[4], "color": t[5], "unit": "MW",
          "description": t[8], "source": "aneel_siga"} for t in RT]
summ_n = {t[0]: {"count": 0, "value": 0, "unit": "MW"} for t in RT}
summ_s = defaultdict(dict)
for it in items:
    summ_n[it["type"]]["count"] += 1
    summ_n[it["type"]]["value"] += it["value"]
    s = summ_s[it["state"]].setdefault(it["type"], {"count": 0, "value": 0, "unit": "MW"})
    s["count"] += 1
    s["value"] += it["value"]
resources = {"types": types, "items": items, "summary": {
    "note": "Somas só das usinas mapeadas (cada tipo tem seu limite mínimo): não é a capacidade total instalada.",
    "national": summ_n, "states": summ_s}}
json.dump(resources, open(WEB / "resources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(items), "recursos")

# --- estados e país ---------------------------------------------------------------------------------------------
st_rows = []
for k, code in enumerate(states):
    mem = [c for c in M if c[:2] == code]
    e = economy(mem)
    cells_k = [i for i in range(grid.size) if owner[i] == k and W["cover"][i] > 0]
    land = {key: round(sum(pctw[key][i] for i in cells_k) / len(cells_k) / 100, 3) for key in pctw} if cells_k else None
    by = {t[0]: 0 for t in RT}
    sites = {t[0]: 0 for t in RT}
    for it in items:
        if it["state"] == UF[code][0]:
            by[it["type"]] += it["value"]
            sites[it["type"]] += 1
    st_rows.append({"fips": code, "abbr": UF[code][0], "name": UF[code][1], **e,
                    "label": label_anchor(grid, owner, k, UF[code][1]), "land": land,
                    "energy": {"unit": "MW", "total": sum(by.values()), "by_type": by, "sites": sites,
                               "note": "Só as usinas mapeadas como recursos, cada uma acima do limite do seu tipo: não é a capacidade total do estado."}})
for yk in ("food", "production", "gold", "science", "culture"):
    for r, s in enumerate(sorted(st_rows, key=lambda s: -s["yields"][yk]), 1):
        s.setdefault("ranks", {})[yk] = r
json.dump(st_rows, open(WEB / "states.json", "w"), ensure_ascii=False, separators=(",", ":"))
nat = economy(list(M))
DESOC = comum.desocupacao_brasil()
nat.update(unemployment=DESOC["taxa"], unemployment_year=DESOC["ano"], unemployment_period=DESOC["periodo"],
           unemployment_label=f"Desocupação (PNAD Contínua, {DESOC['periodo']})",
           unemployment_source="IBGE, PNAD Contínua, trimestre móvel (SIDRA 6381)",
           idhm_note="Média dos municípios ponderada pela população; o IDHM oficial do Brasil em 2010 é 0,727.")
YIELDS = [  # gold = PIB; os outros quatro contam empregos formais por setor (RAIS 2025, oficial)
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Agropecuária", "measure": "empregos formais", "color": "#7fbf3f", "unit": "workers", "industries": ["agriculture"],
     "description": "Empregos com carteira ou estatutários na agropecuária, produção florestal e pesca em 31/12/2025, contados onde fica o empregador (RAIS 2025, seção A da CNAE). A maior parte do trabalho no campo é informal e fica de fora."},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Indústria e construção", "measure": "empregos formais", "color": "#d9823b", "unit": "workers", "industries": ["manufacturing", "construction", "mining"],
     "description": "Empregos formais na indústria de transformação, na construção e na mineração e petróleo em 31/12/2025 (RAIS 2025, seções C, F e B da CNAE)."},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "PIB", "measure": "reais de 2023", "color": "#f2c94c", "unit": "usd", "industries": [],
     "description": "Produto Interno Bruto de 2023 em reais correntes, somado pelos municípios (IBGE, PIB dos Municípios 2023). Numa região metropolitana, é a soma dos municípios membros."},
    {"key": "science", "icon": "y-science", "emoji": "🔬", "label": "Ciência e tecnologia", "measure": "empregos formais", "color": "#4fa3e0", "unit": "workers", "industries": ["professional", "information"],
     "description": "Empregos formais em serviços profissionais, científicos e técnicos e em informação e comunicação em 31/12/2025 (RAIS 2025, seções M e J da CNAE)."},
    {"key": "culture", "icon": "y-culture", "emoji": "🎭", "label": "Cultura", "measure": "empregos formais", "color": "#b07ce0", "unit": "workers", "industries": ["arts"],
     "description": "Empregos formais em artes, cultura, esporte e recreação em 31/12/2025 (RAIS 2025, seção R da CNAE)."},
]
INDUSTRIES = {"agriculture": "Agropecuária, florestal e pesca", "mining": "Indústrias extrativas", "manufacturing": "Indústria de transformação",
              "utilities": "Energia, água e saneamento", "construction": "Construção", "retail": "Comércio",
              "transportation": "Transporte e armazenagem", "accommodation": "Alojamento e alimentação",
              "information": "Informação e comunicação", "finance": "Finanças e seguros", "real_estate": "Atividades imobiliárias",
              "professional": "Profissionais, científicas e técnicas", "admin": "Serviços administrativos",
              "public_admin": "Administração pública", "education": "Educação", "health": "Saúde e serviços sociais",
              "arts": "Artes, cultura, esporte e recreação", "other": "Outros serviços"}
nation = {"vintage": f"RAIS 2025 · PNAD Contínua {DESOC['periodo']} · Censo 2022 · IBGE PIB dos Municípios 2023", "year": RAIS_YEAR,
          "gdp_vintage": "IBGE PIB dos Municípios 2023 (setores: 2021)", "jobs_vintage": "RAIS 2025 (vínculos ativos em 31/12, sem os abandonados)",
          "population_vintage": "IBGE, estimativa da população 2026",
          "nation": nat, "yields": YIELDS, "industries": INDUSTRIES,
          "gdp_industries": {"agriculture": "Agropecuária", "industry": "Indústria", "services": "Serviços (exceto públicos)",
                             "government": "Administração pública, defesa, educação e saúde públicas",
                             "taxes": "Impostos líquidos sobre produtos"},
          "country": {"name": "Brasil", "short": "BRASIL", "currency": "BRL"}}
json.dump(nation, open(WEB / "nation.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- municípios (counties.json) --------------------------------------------------------------------------------
cols = ["geoid", "name", "state", "population", "land_km2", "density", "gdp", "income", "idhm", "agro_share",
        "industry_share", "services_share", "government_share", "perfil", "forest", "crop", "pasture", "developed", "cbsa", "cell",
        "pop_censo2022", "unemployment", "work_income", "bachelors", "broadband", "sewer", "formal_jobs"]  # [newdata]
F = {"geoid": ("Código IBGE", "text", ""), "name": ("Município", "text", ""), "state": ("UF", "text", ""),
     "population": ("População (estimativa 2026)", "int", "habitantes"), "land_km2": ("Área", "km2", "km²"), "density": ("Densidade", "float", "hab. / km²"),
     "gdp": ("PIB 2023", "usd", "R$"), "income": ("PIB per capita 2023", "usd", "R$"), "idhm": ("IDHM 2010", "float", "índice"),
     "agro_share": ("Peso do agro", "pct", ""), "industry_share": ("Peso da indústria", "pct", ""),
     "services_share": ("Peso dos serviços", "pct", ""), "government_share": ("Peso do setor público", "pct", ""),
     "perfil": ("Perfil econômico", "text", ""), "forest": ("Floresta", "pct", ""), "crop": ("Lavoura", "pct", ""),
     "pasture": ("Pasto e mosaico", "pct", ""), "developed": ("Área urbana", "pct", ""), "cbsa": ("Cidade", "text", ""), "cell": ("Hex", "int", ""),
     "pop_censo2022": ("População (Censo 2022)", "int", "habitantes"), "unemployment": ("Desocupação 2022", "pct", ""),
     "work_income": ("Rendimento do trabalho 2022", "usd", "R$ por mês"), "bachelors": ("Ensino superior 2022", "pct", ""),
     "broadband": ("Internet em casa 2022", "pct", ""), "sewer": ("Esgoto por rede 2022", "pct", ""),
     "formal_jobs": ("Empregos formais 2024 (inclui vínculos abandonados)", "int", "vínculos")}
SRC = {"population": "ibge_censo2022", "idhm": "ipea_idhm", "forest": "modis_igbp", "crop": "modis_igbp", "pasture": "modis_igbp",
       "developed": "modis_igbp", "cbsa": "ibge_rm", "pop_censo2022": "ibge_censo2022", "unemployment": "ibge_censo2022",
       "work_income": "ibge_censo2022", "bachelors": "ibge_censo2022", "broadband": "ibge_censo2022", "sewer": "ibge_censo2022",
       "formal_jobs": "rais", "land_km2": "ibge_malha", "geoid": "ibge_malha", "name": "ibge_malha", "state": "ibge_malha"}
DESC = {
    "population": "População estimada pelo IBGE em 1º/7/2026 (SIDRA 6579). Denominador padrão dos indicadores por habitante.",
    "income": "PIB de 2023 dividido pela população do Censo 2022, como publicado pelo IBGE, em reais de 2023. Vazio em Boa Esperança do Norte (MT), instalado em 2025.",
    "gdp": "Produto Interno Bruto de 2023 a preços correntes (IBGE). Vazio em Boa Esperança do Norte (MT), instalado em 2025: o PIB de 2023 desse território está em Sorriso e Nova Ubiratã.",
    "unemployment": "Pessoas de 14 anos ou mais desocupadas ÷ força de trabalho, Censo 2022. A taxa mensal da PNAD Contínua só existe para o Brasil e os estados.",
    "formal_jobs": "Vínculos ativos em 31/12/2024 (RAIS 2024, espelho rafapolo/rais). O total do espelho, 57.788.581, passa do oficial do MTE (57.132.156): não compare com vinculos_rais_2025, que segue a definição oficial.",
}
fields = [{"key": k, "label": F[k][0], "format": F[k][1], "unit": F[k][2], "higher_is": "neutral", "source": SRC.get(k, "ibge_pib"), "description": DESC.get(k, F[k][0])} for k in cols]
def extra_cols(m):  # [newdata]
    X = lambda k: num(m["ind_"].get(k))
    rat = lambda a, b: r3(X(a) / X(b), 4) if X(a) is not None and X(b) else None
    return [int(X("populacao_censo_2022")) if X("populacao_censo_2022") else None, rat("desocupados_14_mais", "forca_de_trabalho_14_mais"),
            round(X("rendimento_medio_trabalho")) if X("rendimento_medio_trabalho") else None, rat("superior_completo", "pessoas_18_mais"),
            rat("internet_domicilio", "moradores_10_mais"), rat("esgoto_rede", "domicilios_total"), m["jobs24"]]


rows = []
for k, g in enumerate(mun_ids):
    m = M.get(g)
    area = W["mun_area"][k]
    lp = [(cell, f) for cell, f in share.get(g, []) if cell >= 0]
    def land_pct(key):
        if not lp:
            return None
        return round(sum(pctw[key][c] * f for c, f in lp) / 100, 3)
    if m:
        v = m["agro"] + m["ind"] + m["serv"] + m["adm"]
        rows.append([g, m["name"], m["uf"], round(m["pop"]), round(area, 1), round(m["pop"] / area, 1) if area else None,
                     None if m["sem_pib"] else round(m["pib"]), m["pib_pc_ibge"], m["idh"],
                     r3(m["agro"] / v, 4) if v else None, r3(m["ind"] / v, 4) if v else None,
                     r3(m["serv"] / v, 4) if v else None, r3(m["adm"] / v, 4) if v else None, m["perfil"],
                     land_pct("forest"), land_pct("crop"), land_pct("pasture"), land_pct("developed"),
                     city_of_mun.get(g), m["cell"]] + extra_cols(m))
    else:
        rows.append([g, W["mun_names"][k], UF[g[:2]][0]] + [None] * (len(cols) - 3))
json.dump({"vintage": "IBGE PIB dos Municípios 2023 · Censo 2022 · RAIS 2025", "fields": fields, "columns": cols, "rows": rows},
          open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- fontes (Almanaque) ----------------------------------------------------------------------------------------
def fileinfo(name, url):
    p = RAW / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


GH = "https://raw.githubusercontent.com"


def fileinfo_new(name, url):  # [newdata] arquivos em raw_new/
    p = RN / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}
NE = f"{GH}/nvkelso/natural-earth-vector/master/geojson"
sources = [
    {"id": "ibge_pib", "title": "PIB dos Municípios 2010–2023", "publisher": "IBGE (via carlosdalazoana/analise-pib-municipios-brasileiros)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html",
     "license": "Dados públicos do IBGE", "vintage": "PIB 2023; valor adicionado por setor 2021",
     "description": "PIB de 2023 de cada um dos 5.570 municípios (PIB, PIB per capita, cidades e estados). O valor adicionado por setor (agropecuária, indústria, serviços, administração pública) é de 2021, o último ano em que o IBGE o divulgou por município. A cópia de 2023 confere com a API de agregados do IBGE (tabela 5938) com diferença máxima de 0,002%.",
     "used_for": ["PIB", "Lentes de economia", "Painéis de cidade e estado"],
     "files": [fileinfo_new("pib_municipios_2010_2023.csv", f"{GH}/carlosdalazoana/analise-pib-municipios-brasileiros/21e1074c20c085c12ceaaad502fa33bef70365c7/fato_economia.csv"),
               fileinfo("pib_municipios_2021.csv", f"{GH}/PedroHM45/composicao-pib-brasil/main/data/processed/pib_municipios_2021.csv")]},
    {"id": "ibge_censo2022", "title": "Censo 2022, CEMPRE 2024 e estimativa da população 2026 (API de agregados do IBGE)", "publisher": "IBGE (coletado por peterwkdev-creator/numeros-publicos em 23/11/2026)",
     "homepage": "https://servicodados.ibge.gov.br/api/docs/agregados?versao=3", "license": "Dados públicos do IBGE", "vintage": "Censo 2022; estimativa 2026; CEMPRE 2024",
     "description": "População estimada de 2026 (tabela 6579), população do Censo 2022 (4714), ocupação e desocupação (9517, 10264), rendimento do trabalho (10281), ensino superior (10061), internet (10201), esgoto (6805) e empresas (9509, CEMPRE 2024) de cada município, coletados direto da API do IBGE com a URL de origem de cada indicador.",
     "used_for": ["População", "Lentes de desocupação, rendimento, ensino superior, internet e esgoto"],
     "files": [fileinfo_new("ibge_snapshot_numerospublicos.json", f"{GH}/peterwkdev-creator/numeros-publicos/2741085904c7f78f70169bb332ba9bf843d99629/painel/dados/snapshot.json")]},
    {"id": "rais", "title": "RAIS 2024: vínculos formais por município e seção da CNAE", "publisher": "Ministério do Trabalho e Emprego (agregado por rafapolo/rais)",
     "homepage": "https://rafapolo.github.io/rais/", "license": "Dados públicos do MTE", "vintage": "RAIS 2024 (vínculos ativos em 31/12/2024)",
     "description": "Vínculos formais ativos em 31 de dezembro de 2024 por município do estabelecimento e seção da CNAE, agregados a partir dos microdados da RAIS (57,8 milhões, acima dos 57,1 milhões do Sumário Executivo do MTE). Só alimenta a coluna de 2024 da tabela de municípios: os totais e as lentes usam a RAIS 2025 oficial (fonte rais_2025).",
     "used_for": ["Tabela de municípios (coluna de 2024)"],
     "files": [fileinfo_new("rais_mun_2024.bin.gz", f"{GH}/rafapolo/rais/52d5eb1a0c9bacf7a7d5acf983bb39fb4dedab29/docs/data/mun/2024.bin.gz"),
               fileinfo_new("rais_municipios.json.gz", f"{GH}/rafapolo/rais/52d5eb1a0c9bacf7a7d5acf983bb39fb4dedab29/docs/data/municipios.json.gz")]},
    {"id": "ibge_rm", "title": "Composição das Regiões Metropolitanas, RIDEs e Aglomerações Urbanas (2025)", "publisher": "IBGE",
     "homepage": "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/divisao-regional/18354-regioes-metropolitanas-aglomeracoes-urbanas-e-regioes-integradas-de-desenvolvimento.html",
     "license": "Dados públicos do IBGE", "vintage": "2025 (publicada em 29/07/2026)",
     "description": "Quais municípios formam cada região metropolitana, RIDE e aglomeração urbana: a base de 2021 mais a diferença para a composição de 2025 (Composicao_RM_2025.xlsx), calculada no navegador do usuário. Uma região com 150 mil habitantes ou mais vira uma cidade do mapa; municípios fora delas com 80 mil ou mais (ou capitais) também.",
     "used_for": ["Cidades do mapa"], "files": [fileinfo("Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls", f"{GH}/PedroHM45/composicao-pib-brasil/main/data/raw/recortes/Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls"),
               fileinfo("rm_2025_diff.txt", "https://geoftp.ibge.gov.br/organizacao_do_territorio/estrutura_territorial/municipios_por_regioes_metropolitanas/Situacao_2020a2029/Composicao_RM_2025.xlsx")]},
    {"id": "ibge_malha", "title": "Malha municipal (GeoJSON)", "publisher": "IBGE, via tbrugz/geodata-br", "homepage": "https://github.com/tbrugz/geodata-br",
     "license": "Dados públicos do IBGE", "vintage": "malha de 2010 (5.564 municípios)",
     "description": "Limites dos municípios: terra, estados, município de cada hex. Os 6 municípios criados depois de 2010 entram pela sede.",
     "used_for": ["Terra e fronteiras", "Município de cada hex"], "files": [fileinfo("municipios.geojson", f"{GH}/tbrugz/geodata-br/master/geojson/geojs-100-mun.json")]},
    {"id": "ibge_sedes", "title": "Coordenadas das sedes municipais", "publisher": "kelvins/Municipios-Brasileiros (dados IBGE)", "homepage": "https://github.com/kelvins/Municipios-Brasileiros",
     "license": "MIT", "vintage": "2021", "description": "Latitude e longitude da sede de cada município e quais são capitais.",
     "used_for": ["Posição das cidades"], "files": [fileinfo("mun.csv", f"{GH}/kelvins/Municipios-Brasileiros/main/csv/municipios.csv")]},
    {"id": "ipea_idhm", "title": "IDHM 2010 (Atlas do Desenvolvimento Humano)", "publisher": "PNUD, Ipea e FJP", "homepage": "http://www.atlasbrasil.org.br/",
     "license": "Dados públicos", "vintage": "Censo 2010", "description": "Índice de Desenvolvimento Humano de cada município.",
     "used_for": ["Lente IDHM"], "files": [fileinfo("ipea_idh.csv", f"{GH}/GiroZS/analise-municipios/main/ipea_idh.csv")]},
    {"id": "ibge_biomas", "title": "Biomas do Brasil", "publisher": "IBGE, via dasprado12/biomas_brasil", "homepage": "https://github.com/dasprado12/biomas_brasil",
     "license": "Dados públicos do IBGE", "vintage": "1:5.000.000",
     "description": "Limites dos seis biomas, para separar a savana do Cerrado, a Caatinga e as áreas de floresta na classificação do MODIS.",
     "used_for": ["Cobertura da terra"], "files": [fileinfo(f"bioma_{k}.json", f"{GH}/dasprado12/biomas_brasil/main/{k}.json") for k in ("AMZ", "CER", "CAAT", "MAT", "PMP", "PTN")]},
    {"id": "etopo", "title": "ETOPO1 reamostrado a 10 minutos de arco", "publisher": "NOAA NCEI, via g2e/etopo10", "homepage": "https://github.com/g2e/etopo10",
     "license": "Domínio público (NOAA) / MIT", "vintage": "ETOPO1 (2009)", "description": "Altitude e profundidade: relevo (planos, colinas, montanhas), sombreamento e profundidade do mar.",
     "used_for": ["Relevo", "Mar e costa"], "files": [fileinfo("etopo10_bed_g_i2.bin", f"{GH}/g2e/etopo10/master/etopo10_bed_g_i2.bin")]},
    {"id": "modis_igbp", "title": "MODIS MCD12C1 cobertura da terra (IGBP), 0,05°", "publisher": "NASA LP DAAC, via JPL-Evapotranspiration-Algorithms", "homepage": "https://doi.org/10.5067/MODIS/MCD12C1.006",
     "license": "Uso livre (NASA)", "vintage": "2019", "description": "Floresta, savana, campo, lavoura, área úmida e área urbana de cada ponto, amostrada a cada 4 km.",
     "used_for": ["Cobertura da terra", "Lentes de terra"], "files": [fileinfo("MCD12C1_2019.tif", f"{GH}/JPL-Evapotranspiration-Algorithms/MCD12C1-2019-v006/main/MCD12C1_2019_v006/MCD12C1.A2019001.006.2020220162300.tif")]},
    {"id": "koppen", "title": "Köppen-Geiger 1 km (grupos principais)", "publisher": "Beck et al. 2018, via JPL-Evapotranspiration-Algorithms/koppengeiger", "homepage": "https://www.gloh2o.org/koppen/",
     "license": "CC BY 4.0", "vintage": "1980–2016", "description": "Grupo climático principal (tropical, árido, temperado).",
     "used_for": ["Lente de clima"], "files": [fileinfo("KG_simplified_uint8.tif", f"{GH}/JPL-Evapotranspiration-Algorithms/koppengeiger/main/koppengeiger/KG_simplified_uint8.tif")]},
    {"id": "natural_earth", "title": "Natural Earth 1:10m e 1:50m", "publisher": "Natural Earth", "homepage": "https://www.naturalearthdata.com/",
     "license": "Domínio público", "vintage": "v5", "description": "Países vizinhos, rios, lagos e represas.",
     "used_for": ["Países vizinhos", "Rios", "Lagos e represas"],
     "files": [fileinfo("ne_50m_admin_0_countries.geojson", f"{NE}/ne_50m_admin_0_countries.geojson"),
               fileinfo("ne_10m_lakes.geojson", f"{NE}/ne_10m_lakes.geojson"),
               fileinfo("ne_10m_rivers_lake_centerlines.geojson", f"{NE}/ne_10m_rivers_lake_centerlines.geojson")]},
    {"id": "aneel_siga", "title": "SIGA: Sistema de Informações de Geração da ANEEL", "publisher": "ANEEL (dados abertos)",
     "homepage": "https://dadosabertos.aneel.gov.br/dataset/siga-sistema-de-informacoes-de-geracao-da-aneel",
     "license": "ODbL", "vintage": "21/12/2026 (atualização diária)",
     "description": "Usinas em operação com potência fiscalizada e coordenadas. Baixado pelo navegador do usuário e reduzido ali mesmo: usinas grandes como pontos; eólicas, solares e de biomassa somadas em células de cerca de 0,45°. As coordenadas de Maranhão IV e V, que no SIGA apontam para os antigos locais das máquinas (Joinville e João Neiva), foram trocadas pelas do complexo de Santo Antônio dos Lopes.",
     "used_for": ["Recursos de energia"],
     "files": [fileinfo("aneel_siga.txt", "https://dadosabertos.aneel.gov.br/dataset/6d90b77c-c5f5-4d81-bdec-7bc619494bb9/resource/2f65a1b0-19b8-4360-8238-b34ab4693d55/download/siga-empreendimentos-geracao-diario.csv")]},
]
M25 = ROOT / "raw_ambiente" / "malha_municipios_2025.geojson"
if len(mun_ids) > 5564 and M25.exists():  # world_br usou a malha IBGE 2025 (raw_ambiente/)
    for s_ in sources:
        if s_["id"] == "ibge_malha":
            s_.update({"title": "Malha municipal 2025 (IBGE)", "publisher": "IBGE, Malhas Territoriais",
                       "homepage": "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html",
                       "vintage": f"malha de 2025 ({len(mun_ids):,} municípios)".replace(",", "."),
                       "description": "Limites municipais oficiais de 2025 (BR_Municipios_2025, simplificados a ~400 m no GitHub Actions): terra, "
                                      "estados, município de cada hex. Lagoa dos Patos e Lagoa Mirim (4300001/4300002) ficam como água.",
                       "files": [{"file": M25.name, "url": "https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/municipio_2025/Brasil/BR_Municipios_2025.zip",
                                  "retrieved": "2026-12-21", "bytes": M25.stat().st_size, "sha256": hashlib.sha256(M25.read_bytes()).hexdigest()}]})
json.dump(sources, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("ok:", [p.name for p in WEB.glob("*.json")])
