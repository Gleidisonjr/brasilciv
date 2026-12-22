-- Catálogo de indicadores municipais: todo campo numérico de counties.json, menos os identificadores listados na
-- variável `campos_nao_indicadores`. Nenhuma lista fixa: um passo novo do pipeline que acrescente um campo em
-- counties.json vira indicador aqui no próximo build.
--
-- ano_referencia: (1) o do seed indicadores_referencia, se houver; (2) senão, o último ano (19xx/20xx) na chave;
-- (3) senão, o último ano no rótulo; (4) senão, nulo. A faixa esperada (minimo/maximo) vem do seed ou do padrão:
-- formato pct em [0; 1] e os demais formatos ≥ 0.
with campos as (
    select * from {{ ref('stg_web__campos') }}
    where formato <> 'text'
      and chave not in ({{ "'" ~ var('campos_nao_indicadores') | join("', '") ~ "'" }})
),
ref_ano as (
    select chave, ano_referencia, minimo, maximo, observacao from {{ ref('indicadores_referencia') }}
),
anos as (
    select
        c.*,
        nullif(regexp_extract(c.chave, '.*((?:19|20)[0-9]{2})', 1), '')  as ano_chave,
        nullif(regexp_extract(c.rotulo, '.*((?:19|20)[0-9]{2})', 1), '') as ano_rotulo
    from campos c
)
select
    a.chave                                                    as indicador,
    a.ordem,
    a.rotulo,
    a.formato,
    a.unidade,
    a.sentido,
    a.id_fonte,
    a.descricao,
    cast(coalesce(r.ano_referencia, cast(a.ano_chave as integer), cast(a.ano_rotulo as integer)) as integer) as ano_referencia,
    case when r.ano_referencia is not null then 'seed'
         when a.ano_chave is not null then 'chave'
         when a.ano_rotulo is not null then 'rotulo' end        as origem_ano,
    case when r.chave is not null then r.minimo
         when a.formato = 'pct' then 0 else 0 end               as minimo,
    case when r.chave is not null then r.maximo
         when a.formato = 'pct' then 1 end                       as maximo,
    r.observacao,
    case when a.id_fonte like '%brasilciv%' then 'estimativa do projeto'
         else 'dado oficial' end                                 as natureza
from anos a
left join ref_ano r on r.chave = a.chave
