# Receitas municipais e o que a reforma tributária substitui

Painel **Receitas** do mapa (`web/js/ext/receitas/`), passo `receitas` do pipeline (`pipeline_br/receitas_br.py`),
coleta `tools/coleta_receitas.py` (GitHub Actions).

## Pergunta

De onde vem o dinheiro de cada prefeitura, e quanto dele vem hoje do **ISS** e da **cota-parte do ICMS**, os dois
tributos que o IBS vai substituir até 2033?

A análise é **só descritiva**: somas, divisões e medianas de valores declarados oficialmente. Não há modelo, previsão,
simulação nem estimativa de quanto cada município vai ganhar ou perder com a reforma.

## Dados

| Dado | Fonte | Edição |
|---|---|---|
| Receitas realizadas por natureza | Tesouro Nacional, SICONFI, Declaração de Contas Anuais (DCA), **Anexo I-C**, API `apidatalake.tesouro.gov.br/ords/siconfi/tt/dca` | DCA 2025; DCA 2024 onde a prefeitura não entregou a de 2025 (o ano usado fica na coluna `receita_dca_ano` e no painel) |
| População | IBGE, estimativas de 1º de julho (SIDRA, tabela 6579) | mesmo ano da DCA |

Contas do Anexo I-C usadas (ementário da receita do MCASP):

| Componente | Código | Observação |
|---|---|---|
| Receita corrente (total) | 1.0.0.0.00.0.0 | |
| IPTU | 1.1.1.2.50.0.0 | |
| ITBI | 1.1.1.2.53.0.0 | |
| IR retido na fonte | 1.1.1.3.03.0.0 | IR que a prefeitura retém sobre o que paga; pertence a ela (CF, art. 158, I) |
| ISS | 1.1.1.4.51.0.0 | |
| Taxas | 1.1.2.0.00.0.0 | |
| FPM | 1.7.1.1.51.0.0 | cota mensal + cotas extraordinárias de 1% |
| Cota-parte do ICMS | 1.7.2.1.50.0.0 | |
| Cota-parte do IPVA | 1.7.2.1.51.0.0 | |
| SUS | 1.7.1.3.00.0.0 + 1.7.2.3.00.0.0 | União + estado |
| Fundeb | 1.7.5.1.00.0.0 + 1.7.1.5.00.0.0 | retorno do fundo + complementação da União |

## Cálculos

Para cada conta, o valor usado é o **líquido**:

    valor líquido = receita bruta realizada − dedução para o Fundeb − outras deduções (restituições etc.)

- **Receita corrente líquida (RCL do painel)** = valor líquido da conta 1.0.0.0.00.0.0.
- **Outras receitas** = RCL − soma dos 10 componentes acima. Assim as fontes somam exatamente 100%.
- **Peso de uma fonte** = valor líquido da fonte ÷ RCL. Ex.: peso do ISS = ISS ÷ RCL.
- **ISS + ICMS** = (ISS + cota-parte do ICMS) ÷ RCL: a parcela da receita que vem dos dois tributos que serão extintos.
- **Receita tributária própria por habitante** = (IPTU + ISS + ITBI + IR retido + taxas) ÷ população.
- **Dependência do FPM** = FPM ÷ RCL.
- **Mediana** de um grupo: ordenam-se os municípios do grupo pelo indicador e toma-se o do meio. Grupos: a UF, o
  **porte populacional** (até 5 mil, 5–10 mil, 10–20 mil, 20–50 mil, 50–100 mil, 100–500 mil, mais de 500 mil
  habitantes) e o Brasil. Usamos mediana e não média porque a distribuição é muito assimétrica (São Paulo sozinha
  arrecada uma parte grande de todo o ISS do país).
- Nas **barras do painel**, a barra do município soma as suas fontes (= RCL por habitante). Nas barras de mediana, cada
  fatia é a mediana daquela fonte no grupo; o comprimento total é a soma dessas medianas e **não** é a receita de um
  município real (está escrito no painel).
- **Lentes do mapa**: cada hexágono pode tocar mais de um município; o valor do hex é a soma dos numeradores dividida
  pela soma dos denominadores dos municípios que o tocam, ponderados pela fração do município no hex.

Por que líquido? A Constituição manda reter 20% do FPM, da cota-parte do ICMS, do IPVA e do ITR para o Fundeb; o dinheiro
volta ao município pela conta do Fundeb (conforme o número de matrículas). Usar o bruto contaria duas vezes o mesmo
real. O ICMS bruto (antes da retenção) aparece no painel como informação.

## A reforma (só o texto legal)

- **EC 132/2023** (20/12/2023): cria a CBS (federal), o IBS (estados, DF e municípios) e o Imposto Seletivo.
  ADCT art. 125: 2026 é teste (CBS 0,9%, IBS 0,1%). Arts. 126–127: CBS a partir de 2027, extinção de PIS/Cofins, IBS de
  0,05% + 0,05% em 2027–2028. Art. 128: ICMS e ISS a 9/10 (2029), 8/10 (2030), 7/10 (2031), 6/10 (2032). Art. 129:
  ICMS e ISS extintos a partir de 2033. Art. 131: transição da distribuição do IBS entre os entes de 2029 a 2077.
  CF art. 158, IV, "b", e § 2º: 25% do IBS estadual vai aos municípios (80% por população, 10% educação, 5% ambiental,
  5% igualitário).
- **LC 214/2025** (16/01/2025): institui o IBS, a CBS e o Imposto Seletivo.
- **LC 227/2026** (13/01/2026): Comitê Gestor do IBS.

## Conferência

O passo imprime os totais nacionais de cada componente; eles devem bater, na ordem de grandeza, com os agregados do
Tesouro (Finbra/SICONFI) e com os repasses constitucionais publicados (FPM, cota-parte do ICMS). Municípios em que
"outras" sai negativa em mais de 1% da RCL são contados no log (sinal de classificação inconsistente na DCA).

Coleta de 21/12/2026: 5.532 de 5.571 municípios com dado (5.481 com DCA 2025, 51 com DCA 2024; 39 sem nenhuma); 1
município com "outras" negativa. Somente nas DCAs de 2025: FPM bruto R$ 237,3 bi, retenção do Fundeb R$ 41,8 bi,
líquido R$ 195,5 bi — a imprensa, com dados da CNM/Tesouro, noticiou "mais de R$ 196 bilhões" de FPM partilhados em
2025 (Brasil 61, jan/2026). Cota-parte do ICMS bruta R$ 207,1 bi, coerente com 25% de uma arrecadação estadual de ICMS
da ordem de R$ 830 bi. A diferença residual vem dos municípios que não entregaram a DCA e de lançamentos em contas
diferentes.

## Limitações

1. Valor declarado pela prefeitura: erros e classificações diferentes entre municípios acontecem (ex.: ISS de cartórios
   ou receitas de consórcios registradas em contas diferentes).
2. Municípios sem DCA de 2025 usam a de 2024 (valores de anos diferentes; não corrigimos inflação). Sem nenhuma das duas, o
   município fica sem dado.
3. Receita corrente apenas: receitas de capital (operações de crédito, convênios de obras, venda de bens) ficam de fora.
4. O peso atual de ISS e ICMS **não** é uma medida de quanto o município vai ganhar ou perder com o IBS. Isso depende
   das alíquotas que serão fixadas, da regra de transição do art. 131, do critério de destino e do consumo local.

## Referências

- BRASIL. Constituição (1988). Emenda Constitucional nº 132, de 20 de dezembro de 2023. Altera o Sistema Tributário
  Nacional. Disponível em: https://www.planalto.gov.br/ccivil_03/constituicao/emendas/emc/emc132.htm.
- BRASIL. Lei Complementar nº 214, de 16 de janeiro de 2025. Institui o IBS, a CBS e o Imposto Seletivo. Disponível em:
  https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp214.htm.
- BRASIL. Lei Complementar nº 227, de 13 de janeiro de 2026. Institui o Comitê Gestor do IBS. Disponível em:
  https://www.planalto.gov.br/ccivil_03/leis/lcp/lcp227.htm.
- SECRETARIA DO TESOURO NACIONAL. *Manual de Contabilidade Aplicada ao Setor Público (MCASP)*, 11. ed. Brasília: STN.
  (Ementário da receita orçamentária.)
- SECRETARIA DO TESOURO NACIONAL. SICONFI — API de dados abertos, recurso `dca`. https://apidatalake.tesouro.gov.br/docs/siconfi/.
- IBGE. Estimativas da população residente nos municípios. SIDRA, tabela 6579.
