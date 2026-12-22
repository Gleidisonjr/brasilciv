select distinct tipo, cod_categoria, nome_categoria, cod_municipio from {{ source('bruto', 'raw_rm') }}
