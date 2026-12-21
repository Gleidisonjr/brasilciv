"""Previsão (nowcast) do PIB dos municípios para 2024, 2025 e 2026, a partir da série 2002–2023.

O IBGE publica o PIB dos Municípios com dois anos de atraso (2023 saiu em dez/2025). Este passo estima os anos que
faltam com um modelo simples e auditável:

  alvo        crescimento real (log, R$ de 2025 pelo IPCA) do PIB do município entre o ano t e t+h (h = 1, 2, 3),
              MENOS o crescimento do PIB do Brasil no mesmo período (o modelo só explica o desvio local)
  variáveis   crescimento do município no último ano e média dos últimos 3, volatilidade, PIB per capita e população
              (log), pesos de agro/indústria/serviços/setor público (último ano com setores), variação da população
              entre t e t+h (estimativas do IBGE), "shift-share": pesos setoriais × crescimento de cada setor no país
              (Contas Nacionais Trimestrais), UF, horizonte
  modelo      HistGradientBoosting (scikit-learn), comparado com Ridge e com dois modelos ingênuos
  validação   temporal (rolling origin): para cada ano-origem T de 2012 a 2020, treina só com pares (t, t+h) que
              terminam até T e prevê T+1..T+3; nada do futuro do município entra no treino. As previsões são
              encolhidas em direção a "cresce igual ao Brasil" (fator escolhido nas origens 2012–2016); as métricas
              publicadas são só das origens 2017–2020. Como no uso real, o crescimento do país (e de cada setor) no
              período previsto é tratado como conhecido: é um nowcast condicionado às Contas Nacionais.
  previsão    origem 2023, horizontes 1–3; o PIB do Brasil em 2024–2026 vem das Contas Nacionais Trimestrais
              (2026: acumulado até o 3º trimestre). As previsões municipais são reconciliadas para somar o PIB do país.

Entradas: analysis/data/pib_municipios_2002_2023.parquet (passo series), raw_ia/ (tools/coleta_ia.py no GitHub
Actions: SIDRA 1620, 1846, 6579, 1737), web/data/counties.json (população estimada de 2026).
Saídas: analysis/data/previsao_pib_2024_2026.csv, analysis/data/previsao_metricas.json, web/data/previsao.json,
colunas pib_prev_2026 e cresc_prev_2026 no counties.json, lentes pibpc_prev_2026 e cresc_prev_2026, fontes.
"""
from __future__ import annotations

import hashlib
import json
import math
import pickle
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
WEB, RI, AD = ROOT / "web" / "data", ROOT / "raw_ia", ROOT / "analysis" / "data"
PRICE_YEAR, LAST, LAST_SECTORS = 2025, 2023, 2021
TARGET_YEARS = (2024, 2025, 2026)
SEED = 7
ALPHAS = (1.0, 0.85, 0.7, 0.55, 0.4)


# --- dados nacionais (Contas Nacionais Trimestrais + IPCA) ----------------------------------------------------------
def national():
    """PIB do Brasil em R$ de 2025 (IPCA) por ano e crescimento em volume por setor, 1996–2026.
    2026: os três primeiros trimestres, comparados com os mesmos de 2025 (acumulado no ano)."""
    nom = pd.read_csv(RI / "pib_trimestral_nominal.csv")
    vol = pd.read_csv(RI / "pib_trimestral.csv")
    ip = pd.read_csv(RI / "ipca_1737.csv")
    ip["ano"] = ip.mes // 100
    for d in (nom, vol):
        d["ano"], d["q"] = d.trimestre // 100, d.trimestre % 100
        d["setor"] = d.setor.str.split(" ").str[0].map({"PIB": "pib", "Agropecuária": "agro", "Indústria": "ind", "Serviços": "serv"})
    last_y = int(nom.ano.max())
    nq = int(nom[nom.ano == last_y].q.max())   # trimestres disponíveis no último ano
    nm = int(ip[ip.ano == last_y].mes.max() % 100)

    def ytd(d, col, y, n):
        return d[(d.ano == y) & (d.q <= n)].groupby("setor")[col].sum()

    nom_y = nom[nom.ano < last_y].groupby(["ano", "setor"]).valor.sum().unstack()
    vol_y = vol[vol.ano < last_y].groupby(["ano", "setor"]).indice.mean().unstack()
    # último ano: cresce o ano anterior pelo acumulado dos trimestres disponíveis
    nom_y.loc[last_y] = nom_y.loc[last_y - 1] * ytd(nom, "valor", last_y, nq) / ytd(nom, "valor", last_y - 1, nq)
    vol_y.loc[last_y] = vol_y.loc[last_y - 1] * ytd(vol, "indice", last_y, nq) / ytd(vol, "indice", last_y - 1, nq)
    ipa = ip[ip.ano < last_y].groupby("ano").indice.mean()
    ipa.loc[last_y] = ipa.loc[last_y - 1] * ip[(ip.ano == last_y)].indice.mean() / ip[(ip.ano == last_y - 1) & (ip.mes % 100 <= nm)].indice.mean()
    real = nom_y["pib"] * 1e6 * ipa[PRICE_YEAR] / ipa
    info = {"ultimo_trimestre": f"{nq}º tri/{last_y}", "ipca_ate": f"{nm:02d}/{last_y}"}
    return real.sort_index(), np.log(vol_y).sort_index(), info


# --- painel e amostras ------------------------------------------------------------------------------------------------
def load_panel():
    p = pd.read_parquet(AD / "pib_municipios_2002_2023.parquet")
    p = p[["ano", "cod", "nome", "uf", "pib_real", "pop", "agro", "ind", "serv", "adm", "pib"]].copy()
    return p


def population_table(p):
    """População município × ano: IBGE (série do PIB) até 2023, estimativas 2024–2025 (SIDRA 6579) e 2026 (counties.json)."""
    pop = p.pivot(index="cod", columns="ano", values="pop")
    est = pd.read_csv(RI / "populacao_2024_2025.csv", dtype={"cod": str})
    for y in (2024, 2025):
        pop[y] = est[est.ano == y].set_index("cod")["pop"].reindex(pop.index)
    c = json.load(open(WEB / "counties.json"))
    ci = {k: j for j, k in enumerate(c["columns"])}
    p26 = pd.Series({r[ci["geoid"]]: r[ci["population"]] for r in c["rows"]})
    pop[2026] = p26.reindex(pop.index)
    miss = pop[2026].isna()
    pop.loc[miss, 2026] = pop.loc[miss, 2025] * (pop.loc[miss, 2025] / pop.loc[miss, 2024])  # municípios fora da malha do mapa
    return pop


FEATS = ["h", "g1", "g3", "vol5", "lpibpc", "lpop", "s_agro", "s_ind", "s_serv", "s_adm", "dpop", "shift", "uf_code"]


def build_samples(p, pop, nat_real, nat_vol, origins, horizons=(1, 2, 3), with_target=True):
    y = np.log(p.pivot(index="cod", columns="ano", values="pib_real"))
    shares = {}
    for s in ("agro", "ind", "serv", "adm"):
        shares[s] = (p.pivot(index="cod", columns="ano", values=s) / p.pivot(index="cod", columns="ano", values="pib"))
    uf = p.drop_duplicates("cod").set_index("cod")["uf"].reindex(y.index)
    uf_code = uf.astype("category").cat.codes
    lnat = np.log(nat_real)
    rows = []
    for t in origins:
        for h in horizons:
            if with_target and t + h > LAST:
                continue
            ts = min(t, LAST_SECTORS)
            d = pd.DataFrame(index=y.index)
            d["t"], d["h"] = t, h
            d["g1"] = y[t] - y[t - 1]
            d["g3"] = (y[t] - y[t - 3]) / 3
            d["vol5"] = (y.loc[:, t - 5:t].diff(axis=1)).std(axis=1)
            d["lpibpc"] = y[t] - np.log(pop[t])
            d["lpop"] = np.log(pop[t])
            for s in shares:
                d["s_" + s] = shares[s][ts]
            d["dpop"] = np.log(pop[t + h] / pop[t])
            dv = nat_vol.loc[t + h] - nat_vol.loc[t]
            d["shift"] = d.s_agro * (dv.agro - dv.pib) + d.s_ind * (dv.ind - dv.pib) + d.s_serv * (dv.serv - dv.pib)
            d["uf_code"] = uf_code
            d["gnat"] = lnat[t + h] - lnat[t]
            d["y_t"] = y[t]
            if with_target:
                d["target"] = (y[t + h] - y[t]) - d["gnat"]
            rows.append(d.reset_index())
    out = pd.concat(rows, ignore_index=True)
    return out.replace([np.inf, -np.inf], np.nan)


# --- modelos ------------------------------------------------------------------------------------------------------------
def make_models():
    from sklearn.ensemble import HistGradientBoostingRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.impute import SimpleImputer

    cat = [FEATS.index("uf_code")]
    hgb = HistGradientBoostingRegressor(loss="absolute_error", max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                        min_samples_leaf=60, l2_regularization=1.0, categorical_features=cat, random_state=SEED)
    lin_feats = [f for f in FEATS if f != "uf_code"]
    ridge = make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), Ridge(alpha=10.0))
    return {
        "gradient_boosting": (hgb, FEATS),
        "ridge": (ridge, lin_feats),
    }


def fit_predict(model, feats, train, test):
    tr = train.dropna(subset=["target"])
    tr = tr[tr.target.abs() < 1.5]   # descarta saltos extremos (royalties, usinas novas) do treino
    X = tr[feats]
    if "uf_code" not in feats:
        X = X.fillna(X.median())
    model.fit(X, tr.target.clip(-1, 1))
    Xt = test[feats]
    if "uf_code" not in feats:
        Xt = Xt.fillna(X.median())
    return model.predict(Xt)


def metrics(df, pred_col):
    """Erros no nível do PIB real: mediana do erro percentual absoluto, erro ponderado pelo PIB e viés."""
    e = np.exp(df[pred_col] - df["target"]) - 1  # erro relativo do PIB previsto
    w = np.exp(df["y_t"])
    return {"mdape": float(np.median(np.abs(e))), "wape": float(np.sum(np.abs(e) * w) / np.sum(w)),
            "vies_mediano": float(np.median(e)), "p90_ape": float(np.quantile(np.abs(e), 0.9)), "n": int(len(df))}


def backtest(samples):
    origins = list(range(2012, 2021))
    models = make_models()
    res = []
    for T in origins:
        train = samples[samples.t + samples.h <= T]
        test = samples[(samples.t == T)].dropna(subset=["target"]).copy()
        test = test[test[["g1", "g3", "lpibpc"]].notna().all(axis=1)]
        test["naive_brasil"] = 0.0                                   # cresce igual ao Brasil
        test["naive_tendencia"] = (test.g3 - (samples[samples.t == T].g3.median())) * test.h * 0.5  # metade da tendência relativa
        for name, (m, feats) in models.items():
            test[name] = fit_predict(m, feats, train, test)
        res.append(test)
    return pd.concat(res, ignore_index=True)


def main():
    p = load_panel()
    pop = population_table(p)
    nat_real, nat_vol, nat_info = national()
    # PIB do Brasil na régua da série municipal: soma dos municípios até 2023, CNT daí em diante (mesmo crescimento)
    serie_nat = p.groupby("ano").pib_real.sum()
    nat = serie_nat.copy()
    for yv in TARGET_YEARS:
        nat.loc[yv] = nat.loc[yv - 1] * nat_real.loc[yv] / nat_real.loc[yv - 1]
    origins_hist = list(range(2007, LAST))
    samples = build_samples(p, pop, nat, nat_vol, origins_hist)
    bt = backtest(samples)
    # encolhimento (shrinkage) das previsões em direção a "cresce igual ao Brasil": o fator é escolhido nas origens
    # 2012–2016 e todas as métricas publicadas vêm das origens 2017–2020, que não participaram dessa escolha
    sel, hold = bt[bt.t <= 2016], bt[bt.t >= 2017].copy()
    alpha = {}
    for n in ("ridge", "gradient_boosting"):
        alpha[n] = min(ALPHAS, key=lambda a: metrics(sel.assign(_p=sel[n] * a), "_p")["mdape"])
        hold[n] = hold[n] * alpha[n]
    names = ["naive_brasil", "naive_tendencia", "ridge", "gradient_boosting"]
    M = {n: {f"h{h}": metrics(hold[hold.h == h], n) for h in (1, 2, 3)} for n in names}
    for n in names:
        M[n]["geral"] = metrics(hold, n)
    best = min(("ridge", "gradient_boosting"), key=lambda n: M[n]["geral"]["mdape"])
    print("teste 2017–2020 (mediana do erro % do PIB / ponderado pelo PIB):",
          {n: (round(M[n]["geral"]["mdape"] * 100, 2), round(M[n]["geral"]["wape"] * 100, 2)) for n in names}, "→", best, alpha)
    bt = hold

    # intervalos de 80%: quantis 10–90% do erro (alvo − previsão) nas origens 2012–2016, por horizonte e porte;
    # a cobertura publicada é medida nas origens 2017–2020
    edges = list(np.quantile(sel.lpop.dropna(), [0.25, 0.5, 0.75]))
    porte = lambda d: np.searchsorted(edges, d.lpop.fillna(d.lpop.median()))  # noqa: E731
    sel = sel.assign(porte=porte(sel), err=sel.target - sel[best] * alpha[best])
    q = {(h, k): tuple(np.quantile(g.err, [0.1, 0.9])) for (h, k), g in sel.groupby(["h", "porte"])}
    bt = bt.assign(porte=porte(bt), err=bt.target - bt[best])
    cover = float(np.mean([q[(h, k)][0] <= e <= q[(h, k)][1] for h, k, e in zip(bt.h, bt.porte, bt.err)]))

    # previsão final: treina com tudo e prevê da origem 2023
    model, feats = make_models()[best]
    fut = build_samples(p, pop, nat, nat_vol, [LAST], with_target=False)
    fut[best] = fit_predict(model, feats, samples, fut) * alpha[best]
    fut["yhat"] = fut.y_t + fut.gnat + fut[best]
    pf = porte(fut)
    fut["lo"] = fut.yhat + [q[(h, k)][0] for h, k in zip(fut.h, pf)]
    fut["hi"] = fut.yhat + [q[(h, k)][1] for h, k in zip(fut.h, pf)]
    out = p[p.ano == LAST].set_index("cod")[["nome", "uf", "pib_real"]].rename(columns={"pib_real": "pib_real_2023"})
    for h, yv in zip((1, 2, 3), TARGET_YEARS):
        f = fut[fut.h == h].set_index("cod")
        v = np.exp(f.yhat)
        scale = nat.loc[yv] / v.sum()  # reconciliação: a soma dos municípios bate com o PIB do país
        out[f"pib_prev_{yv}"] = (v * scale).round(-3)
        out[f"pib_prev_{yv}_p10"] = (np.exp(f.lo) * scale).round(-3)
        out[f"pib_prev_{yv}_p90"] = (np.exp(f.hi) * scale).round(-3)
        out[f"pop_{yv}"] = pop[yv].round()
        M.setdefault("reconciliacao", {})[str(yv)] = round(float(scale), 4)
    out["cresc_2023_2026"] = out.pib_prev_2026 / out.pib_real_2023 - 1
    out = out.reset_index()
    AD.mkdir(exist_ok=True, parents=True)
    out.to_csv(AD / "previsao_pib_2024_2026.csv", index=False, float_format="%.4f")

    # importância por permutação (no último ano-origem do backtest), para o notebook e a nota da lente
    from sklearn.inspection import permutation_importance
    last = samples[samples.t + samples.h <= 2020]
    te = samples[(samples.t == 2020)].dropna(subset=["target"])
    m2, f2 = make_models()[best]
    fit_predict(m2, f2, last, te)
    Xte = te[f2] if "uf_code" in f2 else te[f2].fillna(te[f2].median())
    pi = permutation_importance(m2, Xte, te.target.clip(-1, 1), n_repeats=5, random_state=SEED, scoring="neg_mean_absolute_error")
    imp = sorted(zip(f2, pi.importances_mean), key=lambda x: -x[1])

    nat_tab = {str(int(yv)): round(float(nat.loc[yv]) / 1e12, 3) for yv in range(2019, 2027)}
    resumo = {
        "modelo": best, "origem": LAST, "anos": list(TARGET_YEARS), "preco": PRICE_YEAR,
        "metricas": M, "encolhimento": alpha[best], "origens_teste": [2017, 2020], "origens_escolha": [2012, 2016], "cobertura_intervalo_80": round(cover, 3),
        "importancia": [[k, round(float(v), 5)] for k, v in imp],
        "brasil_pib_real_tri": nat_tab, "brasil_fonte": nat_info,
        "crescimento_brasil_2023_2026": round(float(nat.loc[2026] / nat.loc[LAST] - 1), 4),
        "n_municipios": int(out.pib_prev_2026.notna().sum()),
        "origens_backtest": [2012, 2020],
    }
    (AD / "previsao_metricas.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1))
    web = {k: resumo[k] for k in ("modelo", "origem", "anos", "preco", "cobertura_intervalo_80", "brasil_pib_real_tri",
                                  "brasil_fonte", "crescimento_brasil_2023_2026", "n_municipios", "origens_backtest",
                                  "encolhimento", "origens_teste")}
    web["metricas"] = {n: {k: {kk: round(vv, 4) if isinstance(vv, float) else vv for kk, vv in v.items()} for k, v in M[n].items()}
                       for n in names}
    web["importancia"] = resumo["importancia"][:8]
    (WEB / "previsao.json").write_text(json.dumps(web, ensure_ascii=False, separators=(",", ":")))
    write_web(out, resumo, M[best]["h3"])
    print(f"Brasil 2023→2026: {resumo['crescimento_brasil_2023_2026']:+.1%} real; {resumo['n_municipios']} municípios; "
          f"cobertura do intervalo 80% no backtest: {cover:.0%}")


# --- web/data: colunas, lentes e fontes ---------------------------------------------------------------------------
def write_web(out, resumo, m3):
    W = pickle.load(open(ROOT / "pipeline_br" / "_cache" / "world.pkl", "rb"))
    sys.path.insert(0, str(ROOT))
    from pipeline.core.hexgrid import HexGrid
    grid = HexGrid(**W["grid"])
    owner, mun_ids = W["owner"], W["mun_ids"]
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

    def spread(values):
        a = [0.0] * grid.size
        for cod, v in values.items():
            if v is None or not math.isfinite(v):
                continue
            for cell, f in share.get(cod, ()):
                a[cell] += v * f
        return a

    o = out.set_index("cod")
    prev, base, pop26 = o.pib_prev_2026.dropna().to_dict(), o.pib_real_2023.dropna().to_dict(), o.pop_2026.dropna().to_dict()
    A, P, B = spread(prev), spread({k: pop26[k] for k in prev if k in pop26}), spread({k: base[k] for k in prev if k in base})
    pc = [round(A[i] / P[i]) if owner[i] >= 0 and P[i] > 0 and A[i] > 0 else None for i in range(grid.size)]
    gr = [round(A[i] / B[i] - 1, 4) if owner[i] >= 0 and B[i] > 0 else None for i in range(grid.size)]

    def dom(v, lo=0.02, hi=0.98):
        s = sorted(x for x in v if x is not None)
        return [s[int(lo * (len(s) - 1))], s[int(hi * (len(s) - 1))]]

    US = {l["id"]: l["ramp"] for l in json.load(open(ROOT / "pipeline_br" / "ref" / "us_lenses.json"))["lenses"]}
    err = f"{m3['mdape'] * 100:.0f}%".replace(".", ",")
    cb = f"{resumo['crescimento_brasil_2023_2026'] * 100:+.1f}%".replace(".", ",")
    note = (f"ESTIMATIVA de modelo, não dado oficial: o IBGE ainda não publicou o PIB dos Municípios de 2024–2026. "
            f"No teste com anos passados, o erro mediano a 3 anos foi de {err} do PIB do município.")
    common = {"group": "analysis", "source": "previsao_brasilciv", "note": note}
    d1 = dom(pc)
    lenses = [
        {"id": "pibpc_prev_2026", "name": "PIB per capita previsto 2026", "icon": "l-income", "emoji": "🔮",
         "unit": f"R$ de {PRICE_YEAR} por habitante", "format": "usd", "scale": "log", "higher_is": "good", "ramp": US["income"],
         "domain": [round(d1[0]), round(d1[1])],
         "description": (f"PIB previsto para 2026 (modelo {resumo['modelo'].replace('_', ' ')} treinado na série 2002–2023 do IBGE, "
                         f"reconciliado com o PIB do Brasil das Contas Nacionais Trimestrais até o {resumo['brasil_fonte']['ultimo_trimestre']}) "
                         f"dividido pela população estimada de 2026, em reais de {PRICE_YEAR} (IPCA)."), "values": pc, **common},
        {"id": "cresc_prev_2026", "name": "Crescimento previsto 2023–2026", "icon": "l-income", "emoji": "🔮",
         "unit": "variação real do PIB", "format": "pct", "scale": "linear", "higher_is": "good",
         "ramp": ["#5e1742", "#a83f5f", "#d9836b", "#f2d0a0", "#9fd38a", "#2f9e5b"],
         "domain": [round(x, 4) for x in dom(gr, 0.05, 0.95)],
         "description": (f"Variação real prevista do PIB entre 2023 (último dado do IBGE) e 2026. O Brasil como um todo: {cb} "
                         f"(Contas Nacionais Trimestrais; 2026 pelo acumulado do ano). O modelo prevê só o desvio de cada município "
                         f"em relação ao país, a partir da trajetória recente, da estrutura setorial e da população."), "values": gr, **common},
    ]
    ld = json.load(open(WEB / "lenses.json"))
    ids = {l["id"] for l in lenses}
    ld["lenses"] = [l for l in ld["lenses"] if l["id"] not in ids] + lenses
    json.dump(ld, open(WEB / "lenses.json", "w"), ensure_ascii=False, separators=(",", ":"))

    cols = {"pib_prev_2026": {k: round(v) for k, v in prev.items()},
            "cresc_prev_2026": {k: round(prev[k] / base[k] - 1, 4) for k in prev if base.get(k)}}
    fields = [{"key": "pib_prev_2026", "label": "PIB previsto 2026 (estimativa)", "format": "money", "unit": f"R$ de {PRICE_YEAR}",
               "higher_is": "good", "source": "previsao_brasilciv", "description": "Estimativa do modelo de previsão (não é dado oficial do IBGE)."},
              {"key": "cresc_prev_2026", "label": "Crescimento previsto 2023–2026", "format": "pct", "unit": "variação real",
               "higher_is": "good", "source": "previsao_brasilciv", "description": "Variação real prevista do PIB entre 2023 e 2026 (estimativa)."}]
    for f in fields:
        if f["key"] not in cdoc["columns"]:
            cdoc["columns"].append(f["key"])
            cdoc["fields"].append(f)
            for r in cdoc["rows"]:
                r.append(None)
        j = cdoc["columns"].index(f["key"])
        for r in cdoc["rows"]:
            r[j] = cols[f["key"]].get(r[ci["geoid"]])
    json.dump(cdoc, open(WEB / "counties.json", "w"), ensure_ascii=False, separators=(",", ":"))

    def fi(name, url):
        pth = RI / name
        return {"file": name, "url": url, "retrieved": "2026-12-21", "bytes": pth.stat().st_size,
                "sha256": hashlib.sha256(pth.read_bytes()).hexdigest()}
    SID = "https://apisidra.ibge.gov.br/values"
    WF = "https://github.com/Gleidisonjr/brasilciv/blob/main/tools/coleta_ia.py"
    NEW = [
        {"id": "ibge_cnt", "title": f"Contas Nacionais Trimestrais (até o {resumo['brasil_fonte']['ultimo_trimestre']})",
         "publisher": "IBGE (SIDRA, tabelas 1620 e 1846)", "homepage": "https://www.ibge.gov.br/estatisticas/economicas/contas-nacionais/9300-contas-nacionais-trimestrais.html",
         "license": "Dados públicos (IBGE)", "vintage": resumo["brasil_fonte"]["ultimo_trimestre"],
         "description": f"PIB do Brasil a preços correntes e índice de volume por setor, usados para o PIB nacional de 2024–2026 na previsão. Coleta: {WF}.",
         "used_for": ["Previsão do PIB municipal"],
         "files": [fi("pib_trimestral_nominal.csv", f"{SID}/t/1846/n1/all/v/585/p/all/c11255/90687,90691,90696,90707"),
                   fi("pib_trimestral.csv", f"{SID}/t/1620/n1/all/v/583/p/all/c11255/90687,90691,90696,90707"),
                   fi("ipca_1737.csv", f"{SID}/t/1737/n1/all/v/2266/p/all")]},
        {"id": "ibge_estimativas_pop", "title": "Estimativas de população 2024–2025", "publisher": "IBGE (SIDRA, tabela 6579)",
         "homepage": "https://www.ibge.gov.br/estatisticas/sociais/populacao/9103-estimativas-de-populacao.html",
         "license": "Dados públicos (IBGE)", "vintage": "2024–2025",
         "description": f"População estimada de cada município em 1º de julho, usada como variável da previsão. Coleta: {WF}.",
         "used_for": ["Previsão do PIB municipal"], "files": [fi("populacao_2024_2025.csv", f"{SID}/t/6579/n6/all/v/9324/p/2024,2025")]},
        {"id": "previsao_brasilciv", "title": "Previsão do PIB municipal 2024–2026 (modelo do brasilciv)", "publisher": "este projeto",
         "homepage": "https://github.com/Gleidisonjr/brasilciv/blob/main/analysis/05_previsao_pib.ipynb", "license": "MIT",
         "vintage": "origem 2023, previsão 2024–2026",
         "description": (f"Estimativa, não dado oficial. Modelo {resumo['modelo'].replace('_', ' ')} (scikit-learn) com validação temporal "
                         f"(treino até cada ano-origem, teste nas origens 2017–2020); erro mediano a 3 anos {err}. "
                         "Código: pipeline_br/previsao_br.py."),
         "used_for": ["Lentes de previsão", "Pergunte ao mapa"], "files": []},
    ]
    src = json.load(open(WEB / "sources.json"))
    src = [s for s in src if s["id"] not in {s2["id"] for s2 in NEW}] + NEW
    json.dump(src, open(WEB / "sources.json", "w"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
