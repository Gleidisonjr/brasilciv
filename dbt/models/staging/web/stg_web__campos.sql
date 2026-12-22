-- Catálogo de campos de counties.json ("fields"): um campo por linha, na ordem do arquivo.
select
    cast(ordem as integer)   as ordem,
    chave,
    rotulo,
    formato,
    nullif(unidade, '')      as unidade,
    sentido,
    fonte                    as id_fonte,
    descricao
from {{ source('web', 'municipios_campos') }}
