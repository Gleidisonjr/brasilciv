select tipo, nome, categoria, unidade, fonte as id_fonte, descricao
from {{ source('web', 'recursos_tipos') }}
