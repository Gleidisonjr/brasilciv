"""Coleta de vulnerabilidade climática e desastres (roda no GitHub Actions, onde gov.br, IBGE e NOAA são acessíveis).

Alvos independentes (cada um com try/except); grava arquivos compactos em <saida>/ e o relatório <saida>/coleta.json.

    python tools/coleta_clima2.py coleta [alvo ...]

Alvos:
  atlas       Atlas Digital de Desastres no Brasil (MIDR), base consolidada 1991–2025 (CSV, valores corrigidos);
              grava só os registros de 2013 em diante, com todas as colunas (atlas_2013.csv.gz) e o dicionário.
  s2id        tentativa de obter os reconhecimentos de 2026 do S2iD (relatório público); registra o que encontrar.
  risco       IBGE "População em áreas de risco no Brasil" (2010, BATER): varre os diretórios do FTP e baixa as tabelas.
  cemaden     listas oficiais de municípios: monitorados pelo Cemaden (PDFs de 2021 e de 2024) e cadastro nacional de
              municípios suscetíveis a enxurradas/inundações/deslizamentos (Casa Civil, Nota Técnica 1/2025, Anexo I).
              Grava o texto extraído (pdfplumber); o parsing é feito no pipeline.
  adapta      AdaptaBrasil MCTI: índices municipais de risco/vulnerabilidade/exposição/ameaça (API mapa-dados).
  clima       NOAA CPC Global Unified (gauge-based, 0,5°): chuva diária e temperaturas máx./mín. diárias, 1991–2026,
              recortadas ao Brasil por OPeNDAP (ou download do ano, se o OPeNDAP falhar) e reduzidas por célula a:
              totais/médias anuais, climatologia mensal 1991–2020 e meses de 2024–2026.
"""
from __future__ import annotations

import gzip
import io
import json
import re
import sys
import time
import traceback
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT.parent / "_tmp_clima2"
TMP.mkdir(exist_ok=True)
REPORT: dict = {}


def log(*a):
    print(*a, flush=True)


def get(url, timeout=300, tries=3, stream=False, **kw):
    last = ""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=stream, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def download(url, dest: Path, timeout=1800):
    with get(url, timeout=timeout, stream=True) as r, open(dest, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    return dest


def save_report():
    (OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1), encoding="utf-8")


# ----------------------------------------------------------------------------------------------------------- atlas
ATLAS = "https://atlasdigital.mdr.gov.br/arquivos/2026/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado"


ATLAS_PAGES = ["https://atlasdigital.mdr.gov.br/paginas/downloads.xhtml", "https://atlasdigital.mdr.gov.br/",
               "https://atlasdigital.mdr.gov.br/arquivos/", "https://atlasdigital.mdr.gov.br/arquivos/2026/"]


def atlas_url():
    try:
        h = requests.head(ATLAS + ".csv", headers=UA, timeout=60, allow_redirects=True)
        log("atlas HEAD", h.status_code, h.headers.get("content-length"))
        if h.status_code == 200:
            return ATLAS + ".csv"
    except Exception as e:  # noqa: BLE001
        log("atlas HEAD falhou", e)
    cands = []
    for pg in ATLAS_PAGES:
        try:
            r = get(pg, timeout=60, tries=2)
            ls = [urljoin(pg, x) for x in re.findall(r'href="([^"]+)"', r.text)]
            log("atlas página", pg, [x for x in ls if re.search(r"(csv|xlsx|zip|arquivos)", x, re.I)][:60])
            cands += [x for x in ls if re.search(r"BD_Atlas.*\.(csv|zip|xlsx)$", x, re.I)]
        except Exception as e:  # noqa: BLE001
            log("atlas página falhou", pg, e)
    if not cands:
        raise RuntimeError("URL do BD do Atlas não encontrada")
    cands.sort(key=lambda x: (x.lower().endswith(".csv"), x))
    return cands[-1]


def t_atlas():
    global ATLAS
    url = atlas_url()
    log("atlas usando", url)
    if url.lower().endswith(".zip"):
        import zipfile
        z = TMP / "atlas.zip"
        download(url, z)
        with zipfile.ZipFile(z) as zf:
            nm = next(n for n in zf.namelist() if n.lower().endswith(".csv"))
            (TMP / "atlas.csv").write_bytes(zf.read(nm))
    elif url.lower().endswith(".xlsx"):
        download(url, TMP / "atlas.xlsx")
        pd.read_excel(TMP / "atlas.xlsx", dtype=str).to_csv(TMP / "atlas.csv", sep=";", index=False)
    else:
        download(url, TMP / "atlas.csv")
    ATLAS = url.rsplit(".", 1)[0]
    dest = TMP / "atlas.csv"
    raw = dest.read_bytes()
    enc = "utf-8-sig"
    try:
        raw.decode("utf-8")
    except UnicodeDecodeError:
        enc = "latin-1"
    head = raw[:5000].decode(enc, errors="ignore")
    sep = ";" if head.count(";") > head.count(",") else ","
    df = pd.read_csv(dest, sep=sep, encoding=enc, dtype=str, low_memory=False)
    log("atlas: linhas", len(df), "colunas", list(df.columns))
    log(df.head(3).T.to_string()[:6000])
    # coluna de data/ano
    ycol = next((c for c in df.columns if c.strip().lower() in ("ano", "ano_evento")), None)
    if ycol is None:
        dcol = next(c for c in df.columns if "data" in c.lower())
        yr = pd.to_datetime(df[dcol], errors="coerce", dayfirst=True).dt.year
    else:
        yr = pd.to_numeric(df[ycol], errors="coerce")
    log("atlas: registros por ano", yr.value_counts().sort_index().to_dict())
    sub = df[yr >= 2013]
    with gzip.open(OUT / "atlas_2013.csv.gz", "wt", encoding="utf-8") as f:
        sub.to_csv(f, index=False)
    # dicionário de colunas: valores distintos das colunas categóricas pequenas
    dic = {}
    for c in df.columns:
        u = df[c].dropna().unique()
        dic[c] = {"n_distintos": int(len(u)), "exemplos": [str(x) for x in u[:60]] if len(u) <= 200 else [str(x) for x in u[:8]]}
    (OUT / "atlas_colunas.json").write_text(json.dumps(dic, ensure_ascii=False, indent=1), encoding="utf-8")
    REPORT["atlas"] = {"status": "ok", "url": ATLAS + ".csv", "edicao": "v1.1 de 06/08/2026 (1991–2025)",
                       "linhas_total": int(len(df)), "linhas_2013": int(len(sub)),
                       "bytes": (OUT / "atlas_2013.csv.gz").stat().st_size}


# ------------------------------------------------------------------------------------------------------------ s2id
def t_s2id():
    tried = {}
    for u in ["https://s2id.mi.gov.br/paginas/relatorios/", "https://s2id.mi.gov.br/paginas/series/",
              "https://dados.gov.br/api/publico/conjuntos-dados?nomeConjuntoDados=s2id&pagina=1",
              "https://www.gov.br/mdr/pt-br/assuntos/protecao-e-defesa-civil/sistema-integrado-de-informacoes-sobre-desastres"]:
        try:
            r = get(u, timeout=60, tries=2)
            links = sorted(set(re.findall(r'href="([^"]+)"', r.text)))
            interessantes = [urljoin(u, x) for x in links if re.search(r"(xls|csv|zip|reconhec|serie|relat)", x, re.I)]
            tried[u] = {"status": r.status_code, "links": interessantes[:80]}
            log("s2id", u, len(links), "links;", interessantes[:40])
        except Exception as e:  # noqa: BLE001
            tried[u] = {"erro": str(e)[:300]}
            log("s2id falhou", u, e)
    REPORT["s2id"] = {"status": "sondagem", "tentativas": tried}


# ----------------------------------------------------------------------------------------------------------- risco
RISCO_DIRS = [
    "https://geoftp.ibge.gov.br/organizacao_do_territorio/tipologias_do_territorio/populacao_em_areas_de_risco_no_brasil/",
    "https://ftp.ibge.gov.br/Populacao_em_areas_de_risco_no_Brasil/",
    "https://geoftp.ibge.gov.br/informacoes_ambientais/estudos_ambientais/populacao_em_areas_de_risco_no_brasil/",
]


def crawl(base, depth=0, seen=None):
    seen = seen if seen is not None else set()
    if depth > 4 or base in seen:
        return []
    seen.add(base)
    r = get(base, timeout=60, tries=2)
    out = []
    for h in re.findall(r'href="([^"?#]+)"', r.text):
        if h.startswith(("/", "http", "..")) and not h.startswith(base):
            if not urljoin(base, h).startswith(base):
                continue
        u = urljoin(base, h)
        if not u.startswith(base) or u == base:
            continue
        if u.endswith("/"):
            out += crawl(u, depth + 1, seen)
        else:
            out.append(u)
    return out


def t_risco():
    files, roots = [], []
    for d in RISCO_DIRS:
        try:
            f = crawl(d)
            log("risco:", d, len(f), "arquivos")
            for x in f:
                log("   ", x)
            files += f
            roots.append(d)
        except Exception as e:  # noqa: BLE001
            log("risco: diretório falhou", d, e)
    got = []
    dest_dir = OUT / "risco"
    dest_dir.mkdir(exist_ok=True)
    for u in files:
        if not re.search(r"\.(xls|xlsx|ods|csv|txt|pdf|zip)$", u, re.I):
            continue
        try:
            h = requests.head(u, headers=UA, timeout=60, allow_redirects=True)
            size = int(h.headers.get("content-length", 0))
            if size > 40e6 or (u.lower().endswith(".zip") and size > 15e6) or (u.lower().endswith(".pdf") and size > 15e6):
                log("   pulado (grande)", u, size)
                continue
            name = re.sub(r"[^A-Za-z0-9._-]", "_", u.split("/", 3)[-1])[-120:]
            download(u, dest_dir / name)
            got.append({"url": u, "file": name, "bytes": (dest_dir / name).stat().st_size})
        except Exception as e:  # noqa: BLE001
            log("   falhou", u, e)
    # texto dos PDFs (tabelas por município costumam estar no PDF da publicação, se não houver planilha)
    REPORT["risco"] = {"status": "ok" if got else "sem arquivos", "diretorios": roots, "arquivos": got}


# --------------------------------------------------------------------------------------------------------- cemaden
PDFS = {
    "cemaden_1038_2021": "https://www.gov.br/cemaden/pt-br/cemaden-amplia-a-lista-de-municipios-monitorados-de-1038-para-1133/MunicipiosMonitorados2021.pdf",
    "cemaden_95_2024": "https://www.gov.br/cemaden/pt-br/cemaden-amplia-a-lista-de-municipios-monitorados-de-1038-para-1133/95_munic_Lista_.pdf",
    "casacivil_suscetiveis_2025": "https://www.gov.br/casacivil/pt-br/assuntos/cadastro-de-municipios-suscetiveis-a-eventos-de-enxurradas-e-inundacoes/NotaTecnica1.2025_SADJVISEPACCCeAnexoI.pdf",
    "midr_prioritarios_2024": "https://www.gov.br/mdr/pt-br/centrais-de-conteudo/publicacoes/protecao-e-defesa-civil-sedec/municpios_prioritarios_2024.pdf",
}


def t_cemaden():
    import pdfplumber
    rep = {}
    for k, u in PDFS.items():
        try:
            r = get(u, timeout=180)
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                pages = []
                for i, pg in enumerate(pdf.pages):
                    txt = pg.extract_text() or ""
                    tabs = pg.extract_tables() or []
                    pages.append(f"=== página {i + 1}\n{txt}")
                    for t in tabs:
                        pages.append("=== tabela\n" + "\n".join("|".join("" if c is None else str(c) for c in row) for row in t))
            (OUT / f"{k}.txt").write_text("\n".join(pages), encoding="utf-8")
            rep[k] = {"url": u, "paginas": len(pdf.pages), "bytes_pdf": len(r.content)}
            log(k, "ok", len(pdf.pages), "páginas")
        except Exception as e:  # noqa: BLE001
            rep[k] = {"url": u, "erro": str(e)[:300]}
            log(k, "falhou", e)
    REPORT["cemaden"] = {"status": "ok", "arquivos": rep}


# ---------------------------------------------------------------------------------------------------------- adapta
AB = "https://sistema.adaptabrasil.mcti.gov.br/api/mapa-dados/BR/municipio/{id}/{ano}/null/adaptabrasil"
AB_IDS = {  # id: (ano, descrição)
    2: (2020, "Recursos hídricos: risco de estresse hídrico"), 3: (2020, "RH: vulnerabilidade"), 4: (2020, "RH: exposição"),
    5: (2020, "RH: ameaça de escassez hídrica"), 6: (2020, "RH: sensibilidade"), 7: (2020, "RH: capacidade adaptativa"),
    60001: (2015, "Desastres: risco de deslizamento"), 60002: (2015, "Deslizamento: vulnerabilidade"),
    60003: (2015, "Deslizamento: exposição"), 60004: (2015, "Deslizamento: ameaça"),
    60005: (2015, "Deslizamento: capacidade adaptativa"), 60006: (2015, "Deslizamento: sensibilidade"),
    60041: (2015, "Desastres: risco de inundações, enxurradas e alagamentos"), 60042: (2015, "Inundação: vulnerabilidade"),
    60043: (2015, "Inundação: exposição"), 60044: (2015, "Inundação: ameaça"),
    60045: (2015, "Inundação: capacidade adaptativa"), 60046: (2015, "Inundação: sensibilidade"),
    5001: (2017, "Segurança alimentar: risco à disponibilidade de alimentos"), 5002: (2017, "SA disp.: vulnerabilidade"),
    5005: (2017, "SA disp.: sensibilidade"), 5006: (2017, "SA disp.: capacidade adaptativa"),
}


def t_adapta():
    rows, rep = [], {}
    for i, (ano, desc) in AB_IDS.items():
        u = AB.format(id=i, ano=ano)
        try:
            j = get(u, timeout=120).json()
            if i == 2:
                log("adapta exemplo:", json.dumps(j, ensure_ascii=False)[:1500])
            items = j if isinstance(j, list) else (j.get("values") or j.get("data") or j.get("features") or [])
            n = 0
            for it in items:
                if not isinstance(it, dict):
                    continue
                p = it.get("properties", it)
                rows.append({"indicador": i, "ano": ano, **{k: p.get(k) for k in p if not isinstance(p.get(k), (dict, list))}})
                n += 1
            rep[i] = {"url": u, "ano": ano, "desc": desc, "n": n}
            log("adapta", i, ano, desc, n)
        except Exception as e:  # noqa: BLE001
            rep[i] = {"url": u, "erro": str(e)[:300]}
            log("adapta falhou", i, e)
    if rows:
        pd.DataFrame(rows).to_csv(OUT / "adaptabrasil.csv", index=False)
    REPORT["adapta"] = {"status": "ok" if rows else "falhou", "indicadores": rep}


# ----------------------------------------------------------------------------------------------------------- clima
BOX = dict(lat=(-34.5, 6.0), lon=(285.0, 326.5))  # Brasil em 0–360
PSL_DAP = "https://psl.noaa.gov/thredds/dodsC/Datasets/{ds}/{var}.{ano}.nc"
PSL_DL = "https://downloads.psl.noaa.gov/Datasets/{ds}/{var}.{ano}.nc"
VARS = {"precip": "cpc_global_precip", "tmax": "cpc_global_temp", "tmin": "cpc_global_temp"}


def load_year(var, ano):
    import xarray as xr
    ds_name = VARS[var]
    try:
        ds = xr.open_dataset(PSL_DAP.format(ds=ds_name, var=var, ano=ano))
        da = ds[var].sel(lat=slice(*BOX["lat"][::-1]) if ds.lat[0] > ds.lat[-1] else slice(*BOX["lat"]),
                         lon=slice(*BOX["lon"])).load()
        return da, "opendap"
    except Exception as e:  # noqa: BLE001
        log(f"  opendap falhou {var} {ano}: {str(e)[:200]}; baixando o ano inteiro")
    dest = TMP / f"{var}.{ano}.nc"
    download(PSL_DL.format(ds=ds_name, var=var, ano=ano), dest)
    ds = xr.open_dataset(dest)
    da = ds[var].sel(lat=slice(*BOX["lat"][::-1]) if ds.lat[0] > ds.lat[-1] else slice(*BOX["lat"]),
                     lon=slice(*BOX["lon"])).load()
    ds.close()
    dest.unlink()
    return da, "download"


def t_clima():
    import numpy as np
    anos = list(range(1991, 2027))
    annual, monthly, modo = [], [], {}
    for ano in anos:
        per = {}
        for var in VARS:
            for k in range(3):
                try:
                    da, m = load_year(var, ano)
                    break
                except Exception as e:  # noqa: BLE001
                    log(f"  tentativa {k + 1} falhou {var} {ano}: {e}")
                    time.sleep(20)
            else:
                raise RuntimeError(f"{var} {ano} indisponível")
            modo[f"{var}{ano}"] = m
            per[var] = da
        p = per["precip"]
        tm = (per["tmax"] + per["tmin"]) / 2
        # mensal: chuva total (mm) e nº de dias válidos; temperatura média (°C)
        pm = p.resample(time="MS").sum(min_count=1)
        pn = p.notnull().resample(time="MS").sum()
        tmm = tm.resample(time="MS").mean()
        tn = tm.notnull().resample(time="MS").sum()
        df = pd.DataFrame({
            "lat": np.repeat(pm.lat.values, pm.lon.size)[None, :].repeat(pm.time.size, 0).ravel(),
            "lon": np.tile(pm.lon.values, pm.lat.size)[None, :].repeat(pm.time.size, 0).ravel(),
            "ano": np.repeat(pm.time.dt.year.values, pm.lat.size * pm.lon.size),
            "mes": np.repeat(pm.time.dt.month.values, pm.lat.size * pm.lon.size),
            "prcp": pm.values.ravel(), "prcp_dias": pn.values.ravel(),
            "tmed": tmm.reindex(time=pm.time).values.ravel(), "tmed_dias": tn.reindex(time=pm.time).values.ravel(),
        })
        df = df[df.prcp.notna() | df.tmed.notna()]
        df["lon"] = df.lon - 360
        monthly.append(df)
        log(f"clima {ano}: {len(df)} célula-mês; modos", {v: modo[f'{v}{ano}'] for v in VARS},
            "último dia", str(p.time.values[-1])[:10])
    m = pd.concat(monthly, ignore_index=True)
    m["lat"], m["lon"] = m.lat.round(2), m.lon.round(2)
    # 1) climatologia mensal 1991–2020 por célula
    base = m[(m.ano >= 1991) & (m.ano <= 2020)]
    clim = base.groupby(["lat", "lon", "mes"]).agg(prcp_normal=("prcp", "mean"), tmed_normal=("tmed", "mean"),
                                                    anos_prcp=("prcp", "count"), anos_tmed=("tmed", "count")).reset_index()
    clim.round(3).to_csv(OUT / "cpc_normal_mensal_1991_2020.csv.gz", index=False, compression="gzip")
    # 2) anual por célula (só anos completos: 12 meses com ≥ 25 dias válidos)
    ok = m.assign(okp=(m.prcp_dias >= 25), okt=(m.tmed_dias >= 25))
    g = ok.groupby(["lat", "lon", "ano"])
    an = pd.DataFrame({"prcp": g.prcp.sum(min_count=1), "tmed": g.tmed.mean(),
                       "meses_p": g.okp.sum(), "meses_t": g.okt.sum()}).reset_index()
    an.loc[an.meses_p < 12, "prcp"] = None
    an.loc[an.meses_t < 12, "tmed"] = None
    an.round(3).to_csv(OUT / "cpc_anual.csv.gz", index=False, compression="gzip")
    # 3) meses de 2024 em diante, por célula
    rec = m[m.ano >= 2024]
    rec.round(3).to_csv(OUT / "cpc_mensal_2024.csv.gz", index=False, compression="gzip")
    last = rec[rec.prcp_dias >= 25].groupby("ano").mes.max().to_dict()
    REPORT["clima"] = {"status": "ok", "fonte": "NOAA CPC Global Unified Gauge-Based Analysis (precip, tmax, tmin), 0,5°",
                       "urls": [PSL_DAP, PSL_DL], "anos": [anos[0], anos[-1]], "ultimo_mes_completo": last,
                       "celulas": int(clim[["lat", "lon"]].drop_duplicates().shape[0]),
                       "modo": {k: v for k, v in modo.items() if v != "opendap"}}


# --------------------------------------------------------------------------------------------------------- pop2010
POP2010 = "https://servicodados.ibge.gov.br/api/v3/agregados/1378/periodos/2010/variaveis/93?localidades=N6[all]"


def t_pop2010():
    """População residente do Censo 2010 por município (SIDRA, tabela 1378, variável 93), denominador da população
    em áreas de risco de 2010 (IBGE/Cemaden)."""
    j = get(POP2010, timeout=300).json()
    rows = []
    for r in j[0]["resultados"]:
        for s in r["series"]:
            rows.append({"cod": s["localidade"]["id"], "pop2010": s["serie"].get("2010")})
        log("classificações:", r.get("classificacoes"))
        break  # primeira combinação de classificações = totais
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "pop2010.csv", index=False)
    tot = pd.to_numeric(df.pop2010, errors="coerce").sum()
    log("pop2010:", len(df), "municípios, total", tot)
    REPORT["pop2010"] = {"status": "ok", "url": POP2010, "municipios": len(df), "total": int(tot)}


# ----------------------------------------------------------------------------------------------------------- chirps
CHIRPS = {
    "v3.0": "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/chirps-v3.0.{y}.{m:02d}.tif",
    "v2.0": "https://data.chc.ucsb.edu/products/CHIRPS-2.0/global_monthly/tifs/chirps-v2.0.{y}.{m:02d}.tif.gz",
}
BR_BOUNDS = (-74.0, -34.0, -34.0, 6.0)  # oeste, sul, leste, norte (múltiplos de 0,25°)


def chirps_month(tpl, y, m):
    """Lê o recorte do Brasil de um mês do CHIRPS e devolve a média em blocos de 0,25° (5 × 5 pixels de 0,05°)."""
    import gzip as gz
    import numpy as np
    import rasterio
    from rasterio.io import MemoryFile
    from rasterio.windows import from_bounds
    url = tpl.format(y=y, m=m)
    if url.endswith(".gz"):
        data = gz.decompress(get(url, timeout=600).content)
        mf = MemoryFile(data)
        src = mf.open()
    else:
        try:
            src = rasterio.open("/vsicurl/" + url)
        except Exception:  # noqa: BLE001
            mf = MemoryFile(get(url, timeout=600).content)
            src = mf.open()
    with src:
        win = from_bounds(*BR_BOUNDS, transform=src.transform).round_offsets().round_lengths()
        a = src.read(1, window=win).astype("float32")
        nod = src.nodata
    if nod is not None:
        a[a == nod] = np.nan
    a[a < 0] = np.nan
    ny, nx = a.shape[0] // 5 * 5, a.shape[1] // 5 * 5
    b = a[:ny, :nx].reshape(ny // 5, 5, nx // 5, 5)
    with np.errstate(all="ignore"):
        ok = np.isfinite(b).sum(axis=(1, 3))
        mean = np.nanmean(b, axis=(1, 3))
    mean[ok < 13] = np.nan  # pelo menos metade dos pixels de terra
    return mean


def t_chirps():
    import numpy as np
    from concurrent.futures import ThreadPoolExecutor
    for ver, tpl in CHIRPS.items():
        try:
            h = requests.head(tpl.format(y=2024, m=1), headers=UA, timeout=60, allow_redirects=True)
            log("chirps", ver, h.status_code, h.headers.get("content-length"))
            if h.status_code == 200:
                break
        except Exception as e:  # noqa: BLE001
            log("chirps head falhou", ver, e)
    else:
        raise RuntimeError("CHIRPS indisponível")
    meses = [(y, m) for y in range(1991, 2027) for m in range(1, 13)]
    res = {}

    def job(ym):
        for k in range(3):
            try:
                return ym, chirps_month(tpl, *ym)
            except Exception as e:  # noqa: BLE001
                err = e
                time.sleep(5 * (k + 1))
        return ym, err

    with ThreadPoolExecutor(6) as ex:
        for ym, r in ex.map(job, meses):
            if isinstance(r, Exception):
                log("  sem", ym, str(r)[:150])
            else:
                res[ym] = r
    log("chirps meses lidos:", len(res), "último:", max(res))
    shape = next(iter(res.values())).shape
    lats = BR_BOUNDS[3] - 0.125 - 0.25 * np.arange(shape[0])
    lons = BR_BOUNDS[0] + 0.125 + 0.25 * np.arange(shape[1])
    LA, LO = np.meshgrid(lats, lons, indexing="ij")
    base = {m: [res[(y, m)] for y in range(1991, 2021) if (y, m) in res] for m in range(1, 13)}
    rows = []
    for m in range(1, 13):
        st = np.stack(base[m])
        with np.errstate(all="ignore"):
            nrm = np.nanmean(st, axis=0)
        n = np.isfinite(st).sum(axis=0)
        msk = np.isfinite(nrm)
        rows.append(pd.DataFrame({"lat": LA[msk], "lon": LO[msk], "mes": m, "prcp_normal": nrm[msk].round(2), "anos": n[msk]}))
    pd.concat(rows).to_csv(OUT / "chirps_normal_mensal_1991_2020.csv.gz", index=False, compression="gzip")
    rows = []
    for (y, m), a in sorted(res.items()):
        if y < 2024:
            continue
        msk = np.isfinite(a)
        rows.append(pd.DataFrame({"lat": LA[msk], "lon": LO[msk], "ano": y, "mes": m, "prcp": a[msk].round(2)}))
    pd.concat(rows).to_csv(OUT / "chirps_mensal_2024.csv.gz", index=False, compression="gzip")
    # totais anuais do Brasil (caixa) para conferência da série
    tot = {f"{y}": round(float(np.nanmean(sum(res[(y, m)] for m in range(1, 13)))), 1)
           for y in range(1991, 2026) if all((y, m) in res for m in range(1, 13))}
    REPORT["chirps"] = {"status": "ok", "versao": ver, "url": tpl, "meses": len(res),
                        "ultimo_mes": "%d-%02d" % max(res), "faltando": [f"{y}-{m:02d}" for y, m in meses if (y, m) not in res],
                        "media_anual_caixa_mm": tot}


TARGETS = {"chirps": t_chirps, "pop2010": t_pop2010, "atlas": t_atlas, "s2id": t_s2id, "risco": t_risco, "cemaden": t_cemaden, "adapta": t_adapta, "clima": t_clima}

if __name__ == "__main__":
    sel = sys.argv[2:] or list(TARGETS)
    for name in sel:
        log(f"\n================ {name}")
        t0 = time.time()
        try:
            TARGETS[name]()
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            REPORT[name] = {"status": "erro", "erro": str(e)[:500]}
        REPORT.setdefault(name, {})["segundos"] = round(time.time() - t0)
        save_report()
    log(json.dumps(REPORT, ensure_ascii=False, indent=1)[:5000])
