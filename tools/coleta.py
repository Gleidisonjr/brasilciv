"""Coleta de dados oficiais, pensada para rodar no GitHub Actions (onde gov.br é acessível).

Cada alvo é independente: se um falhar, os outros seguem. Grava arquivos compactos (CSV por município)
em <saida>/ e um relatório <saida>/coleta.json com status, URL usada e linhas.

    python tools/coleta.py coleta [alvo ...]
"""
from __future__ import annotations

import io
import json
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
REPORT: dict = {}
SIDRA = "https://apisidra.ibge.gov.br/values"


def get(url, timeout=120, stream=False, **kw):
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=stream, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def download(url, dest: Path, timeout=900):
    with get(url, timeout=timeout, stream=True) as r, open(dest, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    return dest


def first_ok(urls, fn):
    errs = []
    for u in urls:
        try:
            return u, fn(u)
        except Exception as e:  # noqa: BLE001
            errs.append(f"{u}: {e}"[:300])
    raise RuntimeError(" | ".join(errs))


def sidra(path):
    rows = get(f"{SIDRA}/{path}?formato=json", timeout=300).json()
    head, body = rows[0], rows[1:]
    return pd.DataFrame(body).rename(columns=head)


# ---------------------------------------------------------------- alvos

def populacao():
    df = sidra("t/6579/n6/all/v/9324/p/last%201")
    df = df[["Município (Código)", "Ano", "Valor"]]
    df.columns = ["cod", "ano", "pop"]
    df.to_csv(OUT / "pop_estimativa.csv", index=False)
    return f"{SIDRA}/t/6579", len(df), df["ano"].iloc[0]


def rebanhos():
    df = sidra("t/3939/n6/all/v/105/p/last%201/c79/all")
    cat = [c for c in df.columns if c.startswith("Tipo de rebanho") and not c.endswith("(Código)")][0]
    df = df[["Município (Código)", "Ano", cat, "Valor"]]
    df.columns = ["cod", "ano", "rebanho", "cabecas"]
    df.to_csv(OUT / "ppm_rebanhos.csv", index=False)
    return f"{SIDRA}/t/3939", len(df), df["ano"].iloc[0]


def silvicultura():
    # PEVS: valor da produção na silvicultura (t/291, v/143) e extração vegetal (t/289, v/145)
    out = []
    for t, v, nome in [(291, 143, "silvicultura"), (289, 145, "extracao")]:
        df = sidra(f"t/{t}/n6/all/v/{v}/p/last%201")
        df = df[["Município (Código)", "Ano", "Valor"]]
        df.columns = ["cod", "ano", "valor_mil"]
        df["tipo"] = nome
        out.append(df)
    df = pd.concat(out)
    df.to_csv(OUT / "pevs_valor.csv", index=False)
    return f"{SIDRA}/t/291,289", len(df), df["ano"].iloc[0]


def aquicultura():
    df = sidra("t/3940/n6/all/v/215/p/last%201")
    df = df[["Município (Código)", "Ano", "Valor"]]
    df.columns = ["cod", "ano", "valor_mil"]
    df.to_csv(OUT / "ppm_aquicultura.csv", index=False)
    return f"{SIDRA}/t/3940", len(df), df["ano"].iloc[0]


def bolsa_familia():
    base = "https://aplicacoes.mds.gov.br/sagi/servicos/misocial"
    fields = "codigo_ibge,anomes_s,qtd_familias_beneficiarias_bolsa_familia_s,valor_repassado_bolsa_familia_s"
    urls = []
    for ano in (2026, 2025):
        q = f"?fl={fields}&fq=anomes_s:{ano}*&q=*:*&rows=200000&sort=anomes_s%20desc&wt=csv"
        urls.append(base + q)
        urls.append(base + "/" + q)

    def fn(u):
        df = pd.read_csv(io.StringIO(get(u, timeout=300).text))
        if df.empty:
            raise RuntimeError("vazio")
        return df
    url, df = first_ok(urls, fn)
    last = df["anomes_s"].astype(str).max()
    df = df[df["anomes_s"].astype(str) == last]
    df.to_csv(OUT / "bolsa_familia.csv", index=False)
    return url, len(df), last


def cadunico():
    base = "https://aplicacoes.mds.gov.br/sagi/servicos/misocial"
    fields = "codigo_ibge,anomes_s,cadunico_tot_fam,cadunico_tot_pes,cadunico_tot_fam_rpc_ate_meio_sm"
    urls = [f"{base}?fl={fields}&fq=anomes_s:{a}*&q=*:*&rows=200000&sort=anomes_s%20desc&wt=csv" for a in (2026, 2025)]

    def fn(u):
        df = pd.read_csv(io.StringIO(get(u, timeout=300).text))
        if df.empty:
            raise RuntimeError("vazio")
        return df
    url, df = first_ok(urls, fn)
    df = df.dropna(subset=["cadunico_tot_fam"])
    last = df["anomes_s"].astype(str).max()
    df = df[df["anomes_s"].astype(str) == last]
    df.to_csv(OUT / "cadunico.csv", index=False)
    return url, len(df), last


def banda_larga():
    url = "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/acessos_banda_larga_fixa.zip"
    z = download(url, OUT.parent / "_bl.zip")
    zf = zipfile.ZipFile(z)
    print("arquivos zip:", zf.namelist(), flush=True)
    names = sorted(n for n in zf.namelist() if n.lower().endswith(".csv") and "acessos_banda_larga_fixa_20" in n.lower() and "colunas" not in n.lower())
    name = names[-1]
    parts = []
    with zf.open(name) as f:
        for ch in pd.read_csv(f, sep=";", chunksize=500_000, dtype=str, encoding="utf-8"):
            parts.append(ch)
    df = pd.concat(parts)
    print("colunas banda larga:", list(df.columns), flush=True)
    def col(*keys):
        return next(c for c in df.columns if all(k in c.lower() for k in keys))
    df = df.rename(columns={col("ano"): "Ano", col("acess"): "Acessos", col("ibge"): "Código IBGE Município",
                            col("meio"): "Meio de Acesso",
                            next(c for c in df.columns if c.lower().startswith(("mês", "mes"))): "Mês"})
    df["per"] = df["Ano"].astype(int) * 100 + df["Mês"].astype(int)
    last = df["per"].max()
    df = df[df["per"] == last].copy()
    df["Acessos"] = pd.to_numeric(df["Acessos"], errors="coerce").fillna(0)
    df["fibra"] = df["Acessos"].where(df["Meio de Acesso"].str.contains("Fibra", case=False, na=False), 0)
    g = df.groupby("Código IBGE Município")[["Acessos", "fibra"]].sum().reset_index()
    g.columns = ["cod", "acessos", "fibra"]
    g["periodo"] = last
    g.to_csv(OUT / "banda_larga.csv", index=False)
    z.unlink()
    return f"{url} ({name})", len(g), str(last)


def sim():
    import ftplib
    import pyreaddbc
    tries = [("PRELIM/DORES", 2025), ("CID10/DORES", 2025), ("PRELIM/DORES", 2024), ("CID10/DORES", 2024)]
    for sub, a in tries:
        path = f"/dissemin/publicos/SIM/{sub}/DOBR{a}.dbc"
        dbc = OUT.parent / "_sim.dbc"
        try:
            ftp = ftplib.FTP("ftp.datasus.gov.br", timeout=120); ftp.login()
            with open(dbc, "wb") as f:
                ftp.retrbinary("RETR " + path, f.write)
            ftp.quit()
        except Exception as e:  # noqa: BLE001
            print("SIM ftp falhou", path, e, flush=True); continue
        from dbfread import DBF
        dbf = OUT.parent / "_sim.dbf"
        pyreaddbc.dbc2dbf(str(dbc), str(dbf))
        df = pd.DataFrame(iter(DBF(str(dbf), encoding="iso-8859-1", char_decode_errors="ignore")))[["CODMUNRES", "IDADE", "CAUSABAS"]]
        dbf.unlink()
        df.columns = [c.upper() for c in df.columns]
        idade = df["IDADE"].astype(str).fillna("999")
        inf = idade.str[0].isin(list("0123")) | (idade == "400")
        cb = df["CAUSABAS"].astype(str).fillna("")
        hom = ((cb >= "X85") & (cb < "Y10")) | cb.str.startswith(("Y35", "Y36"))
        g = pd.DataFrame({"cod6": df["CODMUNRES"].astype(str).str[:6], "obitos": 1,
                          "obitos_infantis": inf.astype(int), "homicidios": hom.astype(int)}).groupby("cod6").sum().reset_index()
        g["ano"] = a; g["base"] = sub
        g.to_csv(OUT / "sim_obitos.csv", index=False)
        dbc.unlink()
        return "ftp://ftp.datasus.gov.br" + path, len(g), f"{a} ({sub})"
    raise RuntimeError("SIM indisponível no FTP")


def sim_s3():
    urls = []
    for a in (2025, 2024, 2023):
        yy = str(a)[2:]
        urls += [f"https://diaad.s3.sa-east-1.amazonaws.com/sim/Mortalidade_Geral_{a}.csv",
                 f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SIM/DO{yy}OPEN.csv",
                 f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SIM/Mortalidade_Geral_{a}.csv"]
    try:
        pk = get("https://opendatasus.saude.gov.br/api/3/action/package_show?id=sim", timeout=60).json()
        res = [r["url"] for r in pk["result"]["resources"] if r.get("url", "").lower().endswith(".csv")]
        print("SIM recursos:", res[-8:], flush=True)
        res.sort(key=lambda u: max([int(x) for x in __import__("re").findall(r"20\d\d", u)] or [0]), reverse=True)
        urls = res[:4] + urls
    except Exception as e:  # noqa: BLE001
        print("ckan sim falhou", e, flush=True)
    dest = OUT.parent / "_sim.csv"
    url, _ = first_ok(urls, lambda u: download(u, dest, timeout=1800))
    agg = {}
    for ch in pd.read_csv(dest, sep=";", usecols=lambda c: c.upper() in {"CODMUNRES", "IDADE", "CAUSABAS"},
                          dtype=str, chunksize=400_000, encoding="latin-1"):
        ch.columns = [c.upper() for c in ch.columns]
        idade = ch["IDADE"].fillna("999")
        inf = idade.str[0].isin(list("0123")) | (idade == "400")
        cb = ch["CAUSABAS"].fillna("")
        hom = ((cb >= "X85") & (cb < "Y10")) | cb.str.startswith(("Y35", "Y36"))
        t = pd.DataFrame({"cod": ch["CODMUNRES"].str[:6], "obitos": 1, "infantil": inf.astype(int),
                          "homicidios": hom.astype(int)}).groupby("cod").sum()
        for k, row in t.iterrows():
            a = agg.setdefault(k, [0, 0, 0])
            a[0] += row.obitos; a[1] += row.infantil; a[2] += row.homicidios
    g = pd.DataFrame([(k, *v) for k, v in agg.items()], columns=["cod6", "obitos", "obitos_infantis", "homicidios"])
    g["fonte"] = url.rsplit("/", 1)[-1]
    g.to_csv(OUT / "sim_obitos.csv", index=False)
    dest.unlink()
    return url, len(g), url.rsplit("/", 1)[-1]


def leitos():
    urls = [f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/Leitos_SUS/Leitos_{a}.csv" for a in (2026, 2025)]
    dest = OUT.parent / "_leitos.csv"
    url, _ = first_ok(urls, lambda u: download(u, dest))
    df = pd.read_csv(dest, sep=",", dtype=str, encoding="latin-1", low_memory=False)
    if df.shape[1] < 3:
        df = pd.read_csv(dest, sep=";", dtype=str, encoding="latin-1", low_memory=False)
    df.columns = [c.upper() for c in df.columns]
    print("colunas leitos:", list(df.columns), flush=True)
    df["CO_IBGE"] = df["UF"].str.strip() + "|" + df["MUNICIPIO"].str.strip()
    comp = "COMP" if "COMP" in df.columns else df.columns[0]
    last = df[comp].max()
    df = df[df[comp] == last]
    num = [c for c in ("LEITOS_EXISTENTES", "LEITOS_SUS", "UTI_TOTAL_EXIST", "UTI_TOTAL_SUS") if c in df.columns]
    for c in num:
        df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
    g = df.groupby("CO_IBGE")[num].sum().reset_index()
    g["comp"] = last
    g.to_csv(OUT / "leitos.csv", index=False)
    dest.unlink()
    return url, len(g), str(last)


def cfem():
    urls = ["https://app.anm.gov.br/dadosabertos/ARRECADACAO/CFEM_Arrecadacao.csv",
            "https://app.anm.gov.br/DadosAbertos/ARRECADACAO/CFEM_Arrecadacao.csv"]
    dest = OUT.parent / "_cfem.csv"
    url, _ = first_ok(urls, lambda u: download(u, dest))
    df = pd.read_csv(dest, sep=";", dtype=str, encoding="latin-1")
    df["ValorRecolhido"] = pd.to_numeric(df["ValorRecolhido"].str.replace(".", "", regex=False)
                                         .str.replace(",", ".", regex=False), errors="coerce").fillna(0)
    ano = int(df["Ano"].astype(int).max())
    anos = df["Ano"].astype(int)
    if (df[anos == ano]["Mês"].astype(int).max()) < 12:
        ano -= 1
    d = df[anos == ano]
    g = d.groupby(["UF", "Município", "Substância"])["ValorRecolhido"].sum().reset_index()
    g["ano"] = ano
    g.to_csv(OUT / "cfem.csv", index=False)
    dest.unlink()
    return url, len(g), str(ano)


def malha():
    import geopandas as gpd
    urls = [f"https://geoftp.ibge.gov.br/organizacao_do_territorio/malhas_territoriais/malhas_municipais/"
            f"municipio_{a}/Brasil/BR_Municipios_{a}.zip" for a in (2025, 2024, 2023)]
    dest = OUT.parent / "_malha.zip"
    url, _ = first_ok(urls, lambda u: download(u, dest))
    g = gpd.read_file(f"zip://{dest}").to_crs(4326)
    keep = [c for c in g.columns if c.upper() in {"CD_MUN", "NM_MUN", "SIGLA_UF", "SIGLA", "AREA_KM2", "GEOMETRY"}]
    g = g[keep]
    g["geometry"] = g.geometry.simplify(0.004, preserve_topology=True)
    g.to_file(OUT / "malha_municipios.geojson", driver="GeoJSON", COORDINATE_PRECISION=4)
    dest.unlink()
    return url, len(g), url.rsplit("_", 1)[-1][:4]


TARGETS = {f.__name__: f for f in (populacao, rebanhos, silvicultura, aquicultura, bolsa_familia, cadunico,
                                   banda_larga, sim, leitos, cfem, malha)}

if __name__ == "__main__":
    want = sys.argv[2:] or list(TARGETS)
    for name in want:
        t0 = time.time()
        try:
            url, n, vint = TARGETS[name]()
            REPORT[name] = {"ok": True, "url": url, "linhas": int(n), "edicao": str(vint)}
        except Exception as e:  # noqa: BLE001
            REPORT[name] = {"ok": False, "erro": str(e)[:1500], "trace": traceback.format_exc()[-1500:]}
        REPORT[name]["seg"] = round(time.time() - t0, 1)
        print(name, json.dumps(REPORT[name], ensure_ascii=False)[:400], flush=True)
    (OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
