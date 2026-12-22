"""Brasil: indicadores DESCRITIVOS de economia regional (metodologia didática em docs/metodologia/regional.md).

1. Quociente locacional (QL) do emprego formal por seção CNAE 2.0 e município, RAIS 2025 e 2015.
2. Shift-share clássico (Dunn 1960) do emprego formal 2015→2025: componentes nacional, estrutural e diferencial.
3. Desigualdade entre municípios do PIB per capita 2002–2023: Gini e Theil T, com o Theil T decomposto em
   "entre" e "dentro" de UFs e de grandes regiões.
4. Diversificação do emprego: índice de Hirschman-Herfindahl (HHI) e entropia de Shannon por seção CNAE.

Tudo aqui é conta contábil/descritiva sobre dados oficiais: não há modelo, regressão nem previsão.

Entradas: raw_regional2/rais_<ano>_*.csv (microdados RAIS do PDET/MTE reduzidos no GitHub Actions por
tools/coleta_regional2.py a vínculos ativos em 31/12 por município × divisão CNAE) e a série do PIB dos Municípios
(analysis/data/pib_municipios_2002_2023.parquet; se faltar, é montada com analysis/build_dataset.py).
Saídas: lentes do grupo "regional" (lenses.json), colunas no counties.json, fonte no sources.json e o painel em
web/data/regional.json (tabelas nacionais, validação, shift-share por UF/região, séries de desigualdade) e
web/data/regional_mun.json (emprego por seção de cada município em 2015 e 2025, carregado sob demanda).
"""

from __future__ import annotations

import hashlib
import json
import math
import pickle
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pipeline.core.hexgrid import HexGrid  # noqa: E402

RR, WEB = ROOT / "raw_regional2", ROOT / "web" / "data"
SERIE = ROOT / "analysis" / "data" / "pib_municipios_2002_2023.parquet"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
SIZE = grid.size
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_regional2.py"
DOC = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/regional.md"
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}

# --- parcelas município → hex e município majoritário de cada hex (as mesmas do econ_br/analysis_br) ---------------
tot = Counter()
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
major = {}
for cell, cnt in W["cell_mun_pts"].items():
    if not cnt:
        continue
    major[cell] = mun_ids[cnt.most_common(1)[0][0]]
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
cdoc = json.load(open(WEB / "counties.json"))
ci = {k: j for j, k in enumerate(cdoc["columns"])}
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede
    g = r[ci["geoid"]]
    if not share.get(g) and r[ci["cell"]] is not None:
        share[g] = [(r[ci["cell"]], 1.0)]
        major.setdefault(r[ci["cell"]], g)
GEOS = [r[ci["geoid"]] for r in cdoc["rows"]]
NAME = {r[ci["geoid"]]: r[ci["name"]] for r in cdoc["rows"]}
UFOF = {r[ci["geoid"]]: r[ci["state"]] for r in cdoc["rows"]}
geo6 = {g[:6]: g for g in GEOS}
REG = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
UF_SIGLA = {g[:2]: UFOF[g] for g in GEOS}


def spread(values: dict) -> list:
    out = [0.0] * SIZE
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0):
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(SIZE)]


def by_major(values: dict, digits=None):
    out = []
    for i in range(SIZE):
        v = values.get(major.get(i)) if owner[i] >= 0 else None
        if v is None or (isinstance(v, float) and not math.isfinite(v)):
            out.append(None)
        else:
            out.append(round(v, digits) if digits is not None else v)
    return out


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fmt(x, d=2):
    return f"{x:,.{d}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def fmt_int(x):
    return f"{int(round(x)):,}".replace(",", ".")


def fileinfo(path: Path, url):
    return {"file": path.name, "url": url, "retrieved": "2026-12-22", "bytes": path.stat().st_size,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest()}


cols, fields, lenses, NEW = {}, [], [], []
OUT: dict = {"version": 1, "doc": DOC}


def add_col(key, label, fmt_, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt_, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt_, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None, categories=None):
    L = {"id": id_, "group": "regional", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt_, "scale": scale,
         "higher_is": higher, "source": source, "description": desc, "values": vals}
    if categories:
        L.update(categories=categories, ramp=[c["color"] for c in categories], domain=[0, len(categories) - 1])
    else:
        d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
        L.update(ramp=US[ramp], domain=[round(d[0], 4), round(d[1], 4)])
    if note:
        L["note"] = note
    lenses.append(L)


# =================================================================================================================
# CNAE 2.0: seções (IBGE/CONCLA) e as divisões (2 dígitos) que formam cada uma
# =================================================================================================================
SECOES = {
    "A": ("Agropecuária, produção florestal, pesca e aquicultura", "Agropecuária", range(1, 4), "#7fbf3f"),
    "B": ("Indústrias extrativas", "Extrativa (mineração, petróleo)", range(5, 10), "#8c6d4f"),
    "C": ("Indústrias de transformação", "Indústria de transformação", range(10, 34), "#d9823b"),
    "D": ("Eletricidade e gás", "Eletricidade e gás", range(35, 36), "#f2c14e"),
    "E": ("Água, esgoto, atividades de gestão de resíduos e descontaminação", "Água, esgoto e resíduos", range(36, 40), "#5fb7b0"),
    "F": ("Construção", "Construção", range(41, 44), "#c0573e"),
    "G": ("Comércio; reparação de veículos automotores e motocicletas", "Comércio", range(45, 48), "#4fa3e0"),
    "H": ("Transporte, armazenagem e correio", "Transporte e logística", range(49, 54), "#3d6fb6"),
    "I": ("Alojamento e alimentação", "Alojamento e alimentação", range(55, 57), "#e07bb0"),
    "J": ("Informação e comunicação", "Informação e comunicação", range(58, 64), "#9a7fe0"),
    "K": ("Atividades financeiras, de seguros e serviços relacionados", "Finanças e seguros", range(64, 67), "#2e9e6a"),
    "L": ("Atividades imobiliárias", "Imobiliário", range(68, 69), "#a3a3a3"),
    "M": ("Atividades profissionais, científicas e técnicas", "Serviços profissionais e técnicos", range(69, 76), "#6c8ebf"),
    "N": ("Atividades administrativas e serviços complementares", "Serviços administrativos", range(77, 83), "#b3a36b"),
    "O": ("Administração pública, defesa e seguridade social", "Administração pública", range(84, 85), "#b07ce0"),
    "P": ("Educação", "Educação", range(85, 86), "#e8a33d"),
    "Q": ("Saúde humana e serviços sociais", "Saúde e assistência social", range(86, 89), "#d84f5f"),
    "R": ("Artes, cultura, esporte e recreação", "Artes, cultura e lazer", range(90, 94), "#c27ad6"),
    "S": ("Outras atividades de serviços", "Outros serviços", range(94, 97), "#8fa6bd"),
    "T": ("Serviços domésticos", "Serviços domésticos", range(97, 98), "#6b6b6b"),
    "U": ("Organismos internacionais e outras instituições extraterritoriais", "Organismos internacionais", range(99, 100), "#555555"),
}
SEC_OF = {f"{d:02d}": s for s, (_, _, rg, _) in SECOES.items() for d in rg}
SECS = list(SECOES)
NOME = {s: v[0] for s, v in SECOES.items()}
CURTO = {s: v[1] for s, v in SECOES.items()}
COR = {s: v[3] for s, v in SECOES.items()}
# Fora do ranking de especialização: administração pública (existe em todo município e não é "vocação" produtiva),
# serviços domésticos e organismos internacionais (quase nada de emprego formal). Continuam no total, no HHI,
# na entropia e no shift-share.
FORA_ESP = {"O", "T", "U"}
MIN_EMP = 50  # vínculos mínimos na seção para contar como especialização (evita QL alto com 2 ou 3 empregos)
# Áreas mínimas comparáveis (AMC) para 2015→2025: Boa Esperança do Norte (MT) foi instalado em 2025 com território
# desmembrado de Sorriso e Nova Ubiratã; no shift-share os três entram somados.
AMC = {"5101837": "AMC Sorriso", "5107925": "AMC Sorriso", "5106240": "AMC Sorriso"}
AMC_NOME = "Sorriso + Nova Ubiratã + Boa Esperança do Norte (MT)"

# Totais oficiais divulgados pelo MTE (vínculos ativos em 31/12), para conferir a redução dos microdados.
OFICIAL = {
    2025: {"total": 59_970_945, "fonte": "MTE, Sumário Executivo da RAIS 2025 (maio/2026), tabelas 5 e 6",
           "url": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais/rais-2025/SumrioExecutivo_RAIS20251.pdf",
           "por_uf": {"RO": 432740, "AC": 192323, "AM": 887843, "RR": 158562, "PA": 1575756, "AP": 184387, "TO": 437580,
                      "MA": 1064538, "PI": 637549, "CE": 2044831, "RN": 740730, "PB": 906586, "PE": 2070688, "AL": 710386,
                      "SE": 505020, "BA": 3005986, "MG": 6256666, "ES": 1127414, "RJ": 4871282, "SP": 16158390, "PR": 3806237,
                      "SC": 2920910, "RS": 3326988, "MS": 851193, "MT": 1255349, "GO": 1986268, "DF": 1851678},
           # grupamentos do Sumário Executivo (tabela 6), comparáveis às seções: A; B+C+D+E; F; G; H a U
           "grupamentos": {"Agropecuária (A)": [["A"], 1_812_263], "Indústria geral (B–E)": [["B", "C", "D", "E"], 9_016_940],
                           "Construção (F)": [["F"], 2_956_623], "Comércio (G)": [["G"], 10_486_872],
                           "Serviços (H–U)": [list("HIJKLMNOPQRSTU"), 35_694_977]}},
    2015: {"total": 48_060_807, "fonte": "MTE, RAIS 2015 (divulgação de set/2016: 48,06 milhões de vínculos ativos em 31/12/2015)",
           "url": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais", "por_uf": {}, "grupamentos": {}},
}


# =================================================================================================================
# RAIS: leitura e conferência com o oficial
# =================================================================================================================
def load_rais(ano):
    parts = sorted(RR.glob(f"rais_{ano}_*.csv"))
    if not parts:
        return None, None, parts
    df = pd.concat([pd.read_csv(p, dtype={"municipio": str, "divisao": str}) for p in parts], ignore_index=True)
    total = int(df.vinculos.sum())
    df["geo"] = df.municipio.map(geo6)
    df["sec"] = df.divisao.map(SEC_OF)
    sem_mun = df[df.geo.isna()]
    sem_sec = df[df.geo.notna() & df.sec.isna()]
    info = {"total_microdados": total, "sem_municipio": int(sem_mun.vinculos.sum()), "sem_secao": int(sem_sec.vinculos.sum()),
            "codigos_sem_municipio": sorted(sem_mun.municipio.unique().tolist())[:20], "arquivos": [p.name for p in parts]}
    # total por UF de TODOS os vínculos com município válido (inclusive CNAE ignorada), para comparar com o oficial
    ok = df[df.geo.notna()]
    info["por_uf"] = {k: int(v) for k, v in ok.groupby(ok.geo.map(UFOF)).vinculos.sum().items()}
    df = df[df.geo.notna() & df.sec.notna()]
    mat = df.pivot_table(index="geo", columns="sec", values="vinculos", aggfunc="sum", fill_value=0).reindex(columns=SECS, fill_value=0)
    info["total_municipal"] = int(mat.values.sum())
    info["municipios"] = int((mat.sum(axis=1) > 0).sum())
    info["por_secao"] = {s: int(v) for s, v in mat.sum(axis=0).items()}
    return mat.astype(np.int64), info, parts


rep = {}
for p in sorted(RR.glob("coleta*.json")):
    rep.update(json.load(open(p)))
E25, I25, P25 = load_rais(2025)
E15, I15, P15 = load_rais(2015)
VALID = {}
for ano, info in ((2025, I25), (2015, I15)):
    if not info:
        continue
    of = OFICIAL[ano]
    v = {"ano": ano, "microdados": info["total_microdados"], "usado": info["total_municipal"], "oficial": of["total"],
         "desvio": round(info["total_microdados"] / of["total"] - 1, 6), "fonte_oficial": of["fonte"], "url_oficial": of["url"],
         "sem_municipio": info["sem_municipio"], "sem_secao": info["sem_secao"], "municipios": info["municipios"]}
    if of["por_uf"]:
        v["por_uf"] = {uf: [info["por_uf"].get(uf, 0), n] for uf, n in of["por_uf"].items()}
        dv = {uf: a / b - 1 for uf, (a, b) in v["por_uf"].items()}
        v["uf_desvio_max"] = [max(dv, key=lambda k: abs(dv[k])), round(max(dv.values(), key=abs), 6)]
    if of["grupamentos"]:
        v["grupamentos"] = {k: [sum(info["por_secao"][s] for s in ss), n] for k, (ss, n) in of["grupamentos"].items()}
    VALID[ano] = v
    print(f"RAIS {ano}: microdados {info['total_microdados']:,} vs oficial {of['total']:,} ({v['desvio']:+.3%}); "
          f"sem município {info['sem_municipio']:,}; sem seção {info['sem_secao']:,}; {info['municipios']} municípios"
          + (f"; maior desvio por UF {v['uf_desvio_max'][0]} {v['uf_desvio_max'][1]:+.3%}" if "uf_desvio_max" in v else ""))
    if "grupamentos" in v:
        print("   grupamentos (microdados vs oficial):", {k: f"{a / b - 1:+.2%}" for k, (a, b) in v["grupamentos"].items()})
    assert abs(v["desvio"]) < 0.01, f"RAIS {ano}: total dos microdados difere do oficial em {v['desvio']:+.2%}"
OUT["validacao"] = VALID
OUT["secoes"] = {s: {"nome": NOME[s], "curto": CURTO[s], "cor": COR[s]} for s in SECS}
OUT["parametros"] = {"min_emp": MIN_EMP, "fora_especializacao": sorted(FORA_ESP)}
OUT["nomes"] = {g: [NAME[g], UFOF[g]] for g in GEOS}


def ql_matrix(E: pd.DataFrame) -> pd.DataFrame:
    """QLᵢⱼ = (Eᵢⱼ / Eⱼ) / (Eᵢ / E): peso da seção i no município j dividido pelo peso dela no Brasil."""
    ej = E.sum(axis=1)
    ei = E.sum(axis=0)
    return E.div(ej, axis=0).div(ei / ei.sum(), axis=1)


def especializacoes(E, Q, g):
    """Seções com QL > 1 e ≥ MIN_EMP vínculos (fora O, T, U), em ordem decrescente de QL."""
    cand = [s for s in SECS if s not in FORA_ESP]
    q, e = Q.loc[g, cand], E.loc[g, cand]
    return q[(q > 1) & (e >= MIN_EMP)].sort_values(ascending=False)


# =================================================================================================================
# 1. Quociente locacional e especialização
# =================================================================================================================
if E25 is not None:
    Q25 = ql_matrix(E25)
    emp25 = E25.sum(axis=1)
    nat25 = E25.sum(axis=0)
    Q15 = ql_matrix(E15) if E15 is not None else None
    esp, top3, qlmax, n_esp, esp15 = {}, {}, {}, {}, {}
    for g in E25.index:
        ok = especializacoes(E25, Q25, g)
        n_esp[g] = int(len(ok))
        if len(ok):
            s = ok.index[0]
            esp[g], qlmax[g] = s, float(ok.iloc[0])
            top3[g] = "; ".join(f"{CURTO[x]} (QL {fmt(ok[x])}, {fmt_int(E25.at[g, x])} vínc.)" for x in ok.index[:3])
    if Q15 is not None:
        for g in E15.index:
            ok = especializacoes(E15, Q15, g)
            if len(ok):
                esp15[g] = ok.index[0]
    cand = [s for s in SECS if s not in FORA_ESP]
    cats = [{"id": i, "name": CURTO[s], "color": COR[s], "description": f"Seção {s} da CNAE 2.0: {NOME[s]}"} for i, s in enumerate(cand)]
    cats.append({"id": len(cats), "name": "Sem especialização clara", "color": "#3a3f47",
                 "description": f"Nenhuma seção (fora adm. pública) com QL > 1 e ao menos {MIN_EMP} vínculos formais."})
    cidx = {s: i for i, s in enumerate(cand)}
    catv = {g: (cidx[esp[g]] if g in esp else len(cats) - 1) for g in GEOS if g in E25.index}
    add_lens("especializacao_ql_2025", "Especialização (QL do emprego 2025)", "🏭", "i-manufacturing", "seção da CNAE", "category", None,
             "neutral", "mte_rais_microdados",
             f"Setor (seção CNAE 2.0) em que o município é mais especializado no emprego formal: o de maior quociente locacional "
             f"QL = (emprego do setor no município ÷ emprego do município) ÷ (emprego do setor no Brasil ÷ emprego do Brasil), "
             f"entre os setores com QL > 1 e pelo menos {MIN_EMP} vínculos, sem administração pública. RAIS 2025 (31/12). "
             "Cada hex mostra o município que ocupa a maior parte dele.",
             by_major(catv), categories=cats,
             note="Cálculo do brasilciv sobre dado oficial (RAIS). QL mede concentração relativa do emprego formal, não produção; "
                  "o emprego informal e o agro familiar ficam de fora.")
    add_lens("ql_max_2025", "Grau de especialização (maior QL, 2025)", "🎯", "i-manufacturing", "QL", "float", "density", "neutral",
             "mte_rais_microdados",
             f"Quociente locacional do setor mais especializado do município (RAIS 2025; QL > 1 e ≥ {MIN_EMP} vínculos, sem adm. pública). "
             "QL 3 = o setor pesa três vezes mais no emprego local do que no emprego do Brasil.",
             by_major(qlmax, 2), scale="log", domain=[1.0, 20.0], note="Cálculo do brasilciv sobre a RAIS 2025.")
    for s, key, emoji, icon in (("A", "ql_agro_2025", "🌾", "i-agriculture"), ("C", "ql_industria_2025", "⚙️", "i-manufacturing"),
                                ("B", "ql_extrativa_2025", "⛏️", "i-mining")):
        add_lens(key, f"QL {CURTO[s].split(' (')[0].lower()} (2025)", emoji, icon, "QL", "float", "density", "neutral",
                 "mte_rais_microdados",
                 f"Quociente locacional da seção {s} ({NOME[s]}) no emprego formal do município, RAIS 2025: 1 = mesmo peso que no Brasil; "
                 "2 = o dobro; 0 = nenhum vínculo formal no setor.",
                 by_major({g: float(Q25.at[g, s]) for g in E25.index if emp25[g] > 0}, 2), domain=[0.0, 4.0],
                 note="Cálculo do brasilciv sobre a RAIS 2025.")
    add_col("emprego_rais_2025_microdados", "Vínculos ativos 31/12/2025 (microdados RAIS)", "int", "vínculos", "mte_rais_microdados",
            "Vínculos formais ativos em 31/12/2025 por município do estabelecimento, somados dos microdados da RAIS 2025 (dado oficial).",
            {g: int(v) for g, v in emp25.items()})
    add_col("especializacao_principal_2025", "Especialização principal (QL 2025)", "text", None, "mte_rais_microdados",
            f"Seção CNAE de maior QL com QL > 1 e ≥ {MIN_EMP} vínculos (sem adm. pública), RAIS 2025.",
            {g: f"{CURTO[s]} (QL {fmt(qlmax[g])})" for g, s in esp.items()})
    add_col("especializacoes_top3_2025", "3 setores de maior QL (2025)", "text", None, "mte_rais_microdados",
            f"As três seções CNAE de maior quociente locacional (QL > 1 e ≥ {MIN_EMP} vínculos, sem adm. pública), com QL e vínculos, RAIS 2025.",
            top3)
    add_col("ql_max_2025", "Maior QL (2025)", "float", "QL", "mte_rais_microdados",
            "Quociente locacional do setor mais especializado (mesmos critérios da coluna anterior).", qlmax)
    add_col("n_setores_especializados_2025", "Setores com QL > 1 (2025)", "int", "seções", "mte_rais_microdados",
            f"Número de seções CNAE (de 18, sem O, T e U) com QL > 1 e ≥ {MIN_EMP} vínculos no município (RAIS 2025).", n_esp)
    if esp15:
        add_col("especializacao_principal_2015", "Especialização principal (QL 2015)", "text", None, "mte_rais_microdados",
                "Mesma regra da especialização de 2025, com a RAIS 2015, para comparar.", {g: CURTO[s] for g, s in esp15.items()})
    print(f"QL: {len(esp)} municípios com especialização clara em 2025; {len(E25) - len(esp)} sem; "
          f"{sum(1 for g in esp if g in esp15 and esp15[g] != esp[g])} mudaram de setor principal desde 2015")

    # --- 4. diversificação: HHI e entropia --------------------------------------------------------------------------
    S = E25.div(emp25, axis=0)
    hhi = (S ** 2).sum(axis=1)
    P = S.where(S > 0)
    ent = -(P * np.log(P)).sum(axis=1)
    ent_rel = ent / math.log(len(SECS))
    hhi_d = {g: float(hhi[g]) for g in E25.index if emp25[g] > 0}
    ent_d = {g: float(ent_rel[g]) for g in E25.index if emp25[g] > 0}
    add_lens("hhi_emprego_2025", "Concentração do emprego (HHI 2025)", "🧱", "i-management", "índice (0 a 1)", "float", "poverty", "bad",
             "mte_rais_microdados",
             "Índice de Hirschman-Herfindahl HHI = soma dos quadrados das participações das 21 seções CNAE no emprego formal do "
             "município (RAIS 2025). Vai de 1/21 ≈ 0,05 (emprego igualmente repartido) a 1 (todo o emprego em um setor).",
             by_major(hhi_d, 4), domain=[0.1, 0.6],
             note="Inclui a administração pública: em municípios pequenos a prefeitura costuma ser o maior empregador formal.")
    add_lens("entropia_emprego_2025", "Diversificação do emprego (entropia 2025)", "🌈", "i-management", "entropia relativa (0 a 1)", "float",
             "income", "good", "mte_rais_microdados",
             "Entropia de Shannon H = −Σ sᵢ·ln(sᵢ) das participações das 21 seções CNAE no emprego formal (RAIS 2025), dividida por "
             "ln(21), o máximo possível. 1 = emprego igualmente repartido entre todos os setores; 0 = um setor só.",
             by_major(ent_d, 4), note="Cálculo do brasilciv sobre a RAIS 2025.")
    add_col("hhi_emprego_2025", "HHI do emprego por setor (2025)", "float", "índice", "mte_rais_microdados",
            "Hirschman-Herfindahl das participações das 21 seções CNAE no emprego formal (RAIS 2025).", hhi_d, higher="bad")
    add_col("entropia_emprego_2025", "Entropia relativa do emprego (2025)", "float", "índice", "mte_rais_microdados",
            "Entropia de Shannon das participações das seções no emprego formal ÷ ln 21 (RAIS 2025).", ent_d, higher="good")
    nat_s = nat25 / nat25.sum()
    OUT["diversificacao"] = {"hhi_brasil": round(float((nat_s ** 2).sum()), 4),
                             "entropia_brasil": round(float(-(nat_s[nat_s > 0] * np.log(nat_s[nat_s > 0])).sum() / math.log(len(SECS))), 4),
                             "hhi_mediana": round(float(np.median(list(hhi_d.values()))), 4),
                             "entropia_mediana": round(float(np.median(list(ent_d.values()))), 4),
                             "faixas_hhi": {f"{a}–{b}": int(sum(1 for v in hhi_d.values() if a <= v < b))
                                            for a, b in ((0, 0.1), (0.1, 0.2), (0.2, 0.3), (0.3, 0.4), (0.4, 0.5), (0.5, 1.01))}}

    # --- tabela nacional por seção -------------------------------------------------------------------------------
    tab = []
    for s in SECS:
        qcol = Q25[s]
        big = E25[s] >= MIN_EMP
        top = qcol[big].sort_values(ascending=False).head(8)
        tab.append({"sec": s, "nome": NOME[s], "curto": CURTO[s], "e2025": int(nat25[s]),
                    "e2015": int(E15[s].sum()) if E15 is not None else None,
                    "n_ql1": int(((qcol > 1) & big).sum()), "n_principal": int(sum(1 for g in esp.values() if g == s)),
                    "top": [[g, round(float(top[g]), 2), int(E25.at[g, s])] for g in top.index]})
    OUT["setores"] = tab

    # --- emprego por seção de cada município (ficha do painel; carregado sob demanda) -------------------------------
    mun = {}
    for g in E25.index.union(E15.index if E15 is not None else E25.index):
        a = [int(E25.at[g, s]) if g in E25.index else 0 for s in SECS]
        b = [int(E15.at[g, s]) if E15 is not None and g in E15.index else 0 for s in SECS]
        mun[g] = [a, b]
    json.dump({"secs": SECS, "nat2025": [int(nat25[s]) for s in SECS],
               "nat2015": [int(E15[s].sum()) for s in SECS] if E15 is not None else None, "mun": mun},
              open(WEB / "regional_mun.json", "w"), ensure_ascii=False, separators=(",", ":"))

# =================================================================================================================
# 2. Shift-share clássico 2015→2025 (Dunn 1960), por seção CNAE
# =================================================================================================================
if E25 is not None and E15 is not None:
    def amc(E):
        X = E.copy()
        X.index = [AMC.get(g, g) for g in X.index]
        return X.groupby(level=0).sum()
    A1, A0 = amc(E25), amc(E15)
    idx = A0.index.union(A1.index)
    A0, A1 = A0.reindex(idx, fill_value=0), A1.reindex(idx, fill_value=0)
    Ei0, Ei1 = A0.sum(axis=0), A1.sum(axis=0)           # Brasil por setor (soma dos municípios)
    r = Ei1.sum() / Ei0.sum() - 1                        # crescimento do emprego total do Brasil
    ri = Ei1 / Ei0 - 1                                   # crescimento de cada setor no Brasil
    Ej0, Ej1 = A0.sum(axis=1), A1.sum(axis=1)
    NAC = Ej0 * r                                        # quanto cresceria se crescesse como o Brasil
    EST = (A0 * (ri - r)).sum(axis=1)                    # efeito da composição setorial de 2015
    # diferencial: Σᵢ Eᵢⱼ⁰ (rᵢⱼ − rᵢ) = Σᵢ [Eᵢⱼ¹ − Eᵢⱼ⁰ (1 + rᵢ)]; a 2ª forma vale também quando Eᵢⱼ⁰ = 0
    DIF = (A1 - A0 * (1 + ri)).sum(axis=1)
    DEL = Ej1 - Ej0
    assert np.allclose(NAC + EST + DIF, DEL), "shift-share não fecha"
    tt = {k: float(v.sum()) for k, v in (("nacional", NAC), ("estrutural", EST), ("diferencial", DIF), ("variacao", DEL))}
    assert abs(tt["estrutural"]) < 1 and abs(tt["diferencial"]) < 1, "no Brasil inteiro estrutural e diferencial somam zero"
    print(f"shift-share 2015→2025: Δ {tt['variacao']:+,.0f} = nacional {tt['nacional']:+,.0f} + estrutural {tt['estrutural']:+,.0f} "
          f"+ diferencial {tt['diferencial']:+,.0f}; r = {r:.4f}")

    # AMC → municípios: nas colunas os três municípios da AMC mostram o valor da área; nas lentes o valor é repartido
    # na proporção do emprego de 2015 de cada um (assim a soma no hex continua certa).
    peso = {g: float(E15.loc[g].sum()) if g in E15.index else 0.0 for g in AMC}

    def to_mun(s, repartir):
        out = {}
        for g in GEOS:
            k = AMC.get(g, g)
            if k not in s.index:
                continue
            if g in AMC and repartir:
                tw = sum(peso[h] for h in AMC if AMC[h] == k)
                out[g] = float(s[k]) * (peso[g] / tw if tw else 0)
            else:
                out[g] = float(s[k])
        return out

    base15 = to_mun(Ej0, True)
    for key, s, nome, emoji, desc in (
        ("ss_estrutural", EST, "Shift-share: efeito estrutural", "🧩",
         "Componente estrutural do shift-share (Dunn 1960) do emprego formal 2015→2025: Σᵢ Eᵢⱼ⁰·(rᵢ − r). É quanto o município "
         "ganhou (ou perdeu) a mais que o Brasil só por ter, em 2015, mais emprego em setores que cresceram muito (ou pouco) no país. "
         "Em % do emprego de 2015."),
        ("ss_diferencial", DIF, "Shift-share: efeito diferencial", "🏁",
         "Componente diferencial (regional) do shift-share (Dunn 1960) do emprego formal 2015→2025: Σᵢ Eᵢⱼ⁰·(rᵢⱼ − rᵢ). É o quanto "
         "os setores do município cresceram acima (ou abaixo) dos mesmos setores no Brasil. Em % do emprego de 2015."),
        ("ss_variacao", DEL, "Variação do emprego formal 2015–2025", "📈",
         "Variação total do emprego formal (vínculos ativos em 31/12) entre a RAIS 2015 e a RAIS 2025, em % do emprego de 2015. "
         "No shift-share ela é a soma dos efeitos nacional, estrutural e diferencial."),
    ):
        lv = ratio_lens(to_mun(s, True), base15, scale=100, digits=1, min_den=100)
        add_lens(f"{key}_2015_2025", f"{nome} (2015–2025)", emoji, "i-professional", "% do emprego formal de 2015", "float", "income",
                 "good", "mte_rais_microdados", desc, lv, domain=list(pct_rank(lv, 0.05, 0.95)),
                 note="Cálculo contábil do brasilciv sobre a RAIS (dado oficial); decompõe a variação, não explica causas. "
                      "Hexes com menos de 100 vínculos em 2015 ficam sem valor.")
    for key, s, lab, dsc in (
        ("emprego_rais_2015", Ej0, "Vínculos ativos 31/12/2015 (microdados RAIS)", "Vínculos formais ativos em 31/12/2015 (dado oficial)"),
        ("ss_variacao", DEL, "Variação do emprego formal 2015–2025", "Eⱼ²⁰²⁵ − Eⱼ²⁰¹⁵"),
        ("ss_nacional", NAC, "Shift-share 2015–2025: efeito nacional", "Eⱼ⁰·r: variação se o município crescesse como o Brasil"),
        ("ss_estrutural", EST, "Shift-share 2015–2025: efeito estrutural", "Σᵢ Eᵢⱼ⁰·(rᵢ − r): efeito da composição setorial de 2015"),
        ("ss_diferencial", DIF, "Shift-share 2015–2025: efeito diferencial", "Σᵢ Eᵢⱼ⁰·(rᵢⱼ − rᵢ): crescimento além do mesmo setor no Brasil"),
    ):
        add_col(key, lab, "int", "vínculos", "mte_rais_microdados",
                dsc + f" (RAIS, 21 seções CNAE 2.0). {AMC_NOME} mostram o valor da área comparável dos três.",
                {g: round(v) for g, v in to_mun(s, False).items()}, higher="good" if key.startswith("ss_") and key != "ss_nacional" else "neutral")

    def agg(keyf):
        g = pd.DataFrame({"e0": Ej0, "e1": Ej1, "nac": NAC, "est": EST, "dif": DIF})
        g["k"] = [keyf(i) for i in g.index]
        return {k: {c: int(round(v)) for c, v in row.items()} for k, row in g.groupby("k").sum().iterrows()}

    def nome(i):
        return AMC_NOME if i in AMC.values() else f"{NAME[i]} ({UFOF[i]})"
    big = Ej0 >= 1000  # rankings só com municípios de ao menos 1.000 vínculos em 2015 (taxas de cidades minúsculas oscilam muito)
    rel = (DIF / Ej0)[big]
    OUT["shiftshare"] = {
        "anos": [2015, 2025], "setores": "21 seções CNAE 2.0", "r": round(float(r), 6),
        "r_setor": {s: round(float(ri[s]), 5) for s in SECS}, "e_setor": {s: [int(Ei0[s]), int(Ei1[s])] for s in SECS},
        "totais": {k: round(v) for k, v in tt.items()},
        "por_uf": agg(lambda i: "MT" if i in AMC.values() else UFOF[i]),
        "por_regiao": agg(lambda i: "Centro-Oeste" if i in AMC.values() else REG[i[0]]),
        "top_dif": [[i, nome(i), int(Ej0[i]), int(DEL[i]), int(DIF[i])] for i in DIF.sort_values().index[-12:][::-1]],
        "bottom_dif": [[i, nome(i), int(Ej0[i]), int(DEL[i]), int(DIF[i])] for i in DIF.sort_values().index[:12]],
        "top_dif_rel": [[i, nome(i), int(Ej0[i]), round(float(rel[i]), 4)] for i in rel.sort_values().index[-12:][::-1]],
        "bottom_dif_rel": [[i, nome(i), int(Ej0[i]), round(float(rel[i]), 4)] for i in rel.sort_values().index[:12]],
        "min_rank": 1000,
    }

# =================================================================================================================
# 3. Desigualdade entre municípios do PIB per capita, 2002–2023
# =================================================================================================================
if not SERIE.exists():  # a série é do passo "series"; monta aqui se este passo rodar antes dele
    subprocess.run([sys.executable, str(ROOT / "analysis" / "build_dataset.py")], check=True)


def gini_w(x, w):
    """Gini de x com pesos w (curva de Lorenz em degraus): 1 − Σ (Fₖ − Fₖ₋₁)(Lₖ + Lₖ₋₁)."""
    o = np.argsort(x)
    x, w = x[o], w[o]
    cw = np.cumsum(w) / w.sum()
    cs = np.cumsum(x * w) / (x * w).sum()
    return float(1 - np.sum((cw - np.r_[0, cw[:-1]]) * (cs + np.r_[0, cs[:-1]])))


def theil_t(y, n):
    """Theil T entre unidades com renda y e população n: Σ (yⱼ/Y) ln[(yⱼ/Y)/(nⱼ/N)]."""
    sy, sn = y / y.sum(), n / n.sum()
    return float(np.sum(sy * np.log(sy / sn)))


def theil_decomp(y, n, groups):
    """T = T_entre + T_dentro, com T_dentro = Σ_g (Y_g/Y)·T_g."""
    df = pd.DataFrame({"y": y, "n": n, "g": groups})
    G = df.groupby("g")[["y", "n"]].sum()
    entre = theil_t(G.y.values, G.n.values)
    Y = y.sum()
    dentro = float(sum(G.y[k] / Y * theil_t(d.y.values, d.n.values) for k, d in df.groupby("g")))
    return entre, dentro


if SERIE.exists():
    Pib = pd.read_parquet(SERIE, columns=["ano", "cod", "pib", "pop"])
    Pib = Pib[(Pib.pib > 0) & (Pib["pop"] > 0)]
    rows = []
    for ano, s in Pib.groupby("ano"):
        y, n = s.pib.values.astype(float), s["pop"].values.astype(float)
        uf = s.cod.astype(str).str[:2].values
        reg = s.cod.astype(str).str[0].map(REG).values
        T = theil_t(y, n)
        e_uf, d_uf = theil_decomp(y, n, uf)
        e_rg, d_rg = theil_decomp(y, n, reg)
        assert abs(e_uf + d_uf - T) < 1e-9 and abs(e_rg + d_rg - T) < 1e-9, "decomposição do Theil não fecha"
        x = y / n
        rows.append({"ano": int(ano), "n": int(len(s)), "gini": gini_w(x, n), "gini_simples": gini_w(x, np.ones_like(x)),
                     "theil_t": T, "entre_uf": e_uf, "dentro_uf": d_uf, "entre_regiao": e_rg, "dentro_regiao": d_rg,
                     "p90_p10": float(np.percentile(x, 90) / np.percentile(x, 10))})
    D = pd.DataFrame(rows)
    OUT["desigualdade"] = {
        "fonte": "ibge_pib_serie", "variavel": "PIB per capita dos municípios (IBGE, PIB dos Municípios; população usada pelo IBGE)",
        "anos": D.ano.tolist(), "municipios": D.n.tolist(),
        **{k: [round(v, 5) for v in D[k]] for k in ("gini", "gini_simples", "theil_t", "entre_uf", "dentro_uf", "entre_regiao",
                                                     "dentro_regiao", "p90_p10")},
    }
    a, b = D.iloc[0], D.iloc[-1]
    print(f"desigualdade {int(a.ano)}→{int(b.ano)}: Gini {a.gini:.3f}→{b.gini:.3f}; Theil T {a.theil_t:.3f}→{b.theil_t:.3f} "
          f"(entre UFs {a.entre_uf / a.theil_t:.0%}→{b.entre_uf / b.theil_t:.0%}; entre regiões {a.entre_regiao / a.theil_t:.0%}→"
          f"{b.entre_regiao / b.theil_t:.0%})")
    # último ano: Theil dentro de cada UF e o peso dela no componente "dentro"
    s = Pib[Pib.ano == Pib.ano.max()]
    Y, N = s.pib.sum(), s["pop"].sum()
    contrib = {}
    for uf, g in s.groupby(s.cod.astype(str).str[:2]):
        y, n = g.pib.values.astype(float), g["pop"].values.astype(float)
        Tg = theil_t(y, n)
        contrib[UF_SIGLA.get(uf, uf)] = {"theil": round(Tg, 4), "peso_pib": round(y.sum() / Y, 5), "peso_pop": round(n.sum() / N, 5),
                                         "parcela": round(y.sum() / Y * Tg, 5), "pibpc_rel": round((y.sum() / n.sum()) / (Y / N), 4),
                                         "gini": round(gini_w(y / n, n), 4), "n": int(len(g))}
    OUT["desigualdade"]["ufs_ultimo_ano"] = contrib
    OUT["desigualdade"]["ultimo_ano"] = int(Pib.ano.max())

# =================================================================================================================
# gravar
# =================================================================================================================
if VALID:
    files = [fileinfo(p, rep.get(f"rais{p.name[5:9]}_{p.stem[10:]}", {}).get("url", f"ftp://ftp.mtps.gov.br/pdet/microdados/RAIS/{p.name[5:9]}/"))
             for p in sorted(P25 + P15)]
    NEW.append({"id": "mte_rais_microdados", "title": "RAIS 2025 e 2015: microdados de vínculos (PDET/MTE)",
                "publisher": "Ministério do Trabalho e Emprego (PDET)",
                "homepage": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/microdados-rais-e-caged",
                "license": "Dados públicos", "vintage": "31/12/2025 (divulgada em maio/2026) e 31/12/2015",
                "description": "Microdados RAIS_VINC_PUB (2025: arquivos por região; 2015: um por UF) lidos do FTP do PDET e reduzidos no "
                               "GitHub Actions a vínculos ativos em 31/12 por município do estabelecimento × divisão CNAE 2.0 (depois "
                               "agrupadas nas 21 seções). "
                               + " ".join(f"{a}: {fmt_int(v['microdados'])} vínculos nos microdados vs {fmt_int(v['oficial'])} divulgados "
                                          f"({v['desvio'] * 100:+.2f}%)." for a, v in sorted(VALID.items()))
                               + f" Coleta: {WF}. Metodologia: {DOC}.",
                "used_for": ["Quociente locacional, especialização, shift-share, HHI e entropia (painel Regional)"],
                "files": files})
if "desigualdade" in OUT:
    pass  # a série do PIB já está em sources.json (fontes do passo series/analysis)

ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if lenses and not any(g["id"] == "regional" for g in ld["groups"]):
    ld["groups"].append({"id": "regional", "name": "Economia regional", "icon": "g-prosperity"})
json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

for f in fields:
    if f["key"] in cdoc["columns"]:
        j = cdoc["columns"].index(f["key"])
        cdoc["fields"][j] = f
        for row in cdoc["rows"]:
            row[j] = cols[f["key"]].get(row[ci["geoid"]])
        continue
    cdoc["columns"].append(f["key"])
    cdoc["fields"].append(f)
    for row in cdoc["rows"]:
        row.append(cols[f["key"]].get(row[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, indent=1)
json.dump(OUT, open(WEB / "regional.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"regional: {len(lenses)} lentes, {len(fields)} colunas, regional.json com {', '.join(k for k in OUT if k not in ('version', 'doc'))}")
