# Gasto público municipal e resultados (educação e saúde)

Painel **Gasto** do mapa, lentes do grupo *Gasto público e resultados* e colunas `gasto_*` do `counties.json`.
Código: `tools/coleta_gasto.py` (coleta) e `pipeline_br/gasto_br.py` (cálculo).

**O que é:** uma comparação **descritiva**. Mostramos quanto cada prefeitura gastou em educação e saúde e, ao lado,
alguns resultados já publicados. Usamos só divisões simples, medianas e quartis.
**O que não é:** não é medida de eficiência, não estima efeito do gasto sobre o resultado, não faz previsão nem
teste estatístico. Dois municípios com o mesmo gasto podem ter resultados diferentes por muitos outros motivos
(renda das famílias, idade da população, gasto do estado e da União no mesmo território, qualidade da gestão…).

## 1. Fontes (dado oficial)

| Dado | Fonte | Edição |
|---|---|---|
| Despesa liquidada nas funções **12 – Educação** e **10 – Saúde** | Tesouro Nacional, SICONFI, *Declaração de Contas Anuais* (DCA), Anexo I-E, pela API `apidatalake.tesouro.gov.br/ords/siconfi/tt/dca` | exercício 2025 (2024 em 58 municípios que não entregaram a de 2025) |
| Receita corrente e deduções | SICONFI, DCA Anexo I-C, mesmo exercício | idem |
| População | IBGE, estimativas populacionais (mesmo ano da DCA) | 2025 (ou 2024) |
| Matrículas da rede municipal | INEP, microdados do Censo Escolar (`QT_MAT_BAS` da `Tabela_Matricula`, escolas com `TP_DEPENDENCIA = 3` na `Tabela_Escola`) | 2025 |
| IDEB anos iniciais, rede municipal | INEP | 2023 |
| Mortalidade infantil | Ministério da Saúde, SIM (óbitos < 1 ano) ÷ SINASC (nascidos vivos) | 2025 |
| Leitos hospitalares | CNES (Ministério da Saúde) | 04/2025 |

Por que **despesa liquidada**? Na execução do orçamento há três estágios: *empenho* (a prefeitura reserva o
dinheiro), *liquidação* (confirma que o serviço foi prestado ou o bem entregue) e *pagamento*. A liquidada é a
medida usual de "gasto realizado" no ano.

O Anexo I-E traz a despesa por função **sem as despesas intraorçamentárias** (pagamentos entre órgãos da própria
prefeitura, como a contribuição patronal ao regime próprio de previdência), que a DCA só informa como um total.
Conferência: a soma das funções (R$ 1.289 bi) mais o total intraorçamentário dá R$ 1.357 bi, contra R$ 1.353 bi de
despesa total no Anexo I-D dos mesmos 5.484 municípios (diferença de 0,3%).

## 2. As contas (cálculo do projeto), com exemplo: Cuiabá (MT), DCA 2025

**Gasto em educação por habitante** = despesa liquidada em Educação ÷ população do mesmo ano

> R$ 1.013.625.098 ÷ 691.875 hab. = **R$ 1.465 por habitante**

**Gasto em saúde por habitante** = despesa liquidada em Saúde ÷ população

> R$ 1.340.435.282 ÷ 691.875 = **R$ 1.937 por habitante**

**Gasto em educação por aluno** = despesa liquidada em Educação ÷ matrículas da educação básica na rede municipal

> R$ 1.013.625.098 ÷ 59.411 matrículas = **R$ 17.061 por aluno**

Conferência: o total da educação básica no arquivo é de 46,0 milhões de matrículas em 2025 (23,1 milhões na rede
municipal), o mesmo número divulgado pelo INEP (cerca de 46 milhões, queda de 1 milhão sobre 2024).
Cuidado: a função Educação inclui coisas que
não variam com o número de alunos da rede (transporte de alunos da rede estadual, administração, obras). Serve para
comparar municípios parecidos, não como "custo do aluno".

**Educação (ou saúde) / receita corrente** = despesa liquidada na função ÷ (receita corrente bruta − deduções)

> Receita corrente líquida de deduções = R$ 4.801.906.617 − R$ 251.506.077 = R$ 4.550.400.540
> Educação: 1.013.625.098 ÷ 4.550.400.540 = **22,3%** · Saúde: 1.340.435.282 ÷ 4.550.400.540 = **29,5%**

**Atenção: isto não é o índice constitucional.** A Constituição (art. 212) manda aplicar ao menos 25% da *receita
resultante de impostos, incluídas as transferências* em manutenção e desenvolvimento do ensino, e a LC 141/2012
manda aplicar 15% dessa mesma base em ações e serviços públicos de saúde. Essa base (impostos próprios mais as
transferências constitucionais de impostos, como FPM e cota do ICMS) é menor que a receita corrente, que também
inclui transferências do SUS, do FUNDEB, convênios, taxas e contribuições; e nem toda despesa da função conta para o
mínimo. Os índices oficiais são apurados no SIOPE (educação) e no SIOPS (saúde). Mostramos 25% e 15%
apenas como referência de ordem de grandeza. Dois municípios com gasto declarado maior que a receita corrente
(dado inconsistente) ficam fora desta razão.

## 3. Grupos de porte, medianas e quartis

Comparar Borá (SP, 932 habitantes) com São Paulo não faz sentido: municípios pequenos têm custos fixos (uma escola,
uma unidade de saúde) divididos por pouca gente. Por isso cada município é comparado com os do **mesmo porte**:

| Grupo | População | Municípios com DCA |
|---|---|---|
| até 5 mil | < 5.000 | 1.280 |
| 5 a 20 mil | 5.000 – 19.999 | 2.531 |
| 20 a 50 mil | 20.000 – 49.999 | 1.069 |
| 50 a 100 mil | 50.000 – 99.999 | 342 |
| 100 a 500 mil | 100.000 – 499.999 | 290 |
| mais de 500 mil | ≥ 500.000 | 47 |

**Mediana:** ordene os valores; a mediana é o do meio (metade dos municípios fica abaixo, metade acima). Usamos a
mediana, e não a média, porque poucos municípios com valores muito altos puxariam a média para cima.
Calculada com `pandas.Series.quantile` (interpolação linear entre os dois valores centrais quando *n* é par).

**Quartil no grupo:** ordene os municípios do grupo pelo indicador e divida em quatro partes iguais. O 1º quartil
são os 25% com menores valores, o 4º os 25% com maiores. Fórmula: com *i* = número de municípios do grupo com valor
estritamente menor e *n* = total do grupo, quartil = ⌊4·i/n⌋ + 1 (empates ficam no mesmo quartil; por isso, onde muitos
municípios têm zero, como óbitos infantis em cidades pequenas, todos os zeros caem no 1º quartil). "Maior" não quer dizer "melhor": na mortalidade infantil, menor é melhor.

> Exemplo: no grupo "mais de 500 mil" (47 municípios), a mediana do gasto em educação por habitante é R$ 1.188 e o
> 3º quartil (p75) é R$ 1.404. Cuiabá, com R$ 1.465, fica no **4º quartil** do grupo. A ficha mostra ainda a
> mediana de Mato Grosso (R$ 2.267, todos os portes) e a do Brasil (R$ 2.149).

## 4. O gráfico de dispersão

Cada ponto é um município do grupo escolhido: no eixo horizontal o gasto, no vertical o resultado. As duas linhas
tracejadas são as medianas do grupo e dividem o gráfico em quatro quadrantes (gasta acima/abaixo da mediana ×
resultado acima/abaixo da mediana). **Não há linha de tendência nem correlação calculada**: o gráfico só mostra onde
cada município está em relação aos parecidos. Os eixos são cortados nos percentis 1 e 99 para que poucos extremos
não espremam os demais (os de fora aparecem na borda); valores em R$ usam escala logarítmica.

## 5. Limitações

- **Qualidade da declaração:** a DCA é preenchida pela própria prefeitura; erros de classificação entre funções
  acontecem. 10 municípios não entregaram a DCA de 2025 nem a de 2024 e ficam sem dado de gasto.
- **Anos diferentes:** gasto e matrículas de 2025, IDEB de 2023, mortalidade de 2025. O IDEB 2023 reflete
  anos de gasto anteriores.
- **Quem gasta não é só a prefeitura:** estado e União também financiam escolas e hospitais no município; os leitos
  ficam onde está o hospital e atendem a região.
- **Taxas instáveis em municípios pequenos:** com 20 nascimentos, um óbito infantil vira 50 por mil.
- **Sem causalidade:** nada aqui permite dizer que gastar mais melhora (ou não) o resultado.

## Referências

- BRASIL. Constituição Federal de 1988, art. 198, §2º e art. 212.
- BRASIL. Lei Complementar nº 141, de 13 de janeiro de 2012 (mínimos em saúde).
- BRASIL. Lei nº 4.320, de 17 de março de 1964 (estágios da despesa: empenho, liquidação, pagamento).
- BRASIL. Ministério do Planejamento. Portaria nº 42, de 14 de abril de 1999 (classificação funcional da despesa).
- SECRETARIA DO TESOURO NACIONAL. *Manual de Contabilidade Aplicada ao Setor Público* (MCASP) e instruções de
  preenchimento da DCA. Disponível em: https://siconfi.tesouro.gov.br/.
- INEP. Microdados do Censo Escolar da Educação Básica 2025. Disponível em:
  https://www.gov.br/inep/pt-br/acesso-a-informacao/dados-abertos/microdados/censo-escolar.
