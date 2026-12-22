# Guia dos dados

O que existe em `web/data/` e onde procurar cada coisa. O formato campo a campo está em [DATA_CONTRACTS.md](DATA_CONTRACTS.md).

Hoje são <!--n:municipios-->5.571<!--/n--> municípios, <!--n:indicadores-->230<!--/n--> indicadores por município, <!--n:lentes-->145<!--/n--> lentes
em <!--n:temas-->18<!--/n--> temas e <!--n:fontes-->94<!--/n--> fontes.

## Convenções

- Reais correntes do ano do dado, salvo quando o rótulo diz outra coisa. Só a linha do tempo do PIB está corrigida pela inflação.
- Percentual é guardado como fração (0,27 = 27%).
- Vazio (`null`) quer dizer "sem dado", nunca zero.
- O município é identificado pelo código do IBGE com 7 dígitos (`geoid`).

## Onde está cada coisa

| Quero saber... | Veja |
|---|---|
| todas as fontes, com edição, licença e link | [catálogo](https://gleidisonjr.github.io/brasilciv/catalogo.html), lido de `sources.json` |
| todas as colunas da tabela de municípios | `counties.json` → `fields`, ou a [API](https://gleidisonjr.github.io/brasilciv/api/) |
| todas as lentes e o texto de cada uma | `lenses.json`, ou o menu de lentes do site |
| a fórmula de um indicador | [metodologia/](metodologia/), um documento por tema |
| o que cada passo do pipeline grava | `python -m pipeline_br list` |
| como a fonte foi baixada | `tools/coleta_*.py` e `pipeline_br/sources.py` |

## Arquivos

| Arquivo | Conteúdo |
|---|---|
| `world.json` | A grade de <!--n:grade_colunas-->109<!--/n--> × <!--n:grade_linhas-->127<!--/n--> hexágonos (<!--n:hexes-->5.254<!--/n--> no Brasil): dono, relevo, cobertura da terra, rios |
| `counties.json` | Uma linha por município, uma coluna por indicador, com a descrição de cada coluna |
| `lenses.json` | O valor de cada lente em cada hexágono, com cores, escala e fonte |
| `cities.json` | As <!--n:cidades-->246<!--/n--> cidades do mapa: <!--n:regioes-->72<!--/n--> regiões metropolitanas e aglomerações, mais municípios grandes fora delas |
| `states.json`, `nation.json` | Os mesmos números por UF e para o país |
| `resources.json` | <!--n:usinas-->319<!--/n--> usinas (ou grupos de usinas), lavouras, plataformas, refinarias e usinas de etanol |
| `infrastructure.json`, `power.json` | Rodovias, ferrovias, portos, aeroportos; linhas de transmissão e subestações |
| `wonders.json`, `territorios.json` | Parques, universidades e patrimônios; contornos de terras indígenas e unidades de conservação |
| `timeseries.json` | PIB por município e ano, 2002 a 2023, em reais de 2025 |
| `agro`, `comex`, `conjuntura`, `demografia`, `gasto`, `moradia`, `receitas`, `regional`, `trabalho` | O detalhe de cada painel, baixado só quando ele abre |
| `sources.json` | A bibliografia: órgão, edição, licença, arquivos com data, tamanho e sha256 |

## Do município para o hexágono

Cada hexágono tem uma malha de pontos a cada 4 km. Contando em que município cai cada ponto, sabe-se que parte do território de um
município está em cada hex, e os valores absolutos (população, PIB, empregos) são divididos nessa proporção. Taxas e médias não se
dividem: soma-se o numerador e o denominador em cada hex e só então se faz a conta.

A consequência é que o hex de Cuiabá mistura um pouco dos vizinhos. O valor exato de um município está sempre na ficha dele.
