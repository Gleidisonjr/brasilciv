# brasilciv — o Brasil como mapa de jogo de estratégia

**O Brasil real desenhado como um mapa 4X (estilo Civilization), feito só com dados públicos.**
Terreno em hexágonos a partir de relevo e cobertura da terra, cidades com "rendimentos" tirados do PIB municipal,
lentes que recolorem o país por indicador e usinas como recursos. Todo número tem fonte no Almanaque do app.

[English version](README.en.md) · Demo: `https://<seu-usuario>.github.io/brasilciv/` *(preencher após publicar)*

![Mapa hexagonal do Brasil com estandartes de cidades](docs/media/hero.jpg)

![Navegando pelo mapa](docs/media/brasilciv.gif)

> Fork do [usaciv](https://karpathy.ai/usaciv/) de Andrej Karpathy (código MIT). O frontend, a arte desenhada em
> código e a ideia são dele; este projeto troca os dados dos EUA pelos do Brasil, reescreve o pipeline de dados e
> traduz e adapta a interface.

## O que tem

- **Mapa**: 109×127 hexágonos de 25 km de raio (5.203 no Brasil), projeção Albers do IBGE, 27 unidades da federação,
  relevo do ETOPO1, cobertura da terra do MODIS separada por bioma, rios e represas, rodovias, ferrovias, portos e aeroportos.
- **Cidades**: 245 estandartes — 74 regiões metropolitanas, RIDEs e aglomerações urbanas do IBGE com 150 mil+ habitantes,
  mais municípios de 80 mil+ fora delas e todas as capitais.
- **Rendimentos** (barra superior, estandartes, relatórios com rankings): Comida = valor adicionado da agropecuária,
  Produção = indústria, Ouro = PIB, Comércio = serviços privados, Governo = administração pública. Em reais de 2021.
- **12 lentes**: densidade, PIB per capita, IDHM, peso de cada setor, perfil econômico, clima de Köppen, floresta,
  agropecuária e área urbana. A legenda é um histograma que filtra o mapa por faixa.
- **Tela da cidade**: municípios membros, PIB por setor com especialização (×N vs. Brasil), usinas, cidades parecidas.
- **Recursos**: 136 usinas (hidrelétricas, nuclear, gás, carvão, óleo, biomassa, eólica, solar).
- **Almanaque**: metodologia, regras de cada classificação e todas as fontes com URL e checksum.

| Lente PIB per capita | Perfil econômico | Tela da cidade |
|---|---|---|
| ![](docs/media/lente-pib-per-capita.jpg) | ![](docs/media/lente-perfil-economico.jpg) | ![](docs/media/tela-da-cidade.jpg) |

## Fontes de dados

| Fonte | Publicador | Licença | Ano | Uso |
|---|---|---|---|---|
| PIB dos Municípios | IBGE (via composicao-pib-brasil) | Dados públicos | 2021 | Rendimentos, cidades, estados, lentes |
| Regiões Metropolitanas, RIDEs e Aglomerações Urbanas | IBGE | Dados públicos | 2021 | Cidades do mapa |
| Malha municipal | IBGE (via tbrugz/geodata-br) | Dados públicos | malha 2010 | Terra, estados, município de cada hex |
| Sedes municipais | kelvins/Municipios-Brasileiros | MIT | 2021 | Posição das cidades |
| IDHM | PNUD, Ipea e FJP | Dados públicos | Censo 2010 | Lente IDHM |
| Biomas | IBGE (via dasprado12/biomas_brasil) | Dados públicos | 1:5.000.000 | Cobertura da terra |
| ETOPO1 a 10' | NOAA NCEI (via g2e/etopo10) | Domínio público | 2009 | Relevo, mar |
| MODIS MCD12C1 (IGBP) 0,05° | NASA LP DAAC | Uso livre | 2019 | Cobertura da terra |
| Köppen-Geiger 1 km | Beck et al. 2018 | CC BY 4.0 | 1980–2016 | Lente de clima |
| Natural Earth 1:10m / 1:50m | Natural Earth | Domínio público | v5 | Vizinhos, rios, lagos, rodovias, ferrovias, portos, aeroportos |
| Global Power Plant Database | WRI | CC BY 4.0 | 2021 | Usinas |

Detalhes de cada arquivo em [docs/DADOS.md](docs/DADOS.md); método em [docs/METODOLOGIA.md](docs/METODOLOGIA.md).

## Arquitetura

```
fontes públicas (raw/) → pipeline Python (pipeline_br/) → JSON estáticos (web/data/) → site estático (web/, ES modules + Canvas 2D)
```

Diagrama completo em [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). O site não tem framework, build nem servidor:
qualquer hospedagem estática serve (GitHub Pages, via `.github/workflows/pages.yml`).

## Como rodar

```bash
cd web && python3 -m http.server 8765    # abra http://127.0.0.1:8765
```

Os dados prontos já estão em `web/data/`. Para refazer a partir das fontes (arquivos em `raw/`, listados em `docs/DADOS.md`):

```bash
pip install shapely numpy tifffile imagecodecs xlrd
python3 pipeline_br/world_br.py   # grade, terra/água, relevo, cobertura, rios → world.json
python3 pipeline_br/econ_br.py    # municípios, cidades, estados, país, lentes, recursos, fontes
python3 pipeline_br/infra_br.py   # rodovias, ferrovias, portos e aeroportos
```

## O que mudou em relação ao usaciv

- Projeção Albers do IBGE (paralelos −2° e −22°) passada ao frontend em `world.json` → `projection.albers`.
- Pipeline novo em `pipeline_br/` (o original em `pipeline/` é o dos EUA e fica como referência; algumas funções dele são reutilizadas).
- Rendimentos medem valor em reais (não há ainda emprego por setor e município); Ciência virou Comércio e Cultura virou Governo.
- Cidades por região metropolitana (IBGE) em vez de CBSA; municípios no lugar de condados.
- Interface, formatos de número (R$, "mil", "mi", "bi") e Almanaque em português.
- Desligados por falta de dados do Brasil: conselheiros, cidadãos, distritos, militar, maravilhas e rotas de comércio.

## Limitações conhecidas

- População é a estimativa de 2021 usada no PIB dos Municípios, não o Censo 2022; IDHM é de 2010.
- PIB per capita não é renda: municípios com refinaria, mineração ou usina aparecem muito acima da renda dos moradores.
- O relevo usa ETOPO1 reamostrado a 10': serras estreitas (Serra do Mar) ficam suavizadas.
- O MODIS confunde pasto com savana; dentro da Amazônia e da Mata Atlântica campo/savana é tratado como pasto (heurística documentada).
- Algumas fontes vêm de espelhos no GitHub (não direto do IBGE); a malha municipal é a de 2010.
- Usinas do WRI refletem dados da ANEEL de cerca de 2019.

## Roadmap

1. ✅ Portfólio: README, documentação, GitHub Pages, mídia.
2. 🚧 Engenharia de dados: fontes oficiais (API SIDRA, Censo 2022), cache com proveniência, DuckDB, testes de qualidade, CI.
3. 🚧 Novos dados: emprego (RAIS), minas (ANM), petróleo e gás (ANP), lavouras (PAM), universidades e parques como maravilhas.
4. 🚧 Análises: série temporal do PIB municipal com controle de tempo, clusters de municípios, autocorrelação espacial (LISA), convergência de renda.

## Competências demonstradas

- **Engenharia de dados**: ingestão de fontes heterogêneas (CSV, XLS, GeoJSON, GeoTIFF, binário raster), proveniência
  com checksums, pipeline reprodutível, contratos de dados entre backend e frontend.
- **Análise de dados / economia**: agregação municipal → região → estado, quocientes locacionais, rankings, indicadores ponderados.
- **Geoespacial**: projeção equivalente, grade hexagonal, amostragem raster, point-in-polygon com STRtree, interseção de biomas.
- **Frontend de dados**: visualização em Canvas 2D, lentes com histograma interativo, i18n de um app existente.

## Autor

Gleidison — [GitHub](https://github.com/<seu-usuario>) · [LinkedIn](https://www.linkedin.com/in/<seu-perfil>) *(preencher)*

Código sob licença MIT (ver [LICENSE](LICENSE)), mantendo o crédito a Andrej Karpathy pelo usaciv. Os dados seguem as
licenças das fontes listadas acima.
