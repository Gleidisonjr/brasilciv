"""Brasil: moradia (dados publicados, só estatística descritiva), coletados pelo GitHub Actions (tools/coleta_moradia.py)
em raw_moradia/.

- Censo 2022 (IBGE/SIDRA): domicílios particulares permanentes ocupados, moradores, média de moradores por domicílio
  (tabela 4712) e domicílios por condição de ocupação: próprio, alugado, cedido (tabela 9928).
- Déficit Habitacional no Brasil (Fundação João Pinheiro): edições 2022, 2023 e 2024 por região, UF e região
  metropolitana (total, relativo, componentes e faixas de renda) e o recorte municipal do Censo 2010 (o único municipal).
- Índice FipeZAP (Fipe): preço médio anunciado de venda e de aluguel (R$/m²) e rentabilidade do aluguel, mensal, por cidade.
- IVG-R (Banco Central, SGS 21340): índice de valores de garantia de imóveis residenciais financiados.
- Minha Casa, Minha Vida (Ministério das Cidades/SNH): unidades subsidiadas (OGU) e financiadas (FGTS) por município e ano
  (raw_mcmv/, tools/coleta_mcmv.py).

Nada aqui é estimado: as lentes são razões simples entre números publicados (ex.: alugados ÷ domicílios). Metodologia em
docs/metodologia/moradia.md. Cada bloco só roda se os arquivos existirem.
"""

from __future__ import annotations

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

import pandas as pd  # noqa: E402

RMO, WEB = ROOT / "raw_moradia", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
COL = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_moradia.py"
SIDRA = "https://apisidra.ibge.gov.br/values"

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
for r in cdoc["rows"]:  # municípios pequenos demais para a treliça: hex da sede
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
known = {r[ci["geoid"]] for r in cdoc["rows"]}
uf_of = {r[ci["geoid"]]: r[ci["state"]] for r in cdoc["rows"]}
name_of = {r[ci["geoid"]]: r[ci["name"]] for r in cdoc["rows"]}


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


def fileinfo(name, url):
    p = RMO / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


def report():
    p = RMO / "coleta.json"
    return json.load(open(p)) if p.exists() else {}


cols, fields, lenses, NEW = {}, [], [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}
OUT = {"version": 1, "descricao": "Moradia no Brasil: dados publicados (Censo 2022, FJP, FipeZAP, BCB). Só estatística descritiva."}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source, "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "moradia", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": scale,
         "higher_is": higher, "source": source, "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


def num(x):
    return pd.to_numeric(x, errors="coerce")


def r3(x, d=3):
    return None if x is None or x != x else round(float(x), d)


REP = report()

# =================================================================================================================
# 1. Censo 2022: domicílios, moradores e condição de ocupação
# =================================================================================================================
dom = {}
if (RMO / "censo2022_domicilios.csv").exists():
    cd = pd.read_csv(RMO / "censo2022_domicilios.csv", dtype={"cod": str})
    cd.columns = ["cod", "dom", "mor", "media"]
    cd = cd[cd.cod.isin(known)]
    dom = {c: float(v) for c, v in zip(cd.cod, num(cd.dom)) if v == v}
    mor = {c: float(v) for c, v in zip(cd.cod, num(cd.mor)) if v == v}
    med = {c: float(v) for c, v in zip(cd.cod, num(cd.media)) if v == v}
    print(f"Censo 2022: {len(dom)} municípios, {sum(dom.values()):,.0f} domicílios, {sum(mor.values()):,.0f} moradores")
    add_col("domicilios_2022", "Domicílios ocupados (Censo 2022)", "int", "domicílios", "ibge_censo2022_domicilios",
            "Domicílios particulares permanentes ocupados no Censo 2022 (IBGE, tabela SIDRA 4712).", dom)
    add_col("moradores_domicilio_2022", "Moradores por domicílio (Censo 2022)", "float", "pessoas", "ibge_censo2022_domicilios",
            "Média de moradores em domicílios particulares permanentes ocupados, publicada pelo IBGE (tabela 4712).", med)
    add_lens("moradores_domicilio_2022", "Moradores por domicílio (2022)", "🏠", "l-home", "pessoas por domicílio", "float",
             "home", "neutral", "ibge_censo2022_domicilios",
             "Moradores em domicílios particulares permanentes ocupados ÷ número desses domicílios (Censo 2022). "
             "Em um município é a média que o IBGE publica; num hex que junta vários municípios é a soma dos moradores ÷ "
             "a soma dos domicílios.", ratio_lens(mor, dom, digits=2))
    OUT["censo"] = {"brasil": {"domicilios": int(sum(dom.values())), "moradores": int(sum(mor.values())),
                               "media": round(sum(mor.values()) / sum(dom.values()), 2)}}
    NEW.append({"id": "ibge_censo2022_domicilios", "title": "Censo Demográfico 2022: domicílios e moradores",
                "publisher": "IBGE (SIDRA, tabelas 4712 e 9928)",
                "homepage": "https://censo2022.ibge.gov.br/", "license": "Dados públicos (IBGE)", "vintage": "2022",
                "description": "Domicílios particulares permanentes ocupados, moradores e média de moradores (tabela 4712) e "
                               "domicílios por condição de ocupação (tabela 9928), por município. Coleta: " + COL + ".",
                "used_for": ["Lentes e colunas de moradia (domicílios, moradores, aluguel, casa própria)"],
                "files": [fileinfo("censo2022_domicilios.csv", f"{SIDRA}/t/4712/n6/all/v/allxp/p/all")]
                + ([fileinfo("censo2022_ocupacao.csv", REP.get("censo_ocupacao", {}).get("url", f"{SIDRA}/t/9928"))]
                   if (RMO / "censo2022_ocupacao.csv").exists() else [])})

if (RMO / "censo2022_ocupacao.csv").exists():
    oc = pd.read_csv(RMO / "censo2022_ocupacao.csv", dtype=str)
    oc = oc[oc.cod.isin(known)].set_index("cod")
    oc = oc.apply(num).fillna(0)  # "-" no SIDRA = zero
    T = oc["Total"].to_dict()
    C = {"proprio": "Próprio de algum morador", "proprio_quitado": "Próprio de algum morador - já pago, herdado ou ganho",
         "proprio_pagando": "Próprio de algum morador - ainda pagando", "alugado": "Alugado", "cedido": "Cedido ou emprestado",
         "outra": "Outra condição"}
    V = {k: oc[c].to_dict() for k, c in C.items()}
    tb = sum(T.values())
    BR = {k: sum(v.values()) / tb for k, v in V.items()}
    print("condição de ocupação (Brasil): " + ", ".join(f"{k} {v:.1%}" for k, v in BR.items()) + f" de {tb:,.0f}")
    pct = {k: {c: (V[k][c] / T[c] if T[c] else None) for c in T} for k in V}
    add_col("pct_alugado_2022", "Domicílios alugados (Censo 2022)", "pct", "dos domicílios", "ibge_censo2022_domicilios",
            "Domicílios alugados ÷ domicílios particulares permanentes ocupados (Censo 2022, tabela 9928).", pct["alugado"])
    add_col("pct_proprio_2022", "Domicílios próprios (Censo 2022)", "pct", "dos domicílios", "ibge_censo2022_domicilios",
            "Domicílios próprios de algum morador (quitados ou ainda pagando) ÷ domicílios ocupados (Censo 2022).", pct["proprio"])
    add_col("pct_proprio_pagando_2022", "Próprios ainda pagando (Censo 2022)", "pct", "dos domicílios", "ibge_censo2022_domicilios",
            "Domicílios próprios ainda em pagamento (financiados) ÷ domicílios ocupados (Censo 2022).", pct["proprio_pagando"])
    add_col("pct_cedido_2022", "Domicílios cedidos (Censo 2022)", "pct", "dos domicílios", "ibge_censo2022_domicilios",
            "Domicílios cedidos ou emprestados (por familiar, empregador ou outra forma) ÷ domicílios ocupados (Censo 2022).", pct["cedido"])
    add_lens("aluguel_2022", "Domicílios alugados (2022)", "🔑", "l-home", "dos domicílios", "pct", "home", "neutral",
             "ibge_censo2022_domicilios", "Domicílios alugados ÷ domicílios particulares permanentes ocupados (Censo 2022). "
             f"Brasil: {BR['alugado']:.1%}.", ratio_lens(V["alugado"], T, digits=4))
    add_lens("casa_propria_2022", "Casa própria (2022)", "🏡", "l-homeownership", "dos domicílios", "pct", "homeownership",
             "neutral", "ibge_censo2022_domicilios", "Domicílios próprios de algum morador, quitados ou ainda pagando ÷ "
             f"domicílios ocupados (Censo 2022). Brasil: {BR['proprio']:.1%}.", ratio_lens(V["proprio"], T, digits=4))
    add_lens("financiado_2022", "Casa própria ainda pagando (2022)", "🏦", "l-homeowner", "dos domicílios", "pct",
             "homeownership", "neutral", "ibge_censo2022_domicilios",
             "Domicílios próprios ainda em pagamento ÷ domicílios ocupados (Censo 2022). Mostra onde o financiamento "
             f"imobiliário é mais comum. Brasil: {BR['proprio_pagando']:.1%}.", ratio_lens(V["proprio_pagando"], T, digits=4))
    add_lens("cedido_2022", "Domicílios cedidos (2022)", "🤝", "l-home", "dos domicílios", "pct", "home", "neutral",
             "ibge_censo2022_domicilios", "Domicílios cedidos ou emprestados ÷ domicílios ocupados (Censo 2022). "
             f"Brasil: {BR['cedido']:.1%}.", ratio_lens(V["cedido"], T, digits=4))
    # resumo por UF (somas de municípios) para o painel
    uf_rows = defaultdict(lambda: defaultdict(float))
    for c in T:
        u = uf_rows[uf_of[c]]
        u["total"] += T[c]
        for k in V:
            u[k] += V[k][c]
    OUT.setdefault("censo", {})["ocupacao_brasil"] = {k: round(v, 4) for k, v in BR.items()} | {"total": int(tb)}
    OUT["censo"]["ocupacao_uf"] = {uf: {"total": int(u["total"]), **{k: round(u[k] / u["total"], 4) for k in V}}
                                   for uf, u in sorted(uf_rows.items())}

# =================================================================================================================
# 2. Déficit habitacional (FJP)
# =================================================================================================================
UFNOME = {norm(n): s for s, n in UF.values()}
REG = {"NORTE", "NORDESTE", "SUDESTE", "SUL", "CENTROOESTE"}


def tipo(nome):
    n = norm(nome)
    if n == "BRASIL":
        return "brasil"
    if n in REG:
        return "regiao"
    if n in UFNOME:
        return "uf"
    return "rm"


def fjp_ano(y):
    x = pd.ExcelFile(RMO / f"fjp_deficit_{y}.xlsx")
    d = x.parse("Deficit_habitacional", header=None).iloc[1:]
    rows = {}
    for _, r in d.iterrows():
        nome = str(r[1]).strip()
        if nome == "nan":
            continue
        rows[nome] = {"nome": nome, "tipo": tipo(nome), "uf": UFNOME.get(norm(nome)), "urbana": r3(num(r[2]), 0),
                      "rural": r3(num(r[3]), 0), "total": r3(num(r[4]), 0), "relativo": r3(num(r[5]), 4)}
    c = x.parse("DH_Componentes", header=None).iloc[2:]
    for _, r in c.iterrows():
        nome = str(r[1]).strip()
        if nome in rows:
            rows[nome].update({"improvisados": r3(num(r[2]), 0), "rusticos": r3(num(r[3]), 0), "precaria": r3(num(r[4]), 0),
                               "comodos": r3(num(r[5]), 0), "conviventes": r3(num(r[6]), 0), "coabitacao": r3(num(r[7]), 0),
                               "onus": r3(num(r[8]), 0)})
    f = x.parse("DH_faixa_renda", header=None)
    faixas = [str(v).strip() for v in f.iloc[1, 2:6].tolist()]
    for _, r in f.iloc[2:].iterrows():
        nome = str(r[1]).strip()
        if nome in rows:
            rows[nome]["faixas"] = [r3(num(v), 0) for v in r.iloc[2:6].tolist()]
    t = x.parse("Total_domicilios_ocupados", header=None).iloc[1:]
    for _, r in t.iterrows():
        nome = str(r[0]).strip()
        if nome in rows:
            rows[nome]["domicilios"] = r3(num(r[3]), 0)
    return {"faixas": faixas, "linhas": list(rows.values())}


FJP_ANOS = [y for y in (2022, 2023, 2024) if (RMO / f"fjp_deficit_{y}.xlsx").exists()]
if FJP_ANOS:
    OUT["fjp"] = {str(y): fjp_ano(y) for y in FJP_ANOS}
    Y = max(FJP_ANOS)
    for y in FJP_ANOS:
        b = next(r for r in OUT["fjp"][str(y)]["linhas"] if r["tipo"] == "brasil")
        soma = (b["precaria"] or 0) + (b["coabitacao"] or 0) + (b["onus"] or 0)
        print(f"FJP {y}: déficit {b['total']:,.0f} ({b['relativo']:.2%}); precária+coabitação+ônus = {soma:,.0f}")
    rel_uf = {r["uf"]: r["relativo"] for r in OUT["fjp"][str(Y)]["linhas"] if r["tipo"] == "uf"}
    if dom:
        numu = {c: rel_uf[uf_of[c]] * dom[c] for c in dom if uf_of[c] in rel_uf}
        add_lens(f"deficit_uf_{Y}", f"Déficit habitacional da UF ({Y})", "🏚️", "l-poverty", "dos domicílios", "pct", "poverty",
                 "bad", "fjp_deficit", f"Déficit habitacional relativo da UF (Fundação João Pinheiro, {Y}): domicílios em déficit "
                 "÷ domicílios ocupados. O mesmo valor pinta todos os municípios da UF.", ratio_lens(numu, dom, digits=4),
                 note="Dado estadual: a FJP não publica o déficit por município nas edições recentes (só UF e regiões "
                      "metropolitanas, a partir da PNAD Contínua e do CadÚnico).")
    NEW.append({"id": "fjp_deficit", "title": f"Déficit Habitacional no Brasil ({', '.join(map(str, FJP_ANOS))})",
                "publisher": "Fundação João Pinheiro (FJP)", "homepage": "https://fjp.mg.gov.br/deficit-habitacional-no-brasil/",
                "license": "Dados públicos", "vintage": str(Y),
                "description": "Déficit habitacional total, relativo, por componente (habitação precária, coabitação, ônus "
                               "excessivo com aluguel) e por faixa de renda, para Brasil, regiões, UFs e regiões metropolitanas; "
                               "planilhas oficiais publicadas pela FJP. Coleta: " + COL + ".",
                "used_for": ["Lente do déficit por UF", "Painel Moradia"],
                "files": [fileinfo(f"fjp_deficit_{y}.xlsx", REP.get("fjp", {}).get("url", {}).get(f"fjp_deficit_{y}.xlsx", ""))
                          for y in FJP_ANOS]})

if (RMO / "fjp_deficit_2010_municipal.xlsx").exists():
    x = pd.ExcelFile(RMO / "fjp_deficit_2010_municipal.xlsx")
    d = x.parse("DÉFICIT", header=None)
    d = d[d[0] == "MUNICÍPIO"]
    p = x.parse("DPP", header=None)
    p = p[p[0] == "MUNICÍPIO"]
    cod = lambda s: str(s).split()[0]  # noqa: E731
    g7 = {g[:6]: g for g in known}
    df10 = {g7.get(cod(a)[:6]): float(v) for a, v in zip(d[1], num(d[2])) if v == v}
    dp10 = {g7.get(cod(a)[:6]): float(v) for a, v in zip(p[1], num(p[2])) if v == v}
    df10.pop(None, None)
    dp10.pop(None, None)
    rel10 = {c: df10[c] / dp10[c] for c in df10 if dp10.get(c)}
    print(f"FJP 2010 municipal: {len(df10)} municípios, déficit {sum(df10.values()):,.0f} "
          f"({sum(df10.values()) / sum(dp10.values()):.2%} de {sum(dp10.values()):,.0f} domicílios)")
    add_col("deficit_hab_2010", "Déficit habitacional (FJP, Censo 2010)", "int", "domicílios", "fjp_deficit_2010",
            "Déficit habitacional total do município calculado pela FJP com o Censo 2010 (último recorte municipal publicado).",
            {c: round(v) for c, v in df10.items()}, higher="bad")
    add_col("deficit_rel_2010", "Déficit habitacional relativo (Censo 2010)", "pct", "dos domicílios", "fjp_deficit_2010",
            "Déficit habitacional ÷ domicílios particulares permanentes (FJP, Censo 2010).", rel10, higher="bad")
    add_lens("deficit_municipal_2010", "Déficit habitacional por município (2010)", "🏚️", "l-poverty", "dos domicílios", "pct",
             "poverty", "bad", "fjp_deficit_2010",
             "Déficit habitacional ÷ domicílios particulares permanentes, por município, calculado pela FJP com o Censo 2010.",
             ratio_lens(df10, dp10, digits=4),
             note="Dado de 2010: é o último déficit municipal publicado pela FJP. Serve para comparar municípios entre si, "
                  "não para descrever a situação de hoje (a metodologia também mudou depois).")
    NEW.append({"id": "fjp_deficit_2010", "title": "Déficit Habitacional Municipal no Brasil 2010", "publisher": "Fundação João Pinheiro (FJP)",
                "homepage": "https://fjp.mg.gov.br/deficit-habitacional-municipal-no-brasil/", "license": "Dados públicos",
                "vintage": "2010",
                "description": "Déficit e inadequação habitacional por município calculados pela FJP com os microdados do Censo 2010. "
                               "Coleta: " + COL + ".", "used_for": ["Lente e colunas do déficit municipal de 2010"],
                "files": [fileinfo("fjp_deficit_2010_municipal.xlsx",
                                   REP.get("fjp", {}).get("url", {}).get("fjp_deficit_2010_municipal.xlsx", ""))]})

# =================================================================================================================
# 3. FipeZAP: preços anunciados de venda e aluguel (R$/m²), por cidade
# =================================================================================================================
FZUF = {"São Paulo": "SP", "Barueri": "SP", "Campinas": "SP", "Diadema": "SP", "Guarujá": "SP", "Guarulhos": "SP", "Osasco": "SP",
        "Praia Grande": "SP", "Ribeirão Preto": "SP", "Santo André": "SP", "Santos": "SP", "São Bernardo do Campo": "SP",
        "São Caetano do Sul": "SP", "São José do Rio Preto": "SP", "São José dos Campos": "SP", "São Vicente": "SP",
        "Rio de Janeiro": "RJ", "Niterói": "RJ", "Belo Horizonte": "MG", "Betim": "MG", "Contagem": "MG", "Porto Alegre": "RS",
        "Canoas": "RS", "Caxias do Sul": "RS", "Novo Hamburgo": "RS", "Pelotas": "RS", "Santa Maria": "RS", "São Leopoldo": "RS",
        "Curitiba": "PR", "Londrina": "PR", "São José dos Pinhais": "PR", "Florianópolis": "SC", "Balneário Camboriú": "SC",
        "Blumenau": "SC", "Itajaí": "SC", "Itapema": "SC", "Joinville": "SC", "São José": "SC", "Vitória": "ES",
        "Vila Velha": "ES", "Brasília": "DF", "Goiânia": "GO", "Campo Grande": "MS", "Cuiabá": "MT", "Aracaju": "SE",
        "Fortaleza": "CE", "João Pessoa": "PB", "Maceió": "AL", "Natal": "RN", "Recife": "PE", "Salvador": "BA",
        "São Luís": "MA", "Teresina": "PI", "Jaboatão dos Guararapes": "PE", "Belém": "PA", "Manaus": "AM"}
FZF = RMO / "fipezap_fipezap-serieshistoricas.xlsx"
if FZF.exists():
    key_of = {(uf_of[g], norm(name_of[g])): g for g in known}
    key_of[("DF", "BRASILIA")] = "5300108"
    xl = pd.ExcelFile(FZF)
    # colunas da planilha (residencial, total): 2 índice venda, 17 R$/m² venda, 22 índice aluguel, 37 R$/m² aluguel,
    # 42 rentabilidade mensal do aluguel; linha 3 = cabeçalho, datas na coluna 1
    COLS = {"venda_m2": 17, "aluguel_m2": 37, "rentab": 42, "idx_venda": 2, "idx_aluguel": 22}
    series, inicio, fim = {}, None, None
    venda, aluguel, rent = {}, {}, {}
    for sh in xl.sheet_names[2:]:
        d = xl.parse(sh, header=None)
        h = d.iloc[1:4]
        assert "Preço médio" in str(h.iloc[1, 17]) and "Preço médio" in str(h.iloc[1, 37]), sh
        body = d.iloc[4:]
        body = body[pd.to_datetime(body[1], errors="coerce").notna()]
        dts = pd.to_datetime(body[1])
        s = {k: [r3(num(v), 4 if k == "rentab" else 2) for v in body[c].tolist()] for k, c in COLS.items()}
        nome = "Brasil (Índice FipeZAP, 50 cidades)" if sh == "Índice FipeZAP" else sh
        g = None if sh == "Índice FipeZAP" else key_of.get((FZUF.get(sh), norm(sh)))
        if sh != "Índice FipeZAP" and g is None:
            print("FipeZAP: sem município para", sh)
        ini = dts.iloc[0].strftime("%Y-%m")
        # corta meses iniciais sem dado
        k0 = next((i for i, v in enumerate(s["venda_m2"]) if v is not None or s["aluguel_m2"][i] is not None), len(dts))
        series[nome] = {"cod": g, "uf": FZUF.get(sh), "inicio": dts.iloc[k0].strftime("%Y-%m") if k0 < len(dts) else ini,
                        **{k: v[k0:] for k, v in s.items()}}
        fim = dts.iloc[-1].strftime("%Y-%m")
        last = lambda k: next((v for v in reversed(s[k]) if v is not None), None)  # noqa: E731
        if g:
            venda[g], aluguel[g], rent[g] = last("venda_m2"), last("aluguel_m2"), last("rentab")
    # último mês com dado no índice nacional
    br = series["Brasil (Índice FipeZAP, 50 cidades)"]
    nb = len(br["venda_m2"]) - next(i for i, v in enumerate(reversed(br["venda_m2"])) if v is not None)
    y0, m0 = map(int, br["inicio"].split("-"))
    mm = y0 * 12 + m0 - 1 + nb - 1
    FZM = f"{mm % 12 + 1:02d}/{mm // 12}"
    print(f"FipeZAP: {len(series)} séries, último mês {FZM}; Brasil venda R$ {br['venda_m2'][nb - 1]:,.0f}/m², "
          f"aluguel R$ {br['aluguel_m2'][nb - 1]:,.2f}/m²; {len(venda)} municípios no mapa")
    OUT["fipezap"] = {"ultimo_mes": FZM, "series": series,
                      "nota": "Preços médios de anúncios (média móvel de 3 meses), não de transações. Fonte: Fipe/ZAP."}
    add_col("fipezap_venda_m2", f"Preço de venda anunciado (FipeZAP, {FZM})", "float", "R$/m²", "fipezap",
            "Preço médio de venda de imóveis residenciais anunciados, em R$ por m² (Índice FipeZAP). Só nas cidades da pesquisa.",
            {g: v for g, v in venda.items() if v is not None})
    add_col("fipezap_aluguel_m2", f"Aluguel anunciado (FipeZAP, {FZM})", "float", "R$/m² por mês", "fipezap",
            "Preço médio de aluguel residencial anunciado, em R$ por m² ao mês (Índice FipeZAP). Só nas cidades da pesquisa.",
            {g: v for g, v in aluguel.items() if v is not None})
    add_col("fipezap_rentab_aluguel", f"Rentabilidade do aluguel (FipeZAP, {FZM})", "pct", "ao mês", "fipezap",
            "Aluguel anual anunciado ÷ preço de venda anunciado, mensalizado, publicado pela Fipe (rental yield).",
            {g: v for g, v in rent.items() if v is not None})
    NEW.append({"id": "fipezap", "title": f"Índice FipeZAP de preços de imóveis anunciados (até {FZM})", "publisher": "Fipe (Fundação Instituto de Pesquisas Econômicas) e ZAP",
                "homepage": "https://www.fipe.org.br/pt-br/indices/fipezap/", "license": "Dados públicos para consulta (citar a fonte)",
                "vintage": FZM,
                "description": "Séries históricas oficiais do Índice FipeZAP residencial: preço médio de venda e de aluguel "
                               "anunciados (R$/m²), número-índice e rentabilidade do aluguel, mensais, por cidade. "
                               "Coleta: " + COL + ".", "used_for": ["Painel Moradia", "Colunas de preço por m²"],
                "files": [fileinfo(FZF.name, "https://downloads.fipe.org.br/indices/fipezap/fipezap-serieshistoricas.xlsx")]})

# =================================================================================================================
# 4. IVG-R (Banco Central)
# =================================================================================================================
if (RMO / "bcb_sgs.csv").exists():
    b = pd.read_csv(RMO / "bcb_sgs.csv", dtype=str)
    b = b[b.serie == "21340"]
    dt = pd.to_datetime(b.data, format="%d/%m/%Y")
    v = num(b.valor).round(2).tolist()
    OUT["ivgr"] = {"serie_sgs": 21340, "inicio": dt.iloc[0].strftime("%Y-%m"), "valores": v,
                   "nota": "Índice de Valores de Garantia de Imóveis Residenciais Financiados (BCB), base mar/2001 = 100."}
    IVM = dt.iloc[-1].strftime("%m/%Y")
    print(f"IVG-R: {len(v)} meses ({OUT['ivgr']['inicio']} a {IVM}), último {v[-1]}")
    NEW.append({"id": "bcb_ivgr", "title": f"IVG-R: Índice de Valores de Garantia de Imóveis Residenciais Financiados (até {IVM})",
                "publisher": "Banco Central do Brasil (SGS, série 21340)", "homepage": "https://www3.bcb.gov.br/sgspub/",
                "license": "Dados públicos", "vintage": IVM,
                "description": "Série mensal do valor de avaliação dos imóveis dados em garantia de financiamentos habitacionais, "
                               "calculada pelo Banco Central. Coleta: " + COL + ".", "used_for": ["Painel Moradia"],
                "files": [fileinfo("bcb_sgs.csv", "https://api.bcb.gov.br/dados/serie/bcdata.sgs.21340/dados?formato=json")]})

# =================================================================================================================
# 5. Minha Casa, Minha Vida (Ministério das Cidades/SNH; coleta: tools/coleta_mcmv.py → raw_mcmv/)
# =================================================================================================================
RMV = ROOT / "raw_mcmv"
MCMV_PAG = ("https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/"
            "bases-de-dados-do-programa-minha-casa-minha-vida")
COLM = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_mcmv.py"
FAIXA_FGTS = {"1": "Faixa 1", "2": "Faixa 2", "3": "Faixa 3", "4": "Faixa 4", "sem faixa": "Sem faixa informada"}
by6 = {g[:6]: g for g in known}  # as bases do MCMV usam o código IBGE de 6 dígitos (sem o dígito verificador)


def cod7(s: pd.Series) -> pd.Series:
    return s.astype(str).str.replace(r"\D", "", regex=True).str[:6].map(by6)


def brn(s: pd.Series) -> pd.Series:  # número no formato brasileiro (1.234,56)
    s = s.astype(str).str.strip()
    br = s.str.contains(",", regex=False) | s.str.fullmatch(r"\d{1,3}(\.\d{3})+")
    return pd.to_numeric(s.where(~br, s.str.replace(".", "", regex=False).str.replace(",", ".", regex=False)), errors="coerce")


def fileinfo_m(name, url):
    p = RMV / name
    return {"file": name, "url": url, "retrieved": "2026-12-22", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


RM = json.load(open(RMV / "coleta.json")) if (RMV / "coleta.json").exists() else {}
fg_nov = sorted(RMV.glob("mcmv_fgts_agg_20*.csv.gz"))
fg_jul = sorted(RMV.glob("mcmv_fgts_agg_*-07-2026.csv.gz"))
if (RMV / "mcmv_subsidiado.csv.gz").exists() and fg_nov and dom:
    og = pd.read_csv(RMV / "mcmv_subsidiado.csv.gz", dtype=str)
    og_ref = og.data_referencia.iloc[0]
    og["cod"] = cod7(og.cod_ibge)
    for k in ("qtd_uh", "qtd_uh_entregues", "qtd_uh_vigentes", "qtd_uh_distratadas", "val_contratado_total"):
        og[k] = brn(og[k]).fillna(0)
    og["ano"] = pd.to_numeric(og.dt_assinatura.str[-4:], errors="coerce")
    og["modalidade"] = og.txt_modalidade.str.strip().replace({"RURAL": "Rural"})
    sem_cod = int(og.cod.isna().sum())
    og = og[og.ano.between(2009, 2026)]  # o programa começa em 2009 (Lei 11.977/2009); 2007–2008 são contratos anteriores
    fg = pd.read_csv(fg_nov[-1], dtype={"cod_ibge": str, "ano": str})
    fg_ref = str(fg.data_referencia.iloc[0])
    fg["cod"] = cod7(fg.cod_ibge)
    fg["ano"] = pd.to_numeric(fg.ano, errors="coerce")
    fg = fg[fg.ano.between(2009, 2026)]
    fg_sem = int(fg.cod.isna().sum())

    def por_mun(df, col, anos=(2009, 2026)):
        d = df[df.ano.between(*anos) & df.cod.isin(known)]
        return {k: float(v) for k, v in d.groupby("cod")[col].sum().items()}

    o_uh, o_ent = por_mun(og, "qtd_uh"), por_mun(og, "qtd_uh_entregues")
    o_dis = por_mun(og, "qtd_uh_distratadas")
    f_uh, f_uh23 = por_mun(fg, "qtd_uh_financiadas"), por_mun(fg, "qtd_uh_financiadas", (2023, 2026))
    o_uh23 = por_mun(og, "qtd_uh", (2023, 2026))
    tot_uh = {k: o_uh.get(k, 0) + f_uh.get(k, 0) for k in set(o_uh) | set(f_uh)}
    tot23 = {k: o_uh23.get(k, 0) + f_uh23.get(k, 0) for k in set(o_uh23) | set(f_uh23)}
    for k in known:  # município sem registro na base = 0 unidades (a base lista todas as contratações)
        tot_uh.setdefault(k, 0.0)
        tot23.setdefault(k, 0.0)
    SRC_O, SRC_F = "mcid_mcmv_subsidiado", "mcid_mcmv_fgts"
    add_col("mcmv_uh_2009_2026", "MCMV: unidades contratadas 2009–2026", "int", "unidades", SRC_O,
            f"Unidades habitacionais do Minha Casa, Minha Vida contratadas de 2009 a 2026: subsidiadas pelo OGU (posição {og_ref}) "
            f"+ financiadas pelo FGTS (posição {fg_ref}). Soma de duas bases oficiais do Ministério das Cidades.", tot_uh, "neutral")
    add_col("mcmv_uh_2023_2026", "MCMV: unidades contratadas 2023–2026", "int", "unidades", SRC_O,
            "Mesma soma (OGU + FGTS), só contratos assinados de 2023 a 2026 (fase atual do programa, Lei 14.620/2023).", tot23)
    add_col("mcmv_ogu_uh", "MCMV subsidiado (OGU): unidades contratadas", "int", "unidades", SRC_O,
            "Unidades contratadas com subsídio do Orçamento Geral da União (FAR, Entidades, Rural, Oferta Pública, FNHIS), "
            f"2009–2026, incluindo as depois distratadas. Posição {og_ref}.", o_uh)
    add_col("mcmv_ogu_entregues", "MCMV subsidiado (OGU): unidades entregues", "int", "unidades", SRC_O,
            f"Unidades entregues das contratações OGU de 2009–2026 (campo qtd_uh_entregues). Posição {og_ref}.", o_ent)
    add_col("mcmv_ogu_distratadas", "MCMV subsidiado (OGU): unidades distratadas", "int", "unidades", SRC_O,
            "Unidades de contratos OGU distratados/cancelados (campo qtd_uh_distratadas).", o_dis)
    add_col("mcmv_fgts_uh", "MCMV financiado (FGTS): unidades financiadas", "int", "unidades", SRC_F,
            f"Unidades financiadas com recursos do FGTS a pessoas físicas nas faixas de renda do MCMV, 2009–2026. Posição {fg_ref}.", f_uh)
    lens_desc = ("Unidades do Minha Casa, Minha Vida contratadas no período (subsidiadas pelo OGU + financiadas pelo FGTS) "
                 "÷ domicílios ocupados do Censo 2022 × 1.000. É uma razão simples para comparar municípios de tamanhos diferentes; "
                 "não é a parcela de domicílios atendidos (o denominador é de 2022 e o numerador soma vários anos).")
    add_lens("mcmv_uh_mil_dom", "MCMV: unidades contratadas por mil domicílios (2009–2026)", "🏘️", "l-home", "unidades por mil domicílios",
             "float", "home", "neutral", SRC_O, lens_desc, ratio_lens(tot_uh, dom, scale=1000, digits=1))
    add_lens("mcmv_uh_mil_dom_2023", "MCMV: unidades contratadas por mil domicílios (2023–2026)", "🏘️", "l-home",
             "unidades por mil domicílios", "float", "home", "neutral", SRC_O, lens_desc.replace("no período", "de 2023 a 2026"),
             ratio_lens(tot23, dom, scale=1000, digits=1))
    o_ent_all = {k: o_ent.get(k, 0.0) for k in known}
    add_lens("mcmv_ogu_entregues_mil_dom", "MCMV subsidiado: unidades entregues por mil domicílios", "🔑", "l-home",
             "unidades por mil domicílios", "float", "homeownership", "neutral", SRC_O,
             "Unidades subsidiadas pelo OGU (faixa de menor renda) já entregues, contratadas de 2009 a 2026, ÷ domicílios ocupados "
             "do Censo 2022 × 1.000. Não inclui o FGTS (financiamento: o imóvel é entregue na assinatura ou na conclusão da obra, "
             "e a base não informa entrega).", ratio_lens(o_ent_all, dom, scale=1000, digits=1))

    # ---- séries e tabelas para o painel (Brasil e UF)
    ser_o = og.groupby("ano")[["qtd_uh", "qtd_uh_entregues", "qtd_uh_distratadas"]].sum()
    ser_f = fg.groupby("ano").qtd_uh_financiadas.sum()
    anos = list(range(2009, 2027))
    fx = {}
    if fg_jul:
        fj = pd.read_csv(fg_jul[-1], dtype={"cod_ibge": str, "ano": str, "faixa": str})
        fj["ano"] = pd.to_numeric(fj.ano, errors="coerce")
        fj = fj[fj.ano.between(2009, 2026)]
        fx = {"posicao": str(fj.data_referencia.iloc[0]),
              "faixas": [FAIXA_FGTS.get(k, k) for k in ("1", "2", "3", "4", "sem faixa")],
              "anos": anos,
              "valores": [[int(fj[(fj.ano == a) & (fj.faixa == k)].qtd_uh_financiadas.sum()) for a in anos]
                          for k in ("1", "2", "3", "4", "sem faixa")]}
    og_uf = og.assign(uf=og.cod.map(uf_of)).groupby("uf")[["qtd_uh", "qtd_uh_entregues"]].sum()
    fg_uf = fg.assign(uf=fg.cod.map(uf_of)).groupby("uf").qtd_uh_financiadas.sum()
    fg_uf23 = fg[fg.ano >= 2023].assign(uf=lambda d: d.cod.map(uf_of)).groupby("uf").qtd_uh_financiadas.sum()
    og_uf23 = og[og.ano >= 2023].assign(uf=lambda d: d.cod.map(uf_of)).groupby("uf").qtd_uh.sum()
    dom_uf = defaultdict(float)
    for k, v in dom.items():
        dom_uf[uf_of[k]] += v
    ufs = {}
    for u in sorted(dom_uf):
        o, f = float(og_uf.qtd_uh.get(u, 0)), float(fg_uf.get(u, 0))
        t23 = float(og_uf23.get(u, 0) + fg_uf23.get(u, 0))
        ufs[u] = {"ogu": int(o), "ogu_entregues": int(og_uf.qtd_uh_entregues.get(u, 0)), "fgts": int(f), "total": int(o + f),
                  "total_2023": int(t23), "por_mil_dom": round((o + f) / dom_uf[u] * 1000, 1),
                  "por_mil_dom_2023": round(t23 / dom_uf[u] * 1000, 1)}
    mod = og.groupby("modalidade")[["qtd_uh", "qtd_uh_entregues", "qtd_uh_distratadas"]].sum().sort_values("qtd_uh", ascending=False)
    sit = og.groupby("txt_situacao_empreendimento")[["qtd_uh", "qtd_uh_entregues"]].sum()
    top = sorted(((k, v) for k, v in tot_uh.items() if v > 0), key=lambda kv: -kv[1])[:15]
    BR = {"ogu": int(ser_o.qtd_uh.sum()), "ogu_entregues": int(ser_o.qtd_uh_entregues.sum()),
          "ogu_distratadas": int(ser_o.qtd_uh_distratadas.sum()), "fgts": int(ser_f.sum()),
          "ogu_2023": int(ser_o.qtd_uh[ser_o.index >= 2023].sum()), "fgts_2023": int(ser_f[ser_f.index >= 2023].sum())}
    BR["total"], BR["total_2023"] = BR["ogu"] + BR["fgts"], BR["ogu_2023"] + BR["fgts_2023"]
    OUT["mcmv"] = {
        "status": "ok", "nota": "", "posicao_ogu": og_ref, "posicao_fgts": fg_ref, "pagina": MCMV_PAG,
        "brasil": BR, "anos": anos,
        "serie_ogu": [int(ser_o.qtd_uh.get(a, 0)) for a in anos],
        "serie_ogu_entregues": [int(ser_o.qtd_uh_entregues.get(a, 0)) for a in anos],
        "serie_fgts": [int(ser_f.get(a, 0)) for a in anos],
        "faixas_fgts": fx,
        "modalidades": [{"nome": m, "uh": int(r.qtd_uh), "entregues": int(r.qtd_uh_entregues), "distratadas": int(r.qtd_uh_distratadas)}
                        for m, r in mod.iterrows()],
        "situacao": {k: {"uh": int(r.qtd_uh), "entregues": int(r.qtd_uh_entregues)} for k, r in sit.iterrows()},
        "uf": ufs,
        "top_municipios": [{"cod": k, "nome": name_of.get(k), "uf": uf_of.get(k), "uh": int(v),
                            "por_mil_dom": round(v / dom[k] * 1000, 1) if dom.get(k) else None} for k, v in top],
        "municipios_com_contrato": sum(1 for v in tot_uh.values() if v > 0),
        "conferencia": {"oficial_2023": 2_900_000, "oficial_data": "15/12/2026",
                        "oficial_fonte": "Balanço do Ministério das Cidades divulgado em 15/12/2026 (≈ 2,9 milhões de moradias "
                                         "contratadas desde 2023; número arredondado, inclui todas as linhas do programa)",
                        "base_2023": BR["total_2023"]},
        "sem_codigo": {"ogu": sem_cod, "fgts": fg_sem},
    }
    print(f"MCMV: OGU {BR['ogu']:,} UH ({BR['ogu_entregues']:,} entregues) + FGTS {BR['fgts']:,} = {BR['total']:,} (2009–2026); "
          f"2023–2026: {BR['total_2023']:,}; {OUT['mcmv']['municipios_com_contrato']} municípios; sem código: {sem_cod}/{fg_sem}")
    NEW.append({"id": SRC_O, "title": f"Minha Casa, Minha Vida — Subsidiado (OGU), empreendimentos (posição {og_ref})",
                "publisher": "Ministério das Cidades, Secretaria Nacional de Habitação", "homepage": MCMV_PAG,
                "license": "Creative Commons Atribuição (Plano de Dados Abertos do MCID)", "vintage": og_ref,
                "description": "Um registro por empreendimento contratado com recursos do Orçamento Geral da União desde o início "
                               "do programa: município, data de assinatura, modalidade, situação, unidades contratadas, entregues, "
                               "vigentes e distratadas. Coleta: " + COLM + ".", "used_for": ["Painel Moradia", "Lentes MCMV"],
                "files": [fileinfo_m("mcmv_subsidiado.csv.gz", RM.get("subsidiado", {}).get("url", MCMV_PAG))]})
    files_f = [fileinfo_m(fg_nov[-1].name, RM.get("fgts", {}).get("url", MCMV_PAG))]
    if fg_jul:
        files_f.append(fileinfo_m(fg_jul[-1].name, RM.get("fgts_faixa", {}).get("url", MCMV_PAG)))
    NEW.append({"id": SRC_F, "title": f"Minha Casa, Minha Vida — Financiado com FGTS, dados sintéticos (posição {fg_ref})",
                "publisher": "Ministério das Cidades, Secretaria Nacional de Habitação", "homepage": MCMV_PAG,
                "license": "Creative Commons Atribuição (Plano de Dados Abertos do MCID)", "vintage": fg_ref,
                "description": "Unidades financiadas com recursos do FGTS a pessoas físicas nas faixas de renda do MCMV, agrupadas "
                               "por município e ano de contratação. A divisão por faixa de renda vem da edição de 24/07/2026 "
                               "(a última que traz essa coluna). Coleta: " + COLM + ".", "used_for": ["Painel Moradia", "Lentes MCMV"],
                "files": files_f})
else:
    OUT["mcmv"] = {"status": "não coletado",
                   "nota": "Bases do MCMV ausentes (rode tools/coleta_mcmv.py e mova a saída para raw_mcmv/)."}

# =================================================================================================================
# gravar
# =================================================================================================================
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "moradia" for g in ld["groups"]):
    ld["groups"].append({"id": "moradia", "name": "Moradia", "icon": "g-life"})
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
for f in fields:  # arredonda percentuais
    if f["format"] == "pct":
        j = cdoc["columns"].index(f["key"])
        for r in cdoc["rows"]:
            if r[j] is not None:
                r[j] = round(r[j], 4)
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))

json.dump(OUT, open(WEB / "moradia.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes, {len(fields)} colunas, {len(NEW)} fontes; moradia.json "
      f"{(WEB / 'moradia.json').stat().st_size / 1e3:.0f} kB")
