"""Coleta de dados demográficos e previdenciários (roda no GitHub Actions, onde ibge.gov.br e gov.br são acessíveis).

    python tools/coleta_demografia.py <saida> [alvo ...]

Alvos independentes (cada um com try/except), gravam arquivos compactos em <saida>/ e o relatório <saida>/coleta.json:
  descobre    lista as tabelas do SIDRA do Censo 2022 sobre migração, naturalidade e idade (metadados), para conferência
  migracao    Censo 2022 (amostra): migração de data fixa (residência em 31/07/2017) por município e por UF
  idade       Censo 2022 (universo): população por sexo e grupo de idade por município; Censo 2010: população total
  projecoes   Projeções da População do IBGE, revisão 2024 (idade simples e indicadores, Brasil e UFs, 2000–2070)
  inss        Benefícios emitidos pelo INSS por município (Ministério da Previdência, dezembro de 2025)
"""
from __future__ import annotations

import json
import re
import sys
import time
import traceback
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["descobre", "migracao", "idade", "projecoes", "inss"]
REPORT: dict = {}
API = "https://servicodados.ibge.gov.br/api/v3/agregados"
SIDRA = "https://apisidra.ibge.gov.br/values"


def log(*a):
    print(*a, flush=True)


def get(url, timeout=300, tries=4, **kw):
    last = ""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}: {r.text[:200]}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        log("  retry", url, last)
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def sidra(path):
    """Consulta a API do SIDRA (formato /values) e devolve DataFrame com cabeçalho legível."""
    r = get(f"{SIDRA}{path}?formato=json")
    js = r.json()
    df = pd.DataFrame(js[1:])
    df.columns = [js[0][c] for c in df.columns]
    return df


def meta(tid):
    return get(f"{API}/{tid}/metadados").json()


# ------------------------------------------------------------------------------------------------ descoberta
KW = re.compile(r"migra|resid[eê]ncia anterior|data fixa|naturalidade|nascimento|lugar de nascimento|reside|grupos? de idade|idade", re.I)


def descobre():
    todos = get(API).json()
    hits = []
    for p in todos:
        if "Censo Demogr" not in p["nome"]:
            continue
        for a in p["agregados"]:
            if KW.search(a["nome"]):
                hits.append({"pesquisa": p["nome"], "id": int(a["id"]), "nome": a["nome"]})
    hits.sort(key=lambda h: -h["id"])
    log(f"{len(hits)} tabelas candidatas")
    out = []
    for h in hits:
        if h["id"] < 9000:  # tabelas do Censo 2022 são as de número alto
            continue
        try:
            m = meta(h["id"])
            h["periodos"] = m.get("periodicidade")
            h["niveis"] = m.get("nivelTerritorial")
            h["variaveis"] = [(v["id"], v["nome"]) for v in m.get("variaveis", [])]
            h["classificacoes"] = [{"id": c["id"], "nome": c["nome"], "n": len(c["categorias"]),
                                    "cats": [(k["id"], k["nome"]) for k in c["categorias"][:60]]} for c in m.get("classificacoes", [])]
        except Exception as e:  # noqa: BLE001
            h["erro"] = repr(e)
        out.append(h)
        log(h["id"], h["nome"][:150], "| níveis:", (h.get("niveis") or {}).get("Administrativo"))
    json.dump({"todas": hits, "detalhe": out}, open(OUT / "descobre.json", "w"), ensure_ascii=False, indent=0)
    return {"candidatas": len(hits), "detalhadas": len(out)}


# ------------------------------------------------------------------------------------------------ migração
def migracao():
    cfg = json.load(open(Path(__file__).with_name("demografia_tabelas.json")))["migracao"]
    res = {}
    for nome, path in cfg.items():
        try:
            df = sidra(path)
            df.to_csv(OUT / f"mig_{nome}.csv", index=False)
            res[nome] = {"linhas": len(df), "url": SIDRA + path, "colunas": list(df.columns)}
            log(nome, len(df), list(df.columns))
            log(df.head(3).to_string())
        except Exception as e:  # noqa: BLE001
            res[nome] = {"erro": repr(e)[:400], "url": SIDRA + path}
            log("ERRO", nome, e)
    return res


# ------------------------------------------------------------------------------------------------ idade
def idade():
    cfg = json.load(open(Path(__file__).with_name("demografia_tabelas.json")))["idade"]
    res = {}
    for nome, path in cfg.items():
        try:
            df = sidra(path)
            df.to_csv(OUT / f"idade_{nome}.csv", index=False)
            res[nome] = {"linhas": len(df), "url": SIDRA + path, "colunas": list(df.columns)}
            log(nome, len(df), list(df.columns))
            log(df.head(3).to_string())
        except Exception as e:  # noqa: BLE001
            res[nome] = {"erro": repr(e)[:400], "url": SIDRA + path}
            log("ERRO", nome, e)
    return res


# ------------------------------------------------------------------------------------------------ projeções 2024
FTP_PROJ = "https://ftp.ibge.gov.br/Projecao_da_Populacao/Projecao_da_Populacao_2024/"


def projecoes():
    res = {}
    for f in ["projecoes_2024_tab1_idade_simples.xlsx", "projecoes_2024_tab4_indicadores.xlsx"]:
        r = get(FTP_PROJ + f, timeout=600)
        (OUT / f).write_bytes(r.content)
        res[f] = {"bytes": len(r.content), "url": FTP_PROJ + f}
        log(f, len(r.content))
    return res


# ------------------------------------------------------------------------------------------------ INSS
PREV = "https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/arquivos/"


def inss():
    res = {}
    for f in ["ben_municipios_especie_2025.xlsx", "ben_municipios_clientela_2025.xlsx"]:
        try:
            r = get(PREV + f, timeout=600)
            (OUT / f).write_bytes(r.content)
            res[f] = {"bytes": len(r.content), "url": PREV + f}
            x = pd.ExcelFile(OUT / f)
            for s in x.sheet_names[:3]:
                log(f, s)
                log(x.parse(s, header=None, nrows=12).to_string()[:3000])
        except Exception as e:  # noqa: BLE001
            res[f] = {"erro": repr(e)[:400], "url": PREV + f}
            log("ERRO", f, e)
    return res


for alvo in ALVOS:
    log(f"===== {alvo}")
    t0 = time.time()
    try:
        REPORT[alvo] = {"status": "ok", **(globals()[alvo]() or {})}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[alvo] = {"status": "erro", "erro": repr(e)[:500]}
    REPORT[alvo]["segundos"] = round(time.time() - t0)
    REPORT[alvo]["coletado_em"] = time.strftime("%Y-%m-%d %H:%M UTC", time.gmtime())
json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)
log(json.dumps(REPORT, ensure_ascii=False)[:3000])
