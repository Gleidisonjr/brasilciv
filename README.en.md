# brasilciv — Brazil as a strategy-game map

**Real-world Brazil drawn as a 4X (Civilization-style) map, built only from public data.**
Hex terrain from elevation and land cover, cities with "yields" taken from municipal GDP, lenses that recolour the
country by an indicator, and power plants as resources. Every number is sourced in the in-app Almanac.

[Versão em português](README.md) · Demo: `https://<your-user>.github.io/brasilciv/` *(fill in after publishing)*

![Hex map of Brazil with city banners](docs/media/hero.jpg)

> A fork of Andrej Karpathy's [usaciv](https://karpathy.ai/usaciv/) (MIT). The frontend, the code-drawn art and the
> idea are his; this project swaps the US data for Brazilian data, rewrites the data pipeline, and translates and adapts the UI.

## Features

- **Map**: 109×127 hexes of 25 km radius (5,203 in Brazil), IBGE Albers projection, 27 federative units, ETOPO1 relief,
  MODIS land cover split by biome, rivers and reservoirs, roads, railways, ports and airports.
- **Cities**: 245 banners — 74 IBGE metropolitan regions/RIDEs/urban agglomerations with 150k+ people, plus 80k+
  municipalities outside them and every state capital.
- **Yields**: Food = agriculture value added, Production = industry, Gold = GDP, Commerce = private services,
  Government = public administration (2021 BRL).
- **12 lenses**: density, GDP per capita, HDI, sector shares, economic profile, Köppen climate, forest, farmland, urban area.
- **City screen**, **resources** (136 power plants), **Almanac** with methodology and every source (URL + checksum).

## Data sources

IBGE (municipal GDP 2021, metro regions, municipal boundaries, biomes), PNUD/Ipea/FJP (HDI 2010), NOAA ETOPO1,
NASA MODIS MCD12C1, Beck et al. Köppen-Geiger, Natural Earth, WRI Global Power Plant Database.
Full table in [README.md](README.md#fontes-de-dados) and per-file details in [docs/DADOS.md](docs/DADOS.md).

## Architecture

```
public sources (raw/) → Python pipeline (pipeline_br/) → static JSON (web/data/) → static site (web/, ES modules + Canvas 2D)
```

See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md). No framework, no build step; deployed to GitHub Pages by
`.github/workflows/pages.yml`.

## Run

```bash
cd web && python3 -m http.server 8765
# rebuild data:
pip install shapely numpy tifffile imagecodecs xlrd
python3 pipeline_br/world_br.py && python3 pipeline_br/econ_br.py && python3 pipeline_br/infra_br.py
```

## Known limitations

2021 population estimates (not the 2022 Census), 2010 HDI, GDP per capita ≠ income, ETOPO1 at 10' smooths narrow
ranges, MODIS confuses pasture with savanna (a documented biome heuristic is applied), some sources come from GitHub
mirrors, power plants reflect ~2019 ANEEL data. Advisors, citizens, districts, military, wonders and trade routes are
off until Brazilian data is added.

## Roadmap

1. ✅ Portfolio: README, docs, GitHub Pages, media.
2. 🚧 Data engineering: official sources (IBGE SIDRA API, 2022 Census), cached downloads with provenance, DuckDB, data-quality tests, CI.
3. 🚧 New data: jobs (RAIS), mines (ANM), oil & gas (ANP), crops (PAM), universities and parks as wonders.
4. 🚧 Analysis: municipal GDP time series with a time slider, municipality clusters, spatial autocorrelation (LISA), income convergence.

## Skills shown

Data engineering (heterogeneous ingestion, provenance, reproducible pipeline, data contracts), data analysis
(aggregation, location quotients, weighted indicators), geospatial (equal-area projection, hex grid, raster sampling,
spatial indexing), data visualization frontend.

## Author

Gleidison — [GitHub](https://github.com/<your-user>) · [LinkedIn](https://www.linkedin.com/in/<your-profile>)

MIT licence (see [LICENSE](LICENSE)), keeping credit to Andrej Karpathy for usaciv. Data follows each source's licence.
