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
ALVOS = [a for a in sys.argv[2:] if "=" not in a] or ["sicor", "sidra", "precos", "psr", "garantia"]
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
UFS2 = ["11", "12", "13", "14", "15", "16", "17", "21", "22", "23", "24", "25", "26", "27", "28", "29", "31", "32", "33",
        "35", "41", "42", "43", "50", "51", "52", "53"]
NUMS = ["QtdCusteio", "VlCusteio", "QtdInvestimento", "VlInvestimento", "QtdComercializacao", "VlComercializacao",
        "QtdIndustrializacao", "VlIndustrializacao", "AreaCusteio", "AreaInvestimento"]
# recurso -> (colunas-chave a manter, colunas numéricas)
SICOR_REC = {
    "CusteioInvestimentoComercialIndustrialSemFiltros": (["codMunicIbge", "cdEstado", "AnoEmissao", "cdPrograma", "Atividade"], NUMS),
    "ProgramaSubprogramaRegiaoUF": (["cdEstado", "AnoEmissao", "cdPrograma", "nomePrograma", "Atividade"], NUMS),
}
ANOS_SICOR = [2025, 2026]


def metadata():
    x = get(f"{OLINDA}/$metadata").text
    (OUT / "sicor_metadata.xml").write_text(x)


def odata_page_all(recurso, filt, select, top=20000):
    rows, skip = [], 0
    while True:
        url = f"{OLINDA}/{recurso}?$format=json&$top={top}&$skip={skip}&$select={select}&$filter={filt}"
        v = None
        for i in range(6):
            try:
                r = requests.get(url, headers=UA, timeout=600)
                if r.status_code == 200:
                    v = r.json()["value"]
                    break
                print(f"   HTTP {r.status_code} (tentativa {i + 1}) skip={skip}", flush=True)
            except Exception as e:  # noqa: BLE001
                print(f"   {repr(e)[:150]} (tentativa {i + 1})", flush=True)
            time.sleep(30 * (i + 1))
        if v is None:
            raise RuntimeError(f"{recurso} {filt} skip={skip}: sem resposta")
        rows += v
        if len(v) < top:
            return rows
        skip += top
        if skip > 3_000_000:
            raise RuntimeError("paginação sem fim")


def sicor():
    try:
        metadata()
    except Exception as e:  # noqa: BLE001
        print("metadata falhou", repr(e)[:200], flush=True)
    anos = [int(x.split("=")[1]) for x in sys.argv[2:] if x.startswith("ano=")] or ANOS_SICOR
    info = {"falhas": []}
    for rec, (keys, nums) in SICOR_REC.items():
        keys = [k for k in keys if k != "cdEstado"] + (["nomeUF"] if rec.startswith("Programa") else [])
        select = ",".join(dict.fromkeys(keys + nums + ["MesEmissao"]))
        parts = []
        for ano in anos:
            for m in range(1, 13):
                f = f"AnoEmissao eq '{ano}' and MesEmissao eq '{m:02d}'"
                t0 = time.time()
                try:
                    rows = odata_page_all(rec, f, select)
                except Exception as e:  # noqa: BLE001
                    print(" FALHOU", rec, ano, m, repr(e)[:200], flush=True)
                    info["falhas"].append(f"{rec} {ano}-{m:02d}")
                    continue
                if not rows:
                    print(" vazio", rec, ano, m, flush=True)
                    continue
                d = pd.DataFrame(rows)
                for c in nums:
                    d[c] = pd.to_numeric(d[c], errors="coerce")
                g = d.groupby(keys, dropna=False)[nums].sum().reset_index()
                g["mes"] = m
                g.to_csv(OUT / f"sicor_{rec[:8]}_{ano}_{m:02d}.csv.gz", index=False, compression="gzip")
                parts.append(g)
                vt = sum(d[c].sum() for c in nums if c.startswith("Vl"))
                print(f" {rec} {ano}-{m:02d}: {len(d)} linhas, R$ {vt:,.0f}, {time.time() - t0:.0f}s", flush=True)
        if not parts:
            continue
        df = pd.concat(parts, ignore_index=True)
        info[rec] = {"linhas": len(df)}
        print(rec, df.shape, flush=True)
        print(df.groupby("AnoEmissao")[nums].sum().to_string(), flush=True)
    (OUT / "sicor_info.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    if len(info) == 1:
        raise RuntimeError("SICOR sem dados")
    return f"{OLINDA}/", sum(v.get("linhas", 0) for k, v in info.items() if k != "falhas"), f"SICOR {anos}; falhas: {info['falhas']}"


def sicorprobe():
    """Testa quais $select o SICOR aceita (diagnóstico)."""
    f = "AnoEmissao eq '2025' and MesEmissao eq '03'"
    testes = [("CusteioInvestimentoComercialIndustrialSemFiltros", "codMunicIbge,AnoEmissao,cdPrograma,Atividade,VlCusteio"),
              ("CusteioInvestimentoComercialIndustrialSemFiltros", "codMunicIbge,cdEstado,AnoEmissao,VlCusteio"),
              ("CusteioInvestimentoComercialIndustrialSemFiltros", "codMunicIbge,AnoEmissao,MesEmissao,cdPrograma,Atividade,QtdCusteio,VlCusteio,QtdInvestimento,VlInvestimento,QtdComercializacao,VlComercializacao,QtdIndustrializacao,VlIndustrializacao,AreaCusteio,AreaInvestimento"),
              ("CusteioInvestimentoComercialIndustrialSemFiltros", None),
              ("ProgramaSubprogramaRegiaoUF", "nomeUF,AnoEmissao,MesEmissao,cdPrograma,nomePrograma,Atividade,VlCusteio"),
              ("ProgramaSubprogramaRegiaoUF", "cdEstado,AnoEmissao,cdPrograma,nomePrograma,VlCusteio"),
              ("ProgramaSubprogramaRegiaoUF", None)]
    for rec, sel in testes:
        for skip in (0, 40000):
            t0 = time.time()
            u = f"{OLINDA}/{rec}?$format=json&$top=2&$skip={skip}&$filter={f}" + (f"&$select={sel}" if sel else "")
            try:
                r = requests.get(u, headers=UA, timeout=300)
                v = r.json()["value"] if r.status_code == 200 else r.text[:120]
            except Exception as e:  # noqa: BLE001
                v, r = repr(e)[:150], None
            print("TESTE", rec[:20], sel, skip, getattr(r, "status_code", None), str(v)[:400], f"{time.time() - t0:.1f}s", flush=True)
    return OLINDA, 0, "probe"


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
    # PAM 5457: área plantada (8331), área colhida (216), valor da produção (215) — total das lavouras (c782 = 0)
    df = sidra("t/5457/n6/all/v/8331,216,215/p/2024,2025/c782/0")
    d = tidy(df); d.to_csv(OUT / "pam_total.csv", index=False); feitos["pam_total"] = len(d)
    print(d.groupby(["ano", "var"]).valor.apply(lambda s: pd.to_numeric(s, errors="coerce").sum()), flush=True)
    # PAM 5457 por produto, 2025: valor (215), uma variável por consulta (limite de 100 mil valores)
    out = []
    for v in (215,):
        df = sidra_uf("t/5457/{n6}/v/%d/p/2025/c782/allxt" % v)
        d = tidy(df, "Produto"); d = d[pd.to_numeric(d.valor, errors="coerce") > 0]; out.append(d)
    d = pd.concat(out); d.to_csv(OUT / "pam_produtos_2025.csv.gz", index=False, compression="gzip"); feitos["pam_produtos"] = len(d)
    # PPM 74: produção de origem animal, valor (215)
    df = sidra("t/74/n6/all/v/215/p/2024,2025/c80/all")
    d = tidy(df, "Tipo de produto"); d.to_csv(OUT / "ppm_origem_animal.csv", index=False); feitos["ppm74"] = len(d)
    print(d.groupby(["ano", "cat"]).valor.apply(lambda s: pd.to_numeric(s, errors="coerce").sum()), flush=True)
    # totais Brasil para conferência
    for t, extra in [("5457", "v/8331,216,215/p/2025/c782/0"), ("74", "v/215/p/2025/c80/all"), ("3940", "v/215/p/2025"),
                     ("291", "v/143/p/2025"), ("289", "v/145/p/2025")]:
        df = sidra(f"t/{t}/n1/all/{extra}")
        df.to_csv(OUT / f"brasil_{t}.csv", index=False)
        print(t, df.to_string()[:1500], flush=True)
    print(feitos, flush=True)
    return f"{SIDRA}/t/5457,74", sum(feitos.values()), "PAM 2025 (5457), PPM 2025 (74)"


def sidra2023():
    """Valor da produção de 2023 (mesmo ano do PIB municipal mais recente) para a razão valor da produção / PIB."""
    out = []
    for t, extra, nome in [("5457", "v/215/p/2023/c782/0", "pam"), ("74", "v/215/p/2023/c80/0", "ppm_animal"),
                           ("3940", "v/215/p/2023", "aquicultura"), ("291", "v/143/p/2023", "silvicultura"),
                           ("289", "v/145/p/2023", "extracao")]:
        d = tidy(sidra(f"t/{t}/n6/all/{extra}")); d["tipo"] = nome; out.append(d)
        b = sidra(f"t/{t}/n1/all/{extra}")
        print(nome, "Brasil:", b["Valor"].tolist(), "soma municípios:", pd.to_numeric(d.valor, errors="coerce").sum(), flush=True)
    d = pd.concat(out); d.to_csv(OUT / "valor_producao_2023.csv", index=False)
    return f"{SIDRA}/t/5457,74,3940,291,289", len(d), "PAM/PPM/PEVS 2023"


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


PSR_DIRETO = [("PSR 2021-2025", "https://dados.agricultura.gov.br/dataset/baefdc68-9bad-4204-83e8-f2888b79ab48/resource/"
                                "685be178-e946-4956-820e-27c10e40305d/download/sisser_apolices_2021_2025.csv"),
              ("PSR 2026-2030", "https://dados.agricultura.gov.br/dataset/baefdc68-9bad-4204-83e8-f2888b79ab48/resource/"
                                "ff8e07b8-3e37-46c3-bab9-54687c993d03/download/sisser_apolices_2026_2030.csv"),
              ("Base Indenizadas 2006-2025", "https://dados.agricultura.gov.br/dataset/baefdc68-9bad-4204-83e8-f2888b79ab48/resource/"
                                             "23306c84-5f54-49b5-bd70-16ab261f2ba6/download/base_indenizadas_2006-2025.csv")]


def baixar(u):
    dest = TMP / re.sub(r"[^\w.]", "_", u.rsplit("/", 1)[1])
    for i in range(3):
        try:
            with requests.get(u, headers=UA, timeout=1800, stream=True) as r, open(dest, "wb") as f:
                r.raise_for_status()
                for ch in r.iter_content(1 << 20):
                    f.write(ch)
            return dest
        except Exception as e:  # noqa: BLE001
            print("  tentativa", i, repr(e)[:200], flush=True)
            time.sleep(20)
    raise RuntimeError(f"falhou {u}")


def ler_csv(dest):
    head = dest.open("rb").read(200000)
    enc = "utf-8" if b"\xc3" in head else "latin-1"
    sep = ";" if head[:3000].count(b";") > head[:3000].count(b",") else ","
    return pd.read_csv(dest, sep=sep, encoding=enc, dtype=str, low_memory=False, on_bad_lines="warn")


def numero(x):
    x = x.fillna("").astype(str).str.strip()
    v = pd.to_numeric(x, errors="coerce")
    alt = pd.to_numeric(x.str.replace(".", "", regex=False).str.replace(",", ".", regex=False), errors="coerce")
    return v.where(v.notna(), alt)


def psr():
    try:
        pk = get(CKAN, timeout=120, tries=2).json()["result"]
        res = [(r.get("name") or "", r["url"]) for r in pk["resources"]]
        print(json.dumps(res, ensure_ascii=False, indent=1), flush=True)
    except Exception as e:  # noqa: BLE001
        print("CKAN indisponível, usando URLs diretas:", repr(e)[:200], flush=True)
        res = PSR_DIRETO
    apol = [(n, u) for n, u in res if re.search(r"PSR 2021-2025|PSR 2026", n) and u.endswith(".csv")] or PSR_DIRETO[:2]
    inden = [(n, u) for n, u in res if "ndeniz" in n and u.endswith(".csv")][:1] or PSR_DIRETO[2:]
    aggs, culturas = [], []
    for n, u in apol:
        dest = baixar(u)
        print(n, u, dest.stat().st_size, flush=True)
        df = ler_csv(dest)
        dest.unlink()
        df = df[df["ANO_APOLICE"].isin(["2025", "2026"])]
        d = pd.DataFrame({"uf": df["SG_UF_PROPRIEDADE"].str.strip(), "municipio": df["NM_MUNICIPIO_PROPRIEDADE"].str.strip(),
                          "ano": df["ANO_APOLICE"], "area_ha": numero(df["NR_AREA_TOTAL"]), "premio": numero(df["VL_PREMIO_LIQUIDO"]),
                          "subvencao": numero(df["VL_SUBVENCAO_FEDERAL"]), "lim_garantia": numero(df["VL_LIMITE_GARANTIA"])})
        d["apolices"] = 1
        aggs.append(d.groupby(["uf", "municipio", "ano"], dropna=False).sum(numeric_only=True).reset_index())
        c = df.assign(sub=numero(df["VL_SUBVENCAO_FEDERAL"]), area=numero(df["NR_AREA_TOTAL"]))
        culturas.append(c.groupby(["ANO_APOLICE", "NM_CULTURA_GLOBAL"]).agg(apolices=("sub", "size"), subvencao=("sub", "sum"),
                                                                             area_ha=("area", "sum")).reset_index())
        print(n, "anos 2025–2026:", len(df), flush=True)
    g = pd.concat(aggs).groupby(["uf", "municipio", "ano"], dropna=False).sum().reset_index()
    g.to_csv(OUT / "psr_mun.csv", index=False)
    pd.concat(culturas).to_csv(OUT / "psr_culturas.csv", index=False)
    print(g.groupby("ano").sum(numeric_only=True).to_string(), flush=True)
    # indenizações pagas (base separada)
    for n, u in inden:
        try:
            dest = baixar(u)
            df = ler_csv(dest); dest.unlink()
            print("indenizadas", df.columns.tolist(), df.shape, flush=True)
            print(df.head(3).T.to_string(), flush=True)
            nc = {norm(c): c for c in df.columns}
            cano = next((c for k, c in nc.items() if k.startswith("ano")), None)
            cuf = next((c for k, c in nc.items() if k.startswith("sguf")), None)
            cmu = next((c for k, c in nc.items() if k.startswith("nmmunicipio")), None)
            cval = next((c for k, c in nc.items() if "indeniz" in k and k.startswith("vl")), None)
            print("indenizadas colunas", cano, cuf, cmu, cval, flush=True)
            d = pd.DataFrame({"uf": df[cuf].str.strip(), "municipio": df[cmu].str.strip(), "ano": df[cano].astype(str).str[:4],
                              "indenizacao": numero(df[cval])})
            d = d[d.ano.isin(["2024", "2025", "2026"])]
            d["sinistros"] = 1
            gi = d.groupby(["uf", "municipio", "ano"]).sum(numeric_only=True).reset_index()
            gi.to_csv(OUT / "psr_indenizacoes_mun.csv", index=False)
            print(gi.groupby("ano").sum(numeric_only=True), flush=True)
        except Exception as e:  # noqa: BLE001
            print("indenizadas falhou", repr(e)[:400], flush=True)
    return "; ".join(u for _, u in apol), len(g), "PSR apólices 2025–2026 (SISSER/MAPA)"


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
