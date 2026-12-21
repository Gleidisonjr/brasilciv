"""Brasil: dados ambientais e territoriais coletados pelo GitHub Actions (tools/coleta_ambiente.py) em raw_ambiente/.

Desmatamento PRODES (biomas Amazônia e Cerrado) e alertas DETER (INPE/TerraBrasilis), focos de queimadas do satélite de
referência (INPE/BDQueimadas), terras indígenas (FUNAI) e unidades de conservação (MMA/CNUC).

Saídas: lentes no grupo "ambiente" (lenses.json), colunas por município (counties.json), fontes (sources.json) e os
contornos de TIs e UCs em coordenadas do mapa (territorios.json, camada opcional do site).
Cada bloco só roda se o arquivo coletado existir, para o passo não quebrar quando uma fonte falhar.
"""

from __future__ import annotations

import hashlib
import json
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd
from shapely import STRtree
from shapely.geometry import Polygon, shape as shp_shape
import shapely

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import Albers, MapProj  # noqa: E402

RA, WEB = ROOT / "raw_ambiente", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
P = W["proj"]
proj = MapProj(Albers(**P["albers"]), P["min_x"], P["max_y"], P["margin"])
HEX_KM2 = 1.5 * math.sqrt(3) * grid.radius ** 2
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_ambiente.py"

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
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
land = {r[ci["geoid"]]: r[ci["land_km2"]] for r in cdoc["rows"] if r[ci["land_km2"]]}
known = set(land)
# área de terra de cada hex (km²): fração dos pontos da treliça que caem em municípios
land_frac = [0.0] * grid.size
for cell, cnt in W["cell_mun_pts"].items():
    land_frac[cell] = min(1.0, sum(cnt.values()) / W["lattice_n"])


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    """num/den por hex, só com os municípios presentes em num (os demais ficam sem dado, não zero)."""
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fileinfo(name, url):
    p = RA / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def report(name):
    p = RA / name
    return json.load(open(p)) if p.exists() else {}


cols, fields, lenses, NEW = {}, [], [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    if scale == "log":
        d = [max(d[0], 0.01), d[1]]  # piso legível na legenda (abaixo disso, tudo vira a cor mais escura)
    L = {"id": id_, "group": "ambiente", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


def codes(s):
    return s.astype(str).str.extract(r"(\d{7})")[0]


TB = "https://terrabrasilis.dpi.inpe.br"

# --- 1. PRODES: incremento do último ano e acumulado (biomas Amazônia e Cerrado) ----------------------------------
PRODES_FILES = sorted(RA.glob("prodes_*_municipio_ano.csv"))
if PRODES_FILES:
    pr = pd.concat([pd.read_csv(f, dtype={"cod": str}) for f in PRODES_FILES])
    pr["cod"] = codes(pr["cod"])
    pr = pr[pr["cod"].isin(known)]
    YB = {b: int(v) for b, v in pr.groupby("bioma")["ano"].max().items()}  # último ano publicado em cada bioma
    NB = {"amz": "Amazônia", "cerrado": "Cerrado"}  # biomas (o PRODES Amazônia Legal se sobrepõe ao Cerrado no MA, TO e MT)
    bl = sorted(YB)
    biomas = " e ".join(NB[b] for b in bl)
    Y = max(YB.values())
    YL = ", ".join(f"{NB[b]} {YB[b]}" for b in bl)
    last = pr[pr.apply(lambda r: r["ano"] == YB[r["bioma"]], axis=1)]
    acc = pr.groupby("cod")["km2"].sum().to_dict()  # ano 0 = máscara inicial (até 2007 / até 2000)
    inc = {c: 0.0 for c in acc} | last.groupby("cod")["km2"].sum().to_dict()
    PRODES_MUN = set(acc)
    reps = {b: report(f"coleta_prodes_{b}.json").get(f"prodes_{b}", {}) for b in bl}
    add_col("prodes_ultimo_ano", f"Desmatamento PRODES no último ano ({YL})", "float", "km²", "inpe_prodes",
            f"Área desmatada (corte raso) mapeada pelo PRODES no ano mais recente de cada bioma ({YL}; ano PRODES = agosto a julho).", inc)
    add_col("prodes_acum", f"Desmatamento acumulado PRODES (até {Y})", "float", "km²", "inpe_prodes",
            f"Todo o desmatamento mapeado pelo PRODES: a máscara inicial (até 2007 na Amazônia, até 2000 no Cerrado) "
            f"mais os incrementos anuais até {YL}.", acc)
    add_lens("prodes_ultimo_ano", f"Desmatamento PRODES ({'/'.join(str(YB[b]) for b in bl)})", "🪓", "l-forest", "km² por 1.000 km²", "float", "disasters", "bad", "inpe_prodes",
             f"Floresta e vegetação nativa derrubadas no ano PRODES mais recente ({YL}; agosto a julho) por 1.000 km² de área dos "
             "municípios do hex. Hexes fora dos biomas Amazônia e Cerrado ficam sem cor.",
             ratio_lens(inc, land, scale=1000, digits=3), scale="log",
             note="O PRODES do Cerrado já publicou 2026; o da Amazônia, até 2025. Mata Atlântica, Caatinga, Pampa e Pantanal não entram nesta lente.")
    add_lens("prodes_acum", "Desmatamento acumulado (PRODES)", "🌳", "l-forest", "da área", "pct", "disasters", "bad", "inpe_prodes",
             f"Área já desmatada segundo o PRODES (máscara inicial + incrementos anuais até {YL}) ÷ área dos municípios do hex, {biomas}.",
             [None if v is None else min(1.0, v) for v in ratio_lens(acc, land, digits=4)],
             note="No bioma Amazônia o PRODES só mapeia floresta (campos naturais ficam de fora); a área do hex inclui a parte fora dos dois biomas.")
    NEW.append({"id": "inpe_prodes", "title": f"PRODES: desmatamento por satélite ({YL})", "publisher": "INPE, TerraBrasilis",
                "homepage": f"{TB}/", "license": "CC BY-SA 4.0", "vintage": YL,
                "description": "Polígonos anuais de desmatamento e máscaras acumuladas do PRODES dos biomas Amazônia e Cerrado, lidos do WFS do TerraBrasilis no GitHub "
                               "Actions; cada polígono é cortado pela malha municipal IBGE 2025 (área exata em Albers) e "
                               f"as áreas são somadas por município e ano. Coleta: {WF}.",
                "used_for": ["Lentes de desmatamento"],
                "files": [fileinfo(f.name, reps.get(f.name.split("_")[1], {}).get("url", f"{TB}/geoserver/ows")) for f in PRODES_FILES]})
    print(f"PRODES ({YL}): {sum(inc.values()):.0f} km² no ano, {sum(acc.values()):.0f} km² acumulados, {len(acc)} municípios")

# --- 2. DETER: alertas de desmatamento do ano corrente -----------------------------------------------------------
if (RA / "deter_municipio.csv").exists():
    dt = pd.read_csv(RA / "deter_municipio.csv", dtype={"cod": str})
    dt["cod"] = codes(dt["cod"])
    dt = dt[dt["cod"].isin(known)]
    LAST = str(dt["ultima_data"].max())
    DY = LAST[:4]
    LASTBR = f"{LAST[8:10]}/{LAST[5:7]}/{LAST[:4]}"
    des = dt[dt["classe"].isin(["DESMATAMENTO_CR", "DESMATAMENTO_VEG", "MINERACAO"])]
    # municípios sem alerta dentro da área monitorada (a do PRODES, se houver) contam como zero
    univ = globals().get("PRODES_MUN") or set(dt["cod"])
    dk = {c: 0.0 for c in univ} | des.groupby("cod")["km2"].sum().to_dict()
    na = des.groupby("cod")["alertas"].sum().to_dict()
    add_col(f"deter_{DY}_km2", f"Alertas DETER de desmatamento ({DY})", "float", "km²", "inpe_deter",
            f"Área dos alertas DETER de desmatamento (corte raso, com vegetação e mineração) de 1º/jan a {LASTBR}, Amazônia e Cerrado.", dk)
    add_lens(f"deter_{DY}", f"Alertas de desmatamento DETER ({DY})", "🚨", "l-disasters", "km² por 1.000 km²", "float", "disasters", "bad",
             "inpe_deter", f"Área dos alertas DETER de desmatamento de 1º/jan a {LASTBR} por 1.000 km² de área (Amazônia e Cerrado).",
             ratio_lens(dk, land, scale=1000, digits=3), scale="log",
             note="O DETER é um alerta rápido para fiscalização; a taxa oficial anual é a do PRODES.")
    rep = report("coleta_deter.json").get("deter", {})
    NEW.append({"id": "inpe_deter", "title": f"DETER: alertas de desmatamento ({DY}, até {LASTBR})", "publisher": "INPE, TerraBrasilis",
                "homepage": f"{TB}/", "license": "CC BY-SA 4.0", "vintage": LAST,
                "description": f"Alertas diários do DETER (Amazônia Legal e Cerrado), somados por município (código IBGE do alerta). Coleta: {WF}.",
                "used_for": ["Lente de alertas DETER"], "files": [fileinfo("deter_municipio.csv", rep.get("url", f"{TB}/file-delivery/download/deter-amz/shape"))]})
    print(f"DETER {DY}: {sum(dk.values()):.0f} km², {sum(na.values()):.0f} alertas até {LAST}")

# --- 3. Focos de queimadas (satélite de referência) ---------------------------------------------------------------
if (RA / "queimadas_grade01.csv").exists():
    rep = report("coleta_geo.json").get("queimadas", {})
    q = pd.read_csv(RA / "queimadas_municipio.csv", dtype={"cod": str})
    q["cod"] = codes(q["cod"])
    fm = {c: float(v) for c, v in zip(q["cod"], q["focos"]) if c in known}
    QY = "2026"
    add_col(f"focos_{QY}", f"Focos de queimadas ({QY})", "int", "focos", "inpe_queimadas",
            f"Focos de calor detectados pelo satélite de referência do INPE (AQUA, tarde) em {QY}, até dezembro.", fm)
    # focos em grade de 0,1° → hex de cada ponto (mais preciso que espalhar pelo município)
    g = pd.read_csv(RA / "queimadas_grade01.csv")
    x, y = proj(g["lon"].to_numpy(), g["lat"].to_numpy())
    cnt = np.zeros(grid.size)
    for xi, yi, n in zip(x, y, g["focos"].to_numpy()):
        c = grid.cell_at(float(xi), float(yi))
        if c >= 0:
            cnt[c] += n
    vals = []
    for i in range(grid.size):
        if owner[i] < 0:
            vals.append(None)
            continue
        area = HEX_KM2 * max(land_frac[i], 0.25)
        vals.append(round(cnt[i] / area * 1000, 2) if cnt[i] > 0 else 0.0)
    add_lens(f"focos_{QY}", f"Focos de queimadas ({QY})", "🔥", "l-disasters", "focos por 1.000 km²", "float", "disasters", "bad",
             "inpe_queimadas", f"Focos de calor de {QY} (satélite de referência AQUA, até dezembro) por 1.000 km² de terra do hex. "
             "O satélite de referência mantém a série comparável entre anos; o total de todos os satélites é muitas vezes maior.",
             vals, scale="log",
             note="Foco é um pixel quente visto pelo satélite, não um incêndio: um incêndio grande gera muitos focos, e queimadas sob nuvens ou pequenas não aparecem.")
    NEW.append({"id": "inpe_queimadas", "title": f"Focos de queimadas ({QY}, satélite de referência)", "publisher": "INPE, Programa Queimadas (BDQueimadas)",
                "homepage": "https://terrabrasilis.dpi.inpe.br/queimadas/bdqueimadas/", "license": "Dados públicos (INPE)",
                "vintage": f"jan–dez/{QY} (dezembro parcial; satélite de referência AQUA_M-T)",
                "description": f"Arquivos mensais e diários de focos do Brasil filtrados no satélite de referência (AQUA_M-T), contados por município e em grade de 0,1°. Coleta: {WF}.",
                "used_for": ["Lente de focos de queimadas"],
                "files": [fileinfo("queimadas_municipio.csv", rep.get("url", "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/")),
                          fileinfo("queimadas_grade01.csv", rep.get("url", "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv/"))]})
    print(f"queimadas {QY}: {int(cnt.sum())} focos em hexes, {len(fm)} municípios")

# --- 4. Terras indígenas e unidades de conservação: % do hex coberto ----------------------------------------------
hexes = [i for i in range(grid.size) if owner[i] >= 0]
SQ = math.sqrt(3)


def hex_poly(i):
    cx, cy = grid.center(*grid.col_row(i))
    R = grid.radius
    return Polygon([(cx + R * math.cos(math.radians(30 + 60 * k)), cy + R * math.sin(math.radians(30 + 60 * k))) for k in range(6)])


HEXP = [hex_poly(i) for i in hexes]


def load_contour(name):
    feats = json.load(open(RA / name, encoding="utf-8"))["features"]
    to_map = lambda c: np.column_stack(proj(c[:, 0], c[:, 1]))  # noqa: E731
    geoms = [shapely.transform(shp_shape(f["geometry"]), to_map).buffer(0) for f in feats]
    return [g for g in geoms if not g.is_empty]


def coverage(geoms):
    """Fração de cada hex (sobre a terra do hex) coberta pelas geometrias (já dissolvidas, sem sobreposição)."""
    tree = STRtree(geoms)
    cov = [None] * grid.size
    for i, hp in zip(hexes, HEXP):
        a = sum(hp.intersection(geoms[j]).area for j in tree.query(hp, predicate="intersects"))
        landa = HEX_KM2 * max(land_frac[i], 0.25)
        cov[i] = round(min(1.0, a / landa), 3)
    return cov


def rings(geoms, tol=1.5, close=0.6, min_hole=25.0):
    """Contornos em km do mapa para a camada do site: fecha frestas entre áreas vizinhas (buffer de ±0,6 km), simplifica,
    descarta ilhas < 4 km² e buracos < 25 km² (frestas que sobram da simplificação no Actions)."""
    u = shapely.union_all([g.buffer(close) for g in geoms]).buffer(-close)
    out = []
    for p in getattr(u, "geoms", [u]):
        p = p.simplify(tol, preserve_topology=True)
        for q in getattr(p, "geoms", [p]):
            if q.geom_type != "Polygon" or q.area < 4:
                continue
            for r in [q.exterior] + [h for h in q.interiors if Polygon(h).area >= min_hole]:
                c = np.round(np.asarray(r.coords), 1)
                if len(c) >= 4:
                    out.append(c.ravel().tolist())
    return out


layer = {}
if (RA / "ti_contorno.geojson").exists():
    rep = report("coleta_terras.json").get("ti", {})
    tm = pd.read_csv(RA / "ti_municipio.csv", dtype={"CD_MUN": str})
    tik = {c: float(v) for c, v in zip(tm["CD_MUN"], tm["km2"]) if c in known}
    add_col("ti_km2", "Terras indígenas", "float", "km²", "funai_ti", "Área de terras indígenas dentro do município (FUNAI).", tik)
    geoms = load_contour("ti_contorno.geojson")
    add_lens("terras_indigenas", "Terras indígenas", "🪶", "g-land", "do hex", "pct", "forest", "neutral", "funai_ti",
             "Parte da terra do hex dentro de terras indígenas (todas as fases do processo de demarcação, base da FUNAI).",
             coverage(geoms), note="Inclui terras em estudo, delimitadas, declaradas, homologadas e regularizadas.")
    layer["ti"] = rings(geoms)
    via_tb = rep.get("url", "").startswith("terrabrasilis:")
    NEW.append({"id": "funai_ti", "title": "Terras indígenas (FUNAI)",
                "publisher": "Fundação Nacional dos Povos Indígenas (FUNAI)" + (", via INPE/TerraBrasilis" if via_tb else ""),
                "homepage": "https://www.gov.br/funai/pt-br/atuacao/terras-indigenas/geoprocessamento-e-mapas", "license": "Dados públicos",
                "vintage": "base vigente em 21/12/2026",
                "description": ("Base de terras indígenas da FUNAI na cópia publicada pelo INPE no WFS do TerraBrasilis (camadas indigenous_area_* "
                                "dos seis biomas; o geoserver da FUNAI recusou a conexão TLS no Actions). " if via_tb else "") +
                               f"Polígonos das terras indígenas, sobrepostos à malha municipal no GitHub Actions (km² por município) e dissolvidos num contorno simplificado. Coleta: {WF}.",
                "used_for": ["Lente e camada de terras indígenas"],
                "files": [fileinfo("ti_municipio.csv", (f"{TB}/geoserver/ows" if via_tb else rep.get("url", "https://geoserver.funai.gov.br/geoserver/Funai/ows"))),
                          fileinfo("ti_contorno.geojson", (f"{TB}/geoserver/ows" if via_tb else rep.get("url", "https://geoserver.funai.gov.br/geoserver/Funai/ows")))]})
    print(f"TIs: {sum(tik.values()):.0f} km² em {len(tik)} municípios")

if (RA / "uc_contorno.geojson").exists():
    rep = report("coleta_terras.json").get("uc", {})
    um = pd.read_csv(RA / "uc_municipio.csv", dtype={"CD_MUN": str})
    us = pd.read_csv(RA / "uc_sem_apa_municipio.csv", dtype={"CD_MUN": str})
    uck = {c: float(v) for c, v in zip(us["CD_MUN"], us["km2"]) if c in known}
    pi = um[um["grp"] == "pi"]
    pik = {c: float(v) for c, v in zip(pi["CD_MUN"], pi["km2"]) if c in known}
    ED = rep.get("edicao", "")
    add_col("uc_km2", "Unidades de conservação (sem APAs)", "float", "km²", "mma_cnuc",
            "Área de unidades de conservação dentro do município, sem contar as Áreas de Proteção Ambiental (CNUC/MMA).", uck)
    add_col("uc_pi_km2", "UCs de proteção integral", "float", "km²", "mma_cnuc",
            "Área de unidades de conservação de proteção integral (parques, estações ecológicas, reservas biológicas…) no município.", pik)
    geoms = load_contour("uc_contorno.geojson")
    add_lens("unidades_conservacao", "Unidades de conservação", "🏞️", "w-park", "do hex", "pct", "forest", "neutral", "mma_cnuc",
             "Parte da terra do hex dentro de unidades de conservação federais, estaduais e municipais (CNUC), sem as APAs, "
             "que permitem cidades e fazendas dentro delas.", coverage(geoms))
    add_lens("uc_protecao_integral", "UCs de proteção integral", "🌿", "w-park", "da área", "pct", "forest", "neutral", "mma_cnuc",
             "Área de UCs de proteção integral (parques, estações ecológicas, reservas biológicas, refúgios, monumentos naturais) "
             "÷ área dos municípios do hex.", [None if v is None else min(1.0, v) for v in ratio_lens(pik, land, digits=4)])
    layer["uc"] = rings(geoms)
    NEW.append({"id": "mma_cnuc", "title": f"Cadastro Nacional de Unidades de Conservação{f' ({ED})' if ED else ''}",
                "publisher": "Ministério do Meio Ambiente e Mudança do Clima (CNUC)",
                "homepage": "https://dados.mma.gov.br/dataset/unidadesdeconservacao", "license": "Dados públicos", "vintage": ED,
                "description": f"Polígonos das UCs do CNUC, sobrepostos à malha municipal no GitHub Actions por grupo (proteção integral, uso sustentável, APA) e dissolvidos num contorno sem as APAs. Coleta: {WF}.",
                "used_for": ["Lentes e camada de unidades de conservação"],
                "files": [fileinfo("uc_municipio.csv", rep.get("url", "https://dados.mma.gov.br/dataset/unidadesdeconservacao")),
                          fileinfo("uc_contorno.geojson", rep.get("url", "https://dados.mma.gov.br/dataset/unidadesdeconservacao"))]})
    print(f"UCs: {sum(uck.values()):.0f} km² sem APAs, {sum(pik.values()):.0f} km² de proteção integral")

# --- gravar ------------------------------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "ambiente" for g in ld["groups"]):
    ld["groups"].append({"id": "ambiente", "name": "Meio ambiente e território", "icon": "g-land"})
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

src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))

if layer:
    out = {"version": 1, "units": "km do mapa (x, y), anéis como [x0, y0, x1, y1, …]",
           "layers": [{"id": k, "name": {"ti": "Terras indígenas", "uc": "Unidades de conservação"}[k],
                       "source": {"ti": "funai_ti", "uc": "mma_cnuc"}[k], "rings": v} for k, v in layer.items()]}
    json.dump(out, open(WEB / "territorios.json", "w"), separators=(",", ":"))
    print(f"territorios.json: {(WEB / 'territorios.json').stat().st_size / 1e3:.0f} kB")
print(f"{len(lenses)} lentes, {len(fields)} colunas de municípios, {len(NEW)} fontes")
