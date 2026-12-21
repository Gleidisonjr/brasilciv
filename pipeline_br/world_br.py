"""Brasil: o mapa (grade hexagonal, terra/água, relevo, cobertura, estados, municípios, rios).

Escreve web/data/world.json no contrato v2 do usaciv (docs/DATA_CONTRACTS.md) e salva
pipeline_br/_cache/world.pkl com o que os outros passos precisam (amostras por hex).

Fontes (pasta raw/):
  municipios.geojson  limites municipais (tbrugz/geodata-br, malha IBGE)
  ne_50m_admin_0_countries.geojson, ne_10m_lakes.geojson, ne_10m_rivers_lake_centerlines.geojson  (Natural Earth)
  etopo10_bed_g_i2.bin  ETOPO1 reamostrado a 10' (g2e/etopo10)
  MCD12C1_2019.tif      MODIS IGBP 0,05° 2019
"""

from __future__ import annotations

import json
import math
import pickle
import sys
from collections import Counter
from pathlib import Path

import numpy as np
import tifffile
from shapely import STRtree, points as shp_points
from shapely.geometry import shape as shp_shape
from shapely.ops import transform as shp_transform

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.core.hexgrid import SQRT3, HexGrid  # noqa: E402
from pipeline.build.world import (  # noqa: E402
    classify_relief, is_valley_floor, clip_polyline, land_runs, join_lines, simplify, majority, hex_lattice,
)

RAW = ROOT / "raw"
WEB = ROOT / "web" / "data"
CACHE = ROOT / "pipeline_br" / "_cache"
CACHE.mkdir(exist_ok=True)

HEX_RADIUS_KM = 25.0
MARGIN_KM = 200.0
WATER, FOREIGN = -1, -2
LAND, OCEAN, COAST, LAKE = range(4)
COAST_DEPTH_M = -200
TIDAL_SEA_SHARE = 0.5
LAND_MIN_ALT_M = -100
FLAT, HILLS, MOUNTAINS, PEAKS = range(4)
LATTICE_KM = 4.0

UF = {  # código IBGE → (sigla, nome)
    "11": ("RO", "Rondônia"), "12": ("AC", "Acre"), "13": ("AM", "Amazonas"), "14": ("RR", "Roraima"), "15": ("PA", "Pará"),
    "16": ("AP", "Amapá"), "17": ("TO", "Tocantins"), "21": ("MA", "Maranhão"), "22": ("PI", "Piauí"), "23": ("CE", "Ceará"),
    "24": ("RN", "Rio Grande do Norte"), "25": ("PB", "Paraíba"), "26": ("PE", "Pernambuco"), "27": ("AL", "Alagoas"),
    "28": ("SE", "Sergipe"), "29": ("BA", "Bahia"), "31": ("MG", "Minas Gerais"), "32": ("ES", "Espírito Santo"),
    "33": ("RJ", "Rio de Janeiro"), "35": ("SP", "São Paulo"), "41": ("PR", "Paraná"), "42": ("SC", "Santa Catarina"),
    "43": ("RS", "Rio Grande do Sul"), "50": ("MS", "Mato Grosso do Sul"), "51": ("MT", "Mato Grosso"), "52": ("GO", "Goiás"),
    "53": ("DF", "Distrito Federal"),
}


# --- projeção: Albers equivalente do IBGE para o Brasil ---------------------------------------------------------------
class Albers:
    R = 6371.0088

    def __init__(self, lat1=-2.0, lat2=-22.0, lat0=-12.0, lon0=-54.0):
        self.params = {"lat1": lat1, "lat2": lat2, "lat0": lat0, "lon0": lon0}
        p1, p2, p0 = map(math.radians, (lat1, lat2, lat0))
        self.lon0 = math.radians(lon0)
        self.n = (math.sin(p1) + math.sin(p2)) / 2
        self.c = math.cos(p1) ** 2 + 2 * self.n * math.sin(p1)
        self.rho0 = self.R * math.sqrt(self.c - 2 * self.n * math.sin(p0)) / self.n

    def fwd(self, lon, lat):
        lon, lat = np.asarray(lon, float), np.asarray(lat, float)
        rho = self.R * np.sqrt(self.c - 2 * self.n * np.sin(np.radians(lat))) / self.n
        th = self.n * (np.radians(lon) - self.lon0)
        return rho * np.sin(th), self.rho0 - rho * np.cos(th)

    def inv(self, x, y):
        x, y = np.asarray(x, float), np.asarray(y, float)
        dy = self.rho0 - y
        rho = np.hypot(x, dy) * np.sign(self.n)
        th = np.arctan2(x * np.sign(self.n), dy * np.sign(self.n))
        s = (self.c - (rho * self.n / self.R) ** 2) / (2 * self.n)
        return np.degrees(self.lon0 + th / self.n), np.degrees(np.arcsin(np.clip(s, -1, 1)))


class MapProj:
    def __init__(self, alb: Albers, min_x, max_y, margin):
        self.a, self.min_x, self.max_y, self.margin = alb, min_x, max_y, margin

    def __call__(self, lon, lat):
        x, y = self.a.fwd(lon, lat)
        return x - self.min_x + self.margin, self.max_y - y + self.margin

    def inverse(self, x, y):
        return self.a.inv(np.asarray(x) + self.min_x - self.margin, self.max_y + self.margin - np.asarray(y))

    def to_dict(self):
        return {"min_x": self.min_x, "max_y": self.max_y, "margin": self.margin, "albers": self.a.params}


def load_geo(name):
    return json.load(open(RAW / name, encoding="utf-8"))["features"]


MALHA_2025 = ROOT / "raw_ambiente" / "malha_municipios_2025.geojson"
LAGOAS = {"4300001", "4300002"}  # Lagoa dos Patos e Lagoa Mirim: "municípios" de água na malha do IBGE


def load_muns():
    """Malha municipal: a do IBGE 2025 (raw_ambiente/, coletada pelo Actions) se existir; senão a de 2010 (raw/)."""
    if MALHA_2025.exists():
        feats = json.load(open(MALHA_2025, encoding="utf-8"))["features"]
        out = []
        for f in feats:
            p = f["properties"]
            if p["CD_MUN"] in LAGOAS:
                continue
            out.append({"type": "Feature", "geometry": f["geometry"],
                        "properties": {"id": p["CD_MUN"], "name": p["NM_MUN"], "description": p["NM_MUN"]}})
        print(f"malha IBGE 2025: {len(out)} municípios")
        return out
    return load_geo("municipios.geojson")


def main():
    alb = Albers()
    muns = load_muns()
    muns.sort(key=lambda f: f["properties"]["id"])
    geoms_ll = [shp_shape(f["geometry"]).buffer(0) for f in muns]
    # extensão: Brasil inteiro (exceto Trindade e Martim Vaz)
    xs, ys = [], []
    for g in geoms_ll:
        x0, y0, x1, y1 = g.bounds
        if x0 < -34.0 and g.area > 0:
            for lon, lat in ((x0, y0), (x0, y1), (x1, y0), (x1, y1)):
                X, Y = alb.fwd(lon, lat)
                xs.append(float(X)); ys.append(float(Y))
    # contorno real (não só bboxes): projetar exteriores
    xs, ys = [], []
    for g in geoms_ll:
        for poly in getattr(g, "geoms", [g]):  # por parte: Trindade (parte de Vitória na malha 2025) fica de fora
            if poly.bounds[0] < -34.0:
                c = np.asarray(poly.exterior.coords)
                X, Y = alb.fwd(c[:, 0], c[:, 1])
                xs += [X.min(), X.max()]; ys += [Y.min(), Y.max()]
    proj = MapProj(alb, min(xs), max(ys), MARGIN_KM)
    width = max(xs) - min(xs) + 2 * MARGIN_KM
    height = max(ys) - min(ys) + 2 * MARGIN_KM
    grid = HexGrid.covering(width, height, HEX_RADIUS_KM)
    print(f"grade {grid.cols}×{grid.rows} = {grid.size} hexes; {width:.0f}×{height:.0f} km")

    def P(g):
        return shp_transform(lambda x, y, z=None: proj(x, y), g)  # noqa

    mun_geoms = [P(g) for g in geoms_ll]
    mun_ids = [f["properties"]["id"] for f in muns]
    mun_names = [f["properties"]["name"] for f in muns]
    mun_area = [g.area for g in mun_geoms]
    mun_tree = STRtree(mun_geoms)

    states = sorted({i[:2] for i in mun_ids}, key=lambda c: UF[c][1])
    st_index = {c: k for k, c in enumerate(states)}
    mun_state = [st_index[i[:2]] for i in mun_ids]

    countries = [f for f in load_geo("ne_50m_admin_0_countries.geojson") if f["properties"].get("ADM0_A3") != "BRA"]
    cx0, cy0 = proj.inverse(0, 0)
    cx1, cy1 = proj.inverse(width, height)
    lon_min, lon_max = min(cx0, cx1) - 15, max(cx0, cx1) + 15
    fgeoms = []
    for f in countries:
        g = shp_shape(f["geometry"]).buffer(0)
        b = g.bounds
        if b[2] < lon_min or b[0] > lon_max or b[1] > 20 or b[3] < -45:
            continue
        fgeoms.append(P(g))
    f_tree = STRtree(fgeoms)
    lakes = []
    for f in load_geo("ne_10m_lakes.geojson"):
        g = shp_shape(f["geometry"]).buffer(0)
        b = g.bounds
        if -80 < b[0] < -30 and -40 < b[1] < 10:
            lakes.append(P(g))
    l_tree = STRtree(lakes) if lakes else None

    def locate(tree, pts):
        """índice do polígono que contém cada ponto, ou -1."""
        out = np.full(len(pts), -1, int)
        if tree is None or not len(pts):
            return out
        geoms = shp_points(np.asarray(pts))
        a, b = tree.query(geoms, predicate="within")
        out[a] = b
        return out

    # --- 7 amostras por hex ----------------------------------------------------------------------------------
    offs = [(0.0, 0.0)] + [(0.6 * HEX_RADIUS_KM * math.cos(math.radians(60 * k - 30)),
                            0.6 * HEX_RADIUS_KM * math.sin(math.radians(60 * k - 30))) for k in range(6)]
    centers = np.array([grid.center(*grid.col_row(i)) for i in range(grid.size)])
    samp = np.repeat(centers, 7, axis=0) + np.tile(np.array(offs), (grid.size, 1))
    s_lake = locate(l_tree, samp)
    s_mun = locate(mun_tree, samp)
    s_for = locate(f_tree, samp)
    print("amostras localizadas")

    # --- elevação (ETOPO1 10') reamostrada em grade de 2,5' por interpolação bilinear ----------------------
    et = np.fromfile(RAW / "etopo10_bed_g_i2.bin", dtype="<i2").reshape(1081, 2161).astype(np.float32)
    lat_n, lat_s = math.ceil(float(max(cy0, cy1)) + 1), math.floor(float(min(cy0, cy1)) - 1)
    step = 1 / 24
    glat = np.arange(lat_s, lat_n, step)
    glon = np.arange(lon_min + 10, lon_max - 10, step)
    LON, LAT = np.meshgrid(glon, glat)
    fr = (90 - LAT) * 6
    fc = (LON + 180) * 6
    r0 = np.floor(fr).astype(int); c0 = np.floor(fc).astype(int)
    tr, tc = fr - r0, fc - c0
    alt = (et[r0, c0] * (1 - tr) * (1 - tc) + et[r0 + 1, c0] * tr * (1 - tc)
           + et[r0, c0 + 1] * (1 - tr) * tc + et[r0 + 1, c0 + 1] * tr * tc).ravel()
    ex, ey = proj(LON.ravel(), LAT.ravel())
    keep = (ex >= 0) & (ey >= 0) & (ex < width + 50) & (ey < height + 50)
    ex, ey, alt = ex[keep], ey[keep], alt[keep]
    cells = np.array([grid.cell_at(x, y) for x, y in zip(ex, ey)])
    ok = cells >= 0
    cells, alt = cells[ok], alt[ok]
    print(f"{len(alt)} amostras de elevação")
    n_all = np.bincount(cells, minlength=grid.size)
    s_all = np.bincount(cells, weights=alt, minlength=grid.size)
    q_all = np.bincount(cells, weights=alt * alt, minlength=grid.size)
    landm = alt >= LAND_MIN_ALT_M
    n_land = np.bincount(cells[landm], minlength=grid.size)
    s_land = np.bincount(cells[landm], weights=alt[landm], minlength=grid.size)
    q_land = np.bincount(cells[landm], weights=alt[landm] ** 2, minlength=grid.size)
    belowm = alt < 0
    n_below = np.bincount(cells[belowm], minlength=grid.size)
    s_below = np.bincount(cells[belowm], weights=alt[belowm], minlength=grid.size)
    samples_land = [[] for _ in range(grid.size)]
    for c, a in zip(cells[landm], alt[landm]):
        samples_land[c].append(float(a))

    def ms(n, s, q, i):
        if not n[i]:
            return None, None
        m = s[i] / n[i]
        return m, math.sqrt(max(0.0, q[i] / n[i] - m * m))

    # --- dono do hex --------------------------------------------------------------------------------------------
    owner = [WATER] * grid.size
    water = [OCEAN] * grid.size
    for i in range(grid.size):
        kinds = []
        for k in range(7):
            j = i * 7 + k
            if s_lake[j] >= 0:
                kinds.append("lake")
            elif s_mun[j] >= 0:
                kinds.append(mun_state[s_mun[j]])
            elif s_for[j] >= 0:
                kinds.append(FOREIGN)
            else:
                kinds.append("sea")
        land = [k for k in kinds if not isinstance(k, str)]
        m_all, _ = ms(n_all, s_all, q_all, i)
        sea_share = n_below[i] / n_all[i] if n_all[i] else 0
        tidal = kinds[0] == "sea" and m_all is not None and (m_all <= 0 or sea_share >= TIDAL_SEA_SHARE)
        if len(land) * 2 > len(kinds) and not tidal:
            br = [k for k in land if k >= 0]
            nf = len(land) - len(br)
            if len(br) > nf or (len(br) == nf and kinds[0] != FOREIGN):
                owner[i] = majority(br, kinds[0])
            else:
                owner[i] = FOREIGN
            water[i] = LAND
        else:
            wet = [k for k in kinds if isinstance(k, str)]
            above = m_all is not None and m_all > 0
            lakeish = "lake" in wet and (above or majority(wet, kinds[0] if kinds[0] in wet else "lake") == "lake")
            water[i] = LAKE if lakeish else OCEAN
    slivers = []
    for i in range(grid.size):
        if water[i] != OCEAN:
            continue
        m, _ = ms(n_all, s_all, q_all, i)
        nb = [owner[j] for j in grid.neighbours(i) if water[j] == LAND]
        border = FOREIGN in nb and any(o >= 0 for o in nb)
        sea_share = n_below[i] / n_all[i] if n_all[i] else 0
        if m is not None and m > 0 and sea_share < TIDAL_SEA_SHARE and (len(nb) >= 4 or border):
            slivers.append((i, Counter(nb).most_common(1)[0][0]))
    for i, o in slivers:
        owner[i], water[i] = o, LAND
    print(f"{sum(o >= 0 for o in owner)} hexes brasileiros, {len(slivers)} correções de borda")

    # --- município do hex (amostra central, no mesmo estado) --------------------------------------------------
    county = [-1] * grid.size
    county_samples = [[] for _ in range(grid.size)]
    for i in range(grid.size):
        if owner[i] >= 0:
            county_samples[i] = [int(s_mun[i * 7 + k]) for k in range(7)]
    for i in range(grid.size):
        smp = county_samples[i]
        if smp and max(smp) < 0:
            nb = [k for j in grid.neighbours(i) if owner[j] == owner[i] for k in county_samples[j] if k >= 0]
            if nb:
                smp[0] = Counter(nb).most_common(1)[0][0]
        valid = [k for k in smp if k >= 0]
        if not valid:
            continue
        same = [k for k in valid if mun_state[k] == owner[i]]
        pool = same or valid
        county[i] = smp[0] if smp[0] in pool else Counter(pool).most_common(1)[0][0]

    # --- elevação e relevo ------------------------------------------------------------------------------------
    elev = [0] * grid.size
    elev_max = [0] * grid.size
    relief = [FLAT] * grid.size
    for i in range(grid.size):
        if water[i] == LAND:
            m, sd = ms(n_land, s_land, q_land, i)
            if m is None:
                m, sd = ms(n_all, s_all, q_all, i)
                m = None if m is None else max(m, 0.0)
            if m is None:
                continue
            elev[i] = round(m)
            # a grade de 10' suaviza o relevo: desvio-padrão escalado para os limiares do ETOPO1 (fator 1,6)
            relief[i] = classify_relief(max(m, 0.0), sd * 1.6)
            if relief[i] in (HILLS, MOUNTAINS) and is_valley_floor(samples_land[i]):
                relief[i] -= 1
            if samples_land[i]:
                elev_max[i] = max(0, round(max(samples_land[i])))
        else:
            m, _ = ms(n_all, s_all, q_all, i)
            if m is None:
                elev[i] = -4000
            elif water[i] != LAKE and n_below[i]:
                elev[i] = round(s_below[i] / n_below[i])
            else:
                elev[i] = min(round(m), 0)
            if water[i] == OCEAN:
                near = any(water[j] == LAND for j in grid.neighbours(i))
                water[i] = COAST if near or elev[i] > COAST_DEPTH_M else OCEAN
    print("relevo:", Counter(relief[i] for i in range(grid.size) if owner[i] >= 0))

    # --- treliça de 4 km por hex: cobertura (MODIS IGBP), município e clima ------------------------------------
    lat_off = np.array(hex_lattice(HEX_RADIUS_KM, LATTICE_KM))
    land_cells = [i for i in range(grid.size) if owner[i] >= 0 or owner[i] == FOREIGN]
    pts = (centers[land_cells][:, None, :] + lat_off[None, :, :]).reshape(-1, 2)
    plon, plat = proj.inverse(pts[:, 0], pts[:, 1])
    igbp = tifffile.imread(RAW / "MCD12C1_2019.tif")
    rr = np.clip(((90 - plat) / 0.05).astype(int), 0, igbp.shape[0] - 1)
    cc = np.clip(((plon + 180) / 0.05).astype(int), 0, igbp.shape[1] - 1)
    cls = igbp[rr, cc].reshape(len(land_cells), len(lat_off))
    kg = tifffile.imread(RAW / "KG_simplified_uint8.tif")
    kr = np.clip(((90 - plat) / (180 / kg.shape[0])).astype(int), 0, kg.shape[0] - 1)
    kc = np.clip(((plon + 180) / (360 / kg.shape[1])).astype(int), 0, kg.shape[1] - 1)
    kcls = kg[kr, kc].reshape(len(land_cells), len(lat_off))
    lmun = locate(mun_tree, pts).reshape(len(land_cells), len(lat_off))
    print(f"{len(lat_off)} pontos de treliça por hex")

    # biomas (para separar savana do Cerrado de caatinga e de mata)
    bio_names = {"AMZ": "Amazônia", "CER": "Cerrado", "CAAT": "Caatinga", "MAT": "Mata Atlântica", "PMP": "Pampa", "PTN": "Pantanal"}
    bio_geoms, bio_keys = [], []
    for k in bio_names:
        bio_geoms.append(P(shp_shape(json.load(open(RAW / f"bioma_{k}.json"))["geometry"]).buffer(0)))
        bio_keys.append(k)
    b_tree = STRtree(bio_geoms)
    cbio = locate(b_tree, centers)

    # IGBP → grupos
    # 1 ENF 2 EBF 3 DNF 4 DBF 5 MF 6 arbustiva fechada 7 arbustiva aberta 8 savana arborizada 9 savana 10 campo
    # 11 área úmida 12 lavoura 13 urbano 14 mosaico lavoura/vegetação 15 neve 16 solo exposto 17 água
    cover = [0] * grid.size
    PCTK = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
    pct = {k: [0] * grid.size for k in PCTK}
    cell_mun_pts: dict[int, Counter] = {}
    cell_climate = [None] * grid.size
    for r_, i in enumerate(land_cells):
        bio = bio_keys[cbio[i]] if cbio[i] >= 0 else None
        cnt = Counter(int(v) for v in cls[r_] if v not in (0, 17, 255))
        landn = sum(cnt.values())
        kk = Counter(int(v) for v in kcls[r_] if 1 <= v <= 5)
        cell_climate[i] = kk.most_common(1)[0][0] if kk else None
        if owner[i] >= 0:
            cell_mun_pts[i] = Counter(int(m) for m in lmun[r_] if m >= 0)
        if not landn:
            continue
        dry = bio == "CAAT"
        woody_forest = bio in ("AMZ", "MAT")
        g = Counter()
        g["forest"] = sum(cnt[c] for c in (1, 2, 3, 4, 5)) + (cnt[8] if woody_forest else 0)
        g["shrub"] = cnt[6] + cnt[7] + ((cnt[8] + cnt[9]) if dry else 0)
        # Na Amazônia e na Mata Atlântica, campo e savana do MODIS são quase sempre pasto em área desmatada
        open_ = cnt[10] + (cnt[9] if not dry else 0) + (cnt[8] if not dry and not woody_forest else 0)
        g["grass"] = 0 if woody_forest else open_
        g["wetland"] = cnt[11]
        g["crop"] = cnt[12]
        g["pasture"] = cnt[14] + (open_ if woody_forest else 0)
        g["developed"] = cnt[13]
        g["barren"] = cnt[16]
        for k in PCTK:
            pct[k][i] = round(100 * g[k] / landn)
        if round(100 * g["developed"] / landn) >= 20:
            cover[i] = 9
            continue
        order = ["forest", "shrub", "grass", "pasture", "crop", "wetland", "barren"]
        best = max(order, key=lambda k: g[k])
        if g[best] == 0:
            continue
        if best == "forest":
            fc = Counter({2: cnt[2] + cnt[1] + (cnt[8] if woody_forest else 0), 1: cnt[4] + cnt[3], 3: cnt[5]})
            cover[i] = fc.most_common(1)[0][0]
        else:
            cover[i] = {"shrub": 4, "grass": 5, "pasture": 6, "crop": 7, "wetland": 8, "barren": 10}[best]
    print("cobertura:", Counter(cover[i] for i in range(grid.size) if owner[i] >= 0))

    # --- rios (Natural Earth 1:10m) -----------------------------------------------------------------------------
    def on_land(pt):
        c = grid.cell_at(*pt)
        return c >= 0 and water[c] == LAND

    by_river = {}
    for f in load_geo("ne_10m_rivers_lake_centerlines.geojson"):
        pr = f["properties"]
        rank = pr.get("scalerank") or 99
        if rank > 7 or f["geometry"] is None:
            continue
        gt = f["geometry"]["type"]
        lines = [f["geometry"]["coordinates"]] if gt == "LineString" else f["geometry"]["coordinates"]
        for ln in lines:
            arr = np.asarray(ln)
            if not ((arr[:, 0] > lon_min) & (arr[:, 0] < lon_max) & (arr[:, 1] < 10) & (arr[:, 1] > -40)).any():
                continue
            X, Y = proj(arr[:, 0], arr[:, 1])
            line = list(zip(X.tolist(), Y.tolist()))
            if (pr.get("featurecla") or "").startswith("Lake Centerline"):
                parts = [run for p in clip_polyline(line, width, height) for run in land_runs(p, on_land)]
            else:
                parts = clip_polyline(line, width, height)
            by_river.setdefault((pr.get("name_pt") or pr.get("name") or "", rank), []).extend(parts)
    rivers = []
    for (name, rank), parts in by_river.items():
        for piece in join_lines(parts):
            if sum(math.dist(a, b) for a, b in zip(piece, piece[1:])) < 1.0:
                continue
            pts2 = simplify(piece, 4.0)
            if len(pts2) >= 2:
                rivers.append({"name": name, "rank": rank, "pts": [round(v, 1) for p in pts2 for v in p]})
    print(f"{len(rivers)} trechos de rio")

    WATER_TABLE = [
        {"id": LAND, "name": "Terra", "rule": "Ao menos 4 dos 7 pontos de amostra (centro + 6) caem em municípios (malha IBGE) ou em países vizinhos (Natural Earth), exceto quando o centro está no mar e a média do ETOPO1 está no nível do mar ou abaixo."},
        {"id": OCEAN, "name": "Oceano", "color": "#1b4266", "rule": "Mar com mais de 200 m de profundidade e sem vizinho em terra."},
        {"id": COAST, "name": "Costa", "color": "#2d6d97", "rule": "Mar vizinho de terra, ou com menos de 200 m de profundidade (média ETOPO1)."},
        {"id": LAKE, "name": "Lago / represa", "color": "#3a80b0", "rule": "Hex de água cujos pontos caem em lagos e represas da Natural Earth 1:10m."},
    ]
    RELIEF_TABLE = [
        {"id": FLAT, "name": "Plano", "rule": "Desvio-padrão da elevação no hex abaixo de 85 m (corrigido para a grade de 10')."},
        {"id": HILLS, "name": "Colinas", "rule": "Desvio-padrão ≥ 85 m."},
        {"id": MOUNTAINS, "name": "Montanhas", "rule": "Desvio-padrão ≥ 260 m ou elevação média ≥ 2.300 m."},
        {"id": PEAKS, "name": "Picos", "rule": "Elevação média ≥ 2.700 m."},
    ]
    COVER_TABLE = [
        {"id": 0, "key": "none", "name": "Nenhuma", "rule": "Água ou sem pixels de terra no MODIS."},
        {"id": 1, "key": "forest_deciduous", "name": "Floresta estacional", "color": "#4f7a35", "rule": "Floresta é o maior grupo e a decídua (IGBP 3, 4) o maior tipo."},
        {"id": 2, "key": "forest_evergreen", "name": "Floresta tropical", "color": "#2f5a3a", "rule": "Floresta é o maior grupo e a perene (IGBP 1, 2; savana arborizada na Amazônia e Mata Atlântica) o maior tipo."},
        {"id": 3, "key": "forest_mixed", "name": "Floresta mista", "color": "#43703f", "rule": "Floresta é o maior grupo e a mista (IGBP 5) o maior tipo."},
        {"id": 4, "key": "scrub", "name": "Caatinga e arbustos", "color": "#c9b07a", "rule": "Arbustos (IGBP 6, 7; savanas dentro da Caatinga) é o maior grupo."},
        {"id": 5, "key": "grassland", "name": "Savana e campo", "color": "#a9b35a", "rule": "Savana e campo (IGBP 8 a 10, fora da Caatinga) é o maior grupo: Cerrado, Pampa."},
        {"id": 6, "key": "pasture", "name": "Mosaico agropecuário", "color": "#8fb04e", "rule": "Mosaico de lavoura e vegetação (IGBP 14), ou campo e savana (IGBP 9, 10) dentro da Amazônia e da Mata Atlântica, onde são quase sempre pasto em área desmatada, é o maior grupo."},
        {"id": 7, "key": "cropland", "name": "Lavoura", "color": "#c2b84e", "rule": "Lavoura (IGBP 12) é o maior grupo."},
        {"id": 8, "key": "wetland", "name": "Área úmida", "color": "#4f8a6e", "rule": "Área úmida permanente (IGBP 11) é o maior grupo."},
        {"id": 9, "key": "urban", "name": "Urbano", "color": "#8a8378", "rule": "Área urbana (IGBP 13) ≥ 20% da terra do hex."},
        {"id": 10, "key": "barren", "name": "Solo exposto", "color": "#bfae95", "rule": "Solo exposto (IGBP 16) é o maior grupo."},
        {"id": 11, "key": "ice", "name": "Gelo", "color": "#e8eef2", "rule": "Não ocorre no Brasil."},
    ]
    notes = {
        "water": "Limites municipais (IBGE) e contornos da Natural Earth não se encaixam perfeitamente; hexes de mar acima do nível do mar cercados de terra viram terra.",
        "relief": "Do ETOPO1 reamostrado a 10' (g2e/etopo10) e interpolado a 2,5'; o desvio-padrão é multiplicado por 1,6 para compensar a suavização.",
        "cover": "Do MODIS MCD12C1 (IGBP, 0,05°, 2019), amostrado a cada 4 km dentro do hex (cerca de 130 pontos). Os biomas do IBGE separam savana do Cerrado, da Caatinga e de florestas.",
    }
    world = {
        "version": 2, "grid": grid.to_dict(), "width": round(width, 1), "height": round(height, 1), "margin": MARGIN_KM,
        "projection": proj.to_dict(),
        "owner": owner, "county": county, "elev": elev, "elev_max": elev_max, "water": water, "relief": relief,
        "cover": cover, "pct": pct,
        "tables": {"water": WATER_TABLE, "relief": RELIEF_TABLE, "cover": COVER_TABLE, "notes": notes},
        "states": [{"fips": c, "abbr": UF[c][0], "name": UF[c][1]} for c in states],
        "counties": [{"geoid": g, "name": n} for g, n in zip(mun_ids, mun_names)],
        "rivers": rivers,
    }
    WEB.mkdir(parents=True, exist_ok=True)
    json.dump(world, open(WEB / "world.json", "w"), ensure_ascii=False, separators=(",", ":"))
    pickle.dump({
        "grid": grid.to_dict(), "proj": proj.to_dict(), "width": width, "height": height,
        "owner": owner, "county": county, "county_samples": county_samples, "water": water, "cover": cover, "pct": pct,
        "relief": relief, "elev": elev,
        "states": states, "mun_ids": mun_ids, "mun_names": mun_names, "mun_area": mun_area, "mun_state": mun_state,
        "cell_mun_pts": cell_mun_pts, "lattice_n": len(lat_off), "cell_climate": cell_climate,
        "cell_bio": [bio_keys[b] if b >= 0 else None for b in cbio],
    }, open(CACHE / "world.pkl", "wb"))
    print("world.json:", (WEB / "world.json").stat().st_size // 1024, "kB")


if __name__ == "__main__":
    main()
