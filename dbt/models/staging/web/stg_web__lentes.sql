select id_lente, grupo, nome, nullif(unidade, '') as unidade, formato, escala, sentido, fonte as id_fonte, rampa,
       cast(n_valores as integer) as n_valores
from {{ source('web', 'lentes') }}
