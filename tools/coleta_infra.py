"""Coleta de infraestrutura oficial (roda no GitHub Actions; a rede local não alcança gov.br).

Uso: python tools/coleta_infra.py <pasta_saida> [alvo ...]
Alvos: snv, infrasa, energia, antaq, anac (padrão: todos). Cada alvo é independente (try/except) e grava arquivos
compactos já reduzidos (linhas simplificadas em GeoJSON com coordenadas arredondadas; tabelas agregadas por porto e
por aeroporto) + coleta.json com status, URL e edição.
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
from urllib.parse import urljoin, quote, unquote

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:3] or ["snv", "infrasa", "energia", "antaq", "anac"]  # 3º argumento em diante: sub-alvos
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
S = requests.Session()
S.headers.update(UA)
STATUS: dict = {}


def log(*a):
    print(*a, flush=True)


def get(url, **kw):
    kw.setdefault("timeout", 180)
    last = None
    for k in range(4):
        try:
            r = S.get(url, **kw)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            log("  falhou", url, e)
            time.sleep(3 + 4 * k)
    raise last


def links_of(url):
    html = get(url).text
    return [urljoin(url, h) for h in re.findall(r'href="([^"]+)"', html)]


def save_status():
    json.dump(STATUS, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)


def alvo(nome):
    def deco(fn):
        def run():
            if nome not in ALVOS:
                return
            log(f"\n===== {nome} =====")
            t0 = time.time()
            try:
                info = fn() or {}
                STATUS[nome] = {"status": "ok", **info}
            except Exception as e:  # noqa: BLE001
                traceback.print_exc()
                STATUS[nome] = {"status": "erro", "erro": repr(e)[:500]}
            STATUS[nome]["segundos"] = round(time.time() - t0)
            save_status()
        return run
    return deco


# ---------------------------------------------------------------- geometria ----------------------------------------

def reduce_gdf(gdf, keep_re, tol=0.004, name="x"):
    """Reprojeta para WGS84, simplifica (tol graus ~ 400 m), mantém colunas que casam keep_re, grava GeoJSON."""
    import geopandas as gpd  # noqa: F401
    if gdf.crs is not None and gdf.crs.to_epsg() != 4326:
        gdf = gdf.to_crs(4326)
    log(f"  {name}: {len(gdf)} feições; colunas: {list(gdf.columns)}")
    for c in gdf.columns:
        if c == "geometry":
            continue
        try:
            vc = gdf[c].astype(str).value_counts()
            if len(vc) <= 40:
                log(f"    {c}: {dict(vc.head(40))}")
            else:
                log(f"    {c}: {len(vc)} valores; ex. {list(vc.index[:6])}")
        except Exception:  # noqa: BLE001
            pass
    cols = [c for c in gdf.columns if c != "geometry" and re.search(keep_re, c, re.I)]
    g = gdf[cols + ["geometry"]].copy()
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    if tol:
        g["geometry"] = g.geometry.simplify(tol, preserve_topology=False)
    g = g[g.geometry.notna() & ~g.geometry.is_empty]
    for c in cols:
        if str(g[c].dtype).startswith("datetime"):
            g[c] = g[c].astype(str)
    path = OUT / f"{name}.geojson"
    txt = g.to_json(drop_id=True)
    # arredonda coordenadas para 4 casas (~11 m)
    txt = re.sub(r"(-?\d+\.\d{4})\d+", r"\1", txt)
    path.write_text(txt)
    log(f"  gravado {path} ({path.stat().st_size // 1024} kB, {len(g)} feições, colunas {cols})")
    return {"arquivo": path.name, "feicoes": len(g), "colunas": cols}


def arcgis_json(url, **params):
    params.setdefault("f", "json")
    return get(url, params=params, timeout=300).json()


def arcgis_walk(base, max_services=400):
    """Lista todas as camadas de um servidor ArcGIS REST: [(url_camada, nome_servico, nome_camada, tipo_geom)]."""
    out = []
    seen = 0

    def walk(folder_url):
        nonlocal seen
        try:
            j = arcgis_json(folder_url)
        except Exception as e:  # noqa: BLE001
            log("  walk falhou", folder_url, e)
            return
        for f in j.get("folders", []) or []:
            walk(f"{base}/{quote(f)}")
        for s in j.get("services", []) or []:
            if s.get("type") not in ("MapServer", "FeatureServer"):
                continue
            seen += 1
            if seen > max_services:
                return
            su = f"{base}/{quote(s['name'])}/{s['type']}"
            try:
                lj = arcgis_json(su + "/layers")
            except Exception as e:  # noqa: BLE001
                log("  layers falhou", su, e)
                continue
            for L in lj.get("layers", []) or []:
                out.append((f"{su}/{L['id']}", s["name"], L.get("name"), L.get("geometryType"),
                            [f.get("name") for f in (L.get("fields") or [])]))
    walk(base)
    return out


def arcgis_download(layer_url, where="1=1", page=1000, max_feat=200000):
    """Baixa uma camada ArcGIS como GeoDataFrame (paginando por objectid)."""
    import geopandas as gpd
    meta = arcgis_json(layer_url)
    oid = meta.get("objectIdField") or next((f["name"] for f in meta.get("fields", []) if f.get("type") == "esriFieldTypeOID"), "OBJECTID")
    jid = arcgis_json(layer_url + "/query", where=where, returnIdsOnly="true")
    ids = jid.get("objectIds") or []
    ids = sorted(ids)[:max_feat]
    log(f"  {layer_url}: {len(ids)} ids (oid {oid}); resposta {str(jid)[:200] if not ids else ''}")
    page = min(page, meta.get("maxRecordCount") or page)
    frames = []
    if not ids:
        # paginação por deslocamento (servidores que não devolvem a lista de ids)
        off = 0
        while off < max_feat:
            r = get(layer_url + "/query", params={"where": where, "outFields": "*", "f": "geojson", "outSR": 4326,
                                                  "maxAllowableOffset": 0.002, "resultOffset": off,
                                                  "resultRecordCount": page, "orderByFields": oid}, timeout=300)
            g = gpd.read_file(io.BytesIO(r.content)) if r.content.strip() else gpd.GeoDataFrame()
            log(f"    offset {off}: {len(g)}")
            if g.empty:
                break
            frames.append(g)
            if len(g) < page:
                break
            off += len(g)
    for k in range(0, len(ids), page):
        chunk = ids[k:k + page]
        w = f"{oid} >= {chunk[0]} AND {oid} <= {chunk[-1]}"
        r = get(layer_url + "/query", params={"where": w, "outFields": "*", "f": "geojson", "outSR": 4326,
                                              "maxAllowableOffset": 0.002}, timeout=300)
        frames.append(gpd.read_file(io.BytesIO(r.content)))
    if not frames:
        return gpd.GeoDataFrame()
    return gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=4326)


# ---------------------------------------------------------------- DNIT SNV ------------------------------------------

@alvo("snv")
def snv():
    import geopandas as gpd
    page = "https://www.gov.br/dnit/pt-br/assuntos/atlas-e-mapas/pnv-e-snv"
    cands = []
    try:
        ls = links_of(page)
        for u in ls:
            if re.search(r"dnitcloud|\.zip|shape|snv|SNV", u):
                log("  link:", u)
        # sub-páginas com 'snv'
        subs = [u for u in ls if "gov.br/dnit" in u and re.search(r"snv|shape|pnv", u, re.I) and u != page][:30]
        for su in subs:
            try:
                for u in links_of(su):
                    if re.search(r"dnitcloud|\.zip", u):
                        log("  link (sub", su, "):", u)
                        cands.append(u)
            except Exception:  # noqa: BLE001
                pass
        cands += [u for u in ls if re.search(r"dnitcloud|\.zip", u)]
    except Exception as e:  # noqa: BLE001
        log("  página SNV falhou", e)
    # conhecido (julho/2025)
    cands.append("https://servicos.dnit.gov.br/dnitcloud/index.php/s/oTpPRmYs5AAdiNr/download")
    seen, tried = set(), []
    for u in cands:
        if u in seen:
            continue
        seen.add(u)
        uu = u if (u.endswith("/download") or u.endswith(".zip")) else (u.rstrip("/") + "/download" if "dnitcloud" in u else u)
        try:
            r = get(uu, timeout=600)
        except Exception as e:  # noqa: BLE001
            tried.append((uu, repr(e)[:100]))
            continue
        cd = r.headers.get("content-disposition", "")
        log("  baixado", uu, len(r.content) // 1024, "kB", cd)
        if not r.content[:2] == b"PK":
            tried.append((uu, "não é zip"))
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        names = z.namelist()
        log("  zip:", names[:40])
        # zip aninhado
        inner = [n for n in names if n.lower().endswith(".zip")]
        if inner and not any(n.lower().endswith(".shp") for n in names):
            inner.sort()
            z = zipfile.ZipFile(io.BytesIO(z.read(inner[-1])))
            names = z.namelist()
            log("  zip interno:", inner[-1], names[:40])
        tmp = Path("/tmp/snv")
        tmp.mkdir(exist_ok=True)
        z.extractall(tmp)
        shps = sorted(tmp.rglob("*.shp"), key=lambda p: p.stat().st_size, reverse=True)
        if not shps:
            tried.append((uu, "sem shp"))
            continue
        gdf = gpd.read_file(shps[0])
        edic = re.search(r"(20\d{4}[A-Z]?)", cd + " " + " ".join(names) + " " + str(shps[0]))
        info = reduce_gdf(gdf, r"br|uf|super|jur|tipo|coin|obra|codigo|situ|rod|ext|km|desc|sg_|vl_", tol=0.004, name="snv")
        return {"url": uu, "edicao": edic.group(1) if edic else None, "shp": shps[0].name, **info, "tentativas": tried}
    # fallback: geoserver do DNIT (WFS)
    try:
        caps = get("https://servicos.dnit.gov.br/dnitgeo/geoserver/ows",
                   params={"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"}).text
        names = sorted(set(re.findall(r"<Name>([^<]+)</Name>", caps)))
        log("  WFS camadas:", [n for n in names if re.search(r"snv|rodo|ferro|porto|aero", n, re.I)])
        snvl = [n for n in names if re.search(r"snv", n, re.I)]
        if snvl:
            r = get("https://servicos.dnit.gov.br/dnitgeo/geoserver/ows", params={
                "service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": snvl[0],
                "outputFormat": "application/json", "srsName": "EPSG:4326"}, timeout=900)
            gdf = gpd.read_file(io.BytesIO(r.content))
            info = reduce_gdf(gdf, r"br|uf|super|jur|tipo|coin|obra|codigo|situ|rod|desc|sg_|vl_", name="snv")
            return {"url": "WFS " + snvl[0], "edicao": None, **info, "tentativas": tried}
    except Exception as e:  # noqa: BLE001
        tried.append(("WFS", repr(e)[:100]))
    raise RuntimeError(f"SNV indisponível: {tried}")


# ---------------------------------------------------------------- Infra S.A. (ONTL) ---------------------------------

def pick_layers(catalog, pat, geom=None, notpat=None):
    out = []
    for u, svc, nm, gt, fields in catalog:
        s = f"{svc} {nm}"
        if re.search(pat, s, re.I) and (not notpat or not re.search(notpat, s, re.I)) and (geom is None or gt == geom):
            out.append((u, svc, nm, gt, fields))
    return out


@alvo("infrasa")
def infrasa():
    """Servidor ArcGIS da Infra S.A. (ONTL / Ministério dos Transportes): ferrovias com situação, portos, rodovias
    estaduais se houver. Grava o catálogo inteiro para conferência."""
    info = {}
    catalog = []
    for base in ["https://geo.infrasa.gov.br/server/rest/services",
                 "https://minfrageo.infraestrutura.gov.br/server/rest/services",
                 "https://sig.infrasa.gov.br/server/rest/services"]:
        try:
            cat = arcgis_walk(base)
            log(f"  {base}: {len(cat)} camadas")
            catalog += cat
        except Exception as e:  # noqa: BLE001
            log("  falhou", base, e)
    (OUT / "infrasa_catalogo.json").write_text(json.dumps(catalog, ensure_ascii=False))
    for u, svc, nm, gt, fields in catalog:
        if re.search(r"ferro|rodov|estadu|porto|portu|aero|transmiss|subesta|energ", f"{svc} {nm}", re.I):
            log(f"  [{gt}] {u} :: {svc} / {nm} :: {fields[:25]}")
    info["camadas"] = len(catalog)

    def best(cands):
        # prefere camada com campo de situação/operação e mais recente pelo nome do serviço
        def score(c):
            f = " ".join(c[4] or [])
            return (bool(re.search(r"situ|opera|status|estado", f, re.I)), len(c[4] or []))
        return sorted(cands, key=score, reverse=True)

    ferro = best(pick_layers(catalog, r"ferrov", "esriGeometryPolyline", r"planej|projet|propost|estud"))
    if not ferro:
        ferro = best(pick_layers(catalog, r"ferrov", "esriGeometryPolyline"))
    for u, svc, nm, gt, fields in ferro[:4]:
        try:
            gdf = arcgis_download(u)
            if len(gdf) < 20:
                continue
            info["ferrovias"] = {"url": u, "servico": svc, "camada": nm,
                                 **reduce_gdf(gdf, r"situ|opera|status|ferrov|nome|bitola|concess|operad|trecho|sigla|tipo|uf|ext|estado|fase", tol=0.003, name="ferrovias")}
            break
        except Exception as e:  # noqa: BLE001
            log("  ferrovia falhou", u, e)
    est = pick_layers(catalog, r"estadu", "esriGeometryPolyline")
    est = [c for c in est if re.search(r"rodo|malha|estrad", f"{c[1]} {c[2]}", re.I)]
    for u, svc, nm, gt, fields in est[:3]:
        try:
            gdf = arcgis_download(u)
            if len(gdf) < 50:
                continue
            info["estaduais"] = {"url": u, "servico": svc, "camada": nm,
                                 **reduce_gdf(gdf, r"super|situ|rod|sigla|codigo|uf|jur|tipo|nome|pav|dupl", tol=0.004, name="rod_estaduais")}
            break
        except Exception as e:  # noqa: BLE001
            log("  estaduais falhou", u, e)
    portos = pick_layers(catalog, r"porto|portu|instala", "esriGeometryPoint")
    for u, svc, nm, gt, fields in portos[:3]:
        try:
            gdf = arcgis_download(u)
            if len(gdf) < 10:
                continue
            info["portos_pontos"] = {"url": u, "servico": svc, "camada": nm,
                                     **reduce_gdf(gdf, r".", tol=0, name="portos_pontos")}
            break
        except Exception as e:  # noqa: BLE001
            log("  portos falhou", u, e)
    if "ferrovias" not in info:
        raise RuntimeError("nenhuma camada de ferrovia baixada")
    return info


# ---------------------------------------------------------------- energia (EPE / ANEEL) -----------------------------

@alvo("energia")
def energia():
    info = {}
    catalog = []
    for base in ["https://gisepeprd2.epe.gov.br/arcgis/rest/services",
                 "https://gisepeprd1.epe.gov.br/arcgis/rest/services",
                 "https://sigel.aneel.gov.br/arcgis/rest/services"]:
        try:
            cat = arcgis_walk(base, max_services=250)
            log(f"  {base}: {len(cat)} camadas")
            catalog += cat
        except Exception as e:  # noqa: BLE001
            log("  falhou", base, e)
    (OUT / "energia_catalogo.json").write_text(json.dumps(catalog, ensure_ascii=False))
    for u, svc, nm, gt, fields in catalog:
        if re.search(r"transmiss|subesta|\bLT\b|\bSE\b", f"{svc} {nm}", re.I):
            log(f"  [{gt}] {u} :: {svc} / {nm} :: {fields[:20]}")
    no = r"planej|futur|expans|propost|leil|estud|PDE|previst|outorg|constru"
    lts = pick_layers(catalog, r"transmiss", "esriGeometryPolyline", no) or pick_layers(catalog, r"transmiss", "esriGeometryPolyline")
    lts.sort(key=lambda c: (0 if "epe" in c[0] else 1, 0 if re.search(r"exist", c[2] or "", re.I) else 1))
    for u, svc, nm, gt, fields in lts[:4]:
        try:
            gdf = arcgis_download(u)
            if len(gdf) < 100:
                continue
            info["linhas"] = {"url": u, "servico": svc, "camada": nm,
                              **reduce_gdf(gdf, r"tens|kv|nome|concess|ano|opera|situ|ext|circ|agente", tol=0.004, name="linhas_transmissao")}
            break
        except Exception as e:  # noqa: BLE001
            log("  LT falhou", u, e)
    ses = pick_layers(catalog, r"subesta", "esriGeometryPoint", no) or pick_layers(catalog, r"subesta", "esriGeometryPoint")
    ses.sort(key=lambda c: (0 if "epe" in c[0] else 1, 0 if re.search(r"exist", c[2] or "", re.I) else 1))
    for u, svc, nm, gt, fields in ses[:4]:
        try:
            gdf = arcgis_download(u)
            if len(gdf) < 50:
                continue
            info["subestacoes"] = {"url": u, "servico": svc, "camada": nm,
                                   **reduce_gdf(gdf, r"tens|kv|nome|concess|ano|opera|situ|agente|propri", tol=0, name="subestacoes")}
            break
        except Exception as e:  # noqa: BLE001
            log("  SE falhou", u, e)
    if not info:
        raise RuntimeError("nenhuma camada de energia baixada")
    return info


# ---------------------------------------------------------------- ANTAQ ---------------------------------------------

def read_txt(z, suffix):
    n = next((n for n in z.namelist() if n.lower().endswith(suffix.lower())), None)
    if not n:
        raise KeyError(suffix)
    raw = z.read(n)
    for enc in ("utf-8-sig", "latin-1"):
        try:
            return pd.read_csv(io.BytesIO(raw), sep=";", encoding=enc, dtype=str, low_memory=False), n
        except UnicodeDecodeError:
            continue
    raise ValueError(n)


@alvo("antaq")
def antaq():
    import socket
    info = {"anos": {}}
    hosts = ["web3.antaq.gov.br", "web.antaq.gov.br", "ea.antaq.gov.br", "estatistico.antaq.gov.br", "portal.antaq.gov.br",
             "antaq.gov.br", "www.antaq.gov.br", "dados.antaq.gov.br", "web2.antaq.gov.br", "sophia.antaq.gov.br"]
    for h in hosts:
        try:
            log("  DNS", h, sorted({a[4][0] for a in socket.getaddrinfo(h, 443)}))
        except Exception as e:  # noqa: BLE001
            log("  DNS", h, "falhou", e)
    # links do portal que apontem para hosts da ANTAQ
    for pg in ["https://www.gov.br/antaq/pt-br/assuntos/estatistica", "https://www.gov.br/antaq/pt-br/central-de-conteudos/paineis",
               "https://www.gov.br/antaq/pt-br/acesso-a-informacao/dados-abertos",
               "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/estatisticos-aquaviarios",
               "https://www.gov.br/antaq/pt-br/acesso-a-informacao/dados-abertos/plano-de-dados-abertos"]:
        try:
            for u in links_of(pg):
                if re.search(r"antaq\.gov\.br", u) and not u.startswith("https://www.gov.br") or re.search(r"\.zip|txt|estatistic|painel|qlik|sense|powerbi", u, re.I):
                    log("  link", pg.rsplit("/", 1)[-1], u)
        except Exception as e:  # noqa: BLE001
            log("  página falhou", pg, e)
    bases = [f"https://{h}/ea/txt/{{ano}}.zip" for h in ("web3.antaq.gov.br", "web.antaq.gov.br", "ea.antaq.gov.br", "www.antaq.gov.br")]
    bases += [f"http://web3.antaq.gov.br/ea/txt/{{ano}}.zip"]
    # cópias do Internet Archive (o servidor da ANTAQ está fora do ar para fora do Brasil)
    bases += ["https://web.archive.org/web/2026id_/https://web3.antaq.gov.br/ea/txt/{ano}.zip",
              "https://web.archive.org/web/2025id_/https://web3.antaq.gov.br/ea/txt/{ano}.zip",
              "https://web.archive.org/web/2026id_/http://web3.antaq.gov.br/ea/txt/{ano}.zip"]
    try:
        cdx = S.get("https://web.archive.org/cdx/search/cdx", params={"url": "web3.antaq.gov.br/ea/txt/*", "output": "json", "limit": 200}, timeout=120).json()
        for row in cdx[1:]:
            log("  wayback", row)
    except Exception as e:  # noqa: BLE001
        log("  cdx falhou", e)
    for ano in (2025, 2024, 2026):
        r = None
        for b in bases:
            url = b.format(ano=ano)
            try:
                r = S.get(url, timeout=900)
                r.raise_for_status()
                if r.content[:2] != b"PK":
                    log("  não é zip", url)
                    r = None
                    continue
                break
            except Exception as e:  # noqa: BLE001
                log("  falhou", url, repr(e)[:120])
                r = None
        if r is None:
            info["anos"][ano] = "indisponível"
            continue
        z = zipfile.ZipFile(io.BytesIO(r.content))
        log("  zip", ano, z.namelist())
        at, n1 = read_txt(z, "Atracacao.txt")
        ca, n2 = read_txt(z, "Carga.txt")
        log("  atracacao cols:", list(at.columns))
        log("  carga cols:", list(ca.columns))
        peso = next(c for c in ca.columns if re.search(r"VLPesoCargaBruta", c, re.I))
        ca[peso] = pd.to_numeric(ca[peso].str.replace(",", ".", regex=False), errors="coerce")
        keep_at = [c for c in at.columns if re.search(r"IDAtracacao|CDTUP|Porto Atraca|Complexo|Tipo da Autoridade|Munic|^UF$|SGUF|Mes|Ano|Terminal|Apelido", c, re.I)]
        df = ca.merge(at[keep_at], on="IDAtracacao", how="left")
        nav = next((c for c in ca.columns if re.search(r"Tipo Navega", c, re.I)), None)
        sent = next((c for c in ca.columns if re.search(r"Sentido", c, re.I)), None)
        porto = next(c for c in at.columns if re.search(r"Porto Atraca", c, re.I))
        meses = sorted(set(df[next(c for c in at.columns if re.fullmatch(r"M[eê]s", c, re.I))].dropna())) if any(re.fullmatch(r"M[eê]s", c, re.I) for c in at.columns) else []
        log("  meses:", meses, "navegação:", dict(df[nav].value_counts()) if nav else None, "sentido:", dict(df[sent].value_counts()) if sent else None)
        grp = [c for c in ["CDTUP", porto, "Complexo Portuário", "Tipo da Autoridade Portuária", "Município", "UF", "SGUF"] if c in df.columns]
        base = df.groupby(grp, dropna=False)[peso].sum().rename("toneladas")
        parts = [base]
        if nav:
            parts.append(df.pivot_table(index=grp, columns=nav, values=peso, aggfunc="sum").add_prefix("nav_"))
        if sent:
            parts.append(df.pivot_table(index=grp, columns=sent, values=peso, aggfunc="sum").add_prefix("sent_"))
        nat = df.groupby(grp, dropna=False)["IDAtracacao"].nunique().rename("atracacoes")
        parts.append(nat)
        out = pd.concat(parts, axis=1).reset_index().sort_values("toneladas", ascending=False)
        p = OUT / f"antaq_{ano}.csv"
        out.to_csv(p, index=False)
        log(f"  gravado {p}: {len(out)} instalações, {out['toneladas'].sum() / 1e6:.1f} Mt")
        log(out.head(25).to_string())
        info["anos"][ano] = {"arquivo": p.name, "url": url, "instalacoes": len(out), "meses": meses,
                             "mt": round(float(out["toneladas"].sum()) / 1e6, 1)}
        del at, ca, df
    if not any(isinstance(v, dict) for v in info["anos"].values()):
        # alternativa: texto das apresentações oficiais do Estatístico Aquaviário (ranking de portos e TUPs)
        for u in ["https://ea.antaq.gov.br/", "https://web.antaq.gov.br/ea/", "https://ea.antaq.gov.br/ea/"]:
            try:
                r = S.get(u, timeout=60)
                log("  sonda", u, r.status_code, r.text[:300].replace("\n", " "))
            except Exception as e:  # noqa: BLE001
                log("  sonda", u, e)
        import pdfplumber
        pdfs = {"anuario2025": "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/arquivos-plone-4-0-publicacoes-da-antaq/Anuario2025.pdf/@@display-file/file",
                "boletim3t2025": "https://www.gov.br/antaq/pt-br/central-de-conteudos/estudos-e-pesquisas-da-antaq-1/BoletimEstatstico3T2025v1.0.pdf",
                "anuario2024": "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/arquivos-plone-4-0-publicacoes-da-antaq/Anurio2024.pdf/@@display-file/file"}
        for k, u in pdfs.items():
            try:
                r = get(u, timeout=600)
                with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                    pages = [f"=== página {i + 1}\n" + (pg.extract_text() or "") for i, pg in enumerate(pdf.pages)]
                (OUT / f"antaq_{k}.txt").write_text("\n".join(pages))
                log(f"  {k}: {len(pages)} páginas")
                info["anos"][k] = {"arquivo": f"antaq_{k}.txt", "url": u, "paginas": len(pages)}
            except Exception as e:  # noqa: BLE001
                log("  pdf falhou", k, e)
        try:
            for u in links_of("https://www.gov.br/antaq/pt-br/central-de-conteudos/informacoes-geograficas"):
                if re.search(r"\.zip|shape|kml|geojson|download|arcgis|mapa", u, re.I):
                    log("  geo link", u)
        except Exception as e:  # noqa: BLE001
            log("  geo falhou", e)
    if not any(isinstance(v, dict) for v in info["anos"].values()):
        raise RuntimeError("ANTAQ indisponível")
    return info


@alvo("infrasa2")
def infrasa2():
    """Camadas diretas da Infra S.A. (ONTL): SNV (Rodovias_Federais), estaduais, ferrovias, terminais portuários,
    aeroportos e linhas de transmissão/subestações da EPE (webmap oficial)."""
    B = "https://geo.infrasa.gov.br/server/rest/services"
    alvos = {
        "rod_federais": (f"{B}/Rodovias_Federais/MapServer/0", r".", 0.004),
        "rod_estaduais": (f"{B}/Rodovias_Estaduais/MapServer/0", r"uf|via|superficie|tipo|jurisdicao|exte", 0.004),
        "ferrovias_operacao": (f"{B}/{quote('Ferrovias_Concedidas_em_operação')}/MapServer/0", r".", 0.003),
        "ferrovias_valec": (f"{B}/FERROVIAS_VALEC_NOME/MapServer/0", r".", 0.003),
        "terminais_portuarios": (f"{B}/{quote('Terminais_Portuárias')}/MapServer/0", r".", 0),
        "aeroportos_infrasa": (f"{B}/Aeroportos/MapServer/0", r".", 0),
        "linhas_transmissao": ("https://gisepeprd2.epe.gov.br/arcgis/rest/services/SMA/Webmap_EPE_Sistema_Eletrico_Existente/MapServer/9",
                               r"Nome|Ano|Concess|Tens|Exten", 0.004),
        "subestacoes": ("https://gisepeprd2.epe.gov.br/arcgis/rest/services/SMA/Webmap_EPE_Sistema_Eletrico_Existente/MapServer/8",
                        r"Nome|Ano|Concess|Tens|CD_MUN", 0),
    }
    # camadas da pasta Ferroviario/Base_Ferroviaria (listar e baixar linhas)
    try:
        lj = arcgis_json(f"{B}/Ferroviario/Base_Ferroviaria/MapServer/layers")
        for L in lj.get("layers", []):
            log("  Base_Ferroviaria", L["id"], L.get("name"), L.get("geometryType"), [f["name"] for f in L.get("fields") or []])
            if L.get("geometryType") == "esriGeometryPolyline":
                alvos[f"base_ferroviaria_{L['id']}"] = (f"{B}/Ferroviario/Base_Ferroviaria/MapServer/{L['id']}", r".", 0.003)
    except Exception as e:  # noqa: BLE001
        log("  Base_Ferroviaria falhou", e)
    info = {}
    so = [a for a in sys.argv[3:]]
    for nome, (u, keep, tol) in alvos.items():
        if so and nome not in so:
            continue
        try:
            meta = arcgis_json(u)
            log(f"  {nome}: {meta.get('name')} :: {(meta.get('description') or '')[:400]}")
            gdf = arcgis_download(u)
            info[nome] = {"url": u, "camada": meta.get("name"), **reduce_gdf(gdf, keep, tol=tol, name=nome)}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            info[nome] = {"erro": repr(e)[:300]}
    return info


@alvo("ibgerail")
def ibgerail():
    """Ferrovias da Base Cartográfica Contínua 1:250.000 do IBGE (BC250), pelo WFS do IBGE, com a situação física e
    o campo operacional de cada trecho."""
    import geopandas as gpd
    base = "https://geoservicos.ibge.gov.br/geoserver/wfs"
    caps = get(base, params={"service": "WFS", "version": "2.0.0", "request": "GetCapabilities"}, timeout=300).text
    names = sorted(set(re.findall(r"<(?:wfs:)?Name>([^<]+)</(?:wfs:)?Name>", caps)))
    fer = [n for n in names if re.search(r"ferrov", n, re.I)]
    log("  camadas com 'ferrov':", fer)
    log("  camadas BC250:", [n for n in names if "BC250" in n][:80])
    def year(n):
        m = re.search(r"BC250_(\d{4})", n)
        return int(m.group(1)) if m else 0
    cand = sorted([n for n in fer if "BC250" in n and re.search(r"trecho", n, re.I)], key=year, reverse=True)
    log("  ordem:", cand)
    info = {}
    for n in cand[:3]:
        try:
            frames, start, page = [], 0, 5000
            while True:
                r = get(base, params={"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": n,
                                      "outputFormat": "application/json", "srsName": "EPSG:4326", "count": page,
                                      "startIndex": start, "sortBy": "id"}, timeout=600)
                try:
                    j = r.json()
                    log("    total:", j.get("numberMatched"), j.get("totalFeatures"), "devolvidos:", j.get("numberReturned"))
                except Exception:  # noqa: BLE001
                    log("    resposta:", r.text[:300])
                g = gpd.read_file(io.BytesIO(r.content))
                log(f"    {n} start {start}: {len(g)}")
                if g.empty:
                    break
                frames.append(g)
                start += len(g)  # o servidor limita cada página (500), então segue até vir vazio
                if start > 200000:
                    break
            if not frames:
                continue
            gdf = gpd.GeoDataFrame(pd.concat(frames, ignore_index=True), crs=frames[0].crs)
            info[n] = reduce_gdf(gdf, r"nome|situa|operac|bitola|eletri|nrlinhas|jurisd|administ|concess|posicao|tipo|sigla|codtrecho",
                                 tol=0.003, name="ferrovias_ibge")
            info[n]["camada"] = n
            break
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            info[n] = {"erro": repr(e)[:300]}
    if not any("arquivo" in v for v in info.values()):
        raise RuntimeError(f"sem ferrovias do IBGE: {info}")
    return info


@alvo("antaqimg")
def antaqimg():
    """Páginas das apresentações oficiais do Estatístico Aquaviário como PNG (os rankings de portos são imagens)."""
    import pdfplumber
    pdfs = {"anuario2025": "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/arquivos-plone-4-0-publicacoes-da-antaq/Anuario2025.pdf/@@display-file/file",
            "boletim3t2025": "https://www.gov.br/antaq/pt-br/central-de-conteudos/estudos-e-pesquisas-da-antaq-1/BoletimEstatstico3T2025v1.0.pdf/@@download/file",
            "ea1s25": "https://www.gov.br/antaq/pt-br/central-de-conteudos/publicacoes-da-antaq/arquivos-plone-4-0-publicacoes-da-antaq/EA1S25.pdf/@@display-file/file"}
    info = {}
    for k, u in pdfs.items():
        try:
            r = get(u, timeout=600)
            if r.content[:4] != b"%PDF":
                log("  não é PDF", k, r.headers.get("content-type"), r.text[:200])
                continue
            d = OUT / f"img_{k}"
            d.mkdir(exist_ok=True)
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                for i, pg in enumerate(pdf.pages):
                    pg.to_image(resolution=110).save(d / f"p{i + 1:02d}.png")
                    (d / f"p{i + 1:02d}.txt").write_text(pg.extract_text() or "")
                info[k] = {"url": u, "paginas": len(pdf.pages)}
            log("  ", k, info[k])
        except Exception as e:  # noqa: BLE001
            log("  falhou", k, e)
    if not info:
        raise RuntimeError("sem PDFs")
    return info


# ---------------------------------------------------------------- ANAC ----------------------------------------------

@alvo("anac")
def anac():
    base = "https://sistemas.anac.gov.br/dadosabertos/Voos%20e%20opera%C3%A7%C3%B5es%20a%C3%A9reas/Dados%20Estat%C3%ADsticos%20do%20Transporte%20A%C3%A9reo/"
    info = {}
    files = []
    try:
        ls = links_of(base)
        files = [u for u in ls if re.search(r"\.(csv|zip|txt|json)$", u, re.I)]
        log("  arquivos:", [unquote(u.rsplit('/', 1)[-1]) for u in files])
    except Exception as e:  # noqa: BLE001
        log("  listagem falhou", e)
    # prefere arquivos anuais 2024–2026; senão o arquivo completo
    anuais = [u for u in files if re.search(r"202[456]", unquote(u))]
    alvo_urls = anuais or [u for u in files if re.search(r"Dados_?Estat", unquote(u), re.I) and u.lower().endswith(".csv")] or [base + "Dados_Estatisticos.csv"]
    log("  usando:", alvo_urls)
    aggs = []
    for url in alvo_urls:
        tmp = Path("/tmp/anac_" + re.sub(r"\W", "_", unquote(url.rsplit('/', 1)[-1])))
        with S.get(url, stream=True, timeout=1800) as r:
            r.raise_for_status()
            with open(tmp, "wb") as fh:
                for b in r.iter_content(1 << 20):
                    fh.write(b)
        log("  baixado", url, tmp.stat().st_size // (1 << 20), "MB")
        src = tmp
        if tmp.read_bytes()[:2] == b"PK":
            z = zipfile.ZipFile(tmp)
            n = [x for x in z.namelist() if x.lower().endswith((".csv", ".txt"))][0]
            z.extract(n, "/tmp/anac_x")
            src = Path("/tmp/anac_x") / n
        head = open(src, "rb").read(4000)
        enc = "utf-8-sig"
        try:
            head.decode("utf-8")
        except UnicodeDecodeError:
            enc = "latin-1"
        lines = head.decode(enc, errors="replace").splitlines()
        skip = 0
        for k, ln in enumerate(lines[:5]):
            if ";" in ln and re.search(r"ANO|EMPRESA", ln, re.I):
                skip = k
                break
        log("  cabeçalho:", lines[skip][:600])
        cols = [c.strip().strip('"') for c in lines[skip].split(";")]
        want = [c for c in cols if re.search(r"^ANO$|^M[EÊ]S$|AEROPORTO_DE_(ORIGEM|DESTINO)_(SIGLA|NOME|UF|MUNIC|PA[IÍ]S)|PASSAGEIROS_(PAGOS|GRATIS|GR[AÁ]TIS)|CARGA_(PAGA|GRATIS|GR[AÁ]TIS)_KG|^NATUREZA|^GRUPO_DE_VOO|DECOLAGENS", c, re.I)]
        log("  colunas usadas:", want)
        for ch in pd.read_csv(src, sep=";", encoding=enc, skiprows=skip, usecols=want, dtype=str, chunksize=400000, low_memory=False):
            ano = next(c for c in ch.columns if re.fullmatch(r"ANO", c, re.I))
            ch = ch[ch[ano].isin(["2024", "2025", "2026"])]
            if ch.empty:
                continue
            num = [c for c in ch.columns if re.search(r"PASSAGEIROS|CARGA|DECOLAGENS", c, re.I)]
            for c in num:
                ch[c] = pd.to_numeric(ch[c].str.replace(",", ".", regex=False), errors="coerce").fillna(0)
            pax = [c for c in num if "PASSAGEIROS" in c.upper()]
            carga = [c for c in num if "CARGA" in c.upper()]
            ch["pax"] = ch[pax].sum(axis=1)
            ch["carga_kg"] = ch[carga].sum(axis=1)
            mes = next((c for c in ch.columns if re.fullmatch(r"M[EÊ]S", c, re.I)), None)
            for lado in ("ORIGEM", "DESTINO"):
                k = [c for c in ch.columns if f"AEROPORTO_DE_{lado}_" in c.upper()]
                g = ch.groupby([ano] + ([mes] if mes else []) + k, dropna=False)[["pax", "carga_kg"]].sum().reset_index()
                g = g.rename(columns={c: c.upper().replace(f"AEROPORTO_DE_{lado}_", "") for c in k})
                g["lado"] = "emb" if lado == "ORIGEM" else "desemb"
                aggs.append(g)
        tmp.unlink(missing_ok=True)
    if not aggs:
        raise RuntimeError("ANAC sem linhas de 2024–2026")
    allg = pd.concat(aggs, ignore_index=True)
    ano = next(c for c in allg.columns if re.fullmatch(r"ANO", c, re.I))
    mes = next((c for c in allg.columns if re.fullmatch(r"M[EÊ]S", c, re.I)), None)
    keys = [c for c in allg.columns if c not in ("pax", "carga_kg", ano, mes)]
    meses = allg.groupby(ano)[mes].agg(lambda s: sorted(set(s))) if mes else None
    out = allg.groupby([ano] + keys, dropna=False)[["pax", "carga_kg"]].sum().reset_index()
    p = OUT / "anac_aeroportos.csv"
    out.to_csv(p, index=False)
    log(f"  gravado {p}: {len(out)} linhas")
    emb = out[out["lado"] == "emb"].sort_values("pax", ascending=False)
    log(emb.head(30).to_string())
    info.update({"arquivo": p.name, "urls": alvo_urls, "linhas": len(out),
                 "meses": {str(k): list(map(str, v)) for k, v in (meses.items() if meses is not None else [])}})
    return info


if __name__ == "__main__":
    for fn in (snv, infrasa, infrasa2, energia, antaq, antaqimg, ibgerail, anac):
        fn()
    save_status()
    log(json.dumps(STATUS, ensure_ascii=False, indent=1))
