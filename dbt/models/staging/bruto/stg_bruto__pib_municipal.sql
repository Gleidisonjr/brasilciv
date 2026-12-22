select
    lpad(cast(cod as varchar), 7, '0')          as cod_municipio,
    regexp_replace(nome, ' - [A-Z]{2}$', '')    as nome,
    cast(ano as integer)                        as ano,
    cast(pib as double) * 1000                  as pib,
    cast(vab_agro as double) * 1000             as vab_agro,
    cast(vab_industria as double) * 1000        as vab_industria,
    cast(vab_servicos as double) * 1000         as vab_servicos,
    cast(vab_adm_publica as double) * 1000      as vab_adm_publica,
    cast(impostos as double) * 1000             as impostos,
    cast(populacao as double)                   as populacao,
    cast(vab_negativo as boolean)               as vab_negativo
from {{ source('bruto', 'raw_pib_municipal') }}
