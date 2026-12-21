"""Coleta de dados de saúde e sociais (roda no GitHub Actions, onde gov.br e o FTP do DATASUS são acessíveis).

Alvos independentes; grava CSVs compactos por município em <saida>/ e <saida>/coleta.json.

    python tools/coleta_social.py coleta [alvo ...]

Arquivos .dbc do DATASUS são descompactados com pyreaddbc e lidos por um leitor DBF próprio que só extrai os campos
pedidos, em blocos (numpy), sem carregar o arquivo inteiro.
"""
from __future__ import annotations

import ftplib
import io
import json
import re
import sys
import time
import traceback
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT.parent / "_tmp_social"
TMP.mkdir(exist_ok=True)
REPORT: dict = {}
FTP_HOST = "ftp.datasus.gov.br"


def log(*a):
    print(*a, flush=True)


def get(url, timeout=120, stream=False, **kw):
    last = ""
    for i in range(3):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=stream, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(3 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def download(url, dest: Path, timeout=1800):
    with get(url, timeout=timeout, stream=True) as r, open(dest, "wb") as f:
        for chunk in r.iter_content(1 << 20):
            f.write(chunk)
    return dest


# ---------------------------------------------------------------- FTP DATASUS

def ftp_list(d):
    for i in range(6):
        try:
            ftp = ftplib.FTP(FTP_HOST, timeout=120)
            ftp.login()
            try:
                names = ftp.nlst(d)
            finally:
                ftp.quit()
            return [n.rsplit("/", 1)[-1] for n in names]
        except ftplib.error_perm:
            raise
        except Exception as e:  # noqa: BLE001
            log("ftp nlst retry", d, e)
            time.sleep(20 * (i + 1))
    raise RuntimeError(f"ftp indisponível: {d}")


def ftp_get(path, dest: Path, tries=10):
    """Baixa com retomada (REST) quando a conexão cai no meio."""
    if dest.exists():
        dest.unlink()
    size = None
    for i in range(tries):
        try:
            ftp = ftplib.FTP(FTP_HOST, timeout=180)
            ftp.login()
            ftp.voidcmd("TYPE I")
            if size is None:
                size = ftp.size(path)
                log("ftp", path, size, "bytes")
            have = dest.stat().st_size if dest.exists() else 0
            if size and have >= size:
                ftp.quit()
                return dest
            with open(dest, "ab") as f:
                ftp.retrbinary("RETR " + path, f.write, blocksize=1 << 20, rest=have or None)
            ftp.quit()
            if not size or dest.stat().st_size >= size:
                return dest
        except ftplib.error_perm:
            raise
        except Exception as e:  # noqa: BLE001
            log("ftp retry", path, i, e, "tenho", dest.stat().st_size if dest.exists() else 0)
            time.sleep(15 * (i + 1))
    raise RuntimeError(f"ftp falhou: {path}")


def dbc_to_dbf(dbc: Path) -> Path:
    import pyreaddbc
    dbf = dbc.with_suffix(".dbf")
    pyreaddbc.dbc2dbf(str(dbc), str(dbf))
    dbc.unlink()
    return dbf


def dbf_chunks(path: Path, fields, chunk=250_000):
    """Lê só `fields` de um DBF, em blocos de registros, devolvendo DataFrames de strings."""
    with open(path, "rb") as f:
        hdr = f.read(32)
        n = int.from_bytes(hdr[4:8], "little")
        hlen = int.from_bytes(hdr[8:10], "little")
        rlen = int.from_bytes(hdr[10:12], "little")
        desc = f.read(hlen - 32)
        info, off = {}, 1
        for i in range(0, len(desc) - 31, 32):
            if desc[i] == 0x0D:
                break
            name = desc[i:i + 11].split(b"\0")[0].decode("latin-1").upper()
            ln = desc[i + 16]
            info[name] = (off, ln)
            off += ln
        miss = [c for c in fields if c not in info]
        if miss:
            log("campos do DBF:", list(info))
            raise RuntimeError(f"campos ausentes {miss}")
        f.seek(hlen)
        done = 0
        while done < n:
            k = min(chunk, n - done)
            buf = f.read(k * rlen)
            k = len(buf) // rlen
            if k == 0:
                break
            a = np.frombuffer(buf[:k * rlen], dtype=np.uint8).reshape(k, rlen)
            keep = a[:, 0] != ord("*")
            out = {}
            for c in fields:
                o, ln = info[c]
                col = np.ascontiguousarray(a[keep, o:o + ln]).view(f"S{ln}").ravel()
                out[c] = pd.Series(col).str.decode("latin-1").str.strip()
            yield pd.DataFrame(out)
            done += k
    log(f"{path.name}: {n} registros")


def datasus_file(dirs, pattern):
    """Procura nos diretórios do FTP o arquivo mais recente que case com `pattern` (grupo 'ano'). Devolve (dir, nome, ano)."""
    best = None
    for d in dirs:
        try:
            names = ftp_list(d)
        except Exception as e:  # noqa: BLE001
            log("nlst falhou", d, e)
            continue
        hits = []
        for nm in names:
            m = re.fullmatch(pattern, nm, re.I)
            if m:
                a = int(m.group("ano"))
                a = a + 2000 if a < 100 else a
                hits.append((a, nm))
        log("FTP", d, "->", sorted(hits)[-6:])
        if hits:
            a, nm = max(hits)
            if best is None or a > best[2]:
                best = (d, nm, a)
    if not best:
        raise RuntimeError(f"nada em {dirs} com {pattern}")
    return best


# ---------------------------------------------------------------- alvos

def _sim_year(d, nm, a):
    dbf = dbc_to_dbf(ftp_get(f"{d}/{nm}", TMP / nm))
    agg = None
    for ch in dbf_chunks(dbf, ["CODMUNRES", "IDADE", "CAUSABAS"]):
        idade = ch["IDADE"]
        inf = idade.str[0].isin(list("0123")) | (idade == "400")
        cb = ch["CAUSABAS"].str.upper()
        hom = ((cb >= "X85") & (cb < "Y10")) | cb.str.startswith(("Y35", "Y36"))
        trans = (cb >= "V01") & (cb < "V90")  # acidentes de transporte terrestre (V01–V89)
        sui = (cb >= "X60") & (cb < "X85")
        t = pd.DataFrame({"cod6": ch["CODMUNRES"].str[:6], "obitos": 1, "obitos_infantis": inf.astype(int),
                          "homicidios": hom.astype(int), "transito": trans.astype(int), "suicidios": sui.astype(int)}
                         ).groupby("cod6").sum()
        agg = t if agg is None else agg.add(t, fill_value=0)
    dbf.unlink()
    g = agg.astype(int).reset_index()
    g["ano"] = a
    g["base"] = d.rsplit("/", 2)[-2]
    return g


def sim():
    """Óbitos por residência: arquivos fechados (CID10/DORES) dos dois últimos anos e, se houver, o preliminar."""
    d = "/dissemin/publicos/SIM/CID10/DORES"
    names = ftp_list(d)
    anos = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"DOBR(\d{4})\.dbc", n, re.I)))[-2:]
    parts = [_sim_year(d, f"DOBR{a}.dbc", a) for a in anos]
    g = pd.concat(parts)
    log(g.groupby("ano")[["obitos", "obitos_infantis", "homicidios"]].sum())
    g.to_csv(OUT / "sim_obitos.csv", index=False)
    return f"ftp://{FTP_HOST}{d}/DOBR{anos[-1]}.dbc", len(g), ",".join(map(str, anos))


def sinasc():
    d = "/dissemin/publicos/SINASC/1996_/Dados/DNRES"
    names = ftp_list(d)
    anos = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"DNBR(\d{4})\.dbc", n, re.I)))[-2:]
    parts = []
    for a in anos:
        dbf = dbc_to_dbf(ftp_get(f"{d}/DNBR{a}.dbc", TMP / f"DNBR{a}.dbc"))
        agg = None
        for ch in dbf_chunks(dbf, ["CODMUNRES"]):
            t = ch["CODMUNRES"].str[:6].value_counts()
            agg = t if agg is None else agg.add(t, fill_value=0)
        dbf.unlink()
        g = agg.astype(int).rename_axis("cod6").reset_index(name="nascidos")
        g["ano"] = a
        parts.append(g)
    g = pd.concat(parts)
    log(g.groupby("ano")["nascidos"].sum())
    g.to_csv(OUT / "sinasc_nascidos.csv", index=False)
    return f"ftp://{FTP_HOST}{d}/DNBR{anos[-1]}.dbc", len(g), ",".join(map(str, anos))


def _dengue_agg(chunks):
    agg, dmax, vc = None, "", {}
    for ch in chunks:
        ch = ch.fillna("")
        for k in ("CLASSI_FIN", "EVOLUCAO"):
            for v, c in ch[k].value_counts().items():
                vc[(k, v)] = vc.get((k, v), 0) + int(c)
        prov = ch["CLASSI_FIN"].str.strip() != "5"  # casos prováveis = notificados menos descartados
        grave = ch["CLASSI_FIN"].isin(["11", "12"])
        obito = (ch["EVOLUCAO"].str.strip() == "2") & prov
        t = pd.DataFrame({"cod6": ch["ID_MN_RESI"].str[:6], "notificados": 1, "provaveis": prov.astype(int),
                          "graves": grave.astype(int), "obitos": obito.astype(int)}).groupby("cod6").sum()
        agg = t if agg is None else agg.add(t, fill_value=0)
        dmax = max(dmax, str(ch["DT_NOTIFIC"].max()).replace("-", ""))
    log("valores:", sorted(vc.items()))
    return agg.astype(int).reset_index(), dmax


def dengue():
    F = ["ID_MN_RESI", "CLASSI_FIN", "EVOLUCAO", "DT_NOTIFIC"]
    try:
        d, nm, a = datasus_file(["/dissemin/publicos/SINAN/DADOS/PRELIM", "/dissemin/publicos/SINAN/DADOS/FINAIS"],
                                r"DENGBR(?P<ano>\d{2})\.dbc")
        dbf = dbc_to_dbf(ftp_get(f"{d}/{nm}", TMP / nm))
        g, dmax = _dengue_agg(dbf_chunks(dbf, F))
        dbf.unlink()
        url = f"ftp://{FTP_HOST}{d}/{nm}"
    except Exception as e:  # noqa: BLE001
        log("dengue FTP falhou, tentando S3 do OpenDataSUS:", e)
        url = None
        for yy in ("26", "25"):
            for u in (f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR{yy}.csv.zip",
                      f"https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/SINAN/Dengue/csv/DENGBR{yy}.csv"):
                try:
                    dest = download(u, TMP / u.rsplit("/", 1)[-1])
                    url, a = u, 2000 + int(yy)
                    break
                except Exception as e2:  # noqa: BLE001
                    log("falhou", u, e2)
            if url:
                break
        if not url:
            raise
        if dest.suffix == ".zip":
            zf = zipfile.ZipFile(dest)
            fh = zf.open(zf.namelist()[0])
        else:
            fh = open(dest, "rb")
        rd = pd.read_csv(fh, sep=None, engine="python", usecols=lambda c: c.upper() in F, dtype=str,
                         chunksize=500_000, encoding="latin-1")
        g, dmax = _dengue_agg(c.rename(columns=str.upper) for c in rd)
    g["ano"] = a
    g["ate"] = dmax
    log("dengue:", g[["notificados", "provaveis", "obitos"]].sum().to_dict(), "até", dmax)
    g.to_csv(OUT / "dengue.csv", index=False)
    return url, len(g), f"{a} (notificações até {dmax})"


def banda_larga():
    url = "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/acessos_banda_larga_fixa.zip"
    z = download(url, TMP / "bl.zip")
    zf = zipfile.ZipFile(z)
    names = sorted(n for n in zf.namelist() if re.fullmatch(r"Acessos_Banda_Larga_Fixa_20\d\d\.csv", n))
    name = names[-1]
    with zf.open(name) as f:
        df = pd.read_csv(f, sep=";", dtype=str, encoding="utf-8-sig")
    df.columns = [c.strip() for c in df.columns]
    log("colunas banda larga:", list(df.columns))
    months = sorted(c for c in df.columns if re.fullmatch(r"20\d\d[-_/]?\d\d", c))
    if months:  # formato largo: um mês por coluna
        last = months[-1]
        v = pd.to_numeric(df[last], errors="coerce").fillna(0)
    else:  # formato longo: Ano, Mês, Acessos
        per = df["Ano"].astype(int) * 100 + df["Mês"].astype(int)
        df = df[per == per.max()].copy()
        last = f"{per.max() // 100}-{per.max() % 100:02d}"
        v = pd.to_numeric(df["Acessos"], errors="coerce").fillna(0)
    log("banda larga:", name, last, "| meios:", df["Meio de Acesso"].value_counts().to_dict())
    log("faixas:", df["Faixa de Velocidade"].value_counts().to_dict())
    fib = v.where(df["Meio de Acesso"].str.contains("fibra", case=False, na=False), 0)
    g = pd.DataFrame({"cod": df["Código IBGE Município"], "acessos": v, "fibra": fib}).groupby("cod").sum()
    fx = pd.DataFrame({"cod": df["Código IBGE Município"], "fx": df["Faixa de Velocidade"].fillna("?"), "v": v}
                      ).pivot_table(index="cod", columns="fx", values="v", aggfunc="sum", fill_value=0)
    fx.columns = ["faixa:" + c for c in fx.columns]
    g = g.join(fx).reset_index()
    g["periodo"] = last
    g.to_csv(OUT / "banda_larga.csv", index=False)
    z.unlink()
    return f"{url} ({name})", len(g), last


MIS = "https://aplicacoes.mds.gov.br/sagi/servicos/misocial"


def cadunico():
    # 1) descobrir os campos do CadÚnico olhando os documentos de São Paulo
    r = get(f"{MIS}?q=*:*&fq=codigo_ibge:355030&rows=400&sort=anomes_s%20desc&wt=json", timeout=300).json()
    docs = r["response"]["docs"]
    keys = {}
    for dc in docs:
        for k, v in dc.items():
            if re.search(r"cad|pobre|pobreza|baixa_renda|rpc|renda", k, re.I) and v not in (None, ""):
                keys.setdefault(k, str(dc.get("anomes_s")))
    log("docs SP:", len(docs), "| todos os campos (amostra):", sorted({k for dc in docs[:30] for k in dc})[:400])
    log("campos cad/pobreza com último mês:", json.dumps(keys, ensure_ascii=False))
    if not keys:
        raise RuntimeError("nenhum campo do CadÚnico encontrado")
    (OUT / "cadunico_campos.json").write_text(json.dumps(keys, ensure_ascii=False, indent=1))
    # 2) mês mais recente com o campo de total de famílias (ou o mais comum)
    famk = [k for k in keys if re.search(r"fam", k, re.I) and re.search(r"cad", k, re.I)]
    main = max(famk or list(keys), key=lambda k: keys[k])
    mes = keys[main]
    fl = ",".join(["codigo_ibge", "anomes_s"] + [k for k in keys if keys[k] == mes])
    url = f"{MIS}?fl={fl}&fq=anomes_s:{mes}&q=*:*&rows=200000&wt=csv"
    df = pd.read_csv(io.StringIO(get(url, timeout=300).text))
    if df.empty:
        raise RuntimeError("vazio")
    df.to_csv(OUT / "cadunico.csv", index=False)
    return url, len(df), mes


def vacinacao():
    """Cobertura vacinal infantil (SI-PNI). Tenta a API de dados abertos do Ministério da Saúde."""
    tried = []
    for u in ["https://apidadosabertos.saude.gov.br/vigilancia-e-meio-ambiente/cobertura-vacinal?limit=5",
              "https://apidadosabertos.saude.gov.br/v1/vigilancia-e-meio-ambiente/cobertura-vacinal?limit=5",
              "https://opendatasus.saude.gov.br/api/3/action/package_search?q=cobertura%20vacinal&rows=20"]:
        try:
            r = get(u, timeout=60)
            log("vacinação", u, r.text[:3000])
            tried.append(u)
        except Exception as e:  # noqa: BLE001
            log("vacinação falhou", u, e)
    raise RuntimeError("exploração apenas: " + ", ".join(tried))


TARGETS = {f.__name__: f for f in (banda_larga, cadunico, sim, sinasc, dengue, vacinacao)}

if __name__ == "__main__":
    want = sys.argv[2:] or list(TARGETS)
    for name in want:
        t0 = time.time()
        try:
            url, n, vint = TARGETS[name]()
            REPORT[name] = {"ok": True, "url": url, "linhas": int(n), "edicao": str(vint)}
        except Exception as e:  # noqa: BLE001
            REPORT[name] = {"ok": False, "erro": str(e)[:1500], "trace": traceback.format_exc()[-1500:]}
        REPORT[name]["seg"] = round(time.time() - t0, 1)
        log(name, json.dumps(REPORT[name], ensure_ascii=False)[:600])
        (OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
