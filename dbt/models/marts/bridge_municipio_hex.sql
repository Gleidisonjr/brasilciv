-- Hex → município dominante (world.json `county`). Municípios pequenos que não dominam nenhum hex ficam de fora;
-- a repartição completa por pontos de amostra está em bridge_municipio_hex_pontos (só com raw/, var com_brutos).
select
    h.cod_municipio,
    h.cell,
    h.uf,
    h.superficie
from {{ ref('stg_web__hexes') }} h
where h.cod_municipio is not null
