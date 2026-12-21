# Arquitetura

```mermaid
flowchart LR
  subgraph Fontes["Fontes públicas (raw/)"]
    IBGE["IBGE<br/>PIB dos Municípios 2021<br/>RMs/RIDEs/AUs 2021<br/>malha municipal, biomas"]
    IPEA["PNUD/Ipea/FJP<br/>IDHM 2010"]
    NOAA["NOAA ETOPO1 (10')"]
    NASA["NASA MODIS MCD12C1<br/>Köppen-Geiger"]
    NE["Natural Earth<br/>países, rios, lagos,<br/>rodovias, ferrovias,<br/>portos, aeroportos"]
    WRI["WRI Global Power<br/>Plant Database"]
  end

  subgraph Pipeline["Pipeline Python (pipeline_br/)"]
    W["world_br.py<br/>projeção Albers IBGE<br/>grade hexagonal<br/>terra/água, relevo,<br/>cobertura, rios"]
    C[("_cache/world.pkl<br/>amostras por hex,<br/>município por ponto")]
    E["econ_br.py<br/>municípios → hex<br/>cidades, estados, país<br/>lentes, recursos, fontes"]
    I["infra_br.py<br/>linhas → ligações<br/>entre hexes"]
  end

  subgraph Dados["Contratos JSON (web/data/)"]
    WJ[world.json]
    CJ[cities.json]
    SJ[states.json]
    NJ[nation.json]
    LJ[lenses.json]
    MJ[counties.json]
    RJ[resources.json]
    IJ[infrastructure.json]
    FJ[sources.json]
  end

  subgraph Front["Site estático (web/)"]
    M["main.js<br/>câmera, Canvas 2D,<br/>estado na URL"]
    R["render/<br/>terreno, água, cidades,<br/>estandartes (arte em código)"]
    U["ui/<br/>barra, painéis, lentes,<br/>relatórios, Almanaque"]
    X["ext/<br/>tela da cidade,<br/>camadas do mapa,<br/>linha do tempo, Dados"]
  end

  IBGE & NOAA & NASA & NE --> W
  W --> C --> E & I
  IBGE & IPEA & WRI --> E
  NE --> I
  W --> WJ
  E --> CJ & SJ & NJ & LJ & MJ & RJ & FJ
  I --> IJ
  Dados --> M --> R & U & X
  Front --> Pages["GitHub Pages<br/>(.github/workflows/pages.yml)"]
```

## Camadas

| Camada | Onde | Responsabilidade |
|---|---|---|
| Fontes | `raw/` (fora do git) | Arquivos originais, cada um com URL e sha256 em `web/data/sources.json` |
| Geometria | `pipeline_br/world_br.py` | Projeção, grade, dono de cada hex (7 pontos de amostra), relevo, cobertura (treliça de 4 km), rios |
| Economia | `pipeline_br/econ_br.py` | Parcela de cada município em cada hex, agregação para hex, cidade, estado e país; lentes; usinas |
| Infraestrutura | `pipeline_br/infra_br.py` | Rasterização de linhas em ligações entre hexes vizinhos; portos e aeroportos |
| Contrato | `docs/DATA_CONTRACTS.md`, `docs/DADOS.md` | Formato de cada JSON, compartilhado entre pipeline e navegador |
| Apresentação | `web/` | ES modules sem build; Canvas 2D; tudo desenhado em código |

## Decisões

- **Site estático + JSON**: zero custo de hospedagem, versão do dado = versão do código, fácil de auditar.
- **Contratos explícitos**: o frontend do usaciv foi reaproveitado sem reescrita porque o pipeline novo produz os mesmos formatos.
- **Proveniência**: cada arquivo de fonte é registrado com URL, data e sha256 e aparece no Almanaque.
- **`null` ≠ 0**: dado ausente fica nulo, nunca vira zero.
