"""Brasil: mercado de trabalho por município, análise DESCRITIVA (tools/coleta_trabalho2.py, via GitHub Actions).

- RAIS 2025 (MTE/PDET, microdados de vínculos): remuneração média e mediana de dezembro por sexo e por cor/raça,
  razões brutas de remuneração média (mulheres/homens, negros/brancos), as mesmas razões dentro de cada subsetor IBGE
  e de cada faixa de escolaridade (tabelas do Brasil e das UFs), participação feminina e escolaridade dos vínculos.
- PNAD Contínua trimestral (IBGE/SIDRA, tabelas 8529, 4093, 6402): taxa de informalidade por UF em 2026.
- Censo 2022 (IBGE/SIDRA): contribuição dos ocupados à previdência por município, se a coleta trouxe a tabela.

Nada aqui é modelo ou inferência: só somas, médias, medianas e razões de médias. Metodologia em
docs/metodologia/trabalho.md. Saídas: lentes no grupo "trabalho", colunas no counties.json, fonte(s) no sources.json e
as tabelas descritivas em web/data/trabalho.json (lidas pelo painel web/js/ext/trabalho/).
"""

from __future__ import annotations

import hashlib
import json
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "pipeline_br"))
from pipeline.core.hexgrid import HexGrid  # noqa: E402
from world_br import UF  # noqa: E402
import comum  # noqa: E402

RT, WEB = ROOT / "raw_trabalho2", ROOT / "web" / "data"
W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
grid = HexGrid(**W["grid"])
owner = W["owner"]
mun_ids = W["mun_ids"]
WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_trabalho2.py"
MIN_N = 30  # mínimo de vínculos com remuneração em CADA grupo para publicar uma razão ou mediana de grupo

# --- parcelas município → hex (as mesmas do econ_br) ---------------------------------------------------------------
tot = defaultdict(int)
for cell, cnt in W["cell_mun_pts"].items():
    for m, n in cnt.items():
        tot[m] += n
share = defaultdict(list)
main_mun = {}  # hex → município com mais pontos no hex (para valores que não se somam, como medianas)
for cell, cnt in W["cell_mun_pts"].items():
    best = max(cnt.items(), key=lambda kv: kv[1])[0]
    main_mun[cell] = mun_ids[best]
    for m, n in cnt.items():
        share[mun_ids[m]].append((cell, n / tot[m]))
cdoc = json.load(open(WEB / "counties.json"))
ci = {k: j for j, k in enumerate(cdoc["columns"])}
for r in cdoc["rows"]:
    if not share.get(r[ci["geoid"]]) and r[ci["cell"]] is not None:
        share[r[ci["geoid"]]] = [(r[ci["cell"]], 1.0)]
        main_mun.setdefault(r[ci["cell"]], r[ci["geoid"]])
GEOS = [r[ci["geoid"]] for r in cdoc["rows"]]
geo6 = {g[:6]: g for g in GEOS}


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


def fileinfo(name, url):
    p = RT / name
    return {"file": name, "url": url, "retrieved": "2026-12-22", "bytes": p.stat().st_size,
            "sha256": hashlib.sha256(p.read_bytes()).hexdigest()}


cols, fields, lenses, NEW = {}, [], [], []
US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}


def add_col(key, label, fmt, unit, source, desc, values, higher="neutral"):
    cols[key] = values
    fields.append({"key": key, "label": label, "format": fmt, "unit": unit, "higher_is": higher, "source": source,
                   "description": desc})


def add_lens(id_, name, emoji, icon, unit, fmt, ramp, higher, source, desc, vals, scale="linear", note=None, domain=None):
    d = domain or pct_rank([x for x in vals if x is not None and (scale != "log" or x > 0)])
    L = {"id": id_, "group": "trabalho", "name": name, "icon": icon, "emoji": emoji, "unit": unit, "format": fmt,
         "scale": scale, "higher_is": higher, "source": source, "ramp": US[ramp],
         "domain": [round(d[0], 4), round(d[1], 4)], "description": desc, "values": vals}
    if note:
        L["note"] = note
    lenses.append(L)


def r2(x, d=2):
    return None if x is None or x != x else round(float(x), d)


SIGLA = {int(k): v[0] for k, v in UF.items()}
SETOR = {1: "Extrativa mineral", 2: "Produtos minerais não metálicos", 3: "Indústria metalúrgica", 4: "Indústria mecânica",
         5: "Material elétrico e de comunicações", 6: "Material de transporte", 7: "Madeira e mobiliário",
         8: "Papel, papelão, editorial e gráfica", 9: "Borracha, fumo, couros e diversas", 10: "Química, farmacêutica e perfumaria",
         11: "Têxtil e vestuário", 12: "Calçados", 13: "Alimentos e bebidas", 14: "Serviços industriais de utilidade pública",
         15: "Construção civil", 16: "Comércio varejista", 17: "Comércio atacadista", 18: "Instituições financeiras e seguros",
         19: "Imóveis, serviços técnicos e administrativos", 20: "Transportes e comunicações",
         21: "Alojamento, alimentação, reparação e outros serviços", 22: "Serviços médicos, odontológicos e veterinários",
         23: "Ensino", 24: "Administração pública", 25: "Agropecuária, extração vegetal e pesca"}
ESC = {1: "Fundamental incompleto", 2: "Fundamental completo / médio incompleto", 3: "Médio completo / superior incompleto",
       4: "Superior completo", 5: "Mestrado ou doutorado"}
OUTJ = {"gerado": "pipeline_br/trabalho_br.py", "metodologia": "docs/metodologia/trabalho.md", "min_n": MIN_N}


def resumo(df):
    """df com colunas sexo, raca, n, n_rem, soma_rem → médias e razões do grupo (dicionário)."""
    def m(mask):
        s = df[mask]
        nr = s.n_rem.sum()
        return (s.soma_rem.sum() / nr if nr else None), int(nr), int(s.n.sum())
    out = {}
    tm, tnr, tn = m(df.n >= 0)
    hm, hnr, hn = m(df.sexo == 1)
    fm, fnr, fn = m(df.sexo == 2)
    bm, bnr, bn = m(df.raca == 1)
    nm_, nnr, nn = m(df.raca == 2)
    out.update(vinculos=tn, n_rem=tnr, media=r2(tm), media_h=r2(hm), media_m=r2(fm), media_b=r2(bm), media_n=r2(nm_),
               vinc_h=hn, vinc_m=fn, vinc_b=bn, vinc_n=nn,
               part_fem=r2(fn / (hn + fn), 4) if hn + fn else None,
               razao_mh=r2(fm / hm, 4) if hnr >= MIN_N and fnr >= MIN_N and hm else None,
               razao_nb=r2(nm_ / bm, 4) if bnr >= MIN_N and nnr >= MIN_N and bm else None)
    return out


# ============================================================ RAIS
MUNF = sorted(RT.glob("rais_mun_*.csv.gz"))
if MUNF:
    rm = pd.concat([pd.read_csv(f) for f in MUNF]).groupby(["mun", "sexo", "raca", "esc"], as_index=False).sum()
    rm["geo"] = rm.mun.astype(str).map(geo6)
    perdidos = rm[rm.geo.isna()]
    print(f"RAIS: {perdidos.n.sum():,} vínculos em {perdidos.mun.nunique()} códigos sem município no mapa: "
          f"{sorted(perdidos.mun.unique())[:10]}")
    rm = rm[rm.geo.notna()]
    tots = [json.load(open(f)) for f in sorted(RT.glob("rais_tot_*.json"))]
    ANO = tots[0]["ano"]
    ED = f"RAIS {ANO}"
    # conferência com o Sumário Executivo oficial da RAIS 2025 (MTE)
    OFIC = {"vinculos": 59_970_945, "media": 4434.38, "media_h": 4691.27, "media_m": 4128.13, "vinc_h": 32_562_771,
            "vinc_m": 27_408_174, "mediana": 2740.56, "mediana_h": 2891.21, "mediana_m": 2549.07}
    ativos_tot = sum(t["ativos"] + t.get("mun_nulo", 0) for t in tots)
    print(f"{ED}: {ativos_tot:,} vínculos ativos nos microdados ({sum(t['mun_nulo'] for t in tots):,} sem município), "
          f"{rm.n.sum():,} em municípios do mapa")

    g = rm.groupby("geo")
    agg = {}
    for geo, s in g:
        agg[geo] = resumo(s)
    for geo in GEOS:
        agg.setdefault(geo, None)

    # medianas exatas (calculadas no Actions) e histogramas para a mediana do Brasil
    med = pd.concat([pd.read_csv(f) for f in sorted(RT.glob("rais_med_*.csv.gz"))])
    medm = med[med.nivel == "mun"].copy()
    medm["geo"] = medm.geo.astype(str).map(geo6)
    MED = {gr: {r.geo: (r.mediana if r.n_rem >= (1 if gr == "total" else MIN_N) else None)
                for r in medm[medm.grupo == gr].itertuples() if isinstance(r.geo, str)} for gr in medm.grupo.unique()}
    medu = med[(med.nivel == "uf") & med.geo.isin(SIGLA)]
    MEDUF = {gr: {SIGLA[int(r.geo)]: r.mediana for r in medu[medu.grupo == gr].itertuples()} for gr in medu.grupo.unique()}
    hist = pd.concat([pd.read_csv(f) for f in sorted(RT.glob("rais_hist_*.csv.gz"))])
    EDGES = np.concatenate([np.arange(0, 30000, 10.0), np.arange(30000, 1_000_001, 1000.0)])

    def med_hist(h):
        c = h.groupby("bin").n.sum().sort_index()
        cum = c.cumsum()
        half = cum.iloc[-1] / 2
        b = int(cum.index[np.searchsorted(cum.to_numpy(), half)])
        prev = cum[cum.index < b].iloc[-1] if (cum.index < b).any() else 0
        lo = EDGES[b]; hi = EDGES[b + 1] if b + 1 < len(EDGES) else lo
        return lo + (half - prev) / c[b] * (hi - lo)  # interpolação linear dentro da faixa (R$ 10)
    MEDBR = {gr: r2(med_hist(hist[hist.grupo == gr])) for gr in hist.grupo.unique()}

    # ---- conferência
    br = resumo(rm)
    br.update(mediana=MEDBR.get("total"), mediana_h=MEDBR.get("sexo_1"), mediana_m=MEDBR.get("sexo_2"),
              mediana_b=MEDBR.get("raca_1"), mediana_n=MEDBR.get("raca_2"))
    conf = []
    for k, v in OFIC.items():
        ours = sum(sum(v.values()) for v in comum.rais_oficial_2025().values()) if k == "vinculos" else br.get(k)
        dev = None if ours is None else ours / v - 1
        conf.append({"indicador": k, "oficial": v, "calculado": ours, "desvio": r2(dev, 5)})
        print(f"  conferência {k}: oficial {v:,.2f} | calculado {ours if ours is None else f'{ours:,.2f}'} | "
              f"{'' if dev is None else f'{dev:+.2%}'}")
    OUTJ["conferencia"] = {"fonte": "MTE, Sumário Executivo RAIS 2025",
                           "url": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais/rais-2025/SumrioExecutivo_RAIS20251.pdf",
                           "itens": conf}

    # ---- colunas por município
    def col(k):
        return {geo: (a[k] if a else None) for geo, a in agg.items()}
    pos = {geo: (a["n_rem"] if a else 0) for geo, a in agg.items()}
    add_col("rais_rem_media_2025", f"Remuneração média de dezembro ({ED})", "money", "R$", "rais_2025_micro",
            f"Média da remuneração nominal de dezembro dos vínculos ativos em 31/12 com remuneração > 0 ({ED}).", col("media"))
    add_col("rais_rem_mediana_2025", f"Remuneração mediana de dezembro ({ED})", "money", "R$", "rais_2025_micro",
            f"Mediana da remuneração nominal de dezembro dos vínculos ativos em 31/12 com remuneração > 0 ({ED}).",
            MED.get("total", {}))
    for k, gr, lab in (("h", "sexo_1", "homens"), ("m", "sexo_2", "mulheres"), ("b", "raca_1", "pessoas brancas"),
                       ("n", "raca_2", "pessoas negras")):
        vals = {geo: (a[f"media_{k}"] if a and a[f"vinc_{k}"] and (a.get(f"vinc_{k}") or 0) >= MIN_N else None)
                for geo, a in agg.items()}
        add_col(f"rais_rem_media_{k}_2025", f"Remuneração média, {lab} ({ED})", "money", "R$", "rais_2025_micro",
                f"Média da remuneração de dezembro dos vínculos de {lab} ({ED}); vazia com menos de {MIN_N} vínculos no grupo.",
                vals)
        add_col(f"rais_rem_mediana_{k}_2025", f"Remuneração mediana, {lab} ({ED})", "money", "R$", "rais_2025_micro",
                f"Mediana da remuneração de dezembro dos vínculos de {lab} ({ED}); vazia com menos de {MIN_N} vínculos no grupo.",
                MED.get(gr, {}))
    add_col("rais_razao_mulheres_homens", f"Razão de remuneração média mulheres/homens ({ED})", "float", "razão",
            "rais_2025_micro", "Remuneração média das mulheres ÷ a dos homens (diferença bruta: não controla setor, "
            f"escolaridade, horas nem ocupação). Vazia com menos de {MIN_N} vínculos com remuneração em algum dos grupos.",
            col("razao_mh"))
    add_col("rais_razao_negros_brancos", f"Razão de remuneração média negros/brancos ({ED})", "float", "razão",
            "rais_2025_micro", "Remuneração média de pretos e pardos ÷ a de brancos (diferença bruta). Vazia com menos de "
            f"{MIN_N} vínculos com remuneração em algum dos grupos.", col("razao_nb"))
    add_col("rais_part_feminina", f"Participação feminina no emprego formal ({ED})", "pct", None, "rais_2025_micro",
            f"Vínculos ativos de mulheres em 31/12 ÷ vínculos ativos com sexo informado ({ED}).", col("part_fem"))
    # escolaridade dos vínculos
    esc = rm.groupby(["geo", "esc"]).n.sum().unstack(fill_value=0)
    esc_tot = esc[[c for c in esc.columns if c > 0]].sum(axis=1)
    sup = (esc.get(4, 0) + esc.get(5, 0))
    medio = esc.get(3, 0) + sup
    fund_inc = esc.get(1, 0)
    add_col("rais_pct_superior", f"Vínculos com ensino superior completo ({ED})", "pct", None, "rais_2025_micro",
            f"Vínculos ativos com superior completo, mestrado ou doutorado ÷ vínculos com escolaridade informada ({ED}).",
            {g: r2(sup[g] / esc_tot[g], 4) for g in esc.index if esc_tot[g] > 0})
    add_col("rais_pct_medio_mais", f"Vínculos com ao menos o ensino médio ({ED})", "pct", None, "rais_2025_micro",
            f"Vínculos ativos com médio completo ou mais ÷ vínculos com escolaridade informada ({ED}).",
            {g: r2(medio[g] / esc_tot[g], 4) for g in esc.index if esc_tot[g] > 0})
    add_col("rais_pct_fund_incompleto", f"Vínculos sem fundamental completo ({ED})", "pct", None, "rais_2025_micro",
            f"Vínculos ativos com fundamental incompleto (inclui analfabetos) ÷ vínculos com escolaridade informada ({ED}).",
            {g: r2(fund_inc[g] / esc_tot[g], 4) for g in esc.index if esc_tot[g] > 0})

    # ---- lentes (somas espalhadas nos hexes: a média de um hex é Σ remuneração ÷ Σ vínculos dos municípios do hex)
    def soma(mask_fn, campo):
        s = rm[mask_fn(rm)].groupby("geo")[campo].sum()
        return s.to_dict()
    S_all, N_all = soma(lambda d: d.n >= 0, "soma_rem"), soma(lambda d: d.n >= 0, "n_rem")
    add_lens("rais_rem_media_2025", f"Remuneração média formal ({ANO})", "💵", "i-finance", "R$ por mês", "float", "income",
             "good", "rais_2025_micro",
             f"Média da remuneração de dezembro dos empregos formais ({ED}), onde fica o estabelecimento. Dado oficial "
             "(microdados da RAIS) agregado pelo projeto.", ratio_lens(S_all, N_all, digits=0), scale="log",
             note="Valores nominais de dezembro, sem 13º. Média puxada para cima por salários altos: veja também a mediana.")
    medv = MED.get("total", {})
    add_lens("rais_rem_mediana_2025", f"Remuneração mediana formal ({ANO})", "💵", "i-finance", "R$ por mês", "float",
             "income", "good", "rais_2025_micro",
             f"Mediana da remuneração de dezembro dos empregos formais ({ED}): metade dos vínculos ganha menos que isso.",
             [r2(medv.get(main_mun.get(i)), 0) if owner[i] >= 0 and i in main_mun else None for i in range(grid.size)],
             scale="log", note="Mediana não se soma: cada hex mostra a do município que ocupa a maior parte dele.")

    def razao_hex(ga, gb):
        Sa, Na = soma(ga, "soma_rem"), soma(ga, "n_rem")
        Sb, Nb = soma(gb, "soma_rem"), soma(gb, "n_rem")
        sa, na_, sb, nb = spread(Sa), spread(Na), spread(Sb), spread(Nb)
        return [round((sa[i] / na_[i]) / (sb[i] / nb[i]), 3)
                if owner[i] >= 0 and na_[i] >= MIN_N and nb[i] >= MIN_N and sb[i] > 0 else None for i in range(grid.size)]
    add_lens("rais_razao_mulheres_homens", f"Salário mulheres ÷ homens ({ANO})", "⚖️", "i-professional", "razão das médias",
             "float", "poverty", "neutral", "rais_2025_micro",
             f"Remuneração média de dezembro das mulheres ÷ a dos homens nos empregos formais ({ED}). 1,00 = igualdade; "
             "0,80 = mulheres ganham em média 20% menos. Diferença BRUTA: mistura diferenças de setor, escolaridade, "
             "jornada e ocupação.", razao_hex(lambda d: d.sexo == 2, lambda d: d.sexo == 1), domain=[0.65, 1.15],
             note=f"Cálculo do projeto a partir dos microdados; hexes com menos de {MIN_N} vínculos em algum grupo ficam vazios.")
    add_lens("rais_razao_negros_brancos", f"Salário negros ÷ brancos ({ANO})", "⚖️", "i-professional", "razão das médias",
             "float", "poverty", "neutral", "rais_2025_micro",
             f"Remuneração média de dezembro de pretos e pardos ÷ a de brancos nos empregos formais ({ED}). Diferença "
             "BRUTA, sem controles. Vínculos sem raça/cor informada ficam fora.",
             razao_hex(lambda d: d.raca == 2, lambda d: d.raca == 1), domain=[0.6, 1.15],
             note=f"Cálculo do projeto; hexes com menos de {MIN_N} vínculos em algum grupo ficam vazios.")
    add_lens("rais_part_feminina", f"Mulheres no emprego formal ({ANO})", "👩", "i-management", "dos vínculos", "pct",
             "bachelors", "neutral", "rais_2025_micro",
             f"Parcela dos vínculos formais ativos em 31/12 ocupados por mulheres ({ED}).",
             ratio_lens(soma(lambda d: d.sexo == 2, "n"), soma(lambda d: d.sexo > 0, "n"), digits=3), domain=[0.3, 0.6])
    add_lens("rais_pct_superior", f"Empregos formais com nível superior ({ANO})", "🎓", "i-education", "dos vínculos", "pct",
             "bachelors", "good", "rais_2025_micro",
             f"Parcela dos vínculos formais (com escolaridade informada) cujo titular tem superior completo ou pós ({ED}).",
             ratio_lens(soma(lambda d: d.esc >= 4, "n"), soma(lambda d: d.esc > 0, "n"), digits=3))

    # ---- tabelas descritivas Brasil e UF (setor e escolaridade)
    st = pd.concat([pd.read_csv(f) for f in sorted(RT.glob("rais_set_*.csv.gz"))]).groupby(
        ["uf", "sexo", "raca", "setor", "esc"], as_index=False).sum()
    st = st[st.uf.isin(SIGLA)]

    def tabela(dim, nomes):
        linhas = []
        for k, nome in nomes.items():
            s = st[st[dim] == k]
            row = {"id": int(k), "nome": nome, "brasil": resumo(s), "uf": {}}
            for u, su in s.groupby("uf"):
                row["uf"][SIGLA[int(u)]] = resumo(su)
            linhas.append(row)
        return linhas
    OUTJ["rais"] = {
        "edicao": ED, "ano": ANO,
        "brasil": br,
        "uf": {SIGLA[int(u)]: {**resumo(s), "mediana": r2(MEDUF.get("total", {}).get(SIGLA[int(u)])),
                               "mediana_h": r2(MEDUF.get("sexo_1", {}).get(SIGLA[int(u)])),
                               "mediana_m": r2(MEDUF.get("sexo_2", {}).get(SIGLA[int(u)])),
                               "mediana_b": r2(MEDUF.get("raca_1", {}).get(SIGLA[int(u)])),
                               "mediana_n": r2(MEDUF.get("raca_2", {}).get(SIGLA[int(u)]))}
               for u, s in st.groupby("uf")},
        "setor": tabela("setor", SETOR),
        "escolaridade": tabela("esc", ESC),
    }
    # Totais de vínculos: o oficial do MTE (sem abandonados), igual à barra do topo e ao painel Regional. Os recortes por
    # sexo, cor/raça, setor IBGE e escolaridade só existem na base com abandonados (raw_trabalho2/ já veio somado) e não
    # dá para refazê-los: ficam nessa base, com o rótulo em "base". Médias e medianas não mudam (batem com o oficial).
    of25 = comum.rais_oficial_2025()
    ofg = {geo: sum(of25[geo[:6]].values()) for geo in GEOS if geo[:6] in of25}
    ofuf = defaultdict(int)
    for geo, n in ofg.items():
        ofuf[SIGLA[int(geo[:2])]] += n
    for alvo, n in [(OUTJ["rais"]["brasil"], sum(ofg.values())), *((OUTJ["rais"]["uf"][u], n) for u, n in ofuf.items())]:
        alvo["vinculos_base"], alvo["vinculos"] = alvo["vinculos"], n
    OUTJ["rais"]["base"] = {
        "vinculos_oficial": sum(ofg.values()), "vinculos_base": br["vinculos_base"],
        "abandonados": br["vinculos_base"] - sum(ofg.values()),
        "texto": "O total de vínculos é o oficial do MTE, que não conta os vínculos marcados como abandonados. As divisões por "
                 "sexo, cor ou raça, setor e escolaridade usam os microdados completos, que incluem esses vínculos (1,2% a mais): "
                 "por isso a soma delas passa do total. Médias e medianas batem com as oficiais."}
    ign = st[st.setor == 0].n.sum()
    print(f"  setor ignorado: {ign:,} vínculos; brasil média {br['media']}, razão M/H {br['razao_mh']}, N/B {br['razao_nb']}, "
          f"part. fem. {br['part_fem']}")
    print(f"  {sum(1 for a in agg.values() if a)} municípios com vínculos; razão M/H publicada em "
          f"{sum(1 for a in agg.values() if a and a['razao_mh'] is not None)}, N/B em "
          f"{sum(1 for a in agg.values() if a and a['razao_nb'] is not None)}")
    reps = [json.load(open(f)) for f in sorted(RT.glob("coleta_rais_*.json"))]
    NEW.append({"id": "rais_2025_micro", "title": f"{ED}: microdados de vínculos (remuneração, sexo, cor/raça, escolaridade)",
                "publisher": "Ministério do Trabalho e Emprego (PDET)",
                "homepage": "https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/estatisticas-trabalho/rais",
                "license": "Dados públicos", "vintage": ED,
                "description": "Microdados RAIS_VINC_PUB_* (ftp.mtps.gov.br/pdet/microdados/RAIS) lidos no GitHub Actions e "
                               "reduzidos a contagens, somas e medianas por município × sexo × cor/raça × escolaridade e "
                               "UF × subsetor IBGE. Remuneração nominal de dezembro dos vínculos ativos em 31/12.",
                "used_for": ["Lentes de remuneração média e mediana, razões mulheres/homens e negros/brancos, participação "
                             "feminina e escolaridade", "Painel Trabalho (tabelas por setor e escolaridade)"],
                "files": [fileinfo(f.name, (reps[0].get("url") if reps else "ftp://ftp.mtps.gov.br/pdet/microdados/RAIS"))
                          for f in MUNF]})
else:
    print("RAIS: raw_trabalho2/rais_mun_*.csv.gz ausente, pulando")


# ============================================================ PNAD Contínua: informalidade por UF
def sidra_df(t, nivel):
    p = RT / f"sidra_{t}_{nivel}.csv.gz"
    return pd.read_csv(p) if p.exists() else None


p8529 = sidra_df(8529, "n3")
if p8529 is not None:
    def taxa(df, extra=None):
        df = df[df["Variável"].str.startswith("Taxa de informalidade")].copy()
        df["Valor"] = pd.to_numeric(df["Valor"], errors="coerce")
        return df
    trims = list(dict.fromkeys(p8529["Trimestre"]))
    t26 = [t for t in trims if t.endswith("2026")]
    last = trims[-1]
    x = taxa(p8529)
    pn = {"trimestres": trims, "ultimo": last, "trimestres_2026": t26, "uf": {}, "brasil": None}
    for (cod, nome), s in x.groupby(["Unidade da Federação (Código)", "Unidade da Federação"]):
        serie = dict(zip(s["Trimestre"], s["Valor"]))
        pn["uf"][SIGLA[int(cod)]] = {"serie": [serie.get(t) for t in trims], "ultimo": serie.get(last),
                                     "media_2026": r2(np.mean([serie[t] for t in t26 if serie.get(t) is not None]), 1) if t26 else None}
    b = sidra_df(8529, "n1")
    if b is not None:
        bb = taxa(b)
        serie = dict(zip(bb["Trimestre"], bb["Valor"]))
        pn["brasil"] = {"serie": [serie.get(t) for t in trims], "ultimo": serie.get(last),
                        "media_2026": r2(np.mean([serie[t] for t in t26 if serie.get(t) is not None]), 1)}
    for t, dim, cats in ((4093, "Sexo", ("Homens", "Mulheres")), (6402, "Cor ou raça", ("Branca", "Preta", "Parda"))):
        for niv in ("n3", "n1"):
            d = sidra_df(t, niv)
            if d is None:
                continue
            d = taxa(d)
            d = d[d["Trimestre"] == last]
            for _, r in d.iterrows():
                if r[dim] not in cats:
                    continue
                alvo = pn["brasil"] if niv == "n1" else pn["uf"].get(SIGLA[int(r["Unidade da Federação (Código)"])])
                if alvo is not None:
                    alvo.setdefault("por_" + ("sexo" if t == 4093 else "raca"), {})[r[dim]] = r["Valor"]
    OUTJ["pnad"] = pn
    ufv = {s: v["ultimo"] for s, v in pn["uf"].items()}
    sig_of = {i: SIGLA[int(f)] for i, f in enumerate(W["states"])}
    add_lens("pnad_informalidade_uf", f"Informalidade por estado ({last})", "🧾", "i-other", "% dos ocupados", "float",
             "poverty", "bad", "ibge_pnadc_informalidade",
             f"Taxa de informalidade das pessoas ocupadas (PNAD Contínua, {last}, IBGE): sem carteira, sem CNPJ ou "
             "trabalhador familiar auxiliar. Dado oficial por UF: todos os hexes do estado têm o mesmo valor.",
             [ufv.get(sig_of.get(owner[i])) if owner[i] >= 0 else None for i in range(grid.size)], domain=[25, 65],
             note="A PNAD é uma pesquisa amostral: não tem valor por município. Coeficientes de variação na tabela 8529 do SIDRA.")
    print(f"PNAD: {len(pn['uf'])} UFs, último {last}, Brasil {pn['brasil'] and pn['brasil']['ultimo']}")
    NEW.append({"id": "ibge_pnadc_informalidade", "title": f"PNAD Contínua trimestral: taxa de informalidade ({last})",
                "publisher": "IBGE (SIDRA)", "homepage": "https://sidra.ibge.gov.br/tabela/8529", "license": "Dados públicos",
                "vintage": last,
                "description": "Tabelas SIDRA 8529 (taxa de informalidade), 4093 (por sexo) e 6402 (por cor ou raça), por UF e "
                               "Brasil, últimos 8 trimestres.",
                "used_for": ["Lente de informalidade por UF", "Painel Trabalho"],
                "files": [fileinfo(p.name, "https://apisidra.ibge.gov.br/values/t/" + p.name.split("_")[1])
                          for p in sorted(RT.glob("sidra_*.csv.gz")) if p.name.split("_")[1] in ("8529", "4093", "6402")]})

# ============================================================ Censo 2022: ocupados que não contribuem para a previdência
CP = RT / "censo_10264_n6.csv.gz"
if CP.exists():
    CC = "Condição de contribuição para instituto de previdência oficial no trabalho principal"
    cz = pd.read_csv(CP, dtype=str)
    cz = cz[cz["Variável"] == "Pessoas de 14 anos ou mais de idade ocupadas na semana de referência"]
    cz["v"] = pd.to_numeric(cz["Valor"], errors="coerce")
    pv = cz.pivot_table(index=["Município (Código)", "Sexo"], columns=CC, values="v", aggfunc="sum")
    cens = {}
    for (cod, sexo), r in pv.iterrows():
        if cod in GEOS and r.get("Total", 0) > 0:
            cens.setdefault(sexo, {})[cod] = (r.get("Não contribuintes", 0) or 0, r["Total"])
    tot_occ = {g: v[1] for g, v in cens["Total"].items()}
    nc = {g: v[0] for g, v in cens["Total"].items()}
    add_col("censo_nao_contrib_prev", "Ocupados que não contribuem para a previdência (Censo 2022)", "pct", None,
            "ibge_censo2022_previdencia", "Pessoas de 14 anos ou mais ocupadas que não contribuíam para instituto de "
            "previdência oficial no trabalho principal ÷ total de ocupados (Censo 2022, tabela SIDRA 10264).",
            {g: r2(nc[g] / tot_occ[g], 4) for g in nc}, higher="bad")
    for sx, k in (("Homens", "h"), ("Mulheres", "m")):
        d = cens.get(sx, {})
        add_col(f"censo_nao_contrib_prev_{k}", f"Ocupados que não contribuem para a previdência, {sx.lower()} (Censo 2022)",
                "pct", None, "ibge_censo2022_previdencia", f"Mesma razão, só {sx.lower()} (Censo 2022, tabela SIDRA 10264).",
                {g: r2(v[0] / v[1], 4) for g, v in d.items() if v[1] > 0}, higher="bad")
    add_lens("censo_nao_contrib_prev", "Ocupados sem previdência (Censo 2022)", "🧾", "i-other", "dos ocupados", "pct",
             "poverty", "bad", "ibge_censo2022_previdencia",
             "Parcela das pessoas ocupadas (14 anos ou mais) que não contribuíam para a previdência oficial no trabalho "
             "principal, Censo 2022 (IBGE). É uma medida de proteção previdenciária, próxima mas não igual à taxa de "
             "informalidade da PNAD.", ratio_lens(nc, tot_occ, digits=3), domain=[0.15, 0.85],
             note="Dado oficial do Censo 2022 (resultados da amostra), anterior à RAIS 2025 e à PNAD 2026.")
    bz = pd.read_csv(RT / "censo_10264_n1.csv.gz", dtype=str)
    bz = bz[(bz["Variável"] == "Pessoas de 14 anos ou mais de idade ocupadas na semana de referência") & (bz["Sexo"] == "Total")]
    bv = dict(zip(bz[CC], pd.to_numeric(bz["Valor"])))
    soma_occ, soma_nc = sum(tot_occ.values()), sum(nc.values())
    OUTJ["censo"] = {"tabela": 10264, "brasil": {"ocupados": int(bv["Total"]), "nao_contribuintes": int(bv["Não contribuintes"]),
                                                 "pct": r2(bv["Não contribuintes"] / bv["Total"], 4)},
                     "soma_municipios": {"ocupados": int(soma_occ), "nao_contribuintes": int(soma_nc)}, "uf": {}}
    for g in nc:
        u = OUTJ["censo"]["uf"].setdefault(SIGLA[int(g[:2])], [0, 0])
        u[0] += nc[g]; u[1] += tot_occ[g]
    OUTJ["censo"]["uf"] = {k: {"ocupados": int(b), "nao_contribuintes": int(a), "pct": r2(a / b, 4)}
                           for k, (a, b) in OUTJ["censo"]["uf"].items()}
    print(f"Censo 2022: {len(nc)} municípios; ocupados {soma_occ:,.0f} (Brasil oficial {bv['Total']:,.0f}), "
          f"não contribuintes {soma_nc / soma_occ:.2%} (oficial {bv['Não contribuintes'] / bv['Total']:.2%})")
    NEW.append({"id": "ibge_censo2022_previdencia", "title": "Censo 2022: ocupados por contribuição à previdência",
                "publisher": "IBGE (SIDRA)", "homepage": "https://sidra.ibge.gov.br/tabela/10264", "license": "Dados públicos",
                "vintage": "Censo 2022 (resultados da amostra, trabalho e rendimento, 2025)",
                "description": "Tabela SIDRA 10264: pessoas de 14 anos ou mais ocupadas por sexo, cor ou raça, contribuição "
                               "para instituto de previdência oficial e grandes grupos de ocupação, por município.",
                "used_for": ["Lente e colunas de ocupados sem contribuição previdenciária"],
                "files": [fileinfo(CP.name, "https://apisidra.ibge.gov.br/values/t/10264")]})

# ============================================================ gravar
ld = json.load(open(WEB / "lenses.json"))
if not any(g["id"] == "trabalho" for g in ld["groups"]):
    ld["groups"].append({"id": "trabalho", "name": "Mercado de trabalho", "icon": "g-prosperity"})
ids = {l["id"] for l in lenses}
ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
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

for s in NEW:
    s["description"] += f" Coleta: {WF}."
src = json.load(open(WEB / "sources.json"))
src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))
json.dump(OUTJ, open(WEB / "trabalho.json", "w"), ensure_ascii=False, separators=(",", ":"))
print(f"{len(lenses)} lentes novas, {len(fields)} colunas de municípios, {len(NEW)} fontes; web/data/trabalho.json")
