# Contratos de dados (v2)

O pipeline (Python, `pipeline_br/`) e o navegador (`web/js`) combinam aqui o formato de cada arquivo de `web/data/`. Mude
primeiro o contrato, depois os dois lados. O formato nasceu no usaciv (Andrej Karpathy, MIT); as partes que só valiam para
os Estados Unidos saíram deste documento e continuam no histórico do git.

Regras que valem para todos os arquivos:

* Coordenadas em **km do mapa**: Albers equivalente do IBGE, origem no canto superior esquerdo, y para **baixo**
  (`Albers` e `MapProj` em `pipeline_br/world_br.py`; o navegador lê os parâmetros de `world.json` → `projection`).
* Vetores por hexágono têm `grid.cols * grid.rows` posições, índice `row * cols + col` (hexágono com ponta para cima, linhas
  ímpares deslocadas; `pipeline/core/hexgrid.py` ⇄ `web/js/hex.js`, conferidos pelos casos de `tests_br/fixtures/hex_cases.json`).
* `null` é sempre "sem dado". Nunca grave `0` no lugar de "não sei".
* Dinheiro em reais (não em milhares), `pct` é fração de 0 a 1, `geoid` é o código IBGE de 7 dígitos.
* Várias chaves guardam o nome em inglês do usaciv por compatibilidade: `counties` = municípios, `cbsa` = id da cidade em
  cities.json, `fips` = código da UF, unidade `usd` = reais, `workers` = vínculos formais.
* Parte destas regras é testada em código: `pipeline_br/contratos.py` (Pandera), `pipeline_br/quality.py` e `tests_br/`.

## world.json

```jsonc
{
  "version": 2,
  "grid": {"radius": 25, "cols": 109, "rows": 127},
  "width": 4668.0, "height": 4708.2, "margin": 200,
  "projection": {"min_x": -2174.8, "max_y": 1912.9, "margin": 200, "albers": {"lat1": -2, "lat2": -22, "lat0": -12, "lon0": -54}},
  "owner":  [int],   // -1 água, -2 outro país, >= 0 índice em states
  "county": [int],   // índice em counties, -1 se nenhum
  "elev":   [int],   // metros; em terra, média das amostras de terra; na água, profundidade (<= 0)
  "elev_max": [int], // metros, a amostra de terra mais alta do hex (0 na água)
  "water":  [int],   // 0 terra, 1 oceano, 2 costa, 3 lago ou represa
  "relief": [int],   // 0 plano, 1 colinas, 2 montanhas, 3 picos; 0 na água
  "cover":  [int],   // cobertura da terra (tables.cover); 0 = nenhuma
  "pct": {"forest": [int], "crop": [int], "pasture": [int], "grass": [int], "shrub": [int], "wetland": [int], "developed": [int]},
                     // % das amostras de terra do hex, inteiros de 0 a 100
  "tables": {"water": [{"id", "name", "color", "rule"}], "relief": [...], "cover": [...], "notes": {...}},  // o Almanaque cita estas regras
  "states":   [{"fips": "51", "abbr": "MT", "name": "Mato Grosso"}],
  "counties": [{"geoid": "5103403", "name": "Cuiabá"}],
  "rivers":   [{"name": "Araguaia", "rank": 4, "pts": [x0, y0, x1, y1, ...]}]
}
```

Ids de cobertura (fixos): 0 nenhuma · 1 floresta estacional · 2 floresta tropical · 3 floresta mista · 4 caatinga e arbustos ·
5 savana e campo · 6 mosaico agropecuário · 7 lavoura · 8 área úmida · 9 urbano · 10 solo exposto · 11 gelo.

## cities.json

Lista por população, da maior para a menor. Uma "cidade" do mapa é uma região metropolitana, RIDE ou aglomeração urbana do
IBGE, ou um município grande fora delas (regras em `docs/METODOLOGIA.md`).

```jsonc
{
  "id": "RM04901",                // código da região no IBGE, ou o geoid do município
  "name": "São Paulo", "full": "Região Metropolitana de São Paulo",
  "states": ["SP"], "metro": true, "capital": false, "state_capital": true,   // capital: só Brasília
  "x": 3129.1, "y": 3416.4,       // sede do município principal
  "cell": 9991,                   // hex de terra onde fica o estandarte, único por cidade quando possível
  "population": 21587756, "population_year": 2026, "employed": 9936799,
  "formal_jobs": 8394314, "jobs_year": 2024,
  "yields": {"food": int, "production": int, "gold": R$, "science": int, "culture": int},  // ver nation.json; pode ser null
  "jobs": {"agriculture": int, "...": null},            // vínculos formais por setor
  "gdp": R$, "gdp_year": 2023, "gdp_by_industry": {"agriculture": R$, "industry": R$, "services": R$, "government": R$, "taxes": R$},
  "gdp_by_industry_year": 2021,
  "unemployment": 0.0642, "unemployment_year": 2022, "work_income": 3936, "bachelors": 0.2411, "idhm": 0.789,
  "counties": ["3503901", "..."], "municipalities": 39, // municípios membros
  "footprint": [9990, 9991],      // hexes com a maioria das amostras em municípios membros; inclui sempre `cell`
  "ranks": {"population": 1, "gdp": 1, "gdp_per_capita": 26, "food": 12, "...": null},   // 1 = maior; null se o valor é null
  "peers": ["RM04801", "..."]     // as 5 cidades de população mais próxima (por razão)
}
```

`median_income`, `median_rent`, `home_value`, `rent_burden`, `growth`, `growth_years`, `pop_series`, `gdp_undisclosed` e
`gdp_estimated` são campos do usaciv sem equivalente aqui: existem e valem `null`.

## states.json

As 27 UFs, na ordem de world.json `states`, com os mesmos campos econômicos de uma cidade, mais `fips`, `abbr`, `name`,
`ranks` (1 = maior, entre as UFs) e:

* `label`: `{x, y, angle, size}`, onde escrever o nome no mapa (`angle` em graus no sentido horário, `size` em km do mapa).
* `land`: parcelas de cobertura da terra (0 a 1), média de world.json `pct` nos hexes da UF.
* `energy`: `{unit: "MW", total, by_type, sites, note}`, soma **só das usinas mapeadas** em resources.json (cada tipo tem um
  porte mínimo); não é a capacidade total da UF, e `note` diz isso.

## nation.json

```jsonc
{
  "vintage": "RAIS 2024 · ...", "year": 2024, "gdp_vintage": "...", "jobs_vintage": "...", "population_vintage": "...",
  "nation": { /* mesmos campos econômicos de uma cidade */ },
  "yields": [{"key": "food", "icon": "y-food", "emoji": "🌾", "label": "...", "color": "#7fbf3f",
              "unit": "workers|usd", "industries": ["agriculture"], "description": "..."}],
  "industries": {"agriculture": "Agropecuária, florestal e pesca"},
  "gdp_industries": {"agriculture": "Agropecuária"},
  "country": {"name": "Brasil", "short": "BRASIL", "currency": "BRL"}
}
```

Os rótulos dos rendimentos vêm de `yields[].label`: a interface não escreve o nome à mão. `gold` é o PIB; os outros quatro
contam empregos formais.
## Brasil: números únicos, temas e textos das lentes (passos `econ` e `temas`)

**lenses.json**

* `groups`: os 14 temas, na ordem do menu: `economia`, `trabalho`, `financas`, `agro`, `comercio`, `populacao`, `social`,
  `saude`, `educacao`, `moradia`, `ambiente`, `clima`, `energia`, `territorio`. Cada um tem `id`, `name`, `icon` e
  `description` (uma frase). Os grupos antigos (`people`, `recent`, `analysis`…) não existem mais.
* `lenses`: já vem na ordem de exibição, a mais importante de cada tema primeiro.
* `destaque: true`: de 1 a 3 lentes por tema. Ausente nas outras.
* `name` = `nome_curto` + ` (periodo)`. Ex.: `"Dengue (2026)"`, `nome_curto: "Dengue"`, `periodo: "2026"`.
* `description`: sempre "o que é. Conta: … Período: … Fonte: …".
* `aliases`: id eliminado → id que ficou. Quem abre `#lens=<id>` deve passar o id por aqui antes de procurar a lente.

**nation.json, states.json e cities.json**

* `gdp_per_capita`: PIB de 2023 ÷ população do Censo 2022, como o IBGE publica. Não divida `gdp` por `population`, que é
  a estimativa de 2026.
* `unemployment`: em estados e cidades, Censo 2022. Em `nation.nation`, a PNAD Contínua mais recente, com
  `unemployment_period`, `unemployment_label` e `unemployment_source`. Para comparar um lugar com o Brasil, use
  `unemployment_censo2022`, que existe nos três arquivos.
* `jobs` e `formal_jobs`: RAIS 2025, contagem oficial (`jobs_year: 2025`).
* `yields[].measure`: o que o rendimento conta, `"empregos formais"` ou `"reais de 2023"`.

**trabalho.json**: `rais.brasil.vinculos` e `rais.uf.*.vinculos` são o total oficial; `rais.base.texto` explica por que as
tabelas por sexo, raça, setor e escolaridade somam 1,2% a mais.

Lista completa e motivos: `docs/metodologia/numeros-de-referencia.md`.


## lenses.json

```jsonc
{
  "vintage": "...",
  "groups": [{"id": "...", "name": "...", "icon": "..."}],   // temas do menu de lentes; ler daqui, sem lista fixa
  "lenses": [{
    "id": "density", "group": "...", "name": "População", "icon": "l-people", "emoji": "👥",
    "unit": "hab. / km²", "format": "int|usd|pct|float|minutes|years|category",
    "scale": "log|linear", "domain": [0.2, 164.3],   // 2º e 98º percentis dos hexes; em log, o mínimo é > 0
    "ramp": ["#..", ".."], "higher_is": "good|bad|neutral",
    "source": "ibge_pib",            // id em sources.json
    "description": "...", "note": "...",   // note (opcional): ressalva que a legenda sempre mostra
    "values": [number|null]          // um por hex; null fora do Brasil ou sem dado
  }]
}
```

**Lentes de categoria** (`"format": "category"`): cada valor é um índice em `categories` (`[{id, name, color, description?}]`,
2 ou mais), `ramp` são as cores na mesma ordem, `scale` é `linear` e `domain` é `[0, n - 1]`.

## resources.json

```jsonc
{
  "types": [{"id": "hydro", "name": "Hidrelétrica", "category": "energy|mineral|agri", "emoji": "💧", "icon": "r-hydro",
             "color": "#4fa3e0", "unit": "MW", "description": "...", "source": "aneel_siga"}],
  "items": [{"type": "hydro", "name": "Belo Monte", "x": 2621.1, "y": 1116.3, "cell": 3331, "value": 11233,
             "detail": "...", "state": "PA", "cbsa": null}],   // cbsa: id da cidade cujos municípios contêm o hex
  "summary": {"note": "...", "national": {"hydro": {"count": 66, "value": 91087, "unit": "MW"}}, "states": {"PA": {}}}
}
```

Só entram locais acima do porte mínimo de cada tipo (dito em `description`), então as somas não são totais do país.

## counties.json

Uma linha por município, na ordem de world.json `counties`, **em colunas**:

```jsonc
{
  "vintage": "...",
  "fields": [{"key": "population", "label": "População", "format": "int", "unit": "hab.", "higher_is": "neutral",
              "source": "ibge_censo2022", "description": "..."}],   // um por coluna, na mesma ordem
  "columns": ["geoid", "name", "state", "population", "..."],
  "rows": [["1100015", "Alta Floresta D'Oeste", "RO", 22724, "..."]]
}
```

`rows[i][j]` é a coluna `columns[j]`, descrita em `fields[j]`. `format` é um dos formatos das lentes, ou `text`, ou `km2`. As
três primeiras colunas são sempre `geoid, name, state`. `cbsa` é a cidade do mapa a que o município pertence (ou null) e
`cell` um hex de terra que o representa. Coluna nova entra sem mexer no navegador nem no dbt: ambos leem `fields`.

## Arquivos opcionais de camadas e painéis

O site e o `check` funcionam sem qualquer um dos arquivos abaixo. Regras comuns: `cell` é um índice de world.json, `x`/`y`
são km do mapa, `county` é o geoid, `cbsa` o id da cidade, `state` a sigla da UF, e regras de seleção vão escritas dentro do
arquivo (`rule`/`rules`) para a interface citar. `infrastructure` e `wonders` são pedidos logo depois do primeiro quadro; os
demais só quando algo chama `app.loadData(nome)`.

`citizens`, `districts`, `trade`, `military` e `disasters` são arquivos do usaciv **sem versão brasileira**: não existem em
`web/data/`, `loadData` devolve `null` e as partes da interface que os leriam ficam escondidas.

### infrastructure.json (eager)

Rodovias e ferrovias viram ligações entre hexes vizinhos (sem linhas soltas); portos e aeroportos são pontos. Gerado por
`pipeline_br/infra_br.py`.

```jsonc
{
  "version": 1, "vintage": {"roads": "...", "rail": "...", "ports": "...", "airports": "..."}, "sources": [ids], "rules": {...},
  "road_classes": [{"id", "name"}], "rail_tiers": [{"id", "name"}], "hubs": {"L": "Aeroporto grande"},
  "roads": [[3721, 3722, 0, "BR-116"]],                 // [a, b, classe, nome ou null]; a < b, vizinhos, par único
  "rail":  [[3721, 3845, 0, "EF-151", "operadora"]],    // [a, b, situação, nome, operadora]; os dois últimos podem ser null
  "ports": [{"id", "name", "type", "kind": "organizado|tup", "city", "rank", "tons", "tons_prev", "x", "y", "cell", "county", "cbsa", "state"}],
  "airports": [{"id": "GRU", "icao": "SBGR", "name", "city", "hub": "L|M|S|N", "enplanements", "enplanements_prev", "cargo_kg", "year", ...}]
}
```

Cada linha é amostrada a cada 4 km e um hex que ela só roça pelo canto é descartado (`pipeline/build/infrastructure.py`).
Cada camada cai para a Natural Earth 1:10m quando o arquivo oficial de `raw_infra/` não existe, e `vintage`/`rules`/`sources`
dizem qual fonte valeu:

* `roads`: SNV do DNIT (edição 202604A; BRs planejadas sobre estaduais existentes entram com a sigla da estadual).
  `road_classes` ganha um terceiro item: 0 = duplicada, 1 = pavimentada (ou em obras de duplicação), 2 = implantada /
  leito natural / em obras de pavimentação (`id` "minor", desenhada só de perto). Nome: `BR-116`, `SP-330`.
* `rail`: `[a, b, tier, nome, operadora]` (os dois últimos podem ser null); trechos da BC250 2025 do IBGE;
  `rail_tiers` com 3 itens: 0 operacional, 1 operação não informada, 2 sem operação (tracejada). Nome: `EF-151`.
* `ports`: as 15 maiores instalações de 2025 (ANTAQ, `tons` em toneladas métricas, `tons_prev` = 2024 pela variação
  publicada, `kind` "organizado" | "tup", `city`, `rank` 1–15), depois os demais portos da Natural Earth sem tonelagem.
  `domestic`/`foreign`/`imports`/`exports` ficam null (a base bruta da ANTAQ estava fora do ar).
* `airports`: passageiros embarcados da ANAC (`enplanements`, `enplanements_prev` = ano anterior, `deplanements`,
  `cargo_kg`; `cargo_lbs` fica null), `icao`, e o ano corrente parcial em `enplanements_next`/`year_next`/`months_next`.
  `hub` pela fatia nacional de embarques (≥ 1% L, ≥ 0,25% M, ≥ 0,05% S, senão N); posição pelo ICAO (OurAirports).

### power.json (lazy, brasilciv)

Linhas de transmissão e subestações existentes (≥ 230 kV) do WebMap da EPE, para a camada opcional "Energia" (desligada
por padrão; o arquivo só é baixado quando a camada é ligada). Construído no passo `infra`. Cerca de 200 kB.

```jsonc
{
  "version": 1, "vintage": "EPE, WebMap …", "sources": ["epe_webmap"], "rule": "…",
  "tiers": [{"id": "ehv", "name": "≥ 500 kV"}, {"id": "hv", "name": "230 a 499 kV"}],
  "links": [[3721, 3722, 0, 500, 12]],   // [a, b, tier, kV, índice em lines]; a < b, vizinhos, par único
  "lines": [{"name": "LT 500 kV …", "owner": "CHESF", "kv": 500, "since": 2014 | null}],
  "substations": [{"id": "se0", "name": "SE …", "kv": 800, "kv_label": "800/500", "owner": "…", "since": 2019 | null,
                   "x": …, "y": …, "cell": …, "state": "RJ"}]   // ordenadas por kV, desc
}
```

### wonders.json (eager)

Parques nacionais mais visitados, universidades e patrimônios mundiais. Gerado por `pipeline_br/extras_br.py`.

```jsonc
{
  "version": 1, "vintage": {"parks", "universities", "unesco"}, "sources": [ids],
  "rules": [{"id": "national_park|research_university|unesco", "kind", "kinds"?, "year"?, "curated"?, "text"}],  // texto citado na interface
  "national": {"park_visits", "park_visits_year", "unesco_sites"},
  "wonders": [{"id", "name", "short", "kind": "natural|university|landmark", "rule", "rank", "metrics": {...}, "motif",
               "x", "y", "cell", "cells": [..] | null, "county", "cbsa", "state", "curated": bool}]   // rank dentro da regra
}
```

### energia_usinas.json (lazy, brasilciv)

Usinas com outorga da ANEEL ainda não em operação (SIGA: fase "Construção" ou "Construção não iniciada"), para a camada
"Usinas planejadas" (web/js/ext/energia, desligada por padrão). Gerado por pipeline_br/energia_br.py.

```
{"version": 1, "sources": ["aneel_siga_futuras"], "vintage": "2026-12-01", "n": 1813, "nota": "...",
 "resumo": [{"DscFaseUsina": "Construção", "SigTipoGeracao": "EOL", "n": 36, "mw": 1325.1}, ...],
 "usinas": [{"x": km, "y": km, "cell": int, "nome": str, "tipo": "solar|eolica|hidro|termica|nuclear|outra",
             "sigla": "UFV|EOL|UHE|PCH|CGH|UTE|UTN", "fase": str, "fonte": str, "mw": potência outorgada, "mun": str}]}
```
`usinas` em ordem decrescente de MW; ficam de fora as sem coordenadas (0,0) no SIGA.
### comex.json (painel Comércio e camada "Rotas de exportação"; baixado só quando um deles é aberto)

Gerado por `pipeline_br/comex_br.py` (ComexStat, US$ FOB). Metodologia: `docs/metodologia/comex.md`.
- `periodos`: `{"2025": "2025", "2025ytd": "jan–nov/2025", "2026": "jan–nov/2026"}`; `mes_corte`.
- `paises` `{CO_PAIS: [nome, ISO3]}`, `produtos` `{SH4: nome}`, `fatores` `{01|02|03|?: nome}`.
- `mun[geoid]`: `e`/`i` = `[2025, jan–mês/2025, jan–mês/2026]` exportação/importação; `ep25|ep26|ip25|ip26` = até 8
  `[CO_PAIS, US$]`; `es25|es26|is25|is26` = até 8 `[SH4, US$]`; `x25|x26` = `[US$ China, nº destinos, maior participação,
  HHI, US$ básicos, US$ semimanufaturados, US$ manufaturados, US$ não classificado]`.
- `brasil`: totais `exp`/`imp` por período, rankings (`*_paises`, `*_produtos`, `*_municipios`, `*_uf`), `fator`,
  `conc`, `fator_oficial_ncm`, `china_api` e `conferencia` (soma dos arquivos × API oficial).
- `rotas`: `urfs[CO_URF] = {nome, oficial, x, y, via, total{período}}`, `paises[CO_PAIS] = {x, y, rumo}` (âncora na
  elipse em volta do Brasil), `arcos[período] = [[CO_URF, CO_PAIS, US$]]`, `ranking[período]`, `cobertura[período]`.

### receitas.json (lido pelo painel web/js/ext/receitas)

Gerado por `pipeline_br/receitas_br.py` a partir da DCA (SICONFI, Anexo I-C). Chaves: `vintage` ("DCA 2025"), `ano`,
`anos` (ano da DCA → nº de municípios), `fonte` (id no sources.json), `metodologia` (URL), `componentes`
([{`id`, `nome`, `grupo`, `descricao`}] na ordem das colunas), `portes` (7 rótulos de faixa populacional), `colunas`
(`ano`, `pop`, `total`, os 11 componentes e `icms_bruto`), `municipios` (geoid → lista na ordem de `colunas`; valores em
R$ correntes, líquidos de deduções; `total` = receita corrente líquida; `outras` = `total` − demais componentes),
`medianas` (`brasil`, `uf` → UF, `porte` → lista; cada uma com `n` e, por componente, `<id>_pc` em R$/hab e `<id>_pct`
em fração da receita, mais `total_pc`, `propria_pc`, `propria_pct`, `iss_icms_pct`, `iss_icms_pc`) e `totais_brasil`
(soma em R$ de cada componente e do total). Colunas `receita_*` e `porte_populacional` entram no counties.json com
`source: stn_siconfi_receitas`.
### gasto.json (carregado sob demanda pelo painel web/js/ext/gasto)

Gerado por `pipeline_br/gasto_br.py` (metodologia em `docs/metodologia/gasto.md`). Só estatística descritiva.
`ano_dca`, `vintage`, `nota`, `grupos` ([{id, label}] de porte populacional), `metricas` ([{key, label, unit, format,
higher_is, tipo: gasto|resultado, source}]), `columns`/`rows` (um município por linha: `geoid, name, uf, grupo, pop,
ano_dca`, o valor de cada métrica e `q_<métrica>` = quartil 1–4 dentro do grupo de porte), `resumo` (`brasil`,
`grupo.<id>`, `uf.<UF>` → métrica → `{n, p25, p50, p75}`), `inconsistentes` (geoids com gasto > receita corrente,
fora das razões de %), `totais` (R$ de educação e saúde, nº de municípios, matrículas).
### conjuntura.json (lazy, painel Conjuntura)

Gerado por `pipeline_br/conjuntura_br.py` a partir de `raw_conjuntura/` (`tools/coleta_conjuntura.py`); carregado só quando
o painel abre (`app.loadData("conjuntura")`). Só dados oficiais observados, sem expectativas nem projeções
(metodologia: `docs/metodologia/conjuntura.md`).

```jsonc
{
  "versao": 1,
  "atualizado": "2026-12-21",          // data mais recente entre as séries do SGS
  "nota": "...",
  "cartoes": ["selic", "ipca_mes", ...],   // ids de `series`, na ordem dos cartões do Resumo
  "graficos": [{"id": "juros", "titulo": "Juros e inflação", "tipo": "linha" | "barra", "series": ["selic", "ipca_12m"],
                "unidade": "%", "nota": "..."}],  // todas as séries de um gráfico têm a mesma unidade (um eixo só)
  "series": [{
    "id": "selic", "nome": "Selic meta (Copom)", "unidade": "% a.a." | "%" | "R$/US$" | "R$ bilhões" | "vagas" | "índice (2002 = 100)",
    "tipo": "taxa" | "nivel" | "fluxo",   // taxa: variações em p.p.; nivel: em %; fluxo: somas no ano e em 12 meses
    "freq": "M" | "TM" | "T",             // mensal, trimestre móvel (data = último mês), trimestral ("2026T3")
    "fonte": "Banco Central do Brasil (SGS)", "codigo": "SGS 432", "url": "https://...", "nota": "..." | null,
    "decimais": 2,
    "datas": ["2015-01", ...], "valores": [12.25, ...],   // dado oficial (Selic: último dia do mês; crédito ÷ 1000)
    "rotulos": ["dez-jan-fev 2015", ...],                  // só na desocupação em trimestre móvel
    "ultimo": {"data": "2026-11", "valor": 15.0,
               "destaques": [{"rotulo": "vs. mês anterior", "valor": 0.0, "unidade": "p.p." | "%" | "vagas" | "R$/US$"}]}
               // destaques = CÁLCULOS do projeto (diferenças, variações, somas, acumulado em 12 meses)
  }],
  "uf": [{
    "id": "desocupacao_uf" | "ibcr_uf_12m" | "ipca_rm_12m" | "ipca_rm_mes" | "caged_uf" | "caged_uf_12m",
    "nome": "...", "unidade": "%", "escala": "seq" | "div", "freq": "M" | "T", "fonte": "...", "url": "...",
    "nota": "..." | null, "decimais": 1,
    "datas": ["2015T1", ...], "valores": {"SP": [7.4, ...], ...},   // só as UFs com dado; null = sem dado no período
    "nomes": {"SP": "São Paulo"}             // opcional: área do IPCA (RM/capital) ou código SGS do IBCR de cada UF
  }],
  "coleta": {"sgs": {"ok": true, "edicao": "...", "url": "..."}, ...},
  "caged_origem": ["caged_uf_2020.csv (desde jan/2020)", "caged_uf_recente.csv"]
}
```

## sources.json

Lista de `{id, title, publisher, homepage, license, description, used_for, vintage, files: [{file, url, retrieved, sha256, bytes}]}`.
Todo `source` de lente e de coluna aponta para um `id` daqui.

## Browser module boundaries (web/js)

* `world.js`: `prepareWorld(world, cities, extras) → w` with `w.grid`, `w.raw`, `w.stateColor[]`, `w.cityByCell: Map<cell, city>`;
  `applyLens(w, lens, band = null)` sets `w.colors`/`w.rgb`; exports `WATER = -1`, `FOREIGN = -2`.
* `camera.js`: `Camera` with `fit()`, `toScreen()`, `toWorld()`, `zoomAt()`, `panBy()`, `centerOn()`, `flyTo(x, y, scale, ms)`,
  `step(dt) → bool stillMoving`, `view()`.
* `render/*`: map drawing and banners. `main.js` owns input, state and wiring. `ui/*` owns DOM panels.
* The `state` object (owned by `main.js`, read by `render/*`): `cities`, `lens` (a lenses.json lens or null = terrain),
  `band` (`[t0, t1]` in normalised lens units 0..1, or null: cells outside are dimmed, see `applyLens`), `hoverCell`,
  `selectedCity` (a city object or null), `selectedState` (a state index, abbr, fips or `{index|abbr|fips}`, or null;
  resolved with `world.js` `stateIndex(w, ref)`), `showResources`.
* `render/snapshot.js`: `renderToCanvas(target, cam, w, state, nation, opts) → {cam, hits}` draws a full frame off-screen
  (share images, OG cards) without touching the on-screen cache. `target` is a canvas, OffscreenCanvas or 2D context;
  `opts`: `banners = true`, `overlay = true`, `dpr = 1`, `fit = "contain"|"cover"|"same"`, or an explicit `scale`, `x`, `y`.

## Browser extension API (window.__app; main.js "extension API", app/api.js)

Extensions live in `web/js/ext/<name>/index.js` and export `install(app)`; `ext/index.js` lists the ones that load. The API:

**Data.**
* `app.data.<name>`: the core files (`world`, `cities`, `states`, `nation`, `lenses`, `resources`, `sources`) are loaded
  before anything runs. Optional files: `undefined` until loaded, `null` when missing (404) or invalid.
* `app.loadData(name) → Promise<data | null>`: loads `data/<name>.json` once (cached promise; later calls return the same
  promise) and sets `app.data[name]`. Emits `"data"` `{name, data}` when it arrives. `infrastructure` and `wonders` are
  requested automatically right after the first frame; `counties` and the panel files only when something calls `loadData`. `app.loadCounties()` = `app.loadData("counties")`.
* **Pacote de dados (brasilciv, `pipeline_br/empacota_br.py`, `web/js/app/pack.js`).** Quando o `index.html` tem
  `<meta name="brasilciv-pack">` (bloco gerado pelo passo `empacota` e no deploy do Pages), os arquivos vêm de
  `web/data/pack/` em formato colunar e são decodificados de volta para os mesmos objetos de `data/<name>.json`. As
  lentes chegam **sem `values`** (só metadados); os valores de cada grupo de lentes são baixados quando uma lente do
  grupo é escolhida (`app.setLens` espera por eles antes de trocar o mapa). Quem lê `lens.values` de uma lente que não
  é a ativa deve antes `await app.ensureLenses(ids?)` (sem argumento: todas). `app.lensReady(idOrLens)` diz se os
  valores já estão em memória. Sem o pacote (desenvolvimento local), as duas funções resolvem na hora.
  Medições e escolhas: `docs/desempenho/README.md`.

**Static map layers** (art that belongs in the cached map, drawn once per cache render):

```js
const off = app.registerStaticLayer({
  id: "roads",                 // unique; registering the same id again replaces the layer
  z: 55,                       // where it draws among the built-in steps (app.layerZ / render/map.js Z)
  draw(ctx, vp, w, o) {},      // required. ctx starts in world km (saved/restored around the call)
  visible() { return on; },    // optional; false = not drawn, not hit-tested (part of the cache key)
  sig() { return "v1"; },      // optional; any string that changes when the art must re-render (cache key)
  minRpx: 6, maxRpx: Infinity, // optional zoom range in hex radius css px (drawn when minRpx <= Rpx < maxRpx)
  hit(xKm, yKm, Rpx) { return item | null; },   // optional hover / click test, pointer in world km
  tooltip(item) { return "<b>html</b>" | {text: "plain"} | null; },  // optional; a string is HTML: escape data yourself
  click(item, ev) { return true; },             // optional; true consumes the click (see below)
  warm(ctx, vp, w, o) {},      // optional; paint sprites for vp's zoom in idle time (stamps may land anywhere)
  snapshot: true,              // default true: drawn into share images too
});
off();   // or app.unregisterStaticLayer("roads" | layer)
```

* `o` = `{Rpx, s, dpr, lod, lens, selectedCity, showResources, snapshot, app, cells, range: {r0, r1, c0, c1},
  world(), screen(), toScreen(x, y) → [css px]}`. `cells` are the visible cell indices; `o.screen()` switches ctx to
  screen css px of the cache canvas (use `o.toScreen`), `o.world()` back. Use sprites (`render/art/sprites.js`
  getSprite/drawSprite) for anything richer than a few paths.
* Built-in z steps: `WATER 10`, `LAND 20` (land tiles), `GRID 30`, `GLYPHS 40` (terrain), `RIVERS_BORDERS 50`, `CITIES 60`
  (city tiles), `FOG 70` (edge mist), `RESOURCES 80` (screen-space icons), `LABELS 90` (state names). A layer with z
  between two steps draws after the lower one; equal to a step = right after it. Suggested slots: 45 terrain
  improvements, **55 roads and rail**, 58 restricted ground / protected land hatching, **65 sites** (ports, airports,
  forts, wonders, plaques), **85 trade routes** (above resources, under state names).
* The cache key includes every layer's id, `visible()` and `sig()`, so toggling or restyling re-renders the cache and
  nothing else does. Errors in `draw`/`hit`/`sig`/... are logged once per layer and the layer is skipped.
* **Performance**: nothing may animate continuously (an idle map draws no frames); keep each layer under ~3 ms per cache
  render at typical zooms (time it with `drawStatic(..., {layers: app.staticLayers(), timings: T})`: it reports
  `layer:<id>`); precompute geometry once (not per draw); cull to `vp`.
* `app.staticLayers()` lists the registered layers; `app.hitLayer(mx, my)` (screen css px) → `{layer: id, item} | null`.

**Hover and click.** The hover tooltip asks the layers (highest z first, only those drawn at the current zoom) after the
city banners: the first non-null `hit()` wins and its `tooltip(item)` is shown (the cell tooltip otherwise). The
`"hover"` event payload is `{cell, city, resource, x, y, layer, item}` (`layer` = id or null). A click builds
`ev = {cell, city, resource, state, x, y, pointerType, layer, item}`; outside a mode the layer's `click(item, ev)` goes
first (true consumes it), then the `"mapclick"` handlers, then the default (select city/state). While a mode is active
(City View) the `"mapclick"` handlers go first and the layer's `click` only after them.

**Map toggles.** `app.ui.addMapToggle({id, label, icon, get() → bool, set(on), title?, default?}) → remove()`: a switch
in the "Map" menu next to the Resources toggle in the lens dock (one button + a small menu, so it fits phones). `set` is
yours (flip the state your layer's `visible()` reads); main redraws. The hash key `layers` lists the switches that are on
(`#layers=roads,rail`, `layers=none`) and is written only while some switch differs from its default; switches
added after load are set from it, and ids whose extension has not loaded yet stay in the URL. `app.ui.mapToggles()` →
`[{id, label, on}]`. `app.ui.setMapToggle(id, on) → bool` switches one from code exactly as the menu would (redraw,
hash); false if no toggle has that id (yet).

**URL.** Core keys: `lens`, `city` (cities.json id), `state`, `at`, plus extension keys (`layers`, `dados`, ...).
* `#state=` accepts the UF code (`51`), the abbreviation (`MT`, `mt`) or the state name; a link keeps the form it
  was opened with.
* `at=x,y,z`: `x`, `y` = the map-km point at the centre of the screen (rounded), and `z` = **log2(camera scale ÷
  home-fit scale)**, the zoom relative to the "whole country fits" view: `0` = home framing, `1` = twice as close,
  negative = zoomed out past it. It is relative so a link frames the same area on any screen size; it is *not* the
  absolute scale (css px per km) that `app.flyTo(x, y, scale)` and `camera.scale` use. Convert with
  `scale = fitScale × 2^z`. `at` is written only once the user (or an extension) has moved the camera.
* When the hash is written: during a fly-to the link names the **destination** right away (within one 350 ms debounce
  of the flight starting); after a pan or wheel zoom it catches up 350 ms after the camera settles; `app.setMode`
  writes it on the next task. Lens, selection and mode changes push a history entry (Back undoes them); camera moves
  replace the current one. `app.hash.flush()` writes immediately (Share calls it before copying).

**Optional state and debug handles** (not data contracts; don't rely on them from other extensions without asking):
* `state.cityBadges`: an optional `Map<city id, {label, color: "#rrggbb"}>` that `render/banners.js` reads to draw a
  city-type tab on banners that show their yield row. Filled by `ext/cityView` from districts.json; absent = no tabs.
* `app.cityView.model`: read-only getter on the City View's current model (debugging).
* `app.dados = {open(tab?), close(), ctx, model}`: added by `ext/dados` (painel Dados: ficha do município, comparar,
  cruzar lentes, baixar CSV). It reads every counties.json column through `fields` (no fixed list; themes are guessed
  from key, label and source) and every lens with `values` and `domain`. URL key `dados=` (`ficha.<geoid>`,
  `comparar.<geoid>,…`, `cruzar.<lens>,<lens>,<hex|muni>`, `baixar`). `app.search.addEntries([{name, sub, pop, icon,
  onPick}])` adds results to the top search (the panel adds the municipalities on the search box's first focus).
* `ext/timeline` reads timeseries.json generically: every `[year][cell]` matrix aligned with `cells` becomes a map
  measure (level and growth since the first year), and every yearly array in `nation` / `states` / `cities` a chart
  series. Optional `labels: {key: "Rótulo"}` and `units`/`domain` entries name and scale new series.
* `app.mapArt = {model, on, layers}`: added by `ext/layers` for debugging. `model` holds `installations`, `ports`,
  `airports`, `wonders`, each item `{data (the json row), cell, x, y}`. The layers' hit items have the shape
  `{kind: "fort"|"range"|"port"|"airport"|"wonder"|"route", data}` (route items: `data.route` with `a`/`b`).

**Lenses.** Legend ticks print numbers only (plus short units: %, $, min, /km²); a longer `unit` is printed once under
the ticks, so keep `unit` a plain phrase ("famílias por 100 hab."), not part of the number. `lens.note` is shown in the legend; `format: "category"` lenses get a swatch legend (see lenses.json).

### demografia.json (lazy, painel População)

Gerado por `pipeline_br/demografia_br.py` (metodologia em `docs/metodologia/demografia.md`).
- `brasil`: `pop2010`, `pop2022` (Censos), `pop2026` (estimativa IBGE, base ajustada), `cresc_2010_2022` (fração ao ano),
  `ind2010`/`ind2022` (`pop`, `pop5`, `jovens` 0–14, `ativos` 15–64, `idosos` 65+, `envelhecimento`, `dependencia`,
  `dep_jovens`, `dep_idosos`, `razao_sexo`), `piramide` (`grupos`: 21 rótulos; `"2022"`/`"2010"`: `[homens[21], mulheres[21]]`),
  `inss` (`beneficios_dez2025`, `valor_2025` R$, `por_100hab`, `valor_hab` R$, `pct_pib` fração), `migrantes_interestaduais_<ano>`.
- `ufs[]`: `uf`, `nome`, `cod`, `cell` (hex da capital), os mesmos campos de população/idade, `piramide2022`/`piramide2010`,
  `mig2022`/`mig2010` (`imigrantes`, `emigrantes`, `saldo`, `taxa_liquida` ‰ da pop. de 5+ anos, `do_exterior`), `inss`.
- `fluxos["2022"|"2010"]`: os 30 maiores fluxos entre UFs (`de`, `para`, `pessoas`, `cell_de`, `cell_para`).

### demografia_piramides.json (lazy, só quando o painel mostra um município)

`{grupos[21], ordem, mun: {geoid: [h2022×21, m2022×21, h2010×21, m2010×21]}}`; municípios criados depois de 2010 têm só 42 valores.

### agro.json (carregado sob demanda pelo painel web/js/ext/agro)

Gerado por `pipeline_br/agro_br.py` (metodologia em `docs/metodologia/agro.md`). Só estatística descritiva.
`vintage`, `ano_producao`, `ano_credito`, `nota`; `columns`/`rows` (um município por linha: `geoid, name, uf, pop,
land_km2`, valor da produção total e por origem — `vpa, lavouras, animal, aquicultura, silvicultura, extracao` em R$ —,
`area_lavoura` e `pasto_ha` em ha, `vpa_pib_2023` em %, crédito rural do ano (`credito, contratos`, por finalidade
`custeio…industrializacao` e `<finalidade>_n`, por programa `pronaf, pronamp, demais` e `<programa>_n`, por atividade
`agricola, pecuaria`), `credito_2026`/`contratos_2026` (ano incompleto), razões `credito_ha` (R$/ha) e `pronaf_pct` (%),
seguro rural `psr_*` e `psr_area_pct` (%), Garantia-Safra `gs_valor, gs_pagamentos`, `top_produtos` ([[nome, R$]] até 5)
e `animal_detalhe` ({produto: R$})); `null` = sem dado. `resumo` (`brasil`, `uf.<UF>` → razão → `{n, p25, p50, p75}`),
`partes_vpa`, `produtos_brasil`, `animal_brasil`, `credito` (`anos.<ano>` totais do Brasil e `meses`, `programas`
código → nome, `finalidades`), `psr.<ano>`, `garantia_safra.<ano>`, `precos` ([{id, nome, indicador, unidade, fonte,
meses ["AAAA-MM"], valores, obs, ultimo}] médias mensais CEPEA), `precos_uf` (Conab: `<produto>.uf.<UF>` = [["AAAA-MM", R$]]),
`totais`, `conferencia` (nome → {calculado, oficial, unidade, dif_pct}).
