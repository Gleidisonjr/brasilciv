"""Brasil: melhorias dos hexes (rodovias e ferrovias da Natural Earth 1:10m, portos e aeroportos) → infrastructure.json.

Usa a mesma rasterização do usaciv (pipeline/build/infrastructure.py): cada linha é amostrada a cada 4 km e vira
ligações entre hexes vizinhos. Rodovias: tipo "Major Highway" ou escala ≤ 4 = principal; outras com escala ≤ 6 =
secundária. Ferrovias: escala ≤ 5 = principal, ≤ 7 = secundária. Portos e aeroportos: os da Natural Earth 1:10m
no Brasil, ordenados pela escala do mapa (não há tonelagem nem passageiros nesta fonte).
"""

from __future__ import annotations

import json
import pickle
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from pipeline.build.infrastructure import sample_cells, links_of  # noqa: E402
from world_br import Albers, MapProj, UF  # noqa: E402

RAW = ROOT / "raw"
WEB = ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
pj = W["proj"]
proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])
owner = W["owner"]
cities = json.load(open(WEB / "cities.json"))
city_of = {}
for c in cities:
    for g in c["counties"]:
        city_of.setdefault(g, c["id"])


def P(lon, lat):
    x, y = proj(lon, lat)
    return float(x), float(y)


def lines_of(f):
    g = f["geometry"]
    if not g:
        return []
    return [g["coordinates"]] if g["type"] == "LineString" else g["coordinates"]


def in_box(line):
    return any(-76 < lon < -33 and -35 < lat < 7 for lon, lat in line)


cls_of = defaultdict(lambda: 9)
names = defaultdict(Counter)
for f in json.load(open(RAW / "ne_10m_roads.json"))["features"]:
    p = f["properties"]
    sr = p.get("scalerank") if p.get("scalerank") is not None else 99
    major = p.get("type") == "Major Highway" or sr <= 4
    if not (major or sr <= 6) or p.get("type") == "Ferry Route":
        continue
    cls = 0 if major else 1
    for line in lines_of(f):
        if not in_box(line):
            continue
        for run in sample_cells(grid, [P(*c[:2]) for c in line]):
            for a, b in links_of(grid, run):
                if owner[a] < 0 or owner[b] < 0:
                    continue  # só dentro do Brasil
                if cls < cls_of[(a, b)]:
                    cls_of[(a, b)] = cls
                    names[(a, b)].clear()
                nm = p.get("name")
                if cls == cls_of[(a, b)] and nm:
                    names[(a, b)][nm] += 1
roads = [[a, b, c, (names[(a, b)].most_common(1)[0][0] if names[(a, b)] else None)] for (a, b), c in sorted(cls_of.items())]

tier_of = {}
for f in json.load(open(RAW / "ne_10m_railroads.json"))["features"]:
    sr = f["properties"].get("scalerank") or 99
    if sr > 7:
        continue
    tier = 0 if sr <= 5 else 1
    for line in lines_of(f):
        if not in_box(line):
            continue
        for run in sample_cells(grid, [P(*c[:2]) for c in line]):
            for a, b in links_of(grid, run):
                if owner[a] < 0 or owner[b] < 0:
                    continue
                tier_of[(a, b)] = min(tier, tier_of.get((a, b), 9))
rail = [[a, b, t] for (a, b), t in sorted(tier_of.items())]


def site(lon, lat):
    x, y = P(lon, lat)
    c = grid.cell_at(x, y)
    if c < 0 or owner[c] < 0:
        best, bd = -1, 1e18
        for n in range(grid.size):
            if owner[n] < 0:
                continue
            cx, cy = grid.center(*grid.col_row(n))
            d = (cx - x) ** 2 + (cy - y) ** 2
            if d < bd:
                best, bd = n, d
        if bd > (2.5 * 2 * grid.radius) ** 2:
            return None
        c = best
    mun = W["mun_ids"][W["county"][c]] if W["county"][c] >= 0 else None
    return {"x": round(x, 1), "y": round(y, 1), "cell": c, "county": mun, "cbsa": city_of.get(mun) if mun else None,
            "state": UF[W["states"][owner[c]]][0]}


ports = []
for f in json.load(open(RAW / "ne_10m_ports.json"))["features"]:
    lon, lat = f["geometry"]["coordinates"][:2]
    if not (-76 < lon < -33 and -35 < lat < 7):
        continue
    s = site(lon, lat)
    if not s or s["state"] is None:
        continue
    p = f["properties"]
    ports.append({"id": str(p.get("ne_id")), "name": p.get("name"), "type": "coastal", "sr": p.get("scalerank") or 9,
                  "natl": p.get("natlscale") or 0, "tons": None, "domestic": None, "foreign": None, "imports": None,
                  "exports": None, "year": None, **s})
ports.sort(key=lambda p: (p["sr"], -p["natl"], p["name"]))
for k, p in enumerate(ports, 1):
    p["rank"] = k
    del p["sr"], p["natl"]

airports = []
for f in json.load(open(RAW / "ne_10m_airports.json"))["features"]:
    lon, lat = f["geometry"]["coordinates"][:2]
    if not (-76 < lon < -33 and -35 < lat < 7):
        continue
    s = site(lon, lat)
    if not s:
        continue
    p = f["properties"]
    if p.get("type") == "military":
        continue
    nm = p.get("name_pt") or p.get("name")
    airports.append({"id": p.get("iata_code") or p.get("abbrev") or str(p.get("ne_id")), "name": nm,
                     "city": None, "hub": "L" if (p.get("scalerank") or 9) <= 3 else "M" if (p.get("scalerank") or 9) <= 6 else "S",
                     "enplanements": None, "enplanements_prev": None, "cargo_lbs": None, "year": None, "sr": p.get("scalerank") or 9, **s})
airports.sort(key=lambda a: (a["sr"], a["name"]))
for a in airports:
    del a["sr"]

doc = {
    "version": 1,
    "vintage": {"roads": "Natural Earth 1:10m", "rail": "Natural Earth 1:10m", "ports": "Natural Earth 1:10m", "airports": "Natural Earth 1:10m"},
    "sources": ["natural_earth_infra"],
    "rules": {
        "roads": "Rodovias da Natural Earth 1:10m: 'Major Highway' ou escala ≤ 4 são principais; as outras até a escala 6 são secundárias. É arte de mapa, não estatística.",
        "rail": "Ferrovias da Natural Earth 1:10m: escala ≤ 5 é linha principal, 6 e 7 secundária.",
        "ports": "Portos da Natural Earth 1:10m no Brasil, ordenados pela escala do mapa (sem dados de carga).",
        "airports": "Aeroportos civis da Natural Earth 1:10m no Brasil; escala ≤ 3 conta como grande, ≤ 6 médio (sem dados de passageiros).",
    },
    "road_classes": [{"id": "interstate", "name": "Rodovia principal"}, {"id": "major", "name": "Rodovia secundária"}],
    "rail_tiers": [{"id": "main", "name": "Linha principal"}, {"id": "secondary", "name": "Linha secundária"}],
    "hubs": {"L": "Aeroporto grande", "M": "Aeroporto médio", "S": "Aeroporto pequeno", "N": "Aeroporto"},
    "roads": roads, "rail": rail, "ports": ports, "airports": airports,
}
json.dump(doc, open(WEB / "infrastructure.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(len(roads), "ligações de rodovia;", len(rail), "de ferrovia;", len(ports), "portos;", len(airports), "aeroportos;",
      (WEB / "infrastructure.json").stat().st_size // 1024, "kB")
