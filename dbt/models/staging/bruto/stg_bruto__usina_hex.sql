select id_usina, cast(cell as integer) as cell, cod_municipio from {{ source('bruto', 'raw_usina_hex') }}
