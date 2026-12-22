-- Dimensão de municípios: atributos descritivos (não métricas). As métricas ficam em fct_indicador_municipio.
with hexes as (
    select cod_municipio, count(*) as n_hexes
    from {{ ref('bridge_municipio_hex') }}
    group by cod_municipio
)
select
    m.cod_municipio,
    m.nome,
    m.uf,
    substr(m.cod_municipio, 1, 2)                 as cod_uf,
    u.regiao,
    m.id_cidade,
    cast(m.cell_sede as integer)                  as cell_sede,
    m.land_km2                                    as area_km2,
    m.perfil_economico,
    coalesce(h.n_hexes, 0)                        as n_hexes_dominantes,
    m.cod_municipio = '5300108'                   as capital_federal
from {{ ref('stg_web__municipios') }} m
left join {{ ref('dim_uf') }} u on u.sigla = m.uf
left join hexes h on h.cod_municipio = m.cod_municipio
