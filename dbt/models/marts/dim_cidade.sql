select c.*, coalesce(n.n_municipios, 0) as n_municipios
from {{ ref('stg_web__cidades') }} c
left join (select id_cidade, count(*) as n_municipios from {{ ref('stg_web__cidades_municipios') }} group by 1) n
    using (id_cidade)
