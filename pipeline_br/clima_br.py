"""Brasil: desastres, população em áreas de risco e anomalias de chuva e temperatura (tools/coleta_clima2.py → raw_clima2/).

Tudo aqui é DESCRITIVO: contagens, somas, razões por habitante e diferenças em relação à normal climatológica.
Nenhum índice próprio, peso, modelo ou previsão. Os índices do AdaptaBrasil entram como dado oficial do MCTI, citados.

Blocos (cada um só roda se o arquivo coletado existir):
  1. Atlas Digital de Desastres no Brasil (MIDR/S2iD), 2013–2025: ocorrências, reconhecimentos federais, tipos,
     danos humanos e prejuízos em R$ por município.
  2. População em áreas de risco: IBGE/Cemaden 2010 (BATER) e a lista de municípios mais suscetíveis da Casa Civil
     (Nota Técnica 1/2023, base 2022, e complemento da NT 1/2025, base 2024), com pessoas em áreas mapeadas.
  3. Municípios monitorados pelo Cemaden (lista de 2021 + 95 incluídos em 2024).
  4. AdaptaBrasil (MCTI): índices municipais de risco publicados pelo próprio sistema.
  5. Chuva (CHIRPS v3.0, 0,25°) e temperatura (NOAA CPC, 0,5°) de 2024, 2025 e 2026 (jan–nov) vs. normal 1991–2020.
Detalhes e fórmulas: docs/metodologia/clima.md.
"""

from __future__ import annotations

import hashlib
import json
import math
import pickle
import re
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import Albers, MapProj  # noqa: E402

RC, WEB = ROOT / "raw_clima2", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
P = W["proj"]
proj = MapProj(Albers(**P["albers"]), P["min_x"], P["max_y"], P["margin"])
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_clima2.py"
DOC = "docs/metodologia/clima.md"
GROUP = "clima"

# --- parcelas município → hex (as mesmas do econ_br/ambiente_br) ---------------------------------------------------
tot = defaultdict(int)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
cdoc = json.load(open(WEB / "counties.json"))
ci = {k: j for j, k in enumerate(cdoc["columns"])}
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
known = {r[ci["geoid"]] for r in cdoc["rows"]}
POP22 = {r[ci["geoid"]]: r[ci["pop_censo2022"]] for r in cdoc["rows"] if r[ci["pop_censo2022"]]}
NAME = {r[ci["geoid"]]: (r[ci["name"]], r[ci["state"]]) for r in cdoc["rows"]}
SEAT = {r[ci["geoid"]]: r[ci["cell"]] for r in cdoc["rows"]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    """num/den por hex, só com os municípios presentes em num (os demais ficam sem dado, não zero)."""
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def mean_lens(vals: dict, digits=2):
    """Média dos valores municipais no hex, ponderada pela parte da área de cada município que cai no hex."""
    return ratio_lens(vals, {k: 1.0 for k in vals}, digits=digits)


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fileinfo(path: Path, url):
    return {"file": path.name, "url": url, "retrieved": "2026-12-21", "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


def report(path: Path):
    return json.load(open(path)) if path.exists() else {}


cols, fields, lenses, NEW = {}, [], [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source,
                   "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    if scale == "log":
        d = [max(d[0], 0.01), d[1]]
    L = {"id": id_, "group": GROUP, "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


def norm(s: str) -> str:
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]", "", s)


BYNAME = {(norm(n), uf): g for g, (n, uf) in NAME.items()}
CHECKS = []  # conferências contra totais oficiais, gravadas em web/data/clima_checks.json

# ======================================================================================================== 1. Atlas
ATLAS = RC / "atlas" / "atlas_2013.csv.gz"
Y0, Y1 = 2013, 2025
TIPOS = {  # agrupamento descritivo das tipologias do Atlas (COBRADE), ver docs/metodologia/clima.md
    "seca": ("Seca e estiagem", ["Estiagem e Seca"]),
    "inundacao": ("Inundações, enxurradas e alagamentos", ["Inundações", "Enxurradas", "Alagamentos"]),
    "deslizamento": ("Movimentos de massa (deslizamentos)", ["Movimento de Massa"]),
    "tempestade": ("Tempestades (chuvas intensas, vendavais, granizo, tornados)",
                   ["Chuvas Intensas", "Vendavais e Ciclones", "Granizo", "Tornado"]),
}
if ATLAS.exists():
    rep = report(RC / "atlas" / "coleta.json").get("atlas", {})
    use = ["Protocolo_S2iD", "Cod_IBGE_Mun", "Data_Evento", "descricao_tipologia", "grupo_de_desastre", "Status",
           "DH_MORTOS", "DH_DESABRIGADOS", "DH_DESALOJADOS", "DM_total_danos_materiais", "PEPL_total_publico",
           "PEPR_total_privado"]
    at = pd.read_csv(ATLAS, dtype=str, usecols=lambda c: c in use)
    at["ano"] = pd.to_datetime(at["Data_Evento"], dayfirst=True, errors="coerce").dt.year
    n_2026 = int((at["ano"] == 2026).sum())
    at = at[(at["ano"] >= Y0) & (at["ano"] <= Y1)]
    for c in use[6:]:
        at[c] = pd.to_numeric(at[c], errors="coerce").fillna(0.0)
    at["cod"] = at["Cod_IBGE_Mun"].str.extract(r"(\d{7})")[0]
    fora = int((~at["cod"].isin(known)).sum())
    at = at[at["cod"].isin(known)]
    at["rec"] = at["Status"].eq("Reconhecido")
    at["desab"] = at["DH_DESABRIGADOS"] + at["DH_DESALOJADOS"]
    at["prej"] = at["DM_total_danos_materiais"] + at["PEPL_total_publico"] + at["PEPR_total_privado"]
    zero = {c: 0.0 for c in known}  # município sem registro no Atlas = 0 ocorrências (o Atlas cobre todo o país)
    g = at.groupby("cod")
    n_all = zero | g.size().astype(float).to_dict()
    n_rec = zero | g["rec"].sum().astype(float).to_dict()
    mortos = zero | g["DH_MORTOS"].sum().to_dict()
    desab = zero | g["desab"].sum().to_dict()
    prej = zero | g["prej"].sum().round(0).to_dict()
    per = f"{Y0}–{Y1}"
    add_col("desastres_registros", f"Desastres registrados ({per})", "int", "ocorrências", "midr_atlas",
            f"Número de ocorrências de desastre registradas no S2iD com data do evento entre {Y0} e {Y1}, "
            "reconhecidas ou não pelo governo federal (Atlas Digital de Desastres).", n_all, "bad")
    add_col("desastres_reconhecidos", f"Reconhecimentos federais de emergência/calamidade ({per})", "int", "reconhecimentos",
            "midr_atlas", f"Ocorrências de {Y0} a {Y1} com situação de emergência ou estado de calamidade pública "
            "reconhecido pelo governo federal (Status = Reconhecido no Atlas).", n_rec, "bad")
    for k, (lab, tips) in TIPOS.items():
        sub = at[at["descricao_tipologia"].isin(tips)]
        v = zero | sub.groupby("cod").size().astype(float).to_dict()
        add_col(f"desastres_{k}", f"Ocorrências: {lab.lower()} ({per})", "int", "ocorrências", "midr_atlas",
                f"Ocorrências registradas de {Y0} a {Y1} nas tipologias do Atlas: {', '.join(tips)}.", v, "bad")
        cols[f"_n_{k}"] = v
    add_col("desastres_mortos", f"Óbitos em desastres ({per})", "int", "pessoas", "midr_atlas",
            f"Soma dos óbitos informados nos registros de {Y0} a {Y1}.", mortos, "bad")
    add_col("desastres_desabrigados", f"Desabrigados + desalojados ({per})", "int", "pessoas", "midr_atlas",
            f"Soma de desabrigados e desalojados informados nos registros de {Y0} a {Y1} (a mesma pessoa pode "
            "aparecer em mais de um evento).", desab, "bad")
    add_col("desastres_prejuizo", f"Danos materiais e prejuízos informados ({per})", "money", "R$", "midr_atlas",
            f"Danos materiais + prejuízos econômicos públicos + privados informados nos registros de {Y0} a {Y1}, "
            "somados em R$ como publicados no banco do Atlas (sem deflacionar).", prej, "bad")
    pc = {c: round(prej[c] / POP22[c], 2) for c in prej if POP22.get(c)}
    add_col("desastres_prejuizo_hab", f"Danos e prejuízos por habitante ({per})", "money", "R$ por habitante",
            "midr_atlas", f"Danos e prejuízos informados de {Y0} a {Y1} ÷ população do Censo 2022 (ano no meio do período).",
            pc, "bad")

    add_lens("desastres_reconhecidos", f"Emergências reconhecidas ({per})", "🚨", "l-disasters", "reconhecimentos",
             "float", "disasters", "bad", "midr_atlas",
             f"Quantas vezes o município teve situação de emergência ou calamidade reconhecida pelo governo federal "
             f"entre {Y0} e {Y1}. No hex, média dos municípios ponderada pela área.", mean_lens(n_rec, 1),
             note="Reconhecimento depende de o município pedir e comprovar; mede a resposta oficial, não só o evento.")
    ICON = {"seca": "☀️", "inundacao": "🌊", "deslizamento": "⛰️", "tempestade": "⛈️"}
    for k, (lab, tips) in TIPOS.items():
        add_lens(f"desastres_{k}", f"{lab.split(' (')[0]} ({per})", ICON[k], "l-disasters", "ocorrências", "float",
                 "disasters", "bad", "midr_atlas",
                 f"Ocorrências registradas no S2iD de {Y0} a {Y1} nas tipologias {', '.join(tips)}. "
                 "No hex, média dos municípios ponderada pela área.", mean_lens(cols[f"_n_{k}"], 1))
    add_lens("desastres_prejuizo_hab", f"Danos e prejuízos por habitante ({per})", "💸", "l-disasters",
             "R$ por habitante", "money", "disasters", "bad", "midr_atlas",
             f"Danos materiais e prejuízos (públicos e privados) informados nos registros de {Y0} a {Y1} ÷ população "
             "do Censo 2022. Valores somados como publicados, sem correção pela inflação.",
             ratio_lens({c: v for c, v in prej.items() if v > 0}, POP22, digits=1), scale="log",
             note="Valores declarados pelos municípios nos formulários (FIDE); hexes sem prejuízo informado ficam sem cor.")
    add_lens("desastres_desabrigados", f"Desabrigados e desalojados ({per})", "🏚️", "l-disasters", "por mil hab.",
             "float", "disasters", "bad", "midr_atlas",
             f"Desabrigados + desalojados somados de {Y0} a {Y1} por mil habitantes (Censo 2022).",
             ratio_lens({c: v for c, v in desab.items() if v > 0}, POP22, scale=1000, digits=2), scale="log",
             note="Soma de eventos: quem foi atingido duas vezes conta duas vezes.")
    for c in [k for k in cols if k.startswith("_n_")]:
        del cols[c]
    tot_br = {"registros": int(len(at)), "reconhecidos": int(at["rec"].sum()), "mortos": int(at["DH_MORTOS"].sum()),
              "desab": int(at["desab"].sum()), "prejuizo_bi": round(at["prej"].sum() / 1e9, 2)}
    tot_mun = {"registros": int(sum(n_all.values())), "reconhecidos": int(sum(n_rec.values())),
               "mortos": int(sum(mortos.values())), "desab": int(sum(desab.values())),
               "prejuizo_bi": round(sum(prej.values()) / 1e9, 2)}
    CHECKS.append({"item": f"Atlas {per}: soma das colunas municipais = total do banco",
                   "banco": tot_br, "colunas": tot_mun, "ok": tot_br == tot_mun,
                   "registros_fora_da_malha": fora, "registros_2026_excluidos": n_2026})
    NEW.append({"id": "midr_atlas", "title": f"Atlas Digital de Desastres no Brasil ({per})",
                "publisher": "Ministério da Integração e do Desenvolvimento Regional (MIDR), Defesa Civil Nacional / S2iD",
                "homepage": "https://atlasdigital.mdr.gov.br/", "license": "Dados públicos",
                "vintage": rep.get("edicao", "BD v1.1 de 06/08/2026 (1991–2025)"),
                "description": "Banco consolidado do Atlas Digital de Desastres (registros do S2iD com danos humanos, danos "
                               f"materiais e prejuízos). Usamos os eventos de {Y0} a {Y1}, contados e somados por município. "
                               + ("O banco publicado vai até 2025; 2026 ainda não está consolidado. " if n_2026 == 0 else
                                  f"2026 ainda não está consolidado no Atlas ({n_2026} registros parciais, fora das contas). ")
                               + f"Metodologia: {DOC}. Coleta: {WF}.",
                "used_for": ["Lentes e colunas de desastres"],
                "files": [fileinfo(ATLAS, rep.get("url", "https://atlasdigital.mdr.gov.br/"))]})
    print(f"Atlas {per}: {tot_mun}")

# ================================================================================ 2a. População em áreas de risco 2010
BATER = RC / "risco" / "PARBR2018_VariaveisMorador.xlsx"
if BATER.exists():
    b = pd.read_excel(BATER, sheet_name="SQL Results", dtype=str)
    b["cod"] = b["COD_BATER"].str[:7]
    # 2 códigos BATER têm o dígito verificador diferente do da malha (2301308 → 2301307, 2409102 → 2409100):
    # casa pelos 6 primeiros dígitos quando há um único município com eles
    by6 = defaultdict(list)
    for k in known:
        by6[k[:6]].append(k)
    b["cod"] = [c if c in known or len(by6[c[:6]]) != 1 else by6[c[:6]][0] for c in b["cod"]]
    b["M004"] = pd.to_numeric(b["M004"], errors="coerce").fillna(0)
    mor = b.groupby("cod")["M004"].sum().to_dict()
    mor = {c: float(v) for c, v in mor.items() if c in known}
    add_col("risco_moradores_2010", "Moradores em áreas de risco (2010)", "int", "pessoas", "ibge_risco",
            "Moradores em domicílios particulares permanentes dentro das áreas de risco de deslizamento, inundação e "
            "enxurrada mapeadas pelo Cemaden, segundo o Censo 2010 (IBGE, base territorial BATER). Só os 872 municípios "
            "monitorados na época; os demais ficam sem dado.", mor, "bad")
    p10f = RC / "pop" / "pop2010.csv"
    if p10f.exists():
        p10 = pd.read_csv(p10f, dtype={"cod": str})
        P10 = {c: float(v) for c, v in zip(p10["cod"], pd.to_numeric(p10["pop2010"], errors="coerce")) if v == v and v > 0}
        sh = {c: round(min(1.0, mor[c] / P10[c]), 4) for c in mor if P10.get(c)}
        add_col("risco_pct_2010", "Parte da população em áreas de risco (2010)", "pct", "da população", "ibge_risco",
                "Moradores em áreas de risco ÷ população residente do Censo 2010.", sh, "bad")
        add_lens("risco_pop_2010", "População em áreas de risco (2010)", "🏘️", "l-disasters", "da população", "pct",
                 "disasters", "bad", "ibge_risco",
                 "Parte dos moradores que vivia em áreas de risco de deslizamento, inundação ou enxurrada mapeadas pelo "
                 "Cemaden (Censo 2010, IBGE). Só municípios monitorados na época têm valor.",
                 ratio_lens(mor, P10, digits=4),
                 note="Recorte de 2010: o IBGE ainda não publicou a versão com o Censo 2022.")
    CHECKS.append({"item": "IBGE/Cemaden 2010: moradores em áreas de risco", "soma": int(sum(mor.values())),
                   "municipios": len(mor), "soma_planilha": int(b["M004"].sum()), "referencia_ibge": "8.270.127 moradores em 872 municípios (publicação de 2018)"})
    NEW.append({"id": "ibge_risco", "title": "População em áreas de risco no Brasil (Censo 2010)",
                "publisher": "IBGE e Cemaden", "license": "Dados públicos", "vintage": "Censo 2010 (publicado em 2018)",
                "homepage": "https://www.ibge.gov.br/geociencias/organizacao-do-territorio/tipologias-do-territorio/21538-populacao-em-areas-de-risco-no-brasil.html",
                "description": "Tabela de variáveis dos moradores por polígono da Base Territorial Estatística de Áreas de Risco "
                               "(BATER); somamos os moradores (variável M004) pelos 7 primeiros dígitos do código BATER "
                               "(código do município). Denominador: população residente do Censo 2010 (SIDRA, tabela 1378). "
                               f"Coleta: {WF}.",
                "used_for": ["Lente e colunas de população em áreas de risco (2010)"],
                "files": [fileinfo(BATER, "https://geoftp.ibge.gov.br/organizacao_do_territorio/tipologias_do_territorio/populacao_em_areas_de_risco_no_brasil/Tabelas/PARBR2018_VariaveisMorador.xlsx")]
                + ([fileinfo(p10f, "https://servicodados.ibge.gov.br/api/v3/agregados/1378/periodos/2010/variaveis/93?localidades=N6[all]")] if p10f.exists() else [])})
    print(f"BATER 2010: {sum(mor.values()):,.0f} moradores em {len(mor)} municípios")


# ====================================================== 2b. Municípios mais suscetíveis (Casa Civil 2023 e 2025, base 2022/2024)
def parse_lista(path: Path):
    """Linhas das tabelas extraídas do PDF: item|código|UF|município|população|pessoas em áreas de risco|tipos.
    Células com quebra de linha viram linhas soltas (sem '|'), que são juntadas à anterior."""
    rows, cur = [], None
    for ln in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if ln.startswith("==="):
            cur = None
            continue
        m = re.match(r"^\d+\|(\d{7})\|([A-Z]{2})\|([^|]*)\|([\d.\-‐ ]*)\|([\d.\-‐ ]*)\|(.*)$", ln)
        if m:
            cur = {"cod": m[1], "uf": m[2], "nome": m[3], "pop": m[4], "pessoas": m[5], "tipos": m[6]}
            rows.append(cur)
        elif (m := re.match(r"^(?:\d+ )?(\d{7}) ([A-Z]{2}) (.+?) ([\d.]+) ([\d.]+|-|‐)\s*(.*)$", ln)):
            cur = {"cod": m[1], "uf": m[2], "nome": m[3], "pop": m[4], "pessoas": m[5], "tipos": m[6], "_txt": True}
            rows.append(cur)
        elif cur is not None and "|" not in ln and re.fullmatch(r"[A-Za-zçãéíóú ]+", ln.strip() or "x"):
            cur["tipos"] += " " + ln.strip()
    if path.name.startswith("casacivil"):
        # item 22 do Anexo I da NT 1/2025: a marca d'água do PDF embaralha a linha na extração; valores lidos no PDF
        rows.append({"cod": "3104809", "uf": "MG", "nome": "Augusto de Lima", "pop": "4.538", "pessoas": "-",
                     "tipos": "Enxurrada Inundação", "_txt": True})
    df = pd.DataFrame(rows)
    df["_txt"] = df.get("_txt", False) == True  # noqa: E712  (linhas da tabela têm prioridade sobre o texto)
    df = df.sort_values("_txt", kind="stable").drop_duplicates("cod").drop(columns="_txt")
    for c in ("pop", "pessoas"):
        df[c] = pd.to_numeric(df[c].str.replace(r"[.\s]", "", regex=True).str.replace("‐", "-"), errors="coerce")
    df["tipos"] = df["tipos"].str.replace("|", " ")
    return df


L23, L25 = RC / "midr_prioritarios_2024.txt", RC / "casacivil_suscetiveis_2025.txt"
if L23.exists():
    rep = report(RC / "coleta.json").get("cemaden", {}).get("arquivos", {})
    a = parse_lista(L23).assign(lista="NT 1/2023 (base 2022)")
    parts = [a]
    if L25.exists():
        parts.append(parse_lista(L25).assign(lista="NT 1/2025 (base 2024)"))
    lst = pd.concat(parts).drop_duplicates("cod")
    lst = lst[lst["cod"].isin(known)]
    flag = {c: "não" for c in known} | {c: l for c, l in zip(lst["cod"], lst["lista"])}
    pess = {c: float(v) for c, v in zip(lst["cod"], lst["pessoas"]) if v == v}
    for c in lst["cod"]:
        pess.setdefault(c, 0.0)  # "-" no anexo = nenhuma pessoa em área mapeada (ou sem mapeamento integrado)
    tip = {}
    for c, t in zip(lst["cod"], lst["tipos"]):
        tip[c] = ", ".join(x for x in ["Deslizamento", "Enxurrada", "Inundação"] if x in str(t))
    popl = {c: float(v) for c, v in zip(lst["cod"], lst["pop"]) if v == v and v > 0}
    add_col("suscetivel_lista", "Lista federal de municípios mais suscetíveis a desastres", "text", "", "casacivil_suscetiveis",
            "Se o município está na lista da Casa Civil de municípios mais suscetíveis a deslizamentos, enxurradas e "
            "inundações, priorizados nas ações da União (NT 1/2023, 1.942 municípios, base 2022; complemento da NT 1/2025, "
            "153 municípios, base 2024).", flag)
    add_col("suscetivel_tipos", "Tipos de risco geo-hidrológico (lista federal)", "text", "", "casacivil_suscetiveis",
            "Tipos de risco indicados no anexo da nota técnica para o município.", tip)
    add_col("risco_pessoas_mapeadas", "Pessoas em áreas mapeadas de risco geo-hidrológico", "int", "pessoas",
            "casacivil_suscetiveis", "Pessoas em áreas mapeadas com risco de deslizamento, enxurrada ou inundação, como "
            "informado no anexo da nota técnica (mapeamentos do SGB/CPRM, IPT e estados). '-' no anexo vira 0.", pess, "bad")
    shr = {c: round(min(1.0, pess[c] / popl[c]), 4) for c in pess if popl.get(c)}
    add_col("risco_pct_mapeadas", "Parte da população em áreas mapeadas de risco (base 2022)", "pct", "da população",
            "casacivil_suscetiveis", "Pessoas em áreas mapeadas de risco ÷ população do Censo 2022 informada no anexo.", shr, "bad")
    add_lens("risco_pop_2022", "População em áreas mapeadas de risco (lista federal)", "🏘️", "l-disasters", "da população",
             "pct", "disasters", "bad", "casacivil_suscetiveis",
             "Parte da população dos municípios da lista federal de suscetíveis (Casa Civil, base 2022/2024) que vive em "
             "áreas mapeadas com risco de deslizamento, enxurrada ou inundação. Municípios fora da lista ficam sem cor.",
             ratio_lens(pess, popl, digits=4),
             note="Depende de haver mapeamento de risco integrado à base federal: zero pode significar 'não mapeado'.")
    s23 = int(a["pessoas"].fillna(0).sum())
    CHECKS.append({"item": "Lista Casa Civil NT 1/2023: municípios e pessoas em áreas de risco",
                   "municipios": int(len(a)), "pessoas": s23, "referencia": "1.942 municípios; 8.904.136 pessoas (Tabela 2 da NT 1/2025)",
                   "ok": len(a) == 1942 and s23 == 8904136})
    if L25.exists():
        b25 = parts[1]
        CHECKS.append({"item": "Complemento NT 1/2025", "municipios": int(len(b25)), "pessoas": int(b25["pessoas"].fillna(0).sum()),
                       "referencia": "153 municípios; 22.005 pessoas (Tabela 3 da NT 1/2025)",
                       "ok": len(b25) == 153 and int(b25["pessoas"].fillna(0).sum()) == 22005})
    NEW.append({"id": "casacivil_suscetiveis", "title": "Municípios mais suscetíveis a deslizamentos, enxurradas e inundações",
                "publisher": "Casa Civil da Presidência da República (com MIDR, MCidades, Cemaden, SGB/CPRM e ANA)",
                "homepage": "https://www.gov.br/casacivil/pt-br/assuntos/cadastro-de-municipios-suscetiveis-a-eventos-de-enxurradas-e-inundacoes",
                "license": "Dados públicos", "vintage": "NT 1/2023 (base 2022) + NT 1/2025 (base 2024)",
                "description": "Anexos das notas técnicas com a lista de municípios priorizados na gestão de risco, a população "
                               "do Censo 2022 e as pessoas em áreas mapeadas de risco geo-hidrológico; tabelas extraídas do "
                               f"PDF (pdfplumber) no GitHub Actions e conferidas com os totais da nota. Coleta: {WF}.",
                "used_for": ["Lente e colunas da lista federal de municípios suscetíveis"],
                "files": [fileinfo(L23, rep.get("midr_prioritarios_2024", {}).get("url", "")),
                          *([fileinfo(L25, rep.get("casacivil_suscetiveis_2025", {}).get("url", ""))] if L25.exists() else [])]})
    print(f"lista suscetíveis: {len(lst)} municípios, {sum(pess.values()):,.0f} pessoas; NT2023 {len(a)} / {s23:,}")

# ======================================================================================== 3. Monitorados pelo Cemaden
C21, C24 = RC / "cemaden_1038_2021.txt", RC / "cemaden_95_2024.txt"
if C21.exists():
    rep = report(RC / "coleta.json").get("cemaden", {}).get("arquivos", {})
    mon, miss = {}, []
    ALIAS = {"boavistaddoramos": "boavistadoramos", "santamariadojetiba": "santamariadejetiba",  # grafias da lista de 2021
             "saoluizgonzagadomaranhao": "saoluisgonzagadomaranhao", "eldoradodoscarajas": "eldoradodocarajas",
             "saoluisdoparaitinga": "saoluizdoparaitinga"}
    for ln in C21.read_text(encoding="utf-8", errors="ignore").splitlines():
        m = re.match(r"^(.+?)\|([A-Z]{2})$", ln.strip())
        if not m or m[1] == "MUNICÍPIO":
            continue
        k = norm(m[1])
        k = ALIAS.get(k, k)
        g = BYNAME.get((k, m[2]))
        if g is None:  # grafias diferentes: tenta sem preposições/apóstrofos
            cand = [gg for (nn, uf), gg in BYNAME.items() if uf == m[2] and (nn.replace("d", "") == k.replace("d", ""))]
            g = cand[0] if len(cand) == 1 else None
        if g:
            mon[g] = "desde 2021 ou antes"
        else:
            miss.append(f"{m[1]}/{m[2]}")
    n21 = len(mon)
    if C24.exists():
        for ln in C24.read_text(encoding="utf-8", errors="ignore").splitlines():
            m = re.match(r"^(\d{7})\|", ln.strip())
            if m and m[1] in known:
                mon.setdefault(m[1], "incluído em 2024")
    add_col("cemaden_monitorado", "Monitorado pelo Cemaden", "text", "", "cemaden_lista",
            "Se o município está na lista de municípios monitorados pelo Cemaden (lista de 2021 e os 95 incluídos em 2024).",
            {c: "não" for c in known} | mon)
    CHECKS.append({"item": "Cemaden: municípios monitorados", "lista_2021_casados": n21, "nao_casados": miss,
                   "total": len(mon), "referencia": "1.038 (2021) + 95 (2024) = 1.133"})
    NEW.append({"id": "cemaden_lista", "title": "Municípios monitorados pelo Cemaden (2021 + 2024)",
                "publisher": "Centro Nacional de Monitoramento e Alertas de Desastres Naturais (Cemaden/MCTI)",
                "homepage": "https://www.gov.br/cemaden/pt-br/cemaden-amplia-a-lista-de-municipios-monitorados-de-1038-para-1133",
                "license": "Dados públicos", "vintage": "2024",
                "description": "Listas em PDF (nome e UF em 2021; código IBGE em 2024), casadas com a malha por nome normalizado "
                               f"e UF. Coleta: {WF}.", "used_for": ["Coluna de municípios monitorados"],
                "files": [fileinfo(C21, rep.get("cemaden_1038_2021", {}).get("url", "")),
                          *([fileinfo(C24, rep.get("cemaden_95_2024", {}).get("url", ""))] if C24.exists() else [])]})
    print(f"Cemaden: {n21} da lista 2021 casados, {len(miss)} sem par {miss[:10]}, total {len(mon)}")

# ===================================================================================================== 4. AdaptaBrasil
AB = RC / "adaptabrasil.csv"
AB_SEL = {  # indicador: (id da lente, nome, ano)
    2: ("adapta_estresse_hidrico", "Risco de estresse hídrico (AdaptaBrasil)", 2020, "💧"),
    60001: ("adapta_deslizamento", "Risco de deslizamento (AdaptaBrasil)", 2015, "⛰️"),
    60041: ("adapta_inundacao", "Risco de inundações e enxurradas (AdaptaBrasil)", 2015, "🌊"),
    5001: ("adapta_seg_alimentar", "Risco à disponibilidade de alimentos (AdaptaBrasil)", 2017, "🌾"),
}
if AB.exists():
    ab = pd.read_csv(AB, dtype={"geocod_ibge": str})
    rep = report(RC / "coleta.json").get("adapta", {}).get("indicadores", {})
    for ind, (lid, nm, ano, emo) in AB_SEL.items():
        s = ab[ab["indicador"] == ind]
        v = {c: float(x) for c, x in zip(s["geocod_ibge"], s["value"]) if c in known and x == x}
        lab = {c: str(x) for c, x in zip(s["geocod_ibge"], s["rangelabel"]) if c in known}
        add_col(lid, f"{nm} — índice {ano}", "float", "índice (0 a 1)", "adaptabrasil", f"{nm}: índice publicado pelo "
                f"AdaptaBrasil/MCTI para {ano}, de 0 (muito baixo) a 1 (muito alto).", v, "bad")
        add_col(lid + "_classe", f"{nm} — classe {ano}", "text", "", "adaptabrasil", "Classe publicada pelo AdaptaBrasil "
                "(muito baixo, baixo, médio, alto, muito alto).", lab)
        add_lens(lid, f"{nm} ({ano})", emo, "l-disasters", "índice (0 a 1)", "float", "disasters", "bad", "adaptabrasil",
                 f"Índice oficial do AdaptaBrasil (MCTI) para {ano}, de 0 a 1, combinando ameaça, exposição e "
                 "vulnerabilidade segundo a metodologia do próprio sistema. Reproduzido como publicado.",
                 mean_lens(v, 3), domain=[0, 1],
                 note="Índice composto calculado pelo MCTI, não por este projeto.")
    CHECKS.append({"item": "AdaptaBrasil: municípios por indicador",
                   "n": {str(i): int((ab["indicador"] == i).sum()) for i in AB_SEL}})
    NEW.append({"id": "adaptabrasil", "title": "AdaptaBrasil MCTI: índices municipais de risco climático",
                "publisher": "Ministério da Ciência, Tecnologia e Inovação (AdaptaBrasil MCTI)",
                "homepage": "https://adaptabrasil.mcti.gov.br/", "license": "Dados públicos",
                "vintage": "recursos hídricos 2020; desastres geo-hidrológicos 2015; segurança alimentar 2017 (cenário presente)",
                "description": "Valores municipais lidos da API pública do mapa do AdaptaBrasil (mapa-dados) no GitHub Actions. "
                               f"São índices do próprio MCTI, citados sem alteração. Coleta: {WF}.",
                "used_for": ["Lentes e colunas do AdaptaBrasil"],
                "files": [fileinfo(AB, "https://sistema.adaptabrasil.mcti.gov.br/api/mapa-dados/BR/municipio/{id}/{ano}/null/adaptabrasil")]})
    print("AdaptaBrasil:", {i: int((ab["indicador"] == i).sum()) for i in AB_SEL})

# ====================================================================== 5. Chuva (CHIRPS) e temperatura (NOAA CPC)
CPC, CHP = RC / "cpc", RC / "chirps"
MES = ["", "jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
land = [i for i in range(grid.size) if owner[i] >= 0]
_cx = np.array([grid.center(*grid.col_row(i))[0] for i in land])
_cy = np.array([grid.center(*grid.col_row(i))[1] for i in land])
HLON, HLAT = (np.asarray(v) for v in proj.inverse(_cx, _cy))


def grid_to_hex(lat_c, lon_c, vals, digits, max_deg):
    """Valor de grade → hex: média das células cujo centro cai no hex; hex sem célula dentro recebe a célula mais
    próxima do seu centro (até max_deg graus)."""
    out = [None] * grid.size
    ok = np.isfinite(vals)
    lat_c, lon_c, vals = lat_c[ok], lon_c[ok], vals[ok]
    x, y = proj(lon_c, lat_c)
    acc = defaultdict(list)
    for xi, yi, v in zip(np.asarray(x), np.asarray(y), vals):
        c = grid.cell_at(float(xi), float(yi))
        if c >= 0 and owner[c] >= 0:
            acc[c].append(v)
    for c, vs in acc.items():
        out[c] = round(float(np.mean(vs)), digits)
    rest = [j for j, i in enumerate(land) if out[i] is None]
    for k in range(0, len(rest), 1500):
        jj = np.array(rest[k:k + 1500])
        d2 = (HLAT[jj, None] - lat_c[None]) ** 2 + ((HLON[jj, None] - lon_c[None]) * np.cos(np.radians(HLAT[jj, None]))) ** 2
        near, dist = d2.argmin(1), np.sqrt(d2.min(1))
        for j, n, d in zip(jj, near, dist):
            if d <= max_deg:
                out[land[j]] = round(float(vals[n]), digits)
    return out


def at_seat(hexvals):
    return {c: (hexvals[s] if s is not None else None) for c, s in SEAT.items()}


def months_of(last, ano):
    return list(range(1, last[ano] + 1))


def per_label(last, ano):
    return str(ano) if last[ano] == 12 else f"{ano}, jan–{MES[last[ano]]}"


if (CHP / "chirps_normal_mensal_1991_2020.csv.gz").exists():
    rep = report(CHP / "coleta.json").get("chirps", {})
    nm = pd.read_csv(CHP / "chirps_normal_mensal_1991_2020.csv.gz")
    mm = pd.read_csv(CHP / "chirps_mensal_2024.csv.gz")
    nm = nm[nm["anos"] >= 25]  # normal com pelo menos 25 dos 30 anos
    have = mm.groupby(["ano", "mes"]).size()
    last = {int(y): int(max(m for (yy, m) in have.index if yy == y)) for y in sorted(set(mm["ano"]))}
    for ano in sorted(last):
        meses = months_of(last, ano)
        per = per_label(last, ano)
        cur = mm[(mm["ano"] == ano) & mm["mes"].isin(meses)].groupby(["lat", "lon"]).agg(v=("prcp", "sum"), n=("mes", "count"))
        nrm = nm[nm["mes"].isin(meses)].groupby(["lat", "lon"]).agg(v=("prcp_normal", "sum"), n=("mes", "count"))
        j = cur.join(nrm, rsuffix="_n", how="inner")
        j = j[(j["n"] == len(meses)) & (j["n_n"] == len(meses)) & (j["v_n"] >= 10 * len(meses))]  # normal ≥ 10 mm/mês
        pct = (j["v"] / j["v_n"] * 100).to_numpy()
        lat_c = j.index.get_level_values(0).to_numpy()
        lon_c = j.index.get_level_values(1).to_numpy()
        p = grid_to_hex(lat_c, lon_c, pct, 1, 0.3)
        add_lens(f"chuva_anomalia_{ano}", f"Chuva em relação à normal ({per})", "🌧️", "l-disasters", "% da normal",
                 "float", "bachelors", "neutral", "chirps",
                 f"Chuva acumulada em {per} ÷ média dos mesmos meses em 1991–2020, × 100 (CHIRPS v3.0, satélite + "
                 "pluviômetros). 100 = igual à normal; abaixo de 100 = mais seco; acima = mais chuvoso.",
                 p, domain=[40, 160],
                 note="Estimativa em grade de 0,25°: suaviza chuvas muito locais. Tons escuros = mais seco que a normal.")
        add_col(f"chuva_anomalia_{ano}", f"Chuva em relação à normal ({per})", "float", "% da normal 1991–2020",
                "chirps", f"Chuva de {per} ÷ normal 1991–2020 dos mesmos meses × 100 (CHIRPS), no hex da sede do município.",
                at_seat(p))
        pv = [x for x in p if x is not None]
        CHECKS.append({"item": f"CHIRPS {per}: chuva em % da normal", "hexes": len(pv), "celulas": int(len(pct)),
                       "mediana_hex_pct": float(np.median(pv)),
                       "razao_caixa_pct": round(float(j["v"].sum() / j["v_n"].sum() * 100), 1)})
        print(f"CHIRPS {per}: {len(pv)} hexes, mediana {np.median(pv):.0f}% da normal, Brasil {j['v'].sum() / j['v_n'].sum() * 100:.0f}%")
    NEW.append({"id": "chirps", "title": "CHIRPS v3.0: chuva mensal por satélite e pluviômetros (0,05°)",
                "publisher": "Climate Hazards Center, Universidade da Califórnia em Santa Bárbara (UCSB)",
                "homepage": "https://www.chc.ucsb.edu/data/chirps3", "license": "CC BY 4.0",
                "vintage": f"{rep.get('versao', 'v3.0')}, jan/1991 a {rep.get('ultimo_mes', '2026-11')}",
                "description": "Rasters mensais globais do CHIRPS lidos no GitHub Actions, recortados ao Brasil e reduzidos a "
                               "0,25° (média de blocos de 5 × 5 pixels); normal mensal = média 1991–2020 (meses ausentes no "
                               f"servidor: {', '.join(rep.get('faltando', [])) or 'nenhum'}). Metodologia: {DOC}. Coleta: {WF}.",
                "used_for": ["Lentes e colunas de chuva em relação à normal"],
                "files": [fileinfo(CHP / f, rep.get("url", "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/monthly/global/tifs/"))
                          for f in ("chirps_normal_mensal_1991_2020.csv.gz", "chirps_mensal_2024.csv.gz")]})

if (CPC / "cpc_normal_mensal_1991_2020.csv.gz").exists():
    rep = report(CPC / "coleta.json").get("clima", {})
    nm = pd.read_csv(CPC / "cpc_normal_mensal_1991_2020.csv.gz")
    mm = pd.read_csv(CPC / "cpc_mensal_2024.csv.gz")
    last = {int(k): int(v) for k, v in rep.get("ultimo_mes_completo", {"2024": 12, "2025": 12, "2026": 11}).items()}
    nm = nm[nm["anos_tmed"] >= 25]
    for ano in sorted(last):
        meses = months_of(last, ano)
        per = per_label(last, ano)
        cur = mm[(mm["ano"] == ano) & mm["mes"].isin(meses) & (mm["tmed_dias"] >= 25)]
        cur = cur.groupby(["lat", "lon"]).agg(v=("tmed", "mean"), n=("mes", "count"))
        nrm = nm[nm["mes"].isin(meses)].groupby(["lat", "lon"]).agg(v=("tmed_normal", "mean"), n=("mes", "count"))
        j = cur.join(nrm, rsuffix="_n", how="inner")
        j = j[(j["n"] == len(meses)) & (j["n_n"] == len(meses))]
        an = (j["v"] - j["v_n"]).to_numpy()
        t = grid_to_hex(j.index.get_level_values(0).to_numpy(), j.index.get_level_values(1).to_numpy(), an, 2, 0.75)
        add_lens(f"temp_anomalia_{ano}", f"Temperatura em relação à normal ({per})", "🌡️", "l-disasters", "°C",
                 "float", "disasters", "neutral", "noaa_cpc",
                 f"Temperatura média (máx. + mín. ÷ 2) em {per} menos a média dos mesmos meses em 1991–2020 (NOAA CPC, "
                 "estações interpoladas em 0,5°). Positivo = mais quente que a normal.",
                 t, domain=[-1.0, 2.0],
                 note="Escala contínua: os tons escuros são anomalias negativas ou perto de zero. Na Amazônia há poucas estações.")
        add_col(f"temp_anomalia_{ano}", f"Anomalia de temperatura ({per})", "float", "°C vs. 1991–2020", "noaa_cpc",
                f"Temperatura média de {per} menos a normal 1991–2020 dos mesmos meses (NOAA CPC), no hex da sede.", at_seat(t))
        tv = [x for x in t if x is not None]
        CHECKS.append({"item": f"CPC {per}: anomalia de temperatura", "hexes": len(tv), "celulas": int(len(an)),
                       "mediana_hex_c": float(np.median(tv))})
        print(f"CPC {per}: {len(tv)} hexes, mediana {np.median(tv):+.2f} °C")
    NEW.append({"id": "noaa_cpc", "title": "NOAA CPC Global Unified: temperatura máxima e mínima diárias (0,5°)",
                "publisher": "NOAA Climate Prediction Center, distribuído pelo NOAA PSL", "license": "Domínio público (governo dos EUA)",
                "homepage": "https://psl.noaa.gov/data/gridded/data.cpc.globaltemp.html",
                "vintage": f"1991 a 20/12/2026 (último mês completo: {MES[last[max(last)]]}/{max(last)})",
                "description": "Temperaturas máxima e mínima diárias interpoladas de estações, lidas por OPeNDAP no GitHub "
                               "Actions e reduzidas a médias mensais por célula; normal = média 1991–2020 (padrão da OMM, o "
                               "mesmo das Normais do INMET). A chuva do CPC foi coletada mas não usada (ver metodologia). "
                               f"Metodologia: {DOC}. Coleta: {WF}.",
                "used_for": ["Lentes e colunas de anomalia de temperatura"],
                "files": [fileinfo(CPC / f, "https://psl.noaa.gov/thredds/dodsC/Datasets/cpc_global_temp/") for f in
                          ("cpc_normal_mensal_1991_2020.csv.gz", "cpc_mensal_2024.csv.gz")]})

# ================================================================================================= gravar
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == GROUP for g in ld["groups"]):
    ld["groups"].append({"id": GROUP, "name": "Clima e desastres", "icon": "g-hazards"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    vals = cols[f["key"]]
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        cdoc["fields"][j] = f
        for r in cdoc["rows"]:
            r[j] = vals.get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(vals.get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump({"gerado_em": "2026-12-21", "conferencias": CHECKS}, open(WEB / "clima_checks.json", "w"), ensure_ascii=False, indent=1)
print(json.dumps(CHECKS, ensure_ascii=False)[:3000])
print(f"{len(lenses)} lentes, {len(fields)} colunas de municípios, {len(NEW)} fontes")
