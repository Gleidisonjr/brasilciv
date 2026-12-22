# Mercado de trabalho: metodologia (análise descritiva)

Passo `trabalho` do pipeline (`pipeline_br/trabalho_br.py`), coleta em `tools/coleta_trabalho2.py` (GitHub Actions),
painel **Trabalho** no site (`web/js/ext/trabalho/`). Tudo aqui é **estatística descritiva**: contagens, somas,
médias, medianas e razões entre médias. Não há regressão, modelo, previsão nem teste de hipótese.

## 1. Perguntas que o módulo responde

1. Quanto ganha, em média e na mediana, quem tem emprego formal em cada município?
2. Qual a diferença bruta entre a remuneração média de mulheres e homens, e de pessoas negras e brancas?
3. Essa diferença aparece também *dentro* de um mesmo setor e de um mesmo nível de escolaridade?
4. Qual a participação das mulheres no emprego formal e qual a escolaridade dos vínculos?
5. Quanto do trabalho, em cada estado, é informal?

## 2. Fontes

| Fonte | Edição | Unidade | O que se usa |
|---|---|---|---|
| RAIS, microdados de vínculos (MTE/PDET), `ftp.mtps.gov.br/pdet/microdados/RAIS/2025/RAIS_VINC_PUB_*.7z` | RAIS 2025 (ano-base 2025, vínculos em 31/12/2025) | vínculo empregatício | município do estabelecimento, vínculo ativo em 31/12, remuneração nominal de dezembro, sexo, raça/cor, escolaridade, subsetor IBGE |
| PNAD Contínua trimestral (IBGE), SIDRA tabelas 8529, 4093 e 6402 | 4º tri 2024 a 3º tri 2026 | UF e Brasil | taxa de informalidade, total, por sexo e por cor/raça |
| Censo Demográfico 2022 (IBGE), trabalho e rendimento | 2022 | município | contribuição dos ocupados à previdência — ver §6 |

A RAIS é um **registro administrativo** (declaração obrigatória dos empregadores), não uma amostra: cobre todo o
emprego formal (CLT, estatutários, temporários, avulsos), mas **não cobre** o trabalho informal nem os autônomos. Por
isso a informalidade vem de outra fonte, a PNAD Contínua, que é uma pesquisa domiciliar amostral.

## 3. Como os microdados viram tabelas

Os arquivos da RAIS têm dezenas de milhões de linhas (um vínculo por linha). Eles são baixados e lidos **dentro do
GitHub Actions** (a rede local do projeto não alcança o FTP do governo) e reduzidos ali mesmo; nenhum dado individual
sai do Actions. Para cada vínculo:

- **Filtro**: `Ind Vínculo Ativo 31/12 = 1` (o *estoque* de empregos, mesmo conceito do número oficial da RAIS).
- **Remuneração**: `Vl Rem Dezembro Nom`, em R$ correntes de dezembro de 2025, sem 13º salário. Médias e medianas usam
  só os vínculos ativos **com remuneração de dezembro > 0** (quem foi admitido no fim de dezembro, estava afastado ou
  teve a remuneração declarada em outro campo fica fora do cálculo de salário, mas conta como vínculo).
- **Sexo**: 1 masculino, 2 feminino.
- **Cor/raça** (classificação do IBGE): branca (2); **negra** = preta (4) + parda (8), como no IBGE e na literatura
  brasileira; outras = indígena (1) e amarela (6); não informada (9) fica fora das comparações por raça.
- **Escolaridade** (`Escolaridade Após 2005`, 11 categorias) agrupada em 5 faixas: fundamental incompleto (1–4, inclui
  analfabetos), fundamental completo/médio incompleto (5–6), médio completo/superior incompleto (7–8), superior
  completo (9), mestrado ou doutorado (10–11).
- **Setor**: `IBGE Subsetor` (25 subsetores da classificação IBGE usada pela RAIS).
- **Município**: o do **estabelecimento** (onde se trabalha), não o de residência.

Saídas do Actions (todas agregadas): município × sexo × cor/raça × escolaridade e UF × sexo × cor/raça × subsetor ×
escolaridade com três números por célula — vínculos ativos *n*, vínculos com remuneração *n<sub>r</sub>* e soma da
remuneração *S*; medianas exatas por município e por UF; e um histograma da remuneração (faixas de R$ 10) por UF para
a mediana do Brasil.

## 4. Fórmulas

Para um grupo *g* (por exemplo, mulheres do município *m*):

- **Remuneração média**: \( \bar{w}_g = S_g / n_{r,g} \), onde \(S_g = \sum_{i \in g} w_i\).
  Como as células guardam somas e contagens, a média de qualquer agregado (UF, setor, hexágono do mapa) é exata:
  basta somar \(S\) e \(n_r\) antes de dividir.
- **Remuneração mediana**: o valor que deixa metade dos vínculos abaixo e metade acima. Calculada exatamente, a partir
  dos valores individuais, para municípios e UFs. Para o Brasil, vem do histograma em faixas de R$ 10 com interpolação
  linear dentro da faixa (erro máximo de R$ 10). Medianas **não se somam**: no mapa, cada hexágono mostra a mediana do
  município que ocupa a maior parte dele.
- **Razão mulheres/homens**: \( R_{MH} = \bar{w}_{mulheres} / \bar{w}_{homens} \).
  *Leitura*: 0,85 significa que as mulheres ganham, em média, 85% do que ganham os homens (15% a menos).
  O Sumário Executivo do MTE expressa o mesmo número como "mulheres ganham X% menos" = \(1 - R_{MH}\).
- **Razão negros/brancos**: \( R_{NB} = \bar{w}_{negros} / \bar{w}_{brancos} \).
- **Razão dentro de um setor *s*** (ou faixa de escolaridade *e*): a mesma conta restrita aos vínculos daquele setor:
  \( R_{MH,s} = \bar{w}_{mulheres,s} / \bar{w}_{homens,s} \). É só uma comparação de médias por grupo, lado a lado.
- **Participação feminina**: \( n_{mulheres} / (n_{mulheres} + n_{homens}) \) entre os vínculos ativos.
- **Escolaridade dos vínculos**: \( n_{faixa} / n_{escolaridade\ informada} \) (ex.: % com superior completo ou mais).
- **Taxa de informalidade (IBGE)**: ocupados informais ÷ ocupados × 100, onde informais são empregados do setor privado
  e trabalhadores domésticos sem carteira, empregadores e conta-própria sem CNPJ e trabalhadores familiares
  auxiliares. Valor publicado pelo IBGE, não recalculado aqui.

### Regra de tamanho mínimo

Uma razão ou média de grupo só é publicada quando **cada** grupo comparado tem pelo menos **30 vínculos com
remuneração** (`MIN_N` no código). Em municípios pequenos, poucos salários altos mudam muito a média; abaixo desse
limite o campo fica vazio. O limite é convenção prática para evitar números instáveis, não um teste estatístico.

## 5. Como ler (e como não ler) a diferença salarial

A razão mulheres/homens e a razão negros/brancos são **diferenças brutas**. Elas comparam médias de grupos que diferem
em muitas coisas ao mesmo tempo: setor, ocupação, escolaridade, jornada contratada, tempo de emprego, tamanho da
empresa, região. Uma razão de 0,85 **não** quer dizer que uma mulher ganha 15% menos que um homem no mesmo cargo; quer
dizer que, somando todos os empregos formais do lugar, a remuneração média das mulheres é 15% menor.

As tabelas por setor e por escolaridade são um primeiro passo descritivo para separar essas coisas: se a razão
continua abaixo de 1 *dentro* de cada setor e de cada faixa de escolaridade, a diferença não se explica só pela
distribuição dos grupos entre setores ou níveis de estudo. Ir além disso (controlar várias características ao mesmo
tempo, decompor a diferença) exige métodos econométricos — por exemplo, a decomposição de Oaxaca (1973) e Blinder
(1973) — que estão **fora do escopo** deste módulo.

Outros cuidados:

- **Jornada**: a remuneração é mensal, não por hora. Grupos com mais jornada parcial (em geral, mulheres) têm média
  mensal menor mesmo com o mesmo salário-hora.
- **Média × mediana**: a média é puxada por salários muito altos; a mediana mostra o "vínculo típico". Por isso o
  painel mostra as duas.
- **Vínculo ≠ pessoa**: quem tem dois empregos aparece duas vezes.
- **Raça/cor** é declarada pelo empregador na RAIS (não autodeclarada como no Censo); há vínculos sem informação.
- **Administração pública** pesa muito em municípios pequenos e tem estrutura salarial própria.
- **Informalidade por UF**: a PNAD é amostral (há coeficiente de variação publicado na tabela 8529); no mapa, todos os
  hexágonos de um estado recebem o mesmo valor, pois não existe estimativa municipal na PNAD.

## 6. Censo 2022 (informalidade municipal)

O Censo 2022 publicou em 2025 os resultados de trabalho e rendimento. A coleta (`tools/coleta_trabalho2.py censo`)
procura no catálogo do IBGE tabelas do Censo com período 2022, nível município e tema previdência/posição na
ocupação. Usou-se a tabela **10264** (ocupados de 14 anos ou mais por sexo, cor ou raça, contribuição para instituto
de previdência oficial no trabalho principal e grandes grupos de ocupação), baixada UF a UF (o SIDRA limita 100 mil
valores por consulta). Indicador: \( \text{não contribuintes} / \text{ocupados} \), total e por sexo, para os 5.570
municípios que existiam em 2022. Não é a taxa oficial de informalidade (que olha carteira assinada e CNPJ), mas mede a mesma ideia de
proteção social e é o único dado municipal do tema. É de 2022, anterior à RAIS 2025 e à PNAD 2026.

## 7. Conferência com os totais oficiais

O passo compara os agregados do Brasil com o Sumário Executivo da RAIS 2025 (MTE): vínculos ativos em 31/12, médias e
medianas por sexo. A tabela de conferência fica em `web/data/trabalho.json` (`conferencia`) e na aba "Conferência" do
painel.

Resultado (Brasil, RAIS 2025):

| Indicador | Oficial (MTE) | Calculado | Desvio |
|---|---|---|---|
| Remuneração média | R$ 4.434,38 | R$ 4.434,13 | −0,01% |
| Média homens | R$ 4.691,27 | R$ 4.690,97 | −0,01% |
| Média mulheres | R$ 4.128,13 | R$ 4.127,94 | 0,00% |
| Mediana | R$ 2.740,56 | R$ 2.740,60 | 0,00% |
| Mediana homens | R$ 2.891,21 | R$ 2.891,39 | +0,01% |
| Mediana mulheres | R$ 2.549,07 | R$ 2.549,15 | 0,00% |
| Vínculos ativos em 31/12 (sem abandonados) | 59.970.945 | 59.970.945 | 0,00% |
| Vínculos nos recortes por sexo, raça, setor e escolaridade | 59.970.945 | 60.691.770 | +1,20% |

Médias e medianas batem com o oficial (diferenças de centavos, de arredondamento e da mediana do Brasil por
histograma). A diferença de 1,2% no número de vínculos tem causa conhecida: os microdados trazem 720.825 vínculos
ativos marcados como **abandonados** (campo do eSocial), que o Sumário Executivo não conta (60.691.770 − 720.825 =
59.970.945). O total de vínculos do painel é o oficial. Os recortes por sexo, cor ou raça, setor e escolaridade vieram
da coleta já somados com os abandonados e não podem ser refeitos: usam essa base, dita em `rais.base` no
`trabalho.json`. Veja `docs/metodologia/numeros-de-referencia.md`. Razão das médias no
Brasil: mulheres/homens 0,88 (mulheres ganham em média 12,0% menos, como no Sumário); negros/brancos 0,68.

Censo 2022: a soma dos municípios dá 88.679.486 ocupados (oficial do Brasil 88.679.494; a diferença de 8 pessoas vem
do arredondamento da expansão da amostra por município) e 32,75% de não contribuintes, igual ao oficial.

Cobertura: 5.571 códigos de município com vínculos na RAIS (inclui os 3.066 vínculos com município ignorado,
fora do mapa); razão mulheres/homens publicada em 5.546 municípios e negros/brancos em 5.178 (regra dos 30 vínculos).


## 8. Onde está cada coisa

| Item | Local |
|---|---|
| Lentes do mapa (tema "Trabalho e renda") | `rais_rem_media_2025`, `rais_rem_mediana_2025`, `rais_razao_mulheres_homens`, `rais_razao_negros_brancos`, `rais_part_feminina`, `rais_pct_superior`, `pnad_informalidade_uf` |
| Colunas por município (`counties.json`) | `rais_rem_media_2025`, `rais_rem_mediana_2025`, `rais_rem_media_{h,m,b,n}_2025`, `rais_rem_mediana_{h,m,b,n}_2025`, `rais_razao_mulheres_homens`, `rais_razao_negros_brancos`, `rais_part_feminina`, `rais_pct_superior`, `rais_pct_medio_mais`, `rais_pct_fund_incompleto` |
| Tabelas Brasil/UF por setor e escolaridade, PNAD, conferência | `web/data/trabalho.json` |
| Dados brutos agregados | `raw_trabalho2/` (branches `coleta-trabalho2-*`) |

As colunas novas também aparecem no painel **Dados** (ficha, comparar, baixar CSV) e no **Pergunte** (SQL), que leem o
`counties.json` sem lista fixa.

## Referências

- BRASIL. Ministério do Trabalho e Emprego. *RAIS 2025: Sumário Executivo*. Brasília: MTE, 2026.
- BRASIL. Ministério do Trabalho e Emprego. *Manual de Orientação da RAIS* e dicionário dos microdados (PDET).
- IBGE. *Pesquisa Nacional por Amostra de Domicílios Contínua: notas metodológicas*. Rio de Janeiro: IBGE.
- IBGE. *Síntese de Indicadores Sociais*. Rio de Janeiro: IBGE (conceito de informalidade e de população negra).
- IBGE. *Censo Demográfico 2022: trabalho e rendimento — resultados da amostra*. Rio de Janeiro: IBGE, 2025.
- BLINDER, A. S. Wage discrimination: reduced form and structural estimates. *Journal of Human Resources*, v. 8, n. 4,
  p. 436–455, 1973. (citado só para indicar o próximo passo, não usado aqui)
- OAXACA, R. Male-female wage differentials in urban labor markets. *International Economic Review*, v. 14, n. 3,
  p. 693–709, 1973. (idem)
