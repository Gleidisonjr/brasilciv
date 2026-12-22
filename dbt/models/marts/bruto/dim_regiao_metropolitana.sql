with m as (
    select r.tipo || r.cod_categoria as id_rm, r.tipo, r.nome_categoria as nome, r.cod_municipio
    from {{ ref('stg_bruto__rm') }} r
)
select id_rm, any_value(tipo) as tipo, any_value(nome) as nome, count(distinct cod_municipio) as n_municipios
from m group by id_rm
