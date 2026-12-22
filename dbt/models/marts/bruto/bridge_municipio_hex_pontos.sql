select
    cod_municipio, cell, n_pontos,
    n_pontos / sum(n_pontos) over (partition by cod_municipio) as parcela_do_municipio,
    n_pontos / sum(n_pontos) over (partition by cell)          as parcela_do_hex
from {{ ref('stg_bruto__municipio_hex') }}
