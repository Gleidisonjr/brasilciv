select u.*, h.cell, h.cod_municipio
from {{ ref('stg_bruto__usinas_siga') }} u
left join {{ ref('stg_bruto__usina_hex') }} h using (id_usina)
