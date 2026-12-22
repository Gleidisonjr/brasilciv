# Comércio exterior por município (ComexStat) — metodologia

> Análise **descritiva**: somas de valores oficiais e contas simples sobre elas (participações, contagens, índice de
> concentração e variação). Nenhum modelo, previsão ou inferência.

## 1. De onde vêm os dados

| O quê | Arquivo oficial (MDIC/SECEX, base do ComexStat) | Para que serve aqui |
|---|---|---|
| Exportações e importações por **município × país × SH4 × mês** | `comexstat-bd/mun/EXP_<ano>_MUN.csv`, `IMP_<ano>_MUN.csv` | cesta do município, lentes, rankings |
| Exportações por **NCM × URF × via × país × mês** | `comexstat-bd/ncm/EXP_<ano>.csv` | rotas URF → país; pesos do fator agregado |
| Tabelas auxiliares | `tabelas/PAIS.csv`, `URF.csv`, `VIA.csv`, `NCM.csv`, `NCM_SH.csv`, `NCM_FAT_AGREG.csv` | nomes, fator agregado |
| Totais oficiais do Brasil | API `https://api-comexstat.mdic.gov.br/general` | conferência |

- **Períodos**: 2025 (ano inteiro) e 2026 acumulado até o último mês publicado (**jan–nov/2026**, base atualizada em
  04/12/2026). Para comparar 2026 com 2025 usamos **os mesmos meses** (jan–nov de cada ano).
- **Valor**: US$ FOB (*free on board*: valor da mercadoria posta no navio, sem frete e seguro internacionais), em dólares
  correntes — sem descontar inflação e sem converter para reais.
- **Coleta**: `tools/coleta_comex.py`, rodado no GitHub Actions (a rede deste ambiente não alcança sites do governo). Os
  arquivos brutos têm centenas de MB; o Actions já devolve as somas por município × país × SH4 e por URF × via × país.
- **TLS**: o servidor `balanca.economia.gov.br` publica uma cadeia de certificados incompleta (falta o certificado
  intermediário), e o `requests` recusa a conexão. O script tenta primeiro com verificação, depois `http`, e só então
  **desliga a verificação apenas para esse host** (`verify=False` naquela chamada); o `coleta.json` registra quando isso
  aconteceu. A integridade dos números é checada depois contra a API oficial (que tem certificado válido), item 5.
- Passo do pipeline: `pipeline_br/comex_br.py` (`python -m pipeline_br build comex`).

## 2. Um cuidado essencial: "município" = domicílio fiscal da empresa

O ComexStat atribui cada operação ao **município do estabelecimento da empresa** que exportou ou importou, não ao lugar
onde o produto foi plantado, extraído ou fabricado. Por isso:
- o **Rio de Janeiro** (capital) aparece com ~US$ 51 bi exportados em jan–nov/2026, quase tudo petróleo das plataformas
  (a sede da Petrobras fica lá);
- tradings e cooperativas concentram valores na cidade-sede;
- municípios produtores que vendem para uma trading de outra cidade aparecem com pouca ou nenhuma exportação.

Leia os mapas como "onde estão as empresas que vendem para fora", não "onde se produz".

O ComexStat também numera alguns estados de outro jeito que o IBGE (SP 34, GO 53, MS 52, DF 54). O código IBGE é
refeito pela **sigla da UF** + os 4 dígitos seguintes do código do município. Sobram poucos registros sem município no
mapa (códigos de "não declarado"/exterior): US$ 26,5 mi em 2026 e US$ 7,0 mi em 2025 nas exportações (< 0,01% do total);
eles entram nos totais do Brasil, mas não em nenhum município.

## 3. Indicadores (todos por município; período padrão jan–nov/2026)

Notação: $X_{m,p}$ = exportação (US$ FOB) do município $m$ para o país $p$; $X_m = \sum_p X_{m,p}$.

| Indicador | Fórmula | Leitura |
|---|---|---|
| **% para a China** | $X_{m,\text{China}} / X_m$ | China continental (código 160). Hong Kong e Macau são países à parte no ComexStat. |
| **Nº de destinos** | quantidade de países com $X_{m,p} > 0$ | não conta "não definido", "provisão de navios", "bancos centrais" etc. |
| **Participação do maior destino** | $\max_p s_{m,p}$, com $s_{m,p} = X_{m,p}/X_m$ | dependência de um só cliente |
| **HHI dos destinos** | $\text{HHI}_m = \sum_p (100\cdot s_{m,p})^2$ | de ~0 (muitos destinos pequenos) a 10.000 (um só país) |
| **Fator agregado** | $\sum_{\text{SH4}} X_{m,\text{SH4}} \cdot w_{\text{SH4},f}$ | % de básicos, semimanufaturados e manufaturados |
| **Crescimento** | $X_m^{\text{jan–nov/26}} / X_m^{\text{jan–nov/25}} - 1$ | vazio se o município exportou < US$ 100 mil em jan–nov/2025 |
| **Saldo** (painel) | exportações − importações | em US$ |

**HHI (Índice de Herfindahl-Hirschman)** — exemplo: um município que vende 50% para a China, 30% para os EUA e 20%
para a Argentina tem HHI = 50² + 30² + 20² = 2.500 + 900 + 400 = **3.800**. Se vendesse 10% para cada um de 10 países,
o HHI seria 10 × 10² = 1.000. No painel usamos as faixas convencionais das diretrizes de concentração dos EUA de 2010
(abaixo de 1.500 "pouco concentrado", 1.500–2.500 "moderado", acima de 2.500 "muito concentrado") só como **rótulo de
leitura**; elas foram criadas para mercados de empresas, não para destinos de exportação. O Brasil inteiro tem HHI de
~1.000 (jan–nov/2026).

**Fator agregado (classificação oficial do MDIC)** — cada NCM é classificada pelo MDIC em *produtos básicos* (pouca
transformação: soja em grão, minério de ferro, petróleo bruto, carnes in natura, café em grão), *semimanufaturados*
(alguma transformação: celulose, açúcar em bruto, semimanufaturados de ferro e aço) ou *manufaturados* (aviões,
automóveis, máquinas, óleo combustível, suco de laranja). Os arquivos por município vêm por **SH4**, não por NCM. Por
isso o valor de cada SH4 é repartido pelos **pesos nacionais** das NCMs daquele SH4 no mesmo período:

$$w_{\text{SH4},f} = \frac{\text{exportação do Brasil nas NCMs do SH4 com fator } f}{\text{exportação do Brasil no SH4}}$$

Só 33 dos ~1.200 SH4 misturam fatores, e eles respondem por ~0,7% do valor exportado; nos demais a classificação do
município é exata. A soma nacional repartida bate com a soma oficial por NCM (diferença 0,000%).

### Do município para o hex (lentes do mapa)
Cada município entra no hex com a parcela da sua área naquele hex (a mesma regra das demais lentes).
- **% para a China, básicos, manufaturados, crescimento**: razão das somas no hex, $\sum$ numerador $/ \sum$ denominador.
- **Nº de destinos, maior destino, HHI**: média dos municípios do hex **ponderada pelo valor exportado**.
- Hex com menos de **US$ 1 milhão** exportado (no crescimento: exportado em jan–nov/2025) fica sem cor: participações de
  valores minúsculos oscilam muito.
- A lente de crescimento usa uma escala de cor contínua, com 0% no meio e cortes em −50% e +50%.

## 4. Rotas URF → país

**URF** (Unidade da Receita Federal) é o porto, aeroporto ou ponto de fronteira onde a mercadoria foi desembaraçada
para sair do país. A base por NCM traz URF × via × país.
- O painel lista as 20 maiores URFs (≈93% do valor exportado) e as 30 maiores combinações URF → país.
- No mapa (camada **Rotas de exportação**, desligada por padrão) desenhamos as 12 maiores URFs, cada uma com seus
  3 maiores destinos (≈42% do valor exportado). A largura do arco é proporcional à **raiz** do valor (assim a área
  visual cresce com o valor).
- A posição da URF é a do porto/aeroporto/ponte (coordenadas aproximadas, listadas em `URF_POS` no código).
- O país fica numa elipse em volta do Brasil, na **direção** do rumo inicial do círculo máximo a partir do centro do
  Brasil (−14°, −51°) até uma cidade de referência do país. Rótulos muito próximos são afastados alguns graus. **Não é
  a rota real do navio** — é um diagrama de "de onde sai e para onde vai".
- Petróleo das plataformas sai por URFs do RJ (Campos dos Goytacazes, Niterói), que por isso aparecem como grandes
  "portos".

## 5. Conferência com os totais oficiais

Soma dos arquivos por município × total da API do ComexStat (`flow`, período, sem filtros):

| Fluxo | Período | Soma dos arquivos (US$) | API oficial (US$) | Diferença |
|---|---|---|---|---|
| Exportação | 2025 | 348.278.462.500 | 348.278.462.500 | 0,000% |
| Exportação | jan–nov/2025 | 317.568.247.273 | 317.568.247.273 | 0,000% |
| Exportação | jan–nov/2026 | 356.746.596.269 | 356.746.596.269 | 0,000% |
| Importação | 2025 | 280.208.433.825 | 280.208.433.825 | 0,000% |
| Importação | jan–nov/2025 | 258.823.084.798 | 258.823.084.798 | 0,000% |
| Importação | jan–nov/2026 | 278.274.157.014 | 278.274.157.014 | 0,000% |

Exportações para a China: US$ 99,940 bi em 2025 e US$ 101,844 bi em jan–nov/2026, iguais às da API por país. O passo
`comex` para com erro se algum total divergir mais de 0,01%; `tests_br/test_comex.py` repete a checagem e confere que
fator agregado e indicadores somam o total de cada município.

Brasil, jan–nov/2026: exportações US$ 356,7 bi (+12,3% sobre jan–nov/2025), importações US$ 278,3 bi (+7,5%), China
28,5% das exportações, 240 países de destino, básicos 60,7%, semimanufaturados 12,6%, manufaturados 26,6%.

## 6. O que é dado oficial e o que é cálculo

Na interface, cada bloco leva uma etiqueta: **oficial** (valores em US$ tal como publicados, somados) ou **cálculo**
(participações, HHI, número de destinos, variação, saldo e a repartição do fator agregado por SH4, feitos neste site).

## 7. Limitações

1. Domicílio fiscal ≠ local de produção (item 2).
2. Dólares correntes: a variação 2025→2026 mistura preço (commodities, câmbio) e quantidade.
3. 2026 ainda sem dezembro; os dados mensais do ComexStat são revisados nos meses seguintes.
4. Fator agregado por SH4 é exato em ~99% do valor; o resto é repartido por pesos nacionais.
5. Rotas: só exportações; a direção do país é esquemática.
6. Municípios com poucas operações têm indicadores instáveis (um único embarque pode fazer 100% para um país).

## Referências

- MDIC/SECEX. *ComexStat — Base de dados detalhada* e *Notas metodológicas*. https://comexstat.mdic.gov.br/ e
  https://www.gov.br/mdic/pt-br/assuntos/comercio-exterior/estatisticas/base-de-dados-bruta
- MDIC/SECEX. *Classificação por fator agregado* (tabela `NCM_FAT_AGREG`). https://balanca.economia.gov.br/balanca/bd/tabelas/
- HIRSCHMAN, A. O. The paternity of an index. *American Economic Review*, v. 54, n. 5, p. 761, 1964.
- U.S. DEPARTMENT OF JUSTICE; FEDERAL TRADE COMMISSION. *Horizontal Merger Guidelines*. 2010 (faixas de HHI).
- KRUGMAN, P.; OBSTFELD, M.; MELITZ, M. *Economia internacional*. 10. ed. São Paulo: Pearson, 2015.
