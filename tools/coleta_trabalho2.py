"""Coleta do mercado de trabalho (roda no GitHub Actions; a rede local não alcança sites do governo).

    python tools/coleta_trabalho2.py <saida> rais <PARTE> [<PARTE> ...]   # arquivos regionais da RAIS (NORTE, NI, SP...)
    python tools/coleta_trabalho2.py <saida> sidra                         # Censo 2022 (previdência) e PNAD Contínua

Análise só DESCRITIVA. A RAIS (microdados de vínculos, ftp.mtps.gov.br/pdet/microdados/RAIS/<ano>/RAIS_VINC_PUB_*.7z)
é lida em fluxo (7z -so) e reduzida aqui mesmo, sem nenhum dado individual na saída:
  rais_mun_<P>.csv.gz   município × sexo × cor/raça × escolaridade → vínculos ativos em 31/12 (n), vínculos com
                        remuneração de dezembro > 0 (n_rem) e soma dessa remuneração (soma_rem, R$ nominais)
  rais_set_<P>.csv.gz   UF × sexo × cor/raça × subsetor IBGE × escolaridade → n, n_rem, soma_rem
  rais_med_<P>.csv.gz   medianas exatas da remuneração de dezembro (> 0) por município e por UF:
                        grupo ∈ {total, sexo_1, sexo_2, raca_1 (branca), raca_2 (negra)}
  rais_hist_<P>.csv.gz  histograma da remuneração de dezembro por UF × grupo (faixas de R$ 10 até R$ 30 mil, de R$ 1 mil
                        acima), para a mediana do Brasil
"""
from __future__ import annotations

import csv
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
ALVO = sys.argv[2] if len(sys.argv) > 2 else "sidra"
ARGS = sys.argv[3:]
UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta)"}
TMP = Path("/tmp/trab"); TMP.mkdir(exist_ok=True)
FTPH = "ftp.mtps.gov.br"
RAISDIR = "/pdet/microdados/RAIS"


def norm(s):
    s = re.sub(r"\s*-\s*c[oó]digo\s*$", "", str(s).strip().strip('"'), flags=re.I)
    return "".join(c for c in unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().lower() if c.isalnum())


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


# ------------------------------------------------------------------ RAIS
CAND = {
    "mun": ["municipio", "codmunicipio"],
    "ativo": ["indvinculoativo3112", "vinculoativo3112", "vinculoativo"],
    "rem": ["vlremdezembronom", "vlremundezembronom", "vlremdezembro"],
    "sexo": ["sexo", "sexotrabalhador"],
    "raca": ["racacor", "raca"],
    "esc": ["escolaridadeapos2005", "escolaridade"],
    "setor": ["ibgesubsetor", "subsetoribge"],
}
ESC_G = {1: 1, 2: 1, 3: 1, 4: 1, 5: 2, 6: 2, 7: 3, 8: 3, 9: 4, 10: 5, 11: 5}  # fund. incompl., fund./médio inc., médio, sup., pós
RACA_G = {2: 1, 4: 2, 8: 2, 1: 3, 6: 3}  # 1 branca; 2 negra (preta 4 + parda 8); 3 outras (indígena 1, amarela 6); 0 ign.
EDGES = np.concatenate([np.arange(0, 30000, 10.0), np.arange(30000, 1_000_001, 1000.0)])


def to_num(s):
    s = s.astype(str).str.strip()
    if s.str.contains(",", regex=False).any():
        s = s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)
    return pd.to_numeric(s, errors="coerce")


def baixa(f, ano, name, size):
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
            return dest, f
        except Exception as e:  # noqa: BLE001
            print("RETR falhou", name, i, e, flush=True); time.sleep(30 * (i + 1))
            try: f.quit()
            except Exception: pass  # noqa: E701
            f = conn()
    raise RuntimeError(f"não baixou {name}")


def rais(*partes):
    f = conn()
    ano = ano_rais(f)
    ls = ftp_list(f, f"{RAISDIR}/{ano}")
    print("ano", ano, "arquivos:", ls, flush=True)
    alvo = []
    for parte in partes:
        a = [(n, s) for n, t, s in ls if n.upper().startswith("RAIS_VINC_PUB_" + parte.upper() + ".")]
        if not a:
            raise RuntimeError(f"nenhum arquivo {parte}: {[x[0] for x in ls]}")
        alvo += a
    tot = {"ano": ano, "linhas": 0, "ativos": 0, "rem_pos": 0, "soma_rem": 0.0, "mun_nulo": 0, "arquivos": [n for n, _ in alvo]}
    mun_acc, set_acc, vals = [], [], []   # vals: arrays (mun, uf, sexo, raca, rem) dos vínculos com rem > 0
    for name, size in alvo:
        dest, f = baixa(f, ano, name, size)
        lst = subprocess.run(["7z", "l", "-slt", str(dest)], capture_output=True, text=True).stdout
        membros = [l[7:] for l in lst.splitlines() if l.startswith("Path = ")][1:]
        print("membros:", membros, flush=True)
        for mem in membros:
            p = subprocess.Popen(["7z", "e", "-so", str(dest), mem], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
            head = p.stdout.readline()
            enc = "utf-8" if b"\xc3" in head else "latin-1"
            htxt = head.decode(enc).rstrip("\r\n")
            sep = ";" if htxt.count(";") > htxt.count(",") else ","
            cols = next(csv.reader([htxt], delimiter=sep))
            print("sep", repr(sep), "colunas:", cols, flush=True)
            nc = {}
            for c in cols:
                nc.setdefault(norm(c), c)
            pick = {}
            for k, cands in CAND.items():
                c = next((nc[x] for x in cands if x in nc), None)
                if c is None:
                    raise RuntimeError(f"coluna {k} ausente: {list(nc)}")
                pick[k] = c
            print("usando:", pick, flush=True)
            rd = pd.read_csv(p.stdout, sep=sep, encoding=enc, names=cols, header=None, usecols=list(pick.values()),
                             dtype=str, chunksize=2_000_000, on_bad_lines="warn", quotechar='"')
            for ch in rd:
                d = {k: ch[c] for k, c in pick.items()}
                tot["linhas"] += len(ch)
                mun = pd.to_numeric(d["mun"].str.strip().str[:6], errors="coerce")
                ativo = pd.to_numeric(d["ativo"], errors="coerce").fillna(0).astype(int) == 1
                rem = to_num(d["rem"]).fillna(0.0)
                sexo = pd.to_numeric(d["sexo"], errors="coerce").fillna(0).astype(int)
                sexo = sexo.where(sexo.isin([1, 2]), 0)
                raca = pd.to_numeric(d["raca"], errors="coerce").fillna(-1).astype(int).map(RACA_G).fillna(0).astype(int)
                esc = pd.to_numeric(d["esc"], errors="coerce").fillna(0).astype(int).map(ESC_G).fillna(0).astype(int)
                setor = pd.to_numeric(d["setor"], errors="coerce").fillna(0).astype(int)
                tot["mun_nulo"] += int((ativo & mun.isna()).sum())
                m = ativo & mun.notna()
                pos = (rem > 0)
                g = pd.DataFrame({"mun": mun[m].astype(int), "sexo": sexo[m], "raca": raca[m], "esc": esc[m],
                                  "setor": setor[m], "pos": pos[m].astype(int), "rem": rem[m].where(pos[m], 0.0)})
                g["uf"] = g.mun // 10000
                tot["ativos"] += int(m.sum()); tot["rem_pos"] += int(g.pos.sum()); tot["soma_rem"] += float(g.rem.sum())
                agg = dict(n=("pos", "size"), n_rem=("pos", "sum"), soma_rem=("rem", "sum"))
                mun_acc.append(g.groupby(["mun", "sexo", "raca", "esc"]).agg(**agg).reset_index())
                set_acc.append(g.groupby(["uf", "sexo", "raca", "setor", "esc"]).agg(**agg).reset_index())
                q = g[g.pos == 1]
                vals.append((q.mun.to_numpy(np.int32), q.sexo.to_numpy(np.int8), q.raca.to_numpy(np.int8),
                             q.rem.to_numpy(np.float64)))
                if len(mun_acc) > 6:
                    mun_acc = [pd.concat(mun_acc).groupby(["mun", "sexo", "raca", "esc"], as_index=False).sum()]
                    set_acc = [pd.concat(set_acc).groupby(["uf", "sexo", "raca", "setor", "esc"], as_index=False).sum()]
                print(f"  {tot['linhas']:,} linhas, {tot['ativos']:,} ativos", flush=True)
            p.wait()
        dest.unlink()
    try: f.quit()
    except Exception: pass  # noqa: E701
    tag = "_".join(x.upper() for x in partes)
    mun = pd.concat(mun_acc).groupby(["mun", "sexo", "raca", "esc"], as_index=False).sum()
    mun["soma_rem"] = mun.soma_rem.round(2)
    mun.to_csv(OUT / f"rais_mun_{tag}.csv.gz", index=False)
    st = pd.concat(set_acc).groupby(["uf", "sexo", "raca", "setor", "esc"], as_index=False).sum()
    st["soma_rem"] = st.soma_rem.round(2)
    st.to_csv(OUT / f"rais_set_{tag}.csv.gz", index=False)
    # medianas exatas e histogramas
    M = np.concatenate([v[0] for v in vals]); S = np.concatenate([v[1] for v in vals])
    R = np.concatenate([v[2] for v in vals]); V = np.concatenate([v[3] for v in vals])
    del vals
    U = M // 10000
    grupos = {"total": np.ones(len(M), bool), "sexo_1": S == 1, "sexo_2": S == 2, "raca_1": R == 1, "raca_2": R == 2}
    med, hist = [], []
    for gname, gm in grupos.items():
        for nivel, key in (("mun", M), ("uf", U)):
            df = pd.DataFrame({"geo": key[gm], "v": V[gm]})
            r = df.groupby("geo").v.agg(["median", "size"]).reset_index()
            r["nivel"] = nivel; r["grupo"] = gname
            med.append(r)
        b = np.clip(np.searchsorted(EDGES, V[gm], side="right") - 1, 0, len(EDGES) - 1)
        h = pd.DataFrame({"uf": U[gm], "bin": b}).value_counts().reset_index(name="n")
        h["grupo"] = gname
        hist.append(h)
    med = pd.concat(med).rename(columns={"median": "mediana", "size": "n_rem"})
    med["mediana"] = med.mediana.round(2)
    med.to_csv(OUT / f"rais_med_{tag}.csv.gz", index=False)
    pd.concat(hist).to_csv(OUT / f"rais_hist_{tag}.csv.gz", index=False)
    (OUT / f"rais_tot_{tag}.json").write_text(json.dumps(tot, indent=1))
    print(tot, flush=True)
    return f"ftp://{FTPH}{RAISDIR}/{ano}/" + ",".join(n for n, _ in alvo), int(mun.mun.nunique()), f"RAIS {ano}"


# ------------------------------------------------------------------ SIDRA
SIDRA = "https://apisidra.ibge.gov.br/values"
AGR = "https://servicodados.ibge.gov.br/api/v3/agregados"


def get_json(url, tries=6):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=600)
            t = r.text.strip()
            if r.status_code == 200 and t[:1] in "[{":
                return r.json()
            last = f"HTTP {r.status_code} {t[:300]}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        print("falhou", url, last, flush=True); time.sleep(15 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def baixa_tabela(t, nivel, per="last"):
    md = get_json(f"{AGR}/{t}/metadados")
    print(t, md.get("nome"), "| periodicidade", md.get("periodicidade"), "| níveis", md.get("nivelTerritorial"), flush=True)
    for v in md.get("variaveis", []):
        print("  v", v["id"], v["nome"], v.get("unidade"), flush=True)
    cl = ""
    for c in md.get("classificacoes", []):
        print("  c", c["id"], c["nome"], [(x["id"], x["nome"]) for x in c["categorias"]][:30], flush=True)
        cl += f"/c{c['id']}/all"
    rows = get_json(f"{SIDRA}/t/{t}/{nivel}/all/v/all/p/{per.replace(' ', '%20')}{cl}/f/a")
    df = pd.DataFrame(rows[1:]).rename(columns=rows[0])
    df.to_csv(OUT / f"sidra_{t}_{nivel}.csv.gz", index=False)
    print(f"  {t}/{nivel}: {len(df)} linhas; colunas {list(df.columns)}", flush=True)
    return {"tabela": t, "nome": md.get("nome"), "nivel": nivel, "linhas": len(df)}


def sidra(*tabs):
    """Sem argumentos: procura no catálogo do IBGE as tabelas do Censo 2022 sobre contribuição à previdência
    (com nível município) e as da PNAD Contínua trimestral sobre informalidade (nível UF) e baixa cada uma.
    Com argumentos '<tabela>:<nível>[:<períodos>]' baixa só essas."""
    feitos = []
    if not tabs:
        cat = get_json(AGR)
        cands = []
        for p in cat:
            pn = norm(p.get("nome", ""))
            for a in p.get("agregados", []):
                an = norm(a["nome"])
                if "censodemografico" in pn and "2022" in a["nome"] + p.get("nome", "") and "previd" in an:
                    cands.append((a["id"], "n6", "last", p.get("nome"), a["nome"]))
                if "pnadcontinuatrimestral" in pn.replace("pesquisanacionalporamostradedomicilioscontinuatrimestral",
                                                         "pnadcontinuatrimestral") and "informal" in an:
                    cands.append((a["id"], "n3", "last 8", p.get("nome"), a["nome"]))
        for c in cands:
            print("CANDIDATA", c, flush=True)
        (OUT / "sidra_candidatas.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1))
        tabs = [f"{c[0]}:{c[1]}:{c[2]}" for c in cands[:12]]
    for spec in tabs:
        t, nivel, *per = spec.split(":")
        try:
            feitos.append(baixa_tabela(t, nivel, per[0] if per else "last"))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc(); print("FALHOU", spec, e, flush=True)
    (OUT / "sidra_feitas.json").write_text(json.dumps(feitos, ensure_ascii=False, indent=1))
    if not feitos:
        raise RuntimeError("nenhuma tabela")
    return SIDRA, len(feitos), "SIDRA"


def censo_tab(t="10264", manter="previd,sexo"):
    """Baixa uma tabela do Censo 2022 por município, UF a UF (o SIDRA limita 100 mil valores por consulta), mantendo
    todas as categorias das classificações cujo nome contém algum termo de `manter` e só o Total das demais."""
    md = get_json(f"{AGR}/{t}/metadados")
    print(t, md.get("nome"), flush=True)
    for v in md.get("variaveis", []):
        print("  v", v["id"], v["nome"], v.get("unidade"), flush=True)
    keep = [norm(k) for k in manter.split(",")]
    cl = ""
    for c in md.get("classificacoes", []):
        cats = [(x["id"], x["nome"]) for x in c["categorias"]]
        print("  c", c["id"], c["nome"], cats[:30], flush=True)
        if any(k in norm(c["nome"]) for k in keep):
            cl += f"/c{c['id']}/all"
        else:
            tot = next((i for i, n in cats if norm(n) == "total"), None)
            if tot is None:
                raise RuntimeError(f"classificação {c['id']} sem Total")
            cl += f"/c{c['id']}/{tot}"
    partes = []
    for uf in sorted(int(k) for k in (11, 12, 13, 14, 15, 16, 17, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35, 41,
                                      42, 43, 50, 51, 52, 53)):
        rows = get_json(f"{SIDRA}/t/{t}/n6/in%20n3%20{uf}/v/all/p/2022{cl}/f/a")
        partes.append(pd.DataFrame(rows[1:]).rename(columns=rows[0]))
        time.sleep(1)
    df = pd.concat(partes)
    df.to_csv(OUT / f"censo_{t}_n6.csv.gz", index=False)
    rows = get_json(f"{SIDRA}/t/{t}/n1/all/v/all/p/2022{cl}/f/a")
    pd.DataFrame(rows[1:]).rename(columns=rows[0]).to_csv(OUT / f"censo_{t}_n1.csv.gz", index=False)
    print(f"  {t}: {len(df)} linhas; colunas {list(df.columns)}", flush=True)
    (OUT / "censo_feitas.json").write_text(json.dumps([{"tabela": t, "nome": md.get("nome"), "linhas": len(df)}],
                                                      ensure_ascii=False, indent=1))
    return f"{SIDRA}/t/{t}", int(df.iloc[:, 5].nunique()) if len(df.columns) > 5 else len(df), "Censo 2022"


def censo(*tabs):
    """Procura no catálogo as tabelas do Censo Demográfico com período 2022 sobre previdência/posição na ocupação e
    baixa as que têm nível município (n6)."""
    if tabs:
        return sidra(*tabs)
    cat = get_json(AGR)
    cands = []
    for p in cat:
        if "censodemografico" not in norm(p.get("nome", "")):
            continue
        for a in p.get("agregados", []):
            an = norm(a["nome"])
            if any(k in an for k in ("previd", "posicaonaocupacao", "carteiradetrabalho", "informal")):
                try:
                    md = get_json(f"{AGR}/{a['id']}/metadados", tries=2)
                except Exception:  # noqa: BLE001
                    continue
                per = md.get("periodicidade", {})
                niv = md.get("nivelTerritorial", {}).get("Administrativo", [])
                print("CENSO", a["id"], per, niv, a["nome"], flush=True)
                if str(per.get("fim")) == "2022" and "N6" in niv:
                    cands.append((a["id"], a["nome"]))
    (OUT / "censo_candidatas.json").write_text(json.dumps(cands, ensure_ascii=False, indent=1))
    feitos = []
    for t, _ in cands[:8]:
        try:
            feitos.append(baixa_tabela(t, "n6", "2022"))
        except Exception as e:  # noqa: BLE001
            traceback.print_exc(); print("FALHOU", t, e, flush=True)
    (OUT / "censo_feitas.json").write_text(json.dumps(feitos, ensure_ascii=False, indent=1))
    if not feitos:
        raise RuntimeError(f"nenhuma tabela do Censo 2022 com previdência por município ({len(cands)} candidatas)")
    return SIDRA, len(feitos), "Censo 2022"


t0 = time.time()
try:
    url, n, ed = globals()[ALVO](*ARGS)
    rep = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
except Exception as e:  # noqa: BLE001
    traceback.print_exc()
    rep = {"status": "erro", "erro": repr(e)[:1500], "seg": round(time.time() - t0)}
print(ALVO, ARGS, rep, flush=True)
suf = "_" + "_".join(a.replace(":", "-").replace(" ", "") for a in ARGS)[:60] if ARGS else ""
(OUT / f"coleta_{ALVO}{suf}.json").write_text(json.dumps(rep, ensure_ascii=False, indent=1))
