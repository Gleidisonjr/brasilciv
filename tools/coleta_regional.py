"""Coleta de economia regional (roda no GitHub Actions): RAIS (PDET/MTE) vínculos ativos em 31/12 por município × CNAE.

    python tools/coleta_regional.py <saida> [probe] [rais2025] [rais2015]

Lê os microdados RAIS_VINC_PUB do FTP do PDET (ftp.mtps.gov.br/pdet/microdados/RAIS/<ano>/), descompacta em fluxo
com 7z e agrega no próprio Actions para um CSV compacto: municipio (6 díg.), divisao CNAE 2.0 (2 díg.), vinculos ativos.
Grava também os totais por UF e <saida>/coleta.json (status, url, edição, totais de validação).
"""
from __future__ import annotations

import ftplib
import io
import json
import subprocess
import sys
import time
import traceback
from collections import defaultdict
from pathlib import Path

import pandas as pd

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["rais2025", "rais2015"]
TMP = Path("/tmp/rais"); TMP.mkdir(exist_ok=True)
HOST = "ftp.mtps.gov.br"
REPORT: dict = {}


def conn():
    for i in range(8):
        try:
            c = ftplib.FTP(HOST, timeout=600, encoding="latin-1"); c.login(); return c
        except Exception as e:  # noqa: BLE001
            print("FTP conexão falhou", i, e, flush=True); time.sleep(20 * (i + 1))
    raise RuntimeError("FTP inacessível")


def listdir(path):
    f = conn(); f.cwd(path)
    out = []
    try:
        f.retrlines("LIST", out.append)
    finally:
        f.quit()
    return out


def probe():
    for p in ["/pdet/microdados/RAIS", "/pdet/microdados/RAIS/2025", "/pdet/microdados/RAIS/2024", "/pdet/microdados/RAIS/2015"]:
        try:
            ls = listdir(p)
            print(p, *ls, sep="\n  ", flush=True)
            REPORT.setdefault("probe", {})[p] = ls
        except Exception as e:  # noqa: BLE001
            print(p, "ERRO", e, flush=True)
            REPORT.setdefault("probe", {})[p] = str(e)


def download(path, name):
    dst = TMP / name
    for i in range(6):
        try:
            f = conn(); f.cwd(path)
            size = f.size(name)
            with open(dst, "wb") as fh:
                f.retrbinary(f"RETR {name}", fh.write, blocksize=1 << 20)
            f.quit()
            if size and dst.stat().st_size != size:
                raise RuntimeError(f"tamanho {dst.stat().st_size} != {size}")
            return dst
        except Exception as e:  # noqa: BLE001
            print("download falhou", name, i, e, flush=True); time.sleep(30 * (i + 1))
    raise RuntimeError(f"não baixou {name}")


def find(cols, *keys):
    for k in keys:
        for c in cols:
            if k in c.lower().replace("ú", "u").replace("í", "i").replace("ã", "a").replace("ç", "c").replace("ê", "e"):
                return c
    return None


def reduce_file(arc: Path, agg: dict, stats: dict):
    """Descompacta o .7z/.zip em fluxo e agrega vínculos ativos por município × divisão CNAE 2.0."""
    p = subprocess.Popen(["7z", "e", "-so", str(arc)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    it = pd.read_csv(p.stdout, sep=";", encoding="latin-1", dtype=str, chunksize=1_000_000, low_memory=False)
    cols_logged = False
    for ch in it:
        cols = list(ch.columns)
        cm = find(cols, "municipio")
        cc = find(cols, "cnae 2.0 classe", "cnae 2.0 subclasse", "cnae 2.0")
        ca = find(cols, "vinculo ativo 31/12", "vinculo ativo")
        if not cols_logged:
            print("  colunas:", cols, "→", cm, cc, ca, flush=True)
            stats.setdefault("colunas", {})[arc.name] = [cm, cc, ca]
            cols_logged = True
        ativo = ch[ca].astype(str).str.strip() == "1"
        stats["linhas"] = stats.get("linhas", 0) + len(ch)
        stats["ativos"] = stats.get("ativos", 0) + int(ativo.sum())
        sub = ch.loc[ativo, [cm, cc]]
        mun = sub[cm].astype(str).str.strip().str[:6]
        div = sub[cc].astype(str).str.strip().str.zfill(5).str[:2]
        g = pd.DataFrame({"m": mun, "d": div}).value_counts()
        for (m, d), n in g.items():
            agg[(m, d)] += int(n)
    p.wait()


def rais(ano: int):
    path = f"/pdet/microdados/RAIS/{ano}"
    ls = listdir(path)
    names = [l.split()[-1] for l in ls]
    sizes = {l.split()[-1]: int(l.split()[4]) for l in ls if len(l.split()) > 4 and l.split()[4].isdigit()}
    vinc = [n for n in names if "VINC" in n.upper() and n.lower().endswith((".7z", ".zip"))]
    if not vinc:  # anos antigos: um arquivo por UF (ex.: AC2015.7z)
        vinc = [n for n in names if n.lower().endswith((".7z", ".zip")) and "ESTB" not in n.upper() and n[:2].isalpha() and n[2:6].isdigit()]
    print(ano, "arquivos de vínculos:", vinc, flush=True)
    agg: dict = defaultdict(int)
    stats: dict = {"arquivos": vinc, "tamanhos": {n: sizes.get(n) for n in vinc}}
    for n in vinc:
        t0 = time.time()
        arc = download(path, n)
        print(" baixado", n, arc.stat().st_size, f"{time.time()-t0:.0f}s", flush=True)
        reduce_file(arc, agg, stats)
        arc.unlink()
        print(" reduzido", n, stats.get("ativos"), f"{time.time()-t0:.0f}s", flush=True)
    df = pd.DataFrame([(m, d, n) for (m, d), n in agg.items()], columns=["municipio", "divisao", "vinculos"])
    df.sort_values(["municipio", "divisao"]).to_csv(OUT / f"rais_{ano}_mun_divisao.csv", index=False)
    stats["total_ativos"] = int(df.vinculos.sum())
    stats["municipios"] = int(df.municipio.nunique())
    stats["url"] = f"ftp://{HOST}{path}/"
    REPORT[f"rais{ano}"] = {"status": "ok", **stats}
    print(ano, "total ativos", stats["total_ativos"], "municípios", stats["municipios"], flush=True)


for alvo in ALVOS:
    try:
        if alvo == "probe":
            probe()
        elif alvo.startswith("rais"):
            rais(int(alvo[4:]))
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[alvo] = {"status": "erro", "erro": repr(e)}
    json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)
