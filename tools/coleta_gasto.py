"""Coleta do painel Gasto e resultados (roda no GitHub Actions).

    python tools/coleta_gasto.py <saida> probe
    python tools/coleta_gasto.py <saida> funcao <shard> <n>   # SICONFI DCA Anexo I-E (despesa por função) + I-C (receita)
    python tools/coleta_gasto.py <saida> censo                # matrículas da rede municipal (Censo Escolar/INEP)

Cada alvo é independente; grava CSVs agregados por município e <saida>/coleta_<alvo>.json (status, url, edição).
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import traceback
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVO = sys.argv[2] if len(sys.argv) > 2 else "probe"
ARGS = sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
TMP = Path("/tmp/gasto"); TMP.mkdir(exist_ok=True)


def dca(ano, anexo, ente):
    for i in range(5):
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


# ---------------------------------------------------------------- probe: estrutura do Anexo I-E e URLs do INEP
def probe():
    info = {}
    for ente in ("5103403", "3550308", "1100015"):  # Cuiabá, São Paulo, Alta Floresta D'Oeste
        for ano in (2025, 2024):
            it = dca(ano, "DCA-Anexo I-E", ente)
            print("I-E", ente, ano, len(it or []), flush=True)
            if it:
                (OUT / f"probe_IE_{ente}_{ano}.json").write_text(json.dumps(it, ensure_ascii=False))
                info[f"{ente}_{ano}"] = len(it)
                break
    for ano in (2025, 2024):
        for u in (f"https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_{ano}.zip",
                  f"https://download.inep.gov.br/dados_abertos/sinopses_estatisticas/sinopses_estatisticas_censo_escolar_{ano}.zip"):
            for verify in (True, False):
                try:
                    r = requests.head(u, headers=UA, timeout=60, verify=verify, allow_redirects=True)
                    info[u + ("" if verify else " (noverify)")] = [r.status_code, r.headers.get("content-length")]
                    print(u, verify, r.status_code, r.headers.get("content-length"), flush=True)
                    break
                except Exception as e:  # noqa: BLE001
                    info[u + ("" if verify else " (noverify)")] = repr(e)[:200]
    (OUT / "probe.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    return S, len(info), "probe"


# ---------------------------------------------------------------- SICONFI: despesa por função (I-E) + receita (I-C)
FUNC = re.compile(r"^(\d{2})(?:\.(\d{3}))? - ")
KEEP_R = {"RO1.0.0.0.00.0.0": "rec_corr", "RO1.1.1.0.00.0.0": "impostos", "RO1.7.0.0.00.0.0": "transf_corr"}


def um_ente(ente):
    for ano in (2025, 2024):
        ie = dca(ano, "DCA-Anexo I-E", ente)
        if not ie:
            continue
        out = {"cod": ente, "ano": ano}
        for x in ie:  # cod_conta é sempre "TotalDespesas"; a função/subfunção vem no texto da conta ("10 - Saúde", "10.301 - ...")
            tag = {"Despesas Liquidadas": "liq", "Despesas Empenhadas": "emp", "Despesas Pagas": "pag"}.get(str(x.get("coluna", "")))
            if not tag:
                continue
            conta = str(x.get("conta", ""))
            if conta.startswith("Despesas Exceto"):
                k = f"total_{tag}"
            elif conta.startswith("Despesas Intra"):
                k = f"intra_{tag}"
            else:
                m = FUNC.match(conta)
                if not m or m.group(1) not in ("10", "12"):
                    continue
                k = f"f{m.group(1)}" + (f"_{m.group(2)}" if m.group(2) else "") + f"_{tag}"
            out[k] = out.get(k, 0) + float(x.get("valor") or 0)
        rc = dca(ano, "DCA-Anexo I-C", ente) or []
        for x in rc:
            k = KEEP_R.get(x["cod_conta"])
            if not k:
                continue
            v = float(x["valor"] or 0)
            if x["coluna"] == "Receitas Brutas Realizadas":
                out[k] = out.get(k, 0) + v
            else:
                out[k + "_ded"] = out.get(k + "_ded", 0) + v
        return out
    return {"cod": ente, "ano": None}


def funcao(shard="0", nshard="1"):
    k, n = int(shard), int(nshard)
    ents = requests.get(f"{S}/entes", headers=UA, timeout=120).json()["items"]
    mun = sorted({e["cod_ibge"] for e in ents if e["esfera"] == "M"})[k::n]
    print("municípios neste shard:", len(mun), flush=True)
    res, t0, fim = [], time.time(), time.time() + 150 * 60
    name = f"dca_funcao_{k}.csv"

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


# ---------------------------------------------------------------- Censo Escolar: matrículas da rede municipal
def censo():
    erros = []
    for ano, u in ((2025, "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2025_.zip"),
                   (2025, "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2025.zip"),
                   (2024, "https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_2024.zip")):
        raw = None
        for verify in (True, False):
            try:
                r = requests.get(u, headers=UA, timeout=1800, verify=verify)
                if r.status_code == 200 and r.content[:2] == b"PK":
                    raw = r.content; break
                erros.append(f"{u} HTTP {r.status_code}")
            except Exception as e:  # noqa: BLE001
                erros.append(f"{u} {e!r}"[:200])
        if raw is None:
            continue
        z = zipfile.ZipFile(io.BytesIO(raw))
        names = z.namelist()
        print(ano, len(raw) / 1e6, "MB", names, flush=True)
        alvo = [x for x in names if re.search(r"(?i)(tabela_escola|microdados_ed_basica).*\.csv$", x)]
        if not alvo:
            erros.append(f"{u}: sem tabela de escolas"); continue
        hd = lambda n: z.open(n).readline().decode("latin-1").strip().split(";")  # noqa: E731
        head = hd(alvo[0])
        print("colunas escola:", head[:40], "...", len(head), flush=True)
        MATC = ("QT_MAT_BAS", "QT_MAT_INF", "QT_MAT_FUND", "QT_MAT_MED", "QT_MAT_EJA", "QT_MAT_ESP")
        mat = [c for c in head if c in MATC]
        use = ["CO_ENTIDADE", "CO_MUNICIPIO", "TP_DEPENDENCIA", "TP_SITUACAO_FUNCIONAMENTO"] + mat
        with z.open(alvo[0]) as fh:
            df = pd.read_csv(fh, sep=";", encoding="latin-1", usecols=lambda c: c in use, low_memory=False)
        if not mat:  # 2025 em diante: matrículas numa tabela própria (Tabela_Matricula), ligada pela escola
            tm = [x for x in names if re.search(r"(?i)tabela_matricula.*\.csv$", x)]
            if not tm:
                erros.append(f"{u}: sem colunas de matrícula"); continue
            hm = hd(tm[0])
            print("colunas matrícula:", hm[:80], len(hm), flush=True)
            mat = [c for c in hm if c in MATC]
            if not mat or "CO_ENTIDADE" not in hm:
                erros.append(f"{u}: Tabela_Matricula sem QT_MAT_BAS/CO_ENTIDADE ({hm[:30]})"); continue
            with z.open(tm[0]) as fh:
                mt = pd.read_csv(fh, sep=";", encoding="latin-1", usecols=["CO_ENTIDADE"] + mat, low_memory=False)
            print(len(mt), "linhas de matrícula", flush=True)
            mt = mt.groupby("CO_ENTIDADE", as_index=False)[mat].sum()
            df = df.merge(mt, on="CO_ENTIDADE", how="left")
        print(len(df), "escolas; dependência:", df.TP_DEPENDENCIA.value_counts().to_dict(), flush=True)
        for c in mat:
            df[c] = pd.to_numeric(df[c], errors="coerce").fillna(0)
        df["rede"] = df.TP_DEPENDENCIA.map({1: "federal", 2: "estadual", 3: "municipal", 4: "privada"})
        g = df.groupby(["CO_MUNICIPIO", "rede"])[mat].sum().unstack("rede").fillna(0)
        g.columns = [f"{a.lower()}_{b}" for a, b in g.columns]
        g["escolas_municipais"] = df[df.TP_DEPENDENCIA == 3].groupby("CO_MUNICIPIO").size()
        g = g.reset_index()
        g["ano"] = ano
        g.to_csv(OUT / "censo_matriculas.csv", index=False)
        print("total matrículas básicas:", {c: g[c].sum() for c in g.columns if c.startswith("qt_mat_bas")}, flush=True)
        return u, len(g), f"Censo Escolar {ano} ({alvo[0]})"
    raise RuntimeError(" | ".join(erros))


t0 = time.time()
try:
    url, n, ed = globals()[ALVO](*ARGS)
    REP = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
except Exception as e:  # noqa: BLE001
    traceback.print_exc()
    REP = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
print(ALVO, REP, flush=True)
(OUT / f"coleta_{ALVO}{'_' + ARGS[0] if ARGS else ''}.json").write_text(json.dumps(REP, ensure_ascii=False, indent=1))
