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
