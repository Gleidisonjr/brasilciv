# Clima e desastres por município — metodologia

> Passo do pipeline: `python -m pipeline_br build clima` (arquivo `pipeline_br/clima_br.py`).
> Coleta: `tools/coleta_clima2.py`, rodado no GitHub Actions (os sites do governo não são acessíveis daqui).
> Conferências gravadas em `web/data/clima_checks.json`.

## O que esta seção faz (e o que não faz)

Tudo aqui é **análise descritiva**: contar, somar, dividir por habitantes e comparar um período com a sua média
histórica. **Não** há índice próprio com pesos, modelo estatístico, inferência causal nem previsão.

| Tipo de número | Exemplo | Quem calculou |
|---|---|---|
| **Dado oficial, só reorganizado** | nº de reconhecimentos de emergência, óbitos, pessoas em áreas de risco, índices do AdaptaBrasil | o órgão (MIDR, IBGE, Casa Civil, MCTI); aqui só somamos por município |
| **Cálculo simples deste projeto** | prejuízo por habitante, % da população em área de risco, chuva em % da normal, anomalia de temperatura | este projeto, com as fórmulas abaixo |

Cruzamentos com outras variáveis (por exemplo, desastres × PIB per capita) são feitos **lado a lado** no painel
Dados (ficha, comparar, cruzar lentes). Ver duas coisas juntas no mapa não prova que uma causa a outra.

---

## 1. Desastres: Atlas Digital de Desastres no Brasil (MIDR)

**Fonte.** Banco consolidado do Atlas Digital de Desastres no Brasil, versão 1.1 de 06/08/2026, com os registros do
Sistema Integrado de Informações sobre Desastres (S2iD) de 1991 a 2025
(`https://atlasdigital.mdr.gov.br/arquivos/2026/BD_Atlas_1991_2025_v1.1_2026.08.06_Consolidado.csv`).
Cada linha é **um registro de desastre** de um município (protocolo do S2iD), com data do evento, tipologia
(Classificação e Codificação Brasileira de Desastres, COBRADE), situação (*Reconhecido* ou *Registro*), danos humanos,
danos materiais e prejuízos econômicos.

**Período.** Eventos com data de 2013 a 2025 (13 anos completos). Em 21/12/2026 o Atlas ainda não tem 2026 consolidado
e o S2iD não oferece download público aberto (os relatórios responderam HTTP 403 no Actions); por isso 2026 fica de fora.

**Contagens por município** (`c` = município, `r` = registro):

- Registros: `N_c = nº de registros de c com ano do evento em 2013–2025`.
- Reconhecimentos federais: `R_c = nº desses registros com Status = "Reconhecido"`
  (situação de emergência ou estado de calamidade pública reconhecido pelo governo federal).
- Por tipo (agrupamento descritivo das tipologias do Atlas):

| Grupo usado aqui | Tipologias do Atlas incluídas |
|---|---|
| Seca e estiagem | Estiagem e Seca |
| Inundações, enxurradas e alagamentos | Inundações; Enxurradas; Alagamentos |
| Movimentos de massa (deslizamentos) | Movimento de Massa |
| Tempestades | Chuvas Intensas; Vendavais e Ciclones; Granizo; Tornado |

Incêndios florestais, erosão, ondas de calor/frio, doenças e rompimento de barragens entram no total `N_c`, mas não
num grupo próprio.

**Danos e prejuízos.**

```
Prejuízo_c = Σ_r [ danos materiais_r + prejuízo econômico público_r + prejuízo econômico privado_r ]
Prejuízo por habitante_c = Prejuízo_c ÷ População Censo 2022_c
Desabrigados e desalojados por mil hab._c = 1000 × Σ_r (desabrigados_r + desalojados_r) ÷ População Censo 2022_c
```

A população do Censo 2022 foi escolhida por ser a contagem oficial mais próxima do meio do período (2013–2025).
Os valores em R$ são **somados como publicados** no banco do Atlas, sem deflacionar: misturam reais de anos
diferentes. Use-os para ordem de grandeza e comparação entre municípios, não como série monetária.

**No mapa (hexágonos).** Um hexágono pode conter partes de vários municípios. Para contagens, o hex mostra a **média
dos municípios ponderada pela área** que cada um ocupa no hex. Para razões por habitante, soma-se numerador e
denominador proporcionalmente à área e divide-se (mesmo método das outras lentes do projeto).

**Conferência.** A soma das colunas municipais é igual ao total do banco para 2013–2025: 44.595 registros, 24.621
reconhecimentos, 2.308 óbitos, 6.243.605 desabrigados + desalojados e R$ 519,65 bilhões em danos e prejuízos
informados (`clima_checks.json`). Nenhum registro ficou sem município na malha.

**Limitações.**
- O S2iD registra o que o município **informa**. Municípios com Defesa Civil mais estruturada registram mais;
  ausência de registro não prova ausência de desastre (subnotificação).
- *Reconhecido* depende de pedido e de análise federal: mede a resposta oficial, não só a intensidade do evento.
- Danos humanos e prejuízos são declarados em formulário (FIDE) logo após o evento; alguns são estimativas
  provisórias. Uma mesma pessoa pode ser contada em vários eventos.
- Secas longas geram muitos registros repetidos (um por decreto), o que infla a contagem de seca no Semiárido.

## 2. População em áreas de risco

### 2a. IBGE e Cemaden, Censo 2010
**Fonte.** *População em áreas de risco no Brasil* (IBGE, 2018), tabela de variáveis dos moradores
(`PARBR2018_VariaveisMorador.xlsx`) por polígono da Base Territorial Estatística de Áreas de Risco (BATER).
As áreas de risco são as mapeadas pelo Cemaden para os municípios monitorados na época; a população vem do Censo 2010.

```
Moradores em risco_c = Σ (variável M004 dos polígonos BATER cujo código começa com o código IBGE de c)
% em risco_c = Moradores em risco_c ÷ População residente Censo 2010_c   (SIDRA, tabela 1378)
```

**Conferência.** A planilha soma 8.273.067 moradores em 831 municípios com polígono de risco; a publicação do IBGE
fala em 8.270.127 moradores em 872 municípios monitorados (diferença de 0,04% nos moradores; os demais municípios
monitorados não têm polígono com moradores na planilha). Dois códigos BATER trazem o dígito verificador diferente do da
malha municipal (2301308 → 2301307 Araripe/CE; 2409102 → 2409100 Passa e Fica/RN) e foram casados pelos 6 primeiros
dígitos. A população de 2010 somada (190.755.799) bate com o total oficial do Censo 2010.

**Limitação.** É um retrato de 2010. Até 21/12/2026 o IBGE não publicou a atualização com o Censo 2022 para todo o
país; por isso usamos também a lista abaixo, que já traz pessoas em áreas de risco com base 2022.

### 2b. Lista federal de municípios mais suscetíveis (Casa Civil, base 2022 e 2024)
**Fonte.** Nota Técnica nº 1/2023/SADJ-VI/SAM/CC/PR (Anexo I, 1.942 municípios, base 1991–2022) e Nota Técnica nº
1/2025/SADJ-VI/SEPAC/CC/PR (Anexo I, 153 municípios complementares, base 1991–2024), feitas com MIDR, Ministério das
Cidades, Cemaden, Serviço Geológico do Brasil (SGB/CPRM) e ANA para priorizar as ações da União em gestão de risco.
O anexo traz, por município: população do Censo 2022, **pessoas em áreas mapeadas de risco geo-hidrológico** e os tipos
de risco (deslizamento, enxurrada, inundação). As tabelas foram extraídas do PDF com `pdfplumber` no Actions.

```
% em áreas mapeadas_c = Pessoas em áreas mapeadas_c ÷ População Censo 2022 do anexo_c
```

**Conferência.** NT 1/2023: 1.942 municípios e 8.904.136 pessoas, idênticos à Tabela 2 da NT 1/2025. Complemento
2025: 153 municípios e 22.005 pessoas, idênticos à Tabela 3. Duas linhas vieram quebradas na extração (nome em duas
linhas e a marca d'água do PDF sobre o item 22, Augusto de Lima/MG); a primeira é lida pela versão em texto da página e
a segunda foi transcrita do PDF no código, com comentário.

**Limitações.** "–" no anexo vira 0, mas pode significar "sem mapeamento integrado à base federal" (a própria nota
alerta para isso em BA, GO, MA, MS, PR, RJ e RN). Municípios fora da lista ficam **sem dado**, não zero.

### 2c. Municípios monitorados pelo Cemaden
Lista de 1.038 municípios (PDF de 2021, nome e UF) mais 95 incluídos em 2024 (com código IBGE). Os nomes de 2021
foram casados com a malha por nome sem acento e UF; 5 grafias diferentes da lista oficial (por exemplo, "Santa Maria do
Jetibá" × "Santa Maria de Jetibá") foram corrigidas por uma tabela de equivalências no código. Resultado: 1.038 + 95 =
1.133 municípios, o número divulgado pelo Cemaden.

## 3. Índices do AdaptaBrasil (MCTI) — dado oficial citado
O AdaptaBrasil MCTI publica, por município, índices de **risco climático** de 0 a 1 que combinam ameaça, exposição e
vulnerabilidade (sensibilidade e capacidade adaptativa) com a metodologia do próprio sistema. Mostramos quatro, sem
alteração, com o ano de referência do sistema: risco de estresse hídrico (2020), risco de deslizamento (2015), risco de
inundações, enxurradas e alagamentos (2015) e risco à disponibilidade de alimentos (2017), além da classe publicada
(muito baixo a muito alto). **Esses índices compostos são do MCTI, não deste projeto.**
Leitura: API pública do mapa (`/api/mapa-dados/BR/municipio/{indicador}/{ano}/null/adaptabrasil`), 5.570 municípios
por indicador.

## 4. Chuva e temperatura em relação à normal

**Normal climatológica.** Média de 1991–2020, o período padrão da Organização Meteorológica Mundial e o mesmo das
Normais Climatológicas do INMET. Usamos grades (e não só as ~400 estações das normais do INMET) para ter um valor em
todo hexágono.

**Fontes.**
- **Chuva: CHIRPS v3.0** (Climate Hazards Center, UC Santa Barbara), estimativa mensal que combina satélite e
  pluviômetros, resolução 0,05°, reduzida a 0,25° (média de blocos 5 × 5 pixels, exigindo ao menos metade com dado) no
  Actions. Quatro meses do período normal não puderam ser baixados do servidor (ago/2002, fev/2009, ago/2009, out/2010);
  nesses meses do calendário a normal é a média de 29 anos em vez de 30.
- **Temperatura: NOAA CPC Global Unified**, análise diária de estações (máxima e mínima), 0,5°, lida por OPeNDAP.

Por que fontes diferentes: na grade do CPC a **chuva** mostra queda contínua da mediana nacional a partir de ~2005
(de ~105% para ~80% da normal), compatível com a redução do número de pluviômetros na versão em tempo real do CPC;
isso exageraria a seca recente. O CHIRPS, calibrado também por satélite, é mais estável. A temperatura do CPC não mostra
esse problema e reproduz o que o INMET divulgou (2023 e 2024 como os anos mais quentes, cerca de +0,8 a +1,0 °C acima
de 1991–2020 na mediana nacional).

**Fórmulas** (para a célula de grade `g`, o ano `a` e os meses `M` disponíveis: jan–dez de 2024 e 2025; jan–nov de 2026):

```
Chuva em % da normal_g,a = 100 × Σ_{m∈M} chuva_g,a,m ÷ Σ_{m∈M} normal_g,m
   normal_g,m = média de chuva_g,ano,m para ano = 1991…2020

Anomalia de temperatura_g,a = média_{m∈M} Tmed_g,a,m − média_{m∈M} normal_T_g,m
   Tmed = (Tmax + Tmin) / 2 diária; mês válido = ≥ 25 dias com dado
```

100% = chuva igual à normal; 70% = 30% abaixo. Anomalia +1,0 °C = 1 grau mais quente que a média 1991–2020 nos mesmos
meses. Células com normal muito seca (< 10 mm/mês em média) ficam sem valor de chuva, porque a porcentagem fica
instável. Cada hexágono recebe o valor da célula de grade mais próxima do seu centro; cada município, o da célula da
sua sede (colunas do painel Dados). Para a chuva (grade de 0,25°, menor que o hex), o hex recebe a média das células
cujo centro cai dentro dele.

**Conferência** (`clima_checks.json`): 2024 ficou em 91% da normal na caixa do Brasil, 2025 em 97% e jan–nov/2026 em
96%; a temperatura mediana dos hexes ficou +0,89 °C (2024), +0,37 °C (2025) e +0,70 °C (jan–nov/2026) acima da normal.
A série anual do CHIRPS (média da caixa) não mostra deriva: 1991–2020 oscila entre 1.560 e 1.770 mm, e 2023–2024 aparecem
como os anos mais secos, coerente com as secas registradas no Atlas (Amazônia e Pantanal).

**Limitações.** Grades interpoladas suavizam extremos locais; na Amazônia há poucas estações e a incerteza é maior.
Dezembro de 2026 ainda não estava completo na data da coleta. Anomalia de um ano não é tendência climática.

## Referências

- BRASIL. Ministério da Integração e do Desenvolvimento Regional. **Atlas Digital de Desastres no Brasil**. Brasília:
  MIDR, 2026. Disponível em: https://atlasdigital.mdr.gov.br/.
- BRASIL. Casa Civil da Presidência da República. **Nota Técnica nº 1/2023/SADJ-VI/SAM/CC/PR** e **Nota Técnica nº
  1/2025/SADJ-VI/SEPAC/CC/PR**: municípios mais suscetíveis à ocorrência de deslizamentos, enxurradas e inundações.
  Brasília, 2023 e 2025.
- BRASIL. Ministério da Ciência, Tecnologia e Inovação. **AdaptaBrasil MCTI**. Disponível em: https://adaptabrasil.mcti.gov.br/.
- COBRADE — Classificação e Codificação Brasileira de Desastres. Instrução Normativa MDR nº 36/2020.
- FUNK, C. et al. The climate hazards infrared precipitation with stations — a new environmental record for monitoring
  extremes. **Scientific Data**, v. 2, 150066, 2015.
- IBGE. **População em áreas de risco no Brasil**. Rio de Janeiro: IBGE, 2018.
- INMET. **Normais Climatológicas do Brasil 1991–2020**. Brasília: INMET, 2022.
- XIE, P. et al. A gauge-based analysis of daily precipitation over East Asia. **Journal of Hydrometeorology**, v. 8,
  p. 607–626, 2007 (base do CPC Unified); CHEN, M. et al. Assessing objective techniques for gauge-based analyses of
  global daily precipitation. **Journal of Geophysical Research**, v. 113, D04110, 2008.
- WMO. **WMO Guidelines on the Calculation of Climate Normals** (WMO-No. 1203). Genebra: WMO, 2017.
