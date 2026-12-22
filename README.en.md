# brasilciv

[Português](README.md) · **[Open the map](https://gleidisonjr.github.io/brasilciv/)** · [Data catalog](https://gleidisonjr.github.io/brasilciv/catalogo.html) · [API](https://gleidisonjr.github.io/brasilciv/api/)

**An interactive dataset of Brazil.** Economy, jobs, health, housing, climate and territory for all
<!--n:municipios@en-->5,571<!--/n--> municipalities, from <!--n:fontes@en-->94<!--/n--> public sources, on a hex map that looks like a
strategy game. Every number says where it came from, which year it refers to, and whether it is official data or a calculation made
here. The site is static: it opens on a phone, with no sign-up and no server. The interface is in Portuguese.

[![Hex map of Brazil with city banners and the indicator bar](docs/media/mapa.jpg)](https://gleidisonjr.github.io/brasilciv/)

## What you can do

- **Colour the map** with <!--n:lentes@en-->143<!--/n--> lenses grouped by theme. The legend is a histogram that doubles as a filter.
- **Open a municipality** to see its full profile, compare it with others, cross two indicators and download everything as CSV.
- **Explore by topic**: economic indicators, regional economics, labour, agriculture, foreign trade, municipal finance, population
  and social security, housing.
- **Go back in time** with each municipality's GDP from 2002 to 2023, adjusted for inflation.
- **Ask in SQL**, right in the browser, starting from ready-made questions.
- **Use the data elsewhere**: a [static API](https://gleidisonjr.github.io/brasilciv/api/) (JSON, CSV, Parquet), a
  [Python package](pacote/README.md) and [five notebooks](notebooks/).

| A lens | A city | On a phone |
|---|---|---|
| ![GDP per capita lens with its histogram legend](docs/media/lente.jpg) | ![City panel](docs/media/cidade.jpg) | ![The map on a phone](docs/media/celular.jpg) |

## Sources

Mostly Brazilian public agencies: IBGE (GDP, 2022 Census, farm surveys, boundaries), the Labour Ministry (RAIS, CAGED), the Central
Bank, the Treasury, DATASUS (health), INEP (education), INPE (deforestation, fires), ANEEL and EPE (energy), MDIC (trade), plus NASA,
NOAA and Natural Earth for terrain. The [catalog](https://gleidisonjr.github.io/brasilciv/catalogo.html) lists each one with edition,
licence, official link and the sha256 of every file. Formulas are in [docs/metodologia/](docs/metodologia/) (Portuguese).

## How it works

```mermaid
flowchart LR
  F[Public sources] -->|monthly collection<br/>GitHub Actions| R[(raw files)]
  R -->|pipeline_br<br/>Python and pandas| J[(web/data<br/>JSON)]
  J --> Q{quality<br/>and contracts}
  Q --> S[static site<br/>Canvas 2D]
  Q --> A[API and<br/>Python package]
  J --> D[DuckDB + dbt<br/>dimensional model]
```

The pipeline moves each municipal figure onto a grid of <!--n:hexes@en-->5,254<!--/n--> hexes (25 km radius). The site reads the resulting
JSON and draws everything on Canvas, with no framework and no build step. The same data also becomes a tested dimensional model in
DuckDB, documented with dbt ([lineage](https://gleidisonjr.github.io/brasilciv/dbt/)).

## Run it

```bash
cd web && python3 -m http.server 8765      # http://127.0.0.1:8765, using the data in the repository

pip install -r requirements-br.txt         # pipeline, Python 3.12
python -m pipeline_br fetch
python -m pipeline_br build
python -m pipeline_br check && python -m pytest -q tests_br
```

A full `build` also needs the `raw_*` folders produced by `tools/coleta_*.py`. Several government servers only answer from GitHub
Actions, so collection runs there.

## Quality

Municipal sums are checked against the totals each agency published. Pandera contracts cover every file, pytest and dbt tests run on
each pull request, and one test fails if a number in this README drifts from the data. A monthly workflow opens a pull request with new
data, which is reviewed before it goes live.

## Choices and limitations

- **Descriptive statistics only**: sums, ratios, medians, rankings and classic indices. No forecasts, no models, no causal claims.
- **GDP per capita is not income**: it measures where production happens.
- **Formal jobs are not all jobs**: RAIS does not see informal work.
- **Dates differ**: HDI is still from the 2010 Census and GDP by sector is from 2021. Labels always carry the year.
- **A hex is a summary**: municipal values are split by area. Open the municipality for the exact figure.
- **Missing is missing**: shown as blank, never as zero.

## Credits

The idea, the code-drawn art and the base of the site come from Andrej Karpathy's [usaciv](https://karpathy.ai/usaciv/) (MIT), which does
this for the United States. What changed here: the data, the whole pipeline, the map projection, the topic panels, the API, the data
engineering layer and the language.

By [Gleidison](https://github.com/Gleidisonjr), data analyst and Economics student at UFMT (Federal University of Mato Grosso). The code
was developed with an AI assistant (Claude) under the author's direction, choices and review.

Code under the [MIT licence](LICENSE). Data follows each source's licence.
