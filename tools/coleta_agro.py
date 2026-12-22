"""Coleta do agronegócio (roda no GitHub Actions): crédito rural (BCB/SICOR), valor da produção agropecuária
(IBGE: PAM, PPM, PEVS), preços de commodities (CEPEA/ESALQ ou Conab), seguro rural (MAPA/PSR) e Garantia-Safra.

    python tools/coleta_agro.py <saida> [sicor] [sidra] [precos] [psr] [garantia]

Cada alvo é independente (try/except); grava CSVs compactos já agregados por município e <saida>/coleta_<alvo>.json
(status, url, edição) + <saida>/coleta.json.
"""
from __future__ import annotations

import io
import json
import re
import sys
import time
import traceback
import unicodedata
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

import pandas as pd
import requests

OUT = Path(sys.argv[1] if len(sys.argv) > 1 else "coleta")
OUT.mkdir(parents=True, exist_ok=True)
ALVOS = sys.argv[2:] or ["sicor", "sidra", "precos", "psr", "garantia"]
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
REPORT: dict = {}
TMP = Path("/tmp/agro"); TMP.mkdir(exist_ok=True)


def norm(s):
    return "".join(c for c in unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower() if c.isalnum())


def get(url, timeout=300, tries=4, **kw):
    last = None
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code} {r.text[:200]!r}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)[:300]
        time.sleep(5 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


# ====================================================================== SICOR (BCB)
OLINDA = "https://olinda.bcb.gov.br/olinda/servico/SICOR/versao/v2/odata"
RECURSOS = ["CusteioInvestimentoComercialIndustrialSemFiltros", "CusteioMunicipioProduto", "InvestMunicipioProduto",
            "ProgramaSubprograma", "RegiaoUF"]


def metadata():
    x = get(f"{OLINDA}/$metadata").text
    (OUT / "sicor_metadata.xml").write_text(x)
    root = ET.fromstring(x)
    props = {}
    for et in root.iter():
        if et.tag.endswith("EntityType"):
            props[et.get("Name")] = {p.get("Name"): p.get("Type") for p in et if p.tag.endswith("Property")}
    print(json.dumps(props, indent=1), flush=True)
    return props


def odata_all(recurso, filt, top=50000):
    rows, skip = [], 0
    while True:
        url = f"{OLINDA}/{recurso}?$format=json&$top={top}&$skip={skip}" + (f"&$filter={filt}" if filt else "")
        v = get(url, timeout=900).json()["value"]
        rows += v
        print(f"  {recurso} skip={skip} +{len(v)}", flush=True)
        if len(v) < top:
            return pd.DataFrame(rows)
        skip += top


def sicor():
    props = metadata()
    ent = {k.lower(): v for k, v in props.items()}
    info = {}
    for rec in RECURSOS:
        p = ent.get(rec.lower()) or next((v for k, v in ent.items() if rec.lower() in k), None)
        if p is None:
            print("sem metadados para", rec, list(ent)[:40], flush=True)
            continue
        ano = next((c for c in p if norm(c) in ("anoemissao", "ano")), None) or next((c for c in p if "ano" in norm(c)), None)
        filt = None
        if ano:
            q = "'2024'" if p[ano] == "Edm.String" else "2024"
            filt = f"{ano} ge {q}"
        t0 = time.time()
        try:
            df = odata_all(rec, filt)
        except Exception as e:  # noqa: BLE001
            print("falhou com filtro", filt, e, flush=True)
            df = odata_all(rec, None)
        print(rec, df.shape, f"{time.time() - t0:.0f}s", flush=True)
        print(df.head(5).to_string(), flush=True)
        info[rec] = {"linhas_brutas": len(df), "colunas": list(df.columns), "filtro": filt}
        if df.empty:
            continue
        num = [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c]) and norm(c).startswith(("vl", "qtd", "area", "valor"))]
        keys = [c for c in df.columns if c not in num]
        # descarta colunas textuais redundantes com códigos (nomes de município/UF), mantém produto/programa
        drop = [c for c in keys if norm(c) in ("municipio", "nomemunicipio", "nomeuf", "uf", "regiao", "nomeregiao")]
        if any("ibge" in norm(c) or norm(c) in ("cdmunicipio", "codmunicipio") for c in keys):
            keys = [c for c in keys if c not in drop]
        g = df.groupby(keys, dropna=False)[num].sum().reset_index()
        g.to_csv(OUT / f"sicor_{rec}.csv.gz", index=False, compression="gzip")
        info[rec]["linhas_agregadas"] = len(g)
        for c in num:
            if "ano" in "".join(norm(k) for k in keys):
                anoc = next(k for k in keys if "ano" in norm(k))
                print("  soma", c, g.groupby(anoc)[c].sum().to_dict(), flush=True)
    (OUT / "sicor_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    return f"{OLINDA}/", sum(v.get("linhas_agregadas", 0) for v in info.values()), "SICOR emissões 2024–2026 (Matriz de Dados do Crédito Rural)"


# ====================================================================== SIDRA (IBGE)
SIDRA = "https://apisidra.ibge.gov.br/values"
UFS = [11, 12, 13, 14, 15, 16, 17, 21, 22, 23, 24, 25, 26, 27, 28, 29, 31, 32, 33, 35, 41, 42, 43, 50, 51, 52, 53]


def sidra(path):
    rows = get(f"{SIDRA}/{path}?formato=json", timeout=600).json()
    head, body = rows[0], rows[1:]
    return pd.DataFrame(body).rename(columns=head)


def sidra_uf(path_tpl):
    out = []
    for uf in UFS:
        out.append(sidra(path_tpl.format(n6=f"n6/in%20n3%20{uf}")))
        time.sleep(0.5)
    return pd.concat(out, ignore_index=True)


def tidy(df, cat=None):
    cols = ["Município (Código)", "Ano", "Variável (Código)"]
    names = ["cod", "ano", "var"]
    if cat:
        cols.append([x for x in df.columns if x.startswith(cat) and not x.endswith("(Código)")][0])
        names.append("cat")
    d = df[cols + ["Valor"]].copy()
    d.columns = names + ["valor"]
    return d


def sidra_alvo():
    feitos = {}
    # PAM 5457: área plantada (8331), área colhida (216) e valor da produção (215) — total das lavouras
    df = sidra("t/5457/n6/all/v/8331,216,215/p/2023,2024,2025/c782/40471")
    d = tidy(df); d.to_csv(OUT / "pam_total.csv", index=False); feitos["pam_total"] = len(d)
    print(d.groupby(["ano", "var"]).valor.apply(lambda s: pd.to_numeric(s, errors="coerce").sum()), flush=True)
    # PAM 5457 por produto, 2025: valor (215) e área colhida (216)
    df = sidra_uf("t/5457/{n6}/v/215,216/p/2025/c782/allxt")
    d = tidy(df, "Produto"); d = d[pd.to_numeric(d.valor, errors="coerce") > 0]
    d.to_csv(OUT / "pam_produtos_2025.csv.gz", index=False, compression="gzip"); feitos["pam_produtos"] = len(d)
    # PPM 74: produção de origem animal, valor (215)
    df = sidra("t/74/n6/all/v/215/p/2023,2024,2025/c80/all")
    d = tidy(df, "Tipo de produto"); d.to_csv(OUT / "ppm_origem_animal.csv", index=False); feitos["ppm74"] = len(d)
    # PPM 3940: aquicultura, valor (215) — total
    df = sidra("t/3940/n6/all/v/215/p/2023,2024,2025")
    d = tidy(df); d.to_csv(OUT / "ppm_aquicultura.csv", index=False); feitos["ppm3940"] = len(d)
    # PPM 3939: rebanhos (105) 2023 (2025 já está em raw_coleta)
    # PEVS: silvicultura (291, v143) e extração vegetal (289, v145), valor
    out = []
    for t, v, nome in [(291, 143, "silvicultura"), (289, 145, "extracao")]:
        d = tidy(sidra(f"t/{t}/n6/all/v/{v}/p/2023,2024,2025")); d["tipo"] = nome; out.append(d)
    pd.concat(out).to_csv(OUT / "pevs_valor.csv", index=False); feitos["pevs"] = sum(map(len, out))
    print(feitos, flush=True)
    return f"{SIDRA}/t/5457,74,3940,291,289", sum(feitos.values()), "PAM/PPM/PEVS 2023–2025"


# ====================================================================== preços
CEPEA = "https://www.cepea.org.br/br/indicador"
CEPEA_PROD = ["soja", "milho", "boi-gordo", "cafe", "acucar", "etanol", "algodao", "trigo", "arroz"]


def cepea():
    s = requests.Session(); s.headers.update(UA)
    ok = []
    for p in CEPEA_PROD:
        try:
            r = s.get(f"{CEPEA}/{p}.aspx", timeout=120)
            print(p, r.status_code, len(r.text), flush=True)
            ids = sorted(set(re.findall(r"series/([a-z\-]+)\.aspx\?id=(\d+)", r.text)))
            print("  séries:", ids, flush=True)
            for prod, i in ids:
                u = f"{CEPEA}/series/{prod}.aspx?id={i}"
                rr = s.get(u, timeout=120)
                if rr.status_code == 200 and len(rr.content) > 1000:
                    fn = OUT / f"cepea_{prod}_{i}.xls"
                    fn.write_bytes(rr.content)
                    ok.append(fn.name)
                    print("  ok", u, len(rr.content), rr.content[:8], flush=True)
                else:
                    print("  falhou", u, rr.status_code, rr.text[:120], flush=True)
                time.sleep(1)
        except Exception as e:  # noqa: BLE001
            print("cepea", p, repr(e)[:300], flush=True)
    return ok


CONAB = ["https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalUF.txt",
         "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosSemanalUF.txt",
         "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecoMinimo.txt"]


def conab():
    ok = []
    for u in CONAB:
        try:
            r = get(u, timeout=600, tries=2)
            txt = r.content.decode("utf-8", "replace") if b"\xc3" in r.content[:50000] else r.content.decode("latin-1")
            print(u, len(txt), txt[:600], flush=True)
            name = u.rsplit("/", 1)[1]
            df = pd.read_csv(io.StringIO(txt), sep=";", dtype=str)
            print(df.columns.tolist(), df.shape, flush=True)
            for c in df.columns:
                if df[c].nunique() < 400:
                    print("  ", c, sorted(df[c].dropna().unique().tolist())[:200], flush=True)
            # reduz: só 2015+ (as colunas de ano/data variam; tenta achar)
            anoc = next((c for c in df.columns if "ano" in norm(c)), None)
            if anoc:
                df = df[pd.to_numeric(df[anoc], errors="coerce") >= 2015]
            df.to_csv(OUT / f"conab_{name.replace('.txt', '')}.csv.gz", index=False, compression="gzip")
            ok.append(name)
        except Exception as e:  # noqa: BLE001
            print("conab", u, repr(e)[:300], flush=True)
    return ok


def precos():
    a = cepea()
    b = conab()
    if not a and not b:
        raise RuntimeError("nenhuma fonte de preço respondeu")
    return CEPEA + " | " + CONAB[0], len(a) + len(b), f"CEPEA: {len(a)} séries; Conab: {b}"


# ====================================================================== seguro rural (PSR/MAPA)
CKAN = "https://dados.agricultura.gov.br/api/3/action/package_show?id=sisser3"


def psr():
    pk = get(CKAN).json()["result"]
    res = [(r.get("name") or "", r["url"]) for r in pk["resources"]]
    print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
    alvo = [(n, u) for n, u in res if re.search(r"2025|2026", n + u) and u.lower().split("?")[0].endswith((".csv", ".zip"))]
    if not alvo:
        alvo = [(n, u) for n, u in res if re.search(r"2016 a 202[45]", n)]
    aggs = []
    for n, u in alvo:
        dest = TMP / re.sub(r"[^\w.]", "_", u.rsplit("/", 1)[1])
        with requests.get(u, headers=UA, timeout=1800, stream=True) as r, open(dest, "wb") as f:
            r.raise_for_status()
            for ch in r.iter_content(1 << 20):
                f.write(ch)
        print(n, u, dest.stat().st_size, flush=True)
        if zipfile.is_zipfile(dest):
            z = zipfile.ZipFile(dest); inner = z.namelist()[0]; raw = z.read(inner)
        else:
            raw = dest.read_bytes()
        enc = "utf-8" if b"\xc3" in raw[:200000] else "latin-1"
        sep = ";" if raw[:2000].count(b";") > raw[:2000].count(b",") else ","
        df = pd.read_csv(io.BytesIO(raw), sep=sep, encoding=enc, dtype=str, low_memory=False)
        print(df.columns.tolist(), df.shape, flush=True)
        print(df.head(3).T.to_string(), flush=True)
        nc = {norm(c): c for c in df.columns}

        def pick(*keys):
            for k in keys:
                for nk, c in nc.items():
                    if nk == k:
                        return c
            for k in keys:
                for nk, c in nc.items():
                    if k in nk:
                        return c
            return None
        cg = pick("cdgeocmu", "geocmu", "cdibge", "codibge")
        ca = pick("anoapolice", "anoapolice")
        cols = {"area_ha": pick("nrareatotal", "areatotal"), "premio": pick("vlpremioliq", "premioliq"),
                "subvencao": pick("vlsubvencaofederal", "subvencao"), "lim_garantia": pick("vllimitegarantia", "limitegarantia"),
                "indenizacao": pick("valorindenizacao", "indeniz")}
        cult = pick("nmcultura", "cultura")
        print("colunas escolhidas", cg, ca, cols, cult, flush=True)
        d = pd.DataFrame({"cod": df[cg].str.replace(r"\D", "", regex=True).str[:7], "ano": df[ca]})
        for k, c in cols.items():
            d[k] = pd.to_numeric(df[c].str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce") if c else None
            if c and d[k].isna().mean() > 0.5:  # já veio com ponto decimal
                d[k] = pd.to_numeric(df[c], errors="coerce")
        d["apolices"] = 1
        aggs.append(d.groupby(["cod", "ano"], dropna=False).sum(numeric_only=True).reset_index())
        if cult:
            print(df.groupby(cult).size().sort_values().tail(15), flush=True)
        dest.unlink()
    g = pd.concat(aggs).groupby(["cod", "ano"], dropna=False).sum().reset_index()
    g.to_csv(OUT / "psr_mun.csv", index=False)
    print(g.groupby("ano").sum(numeric_only=True), flush=True)
    return "; ".join(u for _, u in alvo), len(g), "PSR " + "/".join(sorted(g.ano.dropna().astype(str).unique())[-3:])


# ====================================================================== Garantia-Safra (Portal da Transparência)
def garantia():
    tot, meses = [], []
    for ano in (2025, 2026):
        for m in range(1, 13):
            am = f"{ano}{m:02d}"
            u = f"https://portaldatransparencia.gov.br/download-de-dados/garantia-safra/{am}"
            try:
                r = requests.get(u, headers=UA, timeout=600, allow_redirects=True)
                if r.status_code != 200 or not r.content[:2] == b"PK":
                    print(am, r.status_code, r.headers.get("content-type"), r.content[:100], flush=True)
                    continue
                z = zipfile.ZipFile(io.BytesIO(r.content))
                raw = z.read(z.namelist()[0])
                df = pd.read_csv(io.BytesIO(raw), sep=";", encoding="latin-1", dtype=str)
                if not meses:
                    print(df.columns.tolist(), df.head(3).T, flush=True)
                nc = {norm(c): c for c in df.columns}
                cuf = next(c for k, c in nc.items() if k == "uf")
                cm = next(c for k, c in nc.items() if "nomemunicipio" in k)
                cs = next((c for k, c in nc.items() if "siafi" in k), None)
                cv = next(c for k, c in nc.items() if "valor" in k)
                cn = next((c for k, c in nc.items() if "nis" in k), None)
                d = pd.DataFrame({"uf": df[cuf], "municipio": df[cm], "siafi": df[cs] if cs else "",
                                  "valor": pd.to_numeric(df[cv].str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce"),
                                  "nis": df[cn] if cn else ""})
                d["mes"] = am
                g = d.groupby(["uf", "municipio", "siafi", "mes"]).agg(valor=("valor", "sum"), pagamentos=("valor", "size"),
                                                                      beneficiarios=("nis", "nunique")).reset_index()
                tot.append(g); meses.append(am)
                print(am, len(df), g.valor.sum(), flush=True)
            except Exception as e:  # noqa: BLE001
                print(am, repr(e)[:300], flush=True)
    if not tot:
        raise RuntimeError("nenhum mês do Garantia-Safra baixado")
    g = pd.concat(tot)
    g.to_csv(OUT / "garantia_safra_mes.csv", index=False)
    return "https://portaldatransparencia.gov.br/download-de-dados/garantia-safra", len(g), f"{meses[0]}–{meses[-1]}"


ALIAS = {"sidra": sidra_alvo}
for nome in ALVOS:
    t0 = time.time()
    try:
        url, n, ed = (ALIAS.get(nome) or globals()[nome])()
        REPORT[nome] = {"status": "ok", "url": url, "linhas": n, "edicao": ed, "seg": round(time.time() - t0)}
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        REPORT[nome] = {"status": "erro", "erro": repr(e)[:1000], "seg": round(time.time() - t0)}
    print(nome, REPORT[nome], flush=True)
    (OUT / f"coleta_{nome}.json").write_text(json.dumps(REPORT[nome], ensure_ascii=False, indent=1))
(OUT / "coleta.json").write_text(json.dumps(REPORT, ensure_ascii=False, indent=1))
