# Moradia: metodologia

Esta parte do projeto **só reúne e descreve números publicados** por órgãos oficiais e institutos de pesquisa. Não há
modelo, previsão, regressão nem índice próprio. As únicas contas feitas aqui são razões simples (percentuais e
variações), e a interface marca cada número como **dado oficial** (copiado da fonte) ou **cálculo** (conta simples
com números oficiais).

Código: coleta em `tools/coleta_moradia.py` (roda no GitHub Actions), tratamento em `pipeline_br/moradia_br.py`
(passo `moradia` do pipeline), painel em `web/js/ext/moradia/`. Saídas: colunas novas em `web/data/counties.json`,
lentes do grupo **Moradia** em `web/data/lenses.json`, séries em `web/data/moradia.json` e fontes em `web/data/sources.json`.

## 1. Domicílios do Censo 2022 (IBGE)

| O quê | Tabela SIDRA | Nível |
|---|---|---|
| Domicílios particulares permanentes ocupados, moradores e média de moradores | 4712 | município |
| Domicílios particulares permanentes ocupados por condição de ocupação (total de tipo de parede e de tipo de domicílio) | 9928 | município |

**Conceitos (IBGE).** *Domicílio particular permanente ocupado*: moradia construída para habitação com pelo menos um
morador na data de referência (31/07/2022). *Condição de ocupação*: próprio (já pago, herdado ou ganho; ou ainda
pagando), alugado, cedido (por empregador, por familiar ou de outra forma) e outra condição.

**Contas.** Para um município *m*:

- moradores por domicílio = moradores(m) ÷ domicílios(m) (é a média que o IBGE publica);
- % alugados = domicílios alugados(m) ÷ domicílios ocupados(m); idem para próprios, próprios ainda pagando e cedidos.

No mapa, um hexágono pode cobrir partes de vários municípios. O valor do hexágono é a **soma dos numeradores ÷ soma
dos denominadores** dos pedaços de município dentro dele (média ponderada), nunca a média simples de percentuais.

**Conferência.** Brasil: 72.456.368 domicílios ocupados e 202.083.020 moradores (2,79 por domicílio) na tabela 4712.
Na tabela 9928 o total é 72.461.369; a diferença (0,007%) vem das duas divulgações do Censo e do controle de
sigilo do IBGE, que perturba levemente células pequenas (em alguns municípios a soma das categorias difere do total
em 1 ou 2 domicílios). Os percentuais usam sempre o total da própria tabela 9928. Brasil: 71,3% próprios (62,5%
quitados e 8,7% ainda pagando), 22,2% alugados, 5,7% cedidos e 0,8% em outra condição. O símbolo “-” do SIDRA
(zero) é lido como 0.

## 2. Déficit habitacional (Fundação João Pinheiro)

A FJP calcula, em parceria com o Ministério das Cidades, o número de moradias que faltam ou precisam ser repostas.
O déficit é a soma de três componentes, sem dupla contagem (cada domicílio entra em um só):

1. **Habitação precária**: domicílios improvisados (locais não construídos para morar, contados pelo CadÚnico) e
   domicílios rústicos (paredes de taipa não revestida, madeira aproveitada etc.);
2. **Coabitação**: famílias que moram em cômodos e unidades domésticas conviventes que declaram querer outro domicílio;
3. **Ônus excessivo com aluguel urbano**: famílias com renda de até 3 salários mínimos que gastam 30% ou mais da renda
   com aluguel.

Déficit relativo = déficit ÷ total de domicílios particulares ocupados (PNAD Contínua + improvisados do CadÚnico).

**Edições usadas.** 2022, 2023 e 2024 (planilhas oficiais da FJP), por grande região, UF e regiões metropolitanas,
com componentes e faixas de renda. Conferência com os totais oficiais do Brasil: 6.215.313 (2022, 8,26%), 5.977.317
(2023, 7,63%) e 5.773.983 (2024, 7,41%); em todos os anos precária + coabitação + ônus = total.

**Mapa.** As edições recentes saem da PNAD Contínua, que é amostral e **não tem representatividade municipal**; por isso
a FJP não publica déficit por município. A lente “Déficit habitacional da UF” pinta todos os municípios de uma UF com o
mesmo valor oficial. Há também a lente “Déficit habitacional por município (2010)”, com o último recorte municipal
publicado pela FJP (Censo 2010: 6.940.691 domicílios, 12,1%); ela serve para comparar municípios entre si naquele ano,
não para descrever a situação atual, e usa a metodologia antiga (que não é comparável com a de 2022–2024).

**Componentes no painel.** Participação de cada componente = componente ÷ déficit total (cálculo).

## 3. Preços de imóveis anunciados (Índice FipeZAP)

Série histórica oficial da Fipe (planilha `fipezap-serieshistoricas.xlsx`): para cada cidade pesquisada e para o índice
nacional (50 cidades), preço médio de venda e de aluguel residencial **anunciados** em R$/m², número-índice e
rentabilidade do aluguel (aluguel ÷ preço de venda, ao mês), todos publicados pela Fipe. Os preços são médias móveis
de 3 meses de anúncios do portal ZAP; não são preços de transação.

Conta feita aqui: variação em 12 meses = valor do mês ÷ valor de 12 meses antes − 1.

Colunas no `counties.json` (só nas 56 cidades da pesquisa): `fipezap_venda_m2`, `fipezap_aluguel_m2`,
`fipezap_rentab_aluguel` (último mês publicado).

## 4. IVG-R (Banco Central)

Índice de Valores de Garantia de Imóveis Residenciais Financiados (SGS 21340), mensal desde março de 2001 (= 100).
Mede o valor de avaliação, feito pelos bancos, dos imóveis dados em garantia de financiamentos habitacionais nas
principais regiões metropolitanas. Mostrado como publicado, sem transformação.

## 5. Minha Casa Minha Vida (pendente)

O plano era trazer unidades contratadas e entregues por município e faixa (2009–2026) do portal de dados abertos do
Ministério das Cidades (`dadosabertos.cidades.gov.br`, conjunto “Dados do Programa Minha Casa Minha Vida”, dicionário
de dados da SNH). O portal respondeu **HTTP 403** a todas as requisições do coletor, que roda nos servidores do GitHub
fora do Brasil. Fica pendente até haver um acesso autorizado aos arquivos (por exemplo, baixá-los de uma rede no Brasil).

## Limitações

- Censo: retrato de 2022; condição de ocupação declarada pelo morador; sigilo estatístico em células pequenas.
- FJP: dado amostral (PNAD Contínua) com margem de erro, sobretudo em UFs pequenas e RMs; o painel mostra os números
  como publicados e não calcula intervalos.
- FipeZAP: preços pedidos em anúncios, só em cidades grandes e médias; cidades entram na pesquisa em datas diferentes.
- IVG-R: cobre só imóveis financiados e regiões metropolitanas selecionadas.
- Percentuais de hexágonos são ponderados pela parte de cada município dentro do hexágono (mesma regra das demais lentes).

## Referências

- FUNDAÇÃO JOÃO PINHEIRO. *Déficit habitacional no Brasil: 2022*; *2023*; *2024*. Belo Horizonte: FJP. Disponível em:
  <https://fjp.mg.gov.br/deficit-habitacional-no-brasil/>.
- FUNDAÇÃO JOÃO PINHEIRO. *Déficit habitacional municipal no Brasil 2010*. Belo Horizonte: FJP, 2013.
- IBGE. *Censo Demográfico 2022: características dos domicílios*. Rio de Janeiro: IBGE. Tabelas SIDRA 4712 e 9928.
- FIPE. *Índice FipeZAP de preços de imóveis anunciados: notas metodológicas*. São Paulo: Fipe. Disponível em:
  <https://www.fipe.org.br/pt-br/indices/fipezap/>.
- BANCO CENTRAL DO BRASIL. *Índice de Valores de Garantia de Imóveis Residenciais Financiados (IVG-R)*. SGS, série 21340.
