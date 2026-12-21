"""Funções das análises do brasilciv (usadas pelos notebooks e por pipeline_br/analysis_br.py).

Dados: PIB dos Municípios 2002–2023 (IBGE) deflacionado a reais médios de 2025 pelo IPCA (SIDRA 1737),
IDHM 2010 (Atlas do Desenvolvimento Humano), área e cobertura da terra de web/data/counties.json.
"""
from __future__ import annotations

import csv
import json
import math
from functools import lru_cache
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "analysis" / "data"
FIG = ROOT / "analysis" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
FIRST, LAST, PRICE_YEAR = 2002, 2023, 2025
LAST_SECTORS = 2021  # para 2022 e 2023 o IBGE divulgou só o PIB e o PIB per capita (nota técnica 02/2024 do SCN)


@lru_cache(None)
def panel() -> pd.DataFrame:
    """Painel município × ano (2002–2023). Colunas *_real em R$ de 2025."""
    return pd.read_parquet(DATA / "pib_municipios_2002_2023.parquet")


@lru_cache(None)
def counties() -> pd.DataFrame:
    d = json.load(open(ROOT / "web" / "data" / "counties.json"))
    return pd.DataFrame(d["rows"], columns=d["columns"]).set_index("geoid")


@lru_cache(None)
def idhm() -> pd.Series:
    out = {}
    for r in csv.DictReader(open(ROOT / "raw" / "ipea_idh.csv", encoding="utf-8-sig")):
        try:
            out[r["Código"]] = float(r["idh"])
        except (TypeError, ValueError):
            pass
    return pd.Series(out, name="idhm")


@lru_cache(None)
def seats() -> pd.DataFrame:
    rows = list(csv.DictReader(open(ROOT / "raw" / "mun.csv", encoding="utf-8")))
    return pd.DataFrame({"lon": [float(r["longitude"]) for r in rows], "lat": [float(r["latitude"]) for r in rows]},
                        index=[r["codigo_ibge"] for r in rows])


def features(year: int = LAST) -> pd.DataFrame:
    """Variáveis por município para agrupamento e análise espacial (ano `year`)."""
    p = panel()
    y = p[p.ano == year].set_index("cod")
    ys = p[p.ano == min(year, LAST_SECTORS)].set_index("cod").reindex(y.index)
    vab = ys[["agro", "ind", "serv", "adm"]].sum(axis=1)
    c = counties()
    f = pd.DataFrame({
        "nome": y["nome"], "uf": y["uf"], "pop": y["pop"],
        "pibpc": y["pibpc_real"],
        "agro": ys["agro"] / vab, "ind": ys["ind"] / vab, "serv": ys["serv"] / vab, "adm": ys["adm"] / vab,
    })
    f = f.join(idhm()).join(c[["land_km2", "forest", "crop", "pasture", "developed"]].apply(pd.to_numeric, errors="coerce"))
    f["dens"] = f["pop"] / f["land_km2"].where(f["land_km2"] > 0)
    return f


# --- agrupamento --------------------------------------------------------------------------------------------------
CLUSTER_VARS = ["log_pibpc", "agro", "ind", "serv", "adm", "idhm", "log_dens", "forest", "farm", "developed"]


def cluster_matrix(f: pd.DataFrame) -> tuple[pd.DataFrame, np.ndarray]:
    X = pd.DataFrame({
        "log_pibpc": np.log(f["pibpc"]), "agro": f["agro"], "ind": f["ind"], "serv": f["serv"], "adm": f["adm"],
        "idhm": f["idhm"], "log_dens": np.log(f["dens"].clip(lower=0.1)), "forest": f["forest"],
        "farm": f["crop"].fillna(0) + f["pasture"].fillna(0), "developed": f["developed"],
    }, index=f.index).dropna()
    Z = (X - X.mean()) / X.std()
    return X, Z.to_numpy()


def choose_k(Z: np.ndarray, ks=range(2, 11), seed=0):
    from sklearn.cluster import KMeans
    from sklearn.metrics import silhouette_score
    rng = np.random.default_rng(seed)
    sample = rng.choice(len(Z), size=min(3000, len(Z)), replace=False)
    out = []
    for k in ks:
        km = KMeans(k, n_init=20, random_state=seed).fit(Z)
        out.append({"k": k, "inertia": km.inertia_, "silhouette": silhouette_score(Z[sample], km.labels_[sample])})
    return pd.DataFrame(out)


def name_clusters(X: pd.DataFrame, labels: np.ndarray) -> dict[int, str]:
    """Dá a cada grupo um nome em português a partir do perfil médio (z-scores do centróide)."""
    Z = (X - X.mean()) / X.std()
    prof = Z.groupby(labels).mean()
    names = {}
    for g, r in prof.iterrows():
        if r["log_dens"] > 1.2 and r["developed"] > 1.0:
            n = "Metrópoles e grandes centros urbanos"
        elif r["ind"] > 1.0:
            n = "Polos industriais e extrativos"
        elif r["agro"] > 0.8 and r["log_pibpc"] > 0.3:
            n = "Agronegócio rico"
        elif r["forest"] > 1.0:
            n = "Municípios da floresta"
        elif r["adm"] > 0.7 and r["idhm"] < -0.4:
            n = "Pobres e dependentes do setor público"
        elif r["serv"] > 0.5 and r["idhm"] > 0.4:
            n = "Cidades médias de serviços"
        elif r["agro"] > 0.4:
            n = "Interior agropecuário"
        else:
            n = "Interior de economia mista"
        names[g] = n
    # nomes repetidos ganham um qualificador pelo IDHM
    seen = {}
    for g in sorted(names, key=lambda g: -prof.loc[g, "idhm"]):
        n = names[g]
        if n in seen:
            names[g] = n + (" (menor IDHM)" if prof.loc[g, "idhm"] < prof.loc[seen[n], "idhm"] else " (maior IDHM)")
        else:
            seen[n] = g
    return names


def run_clusters(k: int | None = None, seed: int = 0):
    from sklearn.cluster import KMeans
    f = features()
    X, Z = cluster_matrix(f)
    scores = choose_k(Z, seed=seed)
    if k is None:
        cand = scores[scores.k.between(4, 8)]
        k = int(cand.sort_values("silhouette", ascending=False).iloc[0]["k"])
    km = KMeans(k, n_init=50, random_state=seed).fit(Z)
    names = name_clusters(X, km.labels_)
    lab = pd.Series([names[l] for l in km.labels_], index=X.index, name="tipo")
    prof = X.assign(tipo=lab.values).groupby("tipo").agg(["mean"]).droplevel(1, axis=1)
    prof["municipios"] = lab.value_counts()
    prof["pop"] = f.loc[X.index, "pop"].groupby(lab).sum()
    prof["pibpc_mediano"] = np.exp(X["log_pibpc"]).groupby(lab).median()
    return lab, prof, scores, k


# --- análise espacial -----------------------------------------------------------------------------------------------
def knn_weights(index, k: int = 8):
    """Matriz de vizinhança: os k vizinhos mais próximos pela sede (projeção Albers do IBGE), padronizada por linha."""
    import sys
    sys.path.insert(0, str(ROOT / "pipeline_br"))
    from world_br import Albers
    from libpysal.weights import KNN
    s = seats().reindex(index)
    x, y = Albers().fwd(s["lon"].to_numpy(), s["lat"].to_numpy())
    w = KNN.from_array(np.column_stack([x, y]), k=k, ids=list(index))
    w.transform = "r"
    return w


LISA_NAMES = {1: "Polo rico (alto-alto)", 2: "Rico cercado de pobres (alto-baixo)", 3: "Bolsão de pobreza (baixo-baixo)",
              4: "Pobre cercado de ricos (baixo-alto)", 0: "Não significativo"}


def lisa(values: pd.Series, k: int = 8, perms: int = 999, alpha: float = 0.05, seed: int = 0):
    """Moran global e LISA (Moran local) de `values` (log se positivo e assimétrico)."""
    from esda.moran import Moran, Moran_Local
    v = values.dropna()
    w = knn_weights(v.index, k)
    y = v.to_numpy()
    mg = Moran(y, w, permutations=perms, seed=seed) if "seed" in Moran.__init__.__code__.co_varnames else Moran(y, w, permutations=perms)
    np.random.seed(seed)
    ml = Moran_Local(y, w, permutations=perms, seed=seed)
    quad = np.where(ml.p_sim < alpha, ml.q, 0)
    lab = pd.Series([LISA_NAMES[q] for q in quad], index=v.index, name="lisa")
    return mg, ml, lab


# --- convergência ---------------------------------------------------------------------------------------------------
def convergence(start: int = FIRST, end: int = LAST):
    import statsmodels.api as sm
    p = panel()
    a = p[p.ano == start].set_index("cod")["pibpc_real"]
    b = p[p.ano == end].set_index("cod")["pibpc_real"]
    d = pd.DataFrame({"y0": a, "y1": b}).dropna()
    d = d[(d.y0 > 0) & (d.y1 > 0)]
    T = end - start
    d["g"] = (np.log(d.y1) - np.log(d.y0)) / T
    d["ly0"] = np.log(d.y0)
    m = sm.OLS(d["g"], sm.add_constant(d["ly0"])).fit(cov_type="HC1")
    beta = m.params["ly0"]
    lam = -math.log(1 + beta * T) / T
    # condicional: efeitos fixos de UF
    d["uf"] = p[p.ano == end].set_index("cod")["uf"].reindex(d.index)
    mc = sm.OLS(d["g"], sm.add_constant(pd.concat([d[["ly0"]], pd.get_dummies(d["uf"], drop_first=True, dtype=float)], axis=1))).fit(cov_type="HC1")
    sig = p[p.pibpc_real > 0].assign(l=lambda x: np.log(x.pibpc_real)).groupby("ano")["l"].std()
    return {"data": d, "model": m, "beta": beta, "lambda": lam, "half_life": math.log(2) / lam if lam > 0 else float("inf"),
            "model_uf": mc, "beta_uf": mc.params["ly0"], "sigma": sig, "T": T}
