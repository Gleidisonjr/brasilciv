"""Monta a série do PIB dos Municípios 2002–2023 (IBGE) e o deflator IPCA.

Entradas (raw_analysis/):
  pib_2002_2009.xls     IBGE, "PIB dos Municípios - base de dados 2002-2009" (espelho: github.com/danielnrocha/Convergencia_PIB_Municipios)
  pib_2010_2023.parquet IBGE, bases 2010-2021 e 2022-2023 consolidadas (espelho: github.com/edilton-bs/analise_PIB_municipios)
  ipca_sidra_1737.csv   IBGE SIDRA tabela 1737, número-índice do IPCA até set/2026 (espelho: github.com/santannaf/ipca-sidra-go)
Saída: analysis/data/pib_municipios_2002_2023.parquet e analysis/data/ipca_anual.csv
Valores reais em reais médios de 2025 (IPCA, média anual do número-índice).
"""
from pathlib import Path
import pandas as pd, xlrd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "raw_analysis"
OUT = ROOT / "analysis" / "data"
OUT.mkdir(parents=True, exist_ok=True)
BASE_YEAR = 2025

b = xlrd.open_workbook(RAW / "pib_2002_2009.xls")
s = b.sheet_by_index(0)
rows = [s.row_values(r) for r in range(1, s.nrows)]
old = pd.DataFrame({
    "ano": [int(r[0]) for r in rows], "cod": [str(int(r[6])) for r in rows], "nome": [r[7] for r in rows], "uf": [r[4] for r in rows],
    "agro": [r[32] for r in rows], "ind": [r[33] for r in rows], "serv": [r[34] for r in rows], "adm": [r[35] for r in rows],
    "imp": [r[37] for r in rows], "pib": [r[38] for r in rows], "pibpc": [r[39] for r in rows]})
new = pd.read_parquet(RAW / "pib_2010_2023.parquet").rename(columns={
    "cod_municipio": "cod", "nome_municipio": "nome", "sigla_uf": "uf", "vab_agropecuaria": "agro", "vab_industria": "ind",
    "vab_servicos": "serv", "vab_adm_defesa_educacao_saude": "adm", "impostos_liquidos_subsidios": "imp",
    "pib_total": "pib", "pib_per_capita": "pibpc"})
new["cod"] = new["cod"].astype(int).astype(str)
cols = ["ano", "cod", "nome", "uf", "agro", "ind", "serv", "adm", "imp", "pib", "pibpc"]
df = pd.concat([old[cols], new[cols]], ignore_index=True)
for c in ["agro", "ind", "serv", "adm", "imp", "pib"]:
    df[c] = pd.to_numeric(df[c], errors="coerce") * 1000  # R$ mil → R$
df["pibpc"] = pd.to_numeric(df["pibpc"], errors="coerce")
df["pop"] = (df["pib"] / df["pibpc"]).round()  # população usada pelo IBGE no per capita

ip = pd.read_csv(RAW / "ipca_sidra_1737.csv")
ip["ano"] = ip["mes_referencia"] // 100
ann = ip[ip.ano.between(2002, BASE_YEAR)].groupby("ano")["ponto"].mean()
defl = (ann[BASE_YEAR] / ann).rename("fator_para_2025")
defl.to_csv(OUT / "ipca_anual.csv")
df = df.merge(defl, left_on="ano", right_index=True)
for c in ["agro", "ind", "serv", "adm", "imp", "pib", "pibpc"]:
    df[c + "_real"] = df[c] * df["fator_para_2025"]
df.to_parquet(OUT / "pib_municipios_2002_2023.parquet", index=False)
nat = df.groupby("ano").agg(pib=("pib", "sum"), pop=("pop", "sum"), pib_real=("pib_real", "sum"))
print(nat.assign(pib_tri=lambda d: (d.pib / 1e12).round(2), pop_mi=lambda d: (d["pop"] / 1e6).round(1)).drop(columns=["pib", "pop", "pib_real"]))
print(df.groupby("ano").size().to_dict())
