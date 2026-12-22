-- Um município por linha, com todas as colunas de counties.json. Só renomeia os identificadores: as colunas de
-- indicadores mudam quando um passo novo do pipeline acrescenta campos, e a camada intermediate as lê pelo catálogo.
select
    * rename (geoid as cod_municipio, name as nome, state as uf, cbsa as id_cidade, cell as cell_sede,
              perfil as perfil_economico)
from {{ source('web', 'municipios') }}
