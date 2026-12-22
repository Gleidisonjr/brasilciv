select id_fonte, titulo, publicador, pagina, licenca, edicao, descricao, usada_em, cast(n_arquivos as integer) as n_arquivos
from {{ source('web', 'fontes') }}
