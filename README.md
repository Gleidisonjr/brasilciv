# brasilciv: o Brasil como jogo de estratégia, feito com dados reais

Fork do [usaciv](https://karpathy.ai/usaciv) de Andrej Karpathy (código MIT, ver LICENSE) com os dados trocados pelos do Brasil.
O frontend (web/) é o dele, traduzido e adaptado; o pipeline do Brasil está em `pipeline_br/`.

## Rodar

    cd web && python3 -m http.server 8765     # http://127.0.0.1:8765

## Refazer os dados

Os arquivos de origem ficam em `raw/` (ver `web/data/sources.json` para URLs e checksums). Depois:

    pip install shapely numpy tifffile imagecodecs xlrd
    python3 pipeline_br/world_br.py    # grade, terra/água, relevo, cobertura, rios → web/data/world.json
    python3 pipeline_br/econ_br.py     # municípios, cidades, estados, país, lentes, recursos, fontes
    python3 pipeline_br/infra_br.py    # rodovias, ferrovias, portos e aeroportos

## O que mudou em relação ao usaciv

- Projeção Albers do IBGE (paralelos -2° e -22°, origem -12°/-54°), passada ao frontend em `world.json projection.albers`.
- Cidades = regiões metropolitanas, RIDEs e aglomerações urbanas (IBGE 2021) com 150 mil+ habitantes, mais municípios de 80 mil+ fora delas e capitais.
- Rendimentos em reais (PIB dos Municípios 2021): Comida = VAB agro, Produção = VAB indústria, Ouro = PIB, Comércio = VAB serviços, Governo = VAB administração pública.
- Cobertura da terra do MODIS MCD12C1 (IGBP) com os biomas do IBGE; relevo do ETOPO1 a 10'.
- Recursos = usinas do WRI Global Power Plant Database.
- Conselheiros (advisors), cidadãos, distritos, militar, maravilhas e rotas de comércio ficaram desligados: faltam dados do Brasil.

## Próximos passos possíveis

Dados de emprego (RAIS/Censo 2022) para cidadãos e distritos; minas (ANM), petróleo e gás (ANP), lavouras (PAM);
universidades e parques como maravilhas; e mecânicas no estilo Victoria 3.
