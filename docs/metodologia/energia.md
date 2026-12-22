# Energia elétrica: metodologia

Este módulo é **descritivo**. Ele só soma, divide e tira médias de dados oficiais; não há modelo, previsão, estimativa
estatística nem índice com pesos escolhidos pelo projeto. Cada número no mapa pode ser refeito com uma planilha.

Código: coleta em `tools/coleta_energia.py` (roda no GitHub Actions, porque a rede local não alcança os sites do governo),
cálculo em `pipeline_br/energia_br.py` (passo `energia` do `python -m pipeline_br build`), camada do mapa em
`web/js/ext/energia/`. Arquivos brutos já reduzidos em `raw_energia/` (branch `coleta-energia`).

## 1. Fontes

| Tema | Fonte oficial | Edição usada | Nível |
|---|---|---|---|
| Micro e minigeração distribuída (GD) | ANEEL, *Relação de empreendimentos de geração distribuída* (dados abertos, parquet) | base gerada em 21/12/2026, última data cadastral 09/12/2026 | município |
| Usinas planejadas | ANEEL, SIGA (*Sistema de Informações de Geração*) | 01/12/2026 | ponto (coordenada da usina) |
| Tarifa residencial | ANEEL, *Tarifas homologadas das distribuidoras* | vigentes em 21/12/2026 | distribuidora → município |
| Consumo de energia | EPE, *Consumo mensal de energia elétrica por classe* (planilha) | jan–dez/2025 | UF |
| Irradiação solar | INPE/LABREN, *Atlas Brasileiro de Energia Solar*, 2ª ed. | 2017 (médias 1999–2015), grade de 0,1° | hex |
| Vento | DTU / Banco Mundial, *Global Wind Atlas 3* | camada de velocidade média a 100 m | hex |

População: estimativa 2026 do IBGE, a mesma do resto do mapa.

## 2. Geração distribuída (GD)

**O que é.** Micro (até 75 kW) e minigeração (de 75 kW a 5 MW) ligadas à rede da distribuidora, quase sempre painéis
solares em telhados, comércios e propriedades rurais. A energia que sobra vira crédito na conta (Sistema de Compensação,
Lei 14.300/2022).

**Como a base foi tratada.** A base da ANEEL tem uma linha por empreendimento (4.924.864 linhas). Na coleta, ainda no
GitHub Actions, as linhas foram **somadas** por município (código IBGE), classe de consumo, tipo de geração e ano da
data cadastral. Nome e CPF/CNPJ dos titulares são descartados: só saem somas.

**Fórmulas** (para cada município *m*; *P* = potência instalada em kW, *N* = nº de sistemas, *Pop* = população 2026):

* GD por habitante: `kW por mil hab. = P_m ÷ Pop_m × 1.000`
* Sistemas por habitante: `sistemas por mil hab. = N_m ÷ Pop_m × 1.000`
* Crescimento desde 2024: `crescimento = P_m(data cadastral em 2025–2026) ÷ P_m(data cadastral até 31/12/2024)`.
  É uma **taxa de variação**: 0,5 = a potência cresceu 50% (multiplicou por 1,5); 1,0 = dobrou. Só para municípios com
  pelo menos 50 kW em 2024 (abaixo disso, um único sistema novo daria taxas enormes sem significado).
* Parcela residencial: `P_m(solar, classe residencial) ÷ P_m(solar, todas as classes)`.

**Do município para o hex.** O mapa é feito de hexágonos de ~25 km de raio. Cada município é repartido entre os hexes
que ocupa (pela área). Para uma razão, somam-se **numerador e denominador** de todos os pedaços do hex e só então
divide-se (ex.: kW do hex ÷ população do hex). Assim um município pequeno com valor extremo não domina o hex.

**Conferência com os totais oficiais.**

* Soma dos 5.567 municípios = total da base: 4.924.864 sistemas e 56,99 GW (diferença zero). Solar (UFV) = 56,67 GW.
* Comparação externa: o contador da imprensa setorial (Canal Solar, 15/12/2026) mostrava 54,78 GW de GD solar; a
  diferença de ~3% é compatível com a defasagem desses contadores em relação à base da ANEEL, que é a fonte primária.
* Para 2024, a ANEEL divulgou em 16/01/2025: ~35,6 GW acumulados e 8,85 GW / 782.897 sistemas novos no ano. A base atual
  dá **39,4 GW** com data cadastral até 31/12/2024 e 10,5 GW / 914.094 sistemas em 2024. A diferença existe porque
  (a) as distribuidoras continuam registrando sistemas depois da data em que foram ligados, e o número de janeiro/2025
  ainda não tinha esses registros; (b) a base **não tem coluna de data de conexão**: o ano usado é o da
  `DthAtualizaCadastralEmpreend` (data de atualização cadastral do empreendimento). Por isso o crescimento 2024→2026
  deve ser lido como uma **aproximação descritiva** e não como a estatística oficial de expansão anual da ANEEL.

**Classes.** Residencial, comercial, rural e industrial separadas; "outras" junta poder público, serviço público,
iluminação pública, consumo próprio e o código `REBR` (aparece na base sem descrição; 572 MW).

**Limitações.** A GD é contada onde o sistema está instalado, não onde o crédito é usado. Fazendas solares de
minigeração (geração compartilhada e autoconsumo remoto) colocam muitos MW em municípios pequenos: é por isso que
cidades como Santa Clara d'Oeste (SP) passam de 7.000 kW por mil habitantes. Boa Esperança do Norte (MT), instalado em
2025, entra nas colunas de potência, mas não nas razões por habitante (o mapa ainda não tem população para ele).

## 3. Tarifa residencial

**O que é.** A tarifa que a ANEEL homologa para cada distribuidora, na classe residencial **B1 convencional**, base
"Tarifa de Aplicação", sem o sistema de compensação (SCEE): `tarifa (R$/kWh) = (TUSD + TE) ÷ 1.000`, com TUSD (uso do fio)
e TE (energia) em R$/MWh. Usa-se a última resolução homologatória com início de vigência até 21/12/2026.

**Não inclui** ICMS, PIS/COFINS, contribuição de iluminação pública nem bandeira tarifária. Na conta de luz real o preço por
kWh costuma ser 25–40% maior. Também não é a tarifa social (baixa renda).

**Distribuidora de cada município.** A base de GD diz qual distribuidora atende cada sistema. O município recebe a
distribuidora com **mais sistemas de GD** nele. Essa distribuidora principal tem, em média, 98,6% dos sistemas do
município (em mais de três quartos dos municípios, 100%); 1.038 municípios têm mais de uma, quase sempre cooperativas
ou permissionárias pequenas. Isso é uma aproximação da área
de concessão oficial. Duas distribuidoras mudaram de nome por incorporação entre as bases: CPFL Jaguari → CPFL Santa
Cruz e RGE Sul → RGE.

**No hex**: média das tarifas dos municípios, ponderada pela população de cada pedaço.

**Resultado.** Mediana municipal R$ 0,886/kWh; mínimo R$ 0,484 e máximo R$ 1,501 (cooperativas e sistemas isolados).

## 4. Consumo de energia (por UF)

A EPE **não publica consumo por município** em dados abertos; o dado mais fino é a UF. Por isso as duas lentes pintam todos
os hexes de um estado com o mesmo valor, e o painel avisa isso.

* Consumo por habitante (MWh/hab., 2025) = consumo na rede da UF em 2025 (todas as classes) ÷ população 2026 da UF.
* Consumo residencial médio (kWh/mês) = consumo residencial da UF em 2025 ÷ soma mensal dos consumidores residenciais
  (o que equivale a: consumo médio por consumidor em cada mês, em média no ano).

Conferência: a soma das 27 UFs é igual ao total do Brasil da planilha (567,2 TWh em 2025); média nacional residencial
179 kWh/mês por consumidor.

Limitação: o denominador é a população de 2026 e o consumo é de 2025 (diferença de ~0,4% ao ano de crescimento populacional).

## 5. Sol e vento (dado físico)

Não dependem de economia nem de população: mostram o **recurso natural**.

* Irradiação global horizontal (kWh/m² por dia, média anual): os pontos da grade de 0,1° (~11 km) do Atlas Solar que
  caem em cada hex são **promediados** (média simples). 70.604 pontos em 5.254 hexes; de 3,8 a 6,0 kWh/m²/dia.
* Vento a 100 m (m/s): o GeoTIFF de 250 m do Global Wind Atlas foi reamostrado **por média** para 0,1° na coleta e depois
  promediado por hex do mesmo jeito. 100 m é a altura típica do cubo de um aerogerador moderno; acima de ~7 m/s
  costuma ser considerado bom para usinas.

Limitação: são médias de longo prazo, modeladas pelos próprios atlas (satélite e reanálise), não medições locais.

## 6. Usinas planejadas (SIGA)

Camada de marcadores **desligada por padrão** ("Mapa" → "Usinas planejadas"). Mostra as usinas com outorga da ANEEL que
ainda não operam: fase "Construção" (círculo cheio) e "Construção não iniciada" (círculo vazado). Cor = fonte; área do
círculo proporcional à potência outorgada.

Conferência: na base há 1.910 usinas futuras somando 90,6 GW; 1.813 delas (82,6 GW) têm coordenadas e aparecem no mapa.
Em operação, o SIGA soma 222,2 GW; a solar centralizada em operação (23,85 GW) bate com o contador de imprensa citado acima.

Limitação importante: **outorga não é obra**. Boa parte das usinas com construção não iniciada (sobretudo solares e
eólicas, 56,6 GW e 13,5 GW) pode nunca ser construída; a camada mostra intenção registrada, não capacidade futura.

## 7. Onde aparecem no site

* Grupo de lentes **Energia**: GD por habitante, sistemas por habitante, crescimento da GD, parcela residencial, tarifa
  residencial, consumo por habitante (UF), consumo residencial (UF), irradiação solar e vento.
* Ficha e planilha dos municípios (`counties.json`): potência e nº de sistemas de GD, potência solar por classe, potência
  até 2024, crescimento, kW por mil habitantes, distribuidora, tarifa e os dois valores de consumo da UF.
* Fontes completas (URL, edição, tamanho e hash dos arquivos) em `web/data/sources.json` e no Almanaque.

## Referências

* ANEEL. *Relação de empreendimentos de geração distribuída*; *SIGA – Sistema de Informações de Geração da ANEEL*;
  *Tarifas de aplicação das distribuidoras de energia elétrica*. Portal de dados abertos da ANEEL,
  https://dadosabertos.aneel.gov.br/. Acesso em 21 dez. 2026.
* BRASIL. Lei nº 14.300, de 6 de janeiro de 2022. Institui o marco legal da microgeração e minigeração distribuída.
* EPE – Empresa de Pesquisa Energética. *Consumo mensal de energia elétrica por classe (regiões e subsistemas)*. Rio de
  Janeiro: EPE, 2026.
* PEREIRA, E. B. et al. *Atlas brasileiro de energia solar*. 2. ed. São José dos Campos: INPE, 2017.
* DAVIS, N. N. et al. The Global Wind Atlas: a high-resolution dataset of climatologies and associated web-based
  application. *Bulletin of the American Meteorological Society*, v. 104, n. 8, p. E1507–E1525, 2023.
