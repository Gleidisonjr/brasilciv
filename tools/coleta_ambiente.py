"""Coleta ambiental e territorial (roda no GitHub Actions, onde os sites do governo respondem).

    python tools/coleta_ambiente.py <saida> [alvo ...]

Alvos independentes (try/except), cada um grava CSV compacto já agregado por município (código IBGE de 7 dígitos)
ou geometria dissolvida e simplificada, e tudo vai para <saida>/coleta.json (status, URL, edição):
  malha      malha municipal IBGE mais recente (base das sobreposições)
  prodes     PRODES Amazônia Legal e Cerrado (INPE/TerraBrasilis): incremento do último ano e acumulado por município
  deter      alertas DETER (Amazônia e Cerrado) do ano corrente por município
  queimadas  focos de queimadas do ano corrente, satélite de referência (INPE/BDQueimadas): por município e em grade 0,1°
  ti         terras indígenas (FUNAI): km² por município + contorno dissolvido simplificado
  uc         unidades de conservação (MMA/CNUC): km² por município (proteção integral / uso sustentável) + contorno
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import traceback
import zipfile
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT.parent / "_tmp_ambiente"
TMP.mkdir(exist_ok=True)
REPORT: dict = {}
YEAR = 2026
EA = "+proj=aea +lat_1=-2 +lat_2=-22 +lat_0=-12 +lon_0=-54 +x_0=0 +y_0=0 +ellps=GRS80 +units=m +no_defs"  # Albers IBGE


def log(*a):
    print(*a, flush=True)


def get(url, timeout=180, stream=False, tries=3, **kw):
    last = ""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=stream, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)[:200]
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def download(url, dest: Path, timeout=1800):
    with get(url, timeout=timeout, stream=True) as r, open(dest, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    if dest.stat().st_size < 2000:
        head = dest.read_bytes()[:300]
        raise RuntimeError(f"arquivo pequeno demais ({dest.stat().st_size} B): {head!r}")
    log(f"  baixado {url} → {dest.stat().st_size/1e6:.1f} MB")
    return dest


def first_ok(urls, fn):
    errs = []
    for u in urls:
        try:
            return u, fn(u)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{u[:120]}: {str(e)[-300:]}")
            log("  falhou:", errs[-1])
    raise RuntimeError(" | ".join(errs))


def zip_layers(path: Path):
    names = zipfile.ZipFile(path).namelist()
    log("  conteúdo do zip:", names[:40])
    return [n for n in names if n.lower().endswith((".shp", ".gpkg", ".geojson", ".json"))]


# ------------------------------------------------------------------ malha municipal (base para as sobreposições)
_MALHA = None


def malha_gdf():
    global _MALHA
    if _MALHA is None:
        import geopandas as gpd
        urls = [f"https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/"
                f"municipio_{a}/Brasil/BR_Municipios_{a}.zip" for a in (2025, 2024)]
        dest = TMP / "malha.zip"
        url, _ = first_ok(urls, lambda u: download(u, dest))
        g = gpd.read_file(f"zip://{dest}")
        g = g[["CD_MUN", "NM_MUN", "SIGLA_UF", "AREA_KM2", "geometry"]].to_crs(EA)
        g["geometry"] = g.geometry.buffer(0)
        _MALHA = (g, url)
    return _MALHA


def malha():
    g, url = malha_gdf()
    return url, len(g), re.search(r"_(\d{4})\.zip", url).group(1)


def per_mun_area(gdf, by=None):
    """Área (km²) de gdf (já em EA) dentro de cada município, por sobreposição exata. by = coluna de categoria."""
    import geopandas as gpd
    mun, _ = malha_gdf()
    gdf = gdf[~gdf.geometry.is_empty & gdf.geometry.notna()].copy()
    gdf["geometry"] = gdf.geometry.buffer(0)
    cols = ["geometry"] + ([by] if by else [])
    if by:  # dissolve por categoria para não contar sobreposições duas vezes
        gdf = gdf[cols].dissolve(by=by).reset_index().explode(index_parts=False)
    else:
        gdf = gpd.GeoDataFrame(geometry=[gdf.geometry.union_all()], crs=gdf.crs).explode(index_parts=False)
    inter = gpd.overlay(mun[["CD_MUN", "geometry"]], gdf, how="intersection", keep_geom_type=True)
    inter["km2"] = inter.geometry.area / 1e6
    keys = ["CD_MUN"] + ([by] if by else [])
    return inter.groupby(keys)["km2"].sum().reset_index()


def dissolved_geojson(gdf, name, tol_m=800):
    """União simplificada (contorno) em EPSG:4326, precisão 3 casas (~100 m)."""
    import geopandas as gpd
    u = gdf.geometry.buffer(0).union_all().simplify(tol_m, preserve_topology=True)
    g = gpd.GeoDataFrame(geometry=[u], crs=gdf.crs).explode(index_parts=False)
    g = g[g.geometry.area > 2e6]  # descarta lascas < 2 km²
    g = g.to_crs(4326)
    g.to_file(OUT / name, driver="GeoJSON", COORDINATE_PRECISION=3)
    log(f"  {name}: {len(g)} polígonos, {(OUT / name).stat().st_size/1e6:.2f} MB")


# ------------------------------------------------------------------ PRODES
TB = "https://terrabrasilis.dpi.inpe.br"


def tb_links():
    """Links .zip da página de downloads do TerraBrasilis (para descobrir as URLs atuais)."""
    links = set()
    for page in (f"{TB}/download/", f"{TB}/downloads/", f"{TB}/download/dataset/"):
        try:
            html = get(page, timeout=60, tries=1).text
            for h in re.findall(r'href=["\']([^"\']+)["\']', html):
                if ".zip" in h or "file-delivery" in h or "dataset" in h:
                    links.add(h if h.startswith("http") else TB + "/" + h.lstrip("/"))
        except Exception as e:  # noqa: BLE001
            log("  página de downloads:", e)
    log("  links TerraBrasilis:", sorted(links)[:200])
    return sorted(links)


def prodes_biome(tag, cands, links):
    import pyogrio
    extra = [l for l in links if tag in l and "yearly_deforestation" in l and l.endswith(".zip")]
    dest = TMP / f"prodes_{tag}.zip"
    url, _ = first_ok(extra + cands, lambda u: download(u, dest))
    lays = zip_layers(dest)
    shp = [l for l in lays if "yearly" in l.lower()] or lays
    src = f"zip://{dest}!{shp[0]}" if not shp[0].startswith("/") else f"zip://{dest}{shp[0]}"
    info = pyogrio.read_info(src)
    log(f"  {shp[0]}: {info['features']} feições, campos {list(info['fields'])}, crs {info['crs']}")
    fields = list(info["fields"])
    ycol = next(c for c in fields if c.lower() in ("year", "ano"))
    years = pyogrio.read_dataframe(src, columns=[ycol], read_geometry=False)[ycol]
    years = pd.to_numeric(years, errors="coerce")
    log(f"  anos: {years.value_counts().sort_index().to_dict()}")
    mun, _ = malha_gdf()
    rows = []
    for y in sorted(int(v) for v in years.dropna().unique()):
        g = pyogrio.read_dataframe(src, where=f"{ycol} = {y}", columns=[c for c in fields if c.lower() in ("main_class", "class_name")])
        g = g.to_crs(EA)
        g["geometry"] = g.geometry.buffer(0)
        # sobreposição exata com a malha (polígonos que cruzam divisas são cortados)
        inter = __import__("geopandas").overlay(g[["geometry"]], mun[["CD_MUN", "geometry"]], how="intersection", keep_geom_type=True)
        inter["km2"] = inter.geometry.area / 1e6
        s = inter.groupby("CD_MUN")["km2"].sum()
        rows += [(c, y, round(v, 4)) for c, v in s.items()]
        log(f"  {tag} {y}: {len(g)} polígonos, {s.sum():.0f} km²")
    df = pd.DataFrame(rows, columns=["cod", "ano", "km2"])
    return url, df


WFS = f"{TB}/geoserver/ows?service=WFS&version=2.0.0"


def wfs_hits(layer, cql):
    from urllib.parse import quote
    t = get(f"{WFS}&request=GetFeature&typeNames={layer}&resultType=hits&CQL_FILTER={quote(cql)}", timeout=300).text
    return int(re.findall(r'numberMatched="(\d+)"', t)[0])


def wfs_page(layer, cql, start, count):
    """Uma página do WFS (GeoJSON, EPSG:4674) como GeoDataFrame com year e area_km."""
    import geopandas as gpd
    from urllib.parse import quote
    u = (f"{WFS}&request=GetFeature&typeNames={layer}&outputFormat=application/json&srsName=EPSG:4674"
         f"&propertyName=geom,year,area_km&sortBy=fid&startIndex={start}&count={count}&CQL_FILTER={quote(cql)}")
    j = get(u, timeout=1200, tries=4).json()
    if not j["features"]:
        return None
    return gpd.GeoDataFrame.from_features(j["features"], crs=4674)


def _polys(v):
    if v is None or v.is_empty:
        return []
    if v.geom_type == "Polygon":
        return [v]
    if v.geom_type in ("MultiPolygon", "GeometryCollection"):
        return [q for p in v.geoms for q in _polys(p)]
    return []


def clean_geom(geom):
    """Geometria válida só com as partes poligonais. Tenta make_valid, buffer(0) e, por fim, parte a parte
    (há polígonos do PRODES que derrubam o próprio make_valid do GEOS)."""
    import shapely
    from shapely.geometry import MultiPolygon
    if geom is None or geom.is_empty:
        return None
    if geom.is_valid:
        return geom
    for fn in (lambda g: shapely.make_valid(g, method="structure", keep_collapsed=False), shapely.make_valid,
               lambda g: g.buffer(0)):
        try:
            ps = _polys(fn(geom))
            if ps:
                return MultiPolygon(ps) if len(ps) > 1 else ps[0]
        except Exception:  # noqa: BLE001
            pass
    out = []
    for part in _polys(geom):
        for fn in (lambda g: g.buffer(0), shapely.make_valid):
            try:
                out += _polys(fn(part))
                break
            except Exception:  # noqa: BLE001
                pass
    return MultiPolygon(out) if out else None


def assign_exact(g, mun_ea, by_year=True):
    """Área exata (km², no Albers) de cada polígono dentro de cada município: máscaras acumuladas têm multipolígonos
    enormes que atravessam dezenas de municípios, então o ponto interno não serve."""
    import geopandas as gpd
    import shapely
    g = g.to_crs(EA)
    g["geometry"] = [clean_geom(x) for x in g.geometry.values]
    g = g[g.geometry.notna()]
    j = gpd.sjoin(g, mun_ea, how="inner", predicate="intersects")
    a = j.geometry.values
    b = mun_ea.geometry.values[j["index_right"].to_numpy()]
    try:
        area = shapely.area(shapely.intersection(a, b)) / 1e6
    except Exception:  # noqa: BLE001  topologia ruim em algum par: faz um a um
        area, bad = [], 0
        for x, y in zip(a, b):
            try:
                area.append(x.intersection(y).area / 1e6)
            except Exception:  # noqa: BLE001
                try:
                    area.append(x.buffer(0).intersection(y).area / 1e6)
                except Exception:  # noqa: BLE001
                    area.append(0.0)
                    bad += 1
        if bad:
            log(f"  {bad} pares sem interseção calculável")
    j = pd.DataFrame({"CD_MUN": j["CD_MUN"].to_numpy(), "year": j["year"].astype(int).to_numpy() if by_year else 0,
                      "km2": area})
    return j.groupby(["CD_MUN", "year"])["km2"].sum().to_dict()


def mun_ea_index():
    mun, _ = malha_gdf()
    return mun[["CD_MUN", "geometry"]].reset_index(drop=True)


def prodes_layer(layer, tag, y_from, y_to, page=40000):
    """Área desmatada por município e ano (sobreposição exata com a malha)."""
    import geopandas as gpd
    from concurrent.futures import ThreadPoolExecutor
    mun_ea = mun_ea_index()
    sums: dict = {}
    jobs = []
    for y in range(y_from, y_to + 1):
        cql = f"year={y}"
        n = wfs_hits(layer, cql)
        log(f"  {layer} {y}: {n} polígonos")
        jobs += [(cql, st) for st in range(0, n, page)]

    def work(job):
        cql, st = job
        g = wfs_page(layer, cql, st, page)
        if g is None:
            return {}
        return assign_exact(g, mun_ea)
    with ThreadPoolExecutor(6) as ex:
        for k, d in enumerate(ex.map(work, jobs)):
            for key, v in d.items():
                sums[key] = sums.get(key, 0.0) + v
            if k % 10 == 0:
                log(f"  {tag}: {k + 1}/{len(jobs)} páginas")
    df = pd.DataFrame([(c, y, round(v, 4)) for (c, y), v in sums.items()], columns=["cod", "ano", "km2"])
    df["bioma"] = tag
    return df


def prodes_biome(tag, layer, acc_layer):
    # série anual: Amazônia Legal desde 2008 (antes disso, máscara acumulada até 2007); Cerrado desde 2001 (máscara até 2000)
    first, cut = (2008, 2007) if tag == "amz" else (2001, 2000)
    last = next(y for y in range(YEAR, 2015, -1) if wfs_hits(layer, f"year={y}") > 0)
    log(f"  {tag}: anos {first}–{last}")
    df = prodes_layer(layer, tag, first, last)
    try:
        n = wfs_hits(acc_layer, f"year<={cut}")
        log(f"  {acc_layer}: {n} polígonos até {cut}")
        df = pd.concat([df, prodes_layer_cql(acc_layer, tag, f"year<={cut}", n)])
    except Exception as e:  # noqa: BLE001
        REPORT.setdefault("_avisos", []).append(f"acumulado {acc_layer}: {e}"[:300])
        traceback.print_exc()
    return df, last


def prodes_layer_cql(layer, tag, cql, n, page=40000):
    import geopandas as gpd
    from concurrent.futures import ThreadPoolExecutor
    mun_ea = mun_ea_index()

    def work(st):
        g = wfs_page(layer, cql, st, page // 4)
        if g is None:
            return {}
        return assign_exact(g, mun_ea, by_year=False)
    sums: dict = {}
    with ThreadPoolExecutor(4) as ex:
        for d in ex.map(work, range(0, n, page // 4)):
            for (c, _y), v in d.items():
                sums[c] = sums.get(c, 0.0) + v
    df = pd.DataFrame([(c, 0, round(v, 4)) for c, v in sums.items()], columns=["cod", "ano", "km2"])  # ano 0 = máscara inicial
    df["bioma"] = tag
    return df


def prodes_run(tag):
    # bioma Amazônia (não a Amazônia Legal): a Amazônia Legal inclui cerrados do MA, TO e MT que o PRODES Cerrado também mapeia
    layer, acc = {"amz": ("prodes-amazon-nb:yearly_deforestation_biome", "prodes-amazon-nb:accumulated_deforestation_2007_biome"),
                  "cerrado": ("prodes-cerrado-nb:yearly_deforestation", "prodes-cerrado-nb:accumulated_deforestation_2000")}[tag]
    df, last = prodes_biome(tag, layer, acc)
    df.to_csv(OUT / f"prodes_{tag}_municipio_ano.csv", index=False)
    log(df.groupby("ano")["km2"].sum().round(0).to_dict())
    return f"{WFS}&request=GetFeature&typeNames={layer}", len(df), str(last)


def prodes_amz():
    return prodes_run("amz")


def prodes_cerrado():
    return prodes_run("cerrado")


# ------------------------------------------------------------------ DETER
def deter():
    import pyogrio
    out, urls = [], []
    for tag in ("deter-amz", "deter-cerrado-nb"):
        dest = TMP / f"{tag}.zip"
        try:
            u, _ = first_ok([f"{TB}/file-delivery/download/{tag}/shape", f"{TB}/file-delivery/download/{tag}/shp"],
                            lambda u: download(u, dest))
        except Exception as e:  # noqa: BLE001
            REPORT.setdefault("_avisos", []).append(f"deter {tag}: {e}"[:300])
            continue
        lays = zip_layers(dest)
        src = f"zip://{dest}!{lays[0]}"
        info = pyogrio.read_info(src)
        log(f"  {tag}: {info['features']} feições, campos {list(info['fields'])}")
        F = {c.lower(): c for c in info["fields"]}
        dcol = next(F[c] for c in F if "date" in c and "view" in c) if any("view" in c for c in F) else next(F[c] for c in F if "date" in c)
        df = pyogrio.read_dataframe(src, read_geometry=False)
        df.columns = [c.lower() for c in df.columns]
        dcol = dcol.lower()
        df["data"] = pd.to_datetime(df[dcol], errors="coerce")
        df = df[df["data"].dt.year == YEAR]
        log(f"  {tag} {YEAR}: {len(df)} alertas; classes {df['classname'].value_counts().to_dict() if 'classname' in df else '?'}")
        gcol = next((c for c in df.columns if "geocod" in c or c in ("geocode", "cod_ibge", "mun_geocod")), None)
        acol = next((c for c in df.columns if c in ("areamunkm", "areatotalkm", "area_km", "areakm")), None)
        if gcol is None or acol is None:
            raise RuntimeError(f"colunas inesperadas: {list(df.columns)}")
        df["cod"] = df[gcol].astype(str).str.extract(r"(\d{7})")[0]
        g = df.groupby(["cod", "classname"])[acol].agg(["sum", "count"]).reset_index()
        g.columns = ["cod", "classe", "km2", "alertas"]
        g["bioma"] = tag
        g["ultima_data"] = str(df["data"].max().date())
        out.append(g)
        urls.append(u)
    if not out:
        raise RuntimeError("nenhum DETER baixado")
    df = pd.concat(out)
    df.to_csv(OUT / "deter_municipio.csv", index=False)
    return " ; ".join(urls), len(df), str(df["ultima_data"].max())


# ------------------------------------------------------------------ Queimadas
QD = "https://dataserver-coids.inpe.br/queimadas/queimadas/focos/csv"


def read_csv_any(url):
    r = get(url, timeout=600)
    data = r.content
    if url.endswith(".zip"):
        z = zipfile.ZipFile(io.BytesIO(data))
        data = z.read([n for n in z.namelist() if n.endswith(".csv")][0])
    return pd.read_csv(io.BytesIO(data), low_memory=False)


def queimadas():
    # satélite de referência: o que aparece no arquivo anual "Brasil_sat_ref" mais recente
    ref = None
    for y in (YEAR, YEAR - 1):
        try:
            d = read_csv_any(f"{QD}/anual/Brasil_sat_ref/focos_br_ref_{y}.zip")
            log(f"  anual ref {y}: {len(d)} focos, colunas {list(d.columns)}, satélites {d['satelite'].value_counts().to_dict()}")
            ref = d["satelite"].mode()[0]
            if y == YEAR and len(d) > 1000:
                return finish_queimadas(d, f"{QD}/anual/Brasil_sat_ref/focos_br_ref_{y}.zip", f"{y} (anual, satélite de referência)")
            break
        except Exception as e:  # noqa: BLE001
            log("  anual ref:", e)
    ref = ref or "AQUA_M-T"
    parts, last = [], None
    for m in range(1, 13):
        ym = f"{YEAR}{m:02d}"
        try:
            d = read_csv_any(f"{QD}/mensal/Brasil/focos_mensal_br_{ym}.csv")
            parts.append(d[d["satelite"] == ref])
            last = ym
            log(f"  mensal {ym}: {len(d)} focos, {len(parts[-1])} do {ref}")
        except Exception as e:  # noqa: BLE001
            log(f"  mensal {ym}:", e)
            break
    # dias do mês corrente ainda sem arquivo mensal
    if last and int(last[4:]) < 12:
        nm = int(last[4:]) + 1
        for dd in range(1, 32):
            day = f"{YEAR}{nm:02d}{dd:02d}"
            try:
                d = read_csv_any(f"{QD}/diario/Brasil/focos_diario_br_{day}.csv")
                parts.append(d[d["satelite"] == ref])
                last = day
            except Exception:  # noqa: BLE001
                pass
    if not parts:
        raise RuntimeError("nenhum arquivo mensal")
    df = pd.concat(parts)
    return finish_queimadas(df, f"{QD}/mensal/Brasil/ (+ diario/Brasil/)", f"{YEAR} até {last} (satélite de referência {ref})")


def finish_queimadas(df, url, ed):
    log("  colunas:", list(df.columns))
    df = df[df.get("pais", pd.Series("Brasil", index=df.index)).astype(str).str.upper().str.startswith("BRASIL")] if "pais" in df else df
    mcol = next(c for c in df.columns if c in ("municipio_id", "id_municipio", "cod_municipio"))
    df["cod"] = df[mcol].astype("Int64").astype(str)
    g = df.groupby("cod").agg(focos=("lat", "size"), frp_medio=("frp", "mean") if "frp" in df else ("lat", "size")).reset_index()
    g.to_csv(OUT / "queimadas_municipio.csv", index=False)
    # grade 0,1° de pontos agregados (para distribuir nos hexes sem depender da malha)
    df["la"] = (df["lat"] * 10).round().astype(int)
    df["lo"] = (df["lon"] * 10).round().astype(int)
    p = df.groupby(["la", "lo"]).size().reset_index(name="focos")
    p["lat"] = p["la"] / 10
    p["lon"] = p["lo"] / 10
    p[["lat", "lon", "focos"]].to_csv(OUT / "queimadas_grade01.csv", index=False)
    if "bioma" in df:
        df.groupby("bioma").size().to_csv(OUT / "queimadas_bioma.csv")
    log(f"  queimadas: {len(df)} focos, {len(g)} municípios")
    REPORT["_queimadas_total"] = int(len(df))
    return url, len(g), ed


# ------------------------------------------------------------------ Terras indígenas
def arcgis_layer(base):
    """Todas as feições de uma camada ArcGIS REST (paginado) como GeoDataFrame."""
    import geopandas as gpd
    info = get(f"{base}?f=json", timeout=60, tries=2).json()
    log("  camada ArcGIS:", info.get("name"), [f["name"] for f in info.get("fields", [])])
    parts, off = [], 0
    while True:
        j = get(f"{base}/query?where=1%3D1&outFields=*&outSR=4326&f=geojson&resultOffset={off}&resultRecordCount=200",
                timeout=300, tries=5).json()
        feats = j.get("features", [])
        if not feats:
            break
        parts.append(gpd.GeoDataFrame.from_features(feats, crs=4326))
        off += len(feats)
        if len(feats) < 200 and not j.get("exceededTransferLimit") and not j.get("properties", {}).get("exceededTransferLimit"):
            break
    if not parts:
        raise RuntimeError("camada vazia")
    return pd.concat(parts, ignore_index=True)


def ti():
    import geopandas as gpd
    base = "geoserver.funai.gov.br/geoserver/Funai/ows?service=WFS&version=1.0.0&request=GetFeature&typeName=Funai%3Atis_poligonais"
    dest = TMP / "ti.dat"

    def fn(u):
        if "/MapServer/" in u:
            return arcgis_layer(u)
        if u.startswith("terrabrasilis:"):
            parts = []
            for lay in u.split(":", 1)[1].split(","):
                j = get(f"{WFS}&request=GetFeature&typeNames={lay}&outputFormat=application/json&srsName=EPSG:4674", timeout=600).json()
                g = gpd.GeoDataFrame.from_features(j["features"], crs=4674)
                log(f"  {lay}: {len(g)} feições, colunas {list(g.columns)[:20]}")
                parts.append(g)
            return pd.concat(parts, ignore_index=True)
        download(u, dest, timeout=900)
        if zipfile.is_zipfile(dest):
            return gpd.read_file(f"zip://{dest}")
        return gpd.read_file(dest)
    cands = [f"https://{base}&outputFormat=application%2Fjson", f"https://{base}&outputFormat=SHAPE-ZIP",
             f"http://{base}&outputFormat=application%2Fjson",
             "https://geo.infrasa.gov.br/server/rest/services/Terras_Ind%C3%ADgenas/MapServer/0",
             "terrabrasilis:" + ",".join(f"prodes-{b}:indigenous_area_{n}" for b, n in (
                 ("legal-amz", "legal_amazon"), ("cerrado-nb", "cerrado_biome"), ("caatinga-nb", "caatinga_biome"),
                 ("mata-atlantica-nb", "mata_atlantica_biome"), ("pampa-nb", "pampa_biome"), ("pantanal-nb", "pantanal_biome")))]
    url, g = first_ok(cands, fn)
    log(f"  TI: {len(g)} feições, colunas {list(g.columns)}")
    if g.crs is None:
        g = g.set_crs(4674)
    fcol = next((c for c in g.columns if c.lower().startswith("fase")), None)
    if fcol:
        log("  fases:", g[fcol].value_counts().to_dict())
    g.drop(columns="geometry").to_csv(OUT / "ti_lista.csv", index=False)
    g = g.to_crs(EA)
    m = per_mun_area(g)
    m.to_csv(OUT / "ti_municipio.csv", index=False)
    dissolved_geojson(g, "ti_contorno.geojson")
    return url, len(g), time.strftime("%Y-%m-%d") + f" ({len(g)} feições)"


# ------------------------------------------------------------------ Unidades de conservação
NAMES: dict = {}


def uc():
    import geopandas as gpd
    cands = []
    for pkg in ("unidadesdeconservacao", "unidades-de-conservacao", "cnuc"):
        try:
            j = get(f"https://dados.mma.gov.br/api/3/action/package_show?id={pkg}", timeout=60, tries=1).json()
            for r in j["result"]["resources"]:
                log("  recurso MMA:", r.get("name"), r.get("format"), r.get("url"), r.get("last_modified") or r.get("created"))
                if "sharepoint.com" in r["url"]:
                    m_ = re.match(r"https://([^/]+)/:u:/g/personal/([^/]+)/([^?]+)", r["url"])
                    if m_:
                        r["url"] = f"https://{m_.group(1)}/personal/{m_.group(2)}/_layouts/15/download.aspx?share={m_.group(3)}"
                    cands.append((r.get("last_modified") or r.get("created") or "", r["url"]))
                    NAMES[r["url"]] = r.get("name") or ""
                    continue
                if (r.get("format") or "").lower() in ("shp", "zip", "shapefile", "geojson", "gpkg") or r["url"].lower().endswith((".zip", ".shp")):
                    cands.append((r.get("last_modified") or r.get("created") or "", r["url"]))
                    NAMES[r["url"]] = r.get("name") or ""
        except Exception as e:  # noqa: BLE001
            log(f"  CKAN {pkg}:", e)
    try:
        j = get("https://dados.mma.gov.br/api/3/action/package_search?q=unidades%20conservacao&rows=20", timeout=60, tries=1).json()
        for p in j["result"]["results"]:
            log("  pacote MMA:", p["name"])
            for r in p["resources"]:
                if r["url"].lower().endswith(".zip") and ("shp" in r["url"].lower() or "uc" in r["url"].lower()):
                    cands.append((r.get("last_modified") or r.get("created") or "", r["url"]))
    except Exception as e:  # noqa: BLE001
        log("  CKAN busca:", e)
    urls = [u for _, u in sorted(set(cands), reverse=True)]
    urls += ["https://dados.mma.gov.br/dataset/44b6dc8a-dc82-4a84-8d95-1b0da7c85dac/resource/9ec98f66-44ad-4397-8583-a1d9cc3a9835/download/shp_cnuc_2025_03.zip",
             "https://www.gov.br/icmbio/pt-br/assuntos/dados_geoespaciais/mapa-tematico-e-dados-geoestatisticos-das-unidades-de-conservacao-federais/limiteucsfederais_a.zip"]
    log("  candidatos UC:", urls)
    dest = TMP / "uc.zip"

    def fn(u):
        download(u, dest)
        lays = zip_layers(dest)
        shp = [l for l in lays if l.lower().endswith(".shp") and "pont" not in l.lower() and "_pt" not in l.lower()] or lays
        try:
            return gpd.read_file(f"zip://{dest}!{shp[0]}", engine="pyogrio")
        except UnicodeDecodeError as e:
            log("  utf-8 truncado no dbf, relendo em latin1 e recodificando:", repr(e)[:120])
        g = gpd.read_file(f"zip://{dest}!{shp[0]}", engine="pyogrio", encoding="latin1")
        for c in g.columns:
            if g[c].dtype == object and c != "geometry":
                g[c] = g[c].map(lambda v: v.encode("latin1").decode("utf-8", errors="replace") if isinstance(v, str) else v)
        return g
    url, g = first_ok(urls, fn)
    log(f"  UC: {len(g)} feições, colunas {list(g.columns)}")
    if g.crs is None:
        g = g.set_crs(4674)
    gcol = next((c for c in g.columns if c.lower() in ("grupo", "group", "grupo_uc")), None)
    ccol = next((c for c in g.columns if c.lower() in ("categoria", "categori3", "cat_uc", "categoria_")), None)
    log("  grupos:", g[gcol].value_counts().to_dict() if gcol else None, "categorias:", g[ccol].value_counts().to_dict() if ccol else None)
    g.drop(columns="geometry").to_csv(OUT / "uc_lista.csv", index=False)
    g = g.to_crs(EA)

    def grp(row):
        c = str(row[ccol]).upper() if ccol else ""
        if ("PROTE" in c and "AMBIENTAL" in c) or c.strip() == "APA":
            return "apa"
        gv = str(row[gcol]).upper() if gcol else ""
        return "pi" if ("INTEGRAL" in gv or gv == "PI") else "us"
    g["grp"] = g.apply(grp, axis=1)
    log("  grp:", g["grp"].value_counts().to_dict())
    m = per_mun_area(g, by="grp")
    m.to_csv(OUT / "uc_municipio.csv", index=False)
    tot = per_mun_area(g[g["grp"] != "apa"])
    tot.to_csv(OUT / "uc_sem_apa_municipio.csv", index=False)
    dissolved_geojson(g[g["grp"] != "apa"], "uc_contorno.geojson")
    ed = re.search(r"(20\d\d[_-]?\d\d)", NAMES.get(url, "") + " " + url)
    return url, len(g), ed.group(1) if ed else time.strftime("%Y-%m-%d")


def sonda():
    """Lista camadas WFS do TerraBrasilis ligadas a PRODES e os campos de yearly_deforestation."""
    names = []
    for ws in ("", "prodes-legal-amz/", "prodes-cerrado-nb/", "prodes-amazon-nb/", "prodes-brasil-nb/"):
        try:
            caps = get(f"{TB}/geoserver/{ws}ows?service=WFS&version=1.1.0&request=GetCapabilities", timeout=180, tries=1).text
            nm = re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", caps)
            log(f"  {ws or 'global'}: {len(nm)} camadas")
            log("   ", [n for n in nm if any(k in n.lower() for k in ("prodes", "yearly", "accum", "munic", "increment"))][:300])
            names += nm
        except Exception as e:  # noqa: BLE001
            log(f"  caps {ws}:", e)
    for lay in sorted({n for n in names if n.endswith("yearly_deforestation") or "accumulated" in n or "munic" in n.lower()}):
        try:
            d = get(f"{TB}/geoserver/ows?service=WFS&version=2.0.0&request=DescribeFeatureType&typeNames={lay}&outputFormat=application/json", timeout=60, tries=1).json()
            log(f"  {lay}:", [(p['name'], p.get('localType')) for p in d['featureTypes'][0]['properties']])
            h = get(f"{TB}/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames={lay}&resultType=hits", timeout=120, tries=1).text
            log("    hits:", re.findall(r'numberMatched="(\d+)"', h))
            f1 = get(f"{TB}/geoserver/ows?service=WFS&version=2.0.0&request=GetFeature&typeNames={lay}&count=2&outputFormat=application/json", timeout=120, tries=1).json()
            log("    exemplo:", [x["properties"] for x in f1["features"]])
        except Exception as e:  # noqa: BLE001
            log(f"  {lay}:", e)
    for u in ("https://terrabrasilis.dpi.inpe.br/app/dashboard/deforestation/biomes/legal_amazon/rates",
              "https://terrabrasilis.dpi.inpe.br/dashboard/api/v1/redis-cli/config/prodes-legal-amz",
              "https://terrabrasilis.dpi.inpe.br/dashboard/api/v1/redis-cli/datasets",
              "https://terrabrasilis.dpi.inpe.br/file-delivery/download/prodes-legal-amz/shape",
              "https://terrabrasilis.dpi.inpe.br/file-delivery/download/prodes-cerrado-nb/shape",
              "https://terrabrasilis.dpi.inpe.br/download/dataset/legal-amz-prodes/vector/",
              "https://terrabrasilis.dpi.inpe.br/download/dataset/cerrado-prodes/vector/"):
        try:
            r = requests.get(u, headers=UA, timeout=60, stream=True)
            log(f"  {u}: {r.status_code} {r.headers.get('content-type')} {r.headers.get('content-length')} {next(r.iter_content(400), b'')[:400]!r}")
        except Exception as e:  # noqa: BLE001
            log(f"  {u}:", e)
    return "sonda", len(names), "-"


TARGETS = {f.__name__: f for f in (malha, queimadas, ti, uc, deter, prodes_amz, prodes_cerrado, sonda)}

if __name__ == "__main__":
    names = sys.argv[2:] or list(TARGETS)
    for name in names:
        t0 = time.time()
        log(f"== {name}")
        try:
            url, n, ed = TARGETS[name]()
            REPORT[name] = {"ok": True, "url": url, "linhas": int(n), "edicao": str(ed), "seg": round(time.time() - t0, 1)}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            REPORT[name] = {"ok": False, "erro": str(e)[:1500], "seg": round(time.time() - t0, 1)}
        log(json.dumps(REPORT[name], ensure_ascii=False)[:600])
        json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)
