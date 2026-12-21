"""Brasil: recursos agrícolas e de petróleo, maravilhas e lentes do MapBiomas. Roda depois de econ_br.py.

- resources.json ganha: lavouras (PAM 2025: soja, milho, cana, café, algodão; área plantada por hex),
  plataformas de produção, refinarias e usinas de etanol (ANP, via rafapolo/petroleo).
- wonders.json: os 10 parques nacionais mais visitados em 2024 (ICMBio), o top 10 do Ranking Universitário Folha
  2025 e os patrimônios mundiais da UNESCO no Brasil (26 em 2026).
- lenses.json ganha: vegetação nativa, pastagem e agricultura (MapBiomas coleção 10.1, 2024).
- sources.json ganha as fontes acima.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import pickle
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import Albers, MapProj, UF  # noqa: E402

RAW, RN, WEB = ROOT / "raw", ROOT / "raw_new", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
pj = W["proj"]
proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
owner, water = W["owner"], W["water"]
mun_ids = W["mun_ids"]
uf_abbr = [UF[c][0] for c in W["states"]]
cities = json.load(open(WEB / "cities.json"))
city_of = {}
for c in cities:
    for g in c["counties"]:
        city_of.setdefault(g, c["id"])
seat = {r["codigo_ibge"]: (float(r["longitude"]), float(r["latitude"]), r["nome"]) for r in csv.DictReader(open(RAW / "mun.csv", encoding="utf-8"))}
GH = "https://raw.githubusercontent.com"


def P(lon, lat):
    x, y = proj(lon, lat)
    return float(x), float(y)


def nearest_land(x, y, max_km=None):
    c = grid.cell_at(x, y)
    if c >= 0 and owner[c] >= 0:
        return c
    best, bd = -1, 1e18
    for n in range(grid.size):
        if owner[n] < 0:
            continue
        cx, cy = grid.center(*grid.col_row(n))
        d = (cx - x) ** 2 + (cy - y) ** 2
        if d < bd:
            best, bd = n, d
    if max_km and bd > max_km ** 2:
        return -1
    return best


def site_fields(cell):
    mun = mun_ids[W["county"][cell]] if cell >= 0 and W["county"][cell] >= 0 else None
    return {"state": uf_abbr[owner[cell]] if owner[cell] >= 0 else None, "cbsa": city_of.get(mun) if mun else None, "county": mun}


def fileinfo(name, url):
    p = RN / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


# participação de cada município em cada hex (mesma regra do econ_br.py: treliça de 4 km)
tot = Counter()
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))


def spread(values: dict) -> list:
    """{código IBGE: valor} → valor por hex, repartido pela área."""
    out = [0.0] * grid.size
    for cod, v in values.items():
        parts = share.get(cod)
        if not parts:
            if cod in seat:
                c = nearest_land(*P(*seat[cod][:2]))
                parts = [(c, 1.0)]
            else:
                continue
        for cell, f in parts:
            if cell >= 0:
                out[cell] += v * f
    return out


res = json.load(open(WEB / "resources.json"))
MINE = {"soy", "corn", "sugarcane", "coffee", "cotton", "platform", "refinery", "ethanol"}  # idempotente: tira o que este script pôs
types = [t for t in res["types"] if t["id"] not in MINE]
items = [i for i in res["items"] if i["type"] not in MINE]
res["types"], res["items"] = types, items

# --- lavouras (PAM 2025, área plantada) -------------------------------------------------------------------------
pam = json.load(open(RN / "pam_grupos_2025.json", encoding="utf-8"))
CROPS = [  # chave PAM, id, nome, ícone, cor, limite (ha por hex)
    ("soja", "soy", "Soja", "r-soy", "#b5a642", 95000),
    ("milho", "corn", "Milho", "r-corn", "#e0b030", 70000),
    ("cana", "sugarcane", "Cana-de-açúcar", "r-sugarcane", "#6fbf4f", 64000),
    ("cafe", "coffee", "Café", "r-coffee", "#8a5a3a", 18000),
    ("algodao", "cotton", "Algodão", "r-cotton", "#dfe6ea", 16000),
]
hexarea_ha = 3 * math.sqrt(3) / 2 * grid.radius ** 2 * 100
for key, tid, name, icon, color, thr in CROPS:
    vals = {cod: float(d.get("g", {}).get(key, 0)) for cod, d in pam["mun"].items() if d.get("g", {}).get(key)}
    per = spread(vals)
    tot_ha = sum(vals.values())
    n = 0
    for cell in sorted(range(grid.size), key=lambda c: -per[c]):
        if per[cell] < thr or owner[cell] < 0:
            break
        cx, cy = grid.center(*grid.col_row(cell))
        sf = site_fields(cell)
        top = max(((cod, v) for cod, v in vals.items() if any(c == cell for c, _ in share.get(cod, []))), key=lambda t: t[1], default=(None, 0))
        items.append({"type": tid, "name": f"{name} em {seat[top[0]][2]}" if top[0] in seat else name, "x": round(cx, 1), "y": round(cy, 1),
                      "cell": cell, "value": round(per[cell]), "detail": f"{round(100 * per[cell] / hexarea_ha)}% da área do hex plantada (PAM {pam['ano_pam']})",
                      "state": sf["state"], "cbsa": sf["cbsa"]})
        n += 1
    types.append({"id": tid, "name": name, "category": "agri", "emoji": "🌱", "icon": icon, "color": color, "unit": "ha",
                  "description": f"Hexes com {thr:,} ha ou mais de {name.lower()} plantada (Produção Agrícola Municipal {pam['ano_pam']}, IBGE; a área de cada município é repartida pelos hexes que ele cobre). O Brasil plantou {tot_ha / 1e6:.1f} milhões de ha.".replace(",", "."),
                  "source": "ibge_pam"})
    print(f"{name}: {n} hexes")

# --- petróleo e biocombustíveis (ANP) ---------------------------------------------------------------------------
plat = json.load(open(RN / "anp_plataformas.geojson", encoding="utf-8"))["features"]
by_cell = defaultdict(list)
for f in plat:
    p = f["properties"]
    lon, lat = f["geometry"]["coordinates"][:2]
    x, y = P(lon, lat)
    c = grid.cell_at(x, y)
    if c < 0:
        continue
    by_cell[c].append((p, x, y))
nplat = 0
for c, lst in by_cell.items():
    cap = sum(p["bbl_dia"] or 0 for p, _, _ in lst)
    if cap < 50000:
        continue
    big = max(lst, key=lambda t: t[0]["bbl_dia"] or 0)
    land = nearest_land(big[1], big[2])
    sf = site_fields(land)
    campos = sorted({re.sub(r"\(.*", "", s).strip().title() for p, _, _ in lst for s in (p.get("campos") or "").split(",") if s.strip()})
    items.append({"type": "platform", "name": big[0]["nome"].title() if len(lst) == 1 else f"{len(lst)} plataformas ({big[0]['nome'].title()} e outras)",
                  "x": round(big[1], 1), "y": round(big[2], 1), "cell": c, "value": round(cap),
                  "detail": ("Campos: " + ", ".join(campos[:4]) + ("…" if len(campos) > 4 else "")) if campos else "",
                  "state": sf["state"], "cbsa": None})
    nplat += 1
types.append({"id": "platform", "name": "Plataformas de petróleo", "category": "energy", "emoji": "🛢️", "icon": "r-platform", "color": "#3a4a5e",
              "unit": "bbl/dia", "description": "Unidades de produção da ANP somadas por hex, quando a capacidade de processamento de petróleo passa de 50 mil barris por dia (capacidade, não produção). Ficam no mar, no pré-sal e na Bacia de Campos.",
              "source": "anp_petroleo"})
for f in json.load(open(RN / "anp_refinarias.geojson", encoding="utf-8"))["features"]:
    p = f["properties"]
    x, y = P(*f["geometry"]["coordinates"][:2])
    c = nearest_land(x, y)
    sf = site_fields(c)
    items.append({"type": "refinery", "name": p["nome"].title(), "x": round(x, 1), "y": round(y, 1), "cell": c, "value": round(p.get("bpd") or 0),
                  "detail": f"{p.get('sigla') or ''} · {p.get('empresa', '').title()}".strip(" ·"), "state": sf["state"], "cbsa": sf["cbsa"]})
types.append({"id": "refinery", "name": "Refinaria", "category": "energy", "emoji": "🏭", "icon": "r-refinery", "color": "#6a5a4a", "unit": "bbl/dia",
              "description": "Todas as refinarias de petróleo autorizadas pela ANP, com a capacidade de refino em barris por dia.", "source": "anp_petroleo"})
eth = defaultdict(lambda: [0.0, 0, None, 0.0])
for f in json.load(open(RN / "anp_etanol.geojson", encoding="utf-8"))["features"]:
    p = f["properties"]
    x, y = P(*f["geometry"]["coordinates"][:2])
    c = nearest_land(x, y)
    e = eth[c]
    e[0] += p["m3_dia"] or 0
    e[1] += 1
    if (p["m3_dia"] or 0) > e[3]:
        e[2], e[3] = p["nome"].title(), p["m3_dia"] or 0
for c, (m3, n, big, _) in eth.items():
    if m3 < 2000:
        continue
    cx, cy = grid.center(*grid.col_row(c))
    sf = site_fields(c)
    items.append({"type": "ethanol", "name": big if n == 1 else f"{big} e mais {n - 1}", "x": round(cx, 1), "y": round(cy, 1), "cell": c,
                  "value": round(m3), "detail": f"{n} usina{'s' if n > 1 else ''} no hex", "state": sf["state"], "cbsa": sf["cbsa"]})
types.append({"id": "ethanol", "name": "Usinas de etanol", "category": "energy", "emoji": "⚗️", "icon": "r-ethanol", "color": "#4f8a3a", "unit": "m³/dia",
              "description": "Usinas de etanol autorizadas pela ANP somadas por hex, com 2.000 m³ por dia ou mais de capacidade no hex.", "source": "anp_petroleo"})
print(nplat, "hexes de plataformas;", sum(1 for i in items if i["type"] == "ethanol"), "hexes de etanol")

# resumo
summ_n = {t["id"]: {"count": 0, "value": 0, "unit": t["unit"]} for t in types}
summ_s = defaultdict(dict)
for it in items:
    summ_n[it["type"]]["count"] += 1
    summ_n[it["type"]]["value"] += it["value"] or 0
    if it.get("state"):
        s = summ_s[it["state"]].setdefault(it["type"], {"count": 0, "value": 0, "unit": summ_n[it["type"]]["unit"]})
        s["count"] += 1
        s["value"] += it["value"] or 0
res["summary"] = {"note": "Somas só dos locais mapeados (cada tipo tem seu limite mínimo): não são os totais do país.", "national": summ_n, "states": summ_s}
json.dump(res, open(WEB / "resources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(items), "recursos no total")

# --- maravilhas -------------------------------------------------------------------------------------------------
parks_src = open(RN / "parques_nacionais.mjs", encoding="utf-8").read()
park_coord = {}
for m in re.finditer(r'name: "([^"]+)".*?lat: (-?[\d.]+), lng: (-?[\d.]+)', parks_src):
    park_coord[m.group(1)] = (float(m.group(3)), float(m.group(2)))
PARKS_2024 = [  # ICMBio, visitação 2024 (via CNN Brasil, 2025); None = número não publicado na fonte
    ("Tijuca", "Parque Nacional da Tijuca", "forest", 4_600_000),
    ("Iguaçu", "Parque Nacional do Iguaçu", "canyon", 2_000_000),
    ("Jericoacoara", "Parque Nacional de Jericoacoara", "coast", 1_500_000),
    ("Serra da Bocaina", "Parque Nacional da Serra da Bocaina", "forest", None),
    ("Marinho de Fernando de Noronha", "Parque Nacional Marinho de Fernando de Noronha", "coast", 673_000),
    ("Lençóis Maranhenses", "Parque Nacional dos Lençóis Maranhenses", "desert", 440_000),
    ("Serra dos Órgãos", "Parque Nacional da Serra dos Órgãos", "peak", None),
    ("Ubajara", "Parque Nacional de Ubajara", "canyon", 238_300),
    ("Itatiaia", "Parque Nacional do Itatiaia", "peak", 204_800),
    ("Restinga de Jurubatiba", "Parque Nacional da Restinga de Jurubatiba", "coast", 200_200),
]
UNIS_2025 = [  # RUF 2025 (Folha), top 10; posição = sede do município do campus principal (Unesp: reitoria)
    ("USP", "Universidade de São Paulo", "3550308"), ("Unicamp", "Universidade Estadual de Campinas", "3509502"),
    ("UFRGS", "Universidade Federal do Rio Grande do Sul", "4314902"), ("UFMG", "Universidade Federal de Minas Gerais", "3106200"),
    ("UFRJ", "Universidade Federal do Rio de Janeiro", "3304557"), ("Unesp", "Universidade Estadual Paulista", "3550308"),
    ("UFSC", "Universidade Federal de Santa Catarina", "4205407"), ("UnB", "Universidade de Brasília", "5300108"),
    ("UFPR", "Universidade Federal do Paraná", "4106902"), ("UFSCar", "Universidade Federal de São Carlos", "3548906"),
]
UNESCO = [  # (id UNESCO, nome, ano, tipo, lon, lat, motivo); coordenadas do pacote UWHS (2014) ou aproximadas (depois de 2014)
    (124, "Centro Histórico de Ouro Preto", 1980, "cultural", -43.5056, -20.3889, "quarter"),
    (189, "Centro Histórico de Olinda", 1982, "cultural", -34.845, -8.0133, "quarter"),
    (275, "Ruínas de São Miguel das Missões", 1983, "cultural", -54.2658, -28.5433, "mission"),
    (309, "Centro Histórico de Salvador", 1985, "cultural", -38.5, -12.9667, "quarter"),
    (334, "Santuário do Bom Jesus de Congonhas", 1985, "cultural", -43.8578, -20.4997, "statue"),
    (445, "Brasília", 1987, "cultural", -47.9, -15.7833, "rotunda"),
    (606, "Parque Nacional Serra da Capivara", 1991, "cultural", -42.3333, -8.4167, "carved"),
    (821, "Centro Histórico de São Luís", 1997, "cultural", -44.3025, -2.5142, "quarter"),
    (890, "Centro Histórico de Diamantina", 1999, "cultural", -43.6, -18.2333, "quarter"),
    (892, "Reservas da Mata Atlântica da Costa do Descobrimento", 1999, "natural", -39.25, -16.5, "forest"),
    (893, "Reservas da Mata Atlântica do Sudeste", 1999, "natural", -48.0, -24.1667, "forest"),
    (993, "Centro Histórico da Cidade de Goiás", 2001, "cultural", -50.1334, -15.9333, "quarter"),
    (998, "Complexo de Conservação da Amazônia Central", 2000, "natural", -62.0083, -2.3333, "forest"),
    (999, "Área de Conservação do Pantanal", 2000, "natural", -57.3833, -17.7167, "coast"),
    (1035, "Áreas Protegidas do Cerrado: Chapada dos Veadeiros e Emas", 2001, "natural", -47.6846, -14.0057, "peak"),
    (1100, "Rio de Janeiro: Paisagens Cariocas entre a Montanha e o Mar", 2012, "cultural", -43.2114, -22.9519, "statue"),
    (1272, "Praça de São Francisco em São Cristóvão", 2010, "cultural", -37.21, -11.0161, "mission"),
    (1493, "Conjunto Moderno da Pampulha", 2016, "cultural", -43.97, -19.85, "rotunda"),
    (1548, "Sítio Arqueológico Cais do Valongo", 2017, "cultural", -43.186, -22.897, "memorial"),
    (1308, "Paraty e Ilha Grande: Cultura e Biodiversidade", 2019, "cultural", -44.72, -23.22, "quarter"),
    (1620, "Sítio Roberto Burle Marx", 2021, "cultural", -43.55, -23.02, "brickhall"),
    (None, "Cânion do Rio Peruaçu", 2025, "natural", -44.25, -15.10, "canyon"),
    (None, "Teatros da Amazônia (Teatro Amazonas e Theatro da Paz)", 2026, "cultural", -60.0234, -3.1303, "rotunda"),
    # Iguaçu (1986), Ilhas Atlânticas / Fernando de Noronha (2001) e Lençóis Maranhenses (2024) já entram como parques
]
wonders = []
used = Counter()
for rank, (short, name, motif, visits) in enumerate(PARKS_2024, 1):
    lon, lat = park_coord[short]
    x, y = P(lon, lat)
    c = nearest_land(x, y)
    sf = site_fields(c)
    wonders.append({"id": f"pn-{rank}", "name": name, "short": short.replace("Marinho de ", ""), "kind": "natural", "rule": "national_park", "rank": rank,
                    "metrics": {"visits": visits, "year": 2024, "area_km2": None, "unit_type": "Parque Nacional"},
                    "x": round(x, 1), "y": round(y, 1), "cell": c, "cells": None, "county": sf["county"], "cbsa": sf["cbsa"],
                    "state": sf["state"], "curated": False, "motif": motif})
for rank, (sigla, name, cod) in enumerate(UNIS_2025, 1):
    lon, lat, _ = seat[cod]
    x, y = P(lon, lat)
    c = nearest_land(x, y)
    sf = site_fields(c)
    wonders.append({"id": f"ruf-{sigla.lower()}", "name": name, "short": sigla, "kind": "university", "rule": "research_university", "rank": rank,
                    "metrics": {"ruf_rank": rank, "year": 2025, "rd_usd": None, "federal_usd": None, "enrollment": None, "enrollment_year": None},
                    "x": round(x, 1), "y": round(y, 1), "cell": c, "cells": None, "county": sf["county"], "cbsa": sf["cbsa"],
                    "state": sf["state"], "curated": False})
for k, (ref, name, year, cat, lon, lat, motif) in enumerate(sorted(UNESCO, key=lambda t: t[1]), 1):
    x, y = P(lon, lat)
    c = nearest_land(x, y)
    sf = site_fields(c)
    wonders.append({"id": f"whs-{ref or k}", "name": name, "short": name.split(":")[0], "kind": "natural" if cat == "natural" else "landmark",
                    "rule": "unesco", "rank": k, "metrics": {"inscribed": year, "category": cat, "unesco_ref": ref},
                    "x": round(x, 1), "y": round(y, 1), "cell": c, "cells": None, "county": sf["county"], "cbsa": sf["cbsa"],
                    "state": sf["state"], "curated": True, "motif": motif})
doc = {
    "version": 1,
    "vintage": {"parks": "ICMBio, visitação 2024", "universities": "Ranking Universitário Folha (RUF) 2025", "unesco": "Lista do Patrimônio Mundial, julho de 2026"},
    "sources": ["icmbio_visitacao", "ruf", "unesco"],
    "rules": [
        {"id": "national_park", "kind": "natural", "kinds": ["natural"], "year": 2024,
         "text": "Os 10 parques nacionais mais visitados em 2024 segundo o ICMBio (Tijuca, Iguaçu e Jericoacoara lideraram de novo em 2025). Duas posições não têm número publicado na fonte. Posição: centro aproximado do parque."},
        {"id": "research_university", "kind": "university", "year": 2025,
         "text": "As 10 primeiras do Ranking Universitário Folha 2025. Posição: sede do município do campus principal (a Unesp, que tem campi em 24 cidades, fica na reitoria, em São Paulo)."},
        {"id": "unesco", "kind": "landmark", "curated": True,
         "text": "Patrimônios mundiais da UNESCO no Brasil (26 em julho de 2026); Iguaçu, Fernando de Noronha e Lençóis Maranhenses aparecem como parques. Coordenadas do pacote UWHS (até 2014) e aproximadas para os inscritos depois."},
    ],
    "national": {"park_visits": 13_600_000, "park_visits_year": 2025, "unesco_sites": 26},
    "wonders": wonders,
}
json.dump(doc, open(WEB / "wonders.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(wonders), "maravilhas")

# --- lentes do MapBiomas 2024 -----------------------------------------------------------------------------------
mb = json.load(open(RN / "mapbiomas_mun_2024.json", encoding="utf-8"))
lens_doc = json.load(open(WEB / "lenses.json"))
lens_doc["lenses"] = [l for l in lens_doc["lenses"] if l["id"] not in {"native_veg", "pasture_mb", "agriculture_mb"}]
us_ramps = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}
tot_area = spread({cod: sum(v.values()) for cod, v in mb["mun"].items()})
for key, lid, name, emoji, icon, ramp, desc in (
        ("natural", "native_veg", "Vegetação nativa", "🌳", "l-forest", "forest", "floresta, savana, campo e mangue nativos"),
        ("past", "pasture_mb", "Pastagem", "🐄", "l-farmland", "farmland", "pastagem"),
        ("agri", "agriculture_mb", "Agricultura", "🌱", "l-farmland", "homeownership", "lavouras temporárias e perenes, silvicultura")):
    part = spread({cod: v.get(key, 0) for cod, v in mb["mun"].items()})
    vals = [round(part[i] / tot_area[i], 3) if owner[i] >= 0 and tot_area[i] > 0 else None for i in range(grid.size)]
    lens_doc["lenses"].append({"id": lid, "group": "land", "name": f"{name} (MapBiomas)", "icon": icon, "emoji": emoji, "unit": "da área",
                               "format": "pct", "scale": "linear", "higher_is": "neutral", "source": "mapbiomas", "ramp": us_ramps[ramp],
                               "domain": [0, 1], "description": f"Parcela da área dos municípios do hex coberta por {desc} em {mb['ano']} (MapBiomas, coleção {mb['colecao']}, estatísticas por município). Mais recente que a camada de cobertura do terreno (MODIS 2019).",
                               "values": vals})
json.dump(lens_doc, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

# --- fontes ------------------------------------------------------------------------------------------------------
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {"ibge_pam", "anp_petroleo", "mapbiomas", "icmbio_visitacao", "ruf", "unesco"}]
src += [
    {"id": "ibge_pam", "title": "Produção Agrícola Municipal 2025 (área plantada)", "publisher": "IBGE, SIDRA 1612 e 1613 (agregado por rschapo/pam-dashboard)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/agricultura-e-pecuaria/9117-producao-agricola-municipal-culturas-temporarias-e-permanentes.html",
     "license": "Dados públicos do IBGE", "vintage": f"PAM {pam['ano_pam']}", "description": "Área plantada por município e cultura: soja, milho, cana, café e algodão viram recursos nos hexes onde ocupam mais área.",
     "used_for": ["Recursos agrícolas"], "files": [fileinfo("pam_grupos_2025.json", f"{GH}/rschapo/pam-dashboard/fe56c1d95c6c0ae3f184395a12d4f0a8014006ad/public/data/pam_grupos.json")]},
    {"id": "mapbiomas", "title": f"MapBiomas coleção {mb['colecao']}: cobertura e uso da terra por município, {mb['ano']}", "publisher": "MapBiomas (agregado por rschapo/pam-dashboard)",
     "homepage": "https://brasil.mapbiomas.org/", "license": "CC BY 4.0", "vintage": str(mb["ano"]),
     "description": "Área de vegetação nativa, pastagem, agricultura, área urbana e água de cada município.",
     "used_for": ["Lentes de vegetação nativa, pastagem e agricultura"], "files": [fileinfo("mapbiomas_mun_2024.json", f"{GH}/rschapo/pam-dashboard/fe56c1d95c6c0ae3f184395a12d4f0a8014006ad/public/data/mapbiomas_mun.json")]},
    {"id": "anp_petroleo", "title": "Unidades de produção, refinarias e usinas de etanol", "publisher": "ANP (geoserviços), via rafapolo/petroleo",
     "homepage": "https://rafapolo.github.io/petroleo/", "license": "Dados públicos da ANP", "vintage": "unidades de produção com campos atendidos até 31/12/2024",
     "description": "Posição e capacidade das plataformas (barris por dia de processamento), das refinarias (barris por dia de refino) e das usinas de etanol (m³ por dia). Campos de produção em terra e a produção real por campo não estão aqui.",
     "used_for": ["Recursos de petróleo e etanol"],
     "files": [fileinfo("anp_plataformas.geojson", f"{GH}/rafapolo/petroleo/264512ac0b57bea9cf0ab4a01bf19389e1e36f01/dados/plataformas.928ed7f1.geojson"),
               fileinfo("anp_refinarias.geojson", f"{GH}/rafapolo/petroleo/264512ac0b57bea9cf0ab4a01bf19389e1e36f01/dados/refinarias.7e18b1f3.geojson"),
               fileinfo("anp_etanol.geojson", f"{GH}/rafapolo/petroleo/264512ac0b57bea9cf0ab4a01bf19389e1e36f01/dados/etanol.e7e03299.geojson")]},
    {"id": "icmbio_visitacao", "title": "Visitação nos parques nacionais, 2024", "publisher": "ICMBio (divulgado pela CNN Brasil); coordenadas de chicomcastro/parques-nacionais-brasileiros",
     "homepage": "https://www.cnnbrasil.com.br/viagemegastronomia/viagem/conheca-os-10-parques-nacionais-mais-visitados-do-brasil/", "license": "Dados públicos do ICMBio", "vintage": "2024",
     "description": "Os 10 parques nacionais mais visitados em 2024. O ICMBio já publicou 2025 (13,6 milhões de visitas nos parques), mas sem o ranking completo por parque nas fontes acessíveis.",
     "used_for": ["Maravilhas naturais"], "files": [fileinfo("parques_nacionais.mjs", f"{GH}/chicomcastro/parques-nacionais-brasileiros/68a8b4ff8fafe0e27c68c88eee5cccf9885d265e/src/parks-data.mjs")]},
    {"id": "ruf", "title": "Ranking Universitário Folha 2025", "publisher": "Folha de S.Paulo (top 10 conforme gazetasp.com.br)",
     "homepage": "https://ruf.folha.uol.com.br/", "license": "Citação do ranking publicado", "vintage": "2025",
     "description": "As 10 universidades mais bem colocadas no ranking geral.", "used_for": ["Maravilhas: grandes universidades"], "files": []},
    {"id": "unesco", "title": "Lista do Patrimônio Mundial (Brasil)", "publisher": "UNESCO; coordenadas do pacote R UWHS (rich-iannone/UWHS, auditoria de 2014)",
     "homepage": "https://whc.unesco.org/en/statesparties/br", "license": "Dados públicos da UNESCO", "vintage": "julho de 2026 (26 sítios)",
     "description": "Os 26 patrimônios mundiais do Brasil, incluindo os inscritos depois de 2014 (Pampulha 2016, Cais do Valongo 2017, Paraty e Ilha Grande 2019, Sítio Burle Marx 2021, Lençóis Maranhenses 2024, Peruaçu 2025 e Teatros da Amazônia 2026).",
     "used_for": ["Maravilhas: marcos e sítios naturais"], "files": []},
]
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print("ok")
