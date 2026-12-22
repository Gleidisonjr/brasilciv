"""Coleta de dados demográficos e previdenciários (roda no GitHub Actions, onde ibge.gov.br e gov.br são acessíveis).

    python tools/coleta_demografia.py <saida> [alvo ...]

Alvos independentes (cada um com try/except), gravam arquivos compactos em <saida>/ e o relatório <saida>/coleta.json:
  descobre    lista as tabelas do SIDRA do Censo 2022 sobre migração, naturalidade e idade (metadados), para conferência
  migracao    Censo 2022 (amostra, tabelas 10160/10159): migração de data fixa por município e por UF; Censo 2010 (3207/3206)
  idade       Censo 2022 (10089) e 2010 (3107): população por sexo e grupo quinquenal de idade por município; estimativas (6579)
  inss        Benefícios emitidos pelo INSS por município (Ministério da Previdência, 2025; tenta 2026)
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
ALVOS = sys.argv[2:] or ["migracao", "idade", "inss"]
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


# ------------------------------------------------------------------------------------------------ SIDRA genérico
UFS = [11, 12, 13, 14, 15, 16, 17, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]
TOTAL = re.compile(r"^total$", re.I)


def consulta(t, nivel, abrir=(), filtro=None, var=None, periodo="all", por_uf=False):
    """Monta a consulta /values a partir dos metadados: classificações em `abrir` vêm com todas as categorias
    (ou as que passam em filtro[nome]); as demais ficam só no Total. Devolve DataFrame (e a URL base)."""
    m = meta(t)
    for c in m.get("classificacoes", []):
        log(f"  {t} c{c['id']} {c['nome']}: " + "; ".join(k["nome"] for k in c["categorias"][:40]))
    v = var or m["variaveis"][0]["id"]
    partes = []
    for c in m.get("classificacoes", []):
        if any(a.lower() in c["nome"].lower() for a in abrir):
            f = (filtro or {}).get(next(a for a in abrir if a.lower() in c["nome"].lower()))
            cats = [k["id"] for k in c["categorias"] if (f is None or f(k["nome"]))]
            partes.append(f"/c{c['id']}/" + ",".join(map(str, cats)))
        else:
            tot = [k["id"] for k in c["categorias"] if TOTAL.match(k["nome"].strip())]
            partes.append(f"/c{c['id']}/{tot[0] if tot else 'allxt'}")
    cls = "".join(partes)
    if por_uf:
        dfs = []
        for uf in UFS:
            dfs.append(sidra(f"/t/{t}/n{nivel}/in n3 {uf}/v/{v}/p/{periodo}{cls}".replace(" ", "%20")))
        df = pd.concat(dfs, ignore_index=True)
    else:
        df = sidra(f"/t/{t}/n{nivel}/all/v/{v}/p/{periodo}{cls}".replace(" ", "%20"))
    return df, f"{SIDRA}/t/{t}/n{nivel}/all/v/{v}/p/{periodo}{cls}"


def compacta(df, chaves):
    """Fica só com código, categorias pedidas e valor (inteiro; '-'/'X'/'...' viram vazio)."""
    cod = [c for c in df.columns if c.endswith("(Código)") and re.search(r"Munic|Unidade da Federa|Brasil", c)][0]
    out = pd.DataFrame({"cod": df[cod]})
    for k in chaves:
        col = [c for c in df.columns if k.lower() in c.lower() and not c.endswith("(Código)") and c != "Unidade de Medida"][0]
        out[k] = df[col]
    out["valor"] = pd.to_numeric(df["Valor"], errors="coerce")
    return out


def salva(nome, df, url, res, chaves=()):
    df = compacta(df, chaves)
    df.to_csv(OUT / f"{nome}.csv", index=False)
    res[nome] = {"linhas": len(df), "url": url, "soma": float(df["valor"].sum())}
    log(nome, len(df), df.head(4).to_string())


def tenta(res, nome, fn):
    try:
        fn()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        res[nome] = {"erro": repr(e)[:400]}


# ------------------------------------------------------------------------------------------------ migração
def migracao():
    res = {}
    # 2022: imigrantes de data fixa (não moravam no município 5 anos antes), total por município, UF e Brasil
    for n in ("6", "3", "1"):
        tenta(res, f"mig22_imig_n{n}", lambda n=n: salva(f"mig22_imig_n{n}", *consulta(10160, n), res))
    # 2022: imigrantes interestaduais por UF de residência 5 anos antes (matriz origem × destino entre UFs)
    tenta(res, "mig22_uf_od", lambda: salva("mig22_uf_od", *consulta(10159, "3", abrir=("Lugar de residência",)), res, ("Lugar de residência",)))
    # 2022: a mesma abertura por município de destino (para as principais origens de cada município)
    tenta(res, "mig22_mun_origem", lambda: salva("mig22_mun_origem", *consulta(10159, "6", abrir=("Lugar de residência",), por_uf=True), res,
                                                ("Lugar de residência",)))
    # 2010 (comparação): mesmas perguntas com data fixa 31/07/2005
    for n in ("6", "3", "1"):
        tenta(res, f"mig10_imig_n{n}", lambda n=n: salva(f"mig10_imig_n{n}", *consulta(3207, n), res))
    tenta(res, "mig10_uf_od", lambda: salva("mig10_uf_od", *consulta(3206, "3", abrir=("Lugar de residência",)), res, ("Lugar de residência",)))
    return res


# ------------------------------------------------------------------------------------------------ idade
GRUPO5 = re.compile(r"^(\d+) a (\d+) anos$|^(\d+) anos ou mais$")


def g5(nome):
    m = GRUPO5.match(nome.strip())
    if not m:
        return False
    if m.group(3):
        return int(m.group(3)) == 100  # só o grupo aberto final (evita somar "80 anos ou mais" junto com 80–84, 85–89…)
    a, b = int(m.group(1)), int(m.group(2))
    return b - a == 4 and a % 5 == 0


def idade():
    res = {}
    # Censo 2022 (universo): população por sexo e grupo quinquenal de idade, por município
    tenta(res, "idade22_n6", lambda: salva("idade22_n6", *consulta(10089, "6", abrir=("Sexo", "Grupo de idade"), var=93,
                                                                   filtro={"Sexo": lambda x: x != "Total", "Grupo de idade": g5}, por_uf=True),
                                          res, ("Sexo", "idade")))
    # Censo 2010 (universo, Sinopse): idem
    tenta(res, "idade10_n6", lambda: salva("idade10_n6", *consulta(3107, "6", abrir=("Sexo", "Grupo", "Idade"),
                                                                   filtro={"Sexo": lambda x: x != "Total", "Grupo": g5, "Idade": g5}, por_uf=True),
                                          res, ("Sexo", "idade")))
    # População estimada (IBGE, estimativas anuais para o TCU): últimos períodos disponíveis
    def est():
        m = meta(6579)
        log("6579 períodos:", m.get("periodicidade"))
        df, url = consulta(6579, "6", periodo="last 3")
        out = compacta(df, ())
        out["ano"] = df["Ano"].values
        out.to_csv(OUT / "pop_estimada_n6.csv", index=False)
        res["pop_estimada_n6"] = {"linhas": len(out), "url": url, "anos": sorted(out["ano"].unique().tolist())}
    tenta(res, "pop_estimada_n6", est)
    return res


# ------------------------------------------------------------------------------------------------ INSS
PREV = "https://www.gov.br/previdencia/pt-br/assuntos/previdencia-social/arquivos/"


def inss():
    res = {}
    for f in ["ben_municipios_especie_2026.xlsx", "ben_municipios_clientela_2026.xlsx", "ben_municipios_especie_2025.xlsx", "ben_municipios_clientela_2025.xlsx"]:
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
