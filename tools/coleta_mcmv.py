"""Coleta do Programa Minha Casa, Minha Vida (roda no GitHub Actions).

Fonte oficial: Ministério das Cidades / Secretaria Nacional de Habitação, página "Bases de Dados do Programa Minha Casa,
Minha Vida" (https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/
bases-de-dados-do-programa-minha-casa-minha-vida), a mesma para onde apontam os recursos do conjunto
"dados-do-programa-minha-casa-minha-vida-pmcmv" no portal dadosabertos.cidades.gov.br.

    python tools/coleta_mcmv.py <saida> [alvo ...]

Alvos (independentes):
- pagina:      lê a página oficial e registra os links atuais dos arquivos (os nomes mudam a cada edição trimestral).
- subsidiado:  MCMV Subsidiado (OGU), um registro por empreendimento; grava o CSV original compactado (gz) e
               um agregado município × ano de contratação × modalidade × faixa × situação.
- fgts:        MCMV Financiado com FGTS, dados sintéticos (município × ano × programa); grava o CSV compactado e o agregado.
- analitico:   (opcional) dados analíticos FGTS/FS por contrato: só lê em blocos e agrega por município × ano × faixa.

Se rodar localmente com arquivos já baixados (zip ou csv) em <saida>/entrada/, usa-os em vez da internet.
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
ENTRADA = OUT / "entrada"
REPORT: dict = {}
PAGINA = ("https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/"
          "bases-de-dados-do-programa-minha-casa-minha-vida")
ARQ = "https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/arquivos/"
# links vistos na página em 22/12/2026 (fallback se a leitura da página falhar)
LINKS = {"subsidiado": ARQ + "mcmv_subsidiado_202606302.zip",
         "fgts": ARQ + "mcmv_financ_sintetico_20260724_v2.zip",
         "analitico": "https://www.cidades.gov.br/images/stories/ArquivosSNH/ArquivosZIP/mcmv_financ_analitico_20260724.zip"}


def log(*a):
    print(*a, flush=True)


def get(url, timeout=600, tries=3, **kw):
    last = ""
    for i in range(tries):
        try:
            r = requests.get(url, headers=UA, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            last = f"HTTP {r.status_code}"
        except Exception as e:  # noqa: BLE001
            last = repr(e)
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def norm(s) -> str:
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", s).strip("_")


def pagina():
    html = get(PAGINA, timeout=120).text
    hrefs = sorted(set(re.findall(r'href="([^"]+\.(?:zip|csv|xlsx?|pdf))"', html, flags=re.I)))
    for h in hrefs:
        log("link:", h)
    pats = {"subsidiado": ("mcmv_subsidiado", "dados_abertos_ogu"), "fgts": ("financ_sintetico", "fgts_sintetico"),
            "analitico": ("financ_analitico", "fgts_analitico")}
    for k, ps in pats.items():
        m = sorted((h for h in hrefs if any(p in h.lower() for p in ps)), key=lambda h: re.findall(r"20\d{6}", h) or [""])
        if m:
            LINKS[k] = m[-1]
    upd = re.search(r"Atualizado em\s*</span>\s*<span[^>]*>([^<]+)", html)
    json.dump({"pagina": PAGINA, "links": hrefs, "escolhidos": LINKS, "atualizado": upd.group(1).strip() if upd else None},
              open(OUT / "mcmv_pagina.json", "w"), ensure_ascii=False, indent=1)
    return PAGINA, len(hrefs), upd.group(1).strip() if upd else None


def baixa(alvo) -> tuple[bytes, str]:
    if ENTRADA.exists():
        loc = [p for p in ENTRADA.iterdir() if alvo.split("_")[0][:6] in p.name.lower()
               or (alvo == "fgts" and "sintetico" in p.name.lower())]
        if loc:
            log("arquivo local:", loc[0])
            return loc[0].read_bytes(), loc[0].name
    url = LINKS[alvo]
    b = get(url).content
    log("baixado", url, len(b), "bytes")
    return b, url.rsplit("/", 1)[-1]


def le_csv_bytes(raw: bytes) -> pd.DataFrame:
    for enc in ("utf-8-sig", "latin-1"):
        try:
            txt = raw.decode(enc)
            break
        except UnicodeDecodeError:
            continue
    sep = max([";", ",", "\t", "|"], key=lambda s: txt[:5000].count(s))
    return pd.read_csv(io.StringIO(txt), sep=sep, dtype=str, low_memory=False)


def abre(raw: bytes, name: str) -> tuple[pd.DataFrame, str]:
    if raw[:2] == b"PK" and not name.lower().endswith(("xlsx", "xls")):
        z = zipfile.ZipFile(io.BytesIO(raw))
        log("zip:", [(i.filename, i.file_size) for i in z.infolist()])
        inner = [n for n in z.namelist() if n.lower().endswith((".csv", ".txt", ".xlsx"))]
        n = max(inner, key=lambda n: z.getinfo(n).file_size)
        b = z.read(n)
        return (pd.read_excel(io.BytesIO(b), dtype=str) if n.lower().endswith("xlsx") else le_csv_bytes(b)), n
    if name.lower().endswith(("xlsx", "xls")):
        return pd.read_excel(io.BytesIO(raw), dtype=str), name
    return le_csv_bytes(raw), name


def descreve(df, tag):
    log(f"[{tag}] shape", df.shape)
    log(f"[{tag}] colunas", df.columns.tolist())
    log(df.head(5).T.to_string()[:5000])
    for c in df.columns:
        u = df[c].nunique(dropna=False)
        if u <= 40:
            log(f"[{tag}] {c}: {u} valores", df[c].value_counts(dropna=False).head(40).to_dict())
        else:
            log(f"[{tag}] {c}: {u} valores distintos, ex.", df[c].dropna().head(3).tolist())


def br_num(s: pd.Series) -> pd.Series:
    """Número no formato brasileiro (1.234.567,89) ou simples (45340.11)."""
    s = s.astype(str).str.strip()
    br = s.str.contains(",", regex=False) | s.str.fullmatch(r"\d{1,3}(\.\d{3})+")
    out = s.where(~br, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    return pd.to_numeric(out, errors="coerce")


def grava(df, nome):
    df.to_csv(OUT / f"{nome}.csv.gz", index=False, compression="gzip")
    log("gravado", nome, (OUT / f"{nome}.csv.gz").stat().st_size, "bytes")


def subsidiado():
    raw, name = baixa("subsidiado")
    df, inner = abre(raw, name)
    descreve(df, "subsidiado")
    keep = [c for c in df.columns if not any(k in c for k in ("cnpj", "endereco", "cep", "construtora"))]
    grava(df[keep], "mcmv_subsidiado")
    return LINKS["subsidiado"], len(df), inner


def fgts():
    raw, name = baixa("fgts")
    df, inner = abre(raw, name)
    descreve(df, "fgts")
    c = {norm(x): x for x in df.columns}
    pick = lambda *ps: next((c[k] for k in c if any(p in k for p in ps)), None)  # noqa: E731
    num = lambda col: br_num(df[col])  # noqa: E731
    ano, fx, uf = pick("ano"), pick("faixa"), pick("uf")
    g = pd.DataFrame({"data_referencia": df[pick("data_referencia")], "cod_ibge": df[pick("cod_ibge")], "uf": df[uf],
                      "ano": df[ano], "faixa": df[fx].fillna("sem faixa") if fx else "não informada"})
    for k in ("qtd_uh_financiadas", "vlr_financiamento", "vlr_subsidio"):
        g[k] = num(pick(k))
    agg = g.groupby(["data_referencia", "cod_ibge", "uf", "ano", "faixa"], dropna=False).sum(numeric_only=True).reset_index()
    log("FGTS total UH", agg.qtd_uh_financiadas.sum(), "por ano", agg.groupby("ano").qtd_uh_financiadas.sum().to_dict())
    log("FGTS por faixa", agg.groupby("faixa").qtd_uh_financiadas.sum().to_dict())
    grava(agg, "mcmv_fgts_agg_" + str(agg.data_referencia.iloc[0]).replace("/", "-"))
    grava(df, "mcmv_fgts_sintetico_" + str(df[pick("data_referencia")].iloc[0]).replace("/", "-"))
    return LINKS["fgts"], len(df), inner


def fgts_faixa():
    """Edição de 24/07/2026 do sintético FGTS, a última que traz a coluna de faixa de renda (compatibilidade)."""
    LINKS["fgts"] = FGTS_JUL
    return fgts()


def analitico():
    """Arquivo grande: lê o CSV de dentro do zip em blocos e agrega por município × ano × faixa (somando contratos)."""
    url = LINKS["analitico"]
    tmp = OUT.parent / "_tmp_mcmv.zip"
    with requests.get(url, headers=UA, timeout=1800, stream=True) as r:
        r.raise_for_status()
        with open(tmp, "wb") as f:
            for ch in r.iter_content(1 << 20):
                f.write(ch)
    log("analítico baixado", tmp.stat().st_size)
    z = zipfile.ZipFile(tmp)
    log("zip:", [(i.filename, i.file_size) for i in z.infolist()])
    n = max(z.namelist(), key=lambda n: z.getinfo(n).file_size)
    head = z.open(n).read(20000)
    enc = "utf-8-sig"
    try:
        head.decode(enc)
    except UnicodeDecodeError:
        enc = "latin-1"
    sep = max([";", ",", "\t", "|"], key=lambda s: head.decode(enc, "ignore").count(s))
    parts, total = [], 0
    for i, ch in enumerate(pd.read_csv(z.open(n), sep=sep, dtype=str, encoding=enc, chunksize=500_000)):
        if i == 0:
            descreve(ch.head(20000), "analitico")
        cols = {norm(c): c for c in ch.columns}
        cod = next((cols[c] for c in cols if "ibge" in c), None)
        ano = next((cols[c] for c in cols if "ano" in c.split("_") or "data_assinatura" in c or "dt_assinatura" in c
                    or "dt_contrat" in c or "data_contrat" in c), None)
        fx = next((cols[c] for c in cols if "faixa" in c), None)
        qt = next((cols[c] for c in cols if c.startswith("qtd_uh")), None)
        if cod is None:
            raise RuntimeError(f"sem código IBGE: {list(ch.columns)}")
        g = pd.DataFrame({"cod": ch[cod].str[:7], "ano": ch[ano].str[-4:] if ano and "data" in norm(ano) else (ch[ano] if ano else ""),
                          "faixa": ch[fx] if fx else ""})
        g["contratos"] = 1
        g["qtd_uh"] = pd.to_numeric(ch[qt], errors="coerce") if qt else 1
        if i == 0:
            log("analítico: cod/ano/faixa/qtd =", cod, ano, fx, qt)
        parts.append(g.groupby(["cod", "ano", "faixa"], dropna=False)[["contratos", "qtd_uh"]].sum().reset_index())
        total += len(ch)
    agg = pd.concat(parts).groupby(["cod", "ano", "faixa"], dropna=False)[["contratos", "qtd_uh"]].sum().reset_index()
    log("analítico por faixa", agg.groupby("faixa")[["contratos", "qtd_uh"]].sum().to_dict())
    log("analítico por ano", agg.groupby("ano").qtd_uh.sum().to_dict())
    agg.to_csv(OUT / "mcmv_fgts_analitico_agg.csv.gz", index=False, compression="gzip")
    tmp.unlink()
    return url, total, n


FGTS_JUL = ARQ + "mcmv_financ_sintetico_20260724_v2.zip"
ALVOS = {"pagina": pagina, "subsidiado": subsidiado, "fgts": fgts, "fgts_faixa": fgts_faixa, "analitico": analitico}

if __name__ == "__main__":
    pedidos = [a for a in sys.argv[2:] if a in ALVOS] or ["pagina", "subsidiado", "fgts", "fgts_faixa"]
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
