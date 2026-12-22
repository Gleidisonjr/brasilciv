select cod_municipio, cast(cell as integer) as cell, cast(n_pontos as integer) as n_pontos
from {{ source('bruto', 'raw_municipio_hex') }}
