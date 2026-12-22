# Arquitetura

Visão geral de como um dado sai da fonte e chega ao mapa. A parte de DuckDB, dbt, Dagster e CI está em [ENGENHARIA.md](ENGENHARIA.md);
o formato de cada arquivo, em [DATA_CONTRACTS.md](DATA_CONTRACTS.md).

```mermaid
flowchart TB
  subgraph coleta["1. Coleta"]
    api["Fontes oficiais<br/>IBGE, MTE, DATASUS, BCB, INPE..."]
    act["GitHub Actions<br/>tools/coleta_*.py"]
    raw[("raw/ e raw_*/<br/>fora do git")]
    api --> act --> raw
  end
  subgraph pipe["2. Pipeline (pipeline_br/)"]
    world["world<br/>grade, terra e água,<br/>relevo, cobertura"]
    econ["econ<br/>municípios, cidades,<br/>estados e país"]
    temas["um passo por tema<br/>infra, social, agro, comex,<br/>trabalho, regional..."]
    world --> econ --> temas
  end
  subgraph dados["3. Dados publicados"]
    web[("web/data/*.json")]
    check{"check<br/>qualidade e contratos"}
    web --> check
  end
  subgraph uso["4. Uso"]
    site["Site estático<br/>web/js, Canvas 2D"]
    apiout["API estática e<br/>pacote Python"]
    dw["DuckDB + dbt"]
  end
  raw --> world
  temas --> web
  check --> site & apiout & dw
```

## Camadas

| Camada | Onde | O que faz |
|---|---|---|
| Fontes | `raw/`, `raw_*/` (fora do git) | Arquivos como foram publicados; URL, data e sha256 de cada um vão para `web/data/sources.json` |
| Geometria | `pipeline_br/world_br.py`, `pipeline/` | Projeção de Albers, grade de hexágonos, dono de cada hex, relevo, cobertura da terra, rios |
| Base econômica | `pipeline_br/econ_br.py` | Parcela de cada município em cada hex; soma para hex, cidade, estado e país |
| Temas | `pipeline_br/*_br.py` | Um passo por assunto; cada um acrescenta colunas, lentes e fontes aos mesmos arquivos |
| Ordem dos passos | `pipeline_br/steps.py` | Lista única, usada pelo comando `build` e pelo Dagster |
| Contratos | `docs/DATA_CONTRACTS.md`, `pipeline_br/contratos.py` | O que cada JSON tem de ter; o segundo testa o que o primeiro promete |
| Site | `web/` | Módulos ES sem build; `main.js` cuida de câmera e estado, `render/` desenha, `ui/` cuida dos menus, `ext/` traz os painéis |
| Empacotamento | `pipeline_br/empacota_br.py` | Versão compacta dos JSON, gerada no deploy, para abrir rápido no celular ([medições](desempenho/README.md)) |

## Decisões

- **Site estático com JSON pronto.** Não há servidor para manter nem pagar, e a versão do dado é a versão do código: dá para voltar a
  qualquer data pelo git.
- **Uma tabela larga de municípios que se descreve.** `counties.json` traz, ao lado dos valores, o rótulo, a unidade e a fonte de
  cada coluna. Coluna nova aparece no painel Dados, na API e no dbt sem mudar o código deles.
- **Um passo por tema.** Se uma fonte sai do ar, só aquele passo deixa de rodar e o dado publicado antes continua valendo.
- **Reaproveitar o desenho do usaciv.** O pipeline gera o mesmo formato que o mapa americano lia, então a parte visual pôde ser
  mantida e adaptada aos poucos. Por isso algumas chaves internas seguem em inglês.
- **`null` não é zero.** Dado ausente fica nulo do começo ao fim.
