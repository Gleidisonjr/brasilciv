"""Brasil: agronegócio e crédito rural por município (análise só descritiva).

Dados coletados pelo GitHub Actions (tools/coleta_agro.py, branches coleta-agro-*) em raw_agro/:
- Crédito rural (BCB, SICOR / Matriz de Dados do Crédito Rural): valor e nº de contratos por município, finalidade
  (custeio, investimento, comercialização, industrialização), programa (Pronaf, Pronamp, demais) e atividade, 2025 e 2026.
- Valor da produção (IBGE): PAM (lavouras, tabela 5457), PPM (produtos de origem animal, tabela 74; aquicultura,
  3940) e PEVS (silvicultura 291, extração vegetal 289). 2025 para o retrato; 2023 para a razão com o PIB de 2023.
- Preços de commodities: indicadores CEPEA/ESALQ diários → médias mensais 2015–2026; preço recebido pelo produtor
  por UF (Conab) 2025–2026; preços mínimos (PGPM, Conab).
- Seguro rural (MAPA, SISSER/PSR): apólices subvencionadas 2025–2026 por município do imóvel.
- Garantia-Safra (Portal da Transparência): pagamentos 2025–2026 por município.

Só estatística descritiva: somas, razões (R$ por hectare, %), médias mensais, medianas e posições em rankings.
Nada de modelo, previsão ou inferência. Metodologia em docs/metodologia/agro.md.

Saídas: lentes (grupo "agro"), colunas no counties.json, web/data/agro.json (painel web/js/ext/agro/), fontes novas.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import pickle
import sys
import unicodedata
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.core.hexgrid import HexGrid  # noqa: E402

RA, RN, WEB = ROOT / "raw_agro", ROOT / "raw_new", ROOT / "web" / "data"
if not (RA / "pam_total.csv").exists():
    print("agro: raw_agro/pam_total.csv ausente, pulando")
    sys.exit(0)

W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]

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
for r in cdoc["rows"]:
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
GEOS = [r[ci["geoid"]] for r in cdoc["rows"]]
ROW = {r[ci["geoid"]]: r for r in cdoc["rows"]}
GSET = set(GEOS)
land = {g: r[ci["land_km2"]] for g, r in ROW.items() if r[ci["land_km2"]]}
pop = {g: r[ci["population"]] for g, r in ROW.items() if r[ci["population"]]}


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
    s = unicodedata.normalize("NFD", str(s)).encode("ascii", "ignore").decode().upper()
    return "".join(ch for ch in s if ch.isalnum())


def num(s):
    return pd.to_numeric(s, errors="coerce")


def fileinfo(name, url):
    p = RA / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols, fields, lenses = {}, [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "agro", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


# nome → geoid (fontes sem código IBGE: PSR, Garantia-Safra)
key_of = {(r[ci["state"]], norm(r[ci["name"]])): g for g, r in ROW.items()}
by_uf = defaultdict(list)
for (uf, nm) in key_of:
    by_uf[uf].append(nm)
ALIAS = {("RN", "ASSU"): "ACU", ("RN", "CAMPOGRANDE"): "AUGUSTOSEVERO", ("RN", "BOASAUDE"): "JANUARIOCICCO",
         ("PB", "SANTAREM"): "JOCACLAUDINO", ("PB", "SAODOMINGOSDEPOMBAL"): "SAODOMINGOS", ("TO", "SAOVALERIODANATIVIDADE"): "SAOVALERIO",
         ("GO", "BOMJESUS"): "BOMJESUSDEGOIAS"}


def find(uf, nome):
    nm = ALIAS.get((uf, norm(nome)), norm(nome))
    if (uf, nm) in key_of:
        return key_of[(uf, nm)]
    c = difflib.get_close_matches(nm, by_uf.get(uf, []), 1, 0.88)
    return key_of[(uf, c[0])] if c else None


CHECK = {}   # conferência com totais oficiais: nome → {calculado, oficial, dif_pct}


def confere(nome, calc, oficial, unidade):
    dif = (calc - oficial) / oficial * 100 if oficial else None
    CHECK[nome] = {"calculado": round(calc, 2), "oficial": round(oficial, 2), "unidade": unidade,
                   "dif_pct": None if dif is None else round(dif, 4)}
    print(f"  confere {nome}: calculado {calc:,.0f} × oficial {oficial:,.0f} {unidade} ({dif:+.4f}%)")


def brasil(t):
    b = pd.read_csv(RA / f"brasil_{t}.csv")
    return b


# =================================================================================================================
# 1. Valor da produção agropecuária municipal 2025 (PAM + PPM origem animal + aquicultura + PEVS)
# =================================================================================================================
pam = pd.read_csv(RA / "pam_total.csv", dtype={"cod": str})
pam["v"] = num(pam["valor"])
ANO = int(pam["ano"].max())
P = pam[pam.ano == ANO]
lav_valor = {c: v * 1000 for c, v in zip(P[P["var"] == 215].cod, P[P["var"] == 215].v) if v == v and c in GSET}
lav_area = {c: v for c, v in zip(P[P["var"] == 8331].cod, P[P["var"] == 8331].v) if v == v and v > 0 and c in GSET}
b = brasil("5457")
confere("PAM: valor da produção das lavouras", sum(lav_valor.values()) / 1000, float(b[b["Variável (Código)"] == 215]["Valor"].iloc[0]), "R$ mil")
confere("PAM: área plantada ou destinada à colheita", sum(lav_area.values()), float(b[b["Variável (Código)"] == 8331]["Valor"].iloc[0]), "ha")

ppm = pd.read_csv(RA / "ppm_origem_animal.csv", dtype={"cod": str})
ppm["v"] = num(ppm["valor"])
PP = ppm[(ppm.ano == ANO)]
ani_valor = {c: v * 1000 for c, v in zip(PP[PP.cat == "Total"].cod, PP[PP.cat == "Total"].v) if v == v and c in GSET}
ANIMAL = {}
for cat, g in PP[PP.cat != "Total"].groupby("cat"):
    ANIMAL[cat] = {c: v * 1000 for c, v in zip(g.cod, g.v) if v == v and v > 0 and c in GSET}
b = brasil("74")
confere("PPM: produtos de origem animal", sum(ani_valor.values()) / 1000, float(b[b.iloc[:, -2] == 0]["Valor"].iloc[0]), "R$ mil")

aq = pd.read_csv(ROOT / "raw_coleta" / "ppm_aquicultura.csv", dtype={"cod": str})
aq = aq[aq.ano == ANO]
aq_valor = {c: v * 1000 for c, v in zip(aq.cod, num(aq.valor_mil)) if v == v and c in GSET}
confere("PPM: aquicultura", sum(aq_valor.values()) / 1000, float(brasil("3940")["Valor"].iloc[0]), "R$ mil")
pv = pd.read_csv(ROOT / "raw_coleta" / "pevs_valor.csv", dtype={"cod": str})
pv = pv[pv.ano == ANO]
silv = {c: v * 1000 for c, v in zip(pv[pv.tipo == "silvicultura"].cod, num(pv[pv.tipo == "silvicultura"].valor_mil)) if v == v and c in GSET}
extr = {c: v * 1000 for c, v in zip(pv[pv.tipo == "extracao"].cod, num(pv[pv.tipo == "extracao"].valor_mil)) if v == v and c in GSET}
confere("PEVS: silvicultura", sum(silv.values()) / 1000, float(brasil("291")["Valor"].iloc[0]), "R$ mil")
confere("PEVS: extração vegetal", sum(extr.values()) / 1000, float(brasil("289")["Valor"].iloc[0]), "R$ mil")

PARTES = [("lavouras", "Lavouras (PAM)", lav_valor), ("animal", "Produtos de origem animal (PPM)", ani_valor),
          ("aquicultura", "Aquicultura (PPM)", aq_valor), ("silvicultura", "Silvicultura (PEVS)", silv),
          ("extracao", "Extração vegetal (PEVS)", extr)]
vpa = {}
for g in GEOS:
    vals = [d.get(g) for _, _, d in PARTES]
    if any(v is not None for v in vals):
        vpa[g] = sum(v for v in vals if v is not None)
VPA_BR = sum(vpa.values())
print(f"valor da produção {ANO}: R$ {VPA_BR/1e9:.1f} bi em {len(vpa)} municípios")

# produtos das lavouras (sem os subtotais "Total" de café e outros agrupamentos)
pp = pd.read_csv(RA / "pam_produtos_2025.csv.gz", dtype={"cod": str})
pp["v"] = num(pp["valor"]) * 1000
pp = pp[(pp["var"] == 215) & pp.v.gt(0) & ~pp.cat.str.contains(r"\bTotal\b", regex=True)]
pp = pp[pp.cod.isin(GSET)]
TOP_PROD = {}
for c, g in pp.sort_values("v", ascending=False).groupby("cod", sort=False):
    TOP_PROD[c] = [[n, round(v)] for n, v in zip(g.cat.head(5), g.v.head(5))]
PROD_BR = pp.groupby("cat").v.sum().sort_values(ascending=False)

add_col(f"vpa_{ANO}", f"Valor da produção agropecuária ({ANO})", "money", "R$", "ibge_vpa",
        f"Soma do valor da produção das lavouras (PAM), dos produtos de origem animal e da aquicultura (PPM), da silvicultura "
        f"e da extração vegetal (PEVS) em {ANO}, IBGE. Não inclui o valor dos animais abatidos (o IBGE não mede por município).", vpa)
add_col(f"vpa_lavouras_{ANO}", f"Valor das lavouras ({ANO})", "money", "R$", "ibge_vpa", f"Valor da produção das lavouras temporárias e permanentes em {ANO} (PAM, tabela 5457).", lav_valor)
add_col(f"vpa_animal_{ANO}", f"Valor dos produtos de origem animal ({ANO})", "money", "R$", "ibge_vpa",
        f"Leite, ovos, mel, lã e casulos em {ANO} (PPM, tabela 74).", ani_valor)
add_col(f"area_lavouras_{ANO}", f"Área de lavouras ({ANO})", "int", "ha", "ibge_vpa", f"Área plantada ou destinada à colheita em {ANO} (PAM, tabela 5457).", lav_area)
add_lens(f"vpa_km2_{ANO}", f"Valor da produção agropecuária ({ANO})", "🌾", "i-agriculture", "R$ mil por km²", "float", "farmland", "neutral",
         "ibge_vpa", f"Valor da produção agropecuária de {ANO} (lavouras, produtos de origem animal, aquicultura, silvicultura e "
         "extração vegetal; IBGE) por km² de área municipal.", ratio_lens({k: v / 1000 for k, v in vpa.items()}, land, digits=1), scale="log",
         note="Não inclui o valor dos animais abatidos (boi, frango, porco): o IBGE não publica esse valor por município.")

# --- valor da produção / PIB, ambos de 2023 ------------------------------------------------------------------------
if (RA / "valor_producao_2023.csv").exists():
    v23 = pd.read_csv(RA / "valor_producao_2023.csv", dtype={"cod": str})
    v23["v"] = num(v23["valor"]) * 1000
    vpa23 = {c: v for c, v in v23.groupby("cod").v.sum(min_count=1).items() if v == v and c in GSET}
    pib = pd.read_csv(RN / "pib_municipios_2010_2023.csv", dtype={"Codigo_Municipio": str})
    pib = pib[pib.Ano == 2023]
    pib23 = {c: v * 1000 for c, v in zip(pib.Codigo_Municipio, pib.PIB) if v == v and v > 0}
    vab_agro23 = {c: v * 1000 for c, v in zip(pib.Codigo_Municipio, pib.VA_Agropecuaria) if v == v}
    razao23 = {g: vpa23[g] / pib23[g] * 100 for g in vpa23 if g in pib23}
    add_col("vpa_pib_2023", "Valor da produção agro / PIB (2023)", "float", "% do PIB", "ibge_vpa",
            "Valor da produção agropecuária de 2023 (PAM + PPM + PEVS) dividido pelo PIB municipal de 2023, ambos a preços correntes.", razao23)
    add_lens("vpa_pib_2023", "Valor da produção agro / PIB (2023)", "🚜", "i-agriculture", "% do PIB", "float", "farmland", "neutral", "ibge_vpa",
             "Valor bruto da produção agropecuária de 2023 (IBGE: PAM, PPM, PEVS) como % do PIB do mesmo ano. Passa de 100% onde a "
             "produção bruta é grande frente à economia local: o valor da produção inclui os insumos, o PIB não.",
             ratio_lens(vpa23, {k: v for k, v in pib23.items()}, scale=100, digits=1),
             note="Produção bruta ≠ valor adicionado: compare com a lente 'Peso do agro' (VAB agropecuário / VAB total).")
    VPA23_BR, PIB23_BR = sum(vpa23.values()), sum(pib23.values())
    print(f"2023: valor da produção R$ {VPA23_BR/1e9:.1f} bi, PIB R$ {PIB23_BR/1e12:.2f} tri ({VPA23_BR/PIB23_BR*100:.1f}%)")
else:
    razao23, VPA23_BR, PIB23_BR, vab_agro23, pib23 = {}, None, None, {}, {}

# =================================================================================================================
# 2. Crédito rural (SICOR/BCB)
# =================================================================================================================
FIN = [("custeio", "Custeio", "VlCusteio", "QtdCusteio"), ("investimento", "Investimento", "VlInvestimento", "QtdInvestimento"),
       ("comercializacao", "Comercialização", "VlComercializacao", "QtdComercializacao"),
       ("industrializacao", "Industrialização", "VlIndustrializacao", "QtdIndustrializacao")]
SIC_FILES = sorted(RA.glob("sicor_CusteioI_*.csv.gz"))
SIC = SIC_FILES[0] if SIC_FILES else RA / "sicor_CusteioI_ausente"
# nomes completos (a API corta em 20 caracteres); códigos do Manual de Crédito Rural
NOMES_PROG = {"0001": "Pronaf (Programa Nacional de Fortalecimento da Agricultura Familiar)", "0050": "Pronamp (Programa Nacional de Apoio ao Médio Produtor Rural)",
              "0070": "Funcafé", "0151": "Procap-Agro", "0152": "Proirriga", "0153": "Moderagro", "0154": "Moderfrota", "0155": "Prodecoop",
              "0162": "Inovagro", "0163": "PCA (armazéns)", "0201": "Programa Nacional de Crédito Fundiário", "0222": "RenovAgro (antigo ABC)",
              "0999": "Sem programa específico"}
CRED = {}       # ano → geoid → dict
CRED_BR = {}    # ano → totais Brasil
CRED_MESES = {}
PROG_NOMES = {}
# hectares agropecuários = lavouras (PAM) + pastagem (MapBiomas 2024, coleção 10.1, em ha)
mb = json.load(open(RN / "mapbiomas_mun_2024.json"))["mun"]
PASTO = {g: float(v.get("past", 0)) for g, v in mb.items() if g in GSET}
if SIC.exists():
    dt = {"codMunicIbge": str, "AnoEmissao": str, "cdPrograma": str, "Atividade": str, "nomeUF": str}
    s = pd.concat([pd.read_csv(f, dtype=dt) for f in SIC_FILES], ignore_index=True)
    puf = pd.concat([pd.read_csv(f, dtype=dt) for f in sorted(RA.glob("sicor_Programa_*.csv.gz"))], ignore_index=True)
    for c, n in puf.groupby("cdPrograma").nomePrograma.first().items():
        PROG_NOMES[c] = NOMES_PROG.get(c, str(n).strip())
    # a API corta o nome em 20 caracteres: confere que os códigos 0001 e 0050 são mesmo Pronaf e Pronamp
    assert puf[puf.cdPrograma == "0001"].nomePrograma.iloc[0].startswith("PRONAF")
    assert puf[puf.cdPrograma == "0050"].nomePrograma.iloc[0].startswith("PRONAMP")
    PRONAF, PRONAMP = {"0001"}, {"0050"}
    s["prog"] = s.cdPrograma.map(lambda c: "pronaf" if c in PRONAF else "pronamp" if c in PRONAMP else "demais")
    vl = [f[2] for f in FIN]
    qt = [f[3] for f in FIN]
    s["valor"] = s[vl].sum(axis=1)
    s["contratos"] = s[qt].sum(axis=1)
    s["geo"] = s.codMunicIbge.str.strip().str[:7]
    for ano, sa in s.groupby("AnoEmissao"):
        ano = int(ano)
        m = puf[puf.AnoEmissao == str(ano)]
        CRED_MESES[ano] = sorted(int(x) for x in m.mes.unique())
        tot_uf = float(m[vl].sum().sum())
        out = {}
        gm = sa.groupby("geo")
        agg = gm[vl + qt + ["valor", "contratos", "AreaCusteio"]].sum()
        progv = sa.groupby(["geo", "prog"]).valor.sum().unstack(fill_value=0)
        progq = sa.groupby(["geo", "prog"]).contratos.sum().unstack(fill_value=0)
        ativ = sa.groupby(["geo", "Atividade"]).valor.sum().unstack(fill_value=0)
        for g, r in agg.iterrows():
            if g not in GSET:
                continue
            out[g] = {"valor": float(r.valor), "contratos": int(r.contratos), "area_custeio": float(r.AreaCusteio),
                      **{f[0]: float(r[f[2]]) for f in FIN}, **{f[0] + "_n": int(r[f[3]]) for f in FIN},
                      **{f"{p}": float(progv.loc[g].get(p, 0)) for p in ("pronaf", "pronamp", "demais")},
                      **{f"{p}_n": int(progq.loc[g].get(p, 0)) for p in ("pronaf", "pronamp", "demais")},
                      "agricola": float(ativ.loc[g].get("1", 0)), "pecuaria": float(ativ.loc[g].get("2", 0))}
        CRED[ano] = out
        sem = float(sa[~sa.geo.isin(GSET)].valor.sum())
        CRED_BR[ano] = {"valor": float(sa.valor.sum()), "contratos": int(sa.contratos.sum()), "sem_municipio": sem,
                        **{f[0]: float(sa[f[2]].sum()) for f in FIN},
                        **{p: float(sa[sa.prog == p].valor.sum()) for p in ("pronaf", "pronamp", "demais")},
                        "meses": CRED_MESES[ano]}
        confere(f"SICOR {ano}: municípios × tabela por programa e UF", float(sa.valor.sum()), tot_uf, "R$")
        print(f"crédito rural {ano}: R$ {sa.valor.sum()/1e9:.1f} bi, {sa.contratos.sum():,} contratos, {len(out)} municípios, "
              f"meses {CRED_MESES[ano]}, sem município R$ {sem/1e6:.1f} mi")
    ANOC = 2025 if 2025 in CRED else max(CRED)
    C = CRED[ANOC]
    ha_agro = {g: (lav_area.get(g, 0) + PASTO.get(g, 0)) for g in GEOS if lav_area.get(g, 0) + PASTO.get(g, 0) > 0}
    cv = {g: d["valor"] for g, d in C.items()}
    add_col(f"credito_rural_{ANOC}", f"Crédito rural contratado ({ANOC})", "money", "R$", "bcb_sicor",
            f"Valor dos contratos de crédito rural emitidos em {ANOC} no município (custeio, investimento, comercialização e "
            "industrialização; SICOR/BCB).", cv)
    add_col(f"credito_rural_contratos_{ANOC}", f"Contratos de crédito rural ({ANOC})", "int", "contratos", "bcb_sicor",
            f"Número de contratos de crédito rural emitidos em {ANOC} (SICOR/BCB).", {g: d["contratos"] for g, d in C.items()})
    add_col(f"credito_pronaf_{ANOC}", f"Crédito do Pronaf ({ANOC})", "money", "R$", "bcb_sicor",
            f"Valor dos contratos do Pronaf (agricultura familiar) emitidos em {ANOC} (SICOR/BCB).", {g: d["pronaf"] for g, d in C.items()})
    if 2026 in CRED:
        M26 = CRED_MESES[2026]
        add_col("credito_rural_2026", f"Crédito rural contratado (2026, jan–{M26[-1]:02d})", "money", "R$", "bcb_sicor",
                f"Valor dos contratos de crédito rural emitidos de janeiro a {M26[-1]:02d}/2026 (SICOR/BCB; ano incompleto).",
                {g: d["valor"] for g, d in CRED[2026].items()})
    add_lens(f"credito_rural_ha_{ANOC}", f"Crédito rural por hectare ({ANOC})", "🏦", "i-finance", "R$ por hectare", "money", "farmland",
             "neutral", "bcb_sicor", f"Crédito rural contratado em {ANOC} (SICOR/BCB) dividido pela área de lavouras (PAM {ANO}) mais a área "
             "de pastagem (MapBiomas 2024) do município.",
             ratio_lens(cv, ha_agro, digits=0, min_den=50), scale="log",
             note="O crédito é registrado no município do empreendimento financiado; cooperativas e agroindústrias podem concentrar valores.")
    pron = {g: d["pronaf"] for g, d in C.items() if d["valor"] > 0}
    add_lens(f"pronaf_pct_{ANOC}", f"Participação do Pronaf ({ANOC})", "👨‍🌾", "i-agriculture", "% do crédito rural", "float", "farmland",
             "neutral", "bcb_sicor", f"Parte do crédito rural contratado em {ANOC} que foi do Pronaf (agricultura familiar), em %.",
             ratio_lens(pron, {g: C[g]["valor"] for g in pron}, scale=100, digits=1), domain=[0, 100])
    print(f"Pronaf {ANOC}: {CRED_BR[ANOC]['pronaf']/CRED_BR[ANOC]['valor']*100:.1f}% do crédito")
else:
    print("agro: SICOR ausente (raw_agro/sicor_*.csv.gz), crédito rural fica de fora")
    ANOC, C, ha_agro = None, {}, {}

# =================================================================================================================
# 3. Seguro rural (PSR) e Garantia-Safra
# =================================================================================================================
PSR = {}
PSR_BR = {}
if (RA / "psr_mun.csv").exists():
    ps = pd.read_csv(RA / "psr_mun.csv", dtype={"ano": str})
    miss = defaultdict(float)
    for ano, g in ps.groupby("ano"):
        d = defaultdict(lambda: defaultdict(float))
        for r in g.itertuples():
            geo = find(str(r.uf), str(r.municipio))
            if not geo:
                miss[ano] += r.subvencao or 0
                continue
            for k in ("apolices", "area_ha", "premio", "subvencao", "lim_garantia"):
                d[geo][k] += float(getattr(r, k) or 0)
        PSR[int(ano)] = d
        PSR_BR[int(ano)] = {k: float(g[k].sum()) for k in ("apolices", "area_ha", "premio", "subvencao", "lim_garantia")}
        PSR_BR[int(ano)]["subvencao_sem_municipio"] = miss[ano]
        print(f"PSR {ano}: {g.apolices.sum():,.0f} apólices, R$ {g.subvencao.sum()/1e6:.0f} mi de subvenção, sem par R$ {miss[ano]/1e6:.1f} mi")
    if 2025 in PSR:
        P5 = PSR[2025]
        add_col("psr_subvencao_2025", "Subvenção ao seguro rural (PSR, 2025)", "money", "R$", "mapa_psr",
                "Subvenção federal ao prêmio das apólices de seguro rural contratadas em 2025 (PSR, SISSER/MAPA).", {g: v["subvencao"] for g, v in P5.items()})
        add_col("psr_area_2025", "Área com seguro rural subvencionado (2025)", "int", "ha", "mapa_psr",
                "Área segurada pelas apólices do PSR contratadas em 2025 (SISSER/MAPA).", {g: v["area_ha"] for g, v in P5.items()})
        add_lens("psr_area_pct_2025", "Seguro rural subvencionado (2025)", "☂️", "l-disasters", "% da área de lavouras", "float", "farmland",
                 "neutral", "mapa_psr", "Área segurada pelas apólices do PSR de 2025 (SISSER/MAPA) como % da área de lavouras do PAM 2025.",
                 ratio_lens({g: v["area_ha"] for g, v in P5.items() if g in lav_area}, lav_area, scale=100, digits=1, min_den=100),
                 domain=[0, 100], note="Pode passar de 100%: a mesma área pode ter apólices em duas safras no ano (soja e milho 2ª safra).")
GS = {}
GS_BR = {}
if (RA / "garantia_safra_mes.csv").exists():
    gs = pd.read_csv(RA / "garantia_safra_mes.csv", dtype={"mes": str, "siafi": str})
    gs["ano"] = gs.mes.str[:4].astype(int)
    for ano, g in gs.groupby("ano"):
        d = defaultdict(lambda: {"valor": 0.0, "pagamentos": 0})
        miss = 0.0
        for r in g.itertuples():
            geo = find(str(r.uf), str(r.municipio))
            if not geo:
                miss += r.valor
                continue
            d[geo]["valor"] += float(r.valor)
            d[geo]["pagamentos"] += int(r.pagamentos)
        GS[ano] = d
        GS_BR[ano] = {"valor": float(g.valor.sum()), "pagamentos": int(g.pagamentos.sum()), "municipios": len(d), "sem_municipio": miss,
                      "meses": sorted(int(m[4:]) for m in g.mes.unique())}
        print(f"Garantia-Safra {ano}: R$ {g.valor.sum()/1e6:.0f} mi, {len(d)} municípios, sem par R$ {miss/1e6:.2f} mi")
    if 2025 in GS:
        add_col("garantia_safra_2025", "Garantia-Safra pago (2025)", "money", "R$", "cgu_garantia_safra",
                "Benefícios do Garantia-Safra pagos em 2025 a agricultores familiares do Semiárido com perda de safra (Portal da Transparência).",
                {g: v["valor"] for g, v in GS[2025].items()})

# =================================================================================================================
# 4. Preços de commodities
# =================================================================================================================
SERIES = [  # arquivo, id, nome, unidade
    ("cepea_soja_92.xls", "soja", "Soja (Paranaguá)", "R$/saca de 60 kg"),
    ("cepea_milho_77.xls", "milho", "Milho (Campinas)", "R$/saca de 60 kg"),
    ("cepea_boi-gordo_2.xls", "boi", "Boi gordo (São Paulo)", "R$/arroba (15 kg)"),
    ("cepea_cafe_23.xls", "cafe_arabica", "Café arábica", "R$/saca de 60 kg"),
    ("cepea_cafe_24.xls", "cafe_robusta", "Café robusta (conilon)", "R$/saca de 60 kg"),
    ("cepea_acucar_53.xls", "acucar", "Açúcar cristal (São Paulo)", "R$/saca de 50 kg"),
    ("cepea_algodao_54.xls", "algodao", "Algodão em pluma", "centavos de R$/libra-peso"),
    ("cepea_arroz_91.xls", "arroz", "Arroz em casca (RS)", "R$/saca de 50 kg"),
    ("cepea_trigo_178.xls", "trigo", "Trigo (Paraná)", "R$/tonelada"),
    ("cepea_etanol_103.xls", "etanol", "Etanol hidratado (São Paulo, semanal)", "R$/litro"),
]
precos = []
for arq, sid, nome, un in SERIES:
    p = RA / arq
    if not p.exists():
        continue
    raw = pd.read_excel(p, header=None, engine="calamine")
    titulo = str(raw.iloc[0, 0]).strip()
    d = raw.iloc[4:, :2].copy()
    d.columns = ["data", "rs"]
    d["data"] = pd.to_datetime(d["data"], format="%d/%m/%Y", errors="coerce")
    d["rs"] = num(d["rs"])
    d = d.dropna()
    d = d[(d.rs > 0) & (d.data >= "2015-01-01")]
    mm = d.groupby(d.data.dt.to_period("M")).rs.agg(["mean", "size"])
    ult = d.iloc[-1]
    precos.append({"id": sid, "nome": nome, "indicador": titulo.title() if titulo.isupper() else titulo, "unidade": un, "fonte": "CEPEA/ESALQ",
                   "meses": [str(k) for k in mm.index], "valores": [round(float(v), 2) for v in mm["mean"]],
                   "obs": [int(x) for x in mm["size"]], "ultimo": {"data": ult.data.strftime("%Y-%m-%d"), "valor": round(float(ult.rs), 2)}})
    print(f"  preço {sid}: {len(mm)} meses, {mm.index[0]}–{mm.index[-1]}, último {ult.rs} em {ult.data.date()}")

# Conab: preço recebido pelo produtor por UF (R$/kg → unidade comercial), 2025–2026
CONAB_PROD = {"SOJA": ("soja", 60, "R$/saca de 60 kg"), "MILHO": ("milho", 60, "R$/saca de 60 kg"), "BOI": ("boi", 15, "R$/arroba (15 kg)"),
              "ARROZ": ("arroz", 50, "R$/saca de 50 kg"), "FEIJAO": ("feijao", 60, "R$/saca de 60 kg"), "TRIGO": ("trigo", 1000, "R$/tonelada"),
              "LEITE DE VACA": ("leite", 1, "R$/litro"), "CAFE": ("cafe", 60, "R$/saca de 60 kg"), "MANDIOCA": ("mandioca", 1000, "R$/tonelada"),
              "RAIZ DE MANDIOCA": ("mandioca", 1000, "R$/tonelada")}
conab_uf = {}
if (RA / "conab_PrecosMensalUF.csv.gz").exists():
    cb = pd.read_csv(RA / "conab_PrecosMensalUF.csv.gz", dtype=str)
    for c in cb.columns:
        cb[c] = cb[c].str.strip()
    cb = cb[cb.dsc_nivel_comercializacao.str.contains("RECEBIDO", na=False)]
    cb["v"] = num(cb.valor_produto_kg.str.replace(",", ".", regex=False))
    for prod, (pid, fat, un) in CONAB_PROD.items():
        g = cb[cb.produto == prod]
        if g.empty:
            continue
        # várias classificações do mesmo produto: média simples entre elas no mês (descrito na metodologia)
        g = g.groupby(["uf", "ano", "mes"]).v.mean().reset_index()
        e = conab_uf.setdefault(pid, {"unidade": un, "uf": {}})
        for uf, gu in g.groupby("uf"):
            gu = gu.sort_values(["ano", "mes"], key=lambda s: s.astype(int))
            e["uf"][uf] = [[f"{a}-{int(m):02d}", round(float(v) * fat, 2)] for a, m, v in zip(gu.ano, gu.mes, gu.v)]
    print("Conab UF:", {k: len(v["uf"]) for k, v in conab_uf.items()})

# =================================================================================================================
# 5. agro.json (painel) e gravação
# =================================================================================================================
def rnd(x, d=0):
    return None if x is None else round(float(x), d) if d else round(float(x))


rows = []
COLS = ["geoid", "name", "uf", "pop", "land_km2", "vpa", "lavouras", "animal", "aquicultura", "silvicultura", "extracao",
        "area_lavoura", "pasto_ha", "vpa_pib_2023", "credito", "contratos", "custeio", "investimento", "comercializacao",
        "industrializacao", "custeio_n", "investimento_n", "comercializacao_n", "industrializacao_n", "pronaf", "pronamp", "demais",
        "pronaf_n", "pronamp_n", "demais_n", "agricola", "pecuaria", "credito_2026", "contratos_2026", "credito_ha", "pronaf_pct",
        "psr_apolices", "psr_area", "psr_subvencao", "psr_premio", "psr_lim_garantia", "psr_area_pct", "gs_valor", "gs_pagamentos",
        "top_produtos", "animal_detalhe"]
for g in GEOS:
    r = ROW[g]
    c = C.get(g, {}) if C else {}
    c26 = CRED.get(2026, {}).get(g, {})
    ps = PSR.get(2025, {}).get(g, {})
    gsd = GS.get(2025, {}).get(g, {})
    ha = ha_agro.get(g)
    if not (vpa.get(g) or c or ps or gsd):
        continue
    an = {k: rnd(v.get(g)) for k, v in ANIMAL.items() if v.get(g)}
    rows.append([g, r[ci["name"]], r[ci["state"]], r[ci["population"]], rnd(r[ci["land_km2"]], 1), rnd(vpa.get(g)), rnd(lav_valor.get(g)),
                 rnd(ani_valor.get(g)), rnd(aq_valor.get(g)), rnd(silv.get(g)), rnd(extr.get(g)), rnd(lav_area.get(g)), rnd(PASTO.get(g)),
                 rnd(razao23.get(g), 2) if g in razao23 else None,
                 rnd(c.get("valor")), c.get("contratos"), *(rnd(c.get(f[0])) for f in FIN), *(c.get(f[0] + "_n") for f in FIN),
                 rnd(c.get("pronaf")), rnd(c.get("pronamp")), rnd(c.get("demais")), c.get("pronaf_n"), c.get("pronamp_n"), c.get("demais_n"),
                 rnd(c.get("agricola")), rnd(c.get("pecuaria")), rnd(c26.get("valor")), c26.get("contratos"),
                 rnd(c["valor"] / ha, 1) if c and ha and ha >= 50 else None,
                 rnd(c["pronaf"] / c["valor"] * 100, 1) if c and c.get("valor") else None,
                 rnd(ps.get("apolices")), rnd(ps.get("area_ha")), rnd(ps.get("subvencao")), rnd(ps.get("premio")), rnd(ps.get("lim_garantia")),
                 rnd(ps["area_ha"] / lav_area[g] * 100, 1) if ps and lav_area.get(g, 0) >= 100 else None,
                 rnd(gsd.get("valor")), gsd.get("pagamentos"), TOP_PROD.get(g, []), an])

# medianas (Brasil e UF) das métricas de razão, para a ficha
def quartis(vals):
    s = sorted(v for v in vals if v is not None)
    if not s:
        return None
    q = lambda p: s[min(len(s) - 1, int(round(p * (len(s) - 1))))]  # noqa: E731
    return {"n": len(s), "p25": round(q(0.25), 2), "p50": round(q(0.5), 2), "p75": round(q(0.75), 2)}


ix = {k: i for i, k in enumerate(COLS)}
RAZOES = ["credito_ha", "pronaf_pct", "vpa_pib_2023", "psr_area_pct"]
resumo = {"brasil": {k: quartis([r[ix[k]] for r in rows]) for k in RAZOES}, "uf": {}}
for uf in sorted({r[ix["uf"]] for r in rows}):
    rr = [r for r in rows if r[ix["uf"]] == uf]
    resumo["uf"][uf] = {k: quartis([r[ix[k]] for r in rr]) for k in RAZOES}

out = {
    "vintage": f"Crédito rural {ANOC} e 2026 (SICOR/BCB); PAM, PPM e PEVS {ANO} (IBGE); preços CEPEA 2015–2026; PSR 2025–2026; Garantia-Safra 2025–2026",
    "ano_producao": ANO, "ano_credito": ANOC,
    "nota": "Análise descritiva: somas, razões, médias mensais, medianas e rankings. Nenhum modelo, previsão ou inferência.",
    "columns": COLS, "rows": rows, "resumo": resumo,
    "partes_vpa": [{"id": i, "label": l, "total": round(sum(d.values()))} for i, l, d in PARTES],
    "produtos_brasil": [[n, round(float(v))] for n, v in PROD_BR.head(15).items()],
    "animal_brasil": {k: round(sum(v.values())) for k, v in ANIMAL.items()},
    "credito": {"anos": {str(a): v for a, v in CRED_BR.items()}, "programas": PROG_NOMES,
                "finalidades": [{"id": f[0], "label": f[1]} for f in FIN]},
    "psr": {str(a): v for a, v in PSR_BR.items()},
    "garantia_safra": {str(a): v for a, v in GS_BR.items()},
    "precos": precos,
    "precos_uf": conab_uf,
    "totais": {"vpa": round(VPA_BR), "vpa_2023": None if VPA23_BR is None else round(VPA23_BR), "pib_2023": None if PIB23_BR is None else round(PIB23_BR),
               "municipios_vpa": len(vpa)},
    "conferencia": CHECK,
}
json.dump(out, open(WEB / "agro.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"agro.json: {len(rows)} municípios, {len(precos)} séries de preços, {(WEB / 'agro.json').stat().st_size/1e6:.1f} MB")

ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(gr["id"] == "agro" for gr in ld["groups"]):
    ld["groups"].append({"id": "agro", "name": "Agronegócio e crédito rural"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for r in cdoc["rows"]:
        v = cols[f["key"]].get(r[ci["geoid"]])
        r.append(None if v is None else round(float(v), 2))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

SIDRA = "https://apisidra.ibge.gov.br/values"
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_agro.py"
NEW = [
    {"id": "ibge_vpa", "title": f"Valor da produção agropecuária municipal {ANO} (PAM, PPM, PEVS)", "publisher": "IBGE (SIDRA, tabelas 5457, 74, 3940, 291 e 289)",
     "homepage": "https://www.ibge.gov.br/estatisticas/economicas/agricultura-e-pecuaria/9117-producao-agricola-municipal-culturas-temporarias-e-permanentes.html",
     "license": "Dados públicos (IBGE)", "vintage": f"{ANO} (e 2023 para a razão com o PIB)",
     "description": "Valor da produção das lavouras (PAM), dos produtos de origem animal e da aquicultura (PPM) e da silvicultura e extração "
                    "vegetal (PEVS) por município, e área plantada das lavouras. Totais conferidos com o Brasil da mesma tabela.",
     "used_for": ["Lentes de valor da produção agro", "Painel Agro"],
     "files": [fileinfo("pam_total.csv", f"{SIDRA}/t/5457/n6/all/v/8331,216,215/p/2024,2025/c782/0"),
               fileinfo("pam_produtos_2025.csv.gz", f"{SIDRA}/t/5457/n6/in%20n3%20<UF>/v/215/p/2025/c782/allxt"),
               fileinfo("ppm_origem_animal.csv", f"{SIDRA}/t/74/n6/all/v/215/p/2024,2025/c80/all")]
              + ([fileinfo("valor_producao_2023.csv", f"{SIDRA}/t/5457,74,3940,291,289 (2023)")] if (RA / "valor_producao_2023.csv").exists() else [])},
    {"id": "cepea_precos", "title": "Indicadores de preços agropecuários CEPEA/ESALQ (2015–2026)", "publisher": "CEPEA/ESALQ-USP",
     "homepage": "https://www.cepea.org.br/br/indicador/", "license": "Uso permitido com citação da fonte (CEPEA/ESALQ-USP)",
     "vintage": "diário até 21/12/2026", "description": "Séries diárias dos indicadores de soja, milho, boi gordo, café, açúcar, algodão, arroz, "
     "trigo e etanol, resumidas em médias mensais nominais (R$).", "used_for": ["Gráficos de preços do painel Agro"],
     "files": [fileinfo(a, f"https://www.cepea.org.br/br/indicador/series/{a.split('_')[1]}.aspx?id={a.split('_')[2].split('.')[0]}") for a, *_ in SERIES if (RA / a).exists()]},
    {"id": "conab_precos", "title": "Preços recebidos pelo produtor por UF (Conab), 2025–2026", "publisher": "Conab, Portal de Informações Agropecuárias",
     "homepage": "https://portaldeinformacoes.conab.gov.br/", "license": "Dados públicos", "vintage": "mensal, 2025–2026",
     "description": "Preço médio mensal recebido pelo produtor por UF (R$/kg, convertido para a unidade de comercialização).",
     "used_for": ["Preço na UF, painel Agro"], "files": [fileinfo("conab_PrecosMensalUF.csv.gz", "https://portaldeinformacoes.conab.gov.br/downloads/arquivos/PrecosMensalUF.txt")]},
]
if SIC.exists():
    NEW.append({"id": "bcb_sicor", "title": f"Crédito rural por município, {ANOC}–2026 (SICOR, Matriz de Dados do Crédito Rural)",
                "publisher": "Banco Central do Brasil (API Olinda, serviço SICOR v2)",
                "homepage": "https://www.bcb.gov.br/estabilidadefinanceira/micrrural", "license": "Dados públicos (BCB)",
                "vintage": f"emissões de {ANOC} e de 2026 (jan–{CRED_MESES.get(2026, [0])[-1]:02d})",
                "description": "Valor e quantidade de contratos de crédito rural por município, finalidade, programa e atividade "
                               "(recurso CusteioInvestimentoComercialIndustrialSemFiltros) e totais por programa e UF (ProgramaSubprogramaRegiaoUF).",
                "used_for": ["Lentes de crédito rural e Pronaf", "Painel Agro"],
                "files": [fileinfo(f.name, "https://olinda.bcb.gov.br/olinda/servico/SICOR/versao/v2/odata/CusteioInvestimentoComercialIndustrialSemFiltros"
                                   f"?$filter=AnoEmissao eq '{f.stem.split('_')[2]}' and MesEmissao eq '{f.stem.split('_')[3][:2]}'") for f in SIC_FILES]
                         + [fileinfo(f.name, "https://olinda.bcb.gov.br/olinda/servico/SICOR/versao/v2/odata/ProgramaSubprogramaRegiaoUF")
                            for f in sorted(RA.glob("sicor_Programa_*.csv.gz"))]})
if (RA / "psr_mun.csv").exists():
    NEW.append({"id": "mapa_psr", "title": "Programa de Subvenção ao Prêmio do Seguro Rural (PSR), apólices 2025–2026", "publisher": "MAPA, SISSER (dados abertos)",
                "homepage": "https://dados.agricultura.gov.br/dataset/sisser3", "license": "Dados abertos (MAPA)", "vintage": "apólices de 2025 e 2026",
                "description": "Apólices, área segurada, prêmio, subvenção federal e limite de garantia somados por município do imóvel (pareado pelo nome e UF).",
                "used_for": ["Lente e ficha de seguro rural"], "files": [fileinfo("psr_mun.csv", "https://dados.agricultura.gov.br/dataset/sisser3")]})
if (RA / "garantia_safra_mes.csv").exists():
    NEW.append({"id": "cgu_garantia_safra", "title": "Garantia-Safra: pagamentos 2025–2026", "publisher": "CGU, Portal da Transparência",
                "homepage": "https://portaldatransparencia.gov.br/download-de-dados/garantia-safra", "license": "Dados públicos",
                "vintage": "pagamentos de jan/2025 a out/2026",
                "description": "Pagamentos mensais do Garantia-Safra somados por município (pareado pelo nome e UF).",
                "used_for": ["Ficha agro"], "files": [fileinfo("garantia_safra_mes.csv", "https://portaldatransparencia.gov.br/download-de-dados/garantia-safra/<AAAAMM>")]})
for s_ in NEW:
    s_["description"] += f" Coleta: {WF}."
src = json.load(open(WEB / "sources.json"))
src = [x for x in src if x["id"] not in {y["id"] for y in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
