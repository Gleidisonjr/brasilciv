"""Coleta de comércio exterior (roda no GitHub Actions): ComexStat (MDIC/SECEX), 2025 e 2026 acumulado.

    python tools/coleta_comex.py <saida> [mun] [urf] [tabelas] [api]

Alvos (independentes, cada um em try/except):
- tabelas: PAIS, URF, VIA, NCM (fator agregado, ISIC, CUCI), NCM_FAT_AGREG, NCM_SH (nomes SH4).
- mun: EXP/IMP_<ano>_MUN.csv -> município × país × SH4 (ano inteiro e "acumulado até o último mês de 2026").
- urf: EXP_<ano>.csv (NCM) -> URF de embarque × via × país; SH4 × fator agregado (pesos nacionais por NCM);
       totais nacionais por fator agregado (para conferir com o MDIC).
- api: totais oficiais do Brasil no ano pela API do ComexStat (conferência independente dos arquivos).

O servidor balanca.(mdic|economia).gov.br serve uma cadeia TLS incompleta (falta o certificado intermediário):
tenta-se primeiro com verificação, depois http, e só então com verificação desligada SÓ para esse host; o
coleta.json registra quando isso aconteceu.
"""
from __future__ import annotations

import gzip
import io
import json
import sys
import time
import traceback
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["tabelas", "api", "mun", "urf"]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
HOSTS = ("balanca.economia.gov.br", "balanca.mdic.gov.br")
API = "https://api-comexstat.mdic.gov.br"
ANOS = (2025, 2026)
REPORT: dict = {}
STATE: dict = {}


def bulk_get(path):
    errs = []
    for host in HOSTS:
        for scheme, verify in (("https", True), ("http", True), ("https", False)):
            url = f"{scheme}://{host}/balanca/bd/{path}"
            try:
                if not verify:
                    import urllib3
                    urllib3.disable_warnings()
                r = requests.get(url, headers=UA, timeout=1200, verify=verify)
                if r.status_code == 200 and len(r.content) > 100:
                    print("baixado", url, len(r.content) // 1024, "KiB", "verify" if verify else "SEM verificação TLS", flush=True)
                    return url + ("" if verify else " (cadeia TLS incompleta no servidor: verificação desligada só para este host)"), r.content
                errs.append(f"{url} HTTP {r.status_code}")
            except Exception as e:  # noqa: BLE001
                errs.append(f"{url} {e!r}"[:200])
    raise RuntimeError(" | ".join(errs))


def read(raw, **kw):
    return pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1", dtype=str, **kw)


def mes_corte():
    """Último mês disponível de 2026 (define o 'acumulado no ano' comparável de 2025)."""
    if "mes" not in STATE:
        try:
            d = requests.get(f"{API}/general/dates/updated", headers=UA, timeout=60).json()
            print("API dates/updated:", d, flush=True)
            dd = d.get("data", d)
            STATE["mes"] = int(dd.get("monthNumber") or dd.get("month")) if int(dd["year"]) == 2026 else 12
        except Exception as e:  # noqa: BLE001
            print("dates/updated falhou:", e, flush=True)
    return STATE.get("mes")


# ------------------------------------------------------------------ tabelas auxiliares
def tabelas():
    urls = []
    for nome, cols in (("PAIS", None), ("URF", None), ("VIA", None), ("NCM_FAT_AGREG", None), ("NCM_SH", ["CO_SH4", "NO_SH4_POR", "CO_SH2", "NO_SH2_POR", "CO_NCM_SECROM", "NO_SEC_POR"]),
                       ("NCM", ["CO_NCM", "CO_SH6", "CO_FAT_AGREG", "CO_ISIC_CLASSE", "CO_CUCI_ITEM", "NO_NCM_POR"]),
                       ("NCM_ISIC", None), ("NCM_CUCI", None)):
        try:
            u, raw = bulk_get(f"tabelas/{nome}.csv")
            df = read(raw)
            print(nome, df.columns.tolist(), len(df), df.head(2).to_dict("records"), flush=True)
            if cols:
                df = df[[c for c in cols if c in df.columns]].drop_duplicates()
            df.to_csv(OUT / f"tab_{nome.lower()}.csv", index=False)
            urls.append(u)
        except Exception as e:  # noqa: BLE001
            print("tabela", nome, "falhou", e, flush=True)
    if not urls:
        raise RuntimeError("nenhuma tabela")
    return urls[0], len(urls), "tabelas auxiliares (versão corrente)"


# ------------------------------------------------------------------ totais oficiais pela API
def api():
    mes = mes_corte() or 11
    res = {}
    for flow in ("export", "import"):
        for ano, ate in ((2025, 12), (2025, mes), (2026, mes)):
            body = {"flow": flow, "monthDetail": False, "period": {"from": f"{ano}-01", "to": f"{ano}-{ate:02d}"},
                    "filters": [], "details": [], "metrics": ["metricFOB", "metricKG"]}
            for i in range(4):
                try:
                    r = requests.post(f"{API}/general", json=body, headers=UA, timeout=180)
                    j = r.json()
                    print(flow, ano, ate, r.status_code, str(j)[:400], flush=True)
                    lst = j.get("data", {}).get("list", [])
                    if lst:
                        res[f"{flow}_{ano}_ate{ate:02d}"] = float(lst[0]["metricFOB"])
                        break
                except Exception as e:  # noqa: BLE001
                    print("api falhou", flow, ano, e, flush=True)
                time.sleep(12)  # a API limita requisições por minuto
    # parceiros e fator agregado oficiais (conferência das agregações)
    for det, nome in (("country", "pais"),):
        for ano in ANOS:
            ate = 12 if ano == 2025 else mes
            body = {"flow": "export", "monthDetail": False, "period": {"from": f"{ano}-01", "to": f"{ano}-{ate:02d}"},
                    "filters": [], "details": [det], "metrics": ["metricFOB"]}
            try:
                time.sleep(12)
                j = requests.post(f"{API}/general", json=body, headers=UA, timeout=180).json()
                lst = j.get("data", {}).get("list", [])
                print("api", det, ano, len(lst), lst[:3], flush=True)
                pd.DataFrame(lst).to_csv(OUT / f"api_exp_{nome}_{ano}.csv", index=False)
            except Exception as e:  # noqa: BLE001
                print("api det falhou", det, ano, e, flush=True)
    res["mes_corte_2026"] = mes
    (OUT / "api_totais.json").write_text(json.dumps(res, indent=1))
    if not any(k.startswith("export") for k in res):
        raise RuntimeError("API sem totais")
    return f"{API}/general", len(res), f"2025 e jan–{mes:02d}/2026"


# ------------------------------------------------------------------ município × país × SH4
def mun():
    mes = mes_corte()
    if not mes:  # sem a API: o corte vem do próprio arquivo de 2026 (lido antes de 2025)
        _, raw = bulk_get("comexstat-bd/mun/EXP_2026_MUN.csv")
        mes = int(pd.read_csv(io.BytesIO(raw), sep=";", usecols=["CO_MES"]).CO_MES.max())
        del raw
    print("mês de corte 2026:", mes, flush=True)
    urls, tot = [], {}
    for fl in ("EXP", "IMP"):
        for ano in ANOS:
            u, raw = bulk_get(f"comexstat-bd/mun/{fl}_{ano}_MUN.csv")
            urls.append(u)
            df = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1",
                             dtype={"CO_MUN": str, "SH4": str, "CO_PAIS": str, "SG_UF_MUN": str})
            del raw
            print(fl, ano, df.columns.tolist(), len(df), "meses", sorted(df.CO_MES.unique()), flush=True)
            if ano == 2026:
                mes = mes or int(df.CO_MES.max())
                STATE["mes"] = int(df.CO_MES.max())
            df["VL_FOB"] = pd.to_numeric(df["VL_FOB"], errors="coerce").fillna(0)
            df["KG_LIQUIDO"] = pd.to_numeric(df["KG_LIQUIDO"], errors="coerce").fillna(0)
            df["ytd"] = df["VL_FOB"].where(df.CO_MES <= (mes or 12), 0)
            g = df.groupby(["CO_MUN", "SG_UF_MUN", "CO_PAIS", "SH4"], as_index=False).agg(
                fob=("VL_FOB", "sum"), fob_ytd=("ytd", "sum"), kg=("KG_LIQUIDO", "sum"))
            g = g[(g.fob > 0) | (g.kg > 0)]
            for c in ("fob", "fob_ytd", "kg"):
                g[c] = g[c].round().astype("int64")
            if ano == 2026:
                g = g.drop(columns="fob_ytd")
            with gzip.open(OUT / f"mun_pais_sh4_{fl.lower()}_{ano}.csv.gz", "wt", compresslevel=9) as fh:
                g.to_csv(fh, index=False)
            tot[f"{fl}_{ano}"] = {"fob": float(df.VL_FOB.sum()), "fob_ytd": float(df.ytd.sum()), "linhas": len(g),
                                  "meses": int(df.CO_MES.max())}
            print(" ", fl, ano, "US$ bi", df.VL_FOB.sum() / 1e9, "agregado", len(g), "linhas", flush=True)
            del df, g
    tot["mes_corte_2026"] = mes
    (OUT / "mun_totais.json").write_text(json.dumps(tot, indent=1))
    return urls[0], sum(v["linhas"] for k, v in tot.items() if isinstance(v, dict)), f"2025 e jan–{mes:02d}/2026"


# ------------------------------------------------------------------ URF × país (NCM) e fator agregado
def urf():
    mes = mes_corte()
    try:
        _, raw = bulk_get("tabelas/NCM.csv")
        ncm = read(raw)[["CO_NCM", "CO_FAT_AGREG", "CO_ISIC_CLASSE", "CO_CUCI_ITEM"]].drop_duplicates("CO_NCM")
    except Exception as e:  # noqa: BLE001
        print("NCM.csv falhou", e, flush=True)
        ncm = None
    urls, tot = [], {}
    for ano in ANOS:
        u, raw = bulk_get(f"comexstat-bd/ncm/EXP_{ano}.csv")
        urls.append(u)
        df = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1",
                         dtype={"CO_NCM": str, "CO_PAIS": str, "CO_URF": str, "CO_VIA": str, "SG_UF_NCM": str},
                         usecols=["CO_MES", "CO_NCM", "CO_PAIS", "SG_UF_NCM", "CO_VIA", "CO_URF", "KG_LIQUIDO", "VL_FOB"])
        del raw
        print("EXP NCM", ano, len(df), "meses", sorted(df.CO_MES.unique()), flush=True)
        if ano == 2026:
            mes = int(df.CO_MES.max())
        df["ytd"] = df["VL_FOB"].where(df.CO_MES <= (mes or 12), 0)
        g = df.groupby(["CO_URF", "CO_VIA", "CO_PAIS"], as_index=False).agg(fob=("VL_FOB", "sum"), fob_ytd=("ytd", "sum"),
                                                                           kg=("KG_LIQUIDO", "sum"))
        g.to_csv(OUT / f"urf_via_pais_exp_{ano}.csv", index=False)
        df["SH4"] = df.CO_NCM.str[:4]
        t = {"fob": float(df.VL_FOB.sum()), "fob_ytd": float(df.ytd.sum()), "meses": int(df.CO_MES.max())}
        if ncm is not None:
            df = df.merge(ncm, on="CO_NCM", how="left")
            print("  NCM sem fator agregado:", df.CO_FAT_AGREG.isna().sum(), flush=True)
            fa = df.groupby(["SH4", "CO_FAT_AGREG"], dropna=False, as_index=False).agg(fob=("VL_FOB", "sum"), fob_ytd=("ytd", "sum"))
            fa.to_csv(OUT / f"sh4_fator_exp_{ano}.csv", index=False)
            t["por_fator"] = df.groupby(df.CO_FAT_AGREG.fillna("?"))["VL_FOB"].sum().to_dict()
            t["por_fator_ytd"] = df.groupby(df.CO_FAT_AGREG.fillna("?"))["ytd"].sum().to_dict()
            isic = df.assign(sec=df.CO_ISIC_CLASSE.str[:2]).groupby(["SH4", "sec"], dropna=False, as_index=False)["VL_FOB"].sum()
            isic.to_csv(OUT / f"sh4_isic_exp_{ano}.csv", index=False)
        t["por_uf"] = df.groupby("SG_UF_NCM")["VL_FOB"].sum().to_dict()
        tot[f"EXP_{ano}"] = t
        print("  EXP", ano, "US$ bi", t["fob"] / 1e9, "URF×via×país", len(g), flush=True)
        del df
    tot["mes_corte_2026"] = mes
    (OUT / "ncm_totais.json").write_text(json.dumps(tot, indent=1, default=float))
    return urls[0], len(tot), f"2025 e jan–{mes:02d}/2026"


for nome in ALVOS:
    t0 = time.time()
    try:
        url, n, ed = globals()[nome]()
        REPORT[nome] = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[nome] = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
    print(nome, REPORT[nome], flush=True)
    (OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
