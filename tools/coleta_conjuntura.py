"""Coleta da conjuntura econômica mensal (roda no GitHub Actions; BCB, IBGE e MTE não respondem fora dele).

    python tools/coleta_conjuntura.py <saida> [sgs] [sidra] [caged] [caged_hist]

Só dados oficiais observados (nada de expectativas ou projeções). Alvos:
  sgs        séries do SGS/BCB: Selic meta, IPCA (mês e 12 meses), dólar PTAX, IBC-Br, IBCR regionais e estaduais
             (descobertas pelo catálogo de dados abertos do BCB), saldo de crédito PF/PJ e inadimplência.
  sidra      IBGE/SIDRA: IPCA por região metropolitana e município (tabela 7060), desocupação mensal em trimestre
             móvel (6381) e trimestral por UF (4099).
  caged      Novo CAGED (MTE, microdados no FTP do PDET): saldo por UF e competência, do 1º mês do ano anterior até
             o último divulgado (MOV + FOR − EXC, isto é, a série "com ajustes"). Grava caged_uf_recente.csv.
  caged_hist o mesmo desde jan/2020 (lento, ~1h30; roda à parte). Grava caged_uf_2020.csv.

Cada alvo é independente (try/except); grava CSVs compactos e <saida>/coleta.json (status, url, edição).
"""
from __future__ import annotations

import ftplib
import io
import json
import re
import subprocess
import sys
import time
import traceback
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["sgs", "sidra", "caged"]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)", "Accept": "application/json"}
REPORT: dict = {}
INICIO = "01/01/2015"

# código SGS → (id interno, título esperado; conferido contra o catálogo do BCB)
SGS = {
    432: ("selic_meta", "Taxa de juros - Meta Selic definida pelo Copom"),
    433: ("ipca_mes", "Índice nacional de preços ao consumidor-amplo (IPCA)"),
    13522: ("ipca_12m", "Índice nacional de preços ao consumidor - amplo (IPCA) - em 12 meses"),
    1: ("ptax_venda_dia", "Taxa de câmbio - Livre - Dólar americano (venda) - diário"),
    3698: ("ptax_venda_mes", "Taxa de câmbio - Livre - Dólar americano (venda) - Média de período - mensal"),
    3696: ("ptax_venda_fim", "Taxa de câmbio - Livre - Dólar americano (venda) - Fim de período - mensal"),
    24363: ("ibcbr", "Índice de Atividade Econômica do Banco Central (IBC-Br)"),
    24364: ("ibcbr_dessaz", "Índice de Atividade Econômica do Banco Central (IBC-Br) - com ajuste sazonal"),
    20539: ("credito_total", "Saldo da carteira de crédito - Total"),
    20540: ("credito_pj", "Saldo da carteira de crédito - Pessoas jurídicas - Total"),
    20541: ("credito_pf", "Saldo da carteira de crédito - Pessoas físicas - Total"),
    21082: ("inad_total", "Inadimplência da carteira de crédito - Total"),
    21083: ("inad_pj", "Inadimplência da carteira de crédito - Pessoas jurídicas - Total"),
    21084: ("inad_pf", "Inadimplência da carteira de crédito - Pessoas físicas - Total"),
}


def get(url, tries=6, timeout=120, **kw):
    err = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            err = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:  # noqa: BLE001
            err = repr(e)
        print("  tentativa", i, url[:160], err, flush=True)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url} → {err}")


DIARIAS = {1, 432}   # séries diárias: a API aceita no máximo 10 anos por consulta


def sgs_series(code, inicio=INICIO):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados?formato=json&dataInicial={inicio}"
    if code in DIARIAS:
        data = get(url + "&dataFinal=31/12/2022").json() + get(f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados?formato=json&dataInicial=01/01/2023").json()
    else:
        data = get(url).json()
    df = pd.DataFrame(data).drop_duplicates("data")
    df["data"] = pd.to_datetime(df["data"], dayfirst=True).dt.strftime("%Y-%m-%d")
    df["valor"] = pd.to_numeric(df["valor"], errors="coerce")
    return url, df


# ------------------------------------------------------------------ SGS
def sgs():
    codes = dict(SGS)
    # IBCR: descobre os códigos pelo catálogo (títulos "Índice de Atividade Econômica Regional - ...").
    found = {}
    for start in (0, 100, 200):
        try:
            r = get(f"https://dadosabertos.bcb.gov.br/api/3/action/package_search?q=IBCR&rows=100&start={start}", tries=3).json()
        except Exception as e:  # noqa: BLE001
            print("busca IBCR falhou", e, flush=True)
            break
        res = r["result"]["results"]
        for p in res:
            m = re.match(r"^(\d+)-sgs$", p.get("name", ""))
            t = p.get("title", "")
            if m and "Atividade Econ" in t and "Regional" in t:
                found[int(m.group(1))] = t
        if len(res) < 100:
            break
    print("IBCR no catálogo:", len(found), flush=True)
    for c, t in sorted(found.items()):
        print("  ", c, t, flush=True)
        codes[c] = ("ibcr_" + str(c), t)
    meta, frames, falhas = {}, [], []
    for code, (sid, esperado) in codes.items():
        try:
            url, df = sgs_series(code)
            titulo = found.get(code) or esperado
            notes = ""
            meta[str(code)] = {"id": sid, "esperado": esperado, "titulo_catalogo": titulo, "notas": notes, "url": url,
                               "n": len(df), "inicio": df["data"].min(), "fim": df["data"].max()}
            print(f"SGS {code} {sid}: {len(df)} obs {df['data'].min()}–{df['data'].max()} | catálogo: {titulo}", flush=True)
            df.insert(0, "codigo", code)
            frames.append(df)
        except Exception as e:  # noqa: BLE001
            falhas.append(f"{code}: {e!r}"[:200])
            print("SGS falhou", code, e, flush=True)
        time.sleep(0.5)
    out = pd.concat(frames)
    out.to_csv(OUT / "sgs.csv", index=False)
    json.dump(meta, open(OUT / "sgs_meta.json", "w"), ensure_ascii=False, indent=1)
    fim = max(m["fim"] for m in meta.values())
    return "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{codigo}/dados", len(meta), f"até {fim}" + (f"; falhas: {falhas}" if falhas else "")


# ------------------------------------------------------------------ SIDRA
def sidra_get(path):
    url = "https://apisidra.ibge.gov.br/values" + path
    data = get(url, timeout=300).json()
    head, rows = data[0], data[1:]
    df = pd.DataFrame(rows)
    print("SIDRA", path, len(df), head, flush=True)
    return url, df.rename(columns=head)


def sidra():
    urls = []
    # IPCA por RM/município (7060): variação mensal (63) e acumulada em 12 meses (2265), índice geral (c315/7169).
    u, df = sidra_get("/t/7060/n1/all/n7/all/n6/all/v/63,2265/p/all/c315/7169")
    urls.append(u)
    df.to_csv(OUT / "sidra_7060.csv", index=False)
    # Desocupação mensal (trimestre móvel), Brasil.
    u, df = sidra_get("/t/6381/n1/all/v/4099/p/all")
    urls.append(u)
    df.to_csv(OUT / "sidra_6381.csv", index=False)
    # Desocupação trimestral por UF.
    u, df = sidra_get("/t/4099/n1/all/n3/all/v/4099/p/all")
    urls.append(u)
    df.to_csv(OUT / "sidra_4099.csv", index=False)
    return " ".join(urls), 3, "ver CSVs"


# ------------------------------------------------------------------ CAGED (microdados do PDET)
def _norm(c):
    import unicodedata
    return unicodedata.normalize("NFKD", c).encode("ascii", "ignore").decode().lower().strip()


def _caged(desde, nome):
    base = "/pdet/microdados/NOVO CAGED"

    def conn():
        for i in range(8):
            try:
                c = ftplib.FTP("ftp.mtps.gov.br", timeout=300, encoding="latin-1"); c.login(); return c
            except Exception as e:  # noqa: BLE001
                print("FTP conexão falhou", i, e, flush=True); time.sleep(20 * (i + 1))
        raise RuntimeError("FTP inacessível")
    f = conn()
    f.cwd(base)
    anos = sorted(int(a) for a in f.nlst() if a.isdigit() and int(a) >= desde)
    tot = {}   # (competencia, uf) -> [adm, desl, saldo]
    ult = None
    for ano in anos:
        f.cwd(f"{base}/{ano}")
        for m in sorted(x for x in f.nlst() if x.isdigit()):
            f.cwd(f"{base}/{ano}/{m}")
            files = f.nlst()
            for kind in ("MOV", "FOR", "EXC"):
                name = next((x for x in files if x.upper().startswith(f"CAGED{kind}")), None)
                if not name:
                    continue
                dest = Path("/tmp") / name
                for i in range(5):
                    try:
                        f.cwd(f"{base}/{ano}/{m}")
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
                enc = "utf-8" if b"\xc3" in txt[:5000] else "latin-1"
                df = pd.read_csv(io.BytesIO(txt), sep=";", encoding=enc, dtype=str,
                                 usecols=lambda c: _norm(c) in ("uf", "saldomovimentacao", "competenciamov"))
                del txt
                df.columns = [_norm(c) for c in df.columns]
                df = df[df["competenciamov"].str[:4].astype(int) >= desde]
                df["s"] = pd.to_numeric(df["saldomovimentacao"], errors="coerce")
                sign = -1 if kind == "EXC" else 1
                g = df.groupby(["competenciamov", "uf"])["s"].agg(adm=lambda s: (s > 0).sum(), desl=lambda s: (s < 0).sum(), saldo="sum")
                for k, r in g.iterrows():
                    t = tot.setdefault(k, [0, 0, 0])
                    t[0] += sign * int(r.adm); t[1] += sign * int(r.desl); t[2] += sign * int(r.saldo)
                print(f"{m} {kind} {name}: {len(df)} linhas, saldo {sign * df['s'].sum():+.0f}", flush=True)
            ult = m
    try: f.quit()
    except Exception: pass  # noqa: E701
    out = pd.DataFrame([(*k, *v) for k, v in tot.items()], columns=["competencia", "uf", "admissoes", "desligamentos", "saldo"])
    out = out.sort_values(["competencia", "uf"])
    out.to_csv(OUT / nome, index=False)
    br = out.groupby("competencia").saldo.sum()
    print("saldo Brasil por competência (últimos 14):", br.tail(14).to_dict(), flush=True)
    print("saldo Brasil por ano:", br.groupby(br.index.str[:4]).sum().to_dict(), flush=True)
    return f"ftp://ftp.mtps.gov.br{base}", len(out), f"{desde}-01 a {ult[:4]}-{ult[4:]} (arquivos até {ult})"


def caged():
    return _caged(time.gmtime().tm_year - 1, "caged_uf_recente.csv")


def caged_hist():
    return _caged(2020, "caged_uf_2020.csv")


FUNCS = {"sgs": sgs, "sidra": sidra, "caged": caged, "caged_hist": caged_hist}

for alvo in ALVOS:
    t0 = time.time()
    try:
        url, n, ed = FUNCS[alvo]()
        REPORT[alvo] = {"ok": True, "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[alvo] = {"ok": False, "erro": repr(e)[:600], "seg": round(time.time() - t0)}
    print(alvo, REPORT[alvo], flush=True)
    json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)
