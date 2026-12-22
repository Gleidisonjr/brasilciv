"""Coleta para o relatório municipal (roda no GitHub Actions): PIB dos Municípios por setor, 2021–2023 (SIDRA 5938).

    python tools/coleta_relatorio.py <saida>

O espelho do PIB usado no projeto só traz o valor adicionado por setor até 2021. Este script baixa da API de
agregados do IBGE (tabela 5938) o PIB, os impostos e o VAB por atividade de 2021, 2022 e 2023 para todos os
municípios (2021 entra só para conferir contra o espelho). Grava <saida>/pib_setores_2021_2023.csv (R$ mil) e
<saida>/coleta.json com status, URL e edição.
"""
from __future__ import annotations

import json
import sys
import time
import traceback
import unicodedata
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta)"}
API = "https://servicodados.ibge.gov.br/api/v3/agregados/5938"
REPORT: dict = {}


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower() if c.isalnum())


def get(url, **kw):
    for i in range(6):
        try:
            r = requests.get(url, headers=UA, timeout=180, **kw)
            r.raise_for_status()
            return r.json()
        except Exception as e:  # noqa: BLE001
            print("falhou", i, url, e, flush=True)
            time.sleep(10 * (i + 1))
    raise RuntimeError(f"sem resposta: {url}")


def setores():
    meta = get(f"{API}/metadados")
    print("tabela:", meta.get("nome"), flush=True)
    print("períodos:", meta.get("periodicidade"), flush=True)
    for v in meta["variaveis"]:
        print("var", v["id"], v["nome"], v.get("unidade"), flush=True)
    want = {}
    for v in meta["variaveis"]:
        n = norm(v["nome"])
        if "participacao" in n or "percentual" in n:
            continue
        if n.startswith("produtointernobrutoaprecoscorrentes"):
            want["pib"] = v["id"]
        elif n.startswith("impostos"):
            want["impostos"] = v["id"]
        elif "valoradicionadobrutoaprecoscorrentestotal" in n:
            want["vab_total"] = v["id"]
        elif "agropecuaria" in n:
            want["vab_agro"] = v["id"]
        elif "industria" in n:
            want["vab_industria"] = v["id"]
        elif "servicos" in n:  # "serviços, exclusive administração…" (antes do teste de administração)
            want["vab_servicos"] = v["id"]
        elif "administracao" in n:
            want["vab_adm_publica"] = v["id"]
    print("variáveis escolhidas:", want, flush=True)
    per = get(f"{API}/periodos")
    anos = [p["id"] for p in per]
    print("períodos disponíveis:", anos, flush=True)
    alvo = [a for a in ("2021", "2022", "2023", "2024") if a in anos]
    ufs = [11, 12, 13, 14, 15, 16, 17, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]
    rows: dict = {}
    vids = "|".join(str(v) for v in want.values())
    inv = {str(v): k for k, v in want.items()}
    for uf in ufs:
        url = f"{API}/periodos/{'|'.join(alvo)}/variaveis/{vids}?localidades=N6[N3[{uf}]]"
        data = get(url)
        for var in data:
            key = inv[str(var["id"])]
            for res in var["resultados"]:
                for s in res["series"]:
                    cod = s["localidade"]["id"]
                    for ano, val in s["serie"].items():
                        r = rows.setdefault((cod, ano), {"cod": cod, "nome": s["localidade"]["nome"], "ano": ano})
                        try:
                            r[key] = float(val)
                        except (TypeError, ValueError):
                            r[key] = None
        print("UF", uf, "ok", len(rows), flush=True)
    df = pd.DataFrame(rows.values()).sort_values(["ano", "cod"])
    df.to_csv(OUT / "pib_setores_2021_2023.csv", index=False)
    print(df.groupby("ano").agg({"cod": "count", **{k: "sum" for k in want}}).T, flush=True)
    REPORT["setores"] = {"status": "ok", "url": f"{API}/periodos/<anos>/variaveis/{vids}?localidades=N6[N3[<uf>]]",
                         "edicao": f"PIB dos Municípios, anos {', '.join(alvo)}", "variaveis": want,
                         "linhas": int(len(df)), "anos": alvo}


for nome, fn in [("setores", setores)]:
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[nome] = {"status": "erro", "erro": repr(e)}
json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(REPORT, ensure_ascii=False, indent=1))
