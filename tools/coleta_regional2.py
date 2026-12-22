"""Coleta para economia regional (roda no GitHub Actions): RAIS (PDET/MTE), vínculos ativos em 31/12 por município × divisão CNAE 2.0.

    python tools/coleta_regional2.py <saida> [probe] [2025:SP] [2025:SUL,NORDESTE] [2015:SP,MG] [2015:*] ...

Cada alvo é "<ano>:<filtro>" — o filtro escolhe os arquivos RAIS_VINC_PUB_* do ano (pela parte do nome, ex. SP, SUL,
MG_ES_RJ; nos anos antigos a sigla da UF, ex. AC2015.7z) ou "*" para todos. Assim a coleta pode ser dividida em várias
execuções paralelas do Actions. Os arquivos do FTP do PDET (ftp://ftp.mtps.gov.br/pdet/microdados/RAIS/<ano>/) são
baixados, descompactados em fluxo com 7z e reduzidos aqui mesmo, lendo só três colunas (município, CNAE 2.0 classe,
vínculo ativo 31/12). Saída: rais_<ano>_<tag>.csv (municipio, divisao, vinculos) + coleta.json com status, URL,
data dos arquivos, linhas lidas e totais de vínculos ativos (para conferir com o total oficial divulgado pelo MTE).
"""
from __future__ import annotations

import ftplib
import json
import re
import subprocess
import sys
import time
import traceback
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["probe"]
TMP = Path("/tmp/rais"); TMP.mkdir(exist_ok=True)
HOST = "ftp.mtps.gov.br"
BASE = "/pdet/microdados/RAIS"
REPORT: dict = {}


def save():
    json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1)


def norm(s: str) -> str:
    s = str(s)
    try:  # cabeçalho UTF-8 lido como latin-1
        s = s.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError):
        pass
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower().strip()
    return re.sub(r"\s+", " ", s)


def conn():
    for i in range(12):
        try:
            c = ftplib.FTP(HOST, timeout=900, encoding="latin-1"); c.login(); return c
        except Exception as e:  # noqa: BLE001
            print("FTP conexão falhou", i, e, flush=True); time.sleep(30 * (i + 1))
    raise RuntimeError("FTP inacessível")


def listdir(path):
    f = conn(); f.cwd(path)
    out: list = []
    try:
        f.retrlines("LIST", out.append)
    finally:
        f.quit()
    return out


def download(path, name):
    """Baixa com retomada (FTP REST): o servidor do PDET derruba conexões longas no meio dos arquivos grandes."""
    dst = TMP / name
    if dst.exists():
        dst.unlink()
    size = None
    for i in range(60):
        try:
            f = conn(); f.cwd(path)
            size = size or f.size(name)
            have = dst.stat().st_size if dst.exists() else 0
            if size and have >= size:
                f.quit()
                break
            with open(dst, "ab") as fh:
                f.retrbinary(f"RETR {name}", fh.write, blocksize=1 << 20, rest=have or None)
            f.quit()
        except Exception as e:  # noqa: BLE001
            have = dst.stat().st_size if dst.exists() else 0
            print("download interrompido", name, i, e, f"{have}/{size}", flush=True); time.sleep(10)
        if size and dst.exists() and dst.stat().st_size >= size:
            break
    if not (size and dst.exists() and dst.stat().st_size == size):
        raise RuntimeError(f"não baixou {name}")
    return dst


def pick(cols):
    """Acha as três colunas pelo nome normalizado. 2015: "Município", "CNAE 2.0 Classe", "Vínculo Ativo 31/12";
    2025: "Município - Código", "CNAE 2.0 Classe - Código", "Ind Vínculo Ativo 31/12 - Código" (entre aspas)."""
    def base(c):
        n = norm(c).strip('"').strip()
        return re.sub(r"\s*-\s*codigo$", "", n)
    nc = {c: base(c) for c in cols}
    mun = next((c for c, n in nc.items() if n == "municipio"), None)
    cnae = next((c for c, n in nc.items() if n == "cnae 2.0 classe"), None)
    ativo = next((c for c, n in nc.items() if "vinculo ativo 31/12" in n), None)
    return mun, cnae, ativo


def pick_abandonado(cols):
    """RAIS 2022+ (eSocial): "Ind Vínculo Abandonado". O estoque oficial do MTE exclui os vínculos abandonados
    (conferido: Norte 2025 sem abandonados = 3.869.191, exatamente a soma das 7 UFs no Sumário Executivo)."""
    return next((c for c in cols if "vinculo abandonado" in norm(c).strip('"')), None)


def reduce_file(arc: Path, agg: dict, st: dict):
    head = subprocess.run(f"7z e -so '{arc}' 2>/dev/null | head -c 20000", shell=True, capture_output=True).stdout
    first = head.split(b"\n")[0].decode("latin-1").rstrip("\r")
    sep = ";" if first.count(";") >= first.count(",") else ","
    cols = [c.strip().strip('"') for c in first.split(sep)]
    mun, cnae, ativo = pick(cols)
    aband = pick_abandonado(cols)
    print("  colunas:", cols, "\n  →", mun, "|", cnae, "|", ativo, "|", aband, "| sep", sep, flush=True)
    st.setdefault("colunas_usadas", {})[arc.name] = [mun, cnae, ativo, aband]
    if not (mun and cnae and ativo):
        raise RuntimeError(f"colunas não encontradas em {arc.name}: {cols}")
    p = subprocess.Popen(["7z", "e", "-so", str(arc)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    it = pd.read_csv(p.stdout, sep=sep, encoding="latin-1", dtype=str, usecols=[mun, cnae, ativo] + ([aband] if aband else []),
                     chunksize=2_000_000, on_bad_lines="warn")
    for ch in it:
        a = ch[ativo].str.strip().str.lstrip("0") == "1"
        st["linhas"] = st.get("linhas", 0) + len(ch)
        st["ativos_brutos"] = st.get("ativos_brutos", 0) + int(a.sum())
        if aband:
            ab = a & (ch[aband].str.strip().str.lstrip("0") == "1")
            st["ativos_abandonados_excluidos"] = st.get("ativos_abandonados_excluidos", 0) + int(ab.sum())
            a = a & ~ab
        st["ativos"] = st.get("ativos", 0) + int(a.sum())
        m = ch.loc[a, mun].str.strip().str[:6]
        c = ch.loc[a, cnae].str.strip()
        ok = c.str.fullmatch(r"\d{4,5}").fillna(False).astype(bool)
        d = c.str.zfill(5).str[:2].where(ok, "ig")
        for (mm, dd), n in pd.DataFrame({"m": m, "d": d}).value_counts().items():
            agg[(mm, dd)] += int(n)
    p.wait()


def rais(ano: int, filtro: str):
    path = f"{BASE}/{ano}"
    ls = listdir(path)
    info = {}
    for l in ls:
        p = l.split(None, 3)
        if len(p) == 4 and p[2].isdigit():
            info[p[3]] = {"bytes": int(p[2]), "data": f"{p[0]} {p[1]}"}
    names = list(info)
    vinc = [n for n in names if "VINC" in n.upper() and n.lower().endswith((".7z", ".zip"))]
    if vinc:
        tags = {n: re.sub(r"(?i)^RAIS_VINC_PUB_?|\.(7z|zip)$", "", n) for n in vinc}
    else:  # anos antigos: um arquivo por UF (ex.: AC2015.7z); ESTB = estabelecimentos
        vinc = [n for n in names if re.fullmatch(rf"[A-Z]{{2}}{ano}\.(7z|zip)", n, re.I)]
        tags = {n: n[:2].upper() for n in vinc}
    want = None if filtro == "*" else set(filtro.upper().split(","))
    sel = [n for n in vinc if want is None or tags[n].upper() in want]
    tag = "todos" if want is None else "_".join(sorted(want))
    key = f"rais{ano}_{tag}"
    print(ano, filtro, "→", sel, flush=True)
    st: dict = {"status": "andamento", "url": f"ftp://{HOST}{path}/", "arquivos": {n: info[n] for n in sel}, "por_arquivo": {}}
    REPORT[key] = st
    if not sel:
        raise RuntimeError(f"nenhum arquivo para {filtro}: {vinc}")
    agg: dict = defaultdict(int)
    for n in sel:
        t0 = time.time()
        arc = download(path, n)
        t1 = time.time()
        before = st.get("ativos", 0)
        reduce_file(arc, agg, st)
        arc.unlink()
        st["por_arquivo"][n] = {"ativos": st["ativos"] - before, "seg_download": round(t1 - t0), "seg_reducao": round(time.time() - t1)}
        print(" ", n, st["por_arquivo"][n], flush=True)
        save()
    df = pd.DataFrame([(m, d, v) for (m, d), v in agg.items()], columns=["municipio", "divisao", "vinculos"])
    df.sort_values(["municipio", "divisao"]).to_csv(OUT / f"rais_{ano}_{tag}.csv", index=False)
    df["uf"] = df.municipio.str[:2]
    st["ativos_por_uf"] = {k: int(v) for k, v in df.groupby("uf").vinculos.sum().items()}
    st["municipios"] = int(df.municipio.nunique())
    st["status"] = "ok"
    print(key, "ativos", st["ativos"], "municípios", st["municipios"], flush=True)


def diag(ano: int, filtro: str):
    """Diagnóstico: entre os vínculos ativos em 31/12, conta por UF × colunas que podem explicar diferenças com o total
    oficial (vínculo abandonado, trabalho intermitente, tipo de vínculo, categoria do trabalhador)."""
    path = f"{BASE}/{ano}"
    names = [l.split(None, 3)[3] for l in listdir(path) if len(l.split(None, 3)) == 4]
    sel = [n for n in names if "VINC" in n.upper() and re.sub(r"(?i)^RAIS_VINC_PUB_?|\.(7z|zip)$", "", n).upper() in filtro.upper().split(",")]
    out = REPORT.setdefault(f"diag{ano}_{filtro}", {"arquivos": sel})
    for n in sel:
        arc = download(path, n)
        head = subprocess.run(f"7z e -so '{arc}' 2>/dev/null | head -c 20000", shell=True, capture_output=True).stdout
        first = head.split(b"\n")[0].decode("latin-1").rstrip("\r")
        sep = ";" if first.count(";") >= first.count(",") else ","
        cols = [c.strip().strip('"') for c in first.split(sep)]
        mun, cnae, ativo = pick(cols)
        extra = [c for c in cols if any(k in norm(c) for k in ("abandonado", "intermitente", "tipo vinculo", "categoria trabalhador", "parcial"))]
        print("diag colunas", extra, flush=True)
        p = subprocess.Popen(["7z", "e", "-so", str(arc)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
        acc: dict = defaultdict(int)
        for ch in pd.read_csv(p.stdout, sep=sep, encoding="latin-1", dtype=str, usecols=[mun, ativo] + extra, chunksize=2_000_000):
            ch = ch[ch[ativo].str.strip().str.lstrip("0") == "1"]
            uf = ch[mun].str[:2]
            for c in extra:
                for (u, v), k in pd.DataFrame({"u": uf, "v": ch[c].str.strip()}).value_counts().items():
                    acc[f"{c}|{u}|{v}"] += int(k)
        p.wait(); arc.unlink()
        out[n] = dict(sorted(acc.items()))
        save()


for alvo in ALVOS:
    try:
        if alvo == "probe":
            for p in [BASE, f"{BASE}/2025", f"{BASE}/2015"]:
                REPORT.setdefault("probe", {})[p] = listdir(p)
        elif alvo.startswith("diag"):
            ano, filtro = alvo[4:].split(":", 1)
            diag(int(ano), filtro)
        else:
            ano, filtro = alvo.split(":", 1)
            rais(int(ano), filtro)
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT.setdefault(alvo, {})
        if isinstance(REPORT[alvo], dict):
            REPORT[alvo].update({"status": "erro", "erro": repr(e)})
        for v in REPORT.values():
            if isinstance(v, dict) and v.get("status") == "andamento":
                v.update({"status": "erro", "erro": repr(e)})
    save()
