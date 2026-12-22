# Demografia e previdência: metodologia

Este módulo é **descritivo**: só mostra contagens oficiais e razões simples entre elas (taxas, percentuais, índices).
Não há projeção, modelo, regressão nem estimativa feita pelo projeto. Na interface, cada número tem uma etiqueta:
**oficial** (publicado pela fonte) ou **cálculo** (conta simples feita pelo projeto com números oficiais).

Código: `tools/coleta_demografia.py` (coleta no GitHub Actions) → `raw_demografia/` → `pipeline_br/demografia_br.py`
→ `web/data/demografia.json`, `web/data/demografia_piramides.json` e colunas/lentes novas em `counties.json`/`lenses.json`.
Painel: botão **👥 População** (`web/js/ext/demografia/`).

## 1. Fontes

| Dado | Fonte | Tabela | Referência |
|---|---|---|---|
| População por sexo e grupo de 5 anos de idade, por município | IBGE, Censo 2022 (universo) | SIDRA 10089 | 31/07/2022 |
| Idem, para comparação | IBGE, Censo 2010 (universo, Sinopse) | SIDRA 3107 | 31/07/2010 |
| Pessoas de 5+ anos que não moravam no município 5 anos antes | IBGE, Censo 2022 (amostra) | SIDRA 10160 | 5 anos antes de 31/07/2022 |
| Pessoas de 5+ anos que não moravam na UF 5 anos antes, por UF de origem (UF e município de destino) | IBGE, Censo 2022 (amostra) | SIDRA 10159 | idem |
| As mesmas perguntas em 2010 | IBGE, Censo 2010 (amostra) | SIDRA 3207 e 3206 | 31/07/2005 → 31/07/2010 |
| População estimada 2026 | IBGE, estimativas para o TCU (já no projeto) | — | 01/07/2026 |
| Benefícios emitidos pelo INSS por município e grupo de espécie | Ministério da Previdência Social (dados do INSS) | `ben_municipios_especie_2025.xlsx` | dez/2025 e soma de jan–dez/2025 |
| PIB municipal | IBGE, PIB dos Municípios (já no projeto) | — | 2023 (último publicado) |

Conferências automáticas (rodam no pipeline e em `tests_br/test_demografia.py`):
- soma da população por idade em 2022 = **203.080.756** (total oficial do Censo 2022);
- soma em 2010 = **190.755.799** (total oficial do Censo 2010);
- índice de envelhecimento do Brasil 2022 = **55,2** e 2010 = **30,7**, os mesmos que o IBGE divulgou;
- crescimento anual 2010–2022 do Brasil = **0,52%**, o mesmo divulgado pelo IBGE;
- a soma dos saldos migratórios das 27 UFs é zero (quem sai de uma UF entra em outra);
- o total do INSS (R$ 950,0 bi pagos em 2025) bate com a linha "BRASIL" da própria planilha.

## 2. Estrutura etária

Com os grupos de 5 anos (0–4, 5–9, …, 95–99, 100+):

- **Jovens** = 0 a 14 anos; **idade ativa** = 15 a 64; **idosos** = 65 anos ou mais (convenção do IBGE e da ONU).
- **Índice de envelhecimento** = idosos ÷ jovens × 100. Lê-se "quantos idosos há para cada 100 jovens". Acima de 100,
  há mais idosos que jovens.
- **Razão de dependência** = (jovens + idosos) ÷ idade ativa × 100. Lê-se "quantas pessoas em idades tipicamente
  dependentes há para cada 100 em idade de trabalhar". É uma razão de idades, não de quem de fato trabalha.
- **Pirâmide etária**: cada barra é a parcela daquele sexo e grupo de idade no total da população (homens à esquerda,
  mulheres à direita). As barras são de 2022; o traço vertical mostra a mesma parcela em 2010. Comparar as formas mostra o
  envelhecimento: base mais estreita (menos nascimentos) e topo mais largo (mais idosos).

## 3. Crescimento observado

**Taxa geométrica anual** entre os dois censos (12 anos entre as datas de referência):

  r = (P₂₀₂₂ ÷ P₂₀₁₀)^(1/12) − 1

É a taxa constante que, aplicada todo ano, leva de P₂₀₁₀ a P₂₀₂₂ (como juros compostos). Municípios criados depois de 2010
não têm taxa.

**Por que não há taxa 2022 → 2026.** A estimativa de 2026 é mostrada ao lado do Censo, mas sem taxa de crescimento. O
IBGE calcula as estimativas a partir da população de 2022 **corrigida** pela Pesquisa de Pós-Enumeração (pessoas que o
Censo não conseguiu contar) e por registros de nascimentos, óbitos e migração; para 2022 essa população corrigida é de
210,9 milhões, 3,9% acima da contagem de 203,1 milhões. Assim, a diferença entre a estimativa de 2026 e o Censo 2022 mistura
crescimento verdadeiro com essa correção de cobertura e não pode ser lida como crescimento.

## 4. Migração (data fixa)

O Censo pergunta onde a pessoa morava **exatamente 5 anos antes** da data de referência. Por isso:
- só entram pessoas de 5 anos ou mais (as mais novas não tinham nascido);
- quem se mudou e voltou dentro dos 5 anos, ou se mudou duas vezes, conta no máximo uma vez;
- quem morreu ou emigrou para o exterior nesse período não aparece (não foi entrevistado no Brasil);
- os números vêm da **amostra** do Censo (questionário ampliado), expandida pelo IBGE; municípios pequenos têm mais
  incerteza amostral.

**Municípios.** O Censo 2022 publica quantas pessoas chegaram (não moravam no município 5 anos antes), mas ainda não publicou
quantas saíram de cada município. Então, por município, o painel mostra:
- **imigrantes de data fixa** (oficial) e **taxa de imigração** = imigrantes ÷ população de 5 anos ou mais × 100 (cálculo);
- quantos vieram de **outra UF** e do **exterior** (oficial);
- a **principal UF de origem** e sua parcela entre os que vieram de outra UF (cálculo; só quando são 30 pessoas ou mais).

**UFs.** A tabela 10159 dá, para cada UF de destino, de qual UF as pessoas vieram: é a matriz origem × destino completa
entre UFs. Dela saem:
- **imigrantes** de uma UF = soma da linha (quem chegou de outras UFs);
- **emigrantes** = soma da coluna (quem saiu dela para outras UFs);
- **saldo migratório** = imigrantes − emigrantes;
- **taxa líquida de migração** = saldo ÷ população de 5 anos ou mais da UF no Censo × 1.000 (por mil).

Pessoas vindas do exterior e "Brasil sem especificação/sem declaração" ficam fora do saldo entre UFs (não há como contar as
saídas para o exterior); quem veio do exterior aparece em linha separada. A camada **maiores fluxos** (desligada por
padrão) desenha os 15 maiores fluxos da matriz como arcos entre as capitais; o arco liga as UFs, não as cidades.

O Censo 2010 entra como comparação explícita, com as mesmas definições (data fixa 31/07/2005).

## 5. Benefícios do INSS

A planilha do Ministério da Previdência traz, por município, a quantidade e o valor líquido dos benefícios **emitidos**
(aposentadorias por idade, invalidez e tempo de contribuição; pensões por morte; auxílios; outros previdenciários; e
benefícios assistenciais e de legislação específica, sobretudo o BPC/LOAS). O município é o que consta no cadastro do benefício.

- **Benefícios por 100 habitantes** = benefícios de dez/2025 ÷ população estimada de 2025 (a que a própria planilha usa) × 100.
  Uma pessoa pode receber mais de um benefício, então isto **não** é "parcela da população que recebe".
- **Valor por habitante** = valor pago de janeiro a dezembro de 2025 ÷ população de 2025.
- **INSS em relação ao PIB** = valor pago em 2025 ÷ PIB municipal de 2023. Os anos são diferentes porque o PIB municipal
  mais recente é o de 2023; como o PIB nominal cresce de um ano para o outro, a razão fica um pouco acima da que seria com o PIB
  de 2025. Serve para comparar municípios entre si (onde os benefícios pesam mais na economia local), não como participação exata.
- A planilha municipal de 2026 ainda não foi publicada (o arquivo de um ano sai no ano seguinte); a coleta tenta 2026 e
  registra a ausência (HTTP 404) no relatório `coleta.json` da coleta.

## 6. Lentes no mapa (grupo "População e previdência")

Nos hexes, cada razão é feita somando numerador e denominador dos municípios do hex (na proporção da área de cada município
que cai no hex) e dividindo depois, nunca tirando média de taxas. Hexes com denominador muito pequeno ficam sem cor.

| Lente | Numerador | Denominador |
|---|---|---|
| Índice de envelhecimento (2022) | pessoas 65+ | pessoas 0–14 (× 100) |
| Razão de dependência (2022) | 0–14 + 65+ | 15–64 (× 100) |
| Crescimento da população 2010–2022 | pop. 2022 | pop. 2010 (taxa geométrica anual) |
| Recém-chegados (Censo 2022) | imigrantes de data fixa | pop. de 5+ anos |
| Benefícios do INSS (dez/2025) | benefícios | pop. 2025 (× 100) |
| INSS em relação ao PIB | valor pago em 2025 | PIB 2023 |

## 7. Limitações

- Migração por município: só entradas (o Censo 2022 ainda não publicou saídas por município).
- Migração é amostral; em municípios pequenos a incerteza é grande.
- Estimativa de 2026 não comparável diretamente à contagem do Censo (ver seção 3).
- INSS ÷ PIB compara anos diferentes (2025 e 2023).
- Benefícios por habitante conta benefícios, não pessoas.

## Referências

- IBGE. *Censo Demográfico 2022: população por idade e sexo — resultados do universo*. Rio de Janeiro: IBGE, 2023.
- IBGE. *Censo Demográfico 2022: migração e deslocamento — resultados da amostra*. Rio de Janeiro: IBGE, 2025.
- IBGE. *Censo Demográfico 2010: características da população e dos domicílios — resultados do universo*. Rio de Janeiro: IBGE, 2011.
- IBGE. *Estimativas da população residente no Brasil e Unidades da Federação com data de referência em 1º de julho de 2024*
  (nota metodológica sobre a conciliação demográfica e a Pesquisa de Pós-Enumeração). Rio de Janeiro: IBGE, 2024.
- CARVALHO, J. A. M.; SAWYER, D. O.; RODRIGUES, R. N. *Introdução a alguns conceitos básicos e medidas em demografia*.
  2. ed. São Paulo: ABEP, 1998.
- RIGOTTI, J. I. R. Dados censitários e técnicas de análise das migrações no Brasil: avanços e lacunas. In: CUNHA, J. M. P. (org.).
  *Mobilidade espacial da população: desafios teóricos e metodológicos para o seu estudo*. Campinas: NEPO/Unicamp, 2011.
- BRASIL. Ministério da Previdência Social. *Benefícios emitidos pelo INSS nos municípios brasileiros — 2025*. Brasília: MPS, 2026.
