"""Coleta de energia e transição energética (roda no GitHub Actions; a rede local não alcança gov.br).

Uso: python tools/coleta_energia.py <pasta_saida> [alvo]
Alvos: gd, siga, tarifas, consumo, solar, vento (padrão: todos). Cada alvo é independente (try/except) e grava
arquivos compactos já agregados + coleta.json com status, URL e edição. Nenhum dado pessoal sai daqui: a base de
geração distribuída tem nome e CPF/CNPJ do titular, que são descartados na leitura (só somas por município).

- gd: ANEEL, "Relação de empreendimentos de Mini e Micro Geração Distribuída" (empreendimento-geracao-distribuida.csv)
  → gd_mun.csv (município × classe × tipo de geração × ano de conexão: nº de sistemas, kW, UCs com crédito) e
  gd_distrib_mun.csv (município × distribuidora: nº de sistemas), gd_totais.json.
- siga: ANEEL SIGA (todas as fases) → siga_futuro.csv (usinas em construção e com construção não iniciada) e
  siga_fases.csv (fase × tipo: nº e MW) para conferência.
- tarifas: ANEEL, "Tarifas de aplicação das distribuidoras" → tarifas_b1.csv (B1 residencial convencional).
- consumo: EPE, consumo mensal de energia elétrica por classe e UF (planilha) e, como reserva, ANEEL SAMP.
- solar: INPE/LABREN, Atlas Brasileiro de Energia Solar 2ª ed. (2017), irradiação global horizontal média anual
  (grade 0,1°) → ghi_grade.csv.
- vento: Global Wind Atlas 3 (DTU/Banco Mundial), velocidade média a 100 m, GeoTIFF do Brasil reamostrado por média
  para 0,1° → vento100_grade.csv.
"""

from __future__ import annotations

import io
import json
import re
import sys
import time
import traceback
import zipfile
from collections import defaultdict
from pathlib import Path
from urllib.parse import urljoin

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:3] or ["gd", "siga", "tarifas", "consumo", "solar", "vento"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
S = requests.Session()
S.headers.update(UA)
STATUS: dict = {}
TMP = Path("/tmp/energia")
TMP.mkdir(exist_ok=True)
CKAN = "https://dadosabertos.aneel.gov.br/api/3/action"


def log(*a):
    print(*a, flush=True)


def get(url, **kw):
    kw.setdefault("timeout", 300)
    last = None
    for k in range(4):
        try:
            r = S.get(url, **kw)
            r.raise_for_status()
            return r
        except Exception as e:  # noqa: BLE001
            last = e
            log("  falhou", url, e)
            time.sleep(3 + 5 * k)
    raise last


def download(url, dest: Path):
    for k in range(4):
        try:
            with S.get(url, stream=True, timeout=600) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    for ch in r.iter_content(1 << 20):
                        f.write(ch)
            log(f"  baixado {url} ({dest.stat().st_size / 1e6:.1f} MB)")
            return dest
        except Exception as e:  # noqa: BLE001
            log("  falhou", url, e)
            time.sleep(5 + 10 * k)
    raise RuntimeError(f"download falhou: {url}")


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


def ckan_resources(ids, query):
    """Recursos de um conjunto de dados do portal da ANEEL: tenta os ids conhecidos e cai na busca."""
    for pid in ids:
        try:
            r = get(f"{CKAN}/package_show", params={"id": pid}, timeout=60).json()
            if r.get("success"):
                res = r["result"]["resources"]
                log(f"  pacote {pid}: " + "; ".join(f"{x.get('name')} [{x.get('format')}] {x.get('url')}" for x in res))
                return pid, res
        except Exception as e:  # noqa: BLE001
            log("  package_show", pid, e)
    r = get(f"{CKAN}/package_search", params={"q": query, "rows": 10}, timeout=60).json()
    for p in r["result"]["results"]:
        log(f"  busca '{query}': {p['name']} :: " + "; ".join(f"{x.get('name')} [{x.get('format')}]" for x in p["resources"]))
    p = r["result"]["results"][0]
    return p["name"], p["resources"]


def pick(res, *pats, fmt="csv"):
    for pat in pats:
        for x in res:
            nm = (x.get("name") or "") + " " + (x.get("url") or "")
            if re.search(pat, nm, re.I) and (not fmt or fmt in (x.get("format") or "").lower() or nm.lower().endswith("." + fmt)):
                return x
    raise RuntimeError(f"recurso não achado: {pats}")


def sniff(path: Path):
    head = open(path, "rb").read(200000)
    enc = "utf-8" if b"\xc3" in head else "latin-1"
    if head.startswith(b"\xef\xbb\xbf"):
        enc = "utf-8-sig"
    first = head.split(b"\n", 1)[0].decode(enc, "ignore")
    sep = ";" if first.count(";") >= first.count(",") else ","
    return enc, sep, first


def br(s):
    return pd.to_numeric(s.astype(str).str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce") \
        if not pd.api.types.is_numeric_dtype(s) else pd.to_numeric(s, errors="coerce")


# ---------------------------------------------------------------- 1. geração distribuída ------------------------------
@alvo("gd")
def gd():
    pid, res = ckan_resources(["relacao-de-empreendimentos-de-geracao-distribuida"], "geração distribuída empreendimentos")
    try:
        r = pick(res, r"empreendimento-geracao-distribuida\.parquet", fmt="parquet")
    except RuntimeError:
        r = pick(res, r"empreendimento-geracao-distribuida\.csv", r"empreendimento.*distribu", r"distribu")
    url = r["url"]
    if url.lower().endswith(".parquet"):
        import pyarrow.parquet as pq
        p = download(url, TMP / "gd.parquet")
        pf = pq.ParquetFile(p)
        cols = pf.schema_arrow.names
        log("  colunas:", cols, "linhas:", pf.metadata.num_rows)

        def chunks(keep):
            for b in pf.iter_batches(batch_size=400000, columns=keep):
                d = b.to_pandas()
                for c in d.columns:
                    if not pd.api.types.is_numeric_dtype(d[c]):
                        d[c] = d[c].astype("string").astype(object).where(d[c].notna(), None)
                yield d
    else:
        p = download(url, TMP / "gd.csv")
        enc, sep, first = sniff(p)
        cols = first.strip().split(sep)
        log("  colunas:", cols)

        def chunks(keep):
            yield from pd.read_csv(p, sep=sep, encoding=enc, usecols=keep, dtype=str, chunksize=400000, on_bad_lines="skip")
    cdate = next((c for c in cols if re.search(r"conex", c, re.I)), None) or next(c for c in cols if c.startswith("Dth"))
    keep = ["CodMunicipioIbge", "SigUF", "NomMunicipio", "DscClasseConsumo", "SigTipoGeracao", "DscFonteGeracao",
            "MdaPotenciaInstaladaKW", "QtdUCRecebeCredito", "SigAgente", "NomAgente", "DscModalidadeHabilitado", "DatGeracaoConjuntoDados", cdate]
    keep = [c for c in dict.fromkeys(keep) if c in cols]
    agg = defaultdict(lambda: [0, 0.0, 0])
    dist = defaultdict(int)
    tot = defaultdict(lambda: [0, 0.0])
    gerado, n_lin, max_data, sem_mun = None, 0, "", 0
    for ch in chunks(keep):
        n_lin += len(ch)
        gerado = gerado or (ch["DatGeracaoConjuntoDados"].iloc[0] if "DatGeracaoConjuntoDados" in ch else None)
        kw = br(ch["MdaPotenciaInstaladaKW"]).fillna(0)
        uc = br(ch["QtdUCRecebeCredito"]).fillna(0) if "QtdUCRecebeCredito" in ch else 0
        ano = ch[cdate].astype(str).str.extract(r"((?:19|20)\d\d)")[0].fillna("0")
        md = ch[cdate].astype(str).str[:10].max()
        max_data = max(max_data, md if isinstance(md, str) else "")
        cod = ch["CodMunicipioIbge"].astype(str).str.extract(r"(\d{6,7})")[0]
        sem_mun += int(cod.isna().sum())
        df = pd.DataFrame({"cod": cod.fillna("?"), "classe": ch["DscClasseConsumo"].fillna("?"), "tipo": ch["SigTipoGeracao"].fillna("?"),
                           "ano": ano, "kw": kw, "uc": uc, "ag": ch["SigAgente"].fillna("?")})
        g = df.groupby(["cod", "classe", "tipo", "ano"]).agg(n=("kw", "size"), kw=("kw", "sum"), uc=("uc", "sum"))
        for k, row in g.iterrows():
            a = agg[k]
            a[0] += int(row.n); a[1] += float(row.kw); a[2] += int(row.uc)
        for k, v in df.groupby(["cod", "ag"]).size().items():
            dist[k] += int(v)
        for k, row in df.groupby("tipo").agg(n=("kw", "size"), kw=("kw", "sum")).iterrows():
            tot[k][0] += int(row.n); tot[k][1] += float(row.kw)
        log(f"  {n_lin} linhas")
    out = pd.DataFrame([(*k, *v) for k, v in agg.items()], columns=["cod_ibge", "classe", "tipo", "ano_conexao", "n", "kw", "uc_credito"])
    out["kw"] = out["kw"].round(2)
    out.to_csv(OUT / "gd_mun.csv", index=False)
    pd.DataFrame([(*k, v) for k, v in dist.items()], columns=["cod_ibge", "distribuidora", "n"]).to_csv(OUT / "gd_distrib_mun.csv", index=False)
    totais = {k: {"n": v[0], "kw": round(v[1], 1)} for k, v in tot.items()}
    json.dump({"linhas": n_lin, "gerado": gerado, "data_max": max_data, "coluna_data": cdate, "sem_municipio": sem_mun,
               "por_tipo": totais}, open(OUT / "gd_totais.json", "w"), ensure_ascii=False, indent=1)
    log("  totais:", totais)
    return {"url": url, "pacote": pid, "gerado": gerado, "linhas": n_lin, "coluna_data": cdate, "data_max": max_data}


# ---------------------------------------------------------------- 2. SIGA (todas as fases) ----------------------------
@alvo("siga")
def siga():
    pid, res = ckan_resources(["siga-sistema-de-informacoes-de-geracao-da-aneel"], "SIGA sistema de informações de geração")
    r = pick(res, r"siga-empreendimentos-geracao\.csv", r"siga-empreendimentos-geracao", r"empreendimentos")
    url = r["url"]
    p = download(url, TMP / "siga.csv")
    enc, sep, first = sniff(p)
    df = pd.read_csv(p, sep=sep, encoding=enc, dtype=str)
    log("  colunas:", list(df.columns))
    for c in ("MdaPotenciaOutorgadaKw", "MdaPotenciaFiscalizadaKw", "NumCoordNEmpreendimento", "NumCoordEEmpreendimento"):
        if c in df:
            df[c] = br(df[c])
    df["mw"] = df["MdaPotenciaOutorgadaKw"] / 1000
    fases = df.groupby(["DscFaseUsina", "SigTipoGeracao"]).agg(n=("mw", "size"), mw=("mw", "sum")).reset_index()
    fases["mw"] = fases["mw"].round(1)
    fases.to_csv(OUT / "siga_fases.csv", index=False)
    log(fases.to_string())
    fut = df[df["DscFaseUsina"].fillna("") != "Operação"]
    keep = [c for c in ["NomEmpreendimento", "CodCEG", "SigUFPrincipal", "SigTipoGeracao", "DscFaseUsina", "DscOrigemCombustivel",
                        "DscFonteCombustivel", "NomFonteCombustivel", "DscTipoOutorga", "DatEntradaOperacao", "mw",
                        "NumCoordNEmpreendimento", "NumCoordEEmpreendimento", "DscMuninicpios", "DatGeracaoConjuntoDados"] if c in fut]
    fut[keep].to_csv(OUT / "siga_futuro.csv", index=False)
    return {"url": url, "pacote": pid, "gerado": str(df["DatGeracaoConjuntoDados"].iloc[0]) if "DatGeracaoConjuntoDados" in df else None,
            "usinas": len(df), "futuras": len(fut)}


# ---------------------------------------------------------------- 3. tarifas -----------------------------------------
@alvo("tarifas")
def tarifas():
    pid, res = ckan_resources(["tarifas-distribuidoras-energia-eletrica"], "tarifas homologadas distribuidoras")
    r = pick(res, r"tarifas-homologadas-distribuidoras-energia-eletrica\.csv", r"tarifas-homologadas", r"tarifa")
    url = r["url"]
    p = download(url, TMP / "tarifas.csv")
    enc, sep, first = sniff(p)
    df = pd.read_csv(p, sep=sep, encoding=enc, dtype=str)
    log("  colunas:", list(df.columns))
    for c in ("DscBaseTarifaria", "DscSubGrupo", "DscModalidadeTarifaria", "DscClasse", "DscSubClasse", "DscDetalhe", "NomPostoTarifario", "DscUnidadeTerciaria"):
        if c in df:
            log(f"  {c}:", df[c].value_counts().head(12).to_dict())
    m = (df["DscSubGrupo"] == "B1") & df["DscClasse"].str.contains("Residencial", na=False)
    sub = df[m]
    sub = sub[sub["DatFimVigencia"].fillna("9999") >= "2023-01-01"]
    sub.to_csv(OUT / "tarifas_b1.csv", index=False)
    return {"url": url, "pacote": pid, "linhas_b1": len(sub), "gerado": str(df.iloc[0, 0])}


# ---------------------------------------------------------------- 4. consumo -----------------------------------------
@alvo("consumo")
def consumo():
    info = {}
    page = "https://www.epe.gov.br/pt/publicacoes-dados-abertos/publicacoes/consumo-de-energia-eletrica"
    try:
        html = get(page, timeout=60).text
        links = [urljoin(page, h) for h in re.findall(r'href="([^"]+\.(?:xlsx?|zip))"', html, re.I)]
        log("  links EPE:", links[:30])
        for u in links:
            nm = u.rsplit("/", 1)[-1]
            if re.search(r"CONSUMO|Consumo", nm) and re.search(r"MENSAL|mensal|UF|classe|CLASSE", nm):
                d = download(u, OUT / re.sub(r"[^\w.\-]", "_", nm))
                info.setdefault("epe", []).append({"url": u, "bytes": d.stat().st_size})
    except Exception as e:  # noqa: BLE001
        log("  EPE falhou", e)
        info["epe_erro"] = repr(e)[:300]
    # reserva: SAMP da ANEEL (mercado por distribuidora e classe)
    try:
        pid, res = ckan_resources(["samp"], "SAMP mercado distribuidoras")
        for x in res:
            log("   samp:", x.get("name"), x.get("format"), x.get("url"), x.get("size"))
        cand = [x for x in res if (x.get("format") or "").lower() == "csv" and re.search(r"202[56]", (x.get("name") or "") + (x.get("url") or ""))]
        if cand:
            u = cand[-1]["url"]
            p = download(u, TMP / "samp.csv")
            enc, sep, first = sniff(p)
            log("  colunas SAMP:", first)
            df = pd.read_csv(p, sep=sep, encoding=enc, dtype=str, nrows=5)
            log(df.to_string())
            full = pd.read_csv(p, sep=sep, encoding=enc, dtype=str)
            for c in full.columns:
                if full[c].nunique() < 60:
                    log(f"   {c}:", full[c].value_counts().head(60).to_dict())
            if p.stat().st_size < 45e6:
                full.to_csv(OUT / "samp.csv.gz", index=False, compression="gzip")
            info["samp"] = {"url": u, "pacote": pid}
    except Exception as e:  # noqa: BLE001
        log("  SAMP falhou", e)
        info["samp_erro"] = repr(e)[:300]
    if not info.get("epe") and not info.get("samp"):
        raise RuntimeError(json.dumps(info))
    return info


# ---------------------------------------------------------------- 5. potencial solar ---------------------------------
@alvo("solar")
def solar():
    url = "https://labren.ccst.inpe.br/projetos/atlas_2017/GLOBAL_HORIZONTAL_(csv).zip"
    p = download(url, TMP / "ghi.zip")
    z = zipfile.ZipFile(p)
    log("  arquivos:", z.namelist())
    nm = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    raw = z.read(nm)
    enc = "utf-8" if b"\xc3" in raw[:100000] else "latin-1"
    txt = raw.decode(enc)
    sep = ";" if txt.split("\n", 1)[0].count(";") > txt.split("\n", 1)[0].count(",") else ","
    df = pd.read_csv(io.StringIO(txt), sep=sep)
    log("  colunas:", list(df.columns), len(df))
    log(df.head().to_string())
    cl = {c.upper(): c for c in df.columns}
    lon, lat = cl.get("LON"), cl.get("LAT")
    ann = cl.get("ANNUAL") or next(c for c in df.columns if re.search(r"ANN|ANUAL", c, re.I))
    out = pd.DataFrame({"lon": br(df[lon]).round(3), "lat": br(df[lat]).round(3), "ghi_wh_m2_dia": br(df[ann]).round(0)})
    out.to_csv(OUT / "ghi_grade.csv", index=False)
    return {"url": url, "arquivo": nm, "pontos": len(out), "edicao": "Atlas Brasileiro de Energia Solar, 2ª ed. (2017)"}


# ---------------------------------------------------------------- 6. potencial eólico --------------------------------
@alvo("vento")
def vento():
    import numpy as np
    import rasterio
    from rasterio.enums import Resampling
    url = "https://globalwindatlas.info/api/gis/country/BRA/wind-speed/100"
    p = download(url, TMP / "vento.tif")
    with rasterio.open(p) as src:
        log("  raster:", src.width, src.height, src.crs, src.bounds, src.nodata, src.dtypes)
        b = src.bounds
        step = 0.1
        ow, oh = int(round((b.right - b.left) / step)), int(round((b.top - b.bottom) / step))
        arr = src.read(1, out_shape=(oh, ow), resampling=Resampling.average, masked=True)
        xs = b.left + (np.arange(ow) + 0.5) * (b.right - b.left) / ow
        ys = b.top - (np.arange(oh) + 0.5) * (b.top - b.bottom) / oh
    rows = []
    a = np.ma.filled(arr.astype("float32"), np.nan)
    for i in range(oh):
        for j in range(ow):
            v = a[i, j]
            if v == v and 0 < v < 40:
                rows.append((round(float(xs[j]), 3), round(float(ys[i]), 3), round(float(v), 2)))
    pd.DataFrame(rows, columns=["lon", "lat", "vento100_ms"]).to_csv(OUT / "vento100_grade.csv", index=False)
    return {"url": url, "pontos": len(rows), "edicao": "Global Wind Atlas 3 (camada de velocidade média a 100 m)"}


for f in (gd, siga, tarifas, consumo, solar, vento):
    f()
save_status()
log(json.dumps(STATUS, ensure_ascii=False, indent=1))
