{#- Teste genérico de coluna (fato longo): cada valor tem de estar na faixa [minimo; maximo] declarada para o seu
    indicador no catálogo (padrão: pct em [0; 1], demais ≥ 0; exceções justificadas no seed indicadores_referencia).
    Limite nulo = sem limite daquele lado. -#}
{% test dentro_da_faixa_do_indicador(model, column_name, catalogo, chave='indicador') %}
select f.{{ chave }}, f.{{ column_name }} as valor, c.minimo, c.maximo
from {{ model }} f
join {{ catalogo }} c on c.indicador = f.{{ chave }}
where (c.minimo is not null and f.{{ column_name }} < c.minimo)
   or (c.maximo is not null and f.{{ column_name }} > c.maximo)
{% endtest %}
