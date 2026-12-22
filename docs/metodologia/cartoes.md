# Cartões para compartilhar — metodologia

Módulo `web/js/ext/cartoes/` (botão **Cartões** no topo, botão **Cartão** na ficha do painel Dados, URL `#cartao=muni.<geoid>.<formato>`, `uf.<UF>.<formato>` ou `lente.<formato>`). Os cartões só **reapresentam** números já publicados no site; não há estimativa nova.

## O que cada cartão mostra
- **Município em números**: 6 (LinkedIn) ou 8 (quadrado e stories) colunas de `data/counties.json`, na ordem de preferência População, PIB per capita, IDHM, Rendimento do trabalho, Ensino superior, Esgoto, IDEB, Desocupação (as que faltarem são substituídas por outras colunas de taxa). Colunas de previsão/modelo (`previsao_brasilciv`) nunca entram.
- **Estado em números**: campos de `data/states.json` (população estimada 2026, PIB 2023, PIB per capita, IDHM 2010, rendimento do trabalho, ensino superior, desocupação, empregos formais RAIS 2024).
- **Lente atual**: o mapa de hexes com as mesmas cores da lente ligada, a legenda (marcas da própria lente) e os 5 maiores municípios.

## Cálculos
- **Posição no ranking** (igual à ficha do painel Dados): posição = 1 + nº de municípios com valor estritamente maior, entre os que têm dado (empates dividem a mesma posição). 1º = maior valor, inclusive em indicadores em que "maior" é ruim (desocupação, mortalidade). A barra mostra o percentil p = (nº de valores ≤ x − 1)/(n − 1).
- **PIB per capita da UF** = campo `gdp_per_capita`: PIB 2023 ÷ população do Censo 2022, como faz o IBGE, marcado com * no cartão como cálculo do projeto (mesmo critério da lente PIB per capita). Mistura de anos: o PIB de 2026 ainda não existe.
- **Destaques da lente**: só aparecem quando há em `counties.json` uma coluna de mesmo id que mede a mesma grandeza (mesmo formato; uma contagem não serve para uma taxa "por 100 mil hab."; ex.: `homicidios_2025` é taxa na lente e contagem na tabela, então não há ranking e o cartão diz isso). Valores por hex não viram ranking de municípios.

## Fontes
A linha "Fonte" lista o órgão e a edição de cada coluna usada, lidos de `data/sources.json` (para colunas com lente equivalente, a fonte da lente). Itens marcados com * são razões calculadas pelo brasilciv a partir dos dados oficiais.

## Limitações
- Municípios pequenos ocupam um hex ou nenhum na grade: o mapa de localização marca o município com um anel.
- Hexes cinza na lente = sem dado. Lagos e represas internos aparecem como buracos.
- "Compartilhar" com imagem depende da Web Share API com arquivos (celulares e alguns navegadores); nos outros, o botão copia o link profundo e a imagem é baixada por "Baixar PNG".
