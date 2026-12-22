# Painel de conjuntura econômica: metodologia

O botão **📈 Conjuntura**, no topo do site, abre um painel com os principais indicadores mensais da economia brasileira.
Este texto explica de onde vem cada número, o que ele mede e quais contas simples o projeto faz sobre ele.

**Regra do painel: só dado oficial observado.** Não há expectativas de mercado (o Boletim Focus fica de fora, porque é
projeção), previsões, modelos estatísticos, ajustes próprios nem índices inventados. As únicas contas são diferenças,
variações percentuais entre duas datas, médias e somas de 12 meses, explicadas na seção 3. Qualquer pessoa pode refazê-las
numa planilha com os dados da fonte.

Código: `tools/coleta_conjuntura.py` (coleta, roda no GitHub Actions) → `raw_conjuntura/` →
`pipeline_br/conjuntura_br.py` (passo `conjuntura`) → `web/data/conjuntura.json` → `web/js/ext/conjuntura/` (painel).

## 1. Indicadores e fontes

| Indicador | O que mede | Fonte (código) | Frequência / início no painel |
|---|---|---|---|
| Selic meta | taxa básica de juros definida pelo Copom, em % ao ano | BCB, SGS 432 | diária → valor do último dia do mês; 2015 |
| IPCA no mês | inflação oficial do mês (preços ao consumidor, famílias com renda de 1 a 40 salários mínimos) | BCB, SGS 433 (= IBGE) | mensal; 2015 |
| IPCA em 12 meses | inflação acumulada nos últimos 12 meses | BCB, SGS 13522 | mensal; 2015 |
| IPCA por região | IPCA no mês e em 12 meses nas 16 áreas pesquisadas (10 regiões metropolitanas e 6 capitais) | IBGE, SIDRA 7060 | mensal; 2020 (início da tabela) |
| Dólar PTAX | taxa de câmbio R$/US$ de venda calculada pelo BCB; média dos dias úteis do mês | BCB, SGS 3698 (diária: SGS 1) | mensal; 2015 |
| IBC-Br | índice de atividade econômica do BCB (2002 = 100), com ajuste sazonal | BCB, SGS 24364 (sem ajuste: 24363) | mensal; 2015 |
| IBCR | versão regional do IBC-Br: 5 regiões (com ajuste sazonal) e 13 estados (sem ajuste) | BCB, SGS 25379–25418 | mensal; 2015 |
| Crédito PF e PJ | saldo da carteira de crédito do sistema financeiro, em R$ bilhões correntes | BCB, SGS 20541 e 20540 | mensal; 2015 |
| Inadimplência | % da carteira de crédito com atraso acima de 90 dias (total, PF, PJ) | BCB, SGS 21082, 21084, 21083 | mensal; 2015 |
| Desocupação mensal | taxa de desocupação das pessoas de 14 anos ou mais, trimestre móvel | IBGE, PNAD Contínua, SIDRA 6381 | mensal; 2015 |
| Desocupação por UF | a mesma taxa, por trimestre do calendário e por UF | IBGE, PNAD Contínua, SIDRA 4099 | trimestral; 2015 |
| Novo CAGED | saldo de empregos com carteira assinada (admissões − desligamentos), Brasil e UF | MTE, microdados do Novo CAGED (PDET) | mensal; jan/2020 (início do Novo CAGED) |

Links: API do SGS `https://api.bcb.gov.br/dados/serie/bcdata.sgs.{código}/dados?formato=json`; SIDRA
`https://sidra.ibge.gov.br/tabela/{tabela}`; Novo CAGED `ftp://ftp.mtps.gov.br/pdet/microdados/NOVO CAGED/`.
Os títulos das séries IBCR são lidos do catálogo de dados abertos do BCB (`dadosabertos.bcb.gov.br`) na própria coleta,
o que evita trocar um estado por outro.

### Cuidados de leitura

* **IBC-Br não é o PIB.** É uma prévia mensal calculada pelo BCB com outra metodologia; o PIB oficial é trimestral, do IBGE.
* **Trimestre móvel.** A desocupação mensal da PNAD é a média de três meses que andam um mês por vez ("ago-set-out",
  depois "set-out-nov"). Meses vizinhos compartilham dois terços da amostra; por isso o painel compara com o trimestre
  móvel **três meses antes** (sem sobreposição), como faz o IBGE.
* **Crédito em reais correntes.** O saldo não desconta a inflação: parte do crescimento em 12 meses é só a alta de preços.
* **PNAD x CAGED.** A PNAD é pesquisa domiciliar e inclui trabalho informal; o CAGED é registro administrativo e só cobre
  emprego com carteira. Os dois não precisam andar juntos.
* **IPCA regional.** O IBGE calcula o IPCA em 16 áreas. No mapa, a cor pinta a UF inteira com o índice da sua região
  metropolitana ou capital; as outras 11 UFs ficam "sem dado" (não existe IPCA delas).
* **IBCR estadual.** O BCB só publica o IBCR de 13 estados (AM, PA, CE, PE, BA, MG, ES, RJ, SP, PR, SC, RS, GO).

## 2. Novo CAGED: como o saldo é montado

Os microdados do Novo CAGED vêm, a cada mês, em três arquivos:

* `CAGEDMOV`: movimentações declaradas no prazo (cada linha é uma admissão, `saldomovimentação = +1`, ou um desligamento, `−1`);
* `CAGEDFOR`: declarações entregues fora do prazo, que pertencem a meses anteriores;
* `CAGEDEXC`: declarações excluídas pelas empresas.

O saldo de uma competência (mês de referência) *m* na UF *u* é

    saldo(m, u) = Σ MOV(m, u) + Σ FOR(m, u) − Σ EXC(m, u)

somando, em **todos** os arquivos já publicados, as linhas cuja `competênciamov` é *m*. Essa é a série "com ajustes" que o
MTE divulga. Consequência prática: os meses mais recentes ainda vão receber declarações fora do prazo e mudam um pouco
nas próximas divulgações.

O saldo do Brasil é a soma de todas as linhas, inclusive as de UF não identificada (código 99), então difere um pouco
da soma das 27 UFs: no máximo 6.297 vagas num mês (mai/2024) e 46.635 vagas no total de 2020 a out/2026, na coleta
de dezembro de 2026.

**Atualização.** A coleta mensal (`data.yml`) lê só os arquivos do ano anterior em diante (a carga desde 2020 leva cerca
de 1h30 e roda à parte, alvo `caged_hist`). O passo do pipeline sobrepõe esses meses aos meses antigos que já estão no
`conjuntura.json` versionado.

## 3. Contas feitas pelo projeto

Todas aparecem nos cartões do Resumo e no mapa. Sendo *v<sub>t</sub>* o valor do último mês:

| Conta | Fórmula | Onde |
|---|---|---|
| Diferença em pontos percentuais (p.p.) | *v<sub>t</sub> − v<sub>t−k</sub>* | taxas: Selic, IPCA, inadimplência, desocupação |
| Variação percentual | *(v<sub>t</sub> / v<sub>t−k</sub> − 1) × 100* | níveis: dólar, IBC-Br, saldo de crédito |
| Acumulado em 12 meses de um índice | *(média dos 12 últimos meses / média dos 12 meses anteriores − 1) × 100* | IBC-Br e IBCR estaduais (série sem ajuste sazonal) |
| Soma no ano e em 12 meses | *Σ saldos* | Novo CAGED |
| Valor do mês de uma série diária | último valor do mês (Selic) ou média do mês (PTAX, já publicada pelo BCB) | Selic, dólar |

*k* = 1 (mês anterior) ou 12 (mesmo mês do ano anterior); para a desocupação em trimestre móvel *k* = 3 e 12; para
séries trimestrais, o trimestre anterior e o mesmo trimestre do ano anterior.

Por que "p.p." e não "%"? Se a Selic passa de 10% para 11%, ela subiu **1 ponto percentual** (diferença), que é uma alta
**de 10%** (variação relativa). Para taxas, o painel usa a diferença em p.p., que é a leitura usual no noticiário econômico.

O acumulado em 12 meses usa médias (e não só o mês contra o mesmo mês do ano anterior) porque assim o BCB e o IBGE
comparam atividade em 12 meses; é menos sensível a um mês atípico.

## 4. Conferências automáticas

O passo `conjuntura` falha se alguma destas não bater:

* IPCA em 12 meses do SGS (13522) = composição das 12 variações mensais, *Π(1 + v/100) − 1*, com tolerância de 0,06 p.p.
  (arredondamento das variações a 2 casas);
* IPCA mensal do SGS (433) = IPCA Brasil da SIDRA 7060 em todos os meses comuns (diferença < 0,011);
* faixas plausíveis: Selic entre 0 e 30% a.a., dólar entre 0 e 15 R$/US$, desocupação entre 1% e 30%;
* 27 UFs na desocupação trimestral; 5 regiões no IBCR.

Conferências manuais contra os números divulgados (ver a seção 6).

## 5. Leitura dos gráficos e do mapa

* **Seletor de período**: 12 meses, 24 meses, 5 anos ou desde 2015 (o CAGED começa em 2020; o IPCA regional também).
* **Gráficos de linha** com várias séries usam o mesmo eixo e a mesma unidade (nunca dois eixos). "Juros e inflação"
  mostra a Selic meta e o IPCA em 12 meses juntos: a distância entre as linhas é a leitura simples do juro real.
* **Barras** (IPCA no mês, saldo do CAGED): azul para valores positivos, vermelho para negativos.
* **Mapa por UF**: cinco classes. Na escala sequencial (taxas sempre positivas: desocupação, IPCA em 12 meses), as
  classes têm o mesmo intervalo entre o menor e o maior valor do período (azul escuro → claro). Na escala divergente
  (valores com sinal: saldo do CAGED, IBCR, IPCA do mês), o zero fica no meio: sendo *a* o percentil 90 dos valores
  absolutos das UFs, as classes são < −a/2, −a/2 a −a/10, a faixa "perto de zero" (±a/10, cinza), a/10 a a/2 e ≥ a/2
  (vermelho = negativo, azul = positivo). O percentil 90 em vez do máximo evita que um estado muito grande (SP no saldo
  do CAGED) jogue todos os outros na faixa cinza. As classes mudam quando muda o período: para comparar meses, use a
  tabela abaixo do mapa, que traz os valores exatos em ordem.

## 6. Números conferidos

Coleta de 21/12/2026, conferida contra a divulgação oficial e o noticiário do dia da divulgação:

| Número no painel | Divulgado | Situação |
|---|---|---|
| IPCA nov/2026: 0,36% no mês e 4,82% em 12 meses | IBGE, 10/12/2026: 0,36% e 4,82% | igual |
| Novo CAGED out/2026: saldo de 3.271 vagas | MTE, 27/11/2026: 3.271 vagas | igual |
| Novo CAGED jan–out/2026: 1.263.935 vagas | MTE: "1,26 milhão de empregos formais de janeiro a outubro" | igual (arredondado) |
| Novo CAGED 2025: 1.266.955 vagas | MTE, jan/2026: 1.279.498 vagas (primeira divulgação) | −1,0%: o painel usa a série com os ajustes posteriores (exclusões e declarações fora do prazo) |
| Novo CAGED 2024: 1.678.908 vagas | MTE, jan/2025: 1.693.673 vagas (primeira divulgação) | −0,9%, mesmo motivo |
| Novo CAGED 2020: −189.399 vagas | MTE revisou 2020 para cerca de −191 mil vagas depois das declarações fora do prazo (a primeira divulgação dizia +142,7 mil) | próximo da revisão |
| Desocupação ago-set-out/2026: 5,1% | SIDRA 6381 | é a própria tabela |

A cada atualização, refaça ao menos a conferência do último IPCA e do último saldo do CAGED.

## 7. Limitações

* O painel descreve; não explica causas nem prevê nada. Correlação no gráfico não é causalidade.
* Dados revisados pela fonte (IBC-Br, CAGED, crédito) mudam a cada atualização; o painel mostra sempre a última versão
  publicada, não a primeira divulgação.
* O IPCA regional cobre só 16 áreas urbanas; o IBCR, 13 estados.
* O saldo do CAGED em número de vagas favorece estados grandes; para comparar estados de tamanhos diferentes seria
  preciso dividir pelo estoque de empregos, que este painel ainda não traz.

## Referências

* BANCO CENTRAL DO BRASIL. *Sistema Gerenciador de Séries Temporais (SGS)*. Brasília: BCB. Disponível em:
  https://www3.bcb.gov.br/sgspub. Acesso em: 21 dez. 2026.
* BANCO CENTRAL DO BRASIL. *Índice de Atividade Econômica do Banco Central (IBC-Br)*. Relatório de Inflação, box
  "Atualização da metodologia do IBC-Br". Brasília: BCB.
* IBGE. *Sistema Nacional de Índices de Preços ao Consumidor: métodos de cálculo*. 8. ed. Rio de Janeiro: IBGE, 2020
  (Série Relatórios Metodológicos, v. 14).
* IBGE. *Pesquisa Nacional por Amostra de Domicílios Contínua: notas metodológicas*. Rio de Janeiro: IBGE. Disponível em:
  https://www.ibge.gov.br/estatisticas/sociais/trabalho/9171-pesquisa-nacional-por-amostra-de-domicilios-continua-mensal.html.
* BRASIL. Ministério do Trabalho e Emprego. *Novo CAGED: nota técnica e dicionário dos microdados*. Brasília: MTE/PDET.
  Disponível em: https://www.gov.br/trabalho-e-emprego/pt-br/acesso-a-informacao/acoes-e-programas/programas-projetos-acoes-obras-e-atividades/estatisticas-trabalho/novo-caged.
