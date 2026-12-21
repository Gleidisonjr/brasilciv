# Post para o LinkedIn

Anexe `docs/media/brasilciv.gif` (ou `hero.jpg`) e troque os links entre `< >`.

---

**Português**

Transformei o Brasil num mapa de jogo de estratégia, usando só dados públicos. 🗺️

O ponto de partida foi o usaciv, de Andrej Karpathy: os EUA desenhados como um mapa no estilo Civilization. O código é aberto (MIT), então fiz um fork e troquei os dados americanos pelos brasileiros.

O que deu trabalho foi a parte de dados:
• Juntar 11 fontes em formatos diferentes (CSV, XLS, GeoJSON, GeoTIFF, raster binário): PIB dos Municípios e regiões metropolitanas do IBGE, IDHM, relevo da NOAA, cobertura da terra do MODIS/NASA, usinas do WRI e Natural Earth
• Projetar o país (Albers do IBGE) e cortar em 5.203 hexágonos de 25 km de raio
• Distribuir os 5.570 municípios nos hexes pela parcela da área de cada um, para que as somas batam com os totais nacionais
• Usar os biomas para corrigir onde o satélite confunde pasto com savana
• Agregar tudo em 245 cidades (regiões metropolitanas), 27 estados e 12 lentes: PIB per capita, IDHM, peso de cada setor, clima…

Cada número tem fonte, URL e checksum no Almanaque do app, e as limitações estão documentadas (PIB per capita não é renda, IDHM de 2010…).

Próximos passos: pipeline com fontes oficiais e testes de qualidade, dados de emprego, mineração e petróleo, série histórica do PIB e análise espacial.

🔗 Mapa: <link do GitHub Pages>
💻 Código: <link do GitHub>

#CiênciaDeDados #EngenhariaDeDados #AnáliseDeDados #DadosAbertos #Geoprocessamento #IBGE #Python

---

**English (short)**

I turned Brazil into a strategy-game map using only public data. 🗺️

It's a fork of Andrej Karpathy's usaciv (MIT): I kept his map engine and replaced the US data with Brazilian data from 11 sources (IBGE municipal GDP and metro regions, HDI, NOAA relief, NASA MODIS land cover, WRI power plants, Natural Earth). The pipeline projects the country onto 5,203 hexes, apportions 5,570 municipalities by area so totals reconcile with national figures, uses biomes to fix where satellites confuse pasture with savanna, and aggregates everything into 245 cities, 27 states and 12 lenses. Every number has its source, URL and checksum in the in-app Almanac.

Map: <GitHub Pages link> · Code: <GitHub link>

#DataScience #DataEngineering #OpenData #GIS #Python
