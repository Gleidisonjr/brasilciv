# Economia regional: metodologia (descritiva)

Painel **Regional** do brasilciv e lentes do grupo *Economia regional*. Código: `pipeline_br/regional_br.py`
(cálculos) e `tools/coleta_regional2.py` (coleta da RAIS no GitHub Actions).

**Escopo.** Tudo aqui é **estatística descritiva e conta contábil** sobre dados oficiais, do tipo que se aprende numa
disciplina de Economia Regional da graduação. Não há modelo estatístico, regressão, previsão nem inferência. Cada
indicador vem com a fórmula, um exemplo numérico que dá para refazer na calculadora e o que ele **não** mede.

Notação usada em todo o texto:

| Símbolo | Significado |
|---|---|
| *i* | setor (uma das 21 seções da CNAE 2.0: A = agropecuária, C = indústria de transformação, G = comércio…) |
| *j* | município |
| E<sub>ij</sub> | vínculos formais ativos em 31/12 do setor *i* no município *j* |
| E<sub>j</sub> = Σ<sub>i</sub> E<sub>ij</sub> | emprego formal total do município |
| E<sub>i</sub> = Σ<sub>j</sub> E<sub>ij</sub> | emprego do setor no Brasil |
| E = Σ<sub>i</sub>Σ<sub>j</sub> E<sub>ij</sub> | emprego formal total do Brasil |

---

## 1. Dados

### 1.1 RAIS (emprego formal) — dado oficial

* **Fonte:** Relação Anual de Informações Sociais, Ministério do Trabalho e Emprego (MTE), microdados públicos de vínculos
  (`RAIS_VINC_PUB`) no FTP do PDET: `ftp://ftp.mtps.gov.br/pdet/microdados/RAIS/2025/` (7 arquivos regionais, publicados em
  maio/2026) e `.../RAIS/2015/` (um arquivo por UF).
* **Redução (GitHub Actions):** cada arquivo é baixado, descompactado em fluxo e lido só em três colunas — `Município`
  (município do estabelecimento), `CNAE 2.0 Classe` e `Vínculo Ativo 31/12`. Ficam apenas os vínculos ativos em 31/12
  (`Vínculo Ativo 31/12 = 1`), contados por município × divisão CNAE (2 primeiros dígitos da classe). As 87 divisões são
  agrupadas nas 21 seções pela tabela oficial da CNAE 2.0 (IBGE/CONCLA).
* **Conferência com o oficial:** a soma dos microdados é comparada com o total publicado pelo MTE (Sumário Executivo da
  RAIS 2025: 59.970.945 vínculos ativos em 31/12/2025; 27 UFs e 5 grandes grupamentos de setor) e com o total da RAIS 2015
  (48.060.807). O passo **falha** se a diferença no total passar de 1%. Os números da conferência aparecem na aba *Método*
  do painel e em `web/data/regional.json` (`validacao`).
* **Por que seção e não divisão?** Com 21 setores a leitura é direta (“agropecuária”, “indústria”, “comércio”) e os
  quocientes ficam estáveis mesmo em municípios pequenos. A divisão (87 setores) fica para uma etapa futura.

### 1.2 PIB dos Municípios (IBGE) — dado oficial

Série 2002–2023 do PIB e do PIB per capita municipal (IBGE), já usada no projeto (`analysis/data/pib_municipios_2002_2023.parquet`,
montada por `analysis/build_dataset.py`). A população é a usada pelo IBGE no per capita (PIB ÷ PIB per capita). O número de
municípios muda ao longo do tempo (5.560 em 2002, 5.570 em 2023): cada ano usa os municípios existentes naquele ano.

---

## 2. Quociente locacional (QL) e especialização

**Pergunta:** em que setores o emprego do município é *relativamente* mais concentrado do que no Brasil?

$$QL_{ij} = \frac{E_{ij}/E_j}{E_i/E}$$

Numerador: participação do setor no emprego do município. Denominador: participação do mesmo setor no emprego do Brasil.

**Exemplo numérico (ilustrativo).** Um município tem 2.000 vínculos formais, 400 deles na agropecuária (seção A). No Brasil,
a agropecuária tem 1,8 milhão de vínculos de um total de 60 milhões.

* participação local: 400 / 2.000 = 0,20 (20%)
* participação nacional: 1,8 / 60 = 0,03 (3%)
* QL = 0,20 / 0,03 = **6,67** → a agropecuária pesa 6,7 vezes mais no emprego formal desse município do que no Brasil.

**Leitura:** QL = 1 → mesmo peso que no país; QL > 1 → setor relativamente concentrado (especialização); QL < 1 → setor
relativamente pouco presente.

**Regras usadas no brasilciv:**

1. O município é considerado *especializado* no setor *i* se **QL > 1 e E<sub>ij</sub> ≥ 50 vínculos**. O mínimo de 50
   evita que 3 empregos numa cidade de 100 vínculos virem “especialização” (QL alto por acaso).
2. Ficam fora do ranking de especialização: **O** (administração pública — existe em todo município e domina o emprego
   formal nos pequenos, sem ser uma “vocação” produtiva), **T** (serviços domésticos) e **U** (organismos internacionais).
   Eles continuam no total E<sub>j</sub>, no HHI, na entropia e no shift-share.
3. **Especialização principal** = setor de maior QL entre os que passam na regra 1. **3 setores de maior QL** = os três
   primeiros nessa ordem (coluna `especializacoes_top3_2025`). O mesmo é calculado com a RAIS 2015 para comparar.

**Lentes:** *Especialização (QL do emprego 2025)* (categoria por setor), *Grau de especialização (maior QL)*,
*QL agropecuária*, *QL indústria de transformação* e *QL extrativa*. Cada hex mostra o município que ocupa a maior parte dele.

**O que o QL não mede:** produção, produtividade ou renda (é só emprego); emprego informal e agricultura familiar sem
carteira (muito relevantes no Norte e Nordeste); e o vínculo é contado onde fica o estabelecimento declarante — uma sede
pode declarar empregados de filiais em outros municípios.

---

## 3. Shift-share clássico (Dunn 1960), 2015 → 2025

**Pergunta:** o emprego formal do município cresceu porque o Brasil inteiro cresceu, porque ele tinha setores que
cresceram muito no país, ou porque os setores *dele* foram melhor do que os mesmos setores no resto do Brasil?

Taxas de crescimento (0 = 2015, 1 = 2025):

* r = E¹/E⁰ − 1 — crescimento do emprego total do Brasil;
* r<sub>i</sub> = E<sub>i</sub>¹/E<sub>i</sub>⁰ − 1 — crescimento do setor *i* no Brasil;
* r<sub>ij</sub> = E<sub>ij</sub>¹/E<sub>ij</sub>⁰ − 1 — crescimento do setor *i* no município *j*.

A variação observada ΔE<sub>j</sub> = E<sub>j</sub>¹ − E<sub>j</sub>⁰ é escrita, **sem nenhuma aproximação**, como a soma de três partes:

$$\Delta E_j = \underbrace{E_j^0\, r}_{\text{nacional}} + \underbrace{\sum_i E_{ij}^0 (r_i - r)}_{\text{estrutural}} + \underbrace{\sum_i E_{ij}^0 (r_{ij} - r_i)}_{\text{diferencial}}$$

* **Nacional:** quanto o município teria variado se crescesse no mesmo ritmo do Brasil.
* **Estrutural** (ou proporcional): ganho ou perda por ter, em 2015, mais emprego em setores que cresceram mais (ou menos)
  que a média nacional. Depende só da *composição* setorial inicial.
* **Diferencial** (ou regional, competitivo): quanto os setores do município cresceram acima (ou abaixo) dos mesmos
  setores no Brasil. É o “desempenho próprio” do lugar.

**Exemplo numérico (ilustrativo).** Brasil: emprego total passa de 100 para 120 (r = 20%); a indústria de 40 para 44
(r<sub>ind</sub> = 10%) e os serviços de 60 para 76 (r<sub>serv</sub> ≈ 26,7%). Município: indústria de 30 para 36 e serviços de 10 para 12;
total de 40 para 48 (ΔE = +8).

| Componente | Conta | Resultado |
|---|---|---|
| Nacional | 40 × 0,20 | +8,0 |
| Estrutural | 30 × (0,10 − 0,20) + 10 × (0,267 − 0,20) | −3,0 + 0,67 = −2,33 |
| Diferencial | 30 × (0,20 − 0,10) + 10 × (0,20 − 0,267) | +3,0 − 0,67 = +2,33 |
| **Soma** | 8,0 − 2,33 + 2,33 | **+8,0** = ΔE ✔ |

Leitura: o município cresceu exatamente como o Brasil (+20%), mas por motivos que se compensam: tinha muita indústria,
setor que cresceu pouco no país (estrutural negativo), e sua indústria cresceu bem mais que a indústria nacional
(diferencial positivo).

**Detalhes de implementação:**

* Setores = 21 seções CNAE; o Brasil (r, r<sub>i</sub>) é a soma dos próprios municípios, então **no país inteiro os efeitos
  estrutural e diferencial somam zero** — o código verifica isso e também que nacional + estrutural + diferencial = ΔE em
  todo município.
* O diferencial é calculado como Σ<sub>i</sub>[E<sub>ij</sub>¹ − E<sub>ij</sub>⁰(1 + r<sub>i</sub>)], que é a mesma conta e vale também
  quando o setor não existia no município em 2015 (E<sub>ij</sub>⁰ = 0, r<sub>ij</sub> indefinido).
* **Área mínima comparável:** Boa Esperança do Norte (MT) foi instalado em 2025 com território de Sorriso e Nova Ubiratã;
  os três entram somados no shift-share (nas colunas os três mostram o valor da área; nas lentes o valor é repartido pelo
  emprego de 2015 de cada um).
* **Lentes** em % do emprego de 2015 (*variação*, *efeito estrutural*, *efeito diferencial*); hexes com menos de 100 vínculos
  em 2015 ficam sem cor. Rankings relativos só com municípios de pelo menos 1.000 vínculos em 2015.

**Cuidado com a administração pública.** Em alguns lugares o número de vínculos desse setor mudou muito entre 2015 e
2025, e ele domina o efeito diferencial:

| Lugar | Vínculos em 2015 | Vínculos em 2025 | Efeito diferencial do setor | Efeito diferencial total |
|---|---|---|---|---|
| São Paulo (SP) | 852.295 | 424.776 | −612.984 | −1.183.379 |
| Brasília (DF) | 478.339 | 806.248 | +223.819 | +238.050 |
| Curitiba (PR) | 200.797 | 104.992 | −139.500 | −154.598 |
| Cuiabá (MT) | 73.534 | 181.813 | +92.277 | +103.133 |

O tamanho do problema, tirando o setor da conta:

* o efeito diferencial **troca de sinal** em 850 das 5.569 áreas (15%) e em cinco estados: BA, CE, ES, PR e RO;
* o setor responde por mais da metade do efeito em 1.141 áreas (20%).

A RAIS não diz a causa. Pode ser contratação de verdade ou mudança na forma de registrar: o emprego conta no endereço do
CNPJ que declara, e um governo que centraliza ou separa a declaração muda o número da capital sem contratar ninguém. Este
projeto **não verificou** qual das duas ocorreu em cada lugar. Antes de concluir algo sobre uma capital ou um estado,
olhe o resultado por setor. Os números por UF estão em `regional.json`, em `shiftshare.adm_publica`.

**O que o shift-share não faz:** não explica *por que* um lugar teve diferencial positivo (é identidade contábil, não
modelo causal); o resultado muda com o nível de agregação setorial e com os anos escolhidos. Entre 2015 e 2025 a RAIS
migrou para o eSocial (2019–2023), o que pode mexer em registros de alguns setores e municípios.

---

## 4. Diversificação do emprego: HHI e entropia

Participação de cada setor no emprego do município: s<sub>ij</sub> = E<sub>ij</sub> / E<sub>j</sub> (21 seções, inclusive a administração pública).

**Índice de Hirschman-Herfindahl:**

$$HHI_j = \sum_i s_{ij}^2$$

Vai de 1/21 ≈ 0,048 (emprego igualmente repartido pelos 21 setores) a 1 (todo o emprego num setor). Quanto maior, mais
**concentrado**.

**Entropia de Shannon relativa:**

$$H_j = \frac{-\sum_i s_{ij} \ln s_{ij}}{\ln 21}$$

(setores com s = 0 não entram na soma). Vai de 0 (um setor só) a 1 (todos iguais). Quanto maior, mais **diversificado**.

**Exemplo numérico (ilustrativo).** Município com 1.000 vínculos: 600 na administração pública, 300 no comércio, 100 na
agropecuária → s = 0,6; 0,3; 0,1.

* HHI = 0,6² + 0,3² + 0,1² = 0,36 + 0,09 + 0,01 = **0,46**
* −Σ s ln s = −(0,6 ln 0,6 + 0,3 ln 0,3 + 0,1 ln 0,1) = 0,306 + 0,361 + 0,230 = 0,898; dividido por ln 21 = 3,045 → **H = 0,29**

Leitura: emprego muito concentrado (quase metade do máximo de HHI) e pouco diversificado. Em municípios pequenos é comum
a prefeitura ser o maior empregador formal — por isso o HHI e a entropia **incluem** a seção O, e isso deve ser lembrado
ao comparar municípios de tamanhos muito diferentes.

---

## 5. Desigualdade entre municípios do PIB per capita (2002–2023)

Para cada ano: y<sub>j</sub> = PIB do município, n<sub>j</sub> = população, x<sub>j</sub> = y<sub>j</sub>/n<sub>j</sub> (PIB per capita);
Y e N são os totais do Brasil.

### 5.1 Gini (ponderado pela população)

Ordenam-se os municípios do menor para o maior PIB per capita e acumulam-se a população (F) e o PIB (L) — é a curva de
Lorenz. O Gini é a área entre a curva e a reta de igualdade, multiplicada por 2:

$$G = 1 - \sum_k (F_k - F_{k-1})(L_k + L_{k-1})$$

0 = todos os municípios com o mesmo PIB per capita; perto de 1 = produção concentrada em poucos lugares. O painel também
mostra o **Gini sem peso** (cada município conta igual, como se todos tivessem a mesma população).

**Exemplo numérico (ilustrativo).** Três municípios com 1 habitante cada e PIB per capita 1, 2 e 7 (total 10).
F = 1/3, 2/3, 1; L = 0,1; 0,3; 1,0.
G = 1 − [⅓·(0,1 + 0) + ⅓·(0,3 + 0,1) + ⅓·(1,0 + 0,3)] = 1 − ⅓·1,8 = **0,40**.

### 5.2 Theil T e sua decomposição (Theil 1967)

$$T = \sum_j \frac{y_j}{Y}\,\ln\!\left(\frac{y_j/Y}{n_j/N}\right)$$

Cada município entra com sua parcela do PIB vezes o log de (parcela do PIB ÷ parcela da população). T = 0 se todo
município tem a mesma parcela de PIB e de população (igualdade); cresce com a desigualdade, sem teto fixo (o máximo é ln N).

**Decomposição exata em grupos** (UFs ou grandes regiões, *g*):

$$T = \underbrace{\sum_g \frac{Y_g}{Y}\ln\!\left(\frac{Y_g/Y}{N_g/N}\right)}_{T_{\text{entre}}} + \underbrace{\sum_g \frac{Y_g}{Y}\, T_g}_{T_{\text{dentro}}}$$

* **Entre:** o Theil calculado como se cada UF fosse um único município (desigualdade entre as médias das UFs).
* **Dentro:** média, ponderada pela parcela do PIB, do Theil entre os municípios de cada UF (T<sub>g</sub>).

O código confere que entre + dentro = T em todos os anos (diferença < 10⁻⁹).

**Exemplo numérico (ilustrativo).** Dois municípios com a mesma população (n = 1 cada) e PIB 1 e 3 (Y = 4):

* município 1: (1/4)·ln[(1/4)/(1/2)] = 0,25·ln 0,5 = −0,173
* município 2: (3/4)·ln[(3/4)/(1/2)] = 0,75·ln 1,5 = +0,304
* **T = 0,131**

Se os dois estiverem em UFs diferentes, toda essa desigualdade é “entre UFs” (T<sub>dentro</sub> = 0); se estiverem na mesma
UF, toda é “dentro” (T<sub>entre</sub> = 0).

**O que estes índices não medem:** a renda das famílias (o PIB é contado onde a produção acontece: uma refinaria ou
mineradora eleva muito o PIB per capita sem elevar na mesma medida a renda dos moradores) nem a desigualdade entre
pessoas dentro de cada município. Mudanças de metodologia do IBGE (bases 2002–2009 e 2010–2023) podem afetar a comparação
entre os dois períodos.

---

## 6. Onde está cada resultado

| Saída | Conteúdo |
|---|---|
| `web/data/lenses.json`, grupo `regional` | `especializacao_ql_2025`, `ql_max_2025`, `ql_agro_2025`, `ql_industria_2025`, `ql_extrativa_2025`, `hhi_emprego_2025`, `entropia_emprego_2025`, `ss_variacao_2015_2025`, `ss_estrutural_2015_2025`, `ss_diferencial_2015_2025` |
| `web/data/counties.json` | `vinculos_rais_2025` (passo `more`), `emprego_rais_2015`, `especializacao_principal_2025`, `especializacoes_top3_2025`, `especializacao_principal_2015`, `ql_max_2025`, `n_setores_especializados_2025`, `hhi_emprego_2025`, `entropia_emprego_2025`, `ss_variacao`, `ss_nacional`, `ss_estrutural`, `ss_diferencial` |
| `web/data/regional.json` | validação contra o oficial, tabela por setor, shift-share por UF e região, rankings, séries de Gini e Theil e decomposições |
| `web/data/regional_mun.json` | emprego por seção de cada município em 2015 e 2025 (carregado só quando o painel abre a ficha de um município) |

As colunas novas aparecem também no painel *Dados* (ficha, comparar, baixar CSV) e no *Pergunte ao mapa* (SQL).

## 7. Referências

* DUNN, E. S. A statistical and analytical technique for regional analysis. *Papers and Proceedings of the Regional Science
  Association*, v. 6, p. 97–112, 1960.
* HADDAD, P. R. (org.). *Economia regional: teorias e métodos de análise*. Fortaleza: BNB/ETENE, 1989. (cap. 4, “Medidas de
  localização e de especialização”, e cap. 5, “O método de análise diferencial-estrutural”.)
* ISARD, W. *Methods of regional analysis: an introduction to regional science*. Cambridge (MA): MIT Press, 1960.
* THEIL, H. *Economics and information theory*. Amsterdam: North-Holland, 1967.
* HIRSCHMAN, A. O. The paternity of an index. *American Economic Review*, v. 54, n. 5, p. 761, 1964.
* SHANNON, C. E. A mathematical theory of communication. *Bell System Technical Journal*, v. 27, p. 379–423, 1948.
* BRASIL. Ministério do Trabalho e Emprego. *RAIS 2025: sumário executivo*. Brasília: MTE, 2026.
* IBGE. *Produto Interno Bruto dos Municípios 2002–2023*. Rio de Janeiro: IBGE.
* IBGE/CONCLA. *Classificação Nacional de Atividades Econômicas – CNAE 2.0*. Rio de Janeiro: IBGE, 2007.

## 8. Resultados do build atual (para conferência)

* **RAIS 2025:** soma dos microdados (vínculos ativos em 31/12, sem os marcados como “vínculo abandonado”) = **59.970.945**,
  igual ao total do Sumário Executivo do MTE; as 27 UFs batem com a tabela 5 (diferença máxima < 0,001%). Os microdados de
  2025 trazem 720.825 vínculos ativos marcados como *abandonados* (campo do eSocial); o estoque oficial os exclui, e
  aqui também. 3.065 vínculos do arquivo “NI” não têm município e ficam fora das contas municipais.
* **RAIS 2015:** soma = **48.060.807**, igual ao total divulgado.
* **Shift-share 2015→2025:** o Brasil ganhou 11,9 milhões de vínculos (r = 24,8%). Por região, o efeito diferencial foi
  positivo no Centro-Oeste, Norte e Nordeste e negativo no Sudeste e no Sul (ver aba *Shift-share*).
* **Desigualdade do PIB per capita entre municípios:** Gini 0,402 (2002) → 0,364 (2023); Theil T 0,272 → 0,241; a parcela
  “entre UFs” do Theil caiu de 44% para 34%.
