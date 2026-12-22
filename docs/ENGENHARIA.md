# Engenharia de dados do brasilciv

Este documento descreve a camada de engenharia de dados que fica ao lado do pipeline Python (`pipeline_br/`): um
projeto **dbt** sobre **DuckDB**, a orquestração com **Dagster**, os **contratos de dados** com Pandera e a **CI** do
GitHub Actions. Nada aqui substitui o pipeline: `python -m pipeline_br build` continua gerando `web/data/`, e o site
continua lendo só esses JSON. A camada nova transforma os mesmos dados num modelo dimensional testado e documentado.

- Documentação do dbt (modelos, colunas, testes e grafo de linhagem): <https://gleidisonjr.github.io/brasilciv/dbt/>
- Projeto dbt: [`dbt/`](../dbt) · Orquestração: [`orquestracao/`](../orquestracao) ·
  Contratos: [`pipeline_br/contratos.py`](../pipeline_br/contratos.py) · CI: [`.github/workflows/ci.yml`](../.github/workflows/ci.yml)

## Arquitetura

```mermaid
flowchart LR
  subgraph fontes["Fontes oficiais"]
    ibge[IBGE, INEP, DATASUS,<br/>ANEEL, INPE, MTE, STN...]
  end
  subgraph actions["GitHub Actions"]
    coleta["tools/coleta_*.py<br/>(data.yml, mensal)"]
    ci["ci.yml<br/>(cada PR)"]
  end
  subgraph pipeline["pipeline_br (Python)"]
    raw[("raw/, raw_*/")]
    steps["passos de steps.py<br/>world → econ → um por tema → api"]
    web[("web/data/*.json<br/>(versionado)")]
    check["check<br/>qualidade + Pandera"]
  end
  subgraph dw["DuckDB data/warehouse/dbt.duckdb"]
    carga["dbt_carga.py<br/>esquemas web e bruto"]
    stg["staging<br/>stg_web__*, stg_bruto__*"]
    int["intermediate<br/>catálogo + formato longo"]
    marts["marts<br/>dim_*, fct_*, bridge_*"]
  end
  site["site (GitHub Pages)<br/>mapa, Dados, Pergunte"]
  docs["web/dbt/<br/>docs + linhagem"]
  dag["Dagster<br/>orquestracao/"]

  ibge --> coleta --> raw --> steps --> web --> site
  web --> check
  web --> carga
  raw -. opcional .-> carga
  carga --> stg --> int --> marts
  marts -. exposures .-> site
  marts --> docs
  dag -. orquestra .-> steps
  dag -. orquestra .-> carga
  dag -. dagster-dbt .-> marts
  ci -. valida .-> check
  ci -. dbt build .-> marts
```

O desenho é **ELT**: `pipeline_br/dbt_carga.py` só copia (E + L), sem regra de negócio, e toda transformação (T)
fica em SQL versionado, testado e documentado no dbt.

## Camadas

| camada | esquema | materialização | o que faz | exemplos |
|---|---|---|---|---|
| fontes | `web`, `bruto` | tabela (carga Python) | cópia fiel de `web/data/*.json` (sempre) e de `raw/` (opcional) | `web.municipios`, `bruto.raw_pib_municipal` |
| seeds | `referencia` | tabela | tabelas pequenas de referência, versionadas em CSV | `regioes`, `indicadores_referencia` |
| staging | `staging` | view | um modelo por fonte: tipos, nomes em português, nenhum join | `stg_web__municipios`, `stg_web__hexes` |
| intermediate | `intermediate` | view | regras reutilizáveis | `int_indicador_catalogo`, `int_indicador_municipio_longo` |
| marts | `marts` | tabela | modelo dimensional (estrela) para análise | `dim_municipio`, `fct_indicador_municipio` |

### Marts

| modelo | grão | chave | observação |
|---|---|---|---|
| `dim_municipio` | município | `cod_municipio` | 5.571 linhas; atributos descritivos (UF, região, cidade, área, perfil) |
| `dim_uf` | UF | `cod_uf` / `sigla` | 27 linhas, com a grande região (seed `regioes`) |
| `dim_indicador` | indicador | `indicador` | catálogo automático: todo campo numérico de `counties.json` |
| `dim_fonte` | fonte | `id_fonte` | `sources.json`: URL oficial, edição, licença |
| `dim_cidade` | cidade do mapa | `id_cidade` | RMs, aglomerações e municípios grandes isolados |
| `fct_indicador_municipio` | município × indicador | (`cod_municipio`, `indicador`) | formato longo: `ano`, `valor`, `fonte`, `natureza` |
| `fct_usina` | usina do mapa | `id_usina` | usinas da ANEEL com o corte de porte do site |
| `bridge_municipio_hex` | hex | `cell` | hex → município dominante (`world.json`) |
| `bridge_cidade_municipio` | cidade × município | par | composição das cidades |

Com `raw/` presente (máquina com o pipeline completo), a variável `com_brutos` liga também
`fct_pib_municipal_2021` (VAB por setor), `fct_usina_siga` (cadastro completo do SIGA),
`bridge_municipio_hex_pontos` (repartição de cada município pelos hexes), `dim_regiao_metropolitana` e
`bridge_municipio_rm`. Na CI e em clones sem `raw/` esses modelos ficam desligados e o resto roda igual.

### `fct_indicador_municipio` é genérico

Não existe lista fixa de indicadores. `int_indicador_catalogo` lê o `fields` de `counties.json` (já carregado em
`web.municipios_campos`) e considera indicador todo campo com formato diferente de `text`, menos os identificadores
da variável `campos_nao_indicadores` (hoje só `cell`). `int_indicador_municipio_longo` consulta esse catálogo na
compilação (`run_query`) e gera o `UNPIVOT` das colunas. Um passo novo do pipeline que acrescente um campo em
`counties.json` vira indicador no próximo `dbt build`, com testes, sem editar SQL.

Para cada indicador o catálogo deriva:

- **ano de referência**: do seed `indicadores_referencia`, se houver; senão o último ano (19xx/20xx) na chave;
  senão o do rótulo; senão nulo (campo sem ano declarado, como cobertura do solo). A coluna `origem_ano` diz de onde veio.
- **faixa esperada** (`minimo`, `maximo`): padrão `pct` em [0; 1] e demais formatos ≥ 0. Exceções só pelo seed, com
  justificativa obrigatória (ex.: participação no VAB pode ser negativa porque o IBGE publica VAB setorial negativo
  em alguns municípios; saldo do CAGED pode ser negativo).
- **natureza**: `dado oficial` (publicado por órgão público, ou derivado direto dele) ou `estimativa do projeto`
  (fontes `*brasilciv*`). Hoje o site não publica nenhuma estimativa de modelo; a regra fica para que, se um dia houver, ela
  nunca apareça como dado.

## Testes

`dbt build` roda modelos e testes na ordem do grafo; um teste com erro interrompe os modelos que dependem dele.
São cerca de 120 testes (o número cresce sozinho com os indicadores):

| tipo | onde | exemplos |
|---|---|---|
| `not_null`, `unique` | chaves de todas as camadas | `dim_municipio.cod_municipio`, `stg_web__fontes.id_fonte` |
| `relationships` | integridade referencial | fato → `dim_municipio`, `dim_indicador`, `dim_fonte`; município → UF; lente → fonte |
| `accepted_values` | domínios fechados | região, formato do campo, `sentido`, tipo de usina, natureza |
| `dbt_utils.accepted_range` | faixas | população > 0, área > 0, IDHM em [0; 1], potência > 0, ano em [2000; 2030] |
| `dbt_utils.unique_combination_of_columns` | grão | (`cod_municipio`, `indicador`) no fato |
| `dbt_utils.expression_is_true` | formato | código IBGE `^[1-5][0-9]{6}$` |
| `contagem_de_linhas` (genérico próprio) | cardinalidade | 5.571 municípios, 27 UFs |
| `dentro_da_faixa_do_indicador` (genérico próprio) | faixa por indicador | todo valor do fato dentro de `minimo`/`maximo` do catálogo (percentuais em [0; 1]) |
| singulares (`dbt/tests/`) | regras de negócio | população dos municípios = população da UF (±0,5%); PIB 2021 somado = R$ 9,012 tri do IBGE (±1%, com `raw/`) |

Avisos conhecidos (severidade `warn`, não quebram o build): Boa Esperança do Norte (MT, 5101837, instalado em 2025)
tem população, mas vários indicadores ficam vazios, porque as bases são anteriores à instalação. Vazio não é zero.

### Contratos de dados (Pandera)

`pipeline_br/contratos.py` transforma `docs/DATA_CONTRACTS.md` em código: os JSON de `web/data/` são achatados em
DataFrames e validados com schemas Pandera (`lazy=True`, todas as violações de uma vez). Rodam dentro de
`python -m pipeline_br check` (seção "contratos (Pandera)"), então qualquer passo novo que grave um JSON fora do
contrato gera FAIL antes de chegar ao site.

| arquivo | contrato |
|---|---|
| `counties.json` (`rows`) | 5.571 linhas; `geoid` único com 7 dígitos e UF existente; `state` entre as 27 UFs; população e área > 0 |
| `counties.json` (`fields`) | chave única em snake_case; formato e sentido em domínios fechados; fonte registrada em `sources.json`; as 3 primeiras colunas são `geoid, name, state` |
| `lenses.json` | id único; grupo existente; formato, escala e sentido válidos; fonte registrada; um valor por hex; escala log com domínio > 0 |
| `sources.json` | id único; título, publicador, licença, edição e descrição preenchidos; página com URL |
| `cities.json` | id único; população > 0; hex válido; ao menos um município; UFs válidas; ranks únicos |

As faixas por indicador ficam no dbt (que conhece as exceções justificadas); o Pandera cuida da estrutura.

## Orquestração (Dagster)

`orquestracao/definitions.py` define o grafo de assets:

- `pipeline/<passo>`: um asset por passo de `pipeline_br/steps.py`, rodado como processo separado (igual ao CLI). A
  ordem de `steps.py` é a dependência (cada passo depende do anterior), então passos novos entram sem editar o Dagster.
- `web/<tabela>` e `bruto/<tabela>`: a carga do DuckDB (um `multi_asset`), depois do último passo.
- modelos, seeds e testes do dbt via `dagster-dbt`, ligados às tabelas carregadas pelas sources do dbt.
- `qualidade`: `python -m pipeline_br check`.
- jobs `atualizacao_completa` e `so_dbt`; schedule `mensal` (dia 3, 07:17 UTC, depois da coleta do `data.yml`).

## CI

`.github/workflows/ci.yml` roda em cada pull request e em push na `main`:

1. `python -m pipeline_br check --sem-raw`: contratos Pandera e verificações de `web/data` (sem `raw/` na CI, arquivo-fonte ausente vira NOTE);
2. `python -m pytest -q tests_br`;
3. `python -m pipeline_br dbt build --sem-brutos`: carga de `web/data` no DuckDB + todos os modelos e testes;
4. `python -m pipeline_br dbt docs --sem-brutos` e `dagster definitions validate`;
5. relatório de qualidade e docs do dbt como artefato do run.

## Como rodar

```bash
pip install -r requirements-br.txt -r requirements-engenharia.txt

python -m pipeline_br dbt carga                 # só a carga (web/data e, se houver, raw/) no DuckDB
python -m pipeline_br dbt build                 # carga + dbt build (modelos e testes)
python -m pipeline_br dbt build --sem-brutos    # igual à CI, ignorando raw/
python -m pipeline_br dbt tudo --publicar       # build + docs, copiando o site de docs para web/dbt/
python -m pipeline_br check                     # qualidade + contratos Pandera

# dbt direto (dentro de dbt/), depois de uma carga:
cd dbt && export DBT_PROFILES_DIR=$PWD BRASILCIV_DUCKDB=$PWD/../data/warehouse/dbt.duckdb
dbt deps && dbt build --select fct_indicador_municipio+ && dbt docs serve

# Dagster
dagster definitions validate -m orquestracao.definitions
dagster asset materialize -m orquestracao.definitions --select 'group:carga or key:"staging/stg_web__campos"'
dagster dev -m orquestracao.definitions          # interface em http://localhost:3000
```

Consulta de exemplo no DuckDB (`duckdb data/warehouse/dbt.duckdb`):

```sql
-- IDEB 2023 médio ponderado pela população, por região, só com dado oficial
select d.regiao, sum(i.valor * p.valor) / sum(p.valor) as ideb_ponderado
from marts.fct_indicador_municipio i
join marts.fct_indicador_municipio p on p.cod_municipio = i.cod_municipio and p.indicador = 'population'
join marts.dim_municipio d on d.cod_municipio = i.cod_municipio
where i.indicador = 'ideb_2023' and i.natureza = 'dado oficial'
group by 1 order by 2 desc;
```

## Como acrescentar dados

1. Grave o campo novo em `counties.json` pelo passo do pipeline (com `source` registrado em `sources.json`).
2. Rode `python -m pipeline_br dbt build`. O campo vira indicador, com ano tirado da chave ou do rótulo e faixa padrão.
3. Se o ano não estiver na chave nem no rótulo, ou se o valor puder sair da faixa padrão por um motivo real, acrescente
   uma linha em `dbt/seeds/indicadores_referencia.csv` com a justificativa.
4. Tabelas novas (fora de `counties.json`): carga em `dbt_carga.py`, source em `_web__sources.yml`, modelo `stg_web__*`
   e, se for o caso, um mart com testes e uma exposure.

## O que os testes já pegaram

Montar o catálogo e os testes revelou erros de metadado em `counties.json`, corrigidos depois na origem: o rótulo do PIB dizia 2021
quando o valor já era o de 2023, e colunas do Censo 2022 e da RAIS apareciam com a fonte do PIB. É um bom exemplo do que um
catálogo testado serve para achar: o número estava certo, a etiqueta não. Particularidades que continuam valendo (como o ano da
população usada em cada razão) ficam nas observações do seed `indicadores_referencia` e na `dim_indicador`.
