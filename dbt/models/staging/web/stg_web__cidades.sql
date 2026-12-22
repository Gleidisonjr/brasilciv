select
    id_cidade,
    nome,
    nome_completo,
    metropolitana,
    capital_federal,
    capital_estadual,
    ufs,
    cast(populacao as double)  as populacao,
    cast(pib as double)        as pib,
    idhm_2010,
    cast(cell as integer)      as cell,
    cast(rank_populacao as integer) as rank_populacao,
    cast(rank_pib as integer)  as rank_pib
from {{ source('web', 'cidades') }}
