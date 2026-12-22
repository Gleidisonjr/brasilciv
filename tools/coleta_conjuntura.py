"""Coleta da conjuntura econômica mensal (roda no GitHub Actions; BCB e IBGE não respondem fora dele).

    python tools/coleta_conjuntura.py <saida> [sgs] [focus] [sidra] [caged]

Alvos:
  sgs    séries do SGS/BCB (Selic meta, IPCA, PTAX, IBC-Br, IBCR regionais e estaduais, crédito, inadimplência,
         CAGED nacional). Os códigos e os títulos são conferidos no catálogo de dados abertos do BCB (CKAN) e gravados
         em sgs_meta.json; as séries IBCR são descobertas pelo catálogo (busca "IBCR").
  focus  expectativas anuais do Focus (API Olinda): IPCA, Selic, PIB Total e Câmbio para 2026 e 2027.
  sidra  IBGE/SIDRA: IPCA por região metropolitana e município (tabela 7060), desocupação mensal (6381) e
         trimestral por UF (4099).
  caged  Novo CAGED (MTE): planilha de tabelas da divulgação mais recente (série mensal por UF desde jan/2020).
         Se a planilha não for encontrada, cai para os microdados CAGEDMOV no FTP (sem ajustes) por UF.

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
ALVOS = sys.argv[2:] or ["sgs", "focus", "sidra", "caged"]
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
    28763: ("caged_saldo_br", "Novo Caged - saldo"),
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


def ckan_title(code):
    try:
        r = get(f"https://dadosabertos.bcb.gov.br/api/3/action/package_show?id={code}-sgs", tries=2, timeout=60).json()
        res = r["result"]
        return res.get("title"), (res.get("notes") or "")[:400]
    except Exception as e:  # noqa: BLE001
        return None, f"catálogo indisponível: {e!r}"[:200]


def sgs_series(code, inicio=INICIO):
    url = f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{code}/dados?formato=json&dataInicial={inicio}"
    data = get(url).json()
    df = pd.DataFrame(data)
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
            ini = "01/01/2017" if code == 1 else INICIO   # séries diárias: limite de 10 anos por consulta
            url, df = sgs_series(code, ini)
            titulo = found.get(code)
            notes = ""
            if titulo is None:
                titulo, notes = ckan_title(code)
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


# ------------------------------------------------------------------ Focus (Olinda)
def focus():
    base = "https://olinda.bcb.gov.br/olinda/servico/Expectativas/versao/v1/odata/ExpectativasMercadoAnuais"
    frames = []
    for ind in ("IPCA", "Selic", "PIB Total", "Câmbio"):
        flt = f"Indicador eq '{ind}' and (DataReferencia eq '2026' or DataReferencia eq '2027') and Data ge '2025-01-01'"
        params = {"$filter": flt, "$format": "json", "$top": "100000",
                  "$select": "Indicador,Data,DataReferencia,Media,Mediana,DesvioPadrao,Minimo,Maximo,numeroRespondentes,baseCalculo"}
        r = get(base, params=params, timeout=180)
        df = pd.DataFrame(r.json()["value"])
        print("Focus", ind, len(df), df.columns.tolist(), df["Data"].max() if len(df) else None, flush=True)
        frames.append(df)
    out = pd.concat(frames)
    out.to_csv(OUT / "focus.csv", index=False)
    return base, len(out), f"até {out['Data'].max()}"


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


# ------------------------------------------------------------------ CAGED
MESES = ["janeiro", "fevereiro", "marco", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def caged():
    base = "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/novo-caged"
    tried = []
    for ano in (2026, 2025):
        for mi in range(11, -1, -1):
            page = f"{base}/{ano}/{MESES[mi]}"
            try:
                r = requests.get(page, headers={"User-Agent": UA["User-Agent"]}, timeout=60)
            except Exception as e:  # noqa: BLE001
                tried.append(f"{page} {e!r}"[:120]); continue
            if r.status_code != 200:
                tried.append(f"{page} HTTP {r.status_code}"); continue
            links = sorted(set(re.findall(r'href="([^"]+?\.xlsx?)(?:/@@download[^"]*)?"', r.text, flags=re.I)))
            print(page, "xlsx:", links, flush=True)
            tab = [l for l in links if "tabela" in l.lower()]
            if not tab:
                tried.append(f"{page} sem tabelas"); continue
            url = tab[0] if tab[0].startswith("http") else "https://www.gov.br" + tab[0]
            x = get(url, timeout=300).content
            (OUT / "caged_tabelas.xlsx").write_bytes(x)
            xl = pd.ExcelFile(io.BytesIO(x))
            for sh in xl.sheet_names:
                d = xl.parse(sh, header=None, nrows=8)
                print("  aba", sh, "|", " / ".join(str(v) for v in d.fillna("").values.ravel()[:30] if str(v).strip())[:400], flush=True)
            return url, len(xl.sheet_names), f"{MESES[mi]}/{ano}"
    print("sem planilha: ", tried, flush=True)
    raise RuntimeError("planilha de tabelas do Novo CAGED não encontrada: " + "; ".join(tried[:6]))


def caged_ftp():
    """Plano B (lento): soma saldomovimentação dos CAGEDMOV por UF e competência, 2020–2026 (sem ajustes)."""
    def conn():
        for i in range(8):
            try:
                c = ftplib.FTP("ftp.mtps.gov.br", timeout=300, encoding="latin-1"); c.login(); return c
            except Exception as e:  # noqa: BLE001
                print("FTP conexão falhou", i, e, flush=True); time.sleep(20 * (i + 1))
        raise RuntimeError("FTP inacessível")
    f = conn()
    rows = []
    for ano in range(2020, 2027):
        b = f"/pdet/microdados/NOVO CAGED/{ano}"
        f.cwd(b)
        for m in sorted(x for x in f.nlst() if x.isdigit()):
            f.cwd(f"{b}/{m}")
            name = next((x for x in f.nlst() if x.upper().startswith("CAGEDMOV")), None)
            if not name:
                continue
            dest = Path("/tmp") / name
            with open(dest, "wb") as fh:
                f.retrbinary("RETR " + name, fh.write)
            txt = subprocess.run(["7z", "e", "-so", str(dest)], capture_output=True, check=True).stdout
            dest.unlink()
            df = pd.read_csv(io.BytesIO(txt), sep=";", dtype=str, usecols=lambda c: c.lower() in ("uf", "saldomovimentação", "saldomovimentacao", "competênciamov", "competenciamov"),
                             encoding="utf-8" if b"\xc3" in txt[:5000] else "latin-1")
            del txt
            df.columns = ["comp" if "comp" in c.lower() else ("uf" if c.lower() == "uf" else "s") for c in df.columns]
            df["s"] = pd.to_numeric(df["s"], errors="coerce")
            g = df.groupby(["comp", "uf"])["s"].sum().reset_index()
            rows.append(g)
            print(m, len(df), int(df["s"].sum()), flush=True)
    out = pd.concat(rows).groupby(["comp", "uf"])["s"].sum().reset_index()
    out.to_csv(OUT / "caged_mov_uf.csv", index=False)
    return "ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED", len(out), f"até {out['comp'].max()}"


FUNCS = {"sgs": sgs, "focus": focus, "sidra": sidra, "caged": caged, "caged_ftp": caged_ftp}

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
