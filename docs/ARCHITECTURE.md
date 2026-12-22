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

- **Site estático + JSON**: zero custo de hospedagem, versão do dado = versão do código, fácil de auditar.
- **Contratos explícitos**: o frontend do usaciv foi reaproveitado sem reescrita porque o pipeline novo produz os mesmos formatos.
- **Proveniência**: cada arquivo de fonte é registrado com URL, data e sha256 e aparece no Almanaque.
- **`null` ≠ 0**: dado ausente fica nulo, nunca vira zero.
