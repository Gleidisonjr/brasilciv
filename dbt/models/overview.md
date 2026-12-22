{% docs __overview__ %}
# brasilciv — projeto dbt

Camada de transformação do [brasilciv](https://gleidisonjr.github.io/brasilciv/) (o Brasil como mapa de jogo de
estratégia, com dados oficiais por município).

**Fluxo**: `pipeline_br/` (passos Python) gera os JSON de `web/data/` → `pipeline_br/dbt_carga.py` copia os JSON
(esquema `web`) e, se houver, os arquivos brutos de `raw/` (esquema `bruto`) para o DuckDB → este projeto monta
**staging** (tipos e nomes) → **intermediate** (catálogo de indicadores e formato longo) → **marts** (modelo
dimensional testado).

**Marts principais**

| modelo | grão |
|---|---|
| `dim_municipio` | município (5.571) |
| `dim_uf` | UF (27) |
| `dim_indicador` | indicador (todo campo numérico de counties.json) |
| `fct_indicador_municipio` | município × indicador, com ano, valor, fonte e natureza |
| `fct_usina` | usina desenhada no mapa (ANEEL SIGA) |
| `bridge_municipio_hex` | hex → município dominante |

`fct_indicador_municipio` é **genérico**: um passo novo que acrescente um campo em `counties.json` vira indicador
no próximo build, sem editar SQL. Exceções de ano de referência e de faixa esperada ficam no seed
`indicadores_referencia`, sempre com justificativa.

**Natureza do dado**: `dado oficial` (publicado por órgão público, ou conta simples sobre ele). A categoria `estimativa
do projeto` existe no modelo, mas hoje nenhum indicador a usa: o site só traz análise descritiva.

Use o botão de linhagem (canto inferior direito) para ver o grafo completo. Documentação de arquitetura:
`docs/ENGENHARIA.md` no repositório.
{% enddocs %}
