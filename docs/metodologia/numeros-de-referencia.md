# Números de referência

Cada conceito tem um número só no projeto. Esta página diz qual é, de onde vem e o que fazer quando outra fonte
publica um valor diferente. O teste `tests_br/test_numeros.py` compara os arquivos de `web/data/` entre si e com esta
tabela: se dois painéis passarem a mostrar números diferentes para a mesma coisa, ele falha.

## A tabela

| Conceito | Valor no site | Ano | Fonte | Onde aparece |
|---|---|---|---|---|
| População | 214.211.951 | estimativa de 1º/7/2026 | IBGE, SIDRA 6579 | barra do topo, municípios, estados, Demografia |
| População (Censo) | 203.080.756 | 2022 | IBGE, Censo 2022 | coluna `pop_censo2022`, Demografia, denominador do PIB per capita |
| PIB | R$ 10.943.345.438.880 (10,9 trilhões) | 2023, preços correntes | IBGE, PIB dos Municípios | barra do topo, municípios, estados, relatório |
| PIB per capita | R$ 53.886,67 | 2023, preços correntes | IBGE, PIB dos Municípios | lente e coluna `income`, `gdp_per_capita` de cidades, estados e Brasil, relatório, API |
| Empregos formais | 59.967.880 nos municípios | 31/12/2025 | MTE, RAIS 2025 | barra do topo, lente `empregos_hab_2025`, coluna `vinculos_rais_2025`, Regional, Trabalho |
| Desocupação, Brasil | 5,1% | trimestre ago–out/2026 | IBGE, PNAD Contínua, SIDRA 6381 | barra do topo, Conjuntura |
| Desocupação, Censo | 5,67% | 2022 | IBGE, Censo 2022 | municípios, cidades e estados; no Brasil, só para comparar |
| Exportações | US$ 348,28 bilhões | 2025 | MDIC, ComexStat | Comércio exterior, coluna `exportacoes_2025` |
| Receita corrente das prefeituras | R$ 1,34 trilhão | 2025 | Tesouro, SICONFI/DCA | Receitas, coluna `receita_corrente` |
| Despesa municipal em educação | R$ 366,8 bilhões | 2025 | Tesouro, SICONFI/DCA I-E | Gasto, coluna `gasto_educacao_2025` |
| Despesa municipal em saúde | R$ 323,8 bilhões | 2025 | Tesouro, SICONFI/DCA I-E | Gasto, coluna `gasto_saude_2025` |
| Leitos de internação | 517.847 | abril de 2025 | Ministério da Saúde, CNES | coluna `leitos_hosp`, lente de leitos, Gasto |
| IDHM | 0,720 (média dos municípios) | 2010 | PNUD, Ipea e FJP | lente e coluna `idhm` |

## Por que cada escolha

### PIB per capita: qual população vai no denominador?

O IBGE divide o PIB de 2023 pela população do Censo 2022. Antes, o mapa dividia pela estimativa de 2026, que é 5,5%
maior, e uma segunda lente usava reais de 2025. As duas diferiam cerca de 15% e tinham o mesmo nome.

Agora o município mostra o valor publicado pelo IBGE. Hexes, cidades, estados e o Brasil somam o PIB e dividem pela
soma das populações que o IBGE usou:

```
PIB per capita do Brasil = 10.943.345.438.880 ÷ 203.080.756 = R$ 53.886,67
```

O valor em reais constantes continua, mas só na Linha do tempo, com o nome "PIB per capita real, em R$ de 2025". Serve
para comparar anos: tira a inflação medida pelo IPCA. Não serve para dizer quanto era o PIB per capita de 2023.

O valor adicionado por setor (agro, indústria, serviços, setor público) é de 2021. Em 2022 e 2023 o IBGE divulgou, por
município, só o PIB total e o per capita.

### Empregos formais: 59,97 ou 60,69 milhões?

Os microdados da RAIS 2025 têm 60.691.770 vínculos ativos em 31/12. Destes, 720.825 estão marcados como
**abandonados**, um campo do eSocial. O Sumário Executivo do MTE não os conta, e a subtração bate exata:

```
60.691.770 − 720.825 = 59.970.945   (número oficial do MTE)
59.970.945 −   3.065 = 59.967.880   (3.065 vínculos não têm município e não cabem no mapa)
```

O projeto usa a definição oficial em todos os totais. Duas exceções, rotuladas:

- **Painel Trabalho, tabelas por sexo, cor ou raça, setor e escolaridade.** A coleta desses recortes chegou já somada,
  com os abandonados (60.688.704 nos municípios). Não dá para separá-los depois. O arquivo `trabalho.json` explica
  isso em `rais.base`. Médias e medianas de salário não mudam: batem com as oficiais (R$ 4.434,13 contra
  R$ 4.434,38).
- **Coluna `formal_jobs` (RAIS 2024).** Vem de um espelho que soma 57.788.581, acima dos 57.132.156 do MTE para 2024.
  Não compare com a coluna de 2025. Para medir crescimento, use o painel Regional, que compara 2015 e 2025 na mesma
  definição.

A coluna `emprego_rais_2015` repete o total da área conjunta em Sorriso, Nova Ubiratã e Boa Esperança do Norte. Por
isso a soma dela passa do total do Brasil de 2015 (48.060.807).

### Desocupação: Censo ou PNAD Contínua?

São pesquisas diferentes, em datas diferentes. A PNAD Contínua sai todo mês e é o número do noticiário, mas não tem
resultado por município. O Censo tem os 5.570 municípios, mas é de 2022.

- O total do Brasil (`nation.unemployment`) é o da PNAD Contínua, com o período no rótulo.
- Municípios, cidades e estados ficam com o Censo 2022.
- Para comparar um lugar com o Brasil, use `unemployment_censo2022`, que existe nos três níveis. Comparar 2022 com
  2026 misturaria a diferença entre lugares com a mudança no tempo.

### População por habitante: de que ano?

Há duas regras:

1. Indicador por habitante usa a estimativa de 2026, a coluna `population`.
2. Finanças das prefeituras usam a população do ano da declaração (2025, ou 2024 quando a prefeitura atrasou).

Desastres usam o Censo 2022, porque somam 2013–2025. Está na descrição de cada lente.

### IDHM: 0,720 ou 0,727?

O IDHM oficial do Brasil em 2010 é 0,727, calculado com os dados do país inteiro. O site mostra 0,720, a média dos
municípios ponderada pela população, porque é a mesma conta usada para hexes, cidades e estados. Assim a comparação de
um lugar com o Brasil é justa. O arquivo `nation.json` traz a explicação em `idhm_note`.

### Diferenças pequenas que são esperadas

- **Comércio exterior:** o total do Brasil passa da soma dos municípios em menos de 0,01%, porque parte das operações
  não tem município declarado.
- **Novo CAGED:** o saldo do Brasil em 2026 passa da soma dos municípios em cerca de 3 mil vagas, sem município
  informado.
- **Receita das prefeituras:** as lentes de finanças e o painel Receitas vêm de coletas feitas em momentos diferentes.
  Em 45 prefeituras a declaração usada difere, quase sempre a de 2024 num e a de 2025 no outro.

## Boa Esperança do Norte (MT)

O município 5101837 foi instalado em 2025, com terras de Sorriso e Nova Ubiratã. Tem população estimada (5.983 em
2026), empregos, finanças e cadastros próprios. Não tem PIB de 2023 nem Censo 2022: esses valores estão nos municípios
de origem. Óbitos, nascimentos e leitos também não aparecem separados nas bases do Ministério da Saúde usadas aqui.

Nesses casos o campo fica **vazio**, nunca zero. Zero diria que não houve óbito, o que ninguém mediu.
