"""Coleta para a análise de eficiência (DEA) do gasto municipal em educação e saúde. Roda no GitHub Actions.

    python tools/coleta_eficiencia.py <saida> siconfi <shard> <n>     # DCA Anexo I-E (despesa por função), 2023–2025
    python tools/coleta_eficiencia.py <saida> [censo] [rendimento] [ideb] [esf] [prenatal]

Cada alvo é independente (try/except); grava CSVs compactos já agregados por município e <saida>/coleta_<alvo>.json.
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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (brasilciv coleta; +https://github.com/Gleidisonjr/brasilciv)"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
TMP = Path("/tmp/_ef")
TMP.mkdir(exist_ok=True)
ALVOS = sys.argv[2:] or ["censo", "rendimento", "ideb", "esf", "prenatal"]
ARGS: list = []
if ALVOS[0] == "siconfi":
    ALVOS, ARGS = ["siconfi"], ALVOS[1:]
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




def get_any(urls, timeout=1800):
    """Tenta cada URL (https e, se a cadeia TLS do INEP falhar, sem verificação). Devolve (url, caminho local)."""
    errs = []
    for u in urls:
        for verify in (True, False):
            try:
                dest = TMP / u.rsplit("/", 1)[-1]
                with requests.get(u, headers=UA, timeout=timeout, stream=True, verify=verify) as r:
                    if r.status_code != 200:
                        errs.append(f"{u} HTTP {r.status_code}")
                        break
                    with open(dest, "wb") as f:
                        for ch in r.iter_content(1 << 20):
                            f.write(ch)
                log("baixado", u, dest.stat().st_size, "verify" if verify else "sem verificação TLS")
                return u + ("" if verify else " (TLS sem verificação)"), dest
            except requests.exceptions.SSLError as e:
                errs.append(f"{u} SSL {e!r}"[:200])
                continue
            except Exception as e:  # noqa: BLE001
                errs.append(f"{u} {e!r}"[:200])
                break
    raise RuntimeError("; ".join(errs))


# ---------------------------------------------------------------- SICONFI DCA Anexo I-E (despesa por função)
S = "https://apidatalake.tesouro.gov.br/ords/siconfi/tt"
RX = re.compile(r"^\s*(\d{2})(?:\.(\d{3}))?\s*-")
SUB = {"301", "302", "303", "305", "361", "362", "365", "366", "367"}
SAMPLE = {"done": False}


def dca(ano, anexo, ente):
    for i in range(5):
        try:
            r = requests.get(f"{S}/dca", params={"an_exercicio": ano, "no_anexo": anexo, "id_ente": ente}, headers=UA, timeout=90)
            if r.status_code == 200:
                return r.json().get("items", [])
            if r.status_code == 429:
                time.sleep(10 * (i + 1)); continue
        except Exception:  # noqa: BLE001
            pass
        time.sleep(3 * (i + 1))
    return None


def um_ente(ente):
    rows = []
    for ano in (2023, 2024, 2025):
        it = dca(ano, "DCA-Anexo I-E", ente)
        if it is None:
            rows.append({"cod": ente, "ano": ano, "erro": 1}); continue
        if it and not SAMPLE["done"]:
            SAMPLE["done"] = True
            log("AMOSTRA I-E", json.dumps(it[:40], ensure_ascii=False)[:6000])
            log("colunas:", sorted({x.get("coluna") for x in it}))
        out = {"cod": ente, "ano": ano, "n_itens": len(it)}
        for x in it:
            m = RX.match(str(x.get("conta") or "")) or RX.match(str(x.get("cod_conta") or ""))
            if not m:
                continue
            fn, sf = m.group(1), m.group(2)
            if fn not in ("10", "12") or (sf and sf not in SUB):
                continue
            col = str(x.get("coluna") or "")
            tag = "liq" if "Liquidad" in col else "emp" if "Empenhad" in col else "pag" if "Pag" in col else None
            if not tag or "Intra" in str(x.get("conta")):
                continue
            k = f"f{fn}" + (f"_{sf}" if sf else "") + f"_{tag}"
            out[k] = out.get(k, 0.0) + float(x.get("valor") or 0)
        rows.append(out)
    return rows


def siconfi(shard="0", nshard="1"):
    k, n = int(shard), int(nshard)
    ents = requests.get(f"{S}/entes", headers=UA, timeout=120).json()["items"]
    mun = sorted({e["cod_ibge"] for e in ents if e["esfera"] == "M"})[k::n]
    log("municípios neste shard:", len(mun))
    res, t0, fim = [], time.time(), time.time() + 150 * 60
    name = f"dca_ie_{k}.csv"
    try:
        with ThreadPoolExecutor(6) as ex:
            for i, r in enumerate(ex.map(lambda e: [] if time.time() > fim else um_ente(e), mun)):
                res.extend(r)
                if i % 200 == 0:
                    log(i, f"{time.time() - t0:.0f}s", r[-1] if r else None)
                    pd.DataFrame(res).to_csv(OUT / name, index=False)
    finally:
        df = pd.DataFrame(res)
        df.to_csv(OUT / name, index=False)
    ok = df[df.get("f12_liq", pd.Series(dtype=float)).notna()] if "f12_liq" in df else df.iloc[:0]
    log(ok.groupby("ano").size() if len(ok) else "nenhum f12_liq")
    return f"{S}/dca?no_anexo=DCA-Anexo I-E", int(len(ok)), "DCA Anexo I-E " + "/".join(map(str, sorted(ok.ano.unique()))) if len(ok) else "?"


# ---------------------------------------------------------------- INEP: Censo Escolar
MAT = ["QT_MAT_BAS", "QT_MAT_INF", "QT_MAT_INF_CRE", "QT_MAT_INF_PRE", "QT_MAT_FUND", "QT_MAT_FUND_AI", "QT_MAT_FUND_AF",
       "QT_MAT_MED", "QT_MAT_EJA", "QT_MAT_ESP", "QT_DOC_BAS", "QT_TUR_BAS", "QT_MAT_BAS_INTEGRAL" ]


def censo():
    parts, url, eds = [], None, []
    for ano in (2025, 2024):
        try:
            u, z = get_any([f"https://download.inep.gov.br/dados_abertos/microdados_censo_escolar_{ano}.zip"])
        except Exception as e:  # noqa: BLE001
            log("censo", ano, e); continue
        with zipfile.ZipFile(z) as zf:
            names = zf.namelist()
            log([n for n in names if n.lower().endswith(".csv")])
            nm = next(n for n in names if re.search(r"microdados_ed_basica_\d{4}\.csv$", n, re.I))
            with zf.open(nm) as f:
                hdr = f.readline().decode("latin-1").strip().split(";")
            log("colunas", len(hdr), [c for c in hdr if c.startswith("QT_MAT")][:80])
            use = ["CO_MUNICIPIO", "TP_DEPENDENCIA", "TP_SITUACAO_FUNCIONAMENTO"] + [c for c in MAT if c in hdr]
            with zf.open(nm) as f:
                d = pd.read_csv(f, sep=";", encoding="latin-1", usecols=use, low_memory=False)
        z.unlink()
        d = d[d.TP_SITUACAO_FUNCIONAMENTO == 1]
        q = [c for c in use if c.startswith("QT_")]
        g = d.groupby(["CO_MUNICIPIO", "TP_DEPENDENCIA"])[q].sum()
        g["escolas"] = d.groupby(["CO_MUNICIPIO", "TP_DEPENDENCIA"]).size()
        g = g.reset_index()
        g["ano"] = ano
        log(ano, g.groupby("TP_DEPENDENCIA")[["QT_MAT_BAS", "escolas"]].sum())
        parts.append(g); url = url or u; eds.append(ano)
        if len(parts) == 2:
            break
    if not parts:
        raise RuntimeError("nenhum microdado do Censo Escolar")
    g = pd.concat(parts)
    g.to_csv(OUT / "censo_escolar_mun.csv", index=False)
    return url, len(g), "Censo Escolar " + "/".join(map(str, eds))


# ---------------------------------------------------------------- INEP: taxas de rendimento por município
def _tabela_inep(path):
    """Lê a 1ª planilha de um zip/xlsx do INEP achando a linha de cabeçalho (que contém CO_MUNICIPIO ou 'Código do Município')."""
    with zipfile.ZipFile(path) as zf:
        nm = next(n for n in zf.namelist() if n.lower().endswith((".xlsx", ".xls", ".ods", ".csv")))
        log("arquivo no zip:", zf.namelist())
        data = zf.read(nm)
    if nm.lower().endswith(".csv"):
        raw = pd.read_csv(io.BytesIO(data), sep=None, engine="python", header=None, encoding="latin-1", dtype=str)
    else:
        raw = pd.read_excel(io.BytesIO(data), header=None, dtype=str)
    hi = next(i for i in range(min(40, len(raw))) if raw.iloc[i].astype(str).str.contains("CO_MUNICIPIO|Código do Município", case=False).any())
    cols = raw.iloc[hi].astype(str).str.strip().tolist()
    # cabeçalho em duas linhas (rótulos longos acima dos códigos): usa a linha que contém CO_MUNICIPIO
    d = raw.iloc[hi + 1:].copy()
    d.columns = [c if c and c != "nan" else f"c{i}" for i, c in enumerate(cols)]
    log("cabeçalho:", cols[:60])
    return d


def rendimento():
    for ano in (2025, 2024, 2023):
        try:
            u, p = get_any([f"https://download.inep.gov.br/informacoes_estatisticas/indicadores_educacionais/{ano}/tx_rend_municipios_{ano}.zip"])
        except Exception as e:  # noqa: BLE001
            log("rendimento", ano, e); continue
        d = _tabela_inep(p)
        log(d.head(5).to_string()[:3000])
        dep = next(c for c in d.columns if "DEPEND" in c.upper() or "Rede" in c)
        loc = next((c for c in d.columns if "LOCALIZ" in c.upper() or "Localiza" in c), None)
        log("dependências:", d[dep].value_counts().to_dict(), "loc:", d[loc].value_counts().to_dict() if loc else None)
        d = d[d[dep].astype(str).str.contains("Municipal", case=False)]
        if loc:
            d = d[d[loc].astype(str).str.contains("Total", case=False)]
        d.to_csv(OUT / "rendimento_mun.csv", index=False)
        return u, len(d), f"Taxas de rendimento {ano}"
    raise RuntimeError("sem taxas de rendimento")


def ideb():
    got, urls = [], []
    for ano in (2025, 2023):
        for etapa in ("anos_iniciais", "anos_finais"):
            try:
                u, p = get_any([f"https://download.inep.gov.br/ideb/resultados/divulgacao_{etapa}_municipios_{ano}.zip"])
            except Exception as e:  # noqa: BLE001
                log("ideb", ano, etapa, e); continue
            d = _tabela_inep(p)
            dep = next((c for c in d.columns if "REDE" in c.upper() or "Rede" in c), None)
            if dep:
                log("redes:", d[dep].value_counts().to_dict())
                d = d[d[dep].astype(str).str.contains("Municipal", case=False)]
            d.to_csv(OUT / f"ideb_{etapa}_{ano}.csv", index=False)
            got.append(f"{etapa} {ano}"); urls.append(u)
        if got:
            break
    if not got:
        raise RuntimeError("sem IDEB")
    return urls[0], len(got), "IDEB " + ", ".join(got)


# ---------------------------------------------------------------- CNES: equipes (EP)
def esf():
    d = "/dissemin/publicos/CNES/200508_/Dados/EP"
    names = ftp_list(d)
    comps = sorted({m.group(1) for n in names if (m := re.fullmatch(r"EP[A-Z]{2}(\d{4})\.dbc", n, re.I))})
    log("competências EP (últimas):", comps[-6:])
    alvo = [c for c in comps if c == "2412"] or [comps[-1]]
    comp = alvo[0]
    parts, first = [], True
    for nm in sorted(n for n in names if re.fullmatch(rf"EP[A-Z]{{2}}{comp}\.dbc", n, re.I)):
        dbf = dbc_to_dbf(ftp_get(f"{d}/{nm}", TMP / nm))
        if first:
            with open(dbf, "rb") as f:
                hdr = f.read(32); hlen = int.from_bytes(hdr[8:10], "little"); desc = f.read(hlen - 32)
            log("campos EP:", [desc[i:i + 11].split(b"\0")[0].decode("latin-1") for i in range(0, len(desc) - 31, 32) if desc[i] != 0x0D])
            first = False
        for ch in dbf_chunks(dbf, ["CODUFMUN", "TIPO_EQP", "DT_DESAT", "ID_EQUIPE"]):
            parts.append(ch)
        dbf.unlink()
    a = pd.concat(parts)
    a["ativa"] = a.DT_DESAT.str.strip().eq("")
    log("tipos:", a.TIPO_EQP.value_counts().head(40).to_dict(), "ativas:", int(a.ativa.sum()))
    g = a.groupby(["CODUFMUN", "TIPO_EQP", "ativa"]).ID_EQUIPE.nunique().rename("equipes").reset_index()
    g["comp"] = "20" + comp
    g.to_csv(OUT / "cnes_equipes.csv", index=False)
    return f"ftp://{FTP_HOST}{d}/EPxx{comp}.dbc", len(g), f"CNES EP 20{comp}"


# ---------------------------------------------------------------- SINASC: consultas de pré-natal
def prenatal():
    d = "/dissemin/publicos/SINASC/1996_/Dados/DNRES"
    names = ftp_list(d)
    anos = sorted(int(m.group(1)) for n in names if (m := re.fullmatch(r"DNBR(\d{4})\.dbc", n, re.I)))[-2:]
    parts = []
    for a in anos:
        dbf = dbc_to_dbf(ftp_get(f"{d}/DNBR{a}.dbc", TMP / f"DNBR{a}.dbc"))
        agg = None
        for ch in dbf_chunks(dbf, ["CODMUNRES", "CONSULTAS"]):
            t = pd.crosstab(ch["CODMUNRES"].str[:6], ch["CONSULTAS"])
            agg = t if agg is None else agg.add(t, fill_value=0)
        dbf.unlink()
        g = agg.fillna(0).astype(int)
        g.columns = [f"consultas_{c}" for c in g.columns]
        g = g.reset_index().rename(columns={"CODMUNRES": "cod6"})
        g["ano"] = a
        parts.append(g)
    g = pd.concat(parts)
    log(g.groupby("ano").sum(numeric_only=True))
    g.to_csv(OUT / "sinasc_prenatal.csv", index=False)
    return f"ftp://{FTP_HOST}{d}/DNBR{anos[-1]}.dbc", len(g), "SINASC " + ",".join(map(str, anos))


for nome in ALVOS:
    t0 = time.time()
    try:
        url, n, ed = globals()[nome](*ARGS)
        REPORT[nome] = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[nome] = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
    log(nome, REPORT[nome])
    (OUT / f"coleta_{nome}{'_' + ARGS[0] if ARGS else ''}.json").write_text(json.dumps(REPORT[nome], ensure_ascii=False, indent=1))
