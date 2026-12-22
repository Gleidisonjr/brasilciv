-- Fato em formato longo: município × indicador × ano de referência. Genérico: todo campo numérico de counties.json.
select
    l.cod_municipio,
    l.indicador,
    c.ano_referencia                                as ano,
    l.valor,
    c.id_fonte                                      as fonte,
    c.natureza
from {{ ref('int_indicador_municipio_longo') }} l
join {{ ref('int_indicador_catalogo') }} c using (indicador)
