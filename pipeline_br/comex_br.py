"""Brasil: comércio exterior por município (ComexStat/MDIC-SECEX), 2025 e 2026 acumulado — análise descritiva.

Entrada: raw_comex/ (coletado pelo GitHub Actions com tools/coleta_comex.py, branch coleta-comex).
Saída:
- lentes (grupo "comex"): % das exportações para a China, nº de destinos, participação do maior destino, HHI dos
  destinos, % de produtos básicos e de manufaturados (fator agregado do MDIC) e crescimento jan–mês/2026 vs jan–mês/2025;
- colunas do counties.json com os mesmos indicadores por município;
- web/data/comex.json (carregado só quando o painel "Comércio" abre): cesta de cada município (parceiros e produtos),
  totais do Brasil conferidos com a API oficial do ComexStat e rotas URF (porto/aeroporto/fronteira) → país.

Tudo é descritivo: somas, participações (razões), contagens e o índice de Herfindahl-Hirschman (soma dos quadrados das
participações). Metodologia em docs/metodologia/comex.md.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import unicodedata
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF, Albers, MapProj  # noqa: E402

RM, WEB = ROOT / "raw_comex", ROOT / "web" / "data"
if not (RM / "mun_totais.json").exists():
    print("comex: raw_comex/ ausente (rode tools/coleta_comex.py no Actions), pulando")
    sys.exit(0)

W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
pj = W["proj"]
proj = MapProj(Albers(**pj["albers"]), pj["min_x"], pj["max_y"], pj["margin"])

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
pop_mun = {r[ci["geoid"]]: r[ci["population"]] for r in cdoc["rows"] if r[ci["population"]]}
GEOS = {r[ci["geoid"]] for r in cdoc["rows"]}
geo6 = {g[:6]: g for g in GEOS}
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def spread(values: dict) -> list:
    out = [0.0] * grid.size
    for cod, v in values.items():
        if v is None:
            continue
        for cell, f in share.get(cod, ()):
            out[cell] += v * f
    return out


def ratio_lens(num: dict, den: dict, scale=1.0, digits=3, min_den=0.0, minus=0.0):
    """Razão das somas no hex: Σ num / Σ den (cada município entra com a parcela da sua área no hex)."""
    a, b = spread(num), spread({k: den[k] for k in num if k in den})
    return [round(a[i] / b[i] * scale - minus, digits) if owner[i] >= 0 and b[i] > min_den else None for i in range(grid.size)]


def pct_rank(vals, lo=0.02, hi=0.98):
    v = sorted(x for x in vals if x is not None)
    return [v[int(lo * (len(v) - 1))], v[int(hi * (len(v) - 1))]] if v else [0, 1]


def fileinfo(name, url):
    p = RM / name
    return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols, fields, lenses = {}, [], []


def add_col(key, label, fmt, unit, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": "mdic_comexstat_destinos",
                   "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, desc, vals, note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None])
    L = {"id": id_, "group": "comex", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt, "scale": "linear",
         "higher_is": higher, "source": "mdic_comexstat_destinos", "ramp": US[ramp], "domain": [round(d[0], 4), round(d[1], 4)],
         "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


# =================================================================================================================
MES = ["", "jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MT = json.load(open(RM / "mun_totais.json"))
API = json.load(open(RM / "api_totais.json"))
NT = json.load(open(RM / "ncm_totais.json"))
MC = int(MT["mes_corte_2026"])
P26, P25Y = f"jan–{MES[MC]}/2026", f"jan–{MES[MC]}/2025"
UFCOD = {sig: cod for cod, (sig, _) in UF.items()}

pais = pd.read_csv(RM / "tab_pais.csv", dtype=str).set_index("CO_PAIS")
NOT_COUNTRY = {"000", "100", "990", "994", "995", "997", "998", "999"}  # "não definido", ZFM, provisão de bordo etc.
CHINA = "160"  # China continental (Hong Kong 351 e Macau 447 são códigos à parte no ComexStat)
assert pais.loc[CHINA, "CO_PAIS_ISOA3"] == "CHN"
sh = pd.read_csv(RM / "tab_ncm_sh.csv", dtype=str).drop_duplicates("CO_SH4").set_index("CO_SH4")
fat_nome = {"01": "Básicos", "02": "Semimanufaturados", "03": "Manufaturados"}


def load(fl, ano):
    df = pd.read_csv(RM / f"mun_pais_sh4_{fl}_{ano}.csv.gz", dtype={"CO_MUN": str, "SG_UF_MUN": str, "CO_PAIS": str, "SH4": str})
    # O ComexStat numera alguns estados de outro jeito que o IBGE (SP 34, GO 53, MS 52, DF 54): a UF vem da sigla.
    uf = df.SG_UF_MUN.map(UFCOD)
    df["geo"] = (uf + df.CO_MUN.str[2:6]).map(geo6)
    return df


def by_period(df, ano):
    """Dict período → DataFrame com coluna v (US$ FOB)."""
    if ano == 2025:
        return {"2025": df.assign(v=df.fob), "2025ytd": df.assign(v=df.fob_ytd)}
    return {"2026": df.assign(v=df.fob)}


D = {}
lost = {}
for fl in ("exp", "imp"):
    for ano in (2025, 2026):
        df = load(fl, ano)
        lost[f"{fl}_{ano}"] = (int(df.geo.isna().sum()), float(df[df.geo.isna()].fob.sum()))
        for k, v in by_period(df, ano).items():
            D[(fl, k)] = v
print("comex: linhas sem município no mapa (código, US$):", {k: (n, round(v / 1e6, 1)) for k, (n, v) in lost.items()})
PER = ["2025", "2025ytd", "2026"]

# --- conferência com os totais oficiais (API do ComexStat) ------------------------------------------------------------
conf = []
for fl, flow in (("exp", "export"), ("imp", "import")):
    for k, key in (("2025", f"{flow}_2025_ate12"), ("2025ytd", f"{flow}_2025_ate{MC:02d}"), ("2026", f"{flow}_2026_ate{MC:02d}")):
        soma = float(D[(fl, k)].v.sum())
        of = API.get(key)
        conf.append({"fluxo": fl, "periodo": k, "soma_arquivos": round(soma), "oficial_api": of,
                     "dif_pct": None if not of else round((soma / of - 1) * 100, 4)})
for c in conf:
    print(f"  conferência {c['fluxo']} {c['periodo']}: arquivos US$ {c['soma_arquivos'] / 1e9:.3f} bi × API "
          f"{(c['oficial_api'] or 0) / 1e9:.3f} bi ({c['dif_pct']}%)")
    assert c["dif_pct"] is None or abs(c["dif_pct"]) < 0.01, "total diverge do oficial"
# China pela API (detalhe por país)
api_china = {}
for ano in (2025, 2026):
    p = RM / f"api_exp_pais_{ano}.csv"
    if p.exists():
        a = pd.read_csv(p)
        row = a[a.country == "China"]
        api_china["2025" if ano == 2025 else "2026"] = float(row.metricFOB.iloc[0]) if len(row) else None

# --- fator agregado: SH4 → participação de cada fator (pesos nacionais por NCM) ----------------------------------------
FW = {}
for ano, k in ((2025, "2025"), (2025, "2025ytd"), (2026, "2026")):
    f = pd.read_csv(RM / f"sh4_fator_exp_{ano}.csv", dtype={"SH4": str, "CO_FAT_AGREG": str})
    col = "fob_ytd" if k == "2025ytd" else "fob"
    f["CO_FAT_AGREG"] = f.CO_FAT_AGREG.fillna("?")
    p = f.pivot_table(index="SH4", columns="CO_FAT_AGREG", values=col, aggfunc="sum", fill_value=0)
    FW[k] = p.div(p.sum(axis=1).where(lambda s: s > 0), axis=0).fillna(0)
mixed = int(((FW["2026"].max(axis=1)) < 0.999).sum())


def fator_shares(df, k):
    """US$ por fator agregado (01, 02, 03, ?) somando por SH4 com os pesos nacionais do mesmo período."""
    s = df.groupby("SH4").v.sum()
    w = FW[k].reindex(s.index).fillna(0)
    w.loc[w.sum(axis=1) == 0, "?"] = 1.0 if "?" in w.columns else 0
    if "?" not in w.columns:
        w["?"] = (w.sum(axis=1) == 0).astype(float)
    return (w.mul(s, axis=0)).sum()


# --- por município -------------------------------------------------------------------------------------------------
def mun_stats(df):
    df = df[df.geo.notna()]
    tot_ = df.groupby("geo").v.sum()
    gp = df[~df.CO_PAIS.isin(NOT_COUNTRY)].groupby(["geo", "CO_PAIS"]).v.sum()
    gp = gp[gp > 0]
    return df, tot_, gp


IND = {}  # período → dict de indicadores por município
for k in PER:
    df, te, gp = mun_stats(D[("exp", k)])
    sh_ = gp / gp.groupby(level=0).transform("sum")
    ind = pd.DataFrame({
        "exp": te,
        "china": gp.xs(CHINA, level=1) if CHINA in gp.index.get_level_values(1) else 0,
        "ndest": gp.groupby(level=0).size(),
        "maior": sh_.groupby(level=0).max(),
        "hhi": (sh_ * 100).pow(2).groupby(level=0).sum(),
    })
    ind["china"] = ind.china.fillna(0)
    ind["maior_pais"] = sh_.groupby(level=0).idxmax().map(lambda t: t[1])
    fz = df.groupby("geo", group_keys=True)[["SH4", "v"]].apply(lambda g: fator_shares(g, k))
    for c in ("01", "02", "03", "?"):
        ind[f"f{c}"] = fz[c] if c in fz.columns else 0.0
    IND[k] = ind
    print(f"comex {k}: {int((ind.exp > 0).sum())} municípios exportadores, US$ {ind.exp.sum() / 1e9:.1f} bi")
imp_tot = {k: D[("imp", k)][D[("imp", k)].geo.notna()].groupby("geo").v.sum() for k in PER}

# --- colunas do counties.json (período mais recente, jan–mês/2026) ----------------------------------------------------
I = IND["2026"][IND["2026"].exp > 0]
I25 = IND["2025ytd"]
d = lambda s: {g: float(v) for g, v in s.items() if v == v}  # noqa: E731
nome_pais = lambda c: pais.loc[c, "NO_PAIS"] if c in pais.index else c  # noqa: E731
add_col("comex_china_pct", f"Exportações para a China ({P26}, %)", "pct", "fração",
        f"Parcela das exportações do município (US$ FOB, {P26}) que teve a China como destino (ComexStat).", d((I.china / I.exp).round(4)))
add_col("comex_n_destinos", f"Países de destino das exportações ({P26})", "int", "países",
        f"Número de países para os quais o município exportou algo em {P26}.", d(I.ndest))
add_col("comex_maior_destino", f"Maior destino das exportações ({P26})", "text", None,
        "País que mais comprou do município e sua parcela do total.",
        {g: f"{nome_pais(r.maior_pais)} ({r.maior:.0%})" for g, r in I.iterrows() if isinstance(r.maior_pais, str)})
add_col("comex_maior_destino_pct", f"Participação do maior destino ({P26}, %)", "pct", "fração",
        "Parcela das exportações que foi para o principal país de destino.", d(I.maior.round(4)))
add_col("comex_hhi_destinos", f"HHI dos destinos das exportações ({P26})", "int", "0–10.000",
        "Índice de Herfindahl-Hirschman: soma dos quadrados das participações (em %) de cada país de destino. "
        "10.000 = um só destino; perto de 0 = muitos destinos pequenos.", d(I.hhi.round(0)))
for c, nm in fat_nome.items():
    add_col("comex_fator_" + unicodedata.normalize("NFD", nm.lower()).encode("ascii", "ignore").decode().replace(" ", "_") + "_pct", f"Exportações de produtos {nm.lower()} ({P26}, %)", "pct", "fração",
            f"Parcela das exportações em produtos {nm.lower()}, pela classificação por fator agregado do MDIC "
            "(SH4 repartido pelos pesos nacionais das NCMs).", d((I[f"f{c}"] / I.exp).round(4)))
base = I25.exp.reindex(I.index.union(I25.index)).fillna(0)
cres = (IND["2026"].exp.reindex(base.index).fillna(0) / base - 1).where(base >= 1e5)
add_col("comex_exp_cresc_pct", f"Crescimento das exportações ({P26} vs {P25Y}, %)", "pct", "fração",
        f"Variação do valor exportado em US$ FOB nos mesmos meses: {P26} sobre {P25Y}. Vazio se o município exportou "
        "menos de US$ 100 mil no período de 2025.", d(cres.round(4)), higher="good")
ib = imp_tot["2025ytd"]
icres = (imp_tot["2026"].reindex(ib.index).fillna(0) / ib - 1).where(ib >= 1e5)
add_col("comex_imp_cresc_pct", f"Crescimento das importações ({P26} vs {P25Y}, %)", "pct", "fração",
        f"Variação do valor importado em US$ FOB nos mesmos meses: {P26} sobre {P25Y}. Vazio abaixo de US$ 100 mil em 2025.",
        d(icres.round(4)))

# --- lentes (hex = soma dos municípios que o cobrem, cada um com a parcela da sua área) ---------------------------------
exp = d(I.exp)
MIN = 1e6  # hex com menos de US$ 1 milhão exportado fica sem valor (participações de valores minúsculos enganam)
NOTE = "O ComexStat atribui a exportação ao domicílio fiscal da empresa exportadora, que nem sempre é onde se produz."
add_lens("comex_china_pct", f"Exportações para a China ({P26})", "🇨🇳", "t-trade", "% das exportações", "pct", "foreign_born", "neutral",
         f"Parcela das exportações (US$ FOB, {P26}) com destino à China continental. Hex sem valor: menos de US$ 1 milhão exportado.",
         ratio_lens(d(I.china), exp, min_den=MIN, digits=4), note=NOTE, domain=[0, 1])
add_lens("comex_n_destinos", f"Número de países de destino ({P26})", "🌍", "t-trade", "países", "float", "amenities", "neutral",
         f"Quantos países compraram do município em {P26}. No hex, média dos municípios ponderada pelo valor exportado.",
         ratio_lens(d(I.ndest * I.exp), exp, min_den=MIN, digits=1), note=NOTE)
add_lens("comex_maior_destino_pct", f"Participação do maior destino ({P26})", "🎯", "t-trade", "% das exportações", "pct", "poverty",
         "neutral", f"Parcela das exportações do município que foi para o seu principal país comprador ({P26}). No hex, média ponderada pelo "
         "valor exportado. Quanto maior, mais dependente de um só cliente.",
         ratio_lens(d(I.maior * I.exp), exp, min_den=MIN, digits=4), note=NOTE, domain=[0, 1])
add_lens("comex_hhi_destinos", f"Concentração dos destinos, HHI ({P26})", "📊", "t-trade", "HHI (0 a 10.000)", "float", "poverty", "neutral",
         "Índice de Herfindahl-Hirschman dos países de destino: soma dos quadrados das participações em %. 10.000 = um só país; "
         "abaixo de 1.500 costuma-se chamar de pouco concentrado. No hex, média ponderada pelo valor exportado.",
         ratio_lens(d(I.hhi * I.exp), exp, min_den=MIN, digits=0), note=NOTE, domain=[0, 10000])
add_lens("comex_basicos_pct", f"Exportações de produtos básicos ({P26})", "🌾", "i-agriculture", "% das exportações", "pct", "farmland",
         "neutral", "Parcela das exportações em produtos básicos (soja em grão, minério, petróleo bruto, carnes…), pela classificação "
         "por fator agregado do MDIC.", ratio_lens(d(I.f01), exp, min_den=MIN, digits=4), note=NOTE, domain=[0, 1])
add_lens("comex_manufaturados_pct", f"Exportações de manufaturados ({P26})", "🏭", "i-manufacturing", "% das exportações", "pct",
         "developed", "neutral", "Parcela das exportações em produtos manufaturados (aviões, veículos, máquinas, combustíveis refinados…), "
         "pela classificação por fator agregado do MDIC.", ratio_lens(d(I.f03), exp, min_den=MIN, digits=4), note=NOTE, domain=[0, 1])
base_d = d(base)
v = ratio_lens({g: float(IND["2026"].exp.get(g, 0.0)) for g in base_d}, base_d, min_den=MIN, digits=4, minus=1.0)
add_lens("comex_exp_cresc", f"Crescimento das exportações ({P26} vs {P25Y})", "📈", "t-trade", "variação %", "pct", "income", "good",
         f"Variação do valor exportado (US$ FOB) nos mesmos meses: {P26} sobre {P25Y}. Hex sem valor: menos de US$ 1 milhão em 2025.",
         v, note="Preços de commodities e câmbio mexem muito nesta conta; variação em dólar, sem descontar a inflação.",
         domain=[-0.5, 0.5])

# --- comex.json: cesta por município, Brasil e rotas ------------------------------------------------------------------
TOPN = 8


def tops(df, key, n=TOPN):
    g = df[df.geo.notna()].groupby(["geo", key]).v.sum()
    g = g[g > 0].sort_values(ascending=False)
    out = defaultdict(list)
    for (geo, c), val in g.items():
        if len(out[geo]) < n:
            out[geo].append([c, int(round(val))])
    return out


mun = defaultdict(dict)
for fl in ("exp", "imp"):
    for k in PER:
        df = D[(fl, k)]
        t = df[df.geo.notna()].groupby("geo").v.sum()
        for g, val in t.items():
            mun[g].setdefault(fl[0], [0, 0, 0])[PER.index(k)] = int(round(val))
        if k == "2025ytd":
            continue
        for key, tag in (("CO_PAIS", "p"), ("SH4", "s")):
            for g, lst in tops(df, key).items():
                mun[g][f"{fl[0]}{tag}{k[2:]}"] = lst
for k in ("2025", "2026"):
    ind = IND[k]
    for g, r in ind[ind.exp > 0].iterrows():
        m = mun[g]
        m[f"x{k[2:]}"] = [int(round(r.china)), int(r.ndest) if r.ndest == r.ndest else 0, round(float(r.maior), 4) if r.maior == r.maior else None,
                          int(round(r.hhi)) if r.hhi == r.hhi else None, int(round(r.f01)), int(round(r.f02)), int(round(r.f03)), int(round(r["f?"]))]
mun = {g: m for g, m in mun.items() if any(x > 0 for x in m.get("e", [0]) + m.get("i", [0]))}

# Brasil
brasil = {"conferencia": conf}
for fl in ("exp", "imp"):
    for k in PER:
        df = D[(fl, k)]
        brasil.setdefault(fl, {})[k] = int(round(df.v.sum()))
        if k == "2025ytd":
            continue
        for key, tag, n in (("CO_PAIS", "paises", 20), ("SH4", "produtos", 20)):
            g = df.groupby(key).v.sum().sort_values(ascending=False).head(n)
            brasil.setdefault(f"{fl}_{tag}", {})[k] = [[c, int(round(x))] for c, x in g.items()]
        g = df[df.geo.notna()].groupby("geo").v.sum().sort_values(ascending=False).head(20)
        brasil.setdefault(f"{fl}_municipios", {})[k] = [[c, int(round(x))] for c, x in g.items()]
        bu = df.groupby("SG_UF_MUN").v.sum().sort_values(ascending=False)
        brasil.setdefault(f"{fl}_uf", {})[k] = [[c, int(round(x))] for c, x in bu.items()]
    if fl == "exp":
        for k in PER:
            df = D[("exp", k)]
            fz = fator_shares(df, k)
            brasil.setdefault("fator", {})[k] = {c: int(round(fz.get(c, 0))) for c in ("01", "02", "03", "?")}
            gp = df[~df.CO_PAIS.isin(NOT_COUNTRY)].groupby("CO_PAIS").v.sum()
            s_ = gp / gp.sum()
            brasil.setdefault("conc", {})[k] = {"china": int(round(gp.get(CHINA, 0))), "ndest": int((gp > 0).sum()),
                                                 "maior": round(float(s_.max()), 4), "hhi": int(round(((s_ * 100) ** 2).sum()))}
nt_key = {"2025": ("EXP_2025", "por_fator"), "2025ytd": ("EXP_2025", "por_fator_ytd"), "2026": ("EXP_2026", "por_fator")}
brasil["fator_oficial_ncm"] = {k: {c: int(v) for c, v in NT[a][b].items()} for k, (a, b) in nt_key.items()}
brasil["china_api"] = api_china
for k in PER:
    a, b = brasil["fator"][k], brasil["fator_oficial_ncm"][k]
    for c in ("01", "02", "03"):
        dif = a[c] / b[c] - 1
        print(f"  fator {fat_nome[c]} {k}: SH4 repartido US$ {a[c] / 1e9:.2f} bi × NCM oficial {b[c] / 1e9:.2f} bi ({dif:+.3%})")
for k, kk in (("2025", "2025"), ("2026", "2026")):
    if api_china.get(kk):
        print(f"  China {k}: arquivos US$ {brasil['conc'][k]['china'] / 1e9:.3f} bi × API {api_china[kk] / 1e9:.3f} bi")

# Rotas: URF de despacho → país (URF = unidade da Receita Federal onde a mercadoria saiu do país)
# Posição aproximada de cada URF (porto, aeroporto ou ponte de fronteira), lon/lat da instalação ou da cidade-sede.
URF_POS = {
    "0817800": ("Porto de Santos", -46.30, -23.96), "0917800": ("Porto de Paranaguá", -48.51, -25.50),
    "0717800": ("Porto de Itaguaí", -43.84, -22.93), "0317903": ("São Luís (Itaqui e Ponta da Madeira)", -44.36, -2.57),
    "0727600": ("Porto de Vitória (e Tubarão)", -40.27, -20.29), "0710251": ("Campos dos Goytacazes (Porto do Açu e bacia de Campos)", -41.00, -21.83),
    "1017700": ("Porto de Rio Grande", -52.08, -32.05), "0817600": ("Aeroporto de Guarulhos", -46.47, -23.43),
    "0927700": ("Porto de São Francisco do Sul", -48.64, -26.24), "0217800": ("Belém (Vila do Conde, Barcarena)", -48.75, -1.54),
    "0717600": ("Porto do Rio de Janeiro", -43.19, -22.89), "0517800": ("Salvador (e Aratu)", -38.51, -12.97),
    "1017503": ("São Borja (ponte para a Argentina)", -56.00, -28.66), "0710200": ("Niterói (plataformas da bacia de Santos)", -43.12, -22.88),
    "1017500": ("Uruguaiana (ponte para a Argentina)", -57.08, -29.75), "0927800": ("Porto de Itajaí", -48.66, -26.90),
    "0917500": ("Foz do Iguaçu (pontes para o Paraguai e a Argentina)", -54.59, -25.51), "0817700": ("Aeroporto de Viracopos", -47.13, -23.01),
    "0227600": ("Porto de Manaus", -60.02, -3.14), "0317900": ("Fortaleza (e Pecém)", -38.52, -3.72),
    "0227700": ("Aeroporto de Manaus", -60.05, -3.04), "0210200": ("Santarém", -54.72, -2.42),
    "0812051": ("Porto de São Sebastião", -45.40, -23.81), "0417902": ("Porto de Suape", -34.95, -8.39),
    "0147600": ("Corumbá (fronteira com a Bolívia)", -57.65, -19.01), "1017701": ("Chuí (fronteira com o Uruguai)", -53.46, -33.69),
    "0927502": ("Porto de Imbituba", -48.66, -28.23), "0717700": ("Aeroporto do Galeão", -43.25, -22.81),
}
# Coordenadas de referência (cidade principal ou capital) dos destinos, só para a DIREÇÃO do arco no mapa.
PAIS_POS = {
    "CHN": (31.2, 121.5), "USA": (38.9, -77.0), "ARG": (-34.6, -58.4), "NLD": (51.9, 4.5), "ESP": (40.4, -3.7), "SGP": (1.3, 103.8),
    "CHL": (-33.4, -70.6), "MEX": (19.4, -99.1), "CAN": (45.4, -75.7), "IND": (19.1, 72.9), "JPN": (35.7, 139.7), "KOR": (37.6, 127.0),
    "DEU": (52.5, 13.4), "ITA": (41.9, 12.5), "BEL": (50.9, 4.4), "MYS": (3.1, 101.7), "URY": (-34.9, -56.2), "PRY": (-25.3, -57.6),
    "BOL": (-16.5, -68.1), "PER": (-12.0, -77.0), "COL": (4.7, -74.1), "VNM": (21.0, 105.8), "THA": (13.8, 100.5), "IDN": (-6.2, 106.8),
    "PHL": (14.6, 121.0), "HKG": (22.3, 114.2), "TWN": (25.0, 121.5), "SAU": (24.7, 46.7), "ARE": (24.5, 54.4), "EGY": (30.0, 31.2),
    "IRN": (35.7, 51.4), "TUR": (41.0, 29.0), "GBR": (51.5, -0.1), "FRA": (48.9, 2.3), "PRT": (38.7, -9.1), "RUS": (55.8, 37.6),
    "DZA": (36.8, 3.1), "MAR": (33.6, -7.6), "NGA": (6.5, 3.4), "ZAF": (-26.2, 28.0), "BGD": (23.8, 90.4), "PAK": (24.9, 67.0),
    "VEN": (10.5, -66.9), "ECU": (-0.2, -78.5), "IRQ": (33.3, 44.4), "CHE": (46.9, 7.4), "POL": (52.2, 21.0), "SWE": (59.3, 18.1),
    "NOR": (59.9, 10.8), "AUS": (-33.9, 151.2), "PAN": (9.0, -79.5), "CRI": (9.9, -84.1), "OMN": (23.6, 58.4), "BHR": (26.2, 50.6),
    "QAT": (25.3, 51.5), "KWT": (29.4, 48.0), "ISR": (32.1, 34.8), "GRC": (38.0, 23.7), "DNK": (55.7, 12.6), "IRL": (53.3, -6.3),
    "AGO": (-8.8, 13.2), "SEN": (14.7, -17.4), "GHA": (5.6, -0.2), "CUB": (23.1, -82.4), "DOM": (18.5, -69.9), "TTO": (10.7, -61.5),
    "GTM": (14.6, -90.5), "NZL": (-41.3, 174.8), "MLT": (35.9, 14.5), "LBN": (33.9, 35.5), "JOR": (31.9, 35.9), "FIN": (60.2, 24.9),
}
C_LAT, C_LON = -14.0, -51.0  # centro aproximado do Brasil


def bearing(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


via = pd.read_csv(RM / "tab_via.csv", dtype=str).set_index("CO_VIA").NO_VIA
urfn = pd.read_csv(RM / "tab_urf.csv", dtype=str).set_index("CO_URF").NO_URF
rot = {"urfs": {}, "paises": {}, "arcos": {}, "ranking": {}, "cobertura": {}}
TOP_URF, TOP_DEST, TOP_MAP = 20, 4, 12  # ranking: 20 URFs; mapa: 12 URFs × 3 destinos
for k, ano in (("2025", 2025), ("2026", 2026)):
    u = pd.read_csv(RM / f"urf_via_pais_exp_{ano}.csv", dtype={"CO_URF": str, "CO_VIA": str, "CO_PAIS": str})
    u["v"] = u.fob
    g = u.groupby(["CO_URF", "CO_PAIS"]).v.sum().reset_index()
    tu = g.groupby("CO_URF").v.sum().sort_values(ascending=False)
    mv = u.groupby(["CO_URF", "CO_VIA"]).v.sum().reset_index().sort_values("v").drop_duplicates("CO_URF", keep="last").set_index("CO_URF").CO_VIA
    arcs, ranking = [], []
    for c in tu.index[:TOP_URF]:
        if c not in URF_POS:
            print("comex rotas: URF sem posição", c, urfn.get(c))
            continue
        nm, lon, lat = URF_POS[c]
        x, y = proj(lon, lat)
        rot["urfs"].setdefault(c, {"total": {}}).update({"nome": nm, "oficial": str(urfn.get(c, c)), "x": round(float(x), 1),
                                                          "y": round(float(y), 1), "via": str(via.get(mv.get(c), "")).capitalize()})
        if list(tu.index).index(c) >= TOP_MAP:
            continue
        for p_, val in g[g.CO_URF == c].nlargest(3, "v")[["CO_PAIS", "v"]].values:
            iso = pais.loc[p_, "CO_PAIS_ISOA3"] if p_ in pais.index else None
            if iso not in PAIS_POS:
                print("comex rotas: país sem posição", p_, iso)
                continue
            arcs.append([c, p_, int(round(val))])
    for c in tu.index[:TOP_URF]:
        if c in rot["urfs"]:
            rot["urfs"][c]["total"][k] = int(round(tu[c]))
    for (c, p_), val in g.set_index(["CO_URF", "CO_PAIS"]).v.sort_values(ascending=False).head(30).items():
        ranking.append([c, str(urfn.get(c, c)), p_, int(round(val))])
    rot["arcos"][k] = arcs
    rot["ranking"][k] = ranking
    rot["cobertura"][k] = {"urfs_no_mapa": round(float(tu[[c for c in tu.index[:TOP_URF] if c in URF_POS]].sum() / tu.sum()), 4),
                           "arcos": round(sum(a[2] for a in arcs) / float(tu.sum()), 4), "total": int(round(tu.sum()))}
# âncoras dos países na borda do mapa, na direção (rumo inicial do círculo máximo) a partir do centro do Brasil
used = sorted({a[1] for k in rot["arcos"] for a in rot["arcos"][k]})
cx, cy = proj(C_LON, C_LAT)
cx, cy = float(cx), float(cy)
land = [i for i in range(grid.size) if owner[i] >= 0]
xs = [grid.center(*grid.col_row(i))[0] for i in land]
ys = [grid.center(*grid.col_row(i))[1] for i in land]
X0, X1, Y0, Y1 = min(xs), max(xs), min(ys), max(ys)
ang = {p_: bearing(C_LAT, C_LON, *PAIS_POS[pais.loc[p_, "CO_PAIS_ISOA3"]]) for p_ in used}
order = sorted(used, key=lambda p_: ang[p_])
adj = {p_: ang[p_] for p_ in order}
for _ in range(50):  # afasta rótulos com menos de 9° entre si (só a posição do rótulo; o rumo real fica registrado)
    moved = False
    for a, b in zip(order, order[1:]):
        if adj[b] - adj[a] < 9:
            adj[a] -= 0.5
            adj[b] += 0.5
            moved = True
    if not moved:
        break
# elipse que envolve o território (folga de 3 hexes), para os rótulos ficarem perto do Brasil
RX, RY = (X1 - X0) / 2 + 3 * grid.radius, (Y1 - Y0) / 2 + 3 * grid.radius
cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
for p_ in used:
    t = math.radians(adj[p_])
    dx, dy = math.sin(t), -math.cos(t)
    s = 1 / math.sqrt((dx / RX) ** 2 + (dy / RY) ** 2)
    rot["paises"][p_] = {"x": round(cx + dx * s, 1), "y": round(cy + dy * s, 1), "rumo": round(ang[p_], 1)}
print(f"comex rotas: {len(rot['urfs'])} URFs no mapa, {len(used)} países; arcos cobrem "
      f"{rot['cobertura']['2026']['arcos']:.0%} das exportações de {P26}")

doc = {
    "version": 1, "mes_corte": MC,
    "periodos": {"2025": "2025", "2025ytd": P25Y, "2026": P26},
    "paises": {c: [r.NO_PAIS, r.CO_PAIS_ISOA3] for c, r in pais.iterrows()},
    "produtos": {}, "fatores": {"01": "Básicos", "02": "Semimanufaturados", "03": "Manufaturados", "?": "Não classificado"},
    "brasil": brasil, "rotas": rot, "mun": mun,
    "notas": {"sh4_misto": mixed, "linhas_sem_municipio": lost},
}
need = set()
for m in mun.values():
    for kk, lst in m.items():
        if kk[1:2] == "s":
            need.update(c for c, _ in lst)
for kk, per in brasil.items():
    if kk.endswith("_produtos"):
        for lst in per.values():
            need.update(c for c, _ in lst)
for c in sorted(need):
    nm = str(sh.loc[c, "NO_SH4_POR"]) if c in sh.index else f"SH {c}"
    doc["produtos"][c] = nm if len(nm) <= 90 else nm[:88].rsplit(" ", 1)[0] + "…"
used_p = {c for m in mun.values() for kk, lst in m.items() if kk[1:2] == "p" for c, _ in lst}
used_p |= {c for kk, per in brasil.items() if kk.endswith("_paises") for lst in per.values() for c, _ in lst}
used_p |= {a[1] for k in rot["arcos"] for a in rot["arcos"][k]} | {r[2] for k in rot["ranking"] for r in rot["ranking"][k]} | {CHINA}
doc["paises"] = {c: v for c, v in doc["paises"].items() if c in used_p}
json.dump(doc, open(WEB / "comex.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"comex.json: {len(mun)} municípios, {(WEB / 'comex.json').stat().st_size / 1e6:.2f} MB")

# --- gravar lentes, colunas e fonte -----------------------------------------------------------------------------------
ld = json.load(open(WEB / "lenses.json"))
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
if not any(g["id"] == "comex" for g in ld["groups"]):
    ld["groups"].append({"id": "comex", "name": "Comércio exterior", "icon": "t-trade"})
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
        r.append(cols[f["key"]].get(r[ci["geoid"]]))
json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

B = "https://balanca.economia.gov.br/balanca/bd"
NEW = [{"id": "mdic_comexstat_destinos", "title": f"Comércio exterior por município, país e produto (ComexStat), 2025 e {P26}",
        "publisher": "Ministério do Desenvolvimento, Indústria, Comércio e Serviços (MDIC), Secretaria de Comércio Exterior (SECEX)",
        "homepage": "https://comexstat.mdic.gov.br/", "license": "Dados públicos", "vintage": f"2025; {P26} (atualizado em dez/2026)",
        "description": "Bases EXP/IMP_<ano>_MUN (município do domicílio fiscal × país × SH4 × mês) e EXP_<ano> (NCM × URF × via × país), "
                       "somadas no GitHub Actions; fator agregado pela tabela NCM do MDIC. Totais conferidos com a API oficial "
                       "(api-comexstat.mdic.gov.br). O servidor balanca.economia.gov.br publica cadeia TLS incompleta; só para ele a "
                       "coleta desliga a verificação do certificado. Coleta: "
                       "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_comex.py.",
        "used_for": ["Lentes e colunas de comércio exterior (China, destinos, concentração, fator agregado, crescimento)",
                     "Painel Comércio (cesta do município, Brasil e rotas)"],
        "files": [fileinfo("mun_pais_sh4_exp_2026.csv.gz", f"{B}/comexstat-bd/mun/EXP_2026_MUN.csv"),
                  fileinfo("mun_pais_sh4_exp_2025.csv.gz", f"{B}/comexstat-bd/mun/EXP_2025_MUN.csv"),
                  fileinfo("mun_pais_sh4_imp_2026.csv.gz", f"{B}/comexstat-bd/mun/IMP_2026_MUN.csv"),
                  fileinfo("mun_pais_sh4_imp_2025.csv.gz", f"{B}/comexstat-bd/mun/IMP_2025_MUN.csv"),
                  fileinfo("urf_via_pais_exp_2026.csv", f"{B}/comexstat-bd/ncm/EXP_2026.csv"),
                  fileinfo("sh4_fator_exp_2026.csv", f"{B}/tabelas/NCM.csv"),
                  fileinfo("api_totais.json", "https://api-comexstat.mdic.gov.br/general")]}]
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes")
