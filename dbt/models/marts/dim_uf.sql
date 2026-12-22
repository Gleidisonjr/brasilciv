select
    u.cod_uf,
    u.sigla,
    u.nome,
    r.regiao,
    r.sigla_regiao,
    u.idhm_2010
from {{ ref('stg_web__ufs') }} u
left join {{ ref('regioes') }} r on r.cod_regiao = u.cod_regiao
