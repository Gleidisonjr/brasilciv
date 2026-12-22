"""Coleta para o simulador da reforma tributária (roda no GitHub Actions).

    python tools/coleta_tributaria.py <saida> descobrir
    python tools/coleta_tributaria.py <saida> dca <shard> <nshards>

descobrir: imprime as contas do DCA Anexo I-C ligadas a ISS e ICMS para alguns entes e anos (para fixar os códigos).
dca: para cada ente (municípios, estados e DF) e cada ano 2019–2025, lê o DCA Anexo I-C (SICONFI) e guarda só ISS,
cota-parte do ICMS e ICMS (receita bruta e deduções por coluna). Grava tributaria_dca_<shard>.csv e coleta.json.
"""
from __future__ import annotations

import json
import re
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVO = sys.argv[2] if len(sys.argv) > 2 else "descobrir"
ARGS = sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
ANOS = list(range(2019, 2026))
RX = re.compile(r"ICMS|Circula..o de Mercadorias|Servi.os de Qualquer Natureza|ISS", re.I)


def dca(ano, ente, anexo="DCA-Anexo I-C"):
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


def descobrir():
    rows = []
    for ente in ("3550308", "5103403", "35", "51", "53"):
        for ano in (2019, 2020, 2021, 2022, 2025):
            it = dca(ano, ente) or []
            cols = sorted({x["coluna"] for x in it})
            print("==", ente, ano, len(it), cols, flush=True)
            for x in it:
                if RX.search(x.get("conta", "")):
                    print(f"  {x['cod_conta']:24s} | {x['coluna'][:40]:40s} | {float(x['valor'] or 0):>18,.2f} | {x['conta'][:110]}", flush=True)
                    rows.append({"ente": ente, "ano": ano, **{k: x[k] for k in ("cod_conta", "conta", "coluna", "valor")}})
    pd.DataFrame(rows).to_csv(OUT / "descobrir.csv", index=False)
    return f"{S}/dca", len(rows), "DCA 2019–2025 (amostra)"


# Códigos (preenchidos após 'descobrir'): conta -> campo
CONTAS: dict[str, str] = json.loads(Path(__file__).with_name("tributaria_contas.json").read_text()) \
    if Path(__file__).with_name("tributaria_contas.json").exists() else {}


def coluna(c):
    c = c.lower()
    if "brutas" in c:
        return "bruta"
    if "fundeb" in c:
        return "ded_fundeb"
    if "constituciona" in c:
        return "ded_transf"
    return "ded_outras"


def um(ente_ano):
    ente, ano = ente_ano
    it = dca(ano, ente)
    if it is None:
        return {"cod": ente, "ano": ano, "status": "falha"}
    out = {"cod": ente, "ano": ano, "status": "ok" if it else "vazio"}
    for x in it:
        k = CONTAS.get(x["cod_conta"])
        if not k:
            continue
        kk = f"{k}_{coluna(x['coluna'])}"
        out[kk] = out.get(kk, 0.0) + float(x["valor"] or 0)
    return out


def dca_all(shard="0", nshard="1"):
    k, n = int(shard), int(nshard)
    ents = requests.get(f"{S}/entes", headers=UA, timeout=120).json()["items"]
    cods = sorted({str(e["cod_ibge"]) for e in ents if e["esfera"] in ("M", "E", "D")})
    cods = cods[k::n]
    jobs = [(c, a) for c in cods for a in ANOS]
    print("entes neste shard:", len(cods), "requisições:", len(jobs), "contas:", CONTAS, flush=True)
    res, t0, fim = [], time.time(), time.time() + 165 * 60
    name = f"tributaria_dca_{k}.csv"

    def job(j):
        return {"cod": j[0], "ano": j[1], "status": "tempo"} if time.time() > fim else um(j)

    try:
        with ThreadPoolExecutor(8) as ex:
            for i, r in enumerate(ex.map(job, jobs)):
                res.append(r)
                if i % 500 == 0:
                    print(i, f"{time.time() - t0:.0f}s", r, flush=True)
                    pd.DataFrame(res).to_csv(OUT / name, index=False)
    finally:
        df = pd.DataFrame(res)
        df.to_csv(OUT / name, index=False)
    print(df.groupby("ano").status.value_counts(), flush=True)
    return f"{S}/dca", int((df.status == "ok").sum()), "DCA 2019–2025 (Anexo I-C)"


REPORT = {}
t0 = time.time()
try:
    url, nl, ed = (descobrir() if ALVO == "descobrir" else dca_all(*ARGS))
    REPORT[ALVO] = {"status": "ok", "url": url, "linhas": nl, "edicao": ed, "seg": round(time.time() - t0)}
except Exception as e:  # noqa: BLE001
    traceback.print_exc()
    REPORT[ALVO] = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
print(REPORT, flush=True)
suf = "_" + ARGS[0] if ARGS else ""
(OUT / f"coleta_{ALVO}{suf}.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
