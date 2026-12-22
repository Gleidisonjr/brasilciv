// Os seis passos do tour rápido e a frase de cada painel (mostrada na primeira vez que ele abre: dicas.js).
// Cada passo: {id, titulo, texto (texto ou função(app) → texto), alvo (seletor, elemento ou função(app) → elemento |
// {rect}), antes(app) e depois(app) opcionais, espera (ms antes de medir o alvo)}.

// id do botão → [nome, frase]
export const PAINEIS = {
  "btn-municipio": ["Município", "Escolha um município na busca ou clicando no mapa: o painel acompanha a escolha."],
  "btn-timeline": ["Linha do tempo", "Arraste o ano para ver o PIB de cada município de 2002 a 2023, já corrigido pela inflação."],
  "btn-dados": ["Tabela de dados", "Compare até quatro municípios, cruze duas lentes num gráfico ou baixe tudo em CSV."],
  "btn-pergunte": ["Pergunte ao mapa", "Escolha uma pergunta pronta e a resposta sai como tabela e como destaque no mapa."],
  "btn-cartoes": ["Cartões", "Escolha o lugar e o formato, e baixe a imagem com os números e a fonte já escritos."],
  "btn-conjuntura": ["Conjuntura", "Cada cartão é um indicador oficial do mês; clique nele para ver a série em gráfico."],
  "btn-regional": ["Economia regional", "Acima de 1, o quociente locacional diz que o setor pesa mais ali do que no Brasil."],
  "btn-trabalho": ["Trabalho", "Os salários são do emprego com carteira (RAIS); a informalidade vem da pesquisa do IBGE."],
  "btn-demografia": ["População", "A pirâmide mostra quantas pessoas há em cada idade: base larga, lugar jovem; topo largo, lugar mais velho."],
  "btn-receitas": ["Receitas", "Veja quanto do dinheiro da prefeitura é arrecadado ali e quanto chega do estado e da União."],
  "btn-gasto": ["Gasto", "Cada prefeitura aparece ao lado de cidades de porte parecido, para a comparação ser justa."],
  "btn-agro": ["Agro", "Troque a métrica e o estado no ranking para ver quem mais produz e quem mais toma crédito rural."],
  "btn-comex": ["Comércio exterior", "O valor fica no município da empresa que exporta, que nem sempre é onde o produto foi feito."],
  "btn-moradia": ["Moradia", "O déficit habitacional conta as famílias sem casa adequada, não os imóveis vazios."],
  "btn-relatorio": ["Relatório", "Escolha um município ou estado e baixe um PDF em formato ABNT, com gráficos e fontes."],
};

function hexInfo(app) {
  const g = app.w?.grid;
  const county = app.w?.raw?.county;
  let n = 0;
  if (county) for (let i = 0; i < county.length; i++) if (county[i] >= 0) n++;
  const area = g?.R ? (3 * Math.sqrt(3) / 2) * g.R * g.R : null;
  return { n, area };
}
const num = (v, d = 0) => (v == null || !Number.isFinite(v) ? "–" : v.toLocaleString("pt-BR", { maximumFractionDigits: d }));

// Uma célula perto do centro de Brasília (ou do país), para mostrar o que é um hex.
function hexAlvo(app) {
  const c = (app.data.cities || []).find((x) => /bras[ií]lia/i.test(x.name)) || (app.data.cities || [])[0];
  return c?.cell ?? null;
}

const fone = () => matchMedia("(max-width: 700px)").matches;

export function montarPassos() {
  return [
    {
      id: "hex",
      titulo: "O mapa é feito de hexágonos",
      espera: 800,
      alvo: (app) => {
        const cell = app.__tourCell, g = app.w?.grid;
        if (cell == null || !g) return null;
        const cv = document.getElementById("map").getBoundingClientRect();
        const [sx, sy] = app.cam.toScreen(g.cx(cell), g.cy(cell));
        const r = Math.max(20, g.R * app.cam.scale * 1.2);
        return { rect: { left: cv.left + sx - r, top: cv.top + sy - r, width: 2 * r, height: 2 * r }, redondo: true };
      },
      antes: (app) => {
        const cell = hexAlvo(app), g = app.w?.grid;
        app.__tourCell = cell;
        if (cell == null || !g) return;
        app.setHighlight({ cells: new Set([cell]), color: "#ffe08a", _tour: true });
        app.flyTo(g.cx(cell), g.cy(cell), Math.max(app.cam.scale, 26 / g.R), 600);
      },
      depois: (app) => {
        if (app.state.highlight?._tour) app.setHighlight(null);
        app.home();
      },
      texto: (app) => {
        const { n, area } = hexInfo(app);
        return `<p>São <b>${num(n)}</b> hexágonos de <b>${num(area)} km²</b> cada; este fica em Brasília. Cada um mostra os dados
          do município em que está.</p><p>${fone() ? "Arraste para mover e use dois dedos para aproximar." : "Arraste para mover e use a roda do mouse para aproximar."}</p>`;
      },
    },
    {
      id: "busca",
      titulo: "Ache o seu município",
      alvo: "#topbar .search",
      texto: () => `<p>Digite o nome de um município, de um estado ou de um assunto. Tocar num lugar do mapa também abre os números
        dele.</p>${fone() ? "" : "<p>Atalho: tecla <kbd>/</kbd>.</p>"}`,
    },
    {
      id: "lentes",
      titulo: "As lentes colorem o mapa",
      alvo: () => (fone() ? document.getElementById("nav-lentes") : document.getElementById("lens-dock")),
      texto: (app) => `<p>Cada lente pinta o país com um indicador: renda, esgoto, desmatamento, Bolsa Família… São
        <b>${num(app.data.lenses?.lenses?.length)}</b>, separadas por tema e com busca. Sem lente, você vê o relevo e a vegetação.</p>`,
    },
    {
      id: "legenda",
      titulo: "A legenda explica as cores",
      alvo: "#legend",
      espera: 350,
      antes: async (app) => { await app.ensureLenses?.(["income"]); app.setLens("income"); },
      texto: `<p>Aqui está o PIB por habitante. A barra vai do menor ao maior valor; arraste nela para ver no mapa só uma faixa.
        “O que é e como se calcula” abre a explicação.</p>`,
    },
    {
      id: "menus",
      titulo: "Os painéis aprofundam cada assunto",
      alvo: () => (fone() ? document.getElementById("nav-paineis") : document.getElementById("menus")),
      texto: () => `<p>${fone() ? "Em <b>Painéis</b> e <b>Mais</b>" : "Nestes cinco menus"} estão os gráficos e rankings de economia, trabalho,
        agro, população e moradia, a comparação de municípios e as <b>histórias guiadas</b>.</p>`,
    },
    {
      id: "fontes",
      titulo: "Todo número tem origem",
      alvo: () => document.querySelector("#legend .origem") || document.querySelector("#yields .origem"),
      espera: 250,
      antes: async (app) => { await app.ensureLenses?.(["income"]); app.setLens("income"); },
      texto: `<p>Este botão mostra de onde o número vem, o ano, o link oficial e, quando a conta é do projeto, como ela foi feita.
        <b>Dado oficial</b> está como a fonte publicou; <b>cálculo do projeto</b> é uma conta simples sobre ele.</p>
        <p>A lista completa está no <a href="catalogo.html" target="_blank" rel="noopener">catálogo de fontes</a>.</p>`,
    },
  ];
}
