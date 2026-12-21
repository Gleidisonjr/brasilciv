"""Coleta econômica (roda no GitHub Actions): Novo CAGED 2026, ComexStat 2025–2026 por município, SICONFI/DCA.

    python tools/coleta_economia.py <saida> [caged] [comex] [siconfi]

Cada alvo é independente; grava CSVs agregados por município e <saida>/coleta.json (status, url, edição).
"""
from __future__ import annotations

import ftplib
import io
import json
import subprocess
import sys
import time
import traceback
import unicodedata
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["caged", "comex", "siconfi"]
ARGS = []
if ALVOS and ALVOS[0] == "siconfi" and len(ALVOS) == 3:  # siconfi <shard> <n>
    ALVOS, ARGS = ["siconfi"], ALVOS[1:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
REPORT: dict = {}
TMP = Path("/tmp/eco"); TMP.mkdir(exist_ok=True)


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower() if c.isalnum())


# ------------------------------------------------------------------ Novo CAGED
def caged():
    base = "/pdet/microdados/NOVO CAGED/2026"
    def conn():
        for i in range(8):
            try:
                c = ftplib.FTP("ftp.mtps.gov.br", timeout=300, encoding="latin-1"); c.login(); return c
            except Exception as e:  # noqa: BLE001
                print("FTP conexão falhou", i, e, flush=True); time.sleep(20 * (i + 1))
        raise RuntimeError("FTP inacessível")
    f = conn()
    f.cwd(base)
    meses = sorted(m for m in f.nlst() if m.isdigit() and m.startswith("2026"))
    print("CAGED meses:", meses, flush=True)
    tot = {}
    for m in meses:
        f.cwd(f"{base}/{m}")
        files = f.nlst()
        print(m, files, flush=True)
        for kind in ("MOV", "FOR", "EXC"):
            name = next((x for x in files if x.upper().startswith(f"CAGED{kind}")), None)
            if not name:
                continue
            dest = TMP / name
            for i in range(5):
                try:
                    f.cwd(f"{base}/{m}")
                    with open(dest, "wb") as fh:
                        f.retrbinary("RETR " + name, fh.write)
                    break
                except Exception as e:  # noqa: BLE001
                    print("RETR falhou", name, i, e, flush=True); time.sleep(15 * (i + 1))
                    try: f.quit()
                    except Exception: pass  # noqa: E701
                    f = conn()
            else:
                raise RuntimeError(f"não baixou {name}")
            txt = subprocess.run(["7z", "e", "-so", str(dest)], capture_output=True, check=True).stdout
            dest.unlink()
            head = txt[:2000].decode("utf-8", "replace").splitlines()[0]
            enc = "utf-8" if b"\xc3" in txt[:2000] else "latin-1"
            cols = head.split(";")
            nc = {norm(c): c for c in cols}
            cm = nc.get("municipio"); cs = nc.get("saldomovimentacao"); cc = nc.get("competenciamov")
            df = pd.read_csv(io.BytesIO(txt), sep=";", encoding=enc, usecols=lambda c: norm(c) in ("municipio", "saldomovimentacao", "competenciamov"),
                             dtype=str)
            del txt
            df.columns = [norm(c) for c in df.columns]
            df = df[df["competenciamov"].str.startswith("2026")]
            df["s"] = pd.to_numeric(df["saldomovimentacao"], errors="coerce")
            sign = -1 if kind == "EXC" else 1
            g = df.groupby("municipio")["s"].agg(adm=lambda s: (s > 0).sum(), desl=lambda s: (s < 0).sum(), saldo="sum")
            for cod, r in g.iterrows():
                t = tot.setdefault(cod, [0, 0, 0])
                t[0] += sign * int(r.adm); t[1] += sign * int(r.desl); t[2] += sign * int(r.saldo)
            print(f"  {kind} {name}: {len(df)} linhas 2026, saldo {sign * df['s'].sum():+.0f}", flush=True)
    try: f.quit()
    except Exception: pass  # noqa: E701
    out = pd.DataFrame([(k, *v) for k, v in tot.items()], columns=["cod6", "admissoes", "desligamentos", "saldo"])
    out.to_csv(OUT / "caged_2026.csv", index=False)
    print("CAGED total saldo", out.saldo.sum(), "adm", out.admissoes.sum(), flush=True)
    return f"ftp://ftp.mtps.gov.br{base}", len(out), f"jan–{meses[-1][4:]}/2026"


# ------------------------------------------------------------------ ComexStat
API = "https://api-comexstat.mdic.gov.br"
BULK = "balanca.economia.gov.br/balanca/bd"


def bulk_get(path):
    errs = []
    for url, verify in ((f"https://{BULK}/{path}", True), (f"http://{BULK}/{path}", True), (f"https://{BULK}/{path}", False)):
        try:
            r = requests.get(url, headers=UA, timeout=900, verify=verify)
            if r.status_code == 200:
                return url + ("" if verify else " (cadeia TLS incompleta no servidor: verificação desligada)"), r.content
            errs.append(f"{url} HTTP {r.status_code}")
        except Exception as e:  # noqa: BLE001
            errs.append(f"{url} {e!r}"[:200])
    raise RuntimeError(" | ".join(errs))


def comex():
    info = {}
    try:
        d = requests.get(f"{API}/general/dates/updated", headers=UA, timeout=60).json()
        print("comex atualizado:", d, flush=True)
        info["updated"] = d
    except Exception as e:  # noqa: BLE001
        print("comex dates falhou", e, flush=True)
    u, raw = bulk_get("tabelas/UF_MUN.csv")
    ufm = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1", dtype=str)
    print("UF_MUN", ufm.columns.tolist(), ufm.head(3).to_dict("records"), flush=True)
    ufm.to_csv(OUT / "comex_uf_mun.csv", index=False)
    u, raw = bulk_get("tabelas/NCM_SH.csv")
    sh = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1", dtype=str)
    print("NCM_SH", sh.columns.tolist(), flush=True)
    sh[["CO_SH4", "NO_SH4_POR"]].drop_duplicates().to_csv(OUT / "comex_sh4.csv", index=False)
    rows, edic, urls = [], {}, []
    for ano in (2025, 2026):
        for fl in ("EXP", "IMP"):
            u, raw = bulk_get(f"comexstat-bd/mun/{fl}_{ano}_MUN.csv")
            urls.append(u)
            df = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1", dtype={"CO_MUN": str, "SH4": str})
            del raw
            print(fl, ano, df.columns.tolist(), len(df), "meses", sorted(df.CO_MES.unique()), flush=True)
            edic[f"{fl}_{ano}"] = int(df.CO_MES.max())
            g = df.groupby(["CO_MUN", "SH4"], as_index=False)["VL_FOB"].sum()
            g["ano"], g["fluxo"] = ano, fl
            rows.append(g)
    allr = pd.concat(rows)
    tot = allr.groupby(["CO_MUN", "ano", "fluxo"])["VL_FOB"].sum().unstack(["fluxo", "ano"])
    tot.columns = [f"{a.lower()}_{b}" for a, b in tot.columns]
    ex = allr[allr.fluxo == "EXP"].sort_values("VL_FOB", ascending=False).drop_duplicates(["CO_MUN", "ano"])
    for ano in (2025, 2026):
        e = ex[ex.ano == ano].set_index("CO_MUN")
        tot[f"top_sh4_{ano}"] = e["SH4"]
        tot[f"top_sh4_fob_{ano}"] = e["VL_FOB"]
    tot.reset_index().to_csv(OUT / "comex_mun.csv", index=False)
    print("comex: exp 2025 US$", tot.get("exp_2025").sum() / 1e9, "bi; exp 2026", tot.get("exp_2026").sum() / 1e9, flush=True)
    (OUT / "comex_meses.json").write_text(json.dumps(edic))
    return urls[0], len(tot), f"2025 e jan–{edic['EXP_2026']:02d}/2026"


# ------------------------------------------------------------------ SICONFI / DCA
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
KEEP_R = {"RO1.0.0.0.00.0.0": "rec_corr", "RO1.1.1.0.00.0.0": "impostos", "RO1.1.1.2.50.0.0": "iptu", "RO1.1.1.2.53.0.0": "itbi",
          "RO1.1.1.4.51.0.0": "iss", "RO1.1.2.0.00.0.0": "taxas", "RO1.7.0.0.00.0.0": "transf_corr", "RO1.7.1.0.00.0.0": "transf_uniao",
          "RO1.7.2.0.00.0.0": "transf_estado", "RO2.0.0.0.00.0.0": "rec_cap"}
KEEP_D = {"TotalDespesas": "desp_total", "DO3.0.00.00.00.00": "desp_corr", "DO3.1.00.00.00.00": "desp_pessoal",
          "DO4.4.00.00.00.00": "desp_invest"}


def dca(ano, anexo, ente):
    for i in range(4):
        try:
            r = requests.get(f"{S}/dca", params={"an_exercicio": ano, "no_anexo": anexo, "id_ente": ente}, headers=UA, timeout=90)
            if r.status_code == 200:
                return r.json().get("items", [])
            if r.status_code == 429:
                time.sleep(10 * (i + 1)); continue
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3 * (i + 1))
    return None


def um_ente(ente):
    for ano in (2025, 2024):
        rc = dca(ano, "DCA-Anexo I-C", ente)
        if not rc:
            continue
        rd = dca(ano, "DCA-Anexo I-D", ente) or []
        out = {"cod": ente, "ano": ano}
        for x in rc:
            k = KEEP_R.get(x["cod_conta"])
            if not k:
                continue
            v = float(x["valor"] or 0)
            if x["coluna"] == "Receitas Brutas Realizadas":
                out[k] = out.get(k, 0) + v
            else:  # deduções (FUNDEB, restituições...)
                out[k + "_ded"] = out.get(k + "_ded", 0) + v
        for x in rd:
            k = KEEP_D.get(x["cod_conta"])
            if k and x["coluna"] == "Despesas Liquidadas":
                out[k] = out.get(k, 0) + float(x["valor"] or 0)
        return out
    return {"cod": ente, "ano": None}


def siconfi(shard="0", nshard="1"):
    """Itera as prefeituras (a API exige id_ente). Shard k/N para dividir entre runners; orçamento de tempo com gravação parcial."""
    k, n = int(shard), int(nshard)
    ents = requests.get(f"{S}/entes", headers=UA, timeout=120).json()["items"]
    mun = sorted({e["cod_ibge"] for e in ents if e["esfera"] == "M"})[k::n]
    print("SICONFI municípios neste shard:", len(mun), flush=True)
    res, t0, fim = [], time.time(), time.time() + 150 * 60
    name = f"siconfi_dca_{k}.csv" if n > 1 else "siconfi_dca.csv"

    def job(e):
        return {"cod": e, "ano": None} if time.time() > fim else um_ente(e)

    try:
        with ThreadPoolExecutor(6) as ex:
            for i, r in enumerate(ex.map(job, mun)):
                res.append(r)
                if i % 200 == 0:
                    print(i, f"{time.time() - t0:.0f}s", r, flush=True)
                    pd.DataFrame(res).to_csv(OUT / name, index=False)
    finally:
        df = pd.DataFrame(res)
        df.to_csv(OUT / name, index=False)
    print(df.ano.value_counts(dropna=False), flush=True)
    return f"{S}/dca", int(df.ano.notna().sum()), "DCA " + "/".join(str(int(a)) for a in sorted(df.ano.dropna().unique()))


for nome in ALVOS:
    t0 = time.time()
    try:
        url, n, ed = globals()[nome](*ARGS)
        REPORT[nome] = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[nome] = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
    print(nome, REPORT[nome], flush=True)
    (OUT / f"coleta_{nome}{'_' + ARGS[0] if ARGS else ''}.json").write_text(json.dumps(REPORT[nome], ensure_ascii=False, indent=1))
(OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
