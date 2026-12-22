"""Painel de conjuntura econômica mensal: lê raw_conjuntura/ (tools/coleta_conjuntura.py) e grava web/data/conjuntura.json.

Só dados oficiais observados (BCB/SGS, IBGE/SIDRA, MTE/Novo CAGED). Nenhuma expectativa, projeção ou modelo: os únicos
cálculos são diferenças (p.p.), variações percentuais entre duas datas, médias e somas de 12 meses, todos descritos em
docs/metodologia/conjuntura.md e marcados como "cálculo" no contrato (docs/DATA_CONTRACTS.md, conjuntura.json).
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RC, WEB = ROOT / "raw_conjuntura", ROOT / "web" / "data"
INICIO = "2015-01"
WF = "GitHub Actions, workflow coleta-agente / data (tools/coleta_conjuntura.py)"

UF_COD = {11: "RO", 12: "AC", 13: "AM", 14: "RR", 15: "PA", 16: "AP", 17: "TO", 21: "MA", 22: "PI", 23: "CE", 24: "RN",
          25: "PB", 26: "PE", 27: "AL", 28: "SE", 29: "BA", 31: "MG", 32: "ES", 33: "RJ", 35: "SP", 41: "PR", 42: "SC",
          43: "RS", 50: "MS", 51: "MT", 52: "GO", 53: "DF"}
UF_NOME = {"Rondônia": "RO", "Acre": "AC", "Amazonas": "AM", "Roraima": "RR", "Pará": "PA", "Amapá": "AP", "Tocantins": "TO",
           "Maranhão": "MA", "Piauí": "PI", "Ceará": "CE", "Rio Grande do Norte": "RN", "Paraíba": "PB", "Pernambuco": "PE",
           "Alagoas": "AL", "Sergipe": "SE", "Bahia": "BA", "Minas Gerais": "MG", "Espírito Santo": "ES",
           "Rio de Janeiro": "RJ", "São Paulo": "SP", "Paraná": "PR", "Santa Catarina": "SC", "Rio Grande do Sul": "RS",
           "Mato Grosso do Sul": "MS", "Mato Grosso": "MT", "Goiás": "GO", "Distrito Federal": "DF"}
REGIOES = {"N": "Norte", "NE": "Nordeste", "CO": "Centro-Oeste", "SE": "Sudeste", "S": "Sul"}

SGS_URL = "https://api.bcb.gov.br/dados/serie/bcdata.sgs.{c}/dados?formato=json"
SGS_PAGE = "https://www3.bcb.gov.br/sgspub/consultarvalores/telaCvsSelecionarSeries.paint"
SIDRA_PAGE = "https://sidra.ibge.gov.br/tabela/{t}"
CAGED_PAGE = "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/novo-caged"
CAGED_FTP = "ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED"


def r(x, d=2):
    return None if x is None or pd.isna(x) else round(float(x), d)


# ------------------------------------------------------------------ leitura
coleta = json.load(open(RC / "coleta.json"))
sgs = pd.read_csv(RC / "sgs.csv")
sgs_meta = json.load(open(RC / "sgs_meta.json"))
# A série 432 (Selic meta) traz a meta vigente até a próxima reunião do Copom, com datas futuras: corta no dia da coleta
# (última cotação diária da PTAX), para o painel só mostrar o que já aconteceu.
HOJE = sgs.loc[sgs.codigo == 1, "data"].max()
sgs = sgs[sgs["data"] <= HOJE].copy()
sgs["mes"] = sgs["data"].str[:7]


def sgs_mensal(code, how="last"):
    d = sgs[sgs.codigo == code].sort_values("data")
    if d.empty:
        raise SystemExit(f"SGS {code} ausente em raw_conjuntura/sgs.csv")
    s = d.groupby("mes")["valor"].agg(how)
    return s[s.index >= INICIO]


def sidra(t):
    d = pd.read_csv(RC / f"sidra_{t}.csv", dtype=str)
    d["v"] = pd.to_numeric(d["Valor"], errors="coerce")
    return d


# ------------------------------------------------------------------ séries nacionais
SERIES, OUT_SERIES = {}, []


def serie(id_, nome, s: pd.Series, unidade, tipo, fonte, codigo, url, freq="M", decimais=2, nota=None, rotulos=None):
    """s: índice 'AAAA-MM' (ou 'AAAAT1') → valor. tipo: taxa (variações em p.p.), nivel (em %), fluxo (somas)."""
    s = s.dropna().sort_index()
    SERIES[id_] = s
    OUT_SERIES.append({"id": id_, "nome": nome, "unidade": unidade, "tipo": tipo, "freq": freq, "fonte": fonte,
                       "codigo": codigo, "url": url, "nota": nota, "decimais": decimais,
                       "datas": list(s.index), "valores": [r(v, 4) for v in s.values],
                       **({"rotulos": rotulos} if rotulos else {})})
    return OUT_SERIES[-1]


def destaques(o, extra=()):
    s = SERIES[o["id"]]
    v, n = s.iloc[-1], len(s)
    lag_ant, lag_ano = (1, 12) if o["freq"] == "M" else ((3, 12) if o["freq"] == "TM" else (1, 4))
    nome_ant = {"M": "vs. mês anterior", "TM": "vs. trimestre móvel anterior", "T": "vs. trimestre anterior"}[o["freq"]]
    nome_ano = "vs. 12 meses antes" if o["freq"] != "T" else "vs. mesmo trimestre do ano anterior"
    out = []
    if o["tipo"] == "taxa":
        if n > lag_ant:
            out.append({"rotulo": nome_ant, "valor": r(v - s.iloc[-1 - lag_ant]), "unidade": "p.p."})
        if n > lag_ano:
            out.append({"rotulo": nome_ano, "valor": r(v - s.iloc[-1 - lag_ano]), "unidade": "p.p."})
    elif o["tipo"] == "nivel":
        if n > lag_ant:
            out.append({"rotulo": nome_ant, "valor": r(100 * (v / s.iloc[-1 - lag_ant] - 1)), "unidade": "%"})
        if n > lag_ano:
            out.append({"rotulo": nome_ano, "valor": r(100 * (v / s.iloc[-1 - lag_ano] - 1)), "unidade": "%"})
    elif o["tipo"] == "fluxo":
        ano = s.index[-1][:4]
        out.append({"rotulo": f"acumulado em {ano}", "valor": r(s[s.index.str[:4] == ano].sum(), 0), "unidade": o["unidade"]})
        if n >= 12:
            out.append({"rotulo": "soma dos últimos 12 meses", "valor": r(s.iloc[-12:].sum(), 0), "unidade": o["unidade"]})
    o["ultimo"] = {"data": s.index[-1], "valor": r(v, 4), "destaques": out + list(extra)}


def acum12(s: pd.Series) -> pd.Series:
    """Variação acumulada em 12 meses de um índice (%): média dos últimos 12 meses ÷ média dos 12 anteriores − 1."""
    m = s.rolling(12).mean()
    return 100 * (m / m.shift(12) - 1)


BCB = "Banco Central do Brasil (SGS)"
IBGE_IPCA = "IBGE, IPCA (SIDRA 7060)"
o = serie("selic", "Selic meta (Copom)", sgs_mensal(432, "last"), "% a.a.", "taxa", BCB, "SGS 432", SGS_URL.format(c=432),
          nota="Meta definida pelo Copom em vigor no último dia do mês (no mês corrente, na data da coleta).")
destaques(o)
o = serie("ipca_mes", "IPCA: variação no mês", sgs_mensal(433), "%", "taxa", BCB + " / IBGE", "SGS 433", SGS_URL.format(c=433))
destaques(o)
o = serie("ipca_12m", "IPCA: acumulado em 12 meses", sgs_mensal(13522), "%", "taxa", BCB + " / IBGE", "SGS 13522",
          SGS_URL.format(c=13522))
destaques(o)
ptax_dia = sgs[sgs.codigo == 1].sort_values("data").iloc[-1]
o = serie("ptax", "Dólar PTAX (venda, média do mês)", sgs_mensal(3698), "R$/US$", "nivel", BCB, "SGS 3698",
          SGS_URL.format(c=3698), decimais=4)
destaques(o, [{"rotulo": f"último dia útil ({pd.Timestamp(ptax_dia['data']).strftime('%d/%m/%Y')}, SGS 1)",
               "valor": r(ptax_dia["valor"], 4), "unidade": "R$/US$"}])
ibc_nsa = sgs_mensal(24363)
o = serie("ibcbr", "IBC-Br (com ajuste sazonal)", sgs_mensal(24364), "índice (2002 = 100)", "nivel", BCB, "SGS 24364",
          SGS_URL.format(c=24364), nota="Prévia mensal da atividade calculada pelo BCB; não é o PIB do IBGE.")
a12 = acum12(ibc_nsa)
destaques(o)
o["ultimo"]["destaques"] = [o["ultimo"]["destaques"][0],
                            {"rotulo": "acumulado em 12 meses (série sem ajuste, SGS 24363)", "valor": r(a12.iloc[-1]), "unidade": "%"}]

# IBCR: regiões (com ajuste, para o gráfico) e estados (sem ajuste, acumulado em 12 meses, para o mapa)
ibcr_reg, ibcr_uf = {}, {}
for code, m in sgs_meta.items():
    t = m.get("titulo_catalogo") or ""
    mm = re.search(r"IBCR-([A-Z]{1,2})", t)
    if not mm or not m["id"].startswith("ibcr_"):
        continue
    sigla, sa = mm.group(1), "ajuste sazonal" in t
    if "Região" in t or sigla in ("N", "NE", "CO") or (sigla in ("SE", "S") and "Região" in t):
        if sa:
            ibcr_reg[sigla] = int(code)
    elif not sa:
        ibcr_uf[sigla] = int(code)
assert len(ibcr_reg) == 5, ibcr_reg
for sig in ("N", "NE", "CO", "SE", "S"):
    c = ibcr_reg[sig]
    serie(f"ibcr_{sig.lower()}", f"IBCR {REGIOES[sig]} (com ajuste sazonal)", sgs_mensal(c), "índice (2002 = 100)", "nivel",
          BCB, f"SGS {c}", SGS_URL.format(c=c))
    destaques(OUT_SERIES[-1])

for id_, code, nome in (("credito_pf", 20541, "Crédito: saldo pessoas físicas"), ("credito_pj", 20540, "Crédito: saldo pessoas jurídicas")):
    o = serie(id_, nome, sgs_mensal(code) / 1000, "R$ bilhões", "nivel", BCB, f"SGS {code}", SGS_URL.format(c=code),
              nota="Saldo em reais correntes (sem descontar a inflação); SGS publica em R$ milhões.", decimais=1)
    destaques(o)
for id_, code, nome in (("inad_total", 21082, "Inadimplência: total"), ("inad_pf", 21084, "Inadimplência: pessoas físicas"),
                        ("inad_pj", 21083, "Inadimplência: pessoas jurídicas")):
    o = serie(id_, nome, sgs_mensal(code), "%", "taxa", BCB, f"SGS {code}", SGS_URL.format(c=code),
              nota="Percentual da carteira com atraso acima de 90 dias.")
    destaques(o)

# Desocupação mensal (trimestre móvel; o código é o último mês do trimestre)
d = sidra(6381)
d["mes"] = d["Trimestre Móvel (Código)"].str[:4] + "-" + d["Trimestre Móvel (Código)"].str[4:]
d = d[d.mes >= INICIO]
o = serie("desocupacao", "Taxa de desocupação (trimestre móvel)", d.set_index("mes")["v"], "%", "taxa",
          "IBGE, PNAD Contínua (SIDRA 6381)", "SIDRA 6381", SIDRA_PAGE.format(t=6381), freq="TM", decimais=1,
          rotulos=list(d["Trimestre Móvel"]),
          nota="Cada ponto é o trimestre móvel que termina no mês indicado (ex.: ago-set-out).")
destaques(o)

# ------------------------------------------------------------------ séries por UF
UFS = []


def uf_indicador(id_, nome, df: pd.DataFrame, unidade, escala, fonte, url, freq="M", nota=None, nomes=None, decimais=1):
    """df: índice = datas, colunas = siglas de UF."""
    df = df.sort_index()
    UFS.append({"id": id_, "nome": nome, "unidade": unidade, "escala": escala, "freq": freq, "fonte": fonte, "url": url,
                "nota": nota, "decimais": decimais, "datas": list(df.index),
                "valores": {uf: [r(v, 4) for v in df[uf].values] for uf in df.columns},
                **({"nomes": nomes} if nomes else {})})


d = sidra(4099)
d = d[d["Nível Territorial (Código)"] == "3"].copy()
d["uf"] = d["Brasil e Unidade da Federação"].map(UF_NOME)
d["tri"] = d["Trimestre (Código)"].str[:4] + "T" + d["Trimestre (Código)"].str[5:]
p = d[d.tri >= "2015"].pivot(index="tri", columns="uf", values="v")
assert p.shape[1] == 27, p.columns
uf_indicador("desocupacao_uf", "Taxa de desocupação por UF (trimestral)", p, "%", "seq",
             "IBGE, PNAD Contínua (SIDRA 4099)", SIDRA_PAGE.format(t=4099), freq="T")
dbr = sidra(4099)
dbr = dbr[dbr["Nível Territorial (Código)"] == "1"]
dbr["tri"] = dbr["Trimestre (Código)"].str[:4] + "T" + dbr["Trimestre (Código)"].str[5:]
o = serie("desocupacao_tri", "Taxa de desocupação (trimestral)", dbr[dbr.tri >= "2015"].set_index("tri")["v"], "%", "taxa",
          "IBGE, PNAD Contínua (SIDRA 4099)", "SIDRA 4099", SIDRA_PAGE.format(t=4099), freq="T", decimais=1)
destaques(o)

# IBCR por estado: acumulado em 12 meses (série sem ajuste)
p = pd.DataFrame({uf: acum12(sgs_mensal(c)) for uf, c in sorted(ibcr_uf.items())}).dropna(how="all")
uf_indicador("ibcr_uf_12m", "IBCR estadual: atividade acumulada em 12 meses", p, "%", "div", BCB,
             SGS_PAGE, nota=f"O BCB calcula o IBCR para {p.shape[1]} estados; os demais ficam sem dado.",
             nomes={uf: f"SGS {c}" for uf, c in ibcr_uf.items()})

# IPCA por região metropolitana / município (7060): 12 meses e mês
d = sidra(7060)
loc = "Brasil, Região Metropolitana até 2020 e Município"
d = d[d[loc] != "Brasil"].copy()
d["uf"] = d[loc].str[-2:]
d["mes"] = d["Mês (Código)"].str[:4] + "-" + d["Mês (Código)"].str[4:]
nomes = {uf: n.rsplit(" - ", 1)[0] for uf, n in zip(d.uf, d[loc])}
assert d.groupby("uf")[loc].nunique().max() == 1
for var, id_, nome in (("2265", "ipca_rm_12m", "IPCA acumulado em 12 meses por região metropolitana"),
                       ("63", "ipca_rm_mes", "IPCA no mês por região metropolitana")):
    p = d[d["Variável (Código)"] == var].pivot(index="mes", columns="uf", values="v")
    uf_indicador(id_, nome, p, "%", "seq" if var == "2265" else "div", IBGE_IPCA, SIDRA_PAGE.format(t=7060),
                 nota="O IPCA cobre 16 áreas (10 regiões metropolitanas e 6 capitais); a cor pinta a UF inteira com o "
                      "índice da sua área, os outros estados não têm índice próprio.", nomes=nomes, decimais=2)

# Novo CAGED por UF: série histórica (caged_uf_2020.csv) + janela recente (caged_uf_recente.csv) sobrepõe os meses que ela
# cobre; sem a histórica, os meses antigos vêm do conjuntura.json anterior.
def caged_csv(n):
    p = RC / n
    if not p.exists():
        return None
    c = pd.read_csv(p, dtype={"competencia": str})
    c = c[c.uf.isin(UF_COD)]
    c["uf"] = c.uf.map(UF_COD)
    c["mes"] = c.competencia.str[:4] + "-" + c.competencia.str[4:]
    return c.pivot_table(index="mes", columns="uf", values="saldo", aggfunc="sum")


def caged_csv_br(n):
    p = RC / n
    if not p.exists():
        return None
    c = pd.read_csv(p, dtype={"competencia": str})
    c["mes"] = c.competencia.str[:4] + "-" + c.competencia.str[4:]
    return c.groupby("mes")[["admissoes", "desligamentos", "saldo"]].sum()


hist, rec = caged_csv("caged_uf_2020.csv"), caged_csv("caged_uf_recente.csv")
hist_br, rec_br = caged_csv_br("caged_uf_2020.csv"), caged_csv_br("caged_uf_recente.csv")
caged_origem = []
if hist is None:
    old = json.load(open(WEB / "conjuntura.json")) if (WEB / "conjuntura.json").exists() else None
    ou = next((u for u in (old or {}).get("uf", []) if u["id"] == "caged_uf"), None)
    os_ = next((s for s in (old or {}).get("series", []) if s["id"] == "caged"), None)
    if ou and os_:
        hist = pd.DataFrame(ou["valores"], index=ou["datas"])
        hist_br = pd.DataFrame({"saldo": os_["valores"]}, index=os_["datas"])
        caged_origem.append("meses anteriores à janela recente: conjuntura.json anterior")
else:
    caged_origem.append("caged_uf_2020.csv (desde jan/2020)")
if rec is not None:
    caged_origem.append("caged_uf_recente.csv")
parts = [x for x in (hist, rec) if x is not None]
if not parts:
    sys.exit("sem dados do Novo CAGED em raw_conjuntura/")
cu = pd.concat(parts)
cu = cu[~cu.index.duplicated(keep="last")].sort_index()
cb = pd.concat([x for x in (hist_br, rec_br) if x is not None])
cb = cb[~cb.index.duplicated(keep="last")].sort_index()
cu = cu[cu.index >= "2020-01"]
cb = cb[cb.index >= "2020-01"]
nota_caged = ("Saldo = admissões − desligamentos, por competência, somando as declarações no prazo (CAGEDMOV), fora do "
              "prazo (CAGEDFOR) e descontando as excluídas (CAGEDEXC) dos microdados do PDET: é a série com ajustes. "
              "Meses recentes ainda recebem declarações fora do prazo.")
o = serie("caged", "Novo CAGED: saldo de empregos formais", cb["saldo"], "vagas", "fluxo", "MTE, Novo CAGED (microdados PDET)",
          "CAGEDMOV/FOR/EXC", CAGED_PAGE, decimais=0, nota=nota_caged)
destaques(o)
uf_indicador("caged_uf", "Novo CAGED: saldo de empregos no mês por UF", cu, "vagas", "div",
             "MTE, Novo CAGED (microdados PDET)", CAGED_PAGE, nota=nota_caged, decimais=0)
uf_indicador("caged_uf_12m", "Novo CAGED: saldo dos últimos 12 meses por UF", cu.rolling(12).sum().dropna(how="all"),
             "vagas", "div", "MTE, Novo CAGED (microdados PDET)", CAGED_PAGE,
             nota="Soma dos saldos mensais dos 12 meses até o mês indicado. " + nota_caged, decimais=0)
# conferência interna: soma das UFs = Brasil (a diferença são registros sem UF)
dif = (cb["saldo"] - cu.sum(axis=1)).abs().max()
print(f"CAGED: {len(cb)} meses {cb.index[0]}–{cb.index[-1]}; maior diferença Brasil − soma UFs: {dif:.0f}")

# ------------------------------------------------------------------ gráficos
GRAFICOS = [
    {"id": "juros", "titulo": "Juros e inflação", "tipo": "linha", "series": ["selic", "ipca_12m"], "unidade": "%",
     "nota": "Selic meta (% a.a.) e IPCA acumulado em 12 meses: a distância entre as duas é a leitura simples do juro real."},
    {"id": "ipca", "titulo": "IPCA no mês", "tipo": "barra", "series": ["ipca_mes"], "unidade": "%"},
    {"id": "cambio", "titulo": "Dólar PTAX", "tipo": "linha", "series": ["ptax"], "unidade": "R$/US$"},
    {"id": "atividade", "titulo": "Atividade: IBC-Br e IBCR regionais", "tipo": "linha",
     "series": ["ibcbr", "ibcr_n", "ibcr_ne", "ibcr_co", "ibcr_se", "ibcr_s"], "unidade": "índice (2002 = 100)"},
    {"id": "credito", "titulo": "Crédito: saldo da carteira", "tipo": "linha", "series": ["credito_pf", "credito_pj"],
     "unidade": "R$ bilhões"},
    {"id": "inadimplencia", "titulo": "Inadimplência (atraso > 90 dias)", "tipo": "linha",
     "series": ["inad_total", "inad_pf", "inad_pj"], "unidade": "%"},
    {"id": "desocupacao", "titulo": "Desocupação (PNAD Contínua)", "tipo": "linha", "series": ["desocupacao"], "unidade": "%"},
    {"id": "caged", "titulo": "Novo CAGED: saldo mensal", "tipo": "barra", "series": ["caged"], "unidade": "vagas"},
]
CARTOES = ["selic", "ipca_mes", "ipca_12m", "ptax", "ibcbr", "credito_pf", "credito_pj", "inad_total", "desocupacao", "caged"]
ids = {s["id"] for s in OUT_SERIES}
assert all(i in ids for g in GRAFICOS for i in g["series"]) and all(c in ids for c in CARTOES)

# ------------------------------------------------------------------ conferências (falha o passo se algo vier errado)
S = SERIES
assert 0 < S["selic"].iloc[-1] < 30 and 0 < S["ptax"].iloc[-1] < 15
assert abs(S["ipca_12m"].iloc[-1]) < 30 and abs(S["ipca_mes"].iloc[-1]) < 5
# IPCA 12 meses do SGS = composição das 12 variações mensais (tolerância de arredondamento)
comp = 100 * ((1 + S["ipca_mes"].iloc[-12:] / 100).prod() - 1)
assert abs(comp - S["ipca_12m"].iloc[-1]) < 0.06, (comp, S["ipca_12m"].iloc[-1])
# IPCA do SGS (433) = IPCA Brasil da SIDRA 7060 no mesmo mês
d7 = sidra(7060)
br7 = d7[(d7[loc] == "Brasil") & (d7["Variável (Código)"] == "63")]
br7 = br7.set_index(br7["Mês (Código)"].str[:4] + "-" + br7["Mês (Código)"].str[4:])["v"]
comum = br7.index.intersection(S["ipca_mes"].index)
assert (br7[comum] - S["ipca_mes"][comum]).abs().max() < 0.011
assert 1 < S["desocupacao"].iloc[-1] < 30
assert abs(S["inad_total"].iloc[-1] - S["inad_pf"].iloc[-1]) < 10

# ------------------------------------------------------------------ saída
gerado = HOJE
doc = {
    "versao": 1,
    "atualizado": gerado,
    "nota": "Só dados oficiais observados (BCB, IBGE, MTE). Nenhuma expectativa ou projeção. Variações em p.p. e %, médias "
            "e somas de 12 meses são cálculos simples deste projeto sobre os dados oficiais (docs/metodologia/conjuntura.md).",
    "cartoes": CARTOES,
    "graficos": GRAFICOS,
    "series": OUT_SERIES,
    "uf": UFS,
    "coleta": {k: {kk: v.get(kk) for kk in ("ok", "edicao", "url")} for k, v in coleta.items()},
    "caged_origem": caged_origem,
}
json.dump(doc, open(WEB / "conjuntura.json", "w"), ensure_ascii=False, separators=(",", ":"))


def fileinfo(name, url):
    p = RC / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


NEW = [
    {"id": "bcb_sgs_conjuntura", "title": "Sistema Gerenciador de Séries Temporais (SGS) do Banco Central", "publisher": "Banco Central do Brasil",
     "homepage": SGS_PAGE, "license": "Dados abertos (Lei 12.527/2011)", "vintage": f"até {gerado}",
     "description": "Selic meta (432), IPCA (433, 13522), PTAX (1, 3698), IBC-Br (24363, 24364), IBCR regionais e estaduais, "
                    "saldo de crédito PF/PJ (20541, 20540) e inadimplência (21082–21084).",
     "used_for": ["Painel de conjuntura"], "files": [fileinfo("sgs.csv", SGS_URL.format(c="{codigo}"))]},
    {"id": "ibge_sidra_conjuntura", "title": "IBGE/SIDRA: IPCA por região (7060) e PNAD Contínua (6381, 4099)", "publisher": "IBGE",
     "homepage": "https://sidra.ibge.gov.br", "license": "Dados abertos", "vintage": f"IPCA até {S['ipca_mes'].index[-1]}, "
     f"desocupação até {S['desocupacao'].index[-1]} (trim. móvel) e {S['desocupacao_tri'].index[-1]}",
     "description": "IPCA mensal e em 12 meses por região metropolitana; taxa de desocupação mensal (trimestre móvel) e trimestral por UF.",
     "used_for": ["Painel de conjuntura"],
     "files": [fileinfo(f"sidra_{t}.csv", SIDRA_PAGE.format(t=t)) for t in (7060, 6381, 4099)]},
    {"id": "mte_novo_caged_conjuntura", "title": "Novo CAGED: saldo mensal por UF desde 2020", "publisher": "Ministério do Trabalho e Emprego (PDET)",
     "homepage": CAGED_PAGE, "license": "Dados abertos", "vintage": f"{cb.index[0]} a {cb.index[-1]}",
     "description": "Saldo (admissões − desligamentos) por competência e UF, dos microdados CAGEDMOV + CAGEDFOR − CAGEDEXC.",
     "used_for": ["Painel de conjuntura"],
     "files": [fileinfo(n, CAGED_FTP) for n in ("caged_uf_2020.csv", "caged_uf_recente.csv") if (RC / n).exists()]},
]
for s in NEW:
    s["description"] += f" Coleta: {WF}."
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
kb = (WEB / "conjuntura.json").stat().st_size / 1024
print(f"conjuntura.json: {len(OUT_SERIES)} séries, {len(UFS)} indicadores por UF, {kb:.0f} kB; atualizado {gerado}")
for sid in CARTOES:
    o = next(s for s in OUT_SERIES if s["id"] == sid)
    print(f"  {sid:12} {o['ultimo']['data']} {o['ultimo']['valor']} {o['unidade']} | " +
          "; ".join(f"{d['rotulo']}: {d['valor']} {d['unidade']}" for d in o["ultimo"]["destaques"]))
