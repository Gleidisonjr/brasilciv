# Metodologia do mapa

Como a base do mapa é montada. Os indicadores de cada tema têm o próprio documento em [metodologia/](metodologia/).

## 1. Projeção e grade
Albers equivalente do IBGE (paralelos padrão −2° e −22°, origem −12°/−54°), em km. O retângulo do Brasil com margem de
200 km é coberto por uma grade hexagonal "pointy-top" de 25 km de raio (≈1.624 km² por hex), 109×127 hexes.

## 2. Terra, água e estado de cada hex
Cada hex tem 7 pontos de amostra (centro + 6 a 60% do caminho até os vértices). Cada ponto cai em lago/represa (Natural
Earth 1:10m), num município (malha do IBGE de 2025), num país vizinho ou no mar. A maioria decide; o centro desempata. Hexes de
"mar" com altitude média positiva e cercados de terra viram terra (correção de bordas entre fontes diferentes). Mar
vizinho de terra ou com menos de 200 m de profundidade é costa.

## 3. Relevo
ETOPO1 reamostrado a 10' e interpolado bilinearmente a 2,5'. Por hex: média e desvio-padrão das amostras ≥ −100 m. O
desvio-padrão é multiplicado por 1,6 para compensar a suavização da grade grossa e então classificado com as regras do
usaciv (colinas ≥ 85 m, montanhas ≥ 260 m ou média ≥ 2.300 m). Hexes cuja parte baixa é planície são rebaixados um nível.

## 4. Cobertura da terra
Treliça de pontos a cada 4 km dentro de cada hex (96 pontos), lidos no MODIS MCD12C1 (IGBP, 0,05°, 2019). Os biomas do
IBGE resolvem ambiguidades do IGBP: savana arborizada na Amazônia e Mata Atlântica conta como floresta; campo e savana
nesses biomas contam como pasto (área desmatada); savanas na Caatinga contam como caatinga/arbustos. Hex com ≥ 20% de
área urbana é urbano; senão vence o maior grupo.

## 5. Do município ao hex
A mesma treliça diz em que município cai cada ponto. A parcela de um município num hex é (pontos do município no hex) ÷
(pontos do município no país). População, PIB e valor adicionado são distribuídos por essa parcela. Municípios pequenos
demais para receber pontos entram inteiros no hex da sede. Médias (IDHM) são ponderadas pela população.

## 6. Cidades
Regiões metropolitanas, RIDEs e aglomerações urbanas da composição do IBGE (edição de 2025) com 150 mil habitantes ou mais viram
cidades; o município principal é a capital, quando houver, senão o mais populoso. Municípios fora dessas regiões com 80 mil
habitantes ou mais, e as capitais, também viram cidades. A pegada no mapa são os hexes com a maioria dos pontos em municípios
membros. População: estimativa do IBGE para 2026.

## 7. Barra de indicadores
O PIB é o de 2023 (IBGE), em reais correntes. Os outros quatro indicadores contam **empregos formais** ativos em 31/12/2024
(RAIS), pelo local do empregador: agropecuária; indústria e construção; ciência e tecnologia (atividades profissionais,
científicas e técnicas, mais informação e comunicação); e cultura. Trabalho informal não aparece. O peso de cada setor no valor
adicionado é de 2021, o último ano que o IBGE divulgou com essa divisão.

A especialização ×N é a participação do setor no lugar ÷ a participação no Brasil (quociente locacional, explicado em
[metodologia/regional.md](metodologia/regional.md)).

## 8. Lentes
As cores vão do 2º ao 98º percentil dos hexes, para que poucos valores extremos não apaguem o resto; a escala é logarítmica quando
os valores se espalham por ordens de grandeza (densidade, PIB per capita). Uma razão no hex é sempre soma do numerador ÷ soma do
denominador, nunca média de razões. Lentes de categoria usam a categoria dominante do hex.

## 9. Infraestrutura e recursos
Rodovias do SNV (DNIT), ferrovias da base contínua do IBGE e linhas de transmissão da EPE são amostradas a cada 4 km e viram
ligações entre hexes vizinhos (algoritmo do usaciv). Aeroportos: ANAC. Portos: ANTAQ, completados com a Natural Earth. Usinas em
operação: ANEEL (SIGA), acima de um porte mínimo por tipo (hidrelétricas, 300 MW); eólicas, solares e biomassa são somadas por hex.
Lavouras: Produção Agrícola Municipal. Petróleo e etanol: ANP.

## 10. Validação
`python -m pipeline_br check` confere totais nacionais, chaves, faixas e contratos; os passos de cada tema comparam a soma dos
municípios com o total que o órgão divulgou e param se a diferença passar do limite. As conferências estão descritas em cada
documento de metodologia. O mapa também é inspecionado a olho em vários níveis de zoom.
