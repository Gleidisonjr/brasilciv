# Relatório econômico em PDF (municípios e UFs)

Gera, no navegador, um relatório técnico em PDF de qualquer um dos 5.570 municípios com PIB publicado ou de qualquer
uma das 27 Unidades da Federação. O conteúdo é **só descritivo**: valores publicados, totais, razões entre totais,
taxas de variação, medianas, posições e percentis. Não há previsão, regressão, índice composto nem inferência; as
colunas de previsão de `counties.json` (`pib_prev_*`, `cresc_prev_*`) não são lidas.

- Onde: botão **Relatório** na barra do topo (escolhe UF e município, ou a UF inteira) e botão **Relatório PDF** na
  ficha do município do painel Dados.
- Código: `web/js/ext/relatorio/` — `dados.js` (conteúdo), `indicadores.js` (definição dos indicadores),
  `referencias.js` (referências ABNT), `pdf.js` (diagramação), `index.js` (interface).
- Dados: `data/counties.json`, `data/sources.json` e `data/relatorio/<UF>.json` (passo `relatorio` do pipeline,
  `pipeline_br/relatorio_br.py`).
- Biblioteca: jsPDF 4.2.1 pela CDN jsDelivr, com Subresource Integrity (`sha384`), baixada no primeiro uso.
- Exemplos: `docs/exemplos/relatorio_Cuiaba_MT.pdf`, `relatorio_Sao_Paulo_SP.pdf` (município) e `relatorio_SP.pdf`
  (UF). Para gerar de novo: `npm install --prefix /tmp/jspdf jspdf@4.2.1` e
  `node tools/relatorio_exemplos.mjs /tmp/jspdf/node_modules/jspdf/dist/jspdf.node.js 5103403 3550308 SP`.

## Fontes

| Bloco | Fonte (id em `sources.json`) | Referência |
|---|---|---|
| PIB 2002–2023, população do PIB per capita | `ibge_pib_serie` | PIB dos Municípios, IBGE |
| VAB por atividade (2021) | `ibge_pib_setores` | SIDRA, tabela 5938 (coletada via GitHub Actions) |
| Deflator | `ibge_ipca` | IPCA, SIDRA tabela 1737 |
| Demais indicadores | campo `src` de cada indicador em `indicadores.js` | ver `sources.json` |

O passo `relatorio` confere a tabela 5938 contra o espelho da série do PIB (diferença máxima de 1,8 × 10⁻⁵ em 2021
e 2023), verifica que Σ VAB por atividade + impostos = PIB (diferença máxima 4,7 × 10⁻⁵) e que a soma dos municípios
dá o PIB do Brasil de 2023 (R$ 10,94 trilhões). Para 2022 e 2023 o IBGE publicou só o PIB total, por isso a
estrutura produtiva é de 2021.

## Fórmulas

- **PIB real** do ano *t*, a preços médios de 2025: PIB*ₜ* × (IPCA médio de 2025 ÷ IPCA médio de *t*).
- **Variação real anual**: PIB real*ₜ* ÷ PIB real*ₜ₋₁* − 1.
- **Taxa média de variação real 2010–2023**: (PIB real₂₀₂₃ ÷ PIB real₂₀₁₀)^(1/13) − 1.
- **Índice do PIB real**: 100 × PIB real*ₜ* ÷ PIB real do primeiro ano com dado (2002, salvo municípios novos).
- **PIB per capita**: PIB ÷ população usada pelo IBGE (o publicado). Para UF, região e Brasil: ΣPIB ÷ Σpopulação.
- **Estrutura produtiva**: VAB da atividade ÷ (soma dos VAB de agropecuária, indústria, serviços e administração
  pública), sem impostos.
- **Indicadores de razão** (por habitante, por mil nascidos, % da área…): numerador ÷ denominador × *k*. Agregados
  (UF, Brasil): Σnumeradores ÷ Σdenominadores — a razão do total, não a média das razões.
- **Parcelas do Censo** (desocupação, ensino superior, esgoto, internet, rendimento): agregados como média ponderada
  pela população. **IDHM e IDEB**: sem base aditiva; o agregado é a mediana dos municípios.
- **Mediana**: valor central dos municípios com dado. **Posição**: 1 + nº de unidades com valor maior.
  **Percentil**: % das unidades (municípios, ou as 27 UFs) com valor menor ou igual.
- **Síntese**: cada indicador com direção marcada (`melhor: "alto" | "baixo"`) tem "posição favorável" = percentil
  (se alto é favorável) ou 100 − percentil (se baixo é favorável). A síntese lista os indicadores com posição
  favorável ≥ 75 e ≤ 25 e conta em quantos o município fica do lado favorável da mediana da UF (para UFs: do valor do
  Brasil). É uma convenção descritiva, sem pesos; os indicadores neutros não entram. A direção de cada indicador está
  no Apêndice A do próprio PDF.

## Normas ABNT aplicadas

| Norma | Como foi aplicada |
|---|---|
| NBR 10719:2015 (relatório técnico) | capa, folha de rosto com natureza do trabalho, resumo, listas de ilustrações, tabelas e siglas, sumário, introdução, desenvolvimento, considerações finais, referências e apêndice |
| NBR 14724:2011 (formatação) | A4; margens 3 cm superior/esquerda e 2 cm inferior/direita; Times 12; entrelinha 1,5; recuo de 1,25 cm; tabelas, fontes, notas e paginação em corpo 10 e espaço simples; páginas contadas a partir da folha de rosto e numeradas a partir da Introdução, no canto superior direito a 2 cm da borda |
| NBR 6024:2012 (numeração) | seções primárias numeradas, em nova página, CAIXA ALTA negrito; secundárias em CAIXA ALTA; títulos separados do texto por uma linha de 1,5 |
| NBR 6027:2012 (sumário) | indicativos alinhados à esquerda, títulos alinhados pelo indicativo mais extenso, mesma tipografia das seções, pontilhado e página |
| NBR 6023:2018 (referências) | entrada por entidade (ou jurisdição + órgão), título em negrito, local, editora, ano, "Disponível em" e "Acesso em"; ordem alfabética; espaço simples e uma linha em branco entre referências; ano entre colchetes quando a data de divulgação foi inferida |
| NBR 10520:2023 (citações) | sistema autor-data, com letras (2026a, 2026b…) para mesmo autor e ano |
| IBGE, Normas de apresentação tabular (1993) | título acima ("Tabela n – …"), traços horizontais só no topo, sob o cabeçalho e no fim, sem traços verticais; "Fonte:", "Nota(s):" e chamadas "(1)" abaixo; sinais "..." (não disponível) e "–" (zero absoluto); "(continua)/(continuação)/(conclusão)" na quebra de página |

Gráficos seguem o mesmo padrão de ilustração da NBR 14724: "Gráfico n – título" acima e fonte abaixo. Os títulos
de seção, tabelas e gráficos são numerados na 1ª passada de diagramação e o sumário e as listas são escritos na 2ª,
com as páginas reais.

## Limitações

- O jsPDF usa as fontes padrão do PDF (Times-Roman), que só cobrem o alfabeto latino básico: símbolos como ≥ são
  trocados por texto. O "²" de km² é desenhado como sobrescrito.
- Autor e local da capa são opcionais; sem eles, a capa traz "BrasilCiv (geração automática)" e "[S. l.]" (sem
  local, NBR 6023).
- Os indicadores têm anos de referência diferentes (IDHM 2010; Censo 2022; PIB 2023; CAGED e comércio exterior
  2026). Posições e percentis dependem dos municípios com dado em cada fonte.
- Boa Esperança do Norte (MT, 5101837), instalado em 2025, não tem PIB publicado: o relatório informa e não é gerado.
- No Distrito Federal (um só município), as comparações com a UF repetem o valor de Brasília.
- Exportações e importações são atribuídas ao domicílio fiscal da empresa, não ao local de produção.

## Referências

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 10719**: informação e documentação: relatório técnico e/ou
científico: apresentação. Rio de Janeiro: ABNT, 2015.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 14724**: informação e documentação: trabalhos acadêmicos:
apresentação. Rio de Janeiro: ABNT, 2011.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6023**: informação e documentação: referências: elaboração. Rio de
Janeiro: ABNT, 2018.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6024**: informação e documentação: numeração progressiva das seções
de um documento: apresentação. Rio de Janeiro: ABNT, 2012.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 6027**: informação e documentação: sumário: apresentação. Rio de
Janeiro: ABNT, 2012.

ASSOCIAÇÃO BRASILEIRA DE NORMAS TÉCNICAS. **NBR 10520**: informação e documentação: citações em documentos:
apresentação. Rio de Janeiro: ABNT, 2023.

INSTITUTO BRASILEIRO DE GEOGRAFIA E ESTATÍSTICA. **Normas de apresentação tabular**. 3. ed. Rio de Janeiro: IBGE,
1993.
