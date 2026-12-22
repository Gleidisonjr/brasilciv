"""Coleta de dados de moradia e mercado imobiliário (roda no GitHub Actions, onde gov.br, IBGE, FJP, Fipe e BCB são acessíveis).

Alvos independentes (um erro não derruba os outros); grava arquivos compactos em <saida>/ e <saida>/coleta.json.

    python tools/coleta_moradia.py coleta [alvo ...]

Alvos:
- censo_domicilios: Censo 2022 (SIDRA), domicílios particulares permanentes ocupados, moradores e média por município.
- censo_ocupacao:   Censo 2022 (SIDRA), domicílios por condição de ocupação (próprio, alugado, cedido…) por município;
                    a tabela é localizada pelo catálogo de agregados do IBGE (servicodados), pois o número muda por edição.
- fjp:              Déficit Habitacional no Brasil (Fundação João Pinheiro): planilhas oficiais 2024, 2023, 2022 (UF e RM) e
                    o recorte municipal de 2010; baixadas como .xlsx do Google Drive onde a FJP as publica.
- mcmv:             Minha Casa Minha Vida, portal de dados abertos do Ministério das Cidades (CKAN): todos os recursos do
                    conjunto do programa, agregados por município × ano × modalidade/faixa × situação.
- fipezap:          Índice FipeZap (venda e locação residencial), planilha consolidada oficial da Fipe.
- bcb:              IVG-R (índice de valores de garantia de imóveis residenciais financiados, SGS 21340) e séries afins.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import traceback
import unicodedata
import zipfile
from pathlib import Path

import pandas as pd
import requests

UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
TMP = OUT.parent / "_tmp_moradia"
TMP.mkdir(exist_ok=True)
REPORT: dict = {}
SIDRA = "https://apisidra.ibge.gov.br/values"
AGR = "https://servicodados.ibge.gov.br/api/v3/agregados"


def log(*a):
    print(*a, flush=True)


def get(url, timeout=180, stream=False, tries=3, **kw):
    last = ""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, stream=stream, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def norm(s) -> str:
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s).strip()


def sidra(path):
    rows = get(f"{SIDRA}/{path}?formato=json", timeout=600).json()
    head, body = rows[0], rows[1:]
    return pd.DataFrame(body).rename(columns=head)


# ---------------------------------------------------------------- Censo 2022 (SIDRA)

def censo_domicilios():
    meta = get(f"{AGR}/4712/metadados").json()
    log("4712:", meta.get("nome"), [(v["id"], v["nome"]) for v in meta.get("variaveis", [])])
    df = sidra("t/4712/n6/all/v/allxp/p/all")
    log(df.columns.tolist(), len(df))
    df = df[["Município (Código)", "Variável", "Valor"]]
    df.columns = ["cod", "var", "valor"]
    w = df.pivot_table(index="cod", columns="var", values="valor", aggfunc="first").reset_index()
    w.to_csv(OUT / "censo2022_domicilios.csv", index=False)
    return f"{SIDRA}/t/4712", len(w), "Censo 2022"


def catalogo():
    """Lista de agregados do IBGE cujo nome fala de domicílios; grava para conferência."""
    cat = get(AGR, timeout=300).json()
    rows = []
    for p in cat:
        for a in p.get("agregados", []):
            rows.append({"pesquisa": p.get("nome"), "id": a["id"], "nome": a["nome"]})
    df = pd.DataFrame(rows)
    sel = df[df.nome.map(norm).str.contains("domicilio") & df.pesquisa.map(norm).str.contains("censo")]
    sel.to_csv(OUT / "catalogo_domicilios.csv", index=False)
    return df


def censo_ocupacao():
    df = catalogo()
    cand = df[df.nome.map(norm).str.contains("condicao de ocupacao")]
    log("candidatas condição de ocupação:\n", cand.to_string())
    escolha, metas = None, []
    # tabelas que contam DOMICÍLIOS (não pessoas) primeiro; entre elas, as com menos classificações extras
    cand = cand.assign(_dom=~cand.nome.map(norm).str.startswith("domicilios"),
                       _pref=~cand.id.astype(str).isin(["9930", "9935", "9936", "9928", "9933"]))
    cand = cand.sort_values(["_dom", "_pref", "id"])
    for _, r in cand.iterrows():
        try:
            m = get(f"{AGR}/{r.id}/metadados").json()
        except Exception as e:  # noqa: BLE001
            log("meta", r.id, e)
            continue
        per = get(f"{AGR}/{r.id}/periodos").json()
        anos = [p["id"] for p in per]
        niv = m.get("nivelTerritorial", {}).get("Administrativo", [])
        cls = [(c["id"], c["nome"], len(c.get("categorias", []))) for c in m.get("classificacoes", [])]
        metas.append({"id": r.id, "nome": r.nome, "anos": anos, "niveis": niv, "classificacoes": cls,
                      "variaveis": [(v["id"], v["nome"]) for v in m.get("variaveis", [])]})
        log(r.id, r.nome, anos, niv, cls)
        if "2022" in anos and "N6" in niv and escolha is None and norm(r.nome).startswith("domicilios"):
            escolha = (r.id, m)
            break
    json.dump(metas, open(OUT / "catalogo_ocupacao.json", "w"), ensure_ascii=False, indent=1)
    if escolha is None:
        raise RuntimeError("nenhuma tabela do Censo 2022 com condição de ocupação no nível municipal")
    tid, m = escolha
    # variável: a primeira que conta domicílios (não moradores, não percentuais)
    var = next((v for v in m["variaveis"] if "domicilio" in norm(v["nome"]) and "percent" not in norm(v["nome"])),
               m["variaveis"][0])
    parts = []
    for c in m.get("classificacoes", []):
        if "ocupacao" in norm(c["nome"]):
            parts.append(f"c{c['id']}/all")
        else:  # demais classificações no total
            tot = next((k for k in c["categorias"] if norm(k["nome"]) == "total"), c["categorias"][0])
            parts.append(f"c{c['id']}/{tot['id']}")
    path = f"t/{tid}/n6/all/v/{var['id']}/p/2022/" + "/".join(parts)
    log("SIDRA", path)
    d = sidra(path)
    log(d.columns.tolist(), len(d))
    ccol = next(c for c in d.columns if "ocupa" in norm(c) and "codigo" not in norm(c))
    d = d[["Município (Código)", ccol, "Valor"]]
    d.columns = ["cod", "condicao", "valor"]
    w = d.pivot_table(index="cod", columns="condicao", values="valor", aggfunc="first").reset_index()
    w.to_csv(OUT / "censo2022_ocupacao.csv", index=False)
    return f"{SIDRA}/{path}", len(w), f"Censo 2022 (tabela {tid}: {m['nome']}; variável {var['nome']})"


# ---------------------------------------------------------------- FJP déficit habitacional

FJP = {  # ids dos arquivos .xlsx que a FJP publica no Google Drive (página fjp.mg.gov.br/deficit-habitacional-no-brasil/)
    "fjp_deficit_2024.xlsx": "1AwlL17JBmASv8Jurnkb6zhfXc0fzGQwp",
    "fjp_deficit_2023.xlsx": "1lQzsAuzhRCEJufiIEI_tVzO4vllcBT38",
    "fjp_deficit_2022.xlsx": "1OqAuggLve9HoPrI8jJcaAfSu1q5DCvdc",
    "fjp_deficit_2010_municipal.xlsx": "18D1UwSU4SkmGhdEpqA-5INN9TUzGfn2e",
}


def drive_xlsx(fid):
    urls = [f"https://docs.google.com/spreadsheets/d/{fid}/export?format=xlsx",
            f"https://drive.google.com/uc?export=download&id={fid}",
            f"https://drive.usercontent.google.com/download?id={fid}&export=download&confirm=t"]
    errs = []
    for u in urls:
        try:
            r = get(u, timeout=300, tries=2)
            if r.content[:2] == b"PK":
                return u, r.content
            errs.append(f"{u}: não é xlsx ({r.headers.get('content-type')})")
        except Exception as e:  # noqa: BLE001
            errs.append(str(e)[:200])
    raise RuntimeError(" | ".join(errs))


def fjp():
    ok, urls = 0, {}
    for name, fid in FJP.items():
        try:
            u, b = drive_xlsx(fid)
            (OUT / name).write_bytes(b)
            urls[name] = u
            ok += 1
            x = pd.ExcelFile(io.BytesIO(b))
            log(name, len(b), "bytes; abas:", x.sheet_names)
            for sh in x.sheet_names[:12]:
                d = x.parse(sh, header=None, nrows=12)
                log(" ---", sh, d.shape)
                log(d.iloc[:12, :10].to_string()[:2500])
        except Exception as e:  # noqa: BLE001
            log("FJP falhou", name, e)
            urls[name] = f"ERRO: {e}"[:300]
    if not ok:
        raise RuntimeError(json.dumps(urls)[:800])
    return urls, ok, "Déficit Habitacional no Brasil 2024, 2023, 2022; municipal 2010"


# ---------------------------------------------------------------- MCMV (dados abertos do Ministério das Cidades)

CKAN = ["https://dadosabertos.cidades.gov.br", "http://dadosabertos.cidades.gov.br", "https://dadosabertos.mdr.gov.br"]
PKGS = ["dados-do-programa-minha-casa-minha-vida-pmcmv", "minha-casa-minha-vida", "programa-minha-casa-minha-vida"]


def _read_any(raw: bytes, name: str) -> pd.DataFrame:
    if raw[:2] == b"PK" and not name.lower().endswith(("xlsx", "xls")):
        z = zipfile.ZipFile(io.BytesIO(raw))
        inner = [n for n in z.namelist() if n.lower().endswith((".csv", ".txt", ".xlsx"))]
        log("zip:", z.namelist()[:20])
        return pd.concat([_read_any(z.read(n), n) for n in inner], ignore_index=True)
    if name.lower().endswith(("xlsx", "xls")) or raw[:2] == b"PK":
        return pd.read_excel(io.BytesIO(raw))
    for enc in ("utf-8", "latin-1"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sep = max([";", ",", "\t", "|"], key=lambda s: txt[:5000].count(s))
    return pd.read_csv(io.StringIO(txt), sep=sep, dtype=str, low_memory=False)


def mcmv():
    pkg, base = None, None
    for b in CKAN:
        for p in PKGS:
            try:
                j = get(f"{b}/api/3/action/package_show?id={p}", timeout=60, tries=2).json()
                if j.get("success"):
                    pkg, base = j["result"], b
                    break
            except Exception as e:  # noqa: BLE001
                log("ckan", b, p, str(e)[:150])
        if pkg:
            break
    if not pkg:  # procura no portal
        for b in CKAN:
            try:
                j = get(f"{b}/api/3/action/package_search?q=minha%20casa&rows=50", timeout=60, tries=2).json()
                for r in j["result"]["results"]:
                    log("pacote:", r["name"], "|", r["title"], [x.get("url") for x in r.get("resources", [])][:6])
                if j["result"]["results"]:
                    pkg, base = j["result"]["results"][0], b
                    break
            except Exception as e:  # noqa: BLE001
                log("ckan search", b, str(e)[:150])
    if not pkg:
        raise RuntimeError("portal CKAN do Ministério das Cidades inacessível")
    res = pkg.get("resources", [])
    meta = [{k: r.get(k) for k in ("name", "url", "format", "last_modified", "created", "size", "description")} for r in res]
    json.dump({"base": base, "pacote": pkg.get("name"), "titulo": pkg.get("title"), "modificado": pkg.get("metadata_modified"),
               "recursos": meta}, open(OUT / "mcmv_recursos.json", "w"), ensure_ascii=False, indent=1, default=str)
    for m in meta:
        log("recurso:", m["name"], m["format"], m["url"], m["last_modified"])
    n = 0
    for i, r in enumerate(res):
        url = r.get("url") or ""
        fmt = (r.get("format") or "").lower()
        if not any(k in (fmt + url.lower()) for k in ("csv", "zip", "xls", "txt")):
            continue
        try:
            raw = get(url, timeout=1800, tries=2).content
            log("baixado", url, len(raw), "bytes")
            df = _read_any(raw, url.split("?")[0])
            log("colunas:", df.columns.tolist(), df.shape)
            log(df.head(5).to_string()[:3000])
            safe = re.sub(r"[^a-z0-9]+", "_", norm(r.get("name") or f"rec{i}"))[:50]
            # amostra para conferir o esquema localmente
            df.head(300).to_csv(OUT / f"mcmv_amostra_{i:02d}_{safe}.csv", index=False)
            agg = _agrega_mcmv(df)
            if agg is not None:
                agg.to_csv(OUT / f"mcmv_agg_{i:02d}_{safe}.csv", index=False)
                n += len(agg)
                log("agregado", safe, agg.shape)
            elif len(raw) < 30e6:
                df.to_csv(OUT / f"mcmv_raw_{i:02d}_{safe}.csv.gz", index=False, compression="gzip")
        except Exception as e:  # noqa: BLE001
            log("recurso falhou", url, repr(e)[:300])
    return f"{base}/dataset/{pkg.get('name')}", n, pkg.get("metadata_modified")


def _col(df, *pats, exclude=()):
    for c in df.columns:
        nc = norm(c).replace(" ", "_")
        if any(p in nc for p in pats) and not any(x in nc for x in exclude):
            return c
    return None


def _agrega_mcmv(df):
    """Agrega microdados (um registro por empreendimento/contrato) em município × ano × modalidade × faixa."""
    cod = _col(df, "ibge", "cod_mun", "co_mun", "codigo_municipio", "cd_mun")
    if cod is None:
        log("sem coluna de código IBGE; colunas:", df.columns.tolist())
        return None
    q_contr = _col(df, "qtd_uh", "uh_contrat", "unidades_contrat", "qt_uh", "qtd_unidades", "uh", exclude=("entreg", "concl"))
    q_ent = _col(df, "entreg", exclude=("data", "dt_", "dat_"))
    q_concl = _col(df, "conclu", exclude=("data", "dt_", "dat_", "percent", "pct"))
    dt = _col(df, "data_assinatura", "dt_assinatura", "dt_contrat", "data_contrat", "ano_contrat", "ano_assinatura", "dt_ass")
    fx = _col(df, "faixa")
    mod = _col(df, "modalidade", "programa", "origem", "fonte")
    sit = _col(df, "situacao", "status", "fase")
    val = _col(df, "vlr_", "valor", exclude=("data",))
    log("mapa MCMV:", dict(cod=cod, contratadas=q_contr, entregues=q_ent, concluidas=q_concl, data=dt, faixa=fx,
                            modalidade=mod, situacao=sit, valor=val))
    d = pd.DataFrame({"cod": df[cod].astype(str).str.extract(r"(\d{6,7})")[0]})
    if dt is not None:
        s = df[dt].astype(str)
        d["ano"] = s.str.extract(r"((?:19|20)\d\d)")[0]
    else:
        d["ano"] = None
    for k, c in (("faixa", fx), ("modalidade", mod), ("situacao", sit)):
        d[k] = df[c].astype(str).str.strip() if c is not None else ""

    def num(c):
        if c is None:
            return 0.0
        s = df[c].astype(str).str.replace(r"\.(?=\d{3}(\D|$))", "", regex=True).str.replace(",", ".")
        return pd.to_numeric(s, errors="coerce").fillna(0)
    d["uh_contratadas"] = num(q_contr) if q_contr else 1.0
    d["uh_entregues"] = num(q_ent)
    d["uh_concluidas"] = num(q_concl)
    d["valor"] = num(val)
    d["registros"] = 1
    g = d.groupby(["cod", "ano", "modalidade", "faixa", "situacao"], dropna=False).sum(numeric_only=True).reset_index()
    return g


# ---------------------------------------------------------------- FipeZap

FIPE = ["https://downloads.fipe.org.br/indices/fipezap/fipezap_consolidado.zip",
        "https://downloads.fipe.org.br/indices/fipezap/fipezap-serieshistoricas.xlsx"]


def fipezap():
    got = []
    for u in FIPE:
        try:
            b = get(u, timeout=300).content
            name = u.rsplit("/", 1)[-1]
            if b[:2] != b"PK":
                raise RuntimeError(f"não é zip/xlsx: {b[:80]!r}")
            if name.endswith(".zip"):
                z = zipfile.ZipFile(io.BytesIO(b))
                log("zip:", z.namelist())
                for n in z.namelist():
                    if n.lower().endswith((".xlsx", ".xls", ".csv")):
                        (OUT / ("fipezap_" + Path(n).name)).write_bytes(z.read(n))
                        got.append(n)
            else:
                (OUT / ("fipezap_" + name)).write_bytes(b)
                got.append(name)
            log("fipezap ok", u, len(b))
        except Exception as e:  # noqa: BLE001
            log("fipezap falhou", u, str(e)[:300])
    if not got:
        raise RuntimeError("downloads.fipe.org.br indisponível")
    for f in OUT.glob("fipezap_*.xls*"):
        try:
            x = pd.ExcelFile(f)
            log(f.name, x.sheet_names[:80])
            d = x.parse(x.sheet_names[min(1, len(x.sheet_names) - 1)], header=None, nrows=8)
            log(d.iloc[:8, :12].to_string()[:2000])
        except Exception as e:  # noqa: BLE001
            log("leitura", f, e)
    return FIPE[0], len(got), "FipeZap (planilha consolidada)"


# ---------------------------------------------------------------- BCB (SGS)

SGS = {21340: "ivgr", 21341: "sgs_21341", 21342: "sgs_21342", 21343: "sgs_21343"}


def bcb():
    out = []
    for cod, nome in SGS.items():
        try:
            j = get(f"https://api.bcb.gov.br/dados/serie/bcdata.sgs.{cod}/dados?formato=json", timeout=120).json()
            for r in j:
                out.append({"serie": cod, "nome": nome, "data": r["data"], "valor": r["valor"]})
            log("SGS", cod, len(j), j[-1] if j else None)
        except Exception as e:  # noqa: BLE001
            log("SGS falhou", cod, str(e)[:200])
    if not out:
        raise RuntimeError("SGS indisponível")
    pd.DataFrame(out).to_csv(OUT / "bcb_sgs.csv", index=False)
    return "https://api.bcb.gov.br/dados/serie/bcdata.sgs.21340/dados", len(out), out[-1]["data"]


ALVOS = {"censo_domicilios": censo_domicilios, "censo_ocupacao": censo_ocupacao, "fjp": fjp, "mcmv": mcmv,
         "fipezap": fipezap, "bcb": bcb}

if __name__ == "__main__":
    pedidos = sys.argv[2:] or list(ALVOS)
    for nome in pedidos:
        t0 = time.time()
        log(f"==== {nome}")
        try:
            url, n, ed = ALVOS[nome]()
            REPORT[nome] = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "segundos": round(time.time() - t0)}
        except Exception as e:  # noqa: BLE001
            traceback.print_exc()
            REPORT[nome] = {"status": "erro", "erro": repr(e)[:800], "segundos": round(time.time() - t0)}
        log(nome, REPORT[nome])
        json.dump(REPORT, open(OUT / "coleta.json", "w"), ensure_ascii=False, indent=1, default=str)
