-- Todo município da dimensão tem população positiva no fato (a população é o denominador de quase todas as taxas).
select d.cod_municipio
from {{ ref('dim_municipio') }} d
left join {{ ref('fct_indicador_municipio') }} f
    on f.cod_municipio = d.cod_municipio and f.indicador = 'population'
where f.valor is null or f.valor <= 0
