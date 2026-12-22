"""Brasil: saúde e indicadores sociais coletados das fontes oficiais pelo GitHub Actions (tools/coleta_social.py) em raw_social/.

Óbitos (SIM) e nascidos vivos (SINASC) do DATASUS: mortalidade geral, infantil, homicídios e trânsito; dengue (SINAN);
banda larga fixa (Anatel); Cadastro Único (MDS). Cada bloco só roda se o CSV correspondente existir.
"""

from __future__ import annotations

import csv
import hashlib
import json
import pickle
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF  # noqa: E402
import comum  # noqa: E402

RS, WEB = ROOT / "raw_social", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
GH = "https://raw.githubusercontent.com"

# --- parcelas município → hex (as mesmas do econ_br) ---------------------------------------------------------------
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
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede (coluna cell do counties.json)
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def norm(s: str) -> str:
    s = unicodedata.normalize("NFD", s).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def fileinfo(name, url):
    p = RS / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols = {}   # nova coluna do counties.json → {geoid: valor}
fields = []  # descrição das colunas novas
lenses = []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "recent", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)





# =================================================================================================================
import pandas as pd  # noqa: E402

geo6 = {g[:6]: g for g in pop_mun}
COL = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_social.py"
NEW = []


def by6(codes, vals):
    out = {}
    for c, v in zip(codes, vals):
        g = geo6.get(str(c)[:6])
        if g and v == v:
            out[g] = out.get(g, 0.0) + float(v)
    return out


def fill0(d):
    return {g: d.get(g, 0.0) for g in pop_mun}


# --- 1. Óbitos (SIM) e nascidos vivos (SINASC) -------------------------------------------------------------------
if (RS / "sim_obitos.csv").exists() and (RS / "sinasc_nascidos.csv").exists():
    so = pd.read_csv(RS / "sim_obitos.csv", dtype={"cod6": str})
    sn = pd.read_csv(RS / "sinasc_nascidos.csv", dtype={"cod6": str})
    tot_ob = so.groupby("ano")["obitos"].sum()
    tot_nv = sn.groupby("ano")["nascidos"].sum()
    # ano mais recente com o arquivo completo (o SIM/SINASC do ano corrente sai em partes)
    A = max(a for a in tot_ob.index if tot_ob[a] > 1.2e6 and tot_nv.get(a, 0) > 2.0e6)
    s, n = so[so.ano == A], sn[sn.ano == A]
    ob, inf, hom, tra = (fill0(by6(s.cod6, s[k])) for k in ("obitos", "obitos_infantis", "homicidios", "transito"))
    nv = fill0(by6(n.cod6, n.nascidos))
    # sem linha no SIM = nenhum óbito no ano; mas o município novo não aparece no SIM (e só em parte no SINASC) porque
    # o registro ainda usa os municípios de origem: fica vazio, não zero
    for d in (ob, inf, hom, tra, nv):
        d.pop(comum.MUNICIPIO_NOVO, None)
    print(f"SIM {A}: {sum(ob.values()):,.0f} óbitos, {sum(inf.values()):,.0f} infantis, {sum(hom.values()):,.0f} homicídios; "
          f"SINASC {A}: {sum(nv.values()):,.0f} nascidos; TMI {sum(inf.values())/sum(nv.values())*1000:.1f}")
    add_col(f"obitos_{A}", f"Óbitos ({A})", "int", "óbitos", "sim_obitos", f"Óbitos de residentes em {A} (SIM/DATASUS).", ob)
    add_col(f"obitos_infantis_{A}", f"Óbitos infantis ({A})", "int", "óbitos de menores de 1 ano", "sim_obitos",
            f"Óbitos de menores de 1 ano residentes no município em {A} (SIM/DATASUS).", inf)
    add_col(f"nascidos_{A}", f"Nascidos vivos ({A})", "int", "nascidos vivos", "sinasc_nascidos",
            f"Nascidos vivos de mães residentes em {A} (SINASC/DATASUS).", nv)
    tmi = {g: round(inf[g] / nv[g] * 1000, 1) for g in nv if nv[g] >= 1}
    add_col(f"mortalidade_infantil_{A}", f"Mortalidade infantil ({A})", "float", "por mil nascidos vivos", "sim_obitos",
            f"Óbitos de menores de 1 ano por mil nascidos vivos em {A} (SIM ÷ SINASC). Instável em municípios pequenos.", tmi, "bad")
    add_col(f"homicidios_{A}", f"Homicídios ({A})", "int", "óbitos", "sim_obitos",
            f"Óbitos por agressão (CID-10 X85–Y09) e intervenção legal (Y35–Y36) de residentes em {A} (SIM/DATASUS).", hom, "bad")
    add_col(f"obitos_transito_{A}", f"Mortes no trânsito ({A})", "int", "óbitos", "sim_obitos",
            f"Óbitos por acidentes de transporte terrestre (CID-10 V01–V89) de residentes em {A} (SIM/DATASUS).", tra, "bad")
    add_lens(f"mortalidade_{A}", f"Mortalidade geral ({A})", "🕯️", "i-health", "óbitos por mil hab.", "float", "age", "neutral",
             "sim_obitos", f"Óbitos de residentes em {A} (SIM) por mil habitantes. Reflete sobretudo a idade da população.",
             ratio_lens(ob, pop_mun, scale=1000, digits=2))
    add_lens(f"mortalidade_infantil_{A}", f"Mortalidade infantil ({A})", "👶", "i-health", "por mil nascidos vivos", "float", "poverty", "bad",
             "sim_obitos", f"Óbitos de menores de 1 ano por mil nascidos vivos em {A} (SIM ÷ SINASC, por residência da mãe).",
             ratio_lens(inf, nv, scale=1000, digits=1, min_den=30),
             note="Hexes com menos de 30 nascimentos ficam sem valor: a taxa seria puro ruído.")
    add_lens(f"homicidios_{A}", f"Homicídios ({A})", "🔪", "l-disasters", "por 100 mil hab.", "float", "disasters", "bad",
             "sim_obitos", f"Homicídios (agressões X85–Y09 e intervenção legal Y35–Y36, por residência da vítima) em {A} por 100 mil habitantes.",
             ratio_lens(hom, pop_mun, scale=1e5, digits=1, min_den=2000))
    add_lens(f"transito_{A}", f"Mortes no trânsito ({A})", "🚗", "t-road", "por 100 mil hab.", "float", "disasters", "bad",
             "sim_obitos", f"Óbitos por acidentes de transporte terrestre (V01–V89, por residência) em {A} por 100 mil habitantes.",
             ratio_lens(tra, pop_mun, scale=1e5, digits=1, min_den=2000))
    NEW += [
        {"id": "sim_obitos", "title": f"Sistema de Informações sobre Mortalidade (SIM), {A}", "publisher": "Ministério da Saúde, DATASUS",
         "homepage": "https://datasus.saude.gov.br/mortalidade-desde-1996-pela-cid-10", "license": "Dados públicos", "vintage": str(A),
         "description": "Declarações de óbito por município de residência (arquivo DOBR do FTP do DATASUS), agregadas em total, "
                        "menores de 1 ano, homicídios (X85–Y09, Y35–Y36) e trânsito (V01–V89).",
         "used_for": ["Lentes de mortalidade, mortalidade infantil, homicídios e trânsito"],
         "files": [fileinfo("sim_obitos.csv", f"ftp://ftp.datasus.gov.br/dissemin/publicos/SIM/CID10/DORES/DOBR{A}.dbc")]},
        {"id": "sinasc_nascidos", "title": f"Sistema de Informações sobre Nascidos Vivos (SINASC), {A}", "publisher": "Ministério da Saúde, DATASUS",
         "homepage": "https://datasus.saude.gov.br/nascidos-vivos-desde-1994", "license": "Dados públicos", "vintage": str(A),
         "description": "Nascidos vivos por município de residência da mãe (arquivo DNBR do FTP do DATASUS).",
         "used_for": ["Denominador da mortalidade infantil"],
         "files": [fileinfo("sinasc_nascidos.csv", f"ftp://ftp.datasus.gov.br/dissemin/publicos/SINASC/1996_/Dados/DNRES/DNBR{A}.dbc")]},
    ]

# --- 2. Dengue (SINAN) -------------------------------------------------------------------------------------------
if (RS / "dengue.csv").exists():
    dg = pd.read_csv(RS / "dengue.csv", dtype={"cod6": str, "ate": str})
    DA = int(dg["ano"].max())
    ate = str(dg["ate"].max())
    ATE = f"{ate[6:8]}/{ate[4:6]}/{ate[:4]}" if len(ate) == 8 and ate.isdigit() else ate
    prov = fill0(by6(dg.cod6, dg.provaveis))
    dob = fill0(by6(dg.cod6, dg.obitos))
    print(f"dengue {DA}: {sum(prov.values()):,.0f} casos prováveis, {sum(dob.values()):,.0f} óbitos (notificações até {ATE})")
    add_col(f"dengue_{DA}", f"Casos prováveis de dengue ({DA})", "int", "casos", "sinan_dengue",
            f"Casos prováveis de dengue (notificados menos descartados) de residentes, {DA}, notificações até {ATE} (SINAN).", prov, "bad")
    add_col(f"dengue_obitos_{DA}", f"Óbitos por dengue ({DA})", "int", "óbitos", "sinan_dengue",
            f"Casos prováveis de dengue que evoluíram para óbito pelo agravo, {DA} (SINAN, dados preliminares).", dob, "bad")
    add_lens(f"dengue_{DA}", f"Dengue ({DA})", "🦟", "l-disasters", "casos por 100 mil hab.", "float", "disasters", "bad",
             "sinan_dengue", f"Casos prováveis de dengue em {DA} (notificações até {ATE}) por 100 mil habitantes, por residência (SINAN).",
             ratio_lens(prov, pop_mun, scale=1e5, digits=0), scale="log",
             note="Incidência acima de 300 por 100 mil é o limiar de alta transmissão usado pelo Ministério da Saúde.")
    NEW.append({"id": "sinan_dengue", "title": f"Dengue, notificações do SINAN ({DA})", "publisher": "Ministério da Saúde, DATASUS",
                "homepage": "https://datasus.saude.gov.br/acesso-a-informacao/doencas-e-agravos-de-notificacao-de-2007-em-diante-sinan/",
                "license": "Dados públicos", "vintage": f"{DA} (até {ATE}, preliminar)",
                "description": "Fichas de notificação de dengue (arquivo preliminar DENGBR do FTP do DATASUS, que já vem sem os casos descartados) "
                               "por município de residência: casos prováveis e óbitos pelo agravo (EVOLUCAO 2).",
                "used_for": ["Lente de dengue"],
                "files": [fileinfo("dengue.csv", f"ftp://ftp.datasus.gov.br/dissemin/publicos/SINAN/DADOS/PRELIM/DENGBR{str(DA)[2:]}.dbc")]})

# --- 3. Banda larga fixa (Anatel) --------------------------------------------------------------------------------
if (RS / "banda_larga.csv").exists():
    bl = pd.read_csv(RS / "banda_larga.csv", dtype={"cod": str})
    BP = str(bl["periodo"].max())
    BL = f"{BP[5:]}/{BP[:4]}"
    ac = by6(bl.cod, bl.acessos)
    fib = by6(bl.cod, bl.fibra)
    rap = by6(bl.cod, bl["faixa:> 34Mbps"])
    print(f"banda larga {BL}: {sum(ac.values())/1e6:.1f} mi acessos, {sum(fib.values())/sum(ac.values()):.0%} fibra")
    add_col("banda_larga_acessos", f"Acessos de banda larga fixa ({BL})", "int", "acessos", "anatel_banda_larga",
            f"Acessos de banda larga fixa em serviço em {BL} (Anatel).", fill0(ac), "good")
    add_col("banda_larga_fibra", f"Acessos por fibra óptica ({BL})", "int", "acessos", "anatel_banda_larga",
            f"Acessos de banda larga fixa por fibra óptica em {BL} (Anatel).", fill0(fib), "good")
    add_lens("banda_larga_2026", f"Banda larga fixa ({BL})", "🌐", "l-broadband", "acessos por 100 hab.", "float", "broadband", "good",
             "anatel_banda_larga", f"Acessos de banda larga fixa em {BL} (Anatel) por 100 habitantes. Um acesso costuma servir um domicílio (≈ 2,8 pessoas).",
             ratio_lens(ac, pop_mun, scale=100, digits=1))
    add_lens("fibra_2026", f"Fibra óptica ({BL})", "💡", "l-broadband", "dos acessos fixos", "pct", "broadband", "good",
             "anatel_banda_larga", f"Parcela dos acessos de banda larga fixa que são por fibra óptica, {BL} (Anatel).",
             ratio_lens(fib, ac, digits=3, min_den=20), domain=[0.3, 1.0])
    add_lens("banda_larga_rapida_2026", f"Banda larga acima de 34 Mbps ({BL})", "⚡", "l-broadband", "dos acessos fixos", "pct", "broadband", "good",
             "anatel_banda_larga", f"Parcela dos acessos de banda larga fixa com velocidade contratada acima de 34 Mbps, {BL} (Anatel).",
             ratio_lens(rap, ac, digits=3, min_den=20), domain=[0.5, 1.0])
    NEW.append({"id": "anatel_banda_larga", "title": f"Acessos de banda larga fixa ({BL})", "publisher": "Agência Nacional de Telecomunicações (Anatel)",
                "homepage": "https://informacoes.anatel.gov.br/paineis/acessos", "license": "Dados abertos (Anatel)", "vintage": BL,
                "description": "Acessos em serviço por município, prestadora, meio de acesso e faixa de velocidade (arquivo Acessos_Banda_Larga_Fixa_2026.csv), "
                               "somados por município no mês mais recente.",
                "used_for": ["Lentes de banda larga, fibra e velocidade"],
                "files": [fileinfo("banda_larga.csv", "https://www.anatel.gov.br/dadosabertos/paineis_de_dados/acessos/acessos_banda_larga_fixa.zip")]})

# --- 4. Cadastro Único (MDS) -------------------------------------------------------------------------------------
if (RS / "cadunico.csv").exists():
    cu = pd.read_csv(RS / "cadunico.csv", dtype={"codigo_ibge": str, "anomes_s": str})
    CM = str(cu["anomes_s"].max())
    CL = f"{CM[4:]}/{CM[:4]}"
    famc = by6(cu.codigo_ibge, cu.cadun_qtd_familias_cadastradas_i)
    pesc = by6(cu.codigo_ibge, cu.cadun_qtd_pessoas_cadastradas_i)
    famp = by6(cu.codigo_ibge, cu.cadun_qtd_familias_cadastradas_pobreza_pbf_i)
    pesp = by6(cu.codigo_ibge, cu.cadun_qtd_pessoas_cadastradas_pobreza_pbf_i)
    print(f"CadÚnico {CL}: {sum(famc.values())/1e6:.1f} mi famílias, {sum(pesc.values())/1e6:.1f} mi pessoas, "
          f"{sum(pesp.values())/1e6:.1f} mi pessoas em pobreza")
    add_col("cadunico_familias", f"Famílias no CadÚnico ({CL})", "int", "famílias", "mds_cadunico",
            f"Famílias inscritas no Cadastro Único em {CL} (MDS).", famc)
    add_col("cadunico_pessoas", f"Pessoas no CadÚnico ({CL})", "int", "pessoas", "mds_cadunico",
            f"Pessoas inscritas no Cadastro Único em {CL} (MDS).", pesc)
    add_col("cadunico_familias_pobreza", f"Famílias em pobreza no CadÚnico ({CL})", "int", "famílias", "mds_cadunico",
            f"Famílias do Cadastro Único com renda por pessoa até a linha de pobreza do Bolsa Família (R$ 218) em {CL} (MDS).", famp, "bad")
    add_col("cadunico_pessoas_pobreza", f"Pessoas em pobreza no CadÚnico ({CL})", "int", "pessoas", "mds_cadunico",
            f"Pessoas do Cadastro Único com renda por pessoa até R$ 218 em {CL} (MDS).", pesp, "bad")
    pc = ratio_lens(pesc, pop_mun, digits=3)
    pp = ratio_lens(pesp, pop_mun, digits=3)
    add_lens("cadunico_2026", f"Inscritos no CadÚnico ({CL})", "📋", "l-poverty", "da população", "pct", "poverty", "neutral",
             "mds_cadunico", f"Pessoas inscritas no Cadastro Único em {CL} ÷ população estimada de 2026.",
             [min(v, 1.0) if v is not None else None for v in pc], domain=[0.15, 0.95],
             note="O CadÚnico pode ter cadastros desatualizados; em poucos municípios o total passa da população estimada (cortado em 100%).")
    add_lens("cadunico_pobreza_2026", f"Pobreza no CadÚnico ({CL})", "🏚️", "l-poverty", "da população", "pct", "poverty", "bad",
             "mds_cadunico", f"Pessoas do Cadastro Único com renda por pessoa até R$ 218 (linha de pobreza do Bolsa Família) em {CL} ÷ população de 2026.",
             [min(v, 1.0) if v is not None else None for v in pp], domain=[0.05, 0.7])
    NEW.append({"id": "mds_cadunico", "title": f"Cadastro Único por município ({CL})", "publisher": "Ministério do Desenvolvimento e Assistência Social (MDS), VIS DATA",
                "homepage": "https://aplicacoes.mds.gov.br/sagi/vis/data3/", "license": "Dados públicos", "vintage": CL,
                "description": "Famílias e pessoas inscritas no CadÚnico, total e em situação de pobreza (renda per capita até R$ 218), "
                               "pela API MI Social do MDS (campos cadun_qtd_*_cadastradas_i).",
                "used_for": ["Lentes do CadÚnico"],
                "files": [fileinfo("cadunico.csv", "https://aplicacoes.mds.gov.br/sagi/servicos/misocial")]})

# --- gravar ------------------------------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "recent" for g in ld["groups"]):
    ld["groups"].append({"id": "recent", "name": "Dados recentes (2023–2026)"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        cdoc["fields"][j] = f
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

for s in NEW:
    s["description"] += f" Coleta: {COL}."
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes, {len(fields)} colunas de municípios, {len(NEW)} fontes")
