# brasilciv — Brazil as a strategy-game map

**Real-world Brazil drawn as a 4X (Civilization-style) map, built only from public data.**
Hex terrain from elevation and land cover, cities with "yields" taken from municipal GDP, lenses that recolour the
country by an indicator, and power plants as resources. Every number is sourced in the in-app Almanac.

[Versão em português](README.md) · Demo: **https://gleidisonjr.github.io/brasilciv/** · [Data catalog](https://gleidisonjr.github.io/brasilciv/catalogo.html) · Code: [github.com/Gleidisonjr/brasilciv](https://github.com/Gleidisonjr/brasilciv)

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
- **44 lenses** in 8 groups: density, GDP per capita, HDI, sectors, climate, land, recent 2023–2026 data (school quality,
  vehicles, formal jobs, cash transfers, cattle, hospital beds…), analyses (municipality types, LISA, growth) and the 2026 GDP forecast.
- **Ask the map** 🔎: questions about the 5,564 municipalities answered with SQL in the browser (DuckDB-WASM, no server,
  no paid key). 15 ready-made questions in Portuguese become SQL; results show as a table, download as CSV and light up
  the matching municipalities (or states) on the map. Optional AI mode: paste your own Claude/OpenAI key (kept in the
  browser only) and a plain-language question becomes SQL.
- **Municipal GDP nowcast 2024–2026** 🔮: gradient boosting with time-based validation; target = municipal real growth
  minus national growth (national 2024–2026 from IBGE quarterly accounts: +9.4% real 2023→2026); shrinkage toward the
  national rate and top-down reconciliation. Test origins 2017–2020: median error 7.3% of GDP (naive 7.6%), GDP-weighted
  error 9.7% (naive 10.0%), 3-year median error 8.6%; 80% intervals covered 77%. Lenses are flagged as estimates.
- **Timeline** of every municipality's GDP 2002–2023 (2025 BRL).
- **[Data catalog](web/catalogo.html)**: a static page listing every source (publisher, edition, licence, official link,
  files with sha256) and the lenses and columns it feeds — 36 sources today.
- **Monthly automated refresh**: a GitHub Actions workflow collects official sources, rebuilds the data and opens a PR.
- 🚧 More work in progress (new municipal sources, UI improvements).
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
pip install -r requirements-br.txt
python -m pipeline_br fetch --official && python -m pipeline_br build && python -m pipeline_br check
```

Government endpoints are collected in GitHub Actions (`tools/coleta.py`, `tools/coleta_*.py`); the monthly
[`data.yml`](.github/workflows/data.yml) workflow runs them, rebuilds every step whose inputs are available
(`tools/build_disponivel.py`), runs quality checks and tests and opens a pull request.

## Known limitations

2024–2026 GDP is a model estimate, not official data; 2010 HDI, GDP per capita ≠ income, ETOPO1 at 10' smooths narrow
ranges, MODIS confuses pasture with savanna (a documented biome heuristic is applied), some sources come from GitHub
mirrors, power plants reflect ~2019 ANEEL data. Advisors, citizens, districts, military, wonders and trade routes are
off until Brazilian data is added.

## Roadmap

1. ✅ Portfolio: README, docs, GitHub Pages, media.
2. 🚧 Data engineering: official sources (IBGE SIDRA API, 2022 Census), cached downloads with provenance, DuckDB, data-quality tests, CI.
3. 🚧 New data: jobs (RAIS), mines (ANM), oil & gas (ANP), crops (PAM), universities and parks as wonders.
4. ✅ Analysis: municipal GDP time series with a time slider, municipality clusters, spatial autocorrelation (LISA), income convergence.
5. ✅ AI & data science: "Ask the map" (in-browser SQL + optional LLM mode), 2024–2026 GDP nowcast with time-based validation.
6. ✅ Data catalog page and monthly automated refresh (GitHub Actions + pull request).
7. 🚧 In progress: more municipal sources and UI improvements.

## Skills shown

Data engineering (heterogeneous ingestion, provenance, reproducible pipeline, data contracts), data analysis
(aggregation, location quotients, weighted indicators), geospatial (equal-area projection, hex grid, raster sampling,
spatial indexing), data visualization frontend, machine learning (time-based validation, honest baselines,
reconciliation with national accounts), analytical SQL in the browser (DuckDB-WASM) with an optional LLM text-to-SQL mode,
and DataOps (scheduled collection in GitHub Actions, incremental builds, automated PRs).

## Author

Gleidison — [GitHub](https://github.com/Gleidisonjr) · [LinkedIn](https://www.linkedin.com/in/<your-profile>)

MIT licence (see [LICENSE](LICENSE)), keeping credit to Andrej Karpathy for usaciv. Data follows each source's licence.
