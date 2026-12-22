"""Brasil: dados coletados das fontes oficiais pelo GitHub Actions (tools/coleta.py, branch coleta) em raw_coleta/.

Bolsa Família (MDS), pecuária e aquicultura (PPM/IBGE), silvicultura e extrativismo (PEVS/IBGE), leitos (CNES).
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import comum  # noqa: E402
from comum import Passo, norm  # noqa: E402
from world_br import UF  # noqa: E402

RAW, RM, WEB = ROOT / "raw", ROOT / "raw_coleta", ROOT / "web" / "data"
passo = Passo("coleta", "raw_coleta")
cdoc, ci, geo6 = passo.cdoc, passo.ci, passo.geo6
ratio_lens, add_col, add_lens, fileinfo = passo.ratio_lens, passo.add_col, passo.add_lens, passo.fileinfo
fields, lenses = passo.fields, passo.lenses
find = passo.nomes().find
GH = "https://raw.githubusercontent.com"

pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}


UFN = {norm(n): s for s, n in UF.values()}
# nomes que mudaram em relação aos usados no mapa


# =================================================================================================================
import pandas as pd  # noqa: E402

land = {r[ci["geoid"]]: r[ci["land_km2"]] for r in cdoc["rows"] if r[ci["land_km2"]]}


def num(s):
    return pd.to_numeric(s, errors="coerce")


# --- 1. Bolsa Família, dezembro de 2026 (MDS) --------------------------------------------------------------------
bf = pd.read_csv(RM / "bolsa_familia.csv")
fam = {geo6[str(c)]: float(f) for c, f in zip(bf["codigo_ibge"], bf["qtd_familias_beneficiarias_bolsa_familia_s"]) if str(c) in geo6 and f == f}
val = {geo6[str(c)]: float(v) for c, v in zip(bf["codigo_ibge"], bf["valor_repassado_bolsa_familia_s"]) if str(c) in geo6 and v == v}
BFM = str(bf["anomes_s"].max())
BFL = f"{BFM[4:]}/{BFM[:4]}"
add_col("bf_familias", f"Famílias no Bolsa Família ({BFL})", "int", "famílias", "mds_bolsa_familia",
        f"Famílias beneficiárias do Bolsa Família em {BFL} (MDS).", fam)
add_col("bf_repasse", f"Repasse do Bolsa Família ({BFL})", "money", "R$ no mês", "mds_bolsa_familia",
        f"Valor repassado pelo Bolsa Família no mês ({BFL}, MDS).", val)
add_lens("bolsa_familia_2026", f"Bolsa Família ({BFL})", "🤝", "l-poverty", "famílias por 100 hab.", "float", "poverty", "neutral",
         "mds_bolsa_familia", f"Famílias beneficiárias do Bolsa Família em {BFL} por 100 habitantes (população estimada de 2026).",
         ratio_lens(fam, pop_mun, scale=100, digits=1),
         note="Conta famílias, não pessoas; uma família tem em média cerca de 3 pessoas.")
add_lens("bolsa_familia_pc_2026", f"Bolsa Família por habitante ({BFL})", "💸", "l-income", "R$ por habitante no mês", "money", "income",
         "neutral", "mds_bolsa_familia", f"Repasse mensal do Bolsa Família ({BFL}) dividido pela população do hex.",
         ratio_lens(val, pop_mun, digits=1))
print(f"bolsa família: {len(fam)} municípios, {sum(fam.values())/1e6:.1f} mi de famílias, R$ {sum(val.values())/1e9:.2f} bi no mês")

# --- 2. Rebanhos e aquicultura 2025 (PPM/IBGE) -------------------------------------------------------------------
rb = pd.read_csv(RM / "ppm_rebanhos.csv", dtype={"cod": str})
rb["cabecas"] = num(rb["cabecas"])
RBA = int(rb["ano"].max())
bois = {c: float(v) for c, v in zip(rb[rb.rebanho == "Bovino"]["cod"], rb[rb.rebanho == "Bovino"]["cabecas"]) if v == v and v > 0 and c in pop_mun}
porcos = {c: float(v) for c, v in zip(rb[rb.rebanho == "Suíno - total"]["cod"], rb[rb.rebanho == "Suíno - total"]["cabecas"]) if v == v and v > 0 and c in pop_mun}
galin = {c: float(v) for c, v in zip(rb[rb.rebanho == "Galináceos - total"]["cod"], rb[rb.rebanho == "Galináceos - total"]["cabecas"]) if v == v and v > 0 and c in pop_mun}
add_col(f"bovinos_{RBA}", f"Bovinos ({RBA})", "int", "cabeças", "ibge_ppm", f"Efetivo de bovinos em 31/12/{RBA} (PPM/IBGE).", bois)
add_col(f"suinos_{RBA}", f"Suínos ({RBA})", "int", "cabeças", "ibge_ppm", f"Efetivo de suínos em 31/12/{RBA} (PPM/IBGE).", porcos)
add_col(f"galinaceos_{RBA}", f"Galináceos ({RBA})", "int", "cabeças", "ibge_ppm", f"Efetivo de galináceos em 31/12/{RBA} (PPM/IBGE).", galin)
add_lens(f"bois_km2_{RBA}", f"Gado bovino ({RBA})", "🐄", "i-agriculture", "cabeças por km²", "float", "farmland", "neutral", "ibge_ppm",
         f"Bovinos por km² de área municipal (PPM {RBA}, IBGE): onde está o maior rebanho comercial do mundo.",
         ratio_lens(bois, land, digits=1))
add_lens(f"bois_hab_{RBA}", f"Bois por habitante ({RBA})", "🐂", "i-agriculture", "bois por pessoa", "float", "farmland", "neutral", "ibge_ppm",
         f"Bovinos por habitante (PPM {RBA}). No Brasil há cerca de um boi por pessoa; no Centro-Oeste, dezenas.",
         ratio_lens(bois, pop_mun, digits=2), scale="log")
aq = pd.read_csv(RM / "ppm_aquicultura.csv", dtype={"cod": str})
aqv = {c: float(v) * 1000 for c, v in zip(aq["cod"], num(aq["valor_mil"])) if v == v and v > 0 and c in pop_mun}
add_col(f"aquicultura_{RBA}", f"Aquicultura ({RBA})", "money", "R$", "ibge_ppm",
        f"Valor da produção da aquicultura (peixes, camarão, ostras etc.) em {RBA} (PPM/IBGE).", aqv)
print(f"PPM {RBA}: {sum(bois.values())/1e6:.0f} mi de bovinos, aquicultura R$ {sum(aqv.values())/1e9:.1f} bi")

# --- 3. Silvicultura e extração vegetal 2025 (PEVS/IBGE) ---------------------------------------------------------
pv = pd.read_csv(RM / "pevs_valor.csv", dtype={"cod": str})
pv["v"] = num(pv["valor_mil"]) * 1000
PVA = int(pv["ano"].max())
silv = {c: float(v) for c, v in zip(pv[pv.tipo == "silvicultura"]["cod"], pv[pv.tipo == "silvicultura"]["v"]) if v == v and v > 0 and c in pop_mun}
extr = {c: float(v) for c, v in zip(pv[pv.tipo == "extracao"]["cod"], pv[pv.tipo == "extracao"]["v"]) if v == v and v > 0 and c in pop_mun}
add_col(f"silvicultura_{PVA}", f"Silvicultura ({PVA})", "money", "R$", "ibge_pevs",
        f"Valor da produção da silvicultura (eucalipto, pinus: madeira, celulose, carvão) em {PVA} (PEVS/IBGE).", silv)
add_col(f"extrativismo_{PVA}", f"Extrativismo vegetal ({PVA})", "money", "R$", "ibge_pevs",
        f"Valor da produção da extração vegetal (açaí, castanha, babaçu, erva-mate, madeira nativa) em {PVA} (PEVS/IBGE).", extr)
add_lens(f"silvicultura_km2_{PVA}", f"Florestas plantadas ({PVA})", "🌲", "l-forest", "R$ mil por km²", "float", "forest", "neutral",
         "ibge_pevs", f"Valor da silvicultura por km² (PEVS {PVA}): o cinturão do eucalipto e do pinus.",
         ratio_lens({k: v / 1000 for k, v in silv.items()}, land, digits=2), scale="log")
add_lens(f"extrativismo_km2_{PVA}", f"Extrativismo vegetal ({PVA})", "🫐", "l-forest", "R$ mil por km²", "float", "forest", "neutral",
         "ibge_pevs", f"Valor da extração vegetal por km² (PEVS {PVA}): açaí, castanha, babaçu, erva-mate.",
         ratio_lens({k: v / 1000 for k, v in extr.items()}, land, digits=2), scale="log")

# --- 4. Leitos hospitalares (CNES/DATASUS) -----------------------------------------------------------------------
lt = pd.read_csv(RM / "leitos.csv")
LTC = str(lt["comp"].max())
leitos, uti, miss = {}, {}, 0
for k, a, u in zip(lt["CO_IBGE"], lt["LEITOS_EXISTENTES"], lt["UTI_TOTAL_EXIST"]):
    uf, nm = k.split("|", 1)
    g = find(uf, norm(nm))
    if not g:
        miss += 1
        continue
    leitos[g] = leitos.get(g, 0) + float(a)
    uti[g] = uti.get(g, 0) + float(u)
for g in pop_mun:
    if g == comum.MUNICIPIO_NOVO:
        continue  # não está no CNES da coleta: vazio, não zero
    leitos.setdefault(g, 0.0)
    uti.setdefault(g, 0.0)
LTL = f"{LTC[4:]}/{LTC[:4]}"
print(f"leitos: {sum(leitos.values()):.0f} leitos, {sum(uti.values()):.0f} de UTI, {miss} municípios sem par")
add_col("leitos_hosp", f"Leitos hospitalares ({LTL})", "int", "leitos", "cnes_leitos", f"Leitos de internação existentes (CNES, {LTL}).", leitos)
add_col("leitos_uti", f"Leitos de UTI ({LTL})", "int", "leitos", "cnes_leitos", f"Leitos de UTI existentes (CNES, {LTL}).", uti)
add_lens("leitos_mil_hab", f"Leitos hospitalares ({LTC[:4]})", "🏥", "i-health", "leitos por mil hab.", "float", "amenities", "good",
         "cnes_leitos", f"Leitos de internação (CNES, {LTL}) por mil habitantes. A OMS costuma citar 3 por mil como referência.",
         ratio_lens(leitos, pop_mun, scale=1000, digits=2),
         note="Leito conta onde fica o hospital; polos regionais atendem os municípios vizinhos.")
add_lens("uti_10mil_hab", f"Leitos de UTI ({LTC[:4]})", "🫀", "i-health", "leitos por 10 mil hab.", "float", "amenities", "good",
         "cnes_leitos", f"Leitos de UTI (CNES, {LTL}) por 10 mil habitantes.", ratio_lens(uti, pop_mun, scale=10000, digits=2))


SIDRA = "https://apisidra.ibge.gov.br/values"
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta.py"
NEW = [
    {"id": "mds_bolsa_familia", "title": f"Bolsa Família por município ({BFL})", "publisher": "Ministério do Desenvolvimento e Assistência Social (MDS), VIS DATA",
     "homepage": "https://aplicacoes.mds.gov.br/sagi/vis/data3/", "license": "Dados públicos", "vintage": BFL,
     "description": "Famílias beneficiárias e valor repassado no mês, por município, pela API do MDS (coletado pelo GitHub Actions).",
     "used_for": ["Lentes do Bolsa Família"], "files": [fileinfo("bolsa_familia.csv", "https://aplicacoes.mds.gov.br/sagi/servicos/misocial")]},
    {"id": "ibge_ppm", "title": f"Pesquisa da Pecuária Municipal {RBA}", "publisher": "IBGE (SIDRA, tabelas 3939 e 3940)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/agricultura-e-pecuaria/9107-producao-da-pecuaria-municipal.html",
     "license": "Dados públicos (IBGE)", "vintage": str(RBA),
     "description": "Efetivo dos rebanhos por município e valor da produção da aquicultura.", "used_for": ["Lentes de gado"],
     "files": [fileinfo("ppm_rebanhos.csv", f"{SIDRA}/t/3939/n6/all/v/105/p/last%201/c79/all"),
               fileinfo("ppm_aquicultura.csv", f"{SIDRA}/t/3940/n6/all/v/215/p/last%201")]},
    {"id": "ibge_pevs", "title": f"Produção da Extração Vegetal e da Silvicultura {PVA}", "publisher": "IBGE (SIDRA, tabelas 289 e 291)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/agricultura-e-pecuaria/9105-producao-da-extracao-vegetal-e-da-silvicultura.html",
     "license": "Dados públicos (IBGE)", "vintage": str(PVA),
     "description": "Valor da produção da silvicultura e da extração vegetal por município.", "used_for": ["Lentes de florestas plantadas e extrativismo"],
     "files": [fileinfo("pevs_valor.csv", f"{SIDRA}/t/291/n6/all/v/143/p/last%201")]},
    {"id": "cnes_leitos", "title": f"Hospitais e leitos (CNES), {LTL}", "publisher": "Ministério da Saúde, OpenDataSUS",
     "homepage": "https://opendatasus.saude.gov.br/dataset/hospitais-e-leitos", "license": "Dados públicos", "vintage": LTL,
     "description": "Leitos existentes e de UTI por estabelecimento, somados por município.", "used_for": ["Lentes de leitos e UTI"],
     "files": [fileinfo("leitos.csv", "https://s3.sa-east-1.amazonaws.com/ckan.saude.gov.br/Leitos_SUS/Leitos_2025.csv")]},
]
for s in NEW:
    s["description"] += f" Coleta: {WF}."
passo.gravar(NEW)
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
