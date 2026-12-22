// Município atual: um só estado para o app inteiro. Escolher um município em qualquer lugar (busca, hex do mapa,
// tabela, ranking, ponto de um gráfico) vale para todos os painéis, destaca o município no mapa e aparece no chip
// "Cuiabá – MT ✕". Carregado antes dos outros módulos.
//
//   app.municipio.get() → código IBGE (texto) | null        app.municipio.info() → {geoid, nome, uf} | null
//   app.municipio.set(geoid | null, {origem, voar})          evento: app.on("municipio", ({geoid, nome, uf, origem} | null) => …)
//   app.municipio.seletor(el)   campo de busca com o município atual (o cabeçalho dos painéis usa este)
//   app.municipio.buscar(texto, max), .modelo() (tabela completa, sob demanda), .hexes(geoid), .noHex(cell), .voar(geoid)
//   app.municipio.abrirPagina(geoid?, secao?)                a página do município (pagina.js)
//
// Link: #municipio=<geoid> abre a página do município; #municipio=<geoid>.mapa só deixa o município escolhido.
import { icon } from "../../ui/icon.js";
import { esc, semAcento } from "../kit/fmt.js";
import { injetarCss } from "../kit/painel.js";
import { createModel } from "../dados/model.js";
import { showCellTooltip, hideTooltip } from "../../ui/tooltip.js";
import { popShort } from "../../format.js";
import { instalarPagina } from "./pagina.js";

const COR = "#ffe08a";

export function install(app) {
  injetarCss();
  const { county = [], counties = [], states = [], owner = [] } = app.w.raw;
  const ufDoCodigo = new Map(states.map((s) => [String(s.fips), s.abbr]));
  const lista = counties.map((c) => ({ geoid: String(c.geoid), nome: c.name, uf: ufDoCodigo.get(String(c.geoid).slice(0, 2)) || "", n: semAcento(c.name), pop: 0 }));
  const porCodigo = new Map(lista.map((m) => [m.geoid, m]));
  let atual = null, realce = null, modelo = null, carga = null, origemDaEscolha = "";

  // --- tabela completa (counties.json) -------------------------------------------------------------------------------
  function carregarModelo() {
    carga ||= app.loadCounties().then((f) => {
      if (!Array.isArray(f?.rows)) throw new Error("A tabela dos municípios (counties.json) não carregou.");
      modelo = createModel(f, app.w);
      for (const m of modelo.munis) {
        let e = porCodigo.get(m.geoid);
        if (!e) { e = { geoid: m.geoid, nome: m.name, uf: m.uf, n: semAcento(m.name) }; lista.push(e); porCodigo.set(m.geoid, e); }
        e.uf = m.uf; e.pop = m.pop; e.cell = m.cell;
      }
      return modelo;
    }).catch((e) => { carga = null; throw e; });
    return carga;
  }

  // --- hexes ------------------------------------------------------------------------------------------------------------
  let indice = null;
  function hexes(geoid) {
    if (!indice) {
      indice = new Map();
      for (let i = 0; i < county.length; i++) {
        const g = county[i] >= 0 ? String(counties[county[i]]?.geoid) : null;
        if (!g) continue;
        if (!indice.has(g)) indice.set(g, []);
        indice.get(g).push(i);
      }
    }
    const h = indice.get(String(geoid));
    if (h?.length) return h;
    const c = porCodigo.get(String(geoid))?.cell; // pequeno demais para ocupar um hex: vale o hex da sede
    return c != null ? [c] : [];
  }
  function noHex(cell) {
    if (cell == null || cell < 0 || !(owner[cell] >= 0)) return null;
    if (county[cell] >= 0) return String(counties[county[cell]]?.geoid);
    return modelo?.atCell(cell)[0]?.geoid || null;
  }
  function voar(geoid, folga = 9) {
    const cs = hexes(geoid);
    if (!cs.length) return;
    const g = app.w.grid;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const i of cs) { const x = g.cx(i), y = g.cy(i); x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    const f = Math.max(g.R * folga, (x1 - x0 + y1 - y0) * 0.35);
    app.fitBounds(x0 - f, y0 - f, x1 + f, y1 + f, { maxScale: 40 / g.R, ms: 650 });
  }

  // O destaque do município é o fundo: quando outro módulo solta o seu destaque (setHighlight(null)), ele volta.
  const destacar = app.setHighlight;
  app.setHighlight = (h) => destacar(h || realce);
  function realcar() {
    const antes = realce;
    const cs = atual ? hexes(atual.geoid) : [];
    realce = cs.length ? { cells: new Set(cs), dimOthers: false, color: COR } : null;
    if (!app.state.highlight || app.state.highlight === antes) destacar(realce);
    if (atual && !cs.length && !modelo) carregarModelo().then(() => atual && realcar(), () => {});
  }

  // --- estado -----------------------------------------------------------------------------------------------------------
  function set(geoid, { origem = "", voar: ir = false } = {}) {
    const g = geoid == null || geoid === "" ? null : String(geoid);
    const novo = g ? porCodigo.get(g) || null : null;
    if (g && !novo) { // ainda não conhecido: só a tabela completa resolve
      if (!modelo) carregarModelo().then(() => porCodigo.has(g) && set(g, { origem, voar: ir }), () => {});
      return false;
    }
    const mudou = novo !== atual;
    if (origem !== "pagina") origemDaEscolha = origem;
    atual = novo;
    if (mudou) {
      realcar();
      app.emit("municipio", novo ? { ...info(), origem } : null);
      chip();
      app.hash.update();
    }
    if (novo && ir) voar(novo.geoid);
    return true;
  }
  const info = () => (atual ? { geoid: atual.geoid, nome: atual.nome, uf: atual.uf } : null);

  // --- busca --------------------------------------------------------------------------------------------------------------
  const cidades = new Map((app.data.cities || []).map((c) => [String(noHex(c.cell) ?? ""), c.population || 0]));
  function buscar(texto, max = 8) {
    const q = semAcento(texto).trim().replace(/\s+/g, " ");
    if (!q) return [];
    const m2 = /^(.*?)[\s,–-]+([a-z]{2})$/.exec(q), nome = m2 && ufSiglas.has(m2[2].toUpperCase()) ? m2[1] : null, uf = nome ? m2[2].toUpperCase() : null;
    const out = [];
    for (const m of lista) {
      const s = m.n === q ? 0 : m.n.startsWith(q) ? 1 : ` ${m.n}`.includes(` ${q}`) ? 2 : uf && m.uf === uf && m.n.startsWith(nome) ? 1 : m.n.includes(q) ? 3 : m.geoid.startsWith(q) ? 3 : -1;
      if (s >= 0) out.push([s, m]);
    }
    const peso = (m) => m.pop || cidades.get(m.geoid) || hexes(m.geoid).length;
    return out.sort((a, b) => a[0] - b[0] || peso(b[1]) - peso(a[1])).slice(0, max).map((x) => x[1]);
  }
  const ufSiglas = new Set(states.map((s) => s.abbr));

  let seq = 0;
  /** Campo de busca com lista. aoEscolher(geoid). Devolve {input, focar()}. */
  function campo(host, aoEscolher, { texto = "Buscar município", limpar = true } = {}) {
    const id = `k-busca-${++seq}`;
    host.innerHTML = `<div class="k-busca"><span class="k-busca-ic" aria-hidden="true">${icon("search", "", { size: 15 })}</span>
      <input type="search" placeholder="${esc(texto)}" aria-label="${esc(texto)}" autocomplete="off" spellcheck="false" enterkeyhint="search" role="combobox" aria-autocomplete="list" aria-expanded="false" aria-controls="${id}">
      <div class="k-busca-l" id="${id}" role="listbox" aria-label="Municípios encontrados" hidden></div></div>`;
    const input = host.querySelector("input"), cx = host.querySelector(".k-busca-l");
    let res = [], sel = 0;
    const pinta = () => {
      const q = input.value.trim();
      cx.hidden = !q;
      input.setAttribute("aria-expanded", String(!cx.hidden));
      cx.innerHTML = res.length ? res.map((m, i) => `<div role="option" id="${id}-${i}" class="${i === sel ? "sel" : ""}" aria-selected="${i === sel}" data-i="${i}"><b>${esc(m.nome)}</b> <span>${esc(m.uf)}</span>${m.pop ? `<small>${popShort(m.pop)}</small>` : ""}</div>`).join("")
        : q ? `<p>Nenhum município com “${esc(q)}”.</p>` : "";
      if (res.length) input.setAttribute("aria-activedescendant", `${id}-${sel}`); else input.removeAttribute("aria-activedescendant");
    };
    const procura = () => { res = buscar(input.value); sel = 0; pinta(); };
    const escolhe = (i) => { const m = res[i]; if (!m) return; if (limpar) input.value = ""; res = []; pinta(); input.blur(); aoEscolher(m.geoid); };
    input.addEventListener("focus", () => { if (!modelo) carregarModelo().then(() => input.value && document.activeElement === input && procura(), () => {}); });
    input.addEventListener("input", procura);
    input.addEventListener("keydown", (e) => {
      const d = { ArrowDown: 1, ArrowUp: -1 }[e.key];
      if (d && res.length) { e.preventDefault(); sel = (sel + d + res.length) % res.length; pinta(); }
      else if (e.key === "Enter") { e.preventDefault(); escolhe(sel); }
      else if (e.key === "Escape" && input.value) { e.preventDefault(); e.stopPropagation(); input.value = ""; res = []; pinta(); }
    });
    input.addEventListener("blur", () => setTimeout(() => { cx.hidden = true; input.setAttribute("aria-expanded", "false"); }, 160));
    cx.addEventListener("pointerdown", (e) => e.preventDefault());
    cx.addEventListener("click", (e) => { const o = e.target.closest("[data-i]"); if (o) escolhe(+o.dataset.i); });
    return { input, focar: () => input.focus() };
  }

  const nomeUf = (m) => `${esc(m.nome)} <span>– ${esc(m.uf)}</span>`;
  /** O município atual com busca, para o cabeçalho de um painel. Acompanha as mudanças sozinho. */
  function seletor(host) {
    if (!host) return;
    host.innerHTML = `<div class="k-muni-a"></div><div class="k-muni-b"></div>`;
    const a = host.querySelector(".k-muni-a");
    const c = campo(host.querySelector(".k-muni-b"), (g) => set(g, { origem: "painel", voar: true }));
    const pinta = () => {
      if (!host.isConnected) { app.off("municipio", pinta); return; }
      a.innerHTML = atual ? `<button type="button" class="k-muni-nome" title="Abrir a página do município">${nomeUf(atual)}</button><button type="button" class="k-muni-x" aria-label="Tirar ${esc(atual.nome)} e voltar ao Brasil" title="Voltar ao Brasil">${icon("close", "✕", { size: 10 })}</button>`
        : `<span class="k-muni-nome br">Brasil</span>`;
      c.input.placeholder = atual ? "Trocar de município" : "Escolher um município";
      a.querySelector("button.k-muni-nome")?.addEventListener("click", () => abrirPagina());
      a.querySelector(".k-muni-x")?.addEventListener("click", () => { set(null, { origem: "painel" }); c.input.focus({ preventScroll: true }); });
    };
    app.on("municipio", pinta);
    pinta();
  }

  // --- chip sobre o mapa ------------------------------------------------------------------------------------------------
  const el = document.createElement("div");
  el.id = "chip-municipio";
  el.className = "k-chip-mapa";
  el.hidden = true;
  el.setAttribute("role", "group");
  el.setAttribute("aria-label", "Município atual");
  document.body.appendChild(el);
  function chip(trocando = false) {
    el.hidden = !atual;
    if (!atual) return;
    if (trocando) {
      el.innerHTML = `<div class="k-chip-b"></div><button type="button" class="k-chip-x" aria-label="Cancelar a troca">${icon("close", "✕", { size: 11 })}</button>`;
      const c = campo(el.querySelector(".k-chip-b"), (g) => { set(g, { origem: "chip", voar: true }); chip(); }, { texto: "Trocar de município" });
      c.input.addEventListener("keydown", (e) => { if (e.key === "Escape" && !e.defaultPrevented) { e.stopPropagation(); chip(); el.querySelector("button")?.focus(); } });
      c.input.addEventListener("blur", () => setTimeout(() => { if (!el.contains(document.activeElement)) chip(); }, 200));
      el.querySelector(".k-chip-x").onclick = () => chip();
      c.focar();
      return;
    }
    el.innerHTML = `<button type="button" class="k-chip-n" title="Abrir a página do município">${nomeUf(atual)}</button>
      <button type="button" class="k-chip-t" aria-label="Trocar de município" title="Trocar de município">${icon("search", "", { size: 14 })}</button>
      <button type="button" class="k-chip-x" aria-label="Tirar ${esc(atual.nome)}" title="Tirar o município">${icon("close", "✕", { size: 11 })}</button>`;
    el.querySelector(".k-chip-n").onclick = () => abrirPagina();
    el.querySelector(".k-chip-t").onclick = () => chip(true);
    el.querySelector(".k-chip-x").onclick = () => set(null, { origem: "chip" });
  }

  // --- mapa e busca do topo ---------------------------------------------------------------------------------------------
  app.on("mapclick", (ev) => {
    if (app.mode || !(ev.cell >= 0)) return false;
    const g = ev.city ? noHex(ev.city.cell) : noHex(ev.cell);
    if (!g) return false;
    set(g, { origem: "mapa" });
    if (ev.pointerType && ev.pointerType !== "mouse" && app.isMobile()) dicaDoToque(ev.cell);
    const at = app._paineis?.atual; // com um painel que usa o município aberto, o clique é dele
    return !!at && (at.municipal() || !!at.cfg.captura?.(at.aba));
  });
  // No celular não há passar o mouse: o toque mostra a dica do hex (terreno, valor da lente) logo abaixo do chip.
  let relogio = 0;
  function dicaDoToque(cell) {
    setTimeout(() => {
      showCellTooltip(-8, 80, app.w, cell, app.state.lens, app.state.showResources);
      clearTimeout(relogio);
      relogio = setTimeout(hideTooltip, 4500);
    }, 40);
  }
  app.on("select", (sel) => {
    if (sel?.kind !== "city") return;
    const g = noHex(sel.city.cell);
    if (g) set(g, { origem: "cidade" });
  });
  // A busca do topo também acha os 5.571 municípios (sem baixar a tabela).
  const busca = document.getElementById("search-input");
  busca?.addEventListener("focus", () => {
    if (busca.dataset.municipios || !app.search?.addEntries) return;
    busca.dataset.municipios = "1";
    app.search.addEntries(lista.map((m) => ({
      name: m.nome, sub: `Município, ${m.uf}`, full: `${m.uf} ${m.geoid}`, pop: m.pop || cidades.get(m.geoid) || undefined, icon: "map",
      onPick: () => { app.clearSelection(); set(m.geoid, { origem: "busca", voar: true }); if (!app._paineis?.atual?.municipal()) abrirPagina(m.geoid); },
    })));
  });

  app.municipio = {
    get: () => atual?.geoid ?? null, info, set, buscar, campo, seletor, hexes, noHex, voar, modelo: carregarModelo,
    nome: (g) => { const m = porCodigo.get(String(g)); return m ? `${m.nome} – ${m.uf}` : String(g); },
    get tabela() { return modelo; },
    abrirPagina: (g, secao) => abrirPagina(g, secao),
  };
  const pagina = instalarPagina(app);
  function abrirPagina(g = atual?.geoid, secao = null) {
    if (g) set(g, { origem: "pagina" });
    // Aberta por um toque no mapa, no celular ela sobe só até a metade, para o mapa continuar à vista.
    return pagina.abrir(secao, { meia: origemDaEscolha === "mapa" });
  }
  app.municipio.pagina = pagina;

  app.hash.register("municipio", {
    get: () => (!atual ? (pagina.aberta ? "brasil" : null) : pagina.aberta ? atual.geoid : `${atual.geoid}.mapa`),
    set: (v) => {
      if (!v) { if (pagina.aberta) pagina.fechar(); set(null, { origem: "link" }); return; }
      const [g, modo] = v.split(".");
      if (/^\d{7}$/.test(g)) set(g, { origem: "link" });
      if (modo === "mapa") { if (pagina.aberta) pagina.fechar(); return; }
      const outro = app._paineis?.atual;
      if (!outro || pagina.aberta) pagina.abrir(null, { voar: true });
    },
  });
}
