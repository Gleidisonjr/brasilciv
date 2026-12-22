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

## 5. Minha Casa, Minha Vida

**Fonte.** Ministério das Cidades, Secretaria Nacional de Habitação (SNH), página oficial “Bases de Dados do Programa
Minha Casa, Minha Vida” (<https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/bases-de-dados-do-programa-minha-casa-minha-vida>),
para onde apontam os recursos do conjunto `dados-do-programa-minha-casa-minha-vida-pmcmv` do portal
`dadosabertos.cidades.gov.br` (este portal responde HTTP 403 a servidores fora do Brasil; os arquivos em `www.gov.br` não).
Coleta: `tools/coleta_mcmv.py` (GitHub Actions) → `raw_mcmv/`. Bases usadas:

| Base | Unidade de registro | Posição | Campos usados |
|---|---|---|---|
| MCMV Subsidiado (OGU) — empreendimentos | um empreendimento | 31/10/2026 (arquivo de 27/11/2026) | `cod_ibge`, `dt_assinatura`, `txt_modalidade`, `txt_situacao_empreendimento`, `qtd_uh`, `qtd_uh_entregues`, `qtd_uh_distratadas` |
| MCMV Financiado FGTS — sintético | município × ano | 27/11/2026 | `cod_ibge`, `num_ano_financiamento`, `qtd_uh_financiadas` |
| MCMV Financiado FGTS — sintético (edição anterior) | município × ano × mês × faixa | 24/07/2026 | `txt_compatibilidade_faixa_renda` (só para a divisão por faixa) |

**Contas (todas descritivas).** Com *m* = município, *a* = ano de assinatura (2009 ≤ *a* ≤ 2026) e *D*ₘ = domicílios
particulares permanentes ocupados no Censo 2022:

- Unidades contratadas: *U*ₘ = Σₐ (`qtd_uh` OGU)ₘ,ₐ + Σₐ (`qtd_uh_financiadas` FGTS)ₘ,ₐ (inclui unidades depois distratadas,
  que a base OGU mantém em `qtd_uh`; elas são mostradas à parte).
- Mesma soma restrita a 2023 ≤ *a* ≤ 2026 (fase atual, Lei 14.620/2023).
- Lentes: *U*ₘ ÷ *D*ₘ × 1.000 (“unidades por mil domicílios”) e entregues OGU ÷ *D*ₘ × 1.000. Em hexágonos que juntam
  municípios, soma dos numeradores ÷ soma dos denominadores, com a mesma partição município → hexágono das outras lentes.
- Participações (faixa, modalidade, % entregue) = parte ÷ total.

O código IBGE das bases tem 6 dígitos (sem o verificador, às vezes com ponto: `520.140`); é ligado ao código de 7 dígitos
pelos 6 primeiros. Todos os registros OGU foram ligados; no FGTS, 4 linhas sem código ficam só no total nacional. Contratos
OGU com assinatura em 2007–2008 (anteriores à Lei 11.977/2009, incorporados à base) ficam fora do recorte 2009–2026.

**Conferência.** 2009–2026: 2.203.447 unidades OGU (1.750.368 entregues; 55.995 distratadas) + 8.118.112 FGTS = 10.321.559,
em 5.544 municípios. 2023–2026: 2.726.778 (OGU 329.413 + FGTS 2.397.365). O balanço do Ministério das Cidades de 15/12/2026
divulgou “cerca de 2,9 milhões de moradias contratadas desde 2023” (número arredondado). A diferença (≈ −6%) tem explicações prováveis, não verificadas uma a uma:
(i) as bases têm corte em 31/10 (OGU) e 27/11/2026 (FGTS); (ii) o balanço conta como contratação as obras OGU retomadas, que na
base guardam a data original de assinatura (anterior a 2023); (iii) o balanço inclui linhas que estas bases não detalham
(por exemplo, financiamentos com recursos do Fundo Social na faixa 4). Os números do painel são os das bases, não os do balanço.

**Faixa de renda.** O subsidiado OGU corresponde à faixa de menor renda (antiga Faixa 1 / atual Faixa 1 urbana e rural),
descrito por modalidade. No FGTS, a edição de 24/07/2026 traz a compatibilidade com as faixas 1 a 4 (2,03 mi; 4,06 mi;
1,48 mi; 0,06 mi; 0,22 mi sem faixa); a edição de novembro não tem mais essa coluna, por isso a divisão por faixa é mostrada
com a posição de julho e não é somada às contas de novembro.

## Limitações

- Censo: retrato de 2022; condição de ocupação declarada pelo morador; sigilo estatístico em células pequenas.
- FJP: dado amostral (PNAD Contínua) com margem de erro, sobretudo em UFs pequenas e RMs; o painel mostra os números
  como publicados e não calcula intervalos.
- FipeZAP: preços pedidos em anúncios, só em cidades grandes e médias; cidades entram na pesquisa em datas diferentes.
- IVG-R: cobre só imóveis financiados e regiões metropolitanas selecionadas.
- MCMV: “unidades por mil domicílios” não é a cobertura do programa (numerador de vários anos, denominador de 2022, e uma
  família pode aparecer em mais de uma base); a entrega só é informada para o OGU; as bases são revisadas a cada edição
  trimestral (contratos distratados, retomadas), então os totais de anos passados podem mudar.
- Percentuais de hexágonos são ponderados pela parte de cada município dentro do hexágono (mesma regra das demais lentes).

## Referências

- FUNDAÇÃO JOÃO PINHEIRO. *Déficit habitacional no Brasil: 2022*; *2023*; *2024*. Belo Horizonte: FJP. Disponível em:
  <https://fjp.mg.gov.br/deficit-habitacional-no-brasil/>.
- FUNDAÇÃO JOÃO PINHEIRO. *Déficit habitacional municipal no Brasil 2010*. Belo Horizonte: FJP, 2013.
- IBGE. *Censo Demográfico 2022: características dos domicílios*. Rio de Janeiro: IBGE. Tabelas SIDRA 4712 e 9928.
- FIPE. *Índice FipeZAP de preços de imóveis anunciados: notas metodológicas*. São Paulo: Fipe. Disponível em:
  <https://www.fipe.org.br/pt-br/indices/fipezap/>.
- BANCO CENTRAL DO BRASIL. *Índice de Valores de Garantia de Imóveis Residenciais Financiados (IVG-R)*. SGS, série 21340.
- BRASIL. Ministério das Cidades. Secretaria Nacional de Habitação. *Bases de Dados do Programa Minha Casa, Minha Vida*
  (MCMV Subsidiado – Empreendimentos; MCMV Financiado com FGTS – dados sintéticos) e *Dicionários de dados SNH* (2025).
  Brasília: MCID, 2026. Disponível em: <https://www.gov.br/cidades/pt-br/acesso-a-informacao/acoes-e-programas/habitacao/programa-minha-casa-minha-vida/bases-de-dados-do-programa-minha-casa-minha-vida>. Acesso em: 22 dez. 2026.
- BRASIL. Lei nº 11.977, de 7 de julho de 2009 (institui o PMCMV); Lei nº 14.620, de 13 de julho de 2023 (novo MCMV).
