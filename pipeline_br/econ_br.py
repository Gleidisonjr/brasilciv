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
YEAR = 2021


def num(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


# --- municípios ---------------------------------------------------------------------------------------------------
mun_ids = W["mun_ids"]
mun_idx = {g: k for k, g in enumerate(mun_ids)}
pib = {r["cod"]: r for r in csv.DictReader(open(RAW / "pib_municipios_2021.csv", encoding="utf-8"))}
perfil = {r["cod"]: r["perfil"] for r in csv.DictReader(open(RAW / "perfis_2021.csv", encoding="utf-8")) if r["cod"]}
idh = {}
for r in csv.DictReader(open(RAW / "ipea_idh.csv", encoding="utf-8-sig")):
    v = num(r.get("idh"))
    if v:
        idh[r["Código"]] = v
seat = {}
for r in csv.DictReader(open(RAW / "mun.csv", encoding="utf-8")):
    seat[r["codigo_ibge"]] = (float(r["longitude"]), float(r["latitude"]), r["capital"] == "1", r["nome"])

M = {}  # cod → dict
for cod, r in pib.items():
    if cod not in seat:
        continue
    lon, lat, cap, nome = seat[cod]
    x, y = proj(lon, lat)
    M[cod] = {
        "cod": cod, "name": nome, "uf": UF[cod[:2]][0], "x": float(x), "y": float(y), "state_capital": cap,
        "pop": num(r["populacao"]) or 0.0, "pib": num(r["pib"]) * 1000, "agro": num(r["vab_agro"]) * 1000,
        "ind": num(r["vab_industria"]) * 1000, "serv": num(r["vab_servicos"]) * 1000,
        "adm": num(r["vab_adm_publica"]) * 1000, "imp": num(r["impostos"]) * 1000,
        "idh": idh.get(cod), "perfil": perfil.get(cod),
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
KEYS = ("pop", "pib", "agro", "ind", "serv", "adm")
cellv = {k: [0.0] * grid.size for k in KEYS}
cell_area = [0.0] * grid.size
cell_idh = [0.0] * grid.size
cell_idh_w = [0.0] * grid.size
cell_perfil = [Counter() for _ in range(grid.size)]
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
         "Habitantes por km². A população de cada município (estimativa IBGE de 2021) é espalhada pelos hexes na proporção da área do município que cada hex cobre. As cores vão do 2º ao 98º percentil dos hexes.",
         [None if d is None else round(d, 1) for d in dens])
pibpc = [cellv["pib"][i] / cellv["pop"][i] if cellv["pop"][i] > 50 else None for i in range(grid.size)]
add_lens("income", "prosperity", "PIB per capita", "l-income", "💵", "R$ por habitante", "usd", "log", "income", "good", "ibge_pib",
         "PIB municipal de 2021 dividido pela população estimada, somando os municípios do hex na proporção da área. Cidades com refinarias, mineração ou grandes usinas aparecem muito acima da renda real dos moradores.",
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
             f"Participação de {name.split(' do ')[-1].split(' da ')[-1]} no valor adicionado bruto dos municípios do hex (PIB dos Municípios 2021).",
             [r3(cellv[key][i] / vab[i], 4) if vab[i] > 0 else None for i in range(grid.size)])
PERF = [("Agropecuário", "agro", "#7fbf3f"), ("Industrial diversificado", "industrial", "#d9823b"),
        ("Urbano de serviços", "services", "#4fa3e0"), ("Dependente do setor público", "public", "#b07ce0")]
pidx = {p[0]: k for k, p in enumerate(PERF)}
add_lens("perfil", "economy", "Perfil econômico", "g-prosperity", "🧭", "categoria", "category", "linear", None, "neutral", "ibge_pib",
         "Perfil do município de maior PIB no hex, pela composição do valor adicionado em 2021 (classificação do projeto composicao-pib-brasil).",
         [pidx[c.most_common(1)[0][0]] if c else None for c in cell_perfil],
         categories=[{"id": i, "name": n, "color": c} for n, i, c in PERF])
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
json.dump({"vintage": "IBGE PIB dos Municípios 2021", "groups": [
    {"id": "people", "name": "Pessoas"}, {"id": "prosperity", "name": "Prosperidade"},
    {"id": "economy", "name": "Economia"}, {"id": "land", "name": "Terra"}], "lenses": lenses},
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
    pop = sum(M[c]["pop"] for c in members)
    s = {k: sum(M[c][k] for c in members) for k in ("pib", "agro", "ind", "serv", "adm", "imp")}
    idw = [(M[c]["idh"], M[c]["pop"]) for c in members if M[c]["idh"]]
    return {
        "population": pop, "employed": None,
        "yields": {"food": round(s["agro"]), "production": round(s["ind"]), "gold": round(s["pib"]),
                   "science": round(s["serv"]), "culture": round(s["adm"])},
        "jobs": {}, "median_income": None, "median_rent": None, "home_value": None, "unemployment": None,
        "rent_burden": None, "gdp": round(s["pib"]), "gdp_year": YEAR,
        "gdp_by_industry": {"agriculture": round(s["agro"]), "industry": round(s["ind"]), "services": round(s["serv"]),
                            "government": round(s["adm"]), "taxes": round(s["imp"])},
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
        return c["gdp"] / c["population"] if c["population"] else None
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

# --- recursos: usinas (WRI Global Power Plant Database) ---------------------------------------------------------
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
FUEL = {"Hydro": "hydro", "Nuclear": "nuclear", "Gas": "gas_plant", "Coal": "coal_plant", "Oil": "oil_plant",
        "Biomass": "biomass", "Wind": "wind", "Solar": "solar"}
plants = [r for r in csv.DictReader(open(RAW / "gppd.csv", encoding="utf-8")) if r["country"] == "BRA"]
items = []
hexsum = defaultdict(lambda: [0.0, 0, None, 0.0])
rinfo = {t[0]: t for t in RT}
for r in plants:
    t = FUEL.get(r["primary_fuel"])
    if not t:
        continue
    lon, lat, mw = float(r["longitude"]), float(r["latitude"]), float(r["capacity_mw"])
    x, y = proj(lon, lat)
    cell = land_cell_near(float(x), float(y))
    if rinfo[t][7] == "hex":
        h = hexsum[(t, cell)]
        h[0] += mw
        h[1] += 1
        if mw > h[3]:
            h[2], h[3] = r["name"], mw
        continue
    if mw < rinfo[t][6]:
        continue
    yr = r["commissioning_year"].split(".")[0]
    items.append({"type": t, "name": r["name"], "x": round(float(x), 1), "y": round(float(y), 1), "cell": cell,
                  "value": round(mw), "detail": " · ".join(p for p in (f"desde {yr}" if yr else "", r["owner"]) if p),
                  "state": uf_abbr[owner[cell]], "cbsa": city_of_mun.get(mun_ids[W["county"][cell]]) if W["county"][cell] >= 0 else None})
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
          "description": t[8], "source": "wri_gppd"} for t in RT]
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
YIELDS = [
    {"key": "food", "icon": "y-food", "emoji": "🌾", "label": "Comida", "color": "#7fbf3f", "unit": "usd", "industries": ["agriculture"],
     "description": "Valor adicionado bruto da agropecuária (lavouras, pecuária, silvicultura, pesca), em reais de 2021 (IBGE, PIB dos Municípios)."},
    {"key": "production", "icon": "y-production", "emoji": "⚙️", "label": "Produção", "color": "#d9823b", "unit": "usd", "industries": ["industry"],
     "description": "Valor adicionado bruto da indústria (transformação, extrativa, construção, energia e saneamento), em reais de 2021 (IBGE)."},
    {"key": "gold", "icon": "y-gold", "emoji": "💰", "label": "Ouro", "color": "#f2c94c", "unit": "usd", "industries": [],
     "description": "Produto Interno Bruto em reais correntes de 2021, somado pelos municípios (IBGE, PIB dos Municípios). Numa região metropolitana, é a soma dos municípios membros."},
    {"key": "science", "icon": "i-retail", "emoji": "🏪", "label": "Comércio", "color": "#4fa3e0", "unit": "usd", "industries": ["services"],
     "description": "Valor adicionado bruto dos serviços privados (comércio, transporte, finanças, informação, imóveis e outros, sem a administração pública), em reais de 2021 (IBGE)."},
    {"key": "culture", "icon": "i-public_admin", "emoji": "🏛️", "label": "Governo", "color": "#b07ce0", "unit": "usd", "industries": ["government"],
     "description": "Valor adicionado bruto da administração, defesa, educação e saúde públicas e seguridade social, em reais de 2021 (IBGE)."},
]
nation = {"vintage": "IBGE PIB dos Municípios 2021", "year": YEAR, "gdp_vintage": "IBGE PIB dos Municípios 2021",
          "nation": nat, "yields": YIELDS, "industries": {},
          "gdp_industries": {"agriculture": "Agropecuária", "industry": "Indústria", "services": "Serviços (exceto públicos)",
                             "government": "Administração pública, defesa, educação e saúde públicas",
                             "taxes": "Impostos líquidos sobre produtos"},
          "country": {"name": "Brasil", "short": "BRASIL", "currency": "BRL"}}
json.dump(nation, open(WEB / "nation.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- municípios (counties.json) --------------------------------------------------------------------------------
cols = ["geoid", "name", "state", "population", "land_km2", "density", "gdp", "income", "idhm", "agro_share",
        "industry_share", "services_share", "government_share", "perfil", "forest", "crop", "pasture", "developed", "cbsa", "cell"]
F = {"geoid": ("Código IBGE", "text", ""), "name": ("Município", "text", ""), "state": ("UF", "text", ""),
     "population": ("População", "int", "habitantes"), "land_km2": ("Área", "km2", "km²"), "density": ("Densidade", "float", "hab. / km²"),
     "gdp": ("PIB 2021", "usd", "R$"), "income": ("PIB per capita", "usd", "R$"), "idhm": ("IDHM 2010", "float", "índice"),
     "agro_share": ("Peso do agro", "pct", ""), "industry_share": ("Peso da indústria", "pct", ""),
     "services_share": ("Peso dos serviços", "pct", ""), "government_share": ("Peso do setor público", "pct", ""),
     "perfil": ("Perfil econômico", "text", ""), "forest": ("Floresta", "pct", ""), "crop": ("Lavoura", "pct", ""),
     "pasture": ("Pasto e mosaico", "pct", ""), "developed": ("Área urbana", "pct", ""), "cbsa": ("Cidade", "text", ""), "cell": ("Hex", "int", "")}
fields = [{"key": k, "label": F[k][0], "format": F[k][1], "unit": F[k][2], "higher_is": "neutral", "source": "ibge_pib", "description": F[k][0]} for k in cols]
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
                     round(m["pib"]), round(m["pib"] / m["pop"]) if m["pop"] else None, m["idh"],
                     r3(m["agro"] / v, 4) if v else None, r3(m["ind"] / v, 4) if v else None,
                     r3(m["serv"] / v, 4) if v else None, r3(m["adm"] / v, 4) if v else None, m["perfil"],
                     land_pct("forest"), land_pct("crop"), land_pct("pasture"), land_pct("developed"),
                     city_of_mun.get(g), m["cell"]])
    else:
        rows.append([g, W["mun_names"][k], UF[g[:2]][0]] + [None] * (len(cols) - 3))
json.dump({"vintage": "IBGE PIB dos Municípios 2021", "fields": fields, "columns": cols, "rows": rows},
          open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- fontes (Almanaque) ----------------------------------------------------------------------------------------
def fileinfo(name, url):
    p = RAW / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


GH = "https://raw.githubusercontent.com"
NE = f"{GH}/nvkelso/natural-earth-vector/master/geojson"
sources = [
    {"id": "ibge_pib", "title": "PIB dos Municípios 2021", "publisher": "IBGE (via projeto composicao-pib-brasil)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9088-produto-interno-bruto-dos-municipios.html",
     "license": "Dados públicos do IBGE", "vintage": "2021",
     "description": "PIB, valor adicionado bruto por setor (agropecuária, indústria, serviços, administração pública), impostos e população estimada de cada um dos 5.570 municípios. Base dos rendimentos, das cidades, dos estados e de várias lentes.",
     "used_for": ["Rendimentos das cidades e estados", "Barra superior", "Lentes de economia e população"],
     "files": [fileinfo("pib_municipios_2021.csv", f"{GH}/PedroHM45/composicao-pib-brasil/main/data/processed/pib_municipios_2021.csv"),
               fileinfo("perfis_2021.csv", f"{GH}/PedroHM45/composicao-pib-brasil/main/data/processed/perfis_2021.csv")]},
    {"id": "ibge_rm", "title": "Composição das Regiões Metropolitanas, RIDEs e Aglomerações Urbanas (2021)", "publisher": "IBGE",
     "homepage": "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/divisao-regional/18354-regioes-metropolitanas-aglomeracoes-urbanas-e-regioes-integradas-de-desenvolvimento.html",
     "license": "Dados públicos do IBGE", "vintage": "2021",
     "description": "Quais municípios formam cada região metropolitana, RIDE e aglomeração urbana. Uma região com 150 mil habitantes ou mais vira uma cidade do mapa; municípios fora delas com 80 mil ou mais (ou capitais) também.",
     "used_for": ["Cidades do mapa"], "files": [fileinfo("Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls", f"{GH}/PedroHM45/composicao-pib-brasil/main/data/raw/recortes/Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls")]},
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
    {"id": "wri_gppd", "title": "Global Power Plant Database v1.3", "publisher": "World Resources Institute", "homepage": "https://datasets.wri.org/dataset/globalpowerplantdatabase",
     "license": "CC BY 4.0", "vintage": "2021 (dados de 2019 para o Brasil, da ANEEL)", "description": "Usinas elétricas com capacidade, combustível e posição.",
     "used_for": ["Recursos de energia"], "files": [fileinfo("gppd.csv", f"{GH}/wri/global-power-plant-database/master/output_database/global_power_plant_database.csv")]},
]
json.dump(sources, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("ok:", [p.name for p in WEB.glob("*.json")])
