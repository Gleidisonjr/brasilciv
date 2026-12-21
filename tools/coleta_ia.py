"""Coleta para a previsão (nowcast) do PIB municipal, pensada para rodar no GitHub Actions (SIDRA/IBGE).

    python tools/coleta_ia.py <saida>

Alvos independentes (um erro não derruba os outros); cada um grava um CSV compacto em <saida>/ e o relatório
<saida>/coleta.json (status, URL, linhas, edição):
  pib_trimestral   Contas Nacionais Trimestrais, índice de volume encadeado (tabela 1620): PIB, agro, indústria, serviços
  pib_trimestral_nominal  idem, a preços correntes (tabela 1846)
  pib_mun_recente  PIB dos Municípios do ano mais recente publicado (tabela 5938): se já saiu 2024, serve de validação
  populacao        Estimativas de população 2024–2025 (tabela 6579)
  ipca             IPCA, número-índice mensal (tabela 1737)
"""
from __future__ import annotations

import json
import sys
import time
import traceback
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
SIDRA = "https://apisidra.ibge.gov.br/values"
REPORT: dict = {}


def sidra(path, timeout=300):
    url = f"{SIDRA}/{path}?formato=json"
    last = ""
    for i in range(4):
        try:
            r = requests.get(url, headers=UA, timeout=timeout)
            if r.status_code == 200:
                rows = r.json()
                return url, pd.DataFrame(rows[1:]).rename(columns=rows[0])
            last = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def pib_trimestral():
    # 90707 PIB a preços de mercado, 90687 agropecuária, 90691 indústria, 90696 serviços
    url, d = sidra("t/1620/n1/all/v/583/p/all/c11255/90687,90691,90696,90707")
    print("colunas:", list(d.columns))
    out = pd.DataFrame({"trimestre": d["Trimestre (Código)"], "setor": d["Setores e subsetores"],
                        "indice": pd.to_numeric(d["Valor"], errors="coerce")})
    out.to_csv(OUT / "pib_trimestral.csv", index=False)
    return url, len(out), out["trimestre"].max()


def pib_trimestral_nominal():
    # valores correntes (R$ milhões), para o PIB nacional em reais de 2025 pelo IPCA (mesma régua da série municipal)
    url, d = sidra("t/1846/n1/all/v/585/p/all/c11255/90687,90691,90696,90707")
    out = pd.DataFrame({"trimestre": d["Trimestre (Código)"], "setor": d["Setores e subsetores"],
                        "valor": pd.to_numeric(d["Valor"], errors="coerce")})
    out.to_csv(OUT / "pib_trimestral_nominal.csv", index=False)
    return url, len(out), out["trimestre"].max()


def pib_mun_recente():
    url, d = sidra("t/5938/n6/all/v/37,513,517,6575,525/p/2024")
    if d.empty:
        raise RuntimeError("PIB dos Municípios 2024 ainda não publicado no SIDRA (tabela 5938)")
    print("colunas:", list(d.columns))
    d = d.rename(columns={"Município (Código)": "cod", "Ano": "ano", "Variável (Código)": "var", "Valor": "valor"})
    w = d.pivot_table(index=["cod", "ano"], columns="var", values="valor", aggfunc="first").reset_index()
    w.columns = [str(c) for c in w.columns]
    w = w.rename(columns={"37": "pib", "513": "agro", "517": "ind", "6575": "serv", "525": "adm"})
    for c in ("pib", "agro", "ind", "serv", "adm"):
        if c in w:
            w[c] = pd.to_numeric(w[c], errors="coerce")
    w.to_csv(OUT / "pib_mun_recente.csv", index=False)
    return url, len(w), w["ano"].max()


def populacao():
    url, d = sidra("t/6579/n6/all/v/9324/p/2024,2025")
    d = pd.DataFrame({"cod": d["Município (Código)"], "ano": d["Ano"], "pop": pd.to_numeric(d["Valor"], errors="coerce")})
    d.to_csv(OUT / "populacao_2024_2025.csv", index=False)
    return url, len(d), d["ano"].max()


def ipca():
    url, d = sidra("t/1737/n1/all/v/2266/p/all")
    d = pd.DataFrame({"mes": d["Mês (Código)"], "indice": pd.to_numeric(d["Valor"], errors="coerce")})
    d.to_csv(OUT / "ipca_1737.csv", index=False)
    return url, len(d), d["mes"].max()


TARGETS = {f.__name__: f for f in (pib_trimestral, pib_trimestral_nominal, pib_mun_recente, populacao, ipca)}

if __name__ == "__main__":
    for name in sys.argv[2:] or list(TARGETS):
        t0 = time.time()
        try:
            url, n, vint = TARGETS[name]()
            REPORT[name] = {"ok": True, "url": url, "linhas": int(n), "edicao": str(vint)}
        except Exception as e:  # noqa: BLE001
            REPORT[name] = {"ok": False, "erro": str(e)[:1500], "trace": traceback.format_exc()[-1500:]}
        REPORT[name]["seg"] = round(time.time() - t0, 1)
        print(name, json.dumps(REPORT[name], ensure_ascii=False)[:400], flush=True)
    (OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
