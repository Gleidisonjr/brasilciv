// Busca do topo: municípios, estados, regiões metropolitanas e lentes. Começo do nome primeiro, depois começo de
// palavra, depois qualquer trecho; empates pela população.
import { esc, compact } from "../format.js";
import { ico } from "../ui/icones.js";
import { nomeLente, primeiraFrase } from "../ui/lenteInfo.js";

const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();
const MAX = 8;
const ORDEM = { municipio: 0, state: 0, city: 1, ext: 2, lente: 3 }; // desempate entre tipos com o mesmo acerto
const ICONE = { state: "mapa", municipio: "municipio", city: "paineis", lente: "lentes" };

/**
 * opts: {municipios: [{name, i, uf}], cities, states: [{name, abbr, population?}], lentes,
 *        onPick({kind: "municipio" | "state" | "city" | "lente", index?, city?, id?})}
 */
export function initSearch(opts) {
  const input = document.getElementById("search-input");
  const box = document.getElementById("search-results");
  if (!input || !box) return { focus() {}, close() {}, get isOpen() { return false; } };
  const narrow = matchMedia("(max-width: 1240px)"); // caixa estreita: só "Buscar"
  const setPlaceholder = () => (input.placeholder = innerWidth <= 700 ? "Buscar lugar ou lente" : narrow.matches ? "Buscar" : "Buscar município, estado ou lente");
  setPlaceholder();
  narrow.addEventListener?.("change", setPlaceholder);
  addEventListener("resize", setPlaceholder);

  const entries = [];
  const porMuni = new Map(); // "nome|uf" → entrada, para completar a população e não repetir o que os painéis mandam
  for (const m of opts.municipios || []) {
    const e = { kind: "municipio", index: m.i, name: m.name, n: norm(m.name), full: norm(`${m.name} ${m.uf?.abbr || ""} ${m.uf?.name || ""}`), pop: 0,
      sub: `Município, ${m.uf?.abbr || ""}`, label: m.name };
    entries.push(e);
    porMuni.set(`${e.n}|${norm(m.uf?.abbr)}`, e);
  }
  for (const l of opts.lentes || []) entries.push({ kind: "lente", id: l.id, name: l.name, n: norm(nomeLente(l)), full: norm(l.name), pop: 0, sub: `Lente: ${primeiraFrase(l.description)}`, label: nomeLente(l) });
  for (const c of opts.cities || []) {
    const m = porMuni.get(`${norm(c.name)}|${norm(c.states?.[0])}`);
    if (m) m.peso = c.population || 0; // a população da cidade ordena os municípios de mesmo começo de nome
    if (m && c.metro === false) continue; // cidade de um município só: já está na lista como município
    entries.push({ kind: "city", city: c, name: c.name, n: norm(c.name), full: norm(c.full), pop: c.population || 0,
      sub: c.full || "Região metropolitana", label: c.name });
  }
  (opts.states || []).forEach((s, index) => {
    if (!s) return;
    entries.push({ kind: "state", index, name: s.name, n: norm(s.name), full: norm(s.abbr), abbr: (s.abbr || "").toLowerCase(),
      pop: s.population || 0, sub: `Estado, ${s.abbr}`, label: s.name });
  });

  let results = [];
  let sel = -1;

  function score(e, q) {
    if (e.abbr && e.abbr === q) return 0;
    if (e.n.startsWith(q)) return e.n === q ? 0 : 1;
    if ((" " + e.n).includes(" " + q)) return 2;
    if ((" " + e.full).includes(" " + q)) return 3;
    if (e.n.includes(q)) return 4;
    if (e.full.includes(q)) return 5;
    return -1;
  }

  function query(q) {
    q = norm(q);
    if (!q) return [];
    const out = [];
    for (const e of entries) {
      const s = score(e, q);
      if (s >= 0) out.push([s, e]);
    }
    out.sort((a, b) => a[0] - b[0] || (ORDEM[a[1].kind] ?? 2) - (ORDEM[b[1].kind] ?? 2) || (b[1].pop || b[1].peso || 0) - (a[1].pop || a[1].peso || 0));
    return out.slice(0, MAX).map((x) => x[1]);
  }

  function position() {
    const r = input.getBoundingClientRect();
    const width = Math.min(Math.max(r.width, 320), window.innerWidth - 16);
    box.style.top = r.bottom + 6 + "px";
    box.style.left = Math.max(8, Math.min(window.innerWidth - width - 8, r.left)) + "px";
    box.style.width = width + "px";
  }

  function render() {
    if (!results.length) {
      box.innerHTML = input.value.trim() ? `<div class="sr-empty">Nada com “${esc(input.value.trim())}”. Confira a grafia ou digite só o começo do nome.</div>` : "";
      box.hidden = !input.value.trim();
      input.setAttribute("aria-expanded", String(!box.hidden));
      input.removeAttribute("aria-activedescendant");
      if (!box.hidden) position();
      return;
    }
    box.innerHTML = results
      .map((e, i) => `<div class="sr-item ${i === sel ? "sel" : ""}" role="option" id="sr-${i}" aria-selected="${i === sel}" data-i="${i}">
        <span class="sr-ic">${ico(ICONE[e.kind] || "municipio", 18)}</span>
        <span class="sr-main"><b>${esc(e.label)}</b><span class="sr-sub">${esc(e.sub)}</span></span>
        <span class="sr-pop">${e.pop ? `${compact(e.pop)} hab.` : ""}</span></div>`)
      .join("");
    box.hidden = false;
    input.setAttribute("aria-expanded", "true");
    if (sel >= 0) input.setAttribute("aria-activedescendant", `sr-${sel}`);
    else input.removeAttribute("aria-activedescendant");
    position();
  }

  function choose(i) {
    const e = results[i];
    if (!e) return;
    close();
    input.value = "";
    input.blur();
    if (e.kind === "ext") e.onPick?.();
    else opts.onPick({ kind: e.kind, city: e.city, index: e.index, id: e.id });
  }

  function close() {
    box.hidden = true;
    results = [];
    sel = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
  }

  input.addEventListener("input", () => {
    results = query(input.value);
    sel = results.length ? 0 : -1;
    render();
  });
  input.addEventListener("focus", () => {
    if (input.value.trim()) {
      results = query(input.value);
      sel = results.length ? 0 : -1;
      render();
    }
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault();
      if (!results.length) return;
      sel = (sel + (e.key === "ArrowDown" ? 1 : -1) + results.length) % results.length;
      render();
      box.querySelector(".sel")?.scrollIntoView({ block: "nearest" });
    } else if (e.key === "Enter") {
      e.preventDefault();
      if (results.length) choose(Math.max(0, sel));
    } else if (e.key === "Escape") {
      e.preventDefault();
      e.stopPropagation();
      if (!box.hidden && input.value) { input.value = ""; close(); }
      else { close(); input.blur(); }
    }
  });
  input.addEventListener("blur", () => setTimeout(() => {
    if (document.activeElement !== input) close();
  }, 150));
  box.addEventListener("pointerdown", (e) => e.preventDefault()); // keep focus in the input
  box.addEventListener("click", (e) => {
    const it = e.target.closest(".sr-item");
    if (it) choose(+it.dataset.i);
  });
  box.addEventListener("pointermove", (e) => {
    const it = e.target.closest(".sr-item");
    if (it && +it.dataset.i !== sel) {
      sel = +it.dataset.i;
      box.querySelectorAll(".sr-item").forEach((x, i) => {
        x.classList.toggle("sel", i === sel);
        x.setAttribute("aria-selected", String(i === sel));
      });
    }
  });
  window.addEventListener("resize", () => !box.hidden && position());

  return {
    focus() {
      input.focus();
      input.select();
    },
    close() {
      close();
      input.blur();
    },
    query,
    // Extensões acrescentam resultados: [{name, sub, pop, icon?, onPick()}] (ex.: os municípios do painel Dados).
    addEntries(list) {
      for (const x of list || []) {
        if (!x || !x.name) continue;
        const uf = norm(x.full).split(" ")[0] || norm(String(x.sub || "").split(/[·,]/).pop());
        const ja = porMuni.get(`${norm(x.name)}|${uf}`);
        if (ja) { ja.pop = x.pop || ja.pop; continue; } // município que a busca já conhece: só completa a população
        entries.push({ kind: "ext", name: x.name, n: norm(x.name), full: norm(x.full || x.sub || ""), pop: x.pop || 0,
          sub: x.sub || "", label: x.label || x.name, icon: x.icon, onPick: x.onPick });
      }
      if (document.activeElement === input && input.value.trim()) {
        results = query(input.value);
        sel = results.length ? 0 : -1;
        render();
      }
    },
    get isOpen() { return document.activeElement === input || !box.hidden; },
  };
}
