-- Hexes da grade do mapa (world.json), com o município dominante (o que tem mais pontos de amostra no hex).
select
    cast(cell as integer)        as cell,
    cast(col as integer)         as col,
    cast("row" as integer)       as linha,
    uf,
    estrangeiro,
    cod_municipio,
    cast(agua as integer)        as tipo_agua,
    case cast(agua as integer) when 0 then 'terra' when 1 then 'oceano' when 2 then 'costa' when 3 then 'lago' end as superficie,
    cast(elevacao_m as double)   as elevacao_m,
    relevo,
    cobertura,
    columns('^pct_')
from {{ source('web', 'hexes') }}
