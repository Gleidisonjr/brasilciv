"""Gera e executa os notebooks didáticos da pasta notebooks/.

Uso (da raiz do repositório):  python notebooks/make_notebooks.py
Os notebooks são escritos a partir das células abaixo e executados com
`jupyter nbconvert --execute`, para que fiquem salvos com as saídas.
"""
from pathlib import Path
import subprocess
import sys

import nbformat as nbf

HERE = Path(__file__).resolve().parent

SETUP = """import warnings; warnings.filterwarnings("ignore")
import numpy as np, pandas as pd, matplotlib.pyplot as plt
import brasilciv_dados as bd   # funções de apoio (explicadas no notebook 01)

bd.estilo_graficos()
pd.set_option("display.max_columns", 30)
pd.set_option("display.float_format", bd.fmt_auto)
df = bd.municipios()
dic = bd.campos()
print(f"{len(df):,} municípios x {df.shape[1]} colunas".replace(",", "."))"""

NB = {}

# ---------------------------------------------------------------------------
NB["01_comecando.ipynb"] = [
("md", """# 01 · Começando: como carregar e entender os dados do brasilciv

O [brasilciv](https://gleidisonjr.github.io/brasilciv/) mostra o Brasil como um mapa de jogo de estratégia, mas por trás do mapa
há uma **tabela municipal** com dezenas de indicadores oficiais (IBGE, MDS, MTE, MDIC, DATASUS, INPE…). Este notebook mostra
como abrir essa tabela no Python, ler o **dicionário de campos** e descobrir **de onde vem e de quando é** cada número.

**Público:** quem está aprendendo análise de dados com pandas. **Tipo de análise:** só descritiva (contar, somar, ordenar,
comparar). Não há modelos, previsões nem conclusões de causa e efeito nestes notebooks.

Os três arquivos que vamos usar:

| arquivo | o que tem |
|---|---|
| `counties.json` | uma linha por município (código IBGE, nome, UF e todos os indicadores) + o dicionário `fields` |
| `lenses.json` | as "lentes" do mapa: o mesmo indicador já espalhado pelos hexágonos do mapa |
| `sources.json` | a lista de fontes oficiais: quem publica, edição (vintage), link e observações |"""),
("md", """## 1. Onde estão os arquivos

Há três jeitos de chegar aos mesmos dados:

1. **Cópia local**, se você clonou o repositório: pasta `web/data/`.
2. **Site publicado**: `https://gleidisonjr.github.io/brasilciv/data/<arquivo>`.
3. **GitHub "cru"**: `https://raw.githubusercontent.com/Gleidisonjr/brasilciv/main/web/data/<arquivo>`.

A função abaixo tenta a cópia local e, se ela não existir, baixa da internet. É isso que o módulo `brasilciv_dados.py`
(nesta mesma pasta) faz; aqui escrevemos à mão para você ver cada passo."""),
("code", """import json, urllib.request
from pathlib import Path
import pandas as pd

LOCAL = Path("..") / "web" / "data"
SITE = "https://gleidisonjr.github.io/brasilciv/data/"
GITHUB = "https://raw.githubusercontent.com/Gleidisonjr/brasilciv/main/web/data/"

def ler_json(nome):
    caminho = LOCAL / nome
    if caminho.exists():                      # 1) cópia local
        return json.loads(caminho.read_text(encoding="utf-8"))
    for base in (SITE, GITHUB):               # 2) e 3) internet
        try:
            with urllib.request.urlopen(base + nome, timeout=120) as resp:
                return json.load(resp)
        except Exception as erro:
            print("não deu em", base, "->", erro)
    raise FileNotFoundError(nome)

pd.set_option("display.float_format", lambda v: f"{v:,.3f}".replace(",", "X").replace(".", ",").replace("X", "."))
bruto = ler_json("counties.json")
list(bruto.keys())"""),
("md", """> **Alternativa direta pela internet.** O pandas também lê uma URL, mas `counties.json` não é uma lista de registros, e sim um
> objeto com `columns` e `rows`; por isso usamos `json.load` e montamos a tabela em seguida:
> ```python
> with urllib.request.urlopen(SITE + "counties.json") as r:
>     bruto = json.load(r)
> ```

## 2. A estrutura de `counties.json`

* `vintage`: resumo das edições principais;
* `columns`: nomes das colunas (em inglês curto ou português, ex.: `income`, `bf_familias`);
* `rows`: uma lista por município, **na mesma ordem de `columns`**;
* `fields`: o dicionário de dados, com rótulo, unidade, fonte e descrição de cada coluna."""),
("code", """print("edição:", bruto["vintage"])
print("colunas:", len(bruto["columns"]), "| linhas:", len(bruto["rows"]))
print("primeira linha (só os 6 primeiros valores):", bruto["rows"][0][:6])"""),
("code", """# Montar o DataFrame: os nomes das colunas vêm do próprio arquivo.
# Assim, se o projeto ganhar colunas novas, este código continua funcionando.
df = pd.DataFrame(bruto["rows"], columns=bruto["columns"])
df.head(3)"""),
("md", """### Tipos de dados

O código IBGE (`geoid`) tem 7 dígitos e **precisa ser texto**: como número, códigos que começassem por zero perderiam dígitos, e
somar ou tirar média de código não faz sentido. Usamos o campo `format` do dicionário para decidir o que é texto."""),
("code", """formatos = {f["key"]: f["format"] for f in bruto["fields"]}
for col in df.columns:
    if formatos.get(col) == "text":
        df[col] = df[col].astype("string")
    else:
        df[col] = pd.to_numeric(df[col], errors="coerce")   # valores estranhos viram NaN em vez de quebrar

df.dtypes.value_counts()"""),
("md", """## 3. O dicionário de campos (`fields`)

Antes de qualquer análise, leia o dicionário. Ele diz **o que** é cada coluna, **em que unidade** está e **de qual fonte** veio.
O campo `higher_is` indica se um valor alto é bom (`good`), ruim (`bad`) ou neutro (`neutral`), e é o que o mapa usa para escolher
a direção das cores."""),
("code", """dic = pd.DataFrame(bruto["fields"]).set_index("key")
dic[["label", "unit", "format", "source", "higher_is"]].head(15)"""),
("code", """# Procurar campos por palavra-chave no rótulo ou na descrição
def procurar(palavra):
    texto = (dic["label"].fillna("") + " " + dic["description"].fillna("")).str.lower()
    return dic.loc[texto.str.contains(palavra.lower()), ["label", "unit", "source"]]

procurar("bolsa família")"""),
("code", """# Quantos campos vêm de cada fonte?
dic["source"].value_counts().head(12)"""),
("md", """## 4. As fontes (`sources.json`) e as edições

Cada campo aponta para um `id` de fonte. Em `sources.json` está o órgão que publica, a **edição** (`vintage`), o link oficial e
observações importantes (por exemplo, quando uma série tem atraso de divulgação)."""),
("code", """fontes = pd.DataFrame(ler_json("sources.json")).set_index("id")
print(len(fontes), "fontes")
fontes[["title", "publisher", "vintage"]].head(10)"""),
("code", """# Juntar o dicionário com as fontes: para cada coluna, quem publica e qual edição
mapa_fontes = dic[["label", "unit", "source"]].join(fontes[["publisher", "vintage", "homepage"]], on="source")
exemplos = ["population", "gdp", "income", "idhm", "bf_familias", "vinculos_rais_2025", "exportacoes_2025"]
mapa_fontes.loc[[c for c in exemplos if c in mapa_fontes.index]]"""),
("md", """### Atenção às edições: os anos não são todos iguais

Este é o ponto mais importante para não tirar conclusões erradas. Na mesma linha da tabela convivem dados de anos diferentes:

* `population` é a **estimativa de população de 2026** do IBGE;
* `gdp` é o **PIB municipal de 2023** (último ano publicado pelo IBGE; o rótulo antigo "PIB 2021" no dicionário ficou desatualizado,
  confira a edição da fonte `ibge_pib` acima);
* `income` ("PIB per capita") é **PIB de 2023 dividido pela população estimada de 2026** (veja a descrição da lente `income` no
  `lenses.json`), então é um pouco menor do que o PIB per capita oficial de 2023 do IBGE, que usa a população de 2023;
* `idhm` é de **2010** (último IDHM municipal disponível, calculado com o Censo 2010);
* Bolsa Família e CadÚnico são de **dez/2026**; RAIS de **2025**; exportações de **2025** e de **jan–nov/2026**.

Comparar indicadores de anos diferentes é legítimo para **descrever** os municípios, mas não para dizer que um "causou" o outro.
Sempre diga o ano junto com o número."""),
("code", """# Conferindo: income ≈ gdp / population (PIB 2023 ÷ população estimada 2026)
conferencia = (df["gdp"] / df["population"] - df["income"]).abs()
print("maior diferença (R$):", round(conferencia.max(), 2))"""),
("md", """## 5. Primeiro olhar nos dados

`describe()` resume cada coluna numérica: quantos valores existem (`count`), média, desvio-padrão e quantis. A coluna `count`
já mostra **dados faltando** (por exemplo, municípios criados depois de 2010 não têm IDHM)."""),
("code", """principais = [c for c in ["population", "income", "idhm", "bf_familias", "vinculos_rais_2025", "exportacoes_2025"] if c in df]
df[principais].describe().T"""),
("code", """# Valores faltando por coluna (as 10 colunas com mais buracos)
faltando = df.isna().sum().sort_values(ascending=False)
faltando[faltando > 0].head(10)"""),
("code", """# Um caso real: Boa Esperança do Norte (MT) foi instalado em 2025 e ainda não tem várias séries
df.loc[df["name"] == "Boa Esperança do Norte", ["geoid", "name", "state", "population", "income", "idhm"]]"""),
("md", """### Conferindo contra totais oficiais

Uma boa prática é bater a soma da tabela com um total conhecido. O PIB do Brasil em 2023, pelas Contas Regionais do IBGE, foi
de cerca de **R$ 10,9 trilhões**, e a soma dos municípios deve chegar perto disso."""),
("code", """print(f"PIB 2023 (soma dos municípios): R$ {df['gdp'].sum() / 1e12:.2f} trilhões")
print(f"População estimada 2026: {df['population'].sum() / 1e6:.1f} milhões")
print(f"População no Censo 2022: {df['pop_censo2022'].sum() / 1e6:.1f} milhões (Censo: 203,1 milhões)")"""),
("md", """## 6. As lentes do mapa (`lenses.json`)

As lentes são os indicadores **espalhados pelos hexágonos** do mapa. Para análise municipal use `counties.json`; as lentes servem
para entender o que o mapa mostra (unidade, escala linear ou logarítmica, grupo, descrição do cálculo)."""),
("code", """lentes = ler_json("lenses.json")
tab_lentes = pd.DataFrame(lentes["lenses"])
print(len(tab_lentes), "lentes em", len(lentes["groups"]), "grupos")
tab_lentes[["id", "group", "name", "unit", "scale", "source"]].head(12)"""),
("code", """# 'values' tem um valor por hexágono (None = hexágono sem dado, ex.: mar)
v = pd.Series(tab_lentes.loc[0, "values"], dtype="float64")
print(tab_lentes.loc[0, "name"], "->", len(v), "hexágonos,", v.notna().sum(), "com dado")"""),
("md", """## 7. Guardando um recorte

Para usar em outra ferramenta (Excel, Power BI, R), salve só as colunas que importam. O código é robusto a colunas novas porque
escolhemos as colunas **pelo nome**."""),
("code", """recorte = df[["geoid", "name", "state"] + principais]
# recorte.to_csv("municipios_recorte.csv", index=False, encoding="utf-8-sig")   # descomente para salvar
recorte.head()"""),
("md", """## Resumo

* `counties.json` = tabela municipal (`columns` + `rows`) + dicionário (`fields`);
* sempre trate `geoid` como texto e leia as colunas pelo nome;
* cada campo tem fonte e edição; anos diferentes convivem na mesma linha;
* confira somas contra totais oficiais antes de analisar.

Próximo: **02_rankings.ipynb**."""),
]

# ---------------------------------------------------------------------------
NB["02_rankings.ipynb"] = [
("md", """# 02 · Rankings: quem está no topo, quem está embaixo e as armadilhas

Rankings são a análise descritiva mais simples e a mais fácil de errar. Neste notebook montamos rankings nacionais e por UF de
cinco indicadores e vemos, com os próprios dados, as armadilhas mais comuns:

1. municípios minúsculos dominam qualquer ranking **per capita**;
2. total ≠ per capita;
3. PIB per capita ≠ renda de quem mora no município;
4. dados faltando e empates;
5. indicadores de anos diferentes."""),
("code", SETUP),
("md", """## 1. Os indicadores

Alguns já vêm prontos na tabela (PIB per capita, IDHM). Outros são **contagens** (famílias no Bolsa Família, vínculos formais,
exportações em US$) que precisam ser divididas pela população para comparar municípios de tamanhos diferentes.

O denominador é a população estimada de 2026 (`population`). As contagens são de outros anos, então os indicadores abaixo são
**aproximações descritivas**, não taxas oficiais."""),
("code", """ind = pd.DataFrame({
    "geoid": df["geoid"], "municipio": df["name"], "uf": df["state"], "regiao": df["regiao"],
    "populacao": df["population"],
    "pib_pc": df["income"],                                              # R$ (PIB 2023 / pop. 2026)
    "idhm_2010": df["idhm"],                                             # índice 0–1
    "bf_por_100hab": df["bf_familias"] / df["population"] * 100,         # famílias por 100 hab. (dez/2026)
    "empregos_por_100hab": df["vinculos_rais_2025"] / df["population"] * 100,  # vínculos RAIS 2025
    "export_pc_usd": df["exportacoes_2025"] / df["population"],          # US$ por habitante (2025)
})
NOMES = {"pib_pc": "PIB per capita (R$)", "idhm_2010": "IDHM 2010", "bf_por_100hab": "Famílias no Bolsa Família por 100 hab.",
         "empregos_por_100hab": "Empregos formais por 100 hab.", "export_pc_usd": "Exportações por habitante (US$)"}
ind.describe().T"""),
("md", """## 2. Uma função de ranking reutilizável

`rank(method="min")` dá a mesma posição a empates (1, 2, 2, 4…) e `na_option="keep"` deixa sem posição quem não tem dado, em vez
de jogá-lo para o fim da fila como se fosse o pior."""),
("code", """def ranking(tabela, coluna, n=10, maiores=True, pop_min=0):
    t = tabela[tabela["populacao"] >= pop_min].copy()
    t["posicao"] = t[coluna].rank(ascending=not maiores, method="min", na_option="keep").astype("Int64")
    t = t.dropna(subset=[coluna]).sort_values("posicao")
    return t[["posicao", "municipio", "uf", "populacao", coluna]].head(n).set_index("posicao")

ranking(ind, "pib_pc")"""),
("md", """### Armadilha 1: os municípios minúsculos

O topo do PIB per capita é ocupado por municípios pequenos com uma grande usina, mina, refinaria ou polo industrial: o valor
adicionado da empresa entra no PIB do município, mas a renda não fica necessariamente com os moradores. Repare na população.

Uma saída simples é **definir um piso de população** e dizer isso no título do ranking."""),
("code", """ranking(ind, "pib_pc", pop_min=100_000)"""),
("code", """# Quanto o piso muda o ranking? Posição dos 10 primeiros sem piso, olhando a população deles
top_sem_piso = ranking(ind, "pib_pc", n=10)
print("mediana da população do top 10 sem piso:", bd.fmt_br(top_sem_piso["populacao"].median()))
print("mediana da população de todos os municípios:", bd.fmt_br(ind["populacao"].median()))"""),
("md", """O gráfico abaixo mostra por que isso acontece: com população pequena, a dispersão do PIB per capita é enorme (um único
empreendimento muda tudo); com população grande, os valores ficam mais concentrados. Os dois eixos estão em escala logarítmica."""),
("code", """fig, ax = plt.subplots(figsize=(8, 4.2))
ok = ind.dropna(subset=["pib_pc", "populacao"])
ax.scatter(ok["populacao"], ok["pib_pc"], s=8, color=bd.AZUL, alpha=0.35, linewidths=0)
ax.set_xscale("log"); ax.set_yscale("log")
ax.axvline(100_000, color=bd.TEXTO_2, lw=1, ls="--")
ax.text(110_000, ok["pib_pc"].max() * 0.8, "piso de 100 mil hab.", color=bd.TEXTO_2, fontsize=8.5)
ax.set_xlabel("População estimada 2026 (escala log)")
ax.set_ylabel("PIB per capita, R$ (escala log)")
ax.set_title("Municípios pequenos têm PIB per capita muito mais disperso")
fig.tight_layout()"""),
("md", """## 3. Top e bottom dos cinco indicadores

Para cada indicador, os 5 maiores e os 5 menores entre municípios com **pelo menos 50 mil habitantes**. "Maior" não quer dizer
"melhor": muitas famílias no Bolsa Família indica mais pobreza, e o dicionário (`higher_is`) registra essa direção."""),
("code", """PISO = 50_000
for col, nome in NOMES.items():
    topo = ranking(ind, col, n=5, maiores=True, pop_min=PISO)
    base = ranking(ind, col, n=5, maiores=False, pop_min=PISO)
    print(f"\\n=== {nome} (municípios com {bd.fmt_br(PISO)}+ hab.) ===")
    print("maiores:", "; ".join(f"{m} ({u}) {bd.fmt_br(v, 2)}" for m, u, v in zip(topo.municipio, topo.uf, topo[col])))
    print("menores:", "; ".join(f"{m} ({u}) {bd.fmt_br(v, 2)}" for m, u, v in zip(base.municipio, base.uf, base[col])))"""),
("code", """# Gráfico de barras horizontais do top 10 em empregos formais por 100 hab. (100 mil+ hab.)
t = ranking(ind, "empregos_por_100hab", n=10, pop_min=100_000).iloc[::-1]
fig, ax = plt.subplots(figsize=(7.5, 4))
rot = t["municipio"].astype(str) + " (" + t["uf"].astype(str) + ")"
ax.barh(rot, t["empregos_por_100hab"], color=bd.AZUL, height=0.6)
for y, v in enumerate(t["empregos_por_100hab"]):
    ax.text(v + 0.5, y, bd.fmt_br(v, 1), va="center", fontsize=8.5, color=bd.TEXTO)
ax.grid(axis="y", visible=False)
ax.set_xlabel("vínculos formais (RAIS 2025) por 100 habitantes")
ax.set_title("Top 10 em empregos formais por habitante (municípios com 100 mil+ hab.)")
fig.tight_layout()"""),
("md", """### Armadilha 2: total ≠ per capita

Em exportações, o ranking pelo **total** mostra onde está o volume (portos, sedes de grandes exportadoras); o ranking **por
habitante** mostra a intensidade exportadora. São perguntas diferentes.

Há ainda um detalhe da fonte: o ComexStat atribui a exportação ao **domicílio fiscal da empresa**, não necessariamente ao lugar
onde o produto foi feito. Uma sede em São Paulo pode "exportar" soja colhida no Mato Grosso."""),
("code", """ind["export_total_usd"] = df["exportacoes_2025"]
lado_a_lado = pd.concat({
    "por total (US$ bilhões)": ranking(ind, "export_total_usd", n=10)[["municipio", "uf", "export_total_usd"]]
        .assign(export_total_usd=lambda d: d.export_total_usd / 1e9).reset_index(drop=True),
    "por habitante (US$, 100 mil+ hab.)": ranking(ind, "export_pc_usd", n=10, pop_min=100_000)[["municipio", "uf", "export_pc_usd"]]
        .reset_index(drop=True),
}, axis=1)
lado_a_lado.index = range(1, 11)
lado_a_lado"""),
("md", """### Armadilha 3: PIB per capita não é renda

O PIB mede o que é **produzido** no município. A renda de quem **mora** lá é outra coisa: o Censo 2022 traz o rendimento médio do
trabalho (`work_income`). Comparar os dois mostra onde a produção "vaza" para fora (lucros, impostos, trabalhadores de outros
municípios). É uma comparação descritiva, com anos diferentes (PIB 2023, renda 2022)."""),
("code", """if "work_income" in df:
    ind["renda_trab_2022"] = df["work_income"]
    ind["pib_pc_sobre_renda_mensal"] = ind["pib_pc"] / (ind["renda_trab_2022"] * 12)
    display(ranking(ind, "pib_pc_sobre_renda_mensal", n=10, pop_min=20_000)[["municipio", "uf", "pib_pc_sobre_renda_mensal"]])"""),
("md", """### Armadilha 4: dados faltando e empates

O IDHM é de 2010: municípios criados depois não têm valor. Com `na_option="keep"` eles ficam **sem posição** (e não em último
lugar). Além disso, o IDHM tem só 3 casas decimais, então há muitos empates."""),
("code", """sem_idhm = ind[ind["idhm_2010"].isna()][["municipio", "uf"]]
print(len(sem_idhm), "municípios sem IDHM 2010:", ", ".join(sem_idhm["municipio"] + "/" + sem_idhm["uf"]))
r = ranking(ind, "idhm_2010", n=len(ind))
print("posições com empate:", int(r.index.duplicated(keep=False).sum()), "municípios dividem posição com outro")
r.head(8)"""),
("md", """## 4. Rankings dentro de cada UF

Comparar um município de Roraima com um de São Paulo pode não ser justo; o ranking **dentro da UF** responde "quem se destaca no
seu estado?". `groupby(...).rank()` calcula a posição separadamente em cada grupo."""),
("code", """ind["pos_uf_pib_pc"] = ind.groupby("uf")["pib_pc"].rank(ascending=False, method="min")
lideres = (ind[ind["pos_uf_pib_pc"] == 1][["uf", "municipio", "populacao", "pib_pc"]]
           .sort_values("pib_pc", ascending=False).set_index("uf"))
lideres"""),
("code", """# O mesmo, mas olhando o município de menor proporção de famílias no Bolsa Família em cada UF (20 mil+ hab.)
g = ind[ind["populacao"] >= 20_000].copy()
g["pos"] = g.groupby("uf")["bf_por_100hab"].rank(method="min")
g[g["pos"] == 1][["uf", "municipio", "populacao", "bf_por_100hab"]].sort_values("bf_por_100hab").set_index("uf").head(10)"""),
("md", """## 5. Posição percentual em vez de posição absoluta

"30º lugar" diz pouco sem saber quantos concorrem. O **percentil** (0 a 100) diz qual fração dos municípios fica abaixo.
`rank(pct=True)` calcula isso."""),
("code", """for col in NOMES:
    ind[f"pct_{col}"] = ind[col].rank(pct=True) * 100
cidade = ind[ind["municipio"] == "Cuiabá"].iloc[0]
pd.Series({NOMES[c]: f"{bd.fmt_br(cidade[c], 2)}  ->  percentil {bd.fmt_br(cidade['pct_' + c])}" for c in NOMES}, name="Cuiabá (MT)")"""),
("md", """## Resumo

* declare o **piso de população** e o **ano** de cada indicador no título do ranking;
* total e per capita respondem perguntas diferentes;
* PIB per capita mede produção, não renda dos moradores;
* trate `NaN` como "sem dado" (`na_option="keep"`) e use `method="min"` para empates;
* percentis e rankings dentro da UF ajudam a contextualizar.

Próximo: **03_comparando_ufs.ipynb**."""),
]

# ---------------------------------------------------------------------------
NB["03_comparando_ufs.ipynb"] = [
("md", """# 03 · Comparando UFs e regiões: agregações e médias ponderadas

Para comparar estados a partir de dados municipais, precisamos **agregar**. A pergunta central deste notebook:

> Se o IDHM de São Paulo capital é 0,805 e o de uma cidade de 1.000 habitantes é 0,650, a "média do estado" deve dar o mesmo peso
> aos dois?

Não. A média simples trata cada **município** como uma unidade; a média ponderada pela população trata cada **pessoa** como
uma unidade. Para indicadores que descrevem pessoas, a segunda é a que responde à pergunta "como vive o habitante típico da UF"."""),
("code", SETUP),
("md", """## 1. Somar contagens, depois dividir

Para indicadores do tipo **razão** (PIB per capita, famílias por habitante), o jeito certo de agregar é **somar o numerador e o
denominador separadamente** e só depois dividir (a "razão das somas"). Tirar a média das razões municipais (a "média das razões")
dá um número diferente e, em geral, errado para a UF."""),
("code", """contagens = [c for c in ["population", "gdp", "bf_familias", "vinculos_rais_2025", "exportacoes_2025", "cadunico_pessoas_pobreza"] if c in df]
uf = df.groupby(["regiao", "state"], observed=True)[contagens].sum(min_count=1)
uf["n_municipios"] = df.groupby(["regiao", "state"], observed=True).size()

uf["pib_pc_razao_das_somas"] = uf["gdp"] / uf["population"]
uf["pib_pc_media_simples"] = df.groupby(["regiao", "state"], observed=True)["income"].mean()
uf["diferenca_%"] = (uf["pib_pc_media_simples"] / uf["pib_pc_razao_das_somas"] - 1) * 100
uf[["n_municipios", "pib_pc_razao_das_somas", "pib_pc_media_simples", "diferenca_%"]].sort_values("pib_pc_razao_das_somas", ascending=False)"""),
("md", """A diferença pode ser grande. Em UFs com muitos municípios pequenos e uma capital grande, a média simples se afasta da
razão das somas porque cada pequeno município "vota" com o mesmo peso da capital.

**Conferência:** a razão das somas usa o PIB 2023 e a população estimada de 2026, então fica um pouco abaixo do PIB per capita
oficial de 2023 das Contas Regionais do IBGE (que usa a população de 2023). O ordenamento das UFs é o mesmo tipo de comparação,
mas os níveis não devem ser citados como o número oficial."""),
("md", """## 2. Média ponderada para índices (IDHM)

O IDHM não é uma razão de contagens que possamos somar, então usamos a **média ponderada pela população**:

$$\\bar{x}_{UF} = \\frac{\\sum_i x_i \\, p_i}{\\sum_i p_i}$$

onde $x_i$ é o IDHM do município e $p_i$ a sua população. O ideal seria pesar com a população de 2010 (ano do IDHM); usamos a do
Censo 2022 como aproximação. O IDHM **oficial** de cada UF (Atlas do Desenvolvimento Humano) é calculado com os microdados do
Censo e não é igual a nenhuma das duas médias: estas são aproximações descritivas."""),
("code", """def resumo_idhm(g):
    return pd.Series({
        "media_simples": g["idhm"].mean(),
        "media_ponderada": bd.media_ponderada(g["idhm"], g["pop_censo2022"]),
    })

idhm_uf = df.groupby(["regiao", "state"], observed=True).apply(resumo_idhm).reset_index()
idhm_uf["diferenca"] = idhm_uf["media_ponderada"] - idhm_uf["media_simples"]
idhm_uf.sort_values("media_ponderada", ascending=False).head(10)"""),
("code", """# Gráfico de pontos: média simples vs ponderada por UF
t = idhm_uf.sort_values("media_ponderada")
fig, ax = plt.subplots(figsize=(7.5, 6.5))
y = np.arange(len(t))
ax.hlines(y, t["media_simples"], t["media_ponderada"], color="#d9d9d9", lw=2)
ax.scatter(t["media_simples"], y, s=36, color=bd.LARANJA, label="média simples", zorder=3, edgecolors="white", linewidths=1)
ax.scatter(t["media_ponderada"], y, s=36, color=bd.AZUL, label="média ponderada pela população", zorder=3, edgecolors="white", linewidths=1)
ax.set_yticks(y, t["state"])
ax.grid(axis="y", visible=False)
ax.set_xlabel("IDHM 2010")
ax.set_title("IDHM por UF: a média ponderada fica acima da simples em todas as UFs (exceto o DF)")
ax.legend(loc="lower right")
fig.tight_layout()"""),
("md", """Em todas as UFs com mais de um município a média ponderada é **maior** (no DF, com um só município, as duas coincidem): as cidades mais populosas (capitais, polos regionais) costumam ter IDHM mais
alto, e a ponderação dá a elas o peso de quem mora lá."""),
("md", """## 3. Indicadores por UF numa tabela só

Montamos uma tabela com indicadores per capita calculados pela razão das somas."""),
("code", """tab = pd.DataFrame({
    "populacao_mi": uf["population"] / 1e6,
    "pib_pc_rs": uf["gdp"] / uf["population"],
    "bf_por_100hab": uf["bf_familias"] / uf["population"] * 100,
    "empregos_por_100hab": uf["vinculos_rais_2025"] / uf["population"] * 100,
    "export_pc_usd": uf["exportacoes_2025"] / uf["population"],
})
tab = tab.join(idhm_uf.set_index(["regiao", "state"])["media_ponderada"].rename("idhm_ponderado"))
tab.sort_values("pib_pc_rs", ascending=False)"""),
("code", """# Barras de PIB per capita por UF, coloridas pela região (cores fixas por região)
t = tab.reset_index().sort_values("pib_pc_rs")
fig, ax = plt.subplots(figsize=(7.5, 6.5))
ax.barh(t["state"], t["pib_pc_rs"] / 1e3, color=t["regiao"].map(bd.CORES_REGIAO), height=0.7)
ax.grid(axis="y", visible=False)
ax.set_xlabel("R$ mil por habitante (PIB 2023 ÷ população estimada 2026)")
ax.set_title("PIB per capita por UF (razão das somas)")
from matplotlib.patches import Patch
ax.legend(handles=[Patch(color=bd.CORES_REGIAO[r], label=r) for r in bd.ORDEM_REGIOES], loc="lower right")
fig.tight_layout()"""),
("md", """## 4. Regiões

O mesmo raciocínio vale para as 5 grandes regiões (o 1º dígito do código IBGE identifica a região)."""),
("code", """reg = df.groupby("regiao", observed=True)[contagens].sum(min_count=1).reindex(bd.ORDEM_REGIOES)
regioes = pd.DataFrame({
    "% da população": reg["population"] / reg["population"].sum() * 100,
    "% do PIB": reg["gdp"] / reg["gdp"].sum() * 100,
    "% das famílias no BF": reg["bf_familias"] / reg["bf_familias"].sum() * 100,
    "% dos empregos formais": reg["vinculos_rais_2025"] / reg["vinculos_rais_2025"].sum() * 100,
    "% das exportações": reg["exportacoes_2025"] / reg["exportacoes_2025"].sum() * 100,
})
regioes"""),
("code", """# Participação de cada região: população vs PIB (pontos ligados = "gap" entre peso populacional e peso econômico)
fig, ax = plt.subplots(figsize=(7.5, 3.2))
y = np.arange(len(regioes))[::-1]
ax.hlines(y, regioes["% da população"], regioes["% do PIB"], color="#d9d9d9", lw=2)
ax.scatter(regioes["% da população"], y, s=40, color=bd.LARANJA, label="% da população", zorder=3, edgecolors="white")
ax.scatter(regioes["% do PIB"], y, s=40, color=bd.AZUL, label="% do PIB", zorder=3, edgecolors="white")
ax.set_yticks(y, regioes.index)
ax.grid(axis="y", visible=False)
ax.set_xlabel("% do total do Brasil")
ax.set_title("Peso de cada região na população (2026) e no PIB (2023)")
ax.legend(loc="lower right")
fig.tight_layout()"""),
("md", """## 5. Desigualdade dentro da UF

A média (simples ou ponderada) esconde a dispersão. Os percentis 10, 50 (mediana) e 90 do PIB per capita **municipal** mostram o
quanto os municípios de cada UF são diferentes entre si. A razão P90/P10 é uma medida simples de dispersão."""),
("code", """disp = df.groupby("state", observed=True)["income"].quantile([0.1, 0.5, 0.9]).unstack()
disp.columns = ["p10", "mediana", "p90"]
disp["p90_sobre_p10"] = disp["p90"] / disp["p10"]
disp.sort_values("p90_sobre_p10", ascending=False).head(10)"""),
("md", """Atenção: aqui cada **município** é uma observação (não cada pessoa); isto descreve a heterogeneidade entre municípios, não a
desigualdade de renda entre pessoas, que exige outros dados (por exemplo, o índice de Gini da PNAD Contínua)."""),
("md", """## Resumo

* contagens: some numerador e denominador e só depois divida (razão das somas);
* índices: use média ponderada pelo tamanho da população e diga qual população usou;
* resultados agregados a partir de municípios são aproximações descritivas, não o indicador oficial da UF;
* mostre a dispersão, não só a média.

Próximo: **04_sql_duckdb.ipynb**."""),
]

# ---------------------------------------------------------------------------
NB["04_sql_duckdb.ipynb"] = [
("md", """# 04 · As mesmas perguntas em SQL, com DuckDB

O [DuckDB](https://duckdb.org) é um banco de dados analítico que roda dentro do Python, sem servidor. Ele lê JSON, CSV e Parquet
direto do arquivo e entende SQL padrão, inclusive **funções de janela** (`RANK`, `PERCENT_RANK`) e **CTEs** (`WITH`).
O próprio site do brasilciv usa o DuckDB no navegador (painel "Pergunte").

Vamos refazer, em SQL, perguntas dos notebooks 02 e 03."""),
("code", """import duckdb, pandas as pd
import brasilciv_dados as bd
pd.set_option("display.float_format", bd.fmt_auto)
con = duckdb.connect()
print("DuckDB", duckdb.__version__)"""),
("md", """## 1. Consultando o JSON direto do arquivo

`counties.json` guarda as linhas como **listas** e os nomes em `columns`. Em SQL, abrimos as listas com `unnest` e pegamos cada
campo pela posição do seu nome, `list_position(cols, 'income')`. Assim a consulta não quebra se entrarem colunas novas.

* `->>'$'` extrai um valor JSON como texto;
* `::DOUBLE` converte para número (um `null` do JSON vira `NULL`).

Para ler pela internet, troque o caminho pela URL do site (o DuckDB baixa sozinho com a extensão `httpfs`)."""),
("code", """arquivo = str(bd.LOCAL / "counties.json")   # ou: bd.SITE + "counties.json"

con.sql(f\"\"\"
CREATE OR REPLACE VIEW municipios_json AS
WITH bruto AS (
    SELECT columns AS cols, unnest(rows) AS r
    FROM read_json('{arquivo}')
)
SELECT
    r[list_position(cols, 'geoid')] ->> '$'            AS geoid,
    r[list_position(cols, 'name')]  ->> '$'            AS municipio,
    r[list_position(cols, 'state')] ->> '$'            AS uf,
    r[list_position(cols, 'population')]::DOUBLE      AS populacao,
    r[list_position(cols, 'gdp')]::DOUBLE             AS pib,
    r[list_position(cols, 'income')]::DOUBLE          AS pib_pc,
    r[list_position(cols, 'idhm')]::DOUBLE            AS idhm
FROM bruto
\"\"\")
con.sql("SELECT * FROM municipios_json LIMIT 5").df()"""),
("code", """# Conferência: soma do PIB 2023 (R$ tri) e número de municípios
con.sql("SELECT count(*) AS municipios, sum(pib) / 1e12 AS pib_tri, sum(populacao) / 1e6 AS pop_mi FROM municipios_json").df()"""),
("md", """## 2. Atalho: consultar um DataFrame do pandas

O DuckDB enxerga variáveis do Python que sejam DataFrames. Carregamos a tabela completa com `bd.municipios()` (todas as colunas,
inclusive as que entrarem no futuro) e consultamos pelo nome da variável."""),
("code", """municipios = bd.municipios()
con.sql("SELECT count(*) AS linhas, count(idhm) AS com_idhm FROM municipios").df()"""),
("md", """## 3. Top 10 com piso de população

Mesma pergunta do notebook 02: maiores PIB per capita entre municípios com 100 mil+ habitantes."""),
("code", """con.sql(\"\"\"
SELECT name AS municipio, state AS uf, population AS populacao, income AS pib_pc
FROM municipios
WHERE population >= 100000 AND income IS NOT NULL
ORDER BY income DESC
LIMIT 10
\"\"\").df()"""),
("md", """## 4. Funções de janela: `RANK` e `PERCENT_RANK`

Uma função de janela calcula algo **olhando outras linhas** sem agrupar a tabela. `PARTITION BY state` reinicia a contagem em cada
UF. `QUALIFY` filtra pelo resultado da janela (equivale a um `WHERE` depois do cálculo)."""),
("code", """con.sql(\"\"\"
SELECT state AS uf, name AS municipio, population AS populacao, income AS pib_pc,
       RANK() OVER (PARTITION BY state ORDER BY income DESC) AS posicao_na_uf,
       RANK() OVER (ORDER BY income DESC)                     AS posicao_brasil
FROM municipios
WHERE income IS NOT NULL
QUALIFY posicao_na_uf = 1
ORDER BY pib_pc DESC
\"\"\").df()"""),
("code", """# PERCENT_RANK: 0 = menor valor, 1 = maior. Onde ficam as capitais de MT, SP e PI em empregos formais por habitante?
con.sql(\"\"\"
WITH base AS (
    SELECT name, state, vinculos_rais_2025 / population * 100 AS empregos_100hab
    FROM municipios
    WHERE population > 0 AND vinculos_rais_2025 IS NOT NULL
)
SELECT name AS municipio, state AS uf, empregos_100hab,
       round(100 * PERCENT_RANK() OVER (ORDER BY empregos_100hab), 1) AS percentil
FROM base
QUALIFY (name, state) IN (('Cuiabá', 'MT'), ('São Paulo', 'SP'), ('Teresina', 'PI'))
\"\"\").df()"""),
("md", """## 5. CTEs: agregação por UF com razão das somas e média ponderada

Uma CTE (`WITH nome AS (...)`) é uma subconsulta com nome, que deixa a lógica em etapas legíveis. Abaixo, a mesma tabela do
notebook 03:

* PIB per capita da UF = `sum(gdp) / sum(population)` (razão das somas);
* IDHM ponderado = `sum(idhm * pop) / sum(pop)`, só onde há IDHM (o `FILTER` garante que o denominador use os mesmos municípios)."""),
("code", """por_uf = con.sql(\"\"\"
WITH agregado AS (
    SELECT state AS uf,
           count(*)                                         AS municipios,
           sum(population)                                  AS populacao,
           sum(gdp) / sum(population)                       AS pib_pc_razao_das_somas,
           avg(income)                                      AS pib_pc_media_simples,
           sum(idhm * pop_censo2022) FILTER (WHERE idhm IS NOT NULL)
             / sum(pop_censo2022) FILTER (WHERE idhm IS NOT NULL) AS idhm_ponderado,
           avg(idhm)                                        AS idhm_media_simples
    FROM municipios
    GROUP BY state
)
SELECT *, RANK() OVER (ORDER BY pib_pc_razao_das_somas DESC) AS posicao_pib_pc
FROM agregado
ORDER BY posicao_pib_pc
\"\"\").df()
por_uf.head(10)"""),
("code", """# Conferindo SQL x pandas: o resultado tem de ser o mesmo do notebook 03
pandas_uf = municipios.groupby("state").apply(lambda g: g["gdp"].sum() / g["population"].sum())
diferenca = (por_uf.set_index("uf")["pib_pc_razao_das_somas"] - pandas_uf).abs().max()
print("maior diferença entre SQL e pandas:", diferenca)
assert diferenca < 1e-6"""),
("md", """## 6. Participação no total com `SUM() OVER ()`

Uma janela sem `PARTITION BY` enxerga a tabela inteira, o que é ótimo para calcular **% do total** numa linha só."""),
("code", """con.sql(\"\"\"
WITH reg AS (
    SELECT CASE left(geoid, 1) WHEN '1' THEN 'Norte' WHEN '2' THEN 'Nordeste' WHEN '3' THEN 'Sudeste'
                               WHEN '4' THEN 'Sul' ELSE 'Centro-Oeste' END AS regiao,
           sum(population) AS pop, sum(gdp) AS pib, sum(exportacoes_2025) AS exp
    FROM municipios GROUP BY ALL
)
SELECT regiao,
       round(100 * pop / sum(pop) OVER (), 1) AS pct_populacao,
       round(100 * pib / sum(pib) OVER (), 1) AS pct_pib,
       round(100 * exp / sum(exp) OVER (), 1) AS pct_exportacoes
FROM reg ORDER BY pct_pib DESC
\"\"\").df()"""),
("md", """## 7. Concentração: quantos municípios fazem metade do PIB?

Uma soma acumulada (`SUM() OVER (ORDER BY ...)`) responde perguntas de concentração."""),
("code", """con.sql(\"\"\"
WITH ordenado AS (
    SELECT name, state, gdp,
           ROW_NUMBER() OVER (ORDER BY gdp DESC)                        AS n,
           SUM(gdp) OVER (ORDER BY gdp DESC) / SUM(gdp) OVER ()         AS pct_acumulado
    FROM municipios WHERE gdp IS NOT NULL
)
SELECT min(n) FILTER (WHERE pct_acumulado >= 0.25) AS municipios_para_25pct,
       min(n) FILTER (WHERE pct_acumulado >= 0.50) AS municipios_para_50pct,
       min(n) FILTER (WHERE pct_acumulado >= 0.75) AS municipios_para_75pct,
       count(*) AS total_municipios
FROM ordenado
\"\"\").df()"""),
("md", """## 8. Salvando em Parquet

Parquet é um formato colunar, comprimido e tipado, muito mais leve que JSON para análise. Com DuckDB é uma linha:

```sql
COPY (SELECT * FROM municipios) TO 'municipios.parquet' (FORMAT parquet);
```

## Resumo

* DuckDB consulta JSON, CSV, Parquet e DataFrames com SQL;
* `list_position(cols, 'nome')` deixa a leitura do JSON robusta a colunas novas;
* janelas (`RANK`, `PERCENT_RANK`, `SUM() OVER`) e CTEs resolvem rankings, percentis e participações;
* confira o SQL contra o pandas: os números têm de bater.

Próximo: **05_mapas.ipynb**."""),
]

# ---------------------------------------------------------------------------
NB["05_mapas.ipynb"] = [
("md", """# 05 · Mapas coropléticos com geopandas

Um mapa **coroplético** pinta cada área (município ou UF) com uma cor proporcional ao valor de um indicador. Vamos:

1. obter a malha municipal (os contornos dos municípios);
2. juntar a malha com a tabela do brasilciv pelo código IBGE;
3. desenhar mapas com classes por quantis e uma rampa de uma só cor (claro = menor, escuro = maior);
4. agregar por UF para fugir da armadilha da área.

**Malha usada.** O repositório não guarda a malha (é grande). O notebook procura uma cópia local e, se não achar, baixa a malha
municipal em GeoJSON do repositório público [tbrugz/geodata-br](https://github.com/tbrugz/geodata-br) (derivada da malha do IBGE
de 2010, ~22 MB). A malha oficial mais recente está no [portal de malhas do IBGE](https://www.ibge.gov.br/geociencias/organizacao-do-territorio/malhas-territoriais/15774-malhas.html);
com o pacote [`geobr`](https://github.com/ipeaGIT/geobr) basta `geobr.read_municipality(year=2022)`."""),
("code", SETUP),
("code", """import geopandas as gpd
from pathlib import Path
import urllib.request

CACHE = Path("_cache"); CACHE.mkdir(exist_ok=True)
URL_MALHA = "https://raw.githubusercontent.com/tbrugz/geodata-br/master/geojson/geojs-100-mun.json"
candidatas = [Path("../raw_ambiente/malha_municipios_2025.geojson"), Path("../raw/municipios.geojson"), CACHE / "geojs-100-mun.json"]
arquivo = next((p for p in candidatas if p.exists()), None)
if arquivo is None:
    arquivo = CACHE / "geojs-100-mun.json"
    print("baixando a malha...")
    urllib.request.urlretrieve(URL_MALHA, arquivo)
malha = gpd.read_file(arquivo)
print(arquivo.name, "->", len(malha), "polígonos;", "colunas:", list(malha.columns))"""),
("md", """Cada malha tem seu próprio nome para a coluna do código IBGE (`CD_MUN` no IBGE, `id` no geodata-br). Padronizamos para `geoid`
(texto, 7 dígitos), **simplificamos** os contornos (o mapa nacional não precisa de precisão de metros, e isso deixa tudo mais
rápido) e projetamos na **SIRGAS 2000 / Brazil Polyconic** (EPSG:5880), projeção usada pelo IBGE para o país inteiro."""),
("code", """col_codigo = next(c for c in ["CD_MUN", "code_muni", "id"] if c in malha.columns)
malha = malha[[col_codigo, "geometry"]].rename(columns={col_codigo: "geoid"})
malha["geoid"] = malha["geoid"].astype(str).str[:7]
malha = malha.to_crs(5880)
malha_detalhada = malha.copy()                         # guardamos a versão completa para juntar UFs depois
malha["geometry"] = malha.geometry.simplify(1500)     # tolerância de 1,5 km
mapa = malha.merge(df, on="geoid", how="left", validate="one_to_one")

# Conferir o join: quem ficou sem par?
sem_dado = mapa[mapa["name"].isna()]
fora_da_malha = df[~df["geoid"].isin(malha["geoid"])][["geoid", "name", "state"]]
print("polígonos sem linha na tabela:", len(sem_dado))
print("municípios da tabela sem polígono:", len(fora_da_malha))
fora_da_malha.head(10)"""),
("md", """Municípios sem polígono são, em geral, os criados depois da edição da malha (com a malha de 2010 do geodata-br, por exemplo, faltam
os instalados depois de 2010). Eles somem do mapa, mas continuam nas tabelas. Já polígonos sem linha na tabela costumam ser as
"áreas operacionais" das lagoas dos Patos e Mirim (RS), que a malha do IBGE traz com código próprio mas não são municípios.
Sempre confira o join antes de desenhar."""),
("md", """## 1. Uma função de mapa coroplético

Classificamos em **quantis** (cada cor com o mesmo número de municípios). Isso evita que poucos valores extremos "apaguem" o mapa,
mas a legenda precisa mostrar os limites de cada classe."""),
("code", """from matplotlib.patches import Patch

def coropletico(gdf, coluna, titulo, unidade, k=5, casas=0, ax=None):
    dados = gdf[coluna]
    classes, limites = pd.qcut(dados, k, retbins=True, labels=False, duplicates="drop")
    n = len(limites) - 1
    cores = [bd.RAMPA_AZUL[round(i * (len(bd.RAMPA_AZUL) - 1) / max(n - 1, 1))] for i in range(n)]
    if ax is None:
        fig, ax = plt.subplots(figsize=(7.5, 7.5))
    sem = classes.isna()
    gdf[sem].plot(ax=ax, color="#eeeeee", edgecolor="none")
    gdf[~sem].plot(ax=ax, color=[cores[int(c)] for c in classes[~sem]], edgecolor="none")
    ax.set_axis_off()
    ax.set_title(titulo)
    rotulos = [f"{bd.fmt_br(limites[i], casas)} a {bd.fmt_br(limites[i + 1], casas)}" for i in range(n)]
    alca = [Patch(color=c, label=r) for c, r in zip(cores, rotulos)]
    if sem.any():
        alca.append(Patch(color="#eeeeee", label="sem dado"))
    ax.legend(handles=alca, title=unidade, loc="lower left", fontsize=8, title_fontsize=8.5)
    return ax"""),
("code", """mapa["bf_por_100hab"] = mapa["bf_familias"] / mapa["population"] * 100
coropletico(mapa, "bf_por_100hab", "Famílias no Bolsa Família por 100 habitantes (dez/2026)", "famílias por 100 hab. (quintis)", casas=1);"""),
("code", """coropletico(mapa, "income", "PIB per capita (PIB 2023 ÷ população estimada 2026)", "R$ por habitante (quintis)");"""),
("md", """## 2. A armadilha da área

No mapa municipal, os enormes municípios da Amazônia ocupam boa parte da área do desenho, enquanto metrópoles com milhões de
pessoas viram pontinhos. O olho lê **área**, não população. Duas saídas descritivas simples:

* agregar por **UF** (com a razão das somas, como no notebook 03);
* mostrar, ao lado do mapa, uma tabela ou gráfico de barras com os números."""),
("code", """# juntamos a partir da malha detalhada e só depois simplificamos (simplificar antes deixa frestas entre municípios)
ufs = (malha_detalhada.merge(df[["geoid", "state", "population", "bf_familias", "gdp"]], on="geoid")
       .dissolve(by="state", aggfunc={"population": "sum", "bf_familias": "sum", "gdp": "sum"}))
ufs["geometry"] = ufs.geometry.buffer(300).buffer(-300).simplify(3000)   # o buffer fecha frestas finas entre polígonos vizinhos
ufs["bf_por_100hab"] = ufs["bf_familias"] / ufs["population"] * 100
ufs["pib_pc"] = ufs["gdp"] / ufs["population"]
fig, axes = plt.subplots(1, 2, figsize=(11, 5.8))
coropletico(ufs, "bf_por_100hab", "Bolsa Família por UF (dez/2026)", "famílias por 100 hab.", casas=1, ax=axes[0])
coropletico(ufs, "pib_pc", "PIB per capita por UF (razão das somas)", "R$ por habitante", ax=axes[1])
fig.tight_layout()"""),
("md", """Os dois mapas mostram o mesmo padrão regional em direções opostas: onde o PIB per capita é menor, a proporção de famílias no
Bolsa Família é maior. Isso é uma **descrição** de padrões geográficos; o mapa sozinho não diz por que eles existem.

## 3. Zoom em uma UF

Basta filtrar a GeoDataFrame. Abaixo, Mato Grosso, com o mesmo indicador de empregos formais por habitante."""),
("code", """mt = mapa[mapa["state"] == "MT"].copy()
mt["empregos_100hab"] = mt["vinculos_rais_2025"] / mt["population"] * 100
coropletico(mt, "empregos_100hab", "Mato Grosso: empregos formais por 100 habitantes (RAIS 2025)", "vínculos por 100 hab. (quintis)", casas=1);
# o polígono cinza ("sem dado") é Boa Esperança do Norte, instalado em 2025, ainda sem estimativa de população na tabela"""),
("md", """## Resumo

* confira o join entre malha e tabela (`validate=`, contagem de sem-par) antes de desenhar;
* use projeção adequada (EPSG:5880) e simplifique a geometria;
* classes por quantis + rampa de uma cor + legenda com limites;
* lembre que o mapa municipal exagera a área: agregue por UF ou mostre os números ao lado."""),
]


def build(nome, celulas):
    nb = nbf.v4.new_notebook()
    nb.metadata["kernelspec"] = {"name": "python3", "display_name": "Python 3", "language": "python"}
    nb.metadata["language_info"] = {"name": "python"}
    nb.cells = [nbf.v4.new_markdown_cell(src) if tipo == "md" else nbf.v4.new_code_cell(src) for tipo, src in celulas]
    caminho = HERE / nome
    nbf.write(nb, caminho)
    return caminho


if __name__ == "__main__":
    so = set(sys.argv[1:])
    for nome, celulas in NB.items():
        if so and not any(s in nome for s in so):
            continue
        caminho = build(nome, celulas)
        print("executando", nome, flush=True)
        subprocess.run([sys.executable, "-m", "jupyter", "nbconvert", "--to", "notebook", "--execute", "--inplace",
                        "--ExecutePreprocessor.timeout=900", str(caminho)], check=True, cwd=HERE)
