{{ config(severity='warn') }}
-- Aviso (não erro): hoje Boa Esperança do Norte (MT, 5101837, instalado em 2025) não tem população em
-- counties.json, porque a base do passo econ é anterior à instalação. O aviso continua aparecendo até a fonte cobrir.
-- Todo município da dimensão tem população positiva no fato (a população é o denominador de quase todas as taxas).
select d.cod_municipio
from {{ ref('dim_municipio') }} d
left join {{ ref('fct_indicador_municipio') }} f
    on f.cod_municipio = d.cod_municipio and f.indicador = 'population'
where f.valor is null or f.valor <= 0
