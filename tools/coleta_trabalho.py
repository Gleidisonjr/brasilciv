"""Coleta do mercado de trabalho (roda no GitHub Actions; a rede local não alcança sites do governo).

    python tools/coleta_trabalho.py <saida> probe              # lista FTP da RAIS e procura tabelas no SIDRA
    python tools/coleta_trabalho.py <saida> rais <PARTE>       # um arquivo regional da RAIS (NORTE, NORDESTE, SP, SUL, ...)
    python tools/coleta_trabalho.py <saida> sidra              # Censo 2022 (ocupação/previdência) e PNAD Contínua (informalidade)

RAIS: microdados de vínculos (ftp.mtps.gov.br/pdet/microdados/RAIS/<ano>/RAIS_VINC_PUB_*.7z), lidos em fluxo (7z -so) e
reduzidos aqui mesmo a duas tabelas de células, sem nenhum dado individual:
  rais_desc_<PARTE>.csv.gz : município × sexo × cor/raça × escolaridade → vínculos ativos em 31/12, vínculos com remuneração
                             de dezembro > 0 e soma da remuneração de dezembro (R$ nominais).
  rais_oax_<PARTE>.csv.gz  : (UF e municípios grandes) × sexo × cor/raça × setor IBGE × escolaridade × faixa etária →
                             n, Σ ln(salário-hora), Σ ln(salário-hora)², na amostra da decomposição Oaxaca-Blinder.
Com essas células, a regressão de ln(salário-hora) em dummies de setor, escolaridade e idade é exata (X'X e X'y saem
das contagens), e a decomposição é feita localmente em pipeline_br/trabalho_br.py.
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
import unicodedata
from pathlib import Path

import numpy as np
import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVO = sys.argv[2] if len(sys.argv) > 2 else "probe"
ARGS = sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
TMP = Path("/tmp/trab"); TMP.mkdir(exist_ok=True)
FTPH = "ftp.mtps.gov.br"
RAISDIR = "/pdet/microdados/RAIS"


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower() if c.isalnum())


def conn():
    for i in range(8):
        try:
            c = ftplib.FTP(FTPH, timeout=600, encoding="latin-1"); c.login(); return c
        except Exception as e:  # noqa: BLE001
            print("FTP conexão falhou", i, e, flush=True); time.sleep(20 * (i + 1))
    raise RuntimeError("FTP inacessível")


def ftp_list(f, path):
    f.cwd(path)
    out = []
    try:
        for name, facts in f.mlsd():
            out.append((name, facts.get("type"), int(facts.get("size", 0) or 0)))
    except Exception:  # noqa: BLE001
        for name in f.nlst():
            try:
                sz = f.size(name) or 0
            except Exception:  # noqa: BLE001
                sz = -1
            out.append((name, "?", sz))
    return out


def ano_rais(f):
    anos = sorted(int(n) for n, *_ in ftp_list(f, RAISDIR) if re.fullmatch(r"\d{4}", n))
    for a in reversed(anos):
        if any("VINC" in n.upper() for n, *_ in ftp_list(f, f"{RAISDIR}/{a}")):
            return a
    raise RuntimeError(f"nenhum ano com vínculos: {anos}")


# ------------------------------------------------------------------ sondagem
def probe():
    rep = {}
    try:
        f = conn()
        anos = [n for n, *_ in ftp_list(f, RAISDIR)]
        print("RAIS anos:", anos, flush=True)
        for a in [x for x in anos if x in ("2024", "2025", "2026")]:
            ls = ftp_list(f, f"{RAISDIR}/{a}")
            print(a, ls, flush=True)
            rep[a] = ls
        f.quit()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(); rep["ftp_erro"] = repr(e)
    try:
        cat = requests.get("https://servicodados.ibge.gov.br/api/v3/agregados", headers=UA, timeout=300).json()
        KEYS = ("ocupad", "previd", "posicao na ocupacao", "informal", "carteira", "contribu")
        hits = []
        for p in cat:
            pn = p.get("nome", "")
            for a in p.get("agregados", []):
                an = norm(a["nome"])
                if any(norm(k) in an for k in KEYS) and ("censo" in norm(pn) or "pnad" in norm(pn) or "continua" in norm(pn)):
                    hits.append((p.get("id"), pn, a["id"], a["nome"]))
        for h in hits:
            print("SIDRA", h, flush=True)
        rep["sidra"] = hits
    except Exception as e:  # noqa: BLE001
        traceback.print_exc(); rep["sidra_erro"] = repr(e)
    (OUT / "probe.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
    return "probe", 0, ""


# ------------------------------------------------------------------ RAIS
# nomes normalizados possíveis de cada coluna (o leiaute muda de um ano para outro)
CAND = {
    "mun": ["municipio", "municipiotrab", "codmunicipio"],
    "ativo": ["vinculoativo3112", "indvinculoativo3112", "vinculoativo"],
    "rem": ["vlremundezembronom", "vlremundezembro", "vlremundez"],
    "sexo": ["sexotrabalhador", "sexo"],
    "raca": ["racacor", "raca"],
    "esc": ["escolaridadeapos2005", "escolaridade", "grauinstrucao20051985"],
    "idade": ["idade"],
    "horas": ["qtdhoracontr", "qtdhorascontr", "horascontr"],
    "setor": ["ibgesubsetor", "subsetoribge"],
    "madm": ["mesadmissao"],
}
ESC_G = {1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 3, 8: 3, 9: 4, 10: 5, 11: 5}  # fund. incompl., fund., médio, superior, pós
RACA_G = {2: 1, 4: 2, 8: 2, 1: 3, 6: 3}  # 1 branca, 2 negra (preta+parda), 3 outras (indígena, amarela); 0 não informada
AGE_BINS = [14, 18, 25, 30, 40, 50, 65, 200]
HORA_MES = 30 / 7  # semanas por mês (horas contratuais são semanais)


def to_num(s):
    return pd.to_numeric(s.astype(str).str.replace(".", "", regex=False).str.replace(",", ".", regex=False).str.strip(),
                         errors="coerce")


def rais(parte):
    f = conn()
    ano = ano_rais(f)
    ls = ftp_list(f, f"{RAISDIR}/{ano}")
    print("arquivos:", ls, flush=True)
    alvo = [(n, s) for n, t, s in ls if "VINC" in n.upper() and norm(parte) in norm(n)]
    if parte.upper() == "SP":  # não confundir SP com "MG_ES_RJ" etc.
        alvo = [(n, s) for n, s in alvo if re.search(r"_SP\b|_SP\.", n.upper())]
    if not alvo:
        raise RuntimeError(f"nenhum arquivo com {parte}: {[x[0] for x in ls]}")
    desc_acc, oax_acc, tot = [], [], {"linhas": 0, "ativos": 0, "rem_pos": 0, "soma_rem": 0.0, "amostra_oax": 0}
    for name, size in alvo:
        dest = TMP / name
        for i in range(6):
            try:
                f.cwd(f"{RAISDIR}/{ano}")
                t0 = time.time()
                with open(dest, "wb") as fh:
                    f.retrbinary("RETR " + name, fh.write, blocksize=1 << 20)
                print(f"baixou {name} {dest.stat().st_size / 1e6:.0f} MB em {time.time() - t0:.0f}s", flush=True)
                if size > 0 and dest.stat().st_size != size:
                    raise RuntimeError(f"tamanho {dest.stat().st_size} ≠ {size}")
                break
            except Exception as e:  # noqa: BLE001
                print("RETR falhou", name, i, e, flush=True); time.sleep(30 * (i + 1))
                try: f.quit()
                except Exception: pass  # noqa: E701
                f = conn()
        else:
            raise RuntimeError(f"não baixou {name}")
        lst = subprocess.run(["7z", "l", "-slt", str(dest)], capture_output=True, text=True).stdout
        membros = [l[7:] for l in lst.splitlines() if l.startswith("Path = ")][1:]
        print("membros:", membros, flush=True)
        for mem in membros:
            p = subprocess.Popen(["7z", "e", "-so", str(dest), mem], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            head = p.stdout.readline()
            enc = "utf-8" if b"\xc3" in head else "latin-1"
            cols = head.decode(enc).rstrip("\r\n").split(";")
            print("colunas:", cols, flush=True)
            nc = {norm(c): c for c in cols}
            pick = {}
            for k, cands in CAND.items():
                c = next((nc[x] for x in cands if x in nc), None)
                if c is None and k not in ("madm", "setor"):
                    raise RuntimeError(f"coluna {k} ausente: {cols}")
                pick[k] = c
            print("usando:", pick, flush=True)
            usar = [c for c in pick.values() if c]
            rd = pd.read_csv(p.stdout, sep=";", encoding=enc, names=cols, header=None, usecols=usar, dtype=str,
                             chunksize=2_000_000, on_bad_lines="warn")
            for ch in rd:
                d = pd.DataFrame({k: ch[c] for k, c in pick.items() if c})
                tot["linhas"] += len(d)
                mun = pd.to_numeric(d["mun"].str.strip().str[:6], errors="coerce")
                ativo = pd.to_numeric(d["ativo"], errors="coerce").fillna(0).astype(int) == 1
                rem = to_num(d["rem"]).fillna(0.0)
                sexo = pd.to_numeric(d["sexo"], errors="coerce").fillna(0).astype(int)
                sexo = sexo.where(sexo.isin([1, 2]), 0)
                raca = pd.to_numeric(d["raca"], errors="coerce").fillna(-1).astype(int).map(RACA_G).fillna(0).astype(int)
                esc = pd.to_numeric(d["esc"], errors="coerce").fillna(0).astype(int).map(ESC_G).fillna(0).astype(int)
                idade = pd.to_numeric(d["idade"], errors="coerce")
                horas = to_num(d["horas"])
                setor = pd.to_numeric(d["setor"], errors="coerce").fillna(0).astype(int) if "setor" in d else pd.Series(0, index=d.index)
                madm = pd.to_numeric(d["madm"], errors="coerce").fillna(0).astype(int) if "madm" in d else pd.Series(0, index=d.index)
                m = ativo & mun.notna()
                g = pd.DataFrame({"mun": mun[m].astype(int), "sexo": sexo[m], "raca": raca[m], "esc": esc[m],
                                  "pos": (rem[m] > 0).astype(int), "rem": rem[m].where(rem[m] > 0, 0.0)})
                tot["ativos"] += int(m.sum()); tot["rem_pos"] += int(g.pos.sum()); tot["soma_rem"] += float(g.rem.sum())
                desc_acc.append(g.groupby(["mun", "sexo", "raca", "esc"]).agg(n=("pos", "size"), n_rem=("pos", "sum"),
                                                                              soma_rem=("rem", "sum")).reset_index())
                # amostra da decomposição: ativo, remuneração > 0, 14–80 anos, horas 1–44*, não admitido em dezembro,
                # sexo e escolaridade conhecidos, salário-hora entre R$ 1 e R$ 1.000
                wh = rem / (horas * HORA_MES)
                o = (m & (rem > 0) & horas.between(1, 60) & idade.between(14, 80) & (madm != 12) & (sexo > 0) & (esc > 0)
                     & wh.between(1, 1000) & (setor > 0))
                lw = np.log(wh[o])
                age = pd.cut(idade[o], AGE_BINS, right=False, labels=False).astype(int) + 1
                ob = pd.DataFrame({"mun": mun[o].astype(int), "sexo": sexo[o], "raca": raca[o], "setor": setor[o], "esc": esc[o],
                                   "idade": age, "lw": lw, "lw2": lw * lw})
                tot["amostra_oax"] += len(ob)
                oax_acc.append(ob.groupby(["mun", "sexo", "raca", "setor", "esc", "idade"]).agg(
                    n=("lw", "size"), s=("lw", "sum"), s2=("lw2", "sum")).reset_index())
                if len(oax_acc) > 6:
                    oax_acc = [pd.concat(oax_acc).groupby(["mun", "sexo", "raca", "setor", "esc", "idade"], as_index=False).sum()]
                    desc_acc = [pd.concat(desc_acc).groupby(["mun", "sexo", "raca", "esc"], as_index=False).sum()]
                print(f"  {tot['linhas']:,} linhas, {tot['ativos']:,} ativos, amostra {tot['amostra_oax']:,}", flush=True)
            p.wait()
        dest.unlink()
    try: f.quit()
    except Exception: pass  # noqa: E701
    desc = pd.concat(desc_acc).groupby(["mun", "sexo", "raca", "esc"], as_index=False).sum()
    desc["soma_rem"] = desc.soma_rem.round(2)
    oax = pd.concat(oax_acc).groupby(["mun", "sexo", "raca", "setor", "esc", "idade"], as_index=False).sum()
    # células da decomposição: por UF (todos os vínculos) e por município com ≥ 20 mil vínculos na amostra
    oax["uf"] = oax.mun // 10000
    nm = oax.groupby("mun").n.sum()
    grandes = set(nm[nm >= 20000].index)
    keys = ["sexo", "raca", "setor", "esc", "idade"]
    uf = oax.groupby(["uf"] + keys, as_index=False)[["n", "s", "s2"]].sum().rename(columns={"uf": "geo"})
    mg = oax[oax.mun.isin(grandes)].drop(columns="uf").rename(columns={"mun": "geo"})
    cel = pd.concat([uf, mg])
    cel["s"] = cel.s.round(4); cel["s2"] = cel.s2.round(4)
    tag = norm(parte).upper()
    desc.to_csv(OUT / f"rais_desc_{tag}.csv.gz", index=False)
    cel.to_csv(OUT / f"rais_oax_{tag}.csv.gz", index=False)
    tot["ano"] = ano; tot["arquivos"] = [n for n, _ in alvo]; tot["municipios_grandes"] = len(grandes)
    (OUT / f"rais_tot_{tag}.json").write_text(json.dumps(tot, indent=1))
    print(tot, flush=True)
    return f"ftp://{FTPH}{RAISDIR}/{ano}/" + ",".join(n for n, _ in alvo), int(desc.mun.nunique()), f"RAIS {ano}"


# ------------------------------------------------------------------ SIDRA
SIDRA = "https://apisidra.ibge.gov.br/values"


def sidra_get(path, tries=5):
    last = None
    for i in range(tries):
        try:
            r = requests.get(f"{SIDRA}/{path}", headers=UA, timeout=600)
            if r.status_code == 200 and r.text.strip().startswith("["):
                return r.json()
            last = f"HTTP {r.status_code} {r.text[:300]}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        print("sidra falhou", path, last, flush=True); time.sleep(10 * (i + 1))
    raise RuntimeError(f"{path}: {last}")


def meta(t):
    return requests.get(f"https://servicodados.ibge.gov.br/api/v3/agregados/{t}/metadados", headers=UA, timeout=120).json()


def sidra(*tabs):
    """Baixa tabelas inteiras do SIDRA (todas as variáveis e categorias, último período) e grava CSV longo.
    tabs: '<tabela>:<nível>' (n6 município, n3 UF, n1 Brasil); período 'last 8' para séries trimestrais."""
    feitos = 0
    for spec in tabs:
        t, nivel, *per = spec.split(":")
        per = per[0] if per else "last"
        try:
            md = meta(t)
            print(t, md.get("nome"), "| períodos", md.get("periodicidade"), flush=True)
            for v in md.get("variaveis", []):
                print("  v", v["id"], v["nome"], v.get("unidade"), flush=True)
            cl = ""
            for c in md.get("classificacoes", []):
                print("  c", c["id"], c["nome"], [(x["id"], x["nome"]) for x in c["categorias"]][:40], flush=True)
                cl += f"/c{c['id']}/all"
            rows = sidra_get(f"t/{t}/{nivel}/all/v/all/p/{per.replace(' ', '%20')}{cl}/f/a")
            df = pd.DataFrame(rows[1:]).rename(columns=rows[0])
            df.to_csv(OUT / f"sidra_{t}_{nivel}.csv.gz", index=False)
            print(f"  {t}/{nivel}: {len(df)} linhas; colunas {list(df.columns)}", flush=True)
            feitos += 1
        except Exception as e:  # noqa: BLE001
            traceback.print_exc(); print("FALHOU", spec, e, flush=True)
    if not feitos:
        raise RuntimeError("nenhuma tabela")
    return SIDRA, feitos, "SIDRA"


t0 = time.time()
try:
    url, n, ed = globals()[ALVO](*ARGS)
    rep = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
except Exception as e:  # noqa: BLE001
    traceback.print_exc()
    rep = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
print(ALVO, ARGS, rep, flush=True)
suf = "_" + norm("_".join(ARGS))[:40] if ARGS and ALVO != "sidra" else ""
(OUT / f"coleta_{ALVO}{suf}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
