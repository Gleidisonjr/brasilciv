# brasilciv — o Brasil como mapa de jogo de estratégia

**O Brasil real desenhado como um mapa 4X (estilo Civilization), feito só com dados públicos.**
Terreno em hexágonos a partir de relevo e cobertura da terra, cidades com "rendimentos" tirados do PIB municipal,
lentes que recolorem o país por indicador e usinas como recursos. Todo número tem fonte no Almanaque do app.

[English version](README.en.md) · Demo: **https://gleidisonjr.github.io/brasilciv/** · [Catálogo dos dados](https://gleidisonjr.github.io/brasilciv/catalogo.html) · Código: [github.com/Gleidisonjr/brasilciv](https://github.com/Gleidisonjr/brasilciv)

![Mapa hexagonal do Brasil com estandartes de cidades](docs/media/hero.jpg)

![Navegando pelo mapa](docs/media/brasilciv.gif)

> Fork do [usaciv](https://karpathy.ai/usaciv/) de Andrej Karpathy (código MIT). O frontend, a arte desenhada em
> código e a ideia são dele; este projeto troca os dados dos EUA pelos do Brasil, reescreve o pipeline de dados e
> traduz e adapta a interface.

## O que tem

- **Mapa**: 109×127 hexágonos de 25 km de raio (5.203 no Brasil), projeção Albers do IBGE, 27 unidades da federação,
  relevo do ETOPO1, cobertura da terra do MODIS separada por bioma, rios e represas, rodovias, ferrovias, portos e aeroportos.
- **Cidades**: 245 estandartes — 74 regiões metropolitanas, RIDEs e aglomerações urbanas do IBGE com 150 mil+ habitantes,
  mais municípios de 80 mil+ fora delas e todas as capitais.
- **Rendimentos** (barra superior, estandartes, relatórios com rankings): Comida = valor adicionado da agropecuária,
  Produção = indústria, Ouro = PIB, Comércio = serviços privados, Governo = administração pública. Em reais de 2021.
- **44 lentes** em 8 grupos: densidade, PIB per capita, IDHM, setores, clima, terra, dados recentes de 2023–2026 (IDEB,
  frota, RAIS 2025, Bolsa Família, rebanhos, leitos…), análises (tipos de município, LISA, crescimento) e a previsão do
  PIB 2026. A legenda é um histograma que filtra o mapa por faixa.
- **Pergunte ao mapa** 🔎: perguntas sobre os 5.564 municípios respondidas com SQL no próprio navegador (DuckDB-WASM,
  sem servidor e sem chave paga). 15 perguntas prontas em português ("10 municípios com mais bois por habitante",
  "renda do trabalho vs IDEB por estado", "IDEB acima do esperado para a renda"…), SQL editável, tabela, CSV e os
  municípios (ou estados) da resposta realçados no mapa. Modo IA opcional: a pessoa cola a própria chave (Claude ou
  OpenAI) e a pergunta vira SQL; a chave fica só no navegador.
- **Previsão do PIB municipal 2024–2026** 🔮: nowcast com validação temporal, métricas publicadas e lentes
  "PIB per capita previsto 2026" e "Crescimento previsto 2023–2026", marcadas como estimativa (detalhes abaixo).
- **Linha do tempo**: PIB de cada município de 2002 a 2023, em reais de 2025.
- **[Catálogo dos dados](web/catalogo.html)**: página estática com cada fonte (órgão, edição, licença, link oficial,
  arquivos com sha256) e as lentes e colunas que ela alimenta. 36 fontes hoje.
- **Atualização automática mensal**: um workflow do GitHub Actions coleta as fontes oficiais, refaz os dados e abre um PR.
- 🚧 Outras frentes em andamento (novas fontes municipais e melhorias de interface), integradas aos poucos.
- **Tela da cidade**: municípios membros, PIB por setor com especialização (×N vs. Brasil), usinas, cidades parecidas.
- **Recursos**: 136 usinas (hidrelétricas, nuclear, gás, carvão, óleo, biomassa, eólica, solar).
- **Almanaque**: metodologia, regras de cada classificação e todas as fontes com URL e checksum.

| Lente PIB per capita | Perfil econômico | Tela da cidade |
|---|---|---|
| ![](docs/media/lente-pib-per-capita.jpg) | ![](docs/media/lente-perfil-economico.jpg) | ![](docs/media/tela-da-cidade.jpg) |

## Previsão (nowcast) do PIB municipal 2024–2026

O IBGE publica o PIB dos Municípios com dois anos de atraso: em dezembro de 2026 o último ano é 2023. O passo
[`pipeline_br/previsao_br.py`](pipeline_br/previsao_br.py) (notebook [`analysis/05_previsao_pib.ipynb`](analysis/05_previsao_pib.ipynb))
estima 2024, 2025 e 2026 para os 5.570 municípios:

- **Alvo**: crescimento real do PIB do município (R$ de 2025, IPCA) entre t e t+h, *menos* o crescimento do Brasil.
  O crescimento do país vem das Contas Nacionais Trimestrais (2024 e 2025 fechados, 2026 pelo acumulado até o 3º
  trimestre): +3,1%, +3,6% e +2,4% reais, **+9,4% de 2023 a 2026**. O modelo só explica o desvio local.
- **Variáveis**: trajetória recente, volatilidade, PIB per capita, pesos setoriais, variação da população (estimativas do
  IBGE 2024–2026), termo *shift-share* (setores × crescimento setorial do país) e UF.
- **Modelo**: gradient boosting (scikit-learn, perda absoluta), comparado com Ridge e dois modelos ingênuos; previsões
  encolhidas em direção a "cresce igual ao Brasil" e reconciliadas para somar o PIB nacional; intervalo de 80% por
  horizonte e porte do município.
- **Validação temporal** (treino só com o passado de cada ano-origem; fator de encolhimento escolhido em 2012–2016,
  métricas medidas em 2017–2020, que não participaram da escolha):

| Modelo | Erro mediano do PIB | Erro ponderado pelo PIB | Erro mediano a 3 anos |
|---|---|---|---|
| Ingênuo: cresce igual ao Brasil | 7,6% | 10,0% | 8,9% |
| Ridge | 7,5% | 10,4% | 8,9% |
| **Gradient boosting (usado)** | **7,3%** | **9,7%** | **8,6%** |

O ganho sobre o ingênuo é real, mas modesto (cerca de 3%): municípios pequenos oscilam muito (safra, royalties, usinas)
e nenhum indicador anual disponível antecipa esses saltos. O intervalo de 80% cobriu 77% dos casos no teste. As lentes
de previsão levam a nota "estimativa de modelo, não dado oficial".

## Dados via API e Python

Todos os indicadores municipais do mapa também saem como **API pública estática** (arquivos no GitHub Pages, sem
servidor nem chave), documentada em [gleidisonjr.github.io/brasilciv/api/](https://gleidisonjr.github.io/brasilciv/api/)
com especificação [OpenAPI 3.1](https://gleidisonjr.github.io/brasilciv/api/v1/openapi.json):

| Arquivo (base `https://gleidisonjr.github.io/brasilciv/api/v1/`) | Conteúdo |
|---|---|
| `index.json` | versão dos dados, data de geração, indicadores com unidade, ano, fonte e natureza (oficial, cálculo ou estimativa) |
| `indicadores/{id}.json` e `.csv` | valor de cada município |
| `municipios/{geoid}.json` | todos os indicadores de um município |
| `ufs/{UF}.json` | estatísticas descritivas dos municípios da UF |
| `brasilciv.parquet` | tabela longa consolidada (geoid, indicador, ano, valor, unidade, fonte) |

```bash
curl -s https://gleidisonjr.github.io/brasilciv/api/v1/indicadores/income.csv | head
```

E um pacote Python ([pacote/](pacote/README.md)) que lê a API com cache local por versão dos dados:

```python
# pip install "git+https://github.com/Gleidisonjr/brasilciv#subdirectory=pacote"
import brasilciv as bc
bc.indicadores()                  # catálogo
bc.indicador("pib_per_capita")    # DataFrame geoid, municipio, uf, valor (+ metadados em .attrs)
bc.municipio("5103403")           # Cuiabá
bc.uf("MT")                       # estatísticas dos municípios de MT
bc.fontes()                       # fontes oficiais e edições
```

A API é gerada pelo passo `api` (`pipeline_br/api_br.py`) direto de `web/data/counties.json`, sem lista fixa de
indicadores, e de novo a cada publicação do site. Regras de derivação (ano, natureza, somas por UF) e limitações em
[docs/metodologia/api.md](docs/metodologia/api.md).
## Notebooks didáticos: como usar os dados

A pasta [`notebooks/`](notebooks/) ensina a usar a tabela municipal do brasilciv com Python e SQL, só com análise
**descritiva** (sem modelos, previsão ou inferência causal). Cada notebook está salvo já executado, com textos em português:

| Notebook | O que ensina |
|---|---|
| [`01_comecando.ipynb`](notebooks/01_comecando.ipynb) | carregar `counties.json`, `lenses.json` e `sources.json` (local ou pela URL do site), dicionário de campos, fontes e edições, conferência com totais oficiais |
| [`02_rankings.ipynb`](notebooks/02_rankings.ipynb) | rankings nacionais e por UF (PIB per capita, IDHM, Bolsa Família, emprego, exportações), top/bottom e armadilhas (municípios minúsculos, total × per capita, PIB × renda, dados faltando) |
| [`03_comparando_ufs.ipynb`](notebooks/03_comparando_ufs.ipynb) | agregação por UF e região: razão das somas e média ponderada pela população (e por que não usar média simples) |
| [`04_sql_duckdb.ipynb`](notebooks/04_sql_duckdb.ipynb) | as mesmas perguntas em SQL com DuckDB, consultando o JSON direto; `RANK`, `PERCENT_RANK`, `SUM() OVER`, CTEs |
| [`05_mapas.ipynb`](notebooks/05_mapas.ipynb) | mapas coropléticos com geopandas (malha municipal, join pelo código IBGE, quantis, armadilha da área) |

Para refazer: `pip install pandas matplotlib duckdb geopandas nbconvert ipykernel` e `python notebooks/make_notebooks.py`
(gera e executa os cinco). As funções de apoio ficam em [`notebooks/brasilciv_dados.py`](notebooks/brasilciv_dados.py).

## Fontes de dados

São 36 fontes; a lista completa, sempre atualizada, está no [catálogo dos dados](web/catalogo.html) (lido de
`web/data/sources.json`). As fontes da base do mapa:

| Fonte | Publicador | Licença | Ano | Uso |
|---|---|---|---|---|
| PIB dos Municípios | IBGE (via composicao-pib-brasil) | Dados públicos | 2021 | Rendimentos, cidades, estados, lentes |
| Regiões Metropolitanas, RIDEs e Aglomerações Urbanas | IBGE | Dados públicos | 2021 | Cidades do mapa |
| Malha municipal | IBGE (via tbrugz/geodata-br) | Dados públicos | malha 2010 | Terra, estados, município de cada hex |
| Sedes municipais | kelvins/Municipios-Brasileiros | MIT | 2021 | Posição das cidades |
| IDHM | PNUD, Ipea e FJP | Dados públicos | Censo 2010 | Lente IDHM |
| Biomas | IBGE (via dasprado12/biomas_brasil) | Dados públicos | 1:5.000.000 | Cobertura da terra |
| ETOPO1 a 10' | NOAA NCEI (via g2e/etopo10) | Domínio público | 2009 | Relevo, mar |
| MODIS MCD12C1 (IGBP) 0,05° | NASA LP DAAC | Uso livre | 2019 | Cobertura da terra |
| Köppen-Geiger 1 km | Beck et al. 2018 | CC BY 4.0 | 1980–2016 | Lente de clima |
| Natural Earth 1:10m / 1:50m | Natural Earth | Domínio público | v5 | Vizinhos, rios, lagos, rodovias, ferrovias, portos, aeroportos |
| Global Power Plant Database | WRI | CC BY 4.0 | 2021 | Usinas |

Detalhes de cada arquivo em [docs/DADOS.md](docs/DADOS.md); método em [docs/METODOLOGIA.md](docs/METODOLOGIA.md).

## Arquitetura

```
fontes públicas (raw/) → pipeline Python (pipeline_br/) → JSON estáticos (web/data/) → site estático (web/, ES modules + Canvas 2D)
```

Diagrama completo em [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). O site não tem framework, build nem servidor:
qualquer hospedagem estática serve (GitHub Pages, via `.github/workflows/pages.yml`).

## Como rodar

```bash
cd web && python3 -m http.server 8765    # abra http://127.0.0.1:8765
```

Os dados prontos já estão em `web/data/`. Para refazer a partir das fontes (arquivos em `raw/`, listados em `docs/DADOS.md`):

```bash
pip install -r requirements-br.txt
python -m pipeline_br fetch --official   # fontes para raw/ (cache por sha256)
python -m pipeline_br build              # todos os passos de pipeline_br/steps.py → web/data/
python -m pipeline_br build previsao     # um passo só (ex.: a previsão do PIB)
python -m pipeline_br check              # qualidade (0 FAIL) e: python -m pytest -q tests_br
```

Fontes oficiais que só respondem de servidores no Brasil ou do GitHub (SIDRA, gov.br, DATASUS) são coletadas no
GitHub Actions: `tools/coleta.py` e `tools/coleta_*.py`. O workflow mensal
[`.github/workflows/data.yml`](.github/workflows/data.yml) roda todas essas coletas, refaz os passos que têm entrada
disponível (`tools/build_disponivel.py`), roda qualidade e testes e abre um pull request com os dados novos. Os insumos
montados à mão uma vez (`raw_new/`, `raw_more/`) vão para o release `insumos` com `bash tools/insumos.sh`; sem ele, os
passos que dependem deles são pulados e os dados versionados continuam valendo.

### Engenharia de dados (dbt, Dagster, contratos, CI)

Os JSON de `web/data/` também viram um modelo dimensional testado em DuckDB com **dbt** (staging → intermediate →
marts: `dim_municipio`, `dim_uf`, `fct_indicador_municipio` em formato longo, `fct_usina`, `bridge_municipio_hex`),
orquestrado por **Dagster**, com **contratos Pandera** no `check` e **CI** em cada pull request.
Documentação do dbt com o grafo de linhagem: **[gleidisonjr.github.io/brasilciv/dbt/](https://gleidisonjr.github.io/brasilciv/dbt/)**
([web/dbt/](web/dbt/index.html)). Arquitetura e como rodar: [docs/ENGENHARIA.md](docs/ENGENHARIA.md).

```bash
pip install -r requirements-br.txt -r requirements-engenharia.txt
python -m pipeline_br dbt build                        # carga no DuckDB + dbt build (modelos e testes)
python -m pipeline_br dbt docs --publicar              # site de docs do dbt → web/dbt/
dagster definitions validate -m orquestracao.definitions
```

## O que mudou em relação ao usaciv

- Projeção Albers do IBGE (paralelos −2° e −22°) passada ao frontend em `world.json` → `projection.albers`.
- Pipeline novo em `pipeline_br/` (o original em `pipeline/` é o dos EUA e fica como referência; algumas funções dele são reutilizadas).
- Rendimentos medem valor em reais (não há ainda emprego por setor e município); Ciência virou Comércio e Cultura virou Governo.
- Cidades por região metropolitana (IBGE) em vez de CBSA; municípios no lugar de condados.
- Interface, formatos de número (R$, "mil", "mi", "bi") e Almanaque em português.
- Desligados por falta de dados do Brasil: conselheiros, cidadãos, distritos, militar, maravilhas e rotas de comércio.

## Limitações conhecidas

- População é a estimativa do IBGE para 2026 (Censo 2022 em colunas próprias); IDHM é de 2010.
- PIB de 2024–2026 é previsão de modelo (erro mediano de 8,6% a 3 anos no teste), não dado oficial. O "Pergunte ao mapa"
  baixa o DuckDB-WASM do jsDelivr na primeira consulta e usa a malha municipal de 2010 (5.564 municípios).
- PIB per capita não é renda: municípios com refinaria, mineração ou usina aparecem muito acima da renda dos moradores.
- O relevo usa ETOPO1 reamostrado a 10': serras estreitas (Serra do Mar) ficam suavizadas.
- O MODIS confunde pasto com savana; dentro da Amazônia e da Mata Atlântica campo/savana é tratado como pasto (heurística documentada).
- Algumas fontes vêm de espelhos no GitHub (não direto do IBGE); a malha municipal é a de 2010.
- Usinas do WRI refletem dados da ANEEL de cerca de 2019.

## Roadmap

1. ✅ Portfólio: README, documentação, GitHub Pages, mídia.
2. 🚧 Engenharia de dados: fontes oficiais (API SIDRA, Censo 2022), cache com proveniência, DuckDB, testes de qualidade, CI.
3. 🚧 Novos dados: emprego (RAIS), minas (ANM), petróleo e gás (ANP), lavouras (PAM), universidades e parques como maravilhas.
4. ✅ Análises: série temporal do PIB municipal com controle de tempo, clusters de municípios, autocorrelação espacial (LISA), convergência de renda.
5. ✅ IA e ciência de dados: "Pergunte ao mapa" (SQL no navegador + modo LLM opcional), previsão do PIB 2024–2026 com validação temporal.
6. ✅ Catálogo dos dados e atualização automática mensal (GitHub Actions + pull request).
7. 🚧 Em andamento: mais fontes municipais e melhorias de interface.

## Competências demonstradas

- **Engenharia de dados**: ingestão de fontes heterogêneas (CSV, XLS, GeoJSON, GeoTIFF, binário raster), proveniência
  com checksums, pipeline reprodutível, contratos de dados entre backend e frontend.
- **Análise de dados / economia**: agregação municipal → região → estado, quocientes locacionais, rankings, indicadores ponderados.
- **Geoespacial**: projeção equivalente, grade hexagonal, amostragem raster, point-in-polygon com STRtree, interseção de biomas.
- **Frontend de dados**: visualização em Canvas 2D, lentes com histograma interativo, i18n de um app existente.
- **Machine learning / previsão**: nowcast com validação temporal (rolling origin), comparação honesta com modelos
  ingênuos, encolhimento, reconciliação top-down com as Contas Nacionais, intervalos calibrados no passado.
- **SQL analítico e IA aplicada**: DuckDB-WASM no navegador, perguntas em linguagem natural → SQL por LLM com a chave do
  próprio usuário, sem backend.
- **DataOps**: coleta em GitHub Actions, build incremental conforme as entradas disponíveis, PR automático com relatório.

## Autor

Gleidison — [GitHub](https://github.com/Gleidisonjr) · [LinkedIn](https://www.linkedin.com/in/<seu-perfil>) *(preencher)*

Código sob licença MIT (ver [LICENSE](LICENSE)), mantendo o crédito a Andrej Karpathy pelo usaciv. Os dados seguem as
licenças das fontes listadas acima.
