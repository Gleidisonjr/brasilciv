"""Gera e executa os notebooks da pasta analysis/ (python analysis/make_notebooks.py)."""
from pathlib import Path
import subprocess
import nbformat as nbf

HERE = Path(__file__).resolve().parent
SETUP = """import sys, warnings; warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
import lib
plt.rcParams.update({"figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False, "font.size": 10})
pd.set_option("display.float_format", lambda v: f"{v:,.3f}")"""

NB = {
"01_serie_temporal.ipynb": [
("md", """# 1. Duas décadas de PIB municipal (2002–2023)

**Achado:** em reais de 2025 (IPCA), o PIB per capita do Brasil foi de cerca de R$ 32,5 mil em 2002 para R$ 59,1 mil em 2023 (+82%),
e a produção continua concentrada: poucas dezenas de municípios fazem uma fatia enorme do PIB.

Dados: PIB dos Municípios do IBGE (bases 2002–2009 e 2010–2023, divulgação de dez/2025). Para 2022 e 2023 o IBGE divulgou só o PIB e o
PIB per capita (nota técnica 02/2024 do SCN). Deflator: IPCA, número-índice da tabela SIDRA 1737, média anual. O IPCA mede o poder de
compra do PIB, não o crescimento em volume das Contas Nacionais."""),
("code", SETUP),
("code", """p = lib.panel()
nat = p.groupby("ano").agg(pib=("pib", "sum"), pib_real=("pib_real", "sum"), pop=("pop", "sum"))
nat["pibpc_real"] = nat.pib_real / nat["pop"]
nat[["pib", "pib_real", "pop", "pibpc_real"]].assign(pib=lambda d: d.pib / 1e12, pib_real=lambda d: d.pib_real / 1e12, pop=lambda d: d["pop"] / 1e6)"""),
("code", """fig, ax = plt.subplots(figsize=(8, 3.6))
ax.plot(nat.index, nat.pibpc_real / 1e3, color="#b8781f", lw=2.2)
ax.set_title("PIB per capita do Brasil, em mil reais de 2025 (IPCA)")
for y in (2009, 2015, 2016, 2020):
    ax.axvline(y, color="#ccc", lw=0.8, ls=":")
ax.annotate("crise de 2015–16", (2015.5, nat.pibpc_real[2016] / 1e3), xytext=(2009.5, nat.pibpc_real.max() / 1e3 * 0.98), arrowprops=dict(arrowstyle="->", color="#888"), fontsize=9)
ax.set_ylabel("R$ mil"); fig.tight_layout(); fig.savefig(lib.FIG / "01_pibpc_brasil.png")"""),
("code", """# concentração: participação dos maiores municípios no PIB
def topshare(y, n):
    s = p[p.ano == y].sort_values("pib", ascending=False)
    return s.pib.head(n).sum() / s.pib.sum()
conc = pd.DataFrame({y: {f"top {n}": topshare(y, n) for n in (10, 50, 100)} for y in (2002, 2010, 2021, 2023)}).T
conc"""),
("code", """y23 = p[p.ano == 2023].sort_values("pib", ascending=False)
top = y23.head(10)[["nome", "uf", "pib", "pibpc"]].assign(pib_bi=lambda d: d.pib / 1e9).drop(columns="pib")
top"""),
("code", """# quem mais ganhou: crescimento real do PIB por UF, 2002–2023
uf = p.groupby(["uf", "ano"]).pib_real.sum().unstack()
g = (uf[2023] / uf[2002] - 1).sort_values()
fig, ax = plt.subplots(figsize=(8, 5.5))
ax.barh(g.index, g.values * 100, color=["#2f9e5b" if v > g.median() else "#c9a45c" for v in g.values])
ax.set_title("Crescimento real do PIB por UF, 2002–2023 (%)"); fig.tight_layout(); fig.savefig(lib.FIG / "01_crescimento_uf.png")
g.tail(5), g.head(5)"""),
],
"02_tipos_de_municipio.ipynb": [
("md", """# 2. Tipos de município (k-means)

**Achado:** seis perfis resumem os 5.570 municípios. O maior grupo, com cerca de 1,8 mil municípios, é o de municípios pobres e
dependentes do setor público, com PIB per capita mediano de R$ 16 mil, quase cinco vezes menor que o dos polos industriais e extrativos.

Variáveis (padronizadas): log do PIB per capita 2023, participação de agro, indústria, serviços e setor público no valor adicionado
(2021, o último ano com setores), IDHM 2010, log da densidade e parcelas de floresta, agropecuária e área urbana (MODIS)."""),
("code", SETUP),
("code", """lab, prof, scores, k = lib.run_clusters()
print("k escolhido:", k)
scores"""),
("code", """fig, ax1 = plt.subplots(figsize=(7, 3.4))
ax1.plot(scores.k, scores.inertia, "o-", color="#555"); ax1.set_xlabel("k"); ax1.set_ylabel("inércia (cotovelo)")
ax2 = ax1.twinx(); ax2.plot(scores.k, scores.silhouette, "s-", color="#b8781f"); ax2.set_ylabel("silhueta", color="#b8781f")
ax1.axvline(k, color="#b8781f", ls=":"); ax1.set_title("Escolha do número de grupos"); fig.tight_layout(); fig.savefig(lib.FIG / "02_cotovelo_silhueta.png")"""),
("code", """prof.sort_values("pibpc_mediano", ascending=False)"""),
("code", """X, Z = lib.cluster_matrix(lib.features())
zp = pd.DataFrame(Z, index=X.index, columns=X.columns).groupby(lab.reindex(X.index).values).mean()
fig, ax = plt.subplots(figsize=(9, 3.8))
im = ax.imshow(zp.values, cmap="RdBu_r", vmin=-2, vmax=2, aspect="auto")
ax.set_xticks(range(zp.shape[1]), zp.columns, rotation=35, ha="right"); ax.set_yticks(range(zp.shape[0]), zp.index)
fig.colorbar(im, label="média padronizada (z)"); ax.set_title("Perfil de cada tipo"); fig.tight_layout(); fig.savefig(lib.FIG / "02_perfis.png")"""),
("code", """f = lib.features().join(lab)
f.groupby("tipo").uf.agg(lambda s: ", ".join(s.value_counts().head(4).index))"""),
],
"03_analise_espacial.ipynb": [
("md", """# 3. Polos e bolsões: autocorrelação espacial

**Achado:** a riqueza tem geografia. O I de Moran do log do PIB per capita de 2023 é 0,64, e o do IDHM, 0,78 (p = 0,001 com
999 permutações). O LISA mostra um cinturão de polos ricos do Centro-Oeste ao Sul e ao interior de São Paulo, e bolsões de pobreza
contínuos no Norte e no Nordeste.

Vizinhança: os 8 vizinhos mais próximos de cada sede municipal (projeção Albers do IBGE), matriz padronizada por linha."""),
("code", SETUP),
("code", """f = lib.features()
mg, ml, lab = lib.lisa(np.log(f["pibpc"]))
mg2, ml2, lab2 = lib.lisa(f["idhm"])
pd.DataFrame({"I de Moran": [mg.I, mg2.I], "E[I]": [mg.EI, mg2.EI], "z": [mg.z_sim, mg2.z_sim], "p (999 perm.)": [mg.p_sim, mg2.p_sim]},
             index=["log PIB per capita 2023", "IDHM 2010"])"""),
("code", """t = pd.concat([lab.value_counts(), f["pop"].groupby(lab).sum() / 1e6], axis=1, keys=["municípios", "habitantes (mi)"])
t"""),
("code", """s = lib.seats().reindex(lab.index)
cols = {"Polo rico (alto-alto)": "#d7301f", "Bolsão de pobreza (baixo-baixo)": "#2c7bb6", "Rico cercado de pobres (alto-baixo)": "#fdae61",
        "Pobre cercado de ricos (baixo-alto)": "#abd9e9", "Não significativo": "#dddddd"}
fig, axs = plt.subplots(1, 2, figsize=(11, 5.2))
for ax, L, title in ((axs[0], lab, "PIB per capita 2023"), (axs[1], lab2.reindex(lab.index), "IDHM 2010")):
    for k_, c in cols.items():
        m = L == k_
        ax.scatter(s.lon[m], s.lat[m], s=3, c=c, label=k_)
    ax.set_title(f"LISA: {title}"); ax.set_aspect("equal"); ax.axis("off")
axs[0].legend(loc="lower left", fontsize=7, markerscale=3, frameon=False)
fig.tight_layout(); fig.savefig(lib.FIG / "03_lisa.png")"""),
("code", """# diagrama de dispersão de Moran
y = np.log(f["pibpc"].dropna()); w = lib.knn_weights(y.index)
z = (y - y.mean()) / y.std(); lag = pd.Series(w.sparse @ z.to_numpy(), index=z.index)
fig, ax = plt.subplots(figsize=(4.8, 4.4))
ax.scatter(z, lag, s=2, alpha=.35, color="#555"); b = np.polyfit(z, lag, 1); xx = np.linspace(z.min(), z.max(), 10)
ax.plot(xx, np.polyval(b, xx), color="#d7301f"); ax.axhline(0, c="#aaa", lw=.6); ax.axvline(0, c="#aaa", lw=.6)
ax.set_xlabel("log PIB per capita (z)"); ax.set_ylabel("média dos vizinhos (z)"); ax.set_title(f"Moran I = {mg.I:.3f}")
fig.tight_layout(); fig.savefig(lib.FIG / "03_moran_scatter.png")"""),
],
"04_convergencia.ipynb": [
("md", """# 4. Convergência de renda entre municípios (2002–2023)

**Achado:** há β-convergência, mas lenta. Municípios mais pobres em 2002 cresceram mais rápido (β ≈ −0,0095 ao ano,
significativo), o que implica uma meia-vida de cerca de 66 anos para fechar metade da distância. A dispersão (σ do log do PIB
per capita) caiu pouco, de 0,73 para 0,70, com um salto em 2021, o ano do boom das commodities agrícolas e minerais.

Modelo: g_i = α + β·ln(y_i,2002) + ε, em que g é o crescimento médio anual do log do PIB per capita real (R$ de 2025, IPCA).
Erros robustos (HC1). Versão condicional com efeitos fixos de UF."""),
("code", SETUP),
("code", """c = lib.convergence()
print(c["model"].summary().tables[1])
print(f"β = {c['beta']:.4f}  λ = {c['lambda']:.4f}  meia-vida = {c['half_life']:.0f} anos  R² = {c['model'].rsquared:.3f}  n = {len(c['data'])}")
print(f"β condicional (efeitos fixos de UF) = {c['beta_uf']:.4f}")"""),
("code", """d = c["data"]
fig, ax = plt.subplots(figsize=(6.4, 4.4))
ax.scatter(d.ly0, d.g * 100, s=3, alpha=.3, color="#555")
xx = np.linspace(d.ly0.min(), d.ly0.max(), 20); ax.plot(xx, (c["model"].params["const"] + c["beta"] * xx) * 100, color="#d7301f", lw=2)
ax.set_xlabel("ln(PIB per capita 2002, R$ de 2025)"); ax.set_ylabel("crescimento anual 2002–2023 (%)")
ax.set_title(f"β-convergência: β = {c['beta']:.4f} (meia-vida {c['half_life']:.0f} anos)"); fig.tight_layout(); fig.savefig(lib.FIG / "04_beta.png")"""),
("code", """fig, ax = plt.subplots(figsize=(7, 3.2))
c["sigma"].plot(ax=ax, color="#2c7bb6", lw=2, marker="o", ms=3)
ax.set_title("σ-convergência: desvio-padrão do log do PIB per capita entre municípios"); ax.set_xlabel("")
fig.tight_layout(); fig.savefig(lib.FIG / "04_sigma.png"); c["sigma"].round(3).to_frame("sigma").T"""),
("code", """# por região: a convergência é dentro das regiões ou entre elas?
p = lib.panel(); reg = {"1": "Norte", "2": "Nordeste", "3": "Sudeste", "4": "Sul", "5": "Centro-Oeste"}
d = d.assign(regiao=[reg[i[0]] for i in d.index])
import statsmodels.api as sm
rows = []
for r, g in d.groupby("regiao"):
    m = sm.OLS(g.g, sm.add_constant(g.ly0)).fit(cov_type="HC1")
    rows.append({"região": r, "β": m.params["ly0"], "erro-padrão": m.bse["ly0"], "n": len(g)})
pd.DataFrame(rows).set_index("região")"""),
],
"05_previsao_pib.ipynb": [
("md", """# 5. Previsão (nowcast) do PIB municipal 2024–2026

O IBGE publica o PIB dos Municípios com dois anos de atraso: em dez/2026 o dado mais novo ainda é 2023. Este notebook mostra
o modelo do passo `pipeline_br/previsao_br.py`, que estima 2024, 2025 e 2026 para os 5.570 municípios.

**Como funciona.** O alvo é o crescimento real do PIB do município entre um ano t e t+h (h = 1, 2, 3) *menos* o crescimento do
Brasil no mesmo período. O crescimento do país vem das Contas Nacionais Trimestrais (2024 e 2025 fechados; 2026 pelo acumulado até
o 3º trimestre), então o modelo só precisa explicar o desvio local, com a trajetória recente do município, a estrutura setorial,
a variação da população (estimativas do IBGE) e um termo *shift-share* (peso de cada setor × crescimento do setor no país).
No fim, os municípios são reconciliados para somar o PIB do Brasil.

**Validação temporal.** Para cada ano-origem T, o modelo treina só com pares que terminam até T e prevê T+1..T+3. O fator de
encolhimento (quanto confiar no modelo versus "cresce igual ao Brasil") é escolhido nas origens 2012–2016; as métricas abaixo
são só das origens 2017–2020, que ficaram de fora dessa escolha.

**É estimativa, não dado oficial.** O ganho sobre o modelo ingênuo é real mas modesto: o PIB de municípios pequenos oscila muito
(safra, royalties, uma usina que entra em operação) e nenhum indicador anual disponível antecipa bem esses saltos."""),
("code", SETUP + """
import json
M = json.load(open(lib.DATA / "previsao_metricas.json"))
prev = pd.read_csv(lib.DATA / "previsao_pib_2024_2026.csv", dtype={"cod": str})
print("modelo escolhido:", M["modelo"], "| encolhimento:", M["encolhimento"], "| cobertura do intervalo de 80%:", M["cobertura_intervalo_80"])"""),
("code", """# erro no teste (origens 2017–2020): mediana do erro % do PIB e erro ponderado pelo PIB (WAPE)
nomes = {"naive_brasil": "ingênuo: cresce igual ao Brasil", "naive_tendencia": "ingênuo: metade da tendência",
         "ridge": "Ridge", "gradient_boosting": "Gradient boosting"}
tab = pd.DataFrame({nomes[n]: {f"{k} {m}": M["metricas"][n][k][m] for k in ("h1", "h2", "h3", "geral") for m in ("mdape", "wape")}
                    for n in nomes}).T
tab.style.format("{:.1%}")"""),
("code", """fig, ax = plt.subplots(figsize=(7.5, 3.4))
cores = {"naive_brasil": "#9a9a9a", "naive_tendencia": "#c9c9c9", "ridge": "#c9a45c", "gradient_boosting": "#b8781f"}
for j, n in enumerate(nomes):
    v = [M["metricas"][n][f"h{h}"]["wape"] * 100 for h in (1, 2, 3)]
    ax.bar(np.arange(3) + j * 0.2 - 0.3, v, 0.2, label=nomes[n], color=cores[n])
ax.set_xticks(range(3), ["1 ano", "2 anos", "3 anos"]); ax.set_ylabel("erro ponderado pelo PIB (%)")
ax.set_title("Erro da previsão por horizonte (teste 2017–2020)"); ax.legend(frameon=False, fontsize=8)
fig.tight_layout(); fig.savefig(lib.FIG / "05_erro_horizonte.png")"""),
("code", """# o que o modelo usa: importância por permutação (queda do erro absoluto quando a variável é embaralhada)
pd.DataFrame(M["importancia"], columns=["variável", "importância"]).set_index("variável")"""),
("code", """# PIB do Brasil em R$ de 2025: série municipal até 2023, Contas Nacionais Trimestrais em 2024–2026
nat = pd.Series(M["brasil_pib_real_tri"]).astype(float)
fig, ax = plt.subplots(figsize=(7.5, 3.2))
ax.plot(nat.index[:5], nat.values[:5], "o-", color="#555", label="IBGE, PIB dos Municípios (soma)")
ax.plot(nat.index[4:], nat.values[4:], "o--", color="#b8781f", label="2024–2026: Contas Nacionais Trimestrais")
ax.set_ylabel("R$ trilhões de 2025"); ax.legend(frameon=False, fontsize=8); ax.set_title("PIB do Brasil usado na reconciliação")
fig.tight_layout(); fig.savefig(lib.FIG / "05_pib_brasil.png")
print(f"crescimento real do Brasil 2023→2026: {M['crescimento_brasil_2023_2026']:+.1%}")"""),
("code", """# maiores crescimentos previstos 2023–2026 entre municípios com mais de 100 mil habitantes, com o intervalo de 80%
g = prev[prev.pop_2026 > 100_000].assign(
    cresc=lambda d: d.pib_prev_2026 / d.pib_real_2023 - 1,
    p10=lambda d: d.pib_prev_2026_p10 / d.pib_real_2023 - 1, p90=lambda d: d.pib_prev_2026_p90 / d.pib_real_2023 - 1)
g.sort_values("cresc", ascending=False).head(10)[["nome", "uf", "cresc", "p10", "p90"]].style.format({"cresc": "{:+.1%}", "p10": "{:+.1%}", "p90": "{:+.1%}"})"""),
("code", """# por UF: crescimento previsto 2023–2026 (soma dos municípios)
uf = prev.groupby("uf")[["pib_real_2023", "pib_prev_2026"]].sum()
uf = (uf.pib_prev_2026 / uf.pib_real_2023 - 1).sort_values()
fig, ax = plt.subplots(figsize=(7.5, 5.5))
ax.barh(uf.index, uf.values * 100, color=["#2f9e5b" if v > M["crescimento_brasil_2023_2026"] else "#c9a45c" for v in uf.values])
ax.axvline(M["crescimento_brasil_2023_2026"] * 100, color="#555", ls=":")
ax.set_title("Crescimento real previsto do PIB por UF, 2023–2026 (%)"); fig.tight_layout(); fig.savefig(lib.FIG / "05_previsao_uf.png")"""),
],
}


def build(only=None):
    for name, cells in NB.items():
        if only and name not in only:
            continue
        nb = nbf.v4.new_notebook()
        nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
        nb.cells = [nbf.v4.new_markdown_cell(src) if kind == "md" else nbf.v4.new_code_cell(src) for kind, src in cells]
        path = HERE / name
        nbf.write(nb, path)
        subprocess.run(["jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace", "--ExecutePreprocessor.timeout=600", str(path)],
                       check=True, cwd=HERE)
        print("ok", name)


if __name__ == "__main__":
    import sys
    build(sys.argv[1:] or None)
