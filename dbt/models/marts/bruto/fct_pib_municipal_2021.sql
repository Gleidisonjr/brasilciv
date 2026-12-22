select
    cod_municipio, ano, pib, vab_agro, vab_industria, vab_servicos, vab_adm_publica, impostos, populacao,
    pib / nullif(populacao, 0)                                       as pib_per_capita,
    vab_agro + vab_industria + vab_servicos + vab_adm_publica        as vab_total,
    vab_negativo
from {{ ref('stg_bruto__pib_municipal') }}
