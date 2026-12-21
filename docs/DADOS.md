# Dicionário de dados

Formato detalhado de cada arquivo (herdado do usaciv, com as adaptações do Brasil): [DATA_CONTRACTS.md](DATA_CONTRACTS.md).
Valores em reais correntes (R$, não milhares); frações entre 0 e 1; `null` = sem dado.

## Arquivos em `web/data/`

| Arquivo | Tamanho | Gerado por | Conteúdo |
|---|---|---|---|
| `world.json` | ~840 kB | `world_br.py` | Grade 109×127 (raio 25 km), projeção (`projection.albers`), por hex: `owner` (estado, −1 água, −2 exterior), `county` (município), `elev`, `elev_max`, `water`, `relief`, `cover`, `pct` (floresta, lavoura, pasto, campo, arbustos, área úmida, urbano), tabelas de regras, estados, municípios e rios |
| `cities.json` | ~245 kB | `econ_br.py` | 245 cidades: id (código da RM ou do município), nome, região completa, UFs, posição, hex, população, rendimentos, PIB e PIB por setor, IDHM, municípios membros, pegada no mapa, posições no ranking, cidades parecidas |
| `states.json` | ~31 kB | `econ_br.py` | 27 UFs com o mesmo perfil econômico, posições, âncora do rótulo, uso da terra e MW das usinas mapeadas |
| `nation.json` | ~2 kB | `econ_br.py` | Totais do Brasil, definição dos 5 rendimentos e nomes dos setores |
| `lenses.json` | ~820 kB | `econ_br.py` | 12 lentes com valor por hex, rampa de cor, domínio (percentis 2–98), fonte e ressalva |
| `counties.json` | ~840 kB | `econ_br.py` | 5.564 municípios em colunas: população, área, densidade, PIB, PIB per capita, IDHM, peso dos setores, perfil, uso da terra, cidade, hex |
| `resources.json` | ~24 kB | `econ_br.py` | 136 usinas em 8 tipos (limite mínimo de MW por tipo) e resumos por UF |
| `infrastructure.json` | ~45 kB | `infra_br.py` | 1.377 ligações de rodovia, 441 de ferrovia, 20 portos, 33 aeroportos |
| `sources.json` | ~9 kB | `econ_br.py` | Bibliografia do Almanaque: fonte, licença, ano, uso, arquivos com URL, data, bytes e sha256 |

## Lentes

| id | Nome | Formato | Fonte | Agregação no hex |
|---|---|---|---|---|
| `density` | População | hab./km², log | IBGE PIB 2021 | população dos municípios × parcela da área ÷ área |
| `income` | PIB per capita | R$, log | IBGE PIB 2021 | PIB ÷ população somados no hex |
| `idhm` | IDHM | índice | Atlas/IDHM 2010 | média ponderada pela população |
| `agro_share`, `industry_share`, `services_share`, `government_share` | Peso de cada setor | % do VAB | IBGE PIB 2021 | VAB do setor ÷ VAB total no hex |
| `perfil` | Perfil econômico | categoria | composicao-pib-brasil | perfil do município de maior PIB no hex |
| `climate` | Clima (Köppen) | categoria | Beck et al. 2018 | grupo mais comum nos pontos do hex |
| `forest`, `farmland`, `developed` | Floresta, agropecuária, área urbana | % da área | MODIS MCD12C1 | parcela dos pontos de treliça |

## Fontes em `raw/`

| Arquivo | Fonte | URL |
|---|---|---|
| `pib_municipios_2021.csv`, `perfis_2021.csv` | IBGE PIB dos Municípios, via PedroHM45/composicao-pib-brasil | raw.githubusercontent.com/PedroHM45/composicao-pib-brasil/main/data/processed/ |
| `Composicao_RMs_RIDEs_AglomUrbanas_2021_v2.xls` | IBGE | mesmo repositório, `data/raw/recortes/` |
| `municipios.geojson` | Malha IBGE, via tbrugz/geodata-br | raw.githubusercontent.com/tbrugz/geodata-br/master/geojson/geojs-100-mun.json |
| `mun.csv` | Sedes municipais, kelvins/Municipios-Brasileiros | raw.githubusercontent.com/kelvins/Municipios-Brasileiros/main/csv/municipios.csv |
| `ipea_idh.csv` | IDHM 2010, via GiroZS/analise-municipios | raw.githubusercontent.com/GiroZS/analise-municipios/main/ipea_idh.csv |
| `bioma_*.json` | Biomas IBGE, via dasprado12/biomas_brasil | raw.githubusercontent.com/dasprado12/biomas_brasil/main/ |
| `etopo10_bed_g_i2.bin` | ETOPO1 a 10', via g2e/etopo10 | raw.githubusercontent.com/g2e/etopo10/master/ |
| `MCD12C1_2019.tif` | MODIS IGBP, via JPL-Evapotranspiration-Algorithms/MCD12C1-2019-v006 | github.com/JPL-Evapotranspiration-Algorithms/MCD12C1-2019-v006 |
| `KG_simplified_uint8.tif` | Köppen-Geiger, via JPL-Evapotranspiration-Algorithms/koppengeiger | github.com/JPL-Evapotranspiration-Algorithms/koppengeiger |
| `ne_*.geojson`, `ne_10m_*.json` | Natural Earth | raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/ |
| `gppd.csv` | WRI Global Power Plant Database | raw.githubusercontent.com/wri/global-power-plant-database/master/output_database/ |

Os checksums sha256 de cada arquivo estão em `web/data/sources.json`.
