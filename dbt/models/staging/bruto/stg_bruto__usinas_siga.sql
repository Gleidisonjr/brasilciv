select id_usina, nome, capacidade_mw, lat, lon, tipo as combustivel, ano_inicio, municipios as proprietario, n_usinas
from {{ source('bruto', 'raw_siga') }}
