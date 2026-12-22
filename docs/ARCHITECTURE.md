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

## Painéis e kit (`web/js/ext/`)

Todo painel lateral usa a mesma moldura. Um módulo descreve o que tem de próprio; o kit cuida do resto.

| Arquivo | O que faz |
|---|---|
| `kit/painel.js` | `criarPainel(app, {...})`: cabeçalho, abas, município atual, corpo rolável, rodapé de fontes, Esc, foco, aria, botão do menu, link `#chave=valor`, carregando (esqueleto) e erro com "Tentar de novo" |
| `kit/pecas.js` | Peças em HTML: cartão de número, etiqueta *oficial*/*cálculo*, origem (usa `ui/origem.js`), seção, tabela, controles, lentes, estado vazio |
| `kit/graficos.js` | Barras, linha, colunas, pirâmide, dispersão e composição. A paleta passou no `validate_palette.js` da skill dataviz sobre a superfície do painel (`#141f2b`) |
| `kit/fmt.js` | Formatação única em português: `int`, `num`, `pct`, `reais`, `brl`, `usd`, `sinal` |
| `css/kit.css` | Aparência de tudo isso (prefixo `k-`), com 12 px como menor letra. Os `css/<painel>.css` só têm o que o kit não tem |
| `municipio/index.js` | Município atual (carregado antes dos outros) e o chip sobre o mapa |
| `municipio/pagina.js`, `indicadores.js` | A página do município e a lista do que entra em cada seção |

Regras:

- **Um painel por vez, à direita.** Abrir um fecha o outro. No celular é uma folha inferior, que se arrasta entre meia tela e
  tela cheia. A largura sai em `--painel-w`, no `:root` (`0px` fechado ou no celular); a casca usa isso para afastar lentes e legenda.
- **Município atual é estado global.** `app.municipio.get()` devolve o código IBGE ou `null`; `set(geoid | null, {origem, voar})`
  troca; `app.on("municipio", fn)` avisa com `{geoid, nome, uf, origem}` ou `null`. Painel com `municipal: true` (nele ou na aba)
  mostra a busca no cabeçalho, recebe o clique no mapa e se redesenha sozinho.
- **Links.** `#municipio=<geoid>` abre a página; `#municipio=<geoid>.mapa` só deixa o município escolhido. Os links antigos
  (`#agro=`, `#gasto=`, `#dados=ficha.<geoid>`…) continuam valendo.
- **Falta de dado se explica.** Número ausente vira "–" e a página diz o motivo (`porque()` em `indicadores.js`), nunca zero.
- **Dados sob demanda.** `carregarDados(app, nome)` busca o arquivo quando o painel abre; na página, quando a seção chega à tela.

Painel mínimo:

```js
import { criarPainel, carregarDados, secao, int } from "../kit/index.js";
export function install(app) {
  let d = null;
  criarPainel(app, {
    id: "exemplo", botao: "btn-exemplo", icone: "map", rotulo: "Exemplo", titulo: "Exemplo", chave: "exemplo", municipal: true,
    carregar: async () => { d = await carregarDados(app, "exemplo"); },
    desenhar(el) { el.innerHTML = secao("Total", int(d.total)); },
    fontes: () => "<p>Fonte e data.</p>",
  });
}
```

A **região da cidade** (`cityView/`) é outra coisa: a tela de uma cidade do mapa, com todos os municípios da região
metropolitana. Uma leva à outra ("Ver a região" na página; o nome de cada município na região).

## Decisões

- **Site estático com JSON pronto.** Não há servidor para manter nem pagar, e a versão do dado é a versão do código: dá para voltar a
  qualquer data pelo git.
- **Uma tabela larga de municípios que se descreve.** `counties.json` traz, ao lado dos valores, o rótulo, a unidade e a fonte de
  cada coluna. Coluna nova aparece no painel Dados, na API e no dbt sem mudar o código deles.
- **Um passo por tema.** Se uma fonte sai do ar, só aquele passo deixa de rodar e o dado publicado antes continua valendo.
- **Reaproveitar o desenho do usaciv.** O pipeline gera o mesmo formato que o mapa americano lia, então a parte visual pôde ser
  mantida e adaptada aos poucos. Por isso algumas chaves internas seguem em inglês.
- **`null` não é zero.** Dado ausente fica nulo do começo ao fim.
