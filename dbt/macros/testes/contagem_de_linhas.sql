{#- Teste genérico de modelo: falha se o número de linhas for diferente de `esperado`. -#}
{% test contagem_de_linhas(model, esperado) %}
select n, {{ esperado }} as esperado
from (select count(*) as n from {{ model }})
where n <> {{ esperado }}
{% endtest %}
