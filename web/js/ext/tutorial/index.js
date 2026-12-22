// Tutorial de primeiro acesso + Histórias guiadas.
//  - Tour: na primeira visita (lembrada em localStorage) um passo a passo no estilo dos tutoriais de jogo destaca
//    cada parte da tela e explica o que ela faz. Botão "Tour" no topo para rever. Link: #tour=<n>.
//  - Histórias: roteiros declarados em historias.js (câmera, lente, camadas, painel e texto com números calculados
//    dos dados carregados). Botão "Histórias" no topo. Link: #historia=<id>&passo=<n>.
// Guia para escrever histórias: docs/TUTORIAL.md. Só usa a API pública do app (window.__app) e o DOM.
import { createTour } from "./tour.js";
import { montarPassos } from "./passos.js";
import { createPlayer } from "./player.js";
import { HISTORIAS } from "./historias.js";

const CSS_HREF = new URL("../../../css/tutorial.css", import.meta.url).href;
const CHAVE = "brasilciv.tour.v1";

function injectCss() {
  if (document.getElementById("tutorial-css")) return;
  const l = document.createElement("link");
  l.id = "tutorial-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}
const lido = () => { try { return localStorage.getItem(CHAVE); } catch { return "indisponivel"; } };
const gravar = (v) => { try { localStorage.setItem(CHAVE, v); } catch { /* modo privado: tudo bem */ } };

export function install(app) {
  injectCss();

  // Os botões do tour são descobertos no DOM: espera todas as extensões instalarem.
  let pronto;
  const extensoesProntas = new Promise((r) => (pronto = r));
  if (Array.isArray(app.extensions)) pronto();
  else app.on("extensions", () => pronto());

  const tour = createTour(app, {
    montar: montarPassos,
    onFim: () => { gravar("visto"); app.hash.update(); },
  });
  const player = createPlayer(app, HISTORIAS);

  // Os dois botões ficam no começo da barra (antes dos painéis), para quem chega pela primeira vez.
  const bHist = app.ui.addTopButton({
    id: "btn-historias", icon: "📜", label: "Histórias",
    title: "Histórias guiadas: roteiros curtos pelo mapa, com os dados explicados passo a passo",
    onClick: () => player.abrirMenu(),
  });
  const bTour = app.ui.addTopButton({
    id: "btn-tour", icon: "🧭", label: "Tour",
    title: "Tour: rever o tutorial de primeiro acesso",
    onClick: () => abrirTour(0),
  });
  const host = document.querySelector("#topbar .tb-buttons");
  if (host && bHist && bTour) { host.prepend(bHist); host.prepend(bTour); }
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

  // --- primeira visita -------------------------------------------------------------------------------------------
  // Não abre sozinho quando: já viu (ou o navegador não guarda), o link já leva a algum lugar (hash), ou o navegador
  // é automatizado (testes de outros módulos não devem ser cobertos pelo tour; use #tour=1 para forçar).
  const temHash = location.hash.replace(/^#/, "").length > 0;
  if (!lido() && !temHash && !navigator.webdriver) {
    extensoesProntas.then(() => setTimeout(() => { if (!tour.ativo && !player.ativa && !lido()) abrirTour(0); }, 600));
  }

  app.tutorial = {
    tour: { abrir: abrirTour, fechar: () => tour.fechar(), ir: (i) => tour.ir(i), get ativo() { return tour.ativo; }, get passo() { return tour.passo; }, get passos() { return tour.passos; } },
    historias: player,
    resetar: () => { try { localStorage.removeItem(CHAVE); } catch { /* nada */ } },
  };
}
