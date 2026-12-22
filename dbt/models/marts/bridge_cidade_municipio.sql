select distinct id_cidade, cod_municipio from {{ ref('stg_web__cidades_municipios') }}
