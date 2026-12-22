select distinct tipo || cod_categoria as id_rm, cod_municipio from {{ ref('stg_bruto__rm') }}
