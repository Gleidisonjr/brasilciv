// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";

const ROWS = [
  ["Mover", [
    [["Arrastar", "←↑→↓", "WASD"], "Mover o mapa"],
    [["Rolar", "+", "–"], "Aproximar e afastar"],
    [["Clique duplo"], "Aproximar num ponto"],
    [["Dois dedos"], "Pinça para zoom, arrastar para mover (toque)"],
    [["Minimapa"], "Clique ou arraste para ir"],
  ]],
  ["Explorar", [
    [["Clique na cidade"], "Abre a tela da cidade"],
    [["Clique na terra"], "Abre aquele estado"],
    [["/", `${MOD} K`], "Buscar cidades e estados"],
    [["L", "Shift L"], "Próxima / anterior lente"],
    [["Legenda"], "Passe o mouse ou arraste na escala para ver só aquela faixa"],
    [["R"], "Mostrar ou ocultar recursos"],
  ]],
  ["Painéis", [
    [["?"], "Esta ajuda"],
    [["Esc"], "Fecha ajuda, busca, Almanaque e depois o painel"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="Fechar ajuda">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>Controles</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">Todo número vem de dados públicos: abra o <b>Almanaque</b> para ver as fontes.
      O link na barra de endereço sempre reabre exatamente esta visão.
      Baseado no <a href="https://karpathy.ai/usaciv/" target="_blank" rel="noopener">usaciv</a> de Andrej Karpathy (MIT).</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // the only focusable control is the close button
    card.querySelector("[data-close]").focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
