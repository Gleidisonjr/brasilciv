"""Coleta da composição da receita municipal (roda no GitHub Actions): SICONFI, DCA Anexo I-C de cada prefeitura.

    python tools/coleta_receitas.py <saida> recon            # despeja o Anexo I-C completo de algumas prefeituras
    python tools/coleta_receitas.py <saida> receitas <k> <n> # shard k de n: valores por categoria, por município

A API de dados abertos do SICONFI (apidatalake.tesouro.gov.br) exige id_ente, então itera as prefeituras. Para cada uma
usa a DCA de 2025; se a prefeitura não entregou, a de 2024 (marcada na coluna `ano`). Grava, por município, o valor
bruto realizado e as deduções (FUNDEB e outras) de cada conta da lista CONTAS (códigos do ementário da receita, MCASP).
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVO = sys.argv[2] if len(sys.argv) > 2 else "receitas"
ARGS = sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"

# conta do Anexo I-C → nome curto. Códigos conferidos no recon (Anexo I-C da DCA 2025 de capitais e municípios pequenos).
CONTAS = {
    "RO1.0.0.0.00.0.0": "rec_corr",       # receitas correntes (total)
    "RO1.1.1.2.50.0.0": "iptu",
    "RO1.1.1.2.53.0.0": "itbi",
    "RO1.1.1.3.03.0.0": "irrf",           # IR retido na fonte sobre o que a prefeitura paga (art. 158, I, CF)
    "RO1.1.1.4.51.0.0": "iss",
    "RO1.1.2.0.00.0.0": "taxas",
    "RO1.2.4.0.00.0.0": "cosip",          # contribuição de iluminação pública
    "RO1.7.0.0.00.0.0": "transf_corr",
    "RO1.7.1.1.51.0.0": "fpm",            # cota mensal + cotas extraordinárias (1% jul/set/dez)
    "RO1.7.1.1.52.0.0": "itr",
    "RO1.7.1.2.00.0.0": "royalties_uniao",
    "RO1.7.1.3.00.0.0": "sus_uniao",
    "RO1.7.1.5.00.0.0": "fundeb_uniao",   # complementação da União ao FUNDEB
    "RO1.7.2.1.50.0.0": "icms",
    "RO1.7.2.1.51.0.0": "ipva",
    "RO1.7.2.2.00.0.0": "royalties_estado",
    "RO1.7.2.3.00.0.0": "sus_estado",
    "RO1.7.5.1.00.0.0": "fundeb",         # retorno do FUNDEB (fundo estadual)
}


def dca(ano, anexo, ente):
    for i in range(5):
        try:
            r = requests.get(f"{S}/dca", params={"an_exercicio": ano, "no_anexo": anexo, "id_ente": ente}, headers=UA, timeout=90)
            if r.status_code == 200:
                return r.json().get("items", [])
            if r.status_code == 429:
                time.sleep(10 * (i + 1))
                continue
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3 * (i + 1))
    return None


def recon():
    rows = []
    for ente in ["5103403", "3550308", "5107602", "2111300", "1100015", "5100102", "4314902"]:  # Cuiabá, SP, Rondonópolis…
        items = dca(2025, "DCA-Anexo I-C", ente) or dca(2024, "DCA-Anexo I-C", ente) or []
        for x in items:
            rows.append({k: x.get(k) for k in ("exercicio", "cod_ibge", "coluna", "cod_conta", "conta", "valor")})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "recon_ic.csv", index=False)
    print(df.coluna.value_counts())
    cc = df[df.cod_ibge.astype(str) == "5103403"].drop_duplicates("cod_conta")[["cod_conta", "conta"]]
    with pd.option_context("display.max_rows", 2000, "display.max_colwidth", 120, "display.width", 250):
        print(cc.to_string())
    return f"{S}/dca", len(df), "DCA 2025 (recon)"


def um_ente(ente):
    for ano in (2025, 2024):
        items = dca(ano, "DCA-Anexo I-C", ente)
        if not items:
            continue
        out = {"cod": ente, "ano": ano}
        for x in items:
            k = CONTAS.get(x["cod_conta"])
            if not k:
                continue
            v = float(x["valor"] or 0)
            col = x["coluna"]
            if col == "Receitas Brutas Realizadas":
                out[k] = out.get(k, 0) + v
            elif "FUNDEB" in col.upper():
                out[k + "_dfundeb"] = out.get(k + "_dfundeb", 0) + v
            else:  # outras deduções (restituições, transferências constitucionais…)
                out[k + "_doutras"] = out.get(k + "_doutras", 0) + v
        return out
    return {"cod": ente, "ano": None}


def receitas(shard="0", nshard="1"):
    k, n = int(shard), int(nshard)
    ents = requests.get(f"{S}/entes", headers=UA, timeout=120).json()["items"]
    mun = sorted({e["cod_ibge"] for e in ents if e["esfera"] == "M"})[k::n]
    print("municípios neste shard:", len(mun), flush=True)
    res, t0, fim = [], time.time(), time.time() + 160 * 60
    name = f"receitas_dca_{k}.csv"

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


t0 = time.time()
tag = ALVO + ("_" + ARGS[0] if ARGS else "")
try:
    url, nlin, ed = globals()[ALVO](*ARGS)
    rep = {"status": "ok", "url": url, "linhas": nlin, "edicao": ed, "seg": round(time.time() - t0)}
except Exception as e:  # noqa: BLE001
    traceback.print_exc()
    rep = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
print(tag, rep, flush=True)
(OUT / f"coleta_{tag}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
