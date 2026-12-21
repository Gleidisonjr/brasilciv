# Metodologia

## 1. Projeção e grade
Albers equivalente do IBGE (paralelos padrão −2° e −22°, origem −12°/−54°), em km. O retângulo do Brasil com margem de
200 km é coberto por uma grade hexagonal "pointy-top" de 25 km de raio (≈1.624 km² por hex), 109×127 hexes.

## 2. Terra, água e estado de cada hex
Cada hex tem 7 pontos de amostra (centro + 6 a 60% do caminho até os vértices). Cada ponto cai em lago/represa (Natural
Earth 1:10m), num município (malha IBGE), num país vizinho ou no mar. A maioria decide; o centro desempata. Hexes de
"mar" com altitude média positiva e cercados de terra viram terra (correção de bordas entre fontes diferentes). Mar
vizinho de terra ou com menos de 200 m de profundidade é costa.

## 3. Relevo
ETOPO1 reamostrado a 10' e interpolado bilinearmente a 2,5'. Por hex: média e desvio-padrão das amostras ≥ −100 m. O
desvio-padrão é multiplicado por 1,6 para compensar a suavização da grade grossa e então classificado com as regras do
usaciv (colinas ≥ 85 m, montanhas ≥ 260 m ou média ≥ 2.300 m). Hexes cuja parte baixa é planície são rebaixados um nível.

## 4. Cobertura da terra
Treliça de pontos a cada 4 km dentro de cada hex (≈96 pontos), lidos no MODIS MCD12C1 (IGBP, 0,05°, 2019). Os biomas do
IBGE resolvem ambiguidades do IGBP: savana arborizada na Amazônia e Mata Atlântica conta como floresta; campo e savana
nesses biomas contam como pasto (área desmatada); savanas na Caatinga contam como caatinga/arbustos. Hex com ≥ 20% de
área urbana é urbano; senão vence o maior grupo.

## 5. Do município ao hex
A mesma treliça diz em que município cai cada ponto. A parcela de um município num hex é (pontos do município no hex) ÷
(pontos do município no país). População, PIB e valor adicionado são distribuídos por essa parcela. Municípios pequenos
demais para receber pontos entram inteiros no hex da sede. Médias (IDHM) são ponderadas pela população.

## 6. Cidades
Regiões metropolitanas, RIDEs e aglomerações urbanas da composição do IBGE de 2021 com ≥ 150 mil habitantes viram
cidades; o município principal é a capital, quando houver, senão o mais populoso. Municípios fora dessas regiões com
≥ 80 mil habitantes, e as capitais, também viram cidades. A pegada no mapa são os hexes com a maioria dos pontos em
municípios membros.

## 7. Rendimentos e especialização
Comida, Produção, Comércio e Governo são o valor adicionado bruto da agropecuária, indústria, serviços privados e
administração pública; Ouro é o PIB (VAB + impostos). A especialização ×N é a participação do setor no PIB local ÷ a
participação no PIB do Brasil (quociente locacional).

## 8. Lentes
Domínio das cores do 2º ao 98º percentil dos hexes (escala log para densidade e PIB per capita). Lentes categóricas
(perfil, clima) usam a categoria dominante no hex.

## 9. Infraestrutura e recursos
Linhas da Natural Earth amostradas a cada 4 km viram ligações entre hexes vizinhos (algoritmo do usaciv). Usinas do WRI
acima de um limite por tipo (ex.: hidrelétricas ≥ 300 MW); eólicas, solares e biomassa são somadas por hex.

## 10. Validação
Totais conferidos contra os agregados nacionais (população 213 mi, PIB R$ 9,01 tri em 2021), área por UF contra a área
oficial (Amazonas ≈ 1,51 mi km² no mapa), e inspeção visual em vários níveis de zoom.
