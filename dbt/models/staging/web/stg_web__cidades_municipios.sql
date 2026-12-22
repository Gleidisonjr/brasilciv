select id_cidade, cod_municipio, cast(ordem as integer) as ordem
from {{ source('web', 'cidades_municipios') }}
