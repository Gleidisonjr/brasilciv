{{ config(enabled=var('com_brutos', false)) }}
-- PIB 2021 somado dos municípios = PIB do Brasil nas Contas Regionais do IBGE (R$ 9,012 trilhões), tolerância de 1%.
select sum(pib) as pib_total
from {{ ref('fct_pib_municipal_2021') }}
having abs(sum(pib) / 9.012e12 - 1) > 0.01
