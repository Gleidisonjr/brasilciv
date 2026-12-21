// Peças de interface do painel "Dados": busca de municípios com lista suspensa e utilitários.
import { esc } from "./model.js";
import { popShort } from "../../format.js";

let seq = 0;

/**
 * Campo de busca de municípios. host: elemento vazio; onPick(muni). Devolve {input, focus()}.
 */
export function muniPicker(host, model, onPick, { placeholder = "Buscar município", disabled = false } = {}) {
  const id = `dd-sr-${++seq}`;
  host.innerHTML = `<div class="dd-search">
      <input type="search" class="dd-input" placeholder="${esc(placeholder)}" autocomplete="off" spellcheck="false"
        role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}" aria-label="${esc(placeholder)}" ${disabled ? "disabled" : ""}>
      <div class="dd-results" id="${id}" role="listbox" hidden></div>
    </div>`;
  const input = host.querySelector("input");
  const box = host.querySelector(".dd-results");
  let res = [], sel = -1;
  const render = () => {
    if (!res.length) {
      box.innerHTML = input.value.trim() ? `<div class="dd-empty">Nenhum município com “${esc(input.value.trim())}”</div>` : "";
      box.hidden = !input.value.trim();
    } else {
      box.innerHTML = res.map((m, i) => `<div class="dd-opt ${i === sel ? "sel" : ""}" role="option" aria-selected="${i === sel}" data-i="${i}">
        <b>${esc(m.name)}</b><span class="muted"> · ${esc(m.uf)}</span><span class="dd-pop">${m.pop ? popShort(m.pop) : ""}</span></div>`).join("");
      box.hidden = false;
    }
    input.setAttribute("aria-expanded", String(!box.hidden));
  };
  const choose = (i) => {
    const m = res[i];
    if (!m) return;
    input.value = "";
    res = [];
    render();
    onPick(m);
  };
  input.addEventListener("input", () => { res = model.search(input.value); sel = res.length ? 0 : -1; render(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!res.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + res.length) % res.length;
      render();
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (res.length) choose(Math.max(0, sel));
    } else if (e.key === "Escape") {
      e.stopPropagation();
      if (input.value) { e.preventDefault(); input.value = ""; res = []; render(); }
    }
  });
  input.addEventListener("blur", () => setTimeout(() => { box.hidden = true; input.setAttribute("aria-expanded", "false"); }, 150));
  box.addEventListener("pointerdown", (e) => e.preventDefault());
  box.addEventListener("click", (e) => {
    const o = e.target.closest(".dd-opt");
    if (o) choose(+o.dataset.i);
  });
  return { input, focus: () => input.focus() };
}

// Cores dos municípios na comparação (as das civilizações do mapa).
export const COMPARE_COLORS = ["#e2b23a", "#3b7dd8", "#d8483f", "#3aa865"];

/** Barra de posição (0..1) no estilo das barras do relatório nacional. */
export const track = (t, cls = "") =>
  `<span class="yr-track dd-track"><i class="${cls}" style="width:${Math.max(2, Math.min(100, t * 100)).toFixed(1)}%"></i></span>`;
