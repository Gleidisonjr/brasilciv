# pipeline_br — o pipeline de dados do brasilciv

Transforma fontes públicas (IBGE, Ipea/PNUD, NOAA, NASA, ANEEL, Natural Earth) nos arquivos que o mapa carrega
(`web/data/*.json`) e num warehouse analítico em DuckDB. Python puro + DuckDB, sem serviços externos.

```bash
pip install -r requirements-br.txt
python -m pipeline_br all          # fetch → build → warehouse → check
python -m pytest -q tests_br       # testes
make fetch && make build && make check   # o mesmo, em partes
```

## Camadas e linhagem

```mermaid
flowchart LR
  subgraph Fontes
    IBGE[IBGE: PIB dos Municípios, malha, RMs, biomas]
    IPEA[PNUD/Ipea: IDHM]
    NOAA[NOAA: ETOPO1]
    NASA[NASA: MODIS IGBP]
    KG[Köppen-Geiger]
    ANEEL[ANEEL SIGA: usinas]
    NE[Natural Earth]
  end
  Fontes -->|fetch: sources.py<br/>cache + sha256 + manifest| RAW[(raw/)]
  RAW -->|world_br.py| WORLD[world.json<br/>grade, relevo, cobertura]
  RAW -->|econ_br.py| ECON[cities, states, nation,<br/>lenses, counties, resources, sources]
  RAW -->|infra_br.py| INFRA[infrastructure.json]
  WORLD --> ECON --> INFRA
  WORLD & ECON & INFRA --> WEB[(web/data/)]
  RAW -->|warehouse.py| STG[stg_* staging]
  WEB --> STG
  STG -->|sql/02_marts.sql| MARTS[dim_* · fct_* · bridge_* · vw_*]
  MARTS -->|COPY| PQ[(data/marts/*.parquet)]
  WEB --> QA{quality.py}
  MARTS --> QA
  RAW --> QA
```

| Camada | Onde | O quê |
|---|---|---|
| Registro de fontes | `sources.py` | id, arquivo, espelho, URL oficial (edição mais recente), licença, ano (`vintage`), sha256 |
| Bruto | `raw/` + `raw/manifest.json` | arquivos como publicados; o manifesto guarda url, sha256, bytes, ano e data de download |
| Build | `steps.py` → `world_br.py`, `econ_br.py`, `infra_br.py` | os arquivos do mapa, nos contratos de `docs/DATA_CONTRACTS.md` |
| Staging | `sql/01_staging.sql` (tabelas `stg_*`) | tipos, códigos IBGE com 7 dígitos, reais em vez de mil reais |
| Marts | `sql/02_marts.sql` | `dim_uf`, `dim_municipio`, `dim_regiao_metropolitana`, `dim_cidade`, `dim_hex`, `fct_pib_municipal`, `fct_usina`, `bridge_municipio_hex`, `bridge_municipio_rm`, `vw_uf_indicadores` |
| Qualidade | `quality.py`, `tests_br/` | integridade das fontes, contratos do web/data, chaves, totais nacionais contra o IBGE, atualidade |

## Comandos

| Comando | Faz |
|---|---|
| `python -m pipeline_br list` | fontes (com ano) e passos |
| `python -m pipeline_br fetch [ids] [--force] [--official]` | baixa para `raw/`; `--official` tenta antes as APIs do IBGE/NOAA na edição mais recente e cai no espelho se falhar |
| `python -m pipeline_br build [passos]` | roda os passos de `steps.py`, com tempo de cada um |
| `python -m pipeline_br warehouse` | `data/warehouse/brasilciv.duckdb` e `data/marts/*.parquet` |
| `python -m pipeline_br check [--strict]` | relatório PASS/NOTE/WARN/FAIL; sai com 1 em FAIL (ou WARN, com `--strict`) |

Variável `BRASILCIV_YEAR=2023` fixa o ano pedido às APIs oficiais (padrão: `last`, o mais recente publicado).

## Atualidade dos dados

Cada fonte tem um `vintage`. O `check` avisa (WARN) quando uma fonte não estrutural tem mais de 2 anos; relevo,
biomas, clima e sedes municipais são marcados `static` e não envelhecem. Hoje os avisos apontam o caminho de
atualização de cada fonte:

- **PIB dos Municípios**: o espelho é 2021; `fetch --official` pede ao SIDRA (tabela 5938, `p/last`) a edição mais
  nova, no mesmo layout. População do mesmo ano pela tabela 6579 (estimativas) ou 4709 (Censo 2022).
- **Malha municipal**: o mapa usa a de 2025 (5.571 municípios), de `raw_ambiente/`; o espelho de 2010 só entra se ela faltar.
- **RMs**: o IBGE republica a composição todo ano no geoftp.
- **Usinas**: ANEEL SIGA, atualizada todo dia na origem.
- **IDHM**: ainda do Censo 2010, até o Atlas publicar o de 2022.

Os buscadores oficiais (`sidra_pib_municipal`, `sidra_populacao`, `ibge_malha_municipios`, `ibge_rm_composicao`,
`noaa_etopo1`) foram escritos num ambiente sem acesso a `ibge.gov.br`/`noaa.gov` e **não foram testados**: a CI
(`.github/workflows/data.yml`) os roda todo mês e abre um PR quando os dados mudam.

## Acrescentar um passo

1. Escreva `pipeline_br/<nome>_br.py` que lê `raw/` (e, se precisar, `pipeline_br/_cache/world.pkl`) e grava em `web/data/`.
2. Registre as fontes novas em `sources.py` (com sha256 e `vintage`).
3. Acrescente um `Step` em `steps.py`.
4. Se o arquivo for novo, acrescente uma verificação em `quality.py` (senão ele aparece como NOTE).
