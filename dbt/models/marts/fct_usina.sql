-- Usinas de energia elétrica desenhadas no mapa (resources.json, fonte ANEEL SIGA), com o corte de porte do site
-- (ex. hidrelétricas ≥ 300 MW; eólicas e solares somadas por hex). O cadastro completo do SIGA está em
-- fct_usina_siga (só com raw/, var com_brutos).
with tipos as (
    select tipo, nome as nome_tipo from {{ ref('stg_web__recursos_tipos') }}
    where categoria = 'energy' and id_fonte = 'aneel_siga'
)
select
    'R' || r.ordem                                                  as id_usina,
    r.tipo,
    t.nome_tipo,
    r.nome,
    r.valor                                                         as capacidade_mw,
    try_cast(regexp_extract(r.detalhe, 'desde ([0-9]{4})', 1) as integer) as ano_inicio,
    r.cell,
    r.uf,
    h.cod_municipio,
    r.detalhe
from {{ ref('stg_web__recursos') }} r
join tipos t using (tipo)
left join {{ ref('stg_web__hexes') }} h using (cell)
