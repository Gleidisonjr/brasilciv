select
    cast(ordem as integer) as ordem,
    tipo,
    nome,
    cast(cell as integer)  as cell,
    cast(valor as double)  as valor,
    detalhe,
    uf,
    id_cidade
from {{ source('web', 'recursos') }}
