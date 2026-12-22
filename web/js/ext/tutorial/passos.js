// Passos do tour de primeiro acesso. Cada passo: {id, titulo, texto (texto ou função(app) → texto), alvo (seletor,
// elemento ou função(app) → elemento | {rect}), antes(app) e depois(app) opcionais, espera (ms antes de medir o alvo)}.
// Os botões do topo são descobertos na hora (qualquer botão novo entra no tour com o texto do seu "title").
import { esc } from "../../format.js";

const SO_DESCRITIVO = "Só descritivo: mostra e compara os dados, sem previsões nem modelos.";

// Texto curto de cada painel do topo: o que mostra · de onde vêm os dados.
export const PAINEIS = {
  "btn-timeline": ["Linha do tempo", "Anima o PIB de cada município ano a ano, de 2002 a 2023, corrigido pela inflação para reais de 2025.", "IBGE, PIB dos Municípios; IPCA"],
  "btn-dados": ["Dados", "A ficha completa de cada município, comparar cidades lado a lado, cruzar duas lentes num gráfico e baixar tudo em CSV.", "a mesma tabela que alimenta as lentes"],
  "btn-pergunte": ["Pergunte ao mapa", "Perguntas prontas, como “os 10 municípios com maior PIB per capita”, respondidas no seu navegador. Quem sabe SQL pode escrever a sua.", "a tabela de municípios, consultada com DuckDB no navegador"],
  "btn-cartoes": ["Cartões", "Gera uma imagem pronta de um município, de um estado ou da lente atual, nos formatos de LinkedIn, Instagram, stories e WhatsApp.", "os mesmos dados do mapa"],
  "btn-conjuntura": ["Conjuntura", "Juros, inflação, câmbio, atividade, crédito e emprego, mês a mês, com gráficos simples.", "Banco Central (SGS), IBGE e Ministério do Trabalho"],
  "btn-regional": ["Regional", "Em que cada lugar se especializa (quociente locacional do emprego), como o emprego mudou de 2015 a 2025 e a desigualdade entre municípios.", "RAIS (Ministério do Trabalho) e IBGE"],
  "btn-trabalho": ["Trabalho", "Salários por sexo e cor/raça, setores, escolaridade e informalidade.", "RAIS 2025 e PNAD Contínua (IBGE)"],
  "btn-demografia": ["População", "Pirâmide etária, crescimento entre os censos, migração entre estados e benefícios do INSS.", "Censos do IBGE e Ministério da Previdência"],
  "btn-receitas": ["Receitas", "De onde vem o dinheiro de cada prefeitura: IPTU e ISS, cota do ICMS, FPM e outras transferências.", "Tesouro Nacional (Siconfi)"],
  "btn-gasto": ["Gasto", "Quanto cada prefeitura gasta em educação e saúde por habitante e por aluno, ao lado das cidades do mesmo porte.", "Tesouro Nacional (Siconfi) e Inep"],
  "btn-agro": ["Agro", "Valor da produção do campo, crédito rural (Pronaf, Pronamp), seguro rural e preços das commodities.", "IBGE (PAM, PPM), Banco Central (SICOR) e CEPEA"],
  "btn-comex": ["Comércio", "Exportações e importações por município: países parceiros, produtos e rotas até os portos.", "ComexStat (Ministério do Desenvolvimento, Indústria e Comércio)"],
  "btn-energia": ["Energia", "Geração distribuída (painéis solares), tarifas e usinas.", "ANEEL e EPE"],
  "btn-moradia": ["Moradia", "Déficit habitacional, preço dos imóveis e casa própria × aluguel.", "Fundação João Pinheiro, FipeZAP e Censo 2022"],
  "btn-relatorio": ["Relatório", "Gera um relatório em PDF, no padrão ABNT, de um município ou estado, com números, gráficos e fontes.", "os mesmos dados do mapa"],
  "btn-historias": ["Histórias", "Roteiros guiados: a câmera viaja pelo mapa, troca a lente e abre os painéis enquanto um texto curto conta o que os dados mostram.", "os dados do próprio mapa, calculados na hora"],
  "btn-share": ["Compartilhar", "Copia o link exato desta visão (lente, lugar e painel aberto) ou baixa uma imagem do mapa.", null],
};
const PULAR = new Set(["btn-tour", "btn-help", "btn-pedia"]);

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

export function montarPassos(app) {
  const P = [];
  P.push({
    id: "boas-vindas",
    titulo: "Bem-vindo ao brasilciv",
    texto: (app) => `<p>O Brasil real desenhado como o mapa de um jogo de estratégia. Cada cor, cidade e número vem de dados públicos
      (IBGE, Banco Central, INPE, ministérios…), organizados para você <b>explorar e comparar</b> os
      ${num(app.w?.raw?.counties?.length) === "–" ? "" : `<b>${num(app.w.raw.counties.length)}</b> `}municípios.</p>
      <p>Este tour leva cerca de dois minutos. Use <b>Próximo</b>, as setas do teclado ou <b>Pular</b> a qualquer momento.</p>`,
  });
  P.push({
    id: "hex",
    titulo: "O mapa de hexágonos",
    alvo: (app) => {
      const cell = app.__tourCell;
      const g = app.w?.grid;
      if (cell == null || !g) return null;
      const cv = document.getElementById("map").getBoundingClientRect();
      const [sx, sy] = app.cam.toScreen(g.cx(cell), g.cy(cell));
      const r = Math.max(18, g.R * app.cam.scale * 1.15);
      return { rect: { left: cv.left + sx - r, top: cv.top + sy - r, width: 2 * r, height: 2 * r }, redondo: true };
    },
    espera: 900,
    antes: (app) => {
      const cell = hexAlvo(app);
      app.__tourCell = cell;
      const g = app.w?.grid;
      if (cell == null || !g) return;
      app.setHighlight({ cells: new Set([cell]), color: "#ffe08a", _tour: true });
      app.flyTo(g.cx(cell), g.cy(cell), Math.max(app.cam.scale, 26 / g.R), 650);
    },
    depois: (app) => {
      if (app.state.highlight?._tour) app.setHighlight(null);
      app.home();
    },
    texto: (app) => {
      const { n, area } = hexInfo(app);
      return `<p>O país é dividido em <b>${num(n)}</b> hexágonos iguais, os <b>hexes</b>. Cada hex cobre cerca de
        <b>${num(area)} km²</b> (o destacado fica em Brasília).</p>
        <p>Os dados chegam por <b>município</b>; cada município é espalhado pelos hexes que ele ocupa, na proporção da área.
        Arraste para mover, use a roda ou o gesto de pinça para dar zoom e clique num lugar para ver os detalhes.</p>`;
    },
  });
  P.push({
    id: "rendimentos",
    titulo: "A barra de rendimentos",
    alvo: "#yields",
    texto: `<p>Como num jogo, o país tem “rendimentos”: <b>população</b>, empregos formais na <b>comida</b> (agro), na
      <b>produção</b> (indústria), na <b>ciência</b> e na <b>cultura</b>, o <b>ouro</b> (PIB) e o desemprego.</p>
      <p>Passe o mouse para ver a fonte de cada número e clique para abrir o relatório nacional.</p>`,
  });
  P.push({
    id: "busca",
    titulo: "Busca",
    alvo: "#topbar .search",
    texto: `<p>Digite o nome de uma cidade, município ou estado para voar até ele. Atalho: tecla <kbd>/</kbd>.</p>`,
  });
  P.push({
    id: "lentes",
    titulo: "Lentes",
    alvo: "#lens-dock",
    texto: `<p>Uma <b>lente</b> pinta o mapa com um indicador: PIB per capita, IDHM, desmatamento, Bolsa Família…
      Os botões rápidos ficam aqui; <b>Lentes</b> abre a lista completa, por tema.</p>
      <p>Sem lente, você vê o terreno (relevo, florestas, campos).</p>`,
  });
  P.push({
    id: "legenda",
    titulo: "Como ler a legenda",
    alvo: "#legend",
    espera: 250,
    antes: (app) => app.setLens("income"),
    texto: `<p>Com uma lente ligada aparece a <b>legenda</b>: a escala de cores, do menor ao maior valor, e a unidade.
      Aqui, PIB per capita: cores mais intensas = mais PIB por habitante.</p>
      <p><b>De onde vem o número?</b> A legenda diz a fonte (por exemplo, IBGE, PIB dos Municípios 2023). O valor do hex
      é o do município em que ele está; clique num lugar para ver o número exato.</p>`,
  });
  P.push({
    id: "camadas",
    titulo: "Camadas do mapa",
    alvo: () => document.querySelector("#lens-dock .map-layers-btn") || document.getElementById("btn-res"),
    antes: (app) => app.setLens(null),
    texto: `<p>O menu <b>Mapa</b> liga e desliga camadas desenhadas por cima: rodovias, ferrovias, portos e aeroportos,
      energia, terras indígenas e unidades de conservação, rotas de exportação, usinas planejadas e os <b>recursos</b>
      (ícones de usinas, minas e produtos).</p>`,
  });

  // Botões do topo, na ordem em que aparecem.
  const host = document.querySelector("#topbar .tb-buttons");
  const botoes = host ? [...host.querySelectorAll("button[id]")] : [];
  for (const b of botoes) {
    if (PULAR.has(b.id) || b.hidden || b.offsetParent === null) continue;
    const def = PAINEIS[b.id];
    const nome = def?.[0] || b.querySelector(".lbl")?.textContent?.trim() || b.getAttribute("aria-label") || b.id;
    const desc = def?.[1] || b.title || "";
    const fonte = def ? def[2] : null;
    P.push({
      id: b.id,
      titulo: nome,
      alvo: `#${b.id}`,
      grupo: "painel",
      texto: `<p>${esc(desc)}</p>${fonte ? `<p class="tt-fonte"><b>Dados:</b> ${esc(fonte)}.</p>` : ""}${b.id === "btn-share" ? "" : `<p class="tt-fino">${SO_DESCRITIVO}</p>`}`,
    });
  }

  P.push({
    id: "calculo",
    titulo: "Dado oficial × cálculo do projeto",
    texto: `<p><b>Dado oficial</b> é o número como a fonte publicou: a população de um município, o PIB, o valor exportado.</p>
      <p><b>Cálculo do projeto</b> são contas simples feitas aqui com esses dados: dividir por habitante, calcular uma parcela,
      uma mediana, um ranking, e espalhar o município pelos hexes. Os painéis marcam o que é cada coisa, e cada cálculo
      tem a metodologia escrita no repositório.</p>`,
  });
  P.push({
    id: "fontes",
    titulo: "Catálogo de fontes",
    alvo: "#btn-pedia",
    texto: `<p>O <b>Almanaque</b> explica o que cada número significa e de onde vem. O
      <a href="catalogo.html" target="_blank" rel="noopener">catálogo de fontes</a> lista todas as bases usadas, com o link
      oficial e a edição.</p>`,
  });
  P.push({
    id: "fim",
    titulo: "Pronto para explorar",
    alvo: "#btn-tour",
    texto: `<p>Para rever este tour, use o botão <b>Tour</b>. Quer um ponto de partida? Abra as <b>Histórias</b>: roteiros
      curtos que mostram o mapa em ação.</p>`,
  });
  return P;
}
