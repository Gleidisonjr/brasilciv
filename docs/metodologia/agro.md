# Agronegócio e crédito rural por município

Painel **Agro** do mapa (botão 🌾), lentes do grupo *Agronegócio e crédito rural* e colunas `vpa_*`, `credito_*`,
`psr_*` e `garantia_safra_*` do `counties.json`. Código: `tools/coleta_agro.py` (coleta, roda no GitHub Actions) e
`pipeline_br/agro_br.py` (cálculo). Saída do painel: `web/data/agro.json`.

**O que é:** um retrato **descritivo** do agro de cada município: quanto produz (em reais), quanto crédito rural
contratou, de que tipo e por qual programa, quanto da lavoura tem seguro subvencionado e quanto recebeu do
Garantia-Safra; mais os preços mensais das principais commodities. Só usamos **somas, divisões simples (razões),
médias mensais, medianas e rankings**.
**O que não é:** não estima produtividade, não mede efeito do crédito sobre a produção, não faz previsão de preços
nem teste estatístico. Um município com muito crédito por hectare não é "melhor" nem "pior": pode ter lavouras
mais caras (algodão, café irrigado), sede de cooperativa ou de agroindústria, ou pouca área.

## 1. Fontes (dado oficial)

| Dado | Fonte | Edição usada |
|---|---|---|
| Crédito rural: valor e nº de contratos por município, finalidade, programa e atividade | Banco Central, **SICOR** (Matriz de Dados do Crédito Rural), API Olinda `SICOR/versao/v2`, recurso `CusteioInvestimentoComercialIndustrialSemFiltros` | contratos emitidos em 2025 (ano inteiro) e em 2026 (até o último mês publicado) |
| Crédito rural por programa e UF (nomes dos programas e conferência) | idem, recurso `ProgramaSubprogramaRegiaoUF` | idem |
| Valor da produção e área das lavouras | IBGE, **Produção Agrícola Municipal (PAM)**, SIDRA tabela 5457 (variáveis 215 valor, 8331 área plantada) | 2025 (e 2023) |
| Valor dos produtos de origem animal (leite, ovos, mel, lã, casulos) | IBGE, **Pesquisa da Pecuária Municipal (PPM)**, tabela 74 | 2025 (e 2023) |
| Valor da aquicultura | PPM, tabela 3940 | 2025 (e 2023) |
| Valor da silvicultura e da extração vegetal | IBGE, **PEVS**, tabelas 291 e 289 | 2025 (e 2023) |
| PIB municipal | IBGE, PIB dos Municípios | 2023 (o mais recente) |
| Pastagem (ha) | MapBiomas, coleção 10.1, cobertura por município | 2024 |
| Preços diários | **CEPEA/ESALQ-USP**, indicadores de soja (Paranaguá), milho, boi gordo, café arábica e robusta, açúcar cristal, algodão, arroz (RS), trigo (PR) e etanol hidratado (semanal) | 2015 a 21/12/2026 |
| Preço recebido pelo produtor por UF | **Conab**, Portal de Informações Agropecuárias (`PrecosMensalUF.txt`) | 2025–2026 |
| Seguro rural subvencionado | MAPA, **SISSER/PSR** (dados abertos, apólices 2021–2025 e 2026–2030) | apólices de 2025 e 2026 |
| Garantia-Safra | CGU, **Portal da Transparência** (download mensal) | pagamentos jan/2025–out/2026 |

O crédito rural no SICOR é registrado pela **data de emissão** do contrato e pelo **município do empreendimento**
financiado (onde fica a lavoura ou a criação). Os valores são nominais (R$ correntes).

## 2. Conferência com os totais oficiais

Cada soma de municípios é comparada com o total do Brasil publicado pela mesma fonte (também em `agro.json`,
chave `conferencia`):

| Total | Soma dos municípios | Brasil (oficial) | Diferença |
|---|---|---|---|
| PAM 2025, valor das lavouras (R$ mil) | 928.005.457 | 928.003.291 | +0,0002% |
| PAM 2025, área plantada (ha) | 101.352.164 | 101.352.164 | 0 |
| PPM 2025, origem animal (R$ mil) | 127.981.086 | 127.980.683 | +0,0003% |
| PPM 2025, aquicultura (R$ mil) | 13.172.457 | 13.172.357 | +0,0008% |
| PEVS 2025, silvicultura (R$ mil) | 41.030.562 | 41.030.179 | +0,0009% |
| PEVS 2025, extração vegetal (R$ mil) | 6.899.987 | 6.899.710 | +0,004% |
| SICOR 2025, crédito rural (R$): soma dos municípios × soma do recurso por programa e UF | 361.710.154.846 | 361.710.154.846 | 0 |
| SICOR 2026 (jan–nov), idem (R$) | 287.883.606.814 | 287.883.606.814 | 0 |

No SICOR, os dois recursos vêm da mesma base do BCB, então a igualdade confirma que **nenhum contrato se perdeu**
na coleta mês a mês nem no pareamento com os municípios (todos os 5.487 códigos IBGE com crédito em 2025 existem
no mapa). Ordem de grandeza: R$ 361,7 bilhões em 2.457.328 contratos em 2025, dos quais Pronaf R$ 66,1 bi (18,3%)
e Pronamp R$ 56,5 bi (15,6%); custeio R$ 191,5 bi, investimento R$ 93,1 bi, comercialização R$ 48,9 bi e
industrialização R$ 28,2 bi.

As diferenças minúsculas do IBGE vêm de arredondamento: cada município é arredondado para R$ mil antes da soma.

## 3. As contas (cálculo do projeto)

### Valor da produção agropecuária municipal

> **Valor da produção** = lavouras (PAM) + produtos de origem animal (PPM 74) + aquicultura (PPM 3940)
> + silvicultura (PEVS 291) + extração vegetal (PEVS 289)

Exemplo, **Sorriso (MT), 2025**: 8.164,6 + 64,9 + 94,2 + 5,5 + 0,5 = **R$ 8,33 bilhões** (98% das lavouras:
soja R$ 4,05 bi, milho R$ 2,65 bi, algodão R$ 1,24 bi). Brasil: **R$ 1,117 trilhão** em 2025.

Limite importante: **o IBGE não publica por município o valor dos animais abatidos** (boi, frango, porco). A PPM
conta o rebanho (cabeças) e os produtos tirados dos animais vivos (leite, ovos, mel), não a carne. Por isso o
número subestima municípios de pecuária de corte. Não é o mesmo que o *Valor Bruto da Produção (VBP)* do MAPA,
que é nacional/estadual e inclui a pecuária de corte.

Os "principais produtos" da ficha são as 5 lavouras de maior valor no município, sem os subtotais do IBGE (por
exemplo, "Café (em grão) Total", que repete arábica + canephora).

**Lente "Valor da produção agropecuária"** = valor da produção (R$ mil) ÷ área do município (km²). Escala log.

### Valor da produção / PIB (2023)

> **Razão** = valor da produção agropecuária de 2023 ÷ PIB municipal de 2023 × 100

Usamos **2023 nos dois lados** porque o PIB municipal mais recente é o de 2023; misturar a produção de 2025 com o
PIB de 2023 compararia anos e preços diferentes. Exemplo, Sorriso: 61,2% (mediana de MT 66,9%; do Brasil, 17,4%).
Brasil: R$ 975,0 bi ÷ R$ 10,94 tri = 8,9%.

Cuidado ao ler: o **valor da produção é bruto** (inclui sementes, adubo, diesel, ração comprados de outros
setores), enquanto o **PIB soma valores adicionados**. Por isso a razão pode passar de 100% em municípios pequenos
e muito agrícolas. Para o peso do agro *na economia*, use a lente "Peso do agro" (VAB agropecuário ÷ VAB total).

### Crédito rural

Finalidades (classificação do Banco Central, Manual de Crédito Rural):

* **Custeio**: dinheiro para as despesas de um ciclo produtivo (sementes, adubo, defensivos, ração, mão de obra);
* **Investimento**: bens que duram vários anos (máquinas, armazéns, correção de solo, matrizes, irrigação);
* **Comercialização**: recursos para o produtor ou a cooperativa vender a produção em melhor momento (pré-comercialização, estocagem, desconto de títulos);
* **Industrialização**: beneficiamento ou transformação da produção pelo próprio produtor ou cooperativa.

Programas destacados: **Pronaf** (Programa Nacional de Fortalecimento da Agricultura Familiar, juros menores para
agricultores familiares com DAP/CAF) e **Pronamp** (médio produtor rural). "Demais" junta os contratos sem programa
específico (recursos livres, LCA, poupança rural etc.) e os outros programas (Moderfrota, Inovagro, ABC/RenovAgro…).
A classificação usa o nome do programa no recurso `ProgramaSubprogramaRegiaoUF`.

> **Crédito rural total** = custeio + investimento + comercialização + industrialização (valor e contratos)
>
> **% Pronaf** = crédito do Pronaf ÷ crédito rural total × 100
>
> **Crédito por hectare** = crédito rural total do ano ÷ (área de lavouras do PAM + pastagem do MapBiomas)

Exemplo, **Sorriso (MT), 2025**: R$ 1.585.036.929 em 780 contratos (custeio R$ 851 mi, investimento R$ 534 mi,
comercialização R$ 150 mi, industrialização R$ 50 mi).

> Crédito por hectare = 1.585.036.929 ÷ (1.090.035 ha de lavouras + 17.530 ha de pastagem) = **R$ 1.431/ha**
> (mediana de MT e do Brasil aparecem ao lado na ficha; Brasil: R$ 970/ha)
>
> % Pronaf = 3.460.750 ÷ 1.585.036.929 × 100 = **0,2%** (mediana do Brasil: 35,5%)

Repare que o crédito rural de Sorriso (R$ 1,6 bi) é bem menor que o valor da produção (R$ 8,3 bi): grandes
produtores de soja também se financiam fora do crédito rural registrado no SICOR (tradings, revendas de insumos,
CPR), que não aparece aqui.

O crédito por hectare só é calculado onde a área agropecuária soma ao menos 50 ha (no ranking, 1.000 ha), para não
gerar razões enormes em municípios urbanos. Limites: (i) a área de pastagem é do MapBiomas 2024 (satélite), a de
lavouras é do IBGE 2025 (declarada), duas fontes e dois anos diferentes; (ii) o crédito de comercialização e
industrialização às vezes vai para a sede da cooperativa ou da agroindústria, inflando o valor por hectare dela;
(iii) uma mesma área pode receber custeio de duas safras no mesmo ano (soja e milho 2ª safra).

**2026** é mostrado à parte e marcado como *ano incompleto* (até o último mês publicado pelo BCB); nunca é somado ou
comparado diretamente com 2025.

### Seguro rural (PSR) e Garantia-Safra

> **Área com seguro (% das lavouras)** = área segurada pelas apólices do PSR de 2025 ÷ área plantada do PAM 2025 × 100

A base do PSR não traz o código IBGE do município, só nome e UF do imóvel: o pareamento é por nome normalizado
(sem acentos) e, quando não há igual, pelo nome mais parecido da mesma UF (semelhança ≥ 0,88). Ficaram sem par
R$ 8,2 milhões de subvenção em 2025 (1,5%), em geral distritos informados no lugar do município (Lerroville,
Fazenda Souza, Vila Oliva…). O mesmo vale para o Garantia-Safra (R$ 1,2 milhão sem par em 2025, 0,15%).

Totais 2025 do PSR na base aberta: 61.661 apólices, 3,2 milhões de ha, prêmio de R$ 1,59 bi, subvenção federal de
R$ 564 milhões. A área baixa (cerca de 3% da área plantada) reflete o corte de orçamento do programa em 2025,
noticiado pela imprensa do setor. A razão pode passar de 100% quando a mesma área tem apólices em duas safras.

Garantia-Safra 2025: R$ 811 milhões em 674.609 pagamentos, em 1.046 municípios (Semiárido). Somamos por **mês de
pagamento** no Portal da Transparência; um agricultor pode aparecer em mais de um mês, por isso mostramos
"pagamentos", não "pessoas".

### Preços de commodities

> **Média mensal** = média simples das cotações diárias do indicador CEPEA no mês (dias sem cotação ficam de fora)
>
> **Variação em 12 meses** = média do mês ÷ média do mesmo mês do ano anterior − 1

Os preços são **nominais** (R$ correntes, sem descontar a inflação): a alta de 2015 a 2026 mistura inflação e
mudança de preço real. O mês corrente (dezembro de 2026) é parcial. O etanol é semanal.

O preço da Conab é o **preço recebido pelo produtor** em cada UF (R$/kg), convertido para a unidade usual
(saca de 60 kg = ×60; arroba = ×15; tonelada = ×1.000). Quando a Conab publica mais de uma classificação do mesmo
produto na UF e no mês, usamos a média simples delas. Não é o mesmo indicador do CEPEA (praça, prazo e qualidade
diferentes), por isso aparece em gráfico separado.

Unidades CEPEA: soja, milho e café em R$/saca de 60 kg; boi gordo em R$/arroba (15 kg); açúcar cristal e arroz
em R$/saca de 50 kg; algodão em centavos de R$/libra-peso; trigo em R$/tonelada; etanol em R$/litro.

### Medianas e rankings

Na ficha, cada razão aparece ao lado da **mediana da UF** e da **mediana do Brasil** (metade dos municípios está
acima, metade abaixo). No ranking mostramos os 25 maiores, a soma, a mediana e quanto os 25 primeiros
concentram do total. Para as razões, o ranking ignora municípios com base muito pequena (indicado na tela).

## 4. Limitações

1. **Anos diferentes entre fontes**: produção 2025 (IBGE), crédito 2025 (BCB, por data de emissão), pastagem 2024,
   PIB 2023. Cada número diz o seu ano; a única razão entre fontes de anos diferentes é o crédito por hectare.
2. **Ano-safra × ano civil**: o crédito de custeio de uma safra é tomado em parte num ano e em parte no outro; o
   PAM registra a produção pelo ano da colheita.
3. **Valores nominais**: nada é deflacionado.
4. **Pecuária de corte fora do valor da produção** (ver acima).
5. **Pareamento por nome** no PSR e no Garantia-Safra (ver acima).
6. Os dados do SICOR são revisados pelo BCB; meses recentes podem mudar.

## 5. Referências

* BANCO CENTRAL DO BRASIL. *Matriz de Dados do Crédito Rural (MDCR)* e *Manual de Crédito Rural (MCR)*. Brasília: BCB, 2026. Disponível em: https://www.bcb.gov.br/estabilidadefinanceira/micrrural.
* IBGE. *Produção Agrícola Municipal 2025*; *Pesquisa da Pecuária Municipal 2025*; *Produção da Extração Vegetal e da Silvicultura 2025*. Rio de Janeiro: IBGE, 2026. Sistema SIDRA, tabelas 5457, 74, 3940, 291 e 289.
* IBGE. *Produto Interno Bruto dos Municípios 2023*. Rio de Janeiro: IBGE, 2025.
* CEPEA – CENTRO DE ESTUDOS AVANÇADOS EM ECONOMIA APLICADA (ESALQ/USP). *Indicadores de preços*. Piracicaba, 2026. Disponível em: https://www.cepea.org.br/br/indicador/.
* CONAB. *Preços agropecuários: preços recebidos pelo produtor por UF*. Portal de Informações Agropecuárias, 2026.
* MAPA. *SISSER – Programa de Subvenção ao Prêmio do Seguro Rural: dados abertos*. Brasília, 2026. Disponível em: https://dados.agricultura.gov.br/dataset/sisser3.
* CGU. *Portal da Transparência: Garantia-Safra*. Brasília, 2026.
* MAPBIOMAS. *Coleção 10.1 da série anual de mapas de cobertura e uso da terra do Brasil*. 2026.
* BUAINAIN, A. M.; ALVES, E.; SILVEIRA, J. M.; NAVARRO, Z. (org.). *O mundo rural no Brasil do século 21*. Brasília: Embrapa, 2014.
