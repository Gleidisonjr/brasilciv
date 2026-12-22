-- depends_on: {{ ref('int_indicador_catalogo') }}
-- depends_on: {{ ref('stg_web__municipios') }}
-- counties.json em formato longo: uma linha por (município, indicador) com valor não nulo. As colunas são lidas do
-- catálogo em tempo de compilação (run_query), então indicadores novos entram sem editar este arquivo.
{%- set indicadores = [] -%}
{%- if execute -%}
    {%- set res = run_query("select indicador from " ~ ref('int_indicador_catalogo') ~ " order by ordem") -%}
    {%- set indicadores = res.columns[0].values() -%}
{%- endif %}
{%- if indicadores | length == 0 %}
select cast(null as varchar) as cod_municipio, cast(null as varchar) as indicador, cast(null as double) as valor
where false
{%- else %}
with largo as (
    select
        cod_municipio
        {%- for c in indicadores %},
        cast({{ adapter.quote(c) }} as double) as {{ adapter.quote(c) }}
        {%- endfor %}
    from {{ ref('stg_web__municipios') }}
)
unpivot largo
on {% for c in indicadores %}{{ adapter.quote(c) }}{% if not loop.last %}, {% endif %}{% endfor %}
into name indicador value valor
{%- endif %}
