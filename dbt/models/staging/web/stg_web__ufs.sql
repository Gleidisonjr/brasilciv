select
    cod_uf,
    sigla,
    nome,
    cast(substr(cod_uf, 1, 1) as integer) as cod_regiao,
    cast(populacao as double)  as populacao,
    cast(pib as double)        as pib,
    idhm_2010
from {{ source('web', 'ufs') }}
