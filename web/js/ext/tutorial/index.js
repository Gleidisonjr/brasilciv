// Tour rápido, dicas de primeira vez e Histórias guiadas.
//  - Tour: seis passos que destacam as partes da tela. Abre pelo cartão de boas-vindas (app/abertura.js), pelo menu
//    Explorar ou pelo link #tour=<n>; nunca sozinho.
//  - Dicas: uma frase na primeira vez que cada painel abre (app.dicas, evento "dica").
//  - Histórias: roteiros declarados em historias.js (câmera, lente, camadas, painel e texto com números calculados
//    dos dados carregados). Botão "Histórias" no topo. Link: #historia=<id>&passo=<n>.
// Guia para escrever histórias: docs/TUTORIAL.md. Só usa a API pública do app (window.__app) e o DOM.
import { createTour } from "./tour.js";
import { montarPassos } from "./passos.js";
import { createPlayer } from "./player.js";
import { HISTORIAS } from "./historias.js";
import { createDicas } from "./dicas.js";

const CSS_HREF = new URL("../../../css/tutorial.css", import.meta.url).href;

function injectCss() {
  if (document.getElementById("tutorial-css")) return;
  const l = document.createElement("link");
  l.id = "tutorial-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

export function install(app) {
  injectCss();

  // Os botões do tour são descobertos no DOM: espera todas as extensões instalarem.
  let pronto;
  const extensoesProntas = new Promise((r) => (pronto = r));
  if (Array.isArray(app.extensions)) pronto();
  else app.on("extensions", () => pronto());

  const tour = createTour(app, {
    montar: montarPassos,
    onFim: () => app.hash.update(),
  });
  const player = createPlayer(app, HISTORIAS);
  app.dicas = createDicas(app, { ocupado: () => tour.ativo || !!player.ativa || !!app.hash.value("historia") });

  const bHist = app.ui.addTopButton({
    id: "btn-historias", icon: "📜", label: "Histórias",
    title: "Histórias guiadas: roteiros curtos pelo mapa, com os dados explicados passo a passo",
    onClick: () => player.abrirMenu(),
  });
  app.ui.addTopButton({ id: "btn-tour", icon: "🧭", label: "Tour", title: "Tour: os seis passos para usar o mapa", onClick: () => abrirTour(0) });
  bHist?.setAttribute("aria-haspopup", "dialog");
  bHist?.setAttribute("aria-expanded", "false");

  async function abrirTour(passo = 0) {
    if (player.ativa) player.sair();
    player.fecharMenu();
    await extensoesProntas;
    await tour.abrir(passo);
    app.hash.update();
  }

  // Esc: menu de histórias, depois a história (o tour trata a própria tecla).
  app.on("escape", () => {
    if (player.menuAberto) { player.fecharMenu(); return true; }
    if (player.ativa) { player.sair(); return true; }
    return false;
  });

  // --- links ------------------------------------------------------------------------------------------------------
  app.hash.register("historia", {
    get: () => player.ativa,
    set: (v) => {
      if (!v) { if (player.ativa) player.sair(); return; }
      const n = parseInt(app.hash.value("passo") || "1", 10);
      if (player.ativa === v) { player.ir((n || 1) - 1); return; }
      player.iniciar(v, (n || 1) - 1);
    },
  });
  app.hash.register("passo", {
    get: () => (!player.ativa ? null : player.passo >= 0 ? String(player.passo + 1) : app.hash.value("passo")),
    set: (v) => {
      if (!player.ativa || !v) return;
      const n = parseInt(v, 10);
      if (n >= 1 && n - 1 !== player.passo) player.ir(n - 1);
    },
  });
  app.hash.register("tour", {
    get: () => (tour.ativo ? String(tour.passo + 1) : null),
    set: (v) => {
      if (v == null) { if (tour.ativo) tour.fechar(); return; }
      const n = parseInt(v, 10);
      if (tour.ativo) tour.ir((n || 1) - 1);
      else abrirTour((n || 1) - 1);
    },
  });

  app.tutorial = {
    tour: { abrir: abrirTour, fechar: () => tour.fechar(), ir: (i) => tour.ir(i), get ativo() { return tour.ativo; }, get passo() { return tour.passo; }, get passos() { return tour.passos; } },
    historias: player,
    resetar: () => { app.dicas.esquecer(); app.abertura?.esquecer(); }, // volta ao estado de primeira visita
  };
}
