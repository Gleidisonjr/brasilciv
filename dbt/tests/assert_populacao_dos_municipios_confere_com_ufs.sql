-- A soma da população dos municípios de cada UF (counties.json) tem de bater com a população da UF publicada em
-- states.json (tolerância de 0,5%): os dois arquivos saem do mesmo passo econ e não podem divergir.
with mun as (
    select d.uf, sum(f.valor) as pop_municipios
    from {{ ref('fct_indicador_municipio') }} f
    join {{ ref('dim_municipio') }} d using (cod_municipio)
    where f.indicador = 'population'
    group by d.uf
)
select u.sigla, u.populacao, m.pop_municipios
from {{ ref('stg_web__ufs') }} u
left join mun m on m.uf = u.sigla
where m.pop_municipios is null or abs(m.pop_municipios / u.populacao - 1) > 0.005
