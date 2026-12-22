// Painel "Dados": ficha completa do município, comparação de 2 a 4 municípios, cruzamento de duas lentes (dispersão
// com correlação e mapa bivariado 3×3) e downloads em CSV. Abre como doca à direita (folha inferior no celular).
// Tudo é lido de data/counties.json e data/lenses.json sem listas fixas: colunas e lentes novas aparecem sozinhas.
// No celular, um toque no mapa também mostra a dica do hex (terreno, município, valor da lente) no topo da tela.
// URL: #dados=ficha.<geoid> | comparar.<geoid>,<geoid> | cruzar.<lenteX>,<lenteY>,<hex|muni> | baixar
import { createModel } from "./model.js";
import { renderFicha } from "./ficha.js";
import { renderCompare } from "./compare.js";
import { renderCross, bivariateLens, BIV_PREFIX } from "./cross.js";
import { renderDownload } from "./download.js";
import { COMPARE_COLORS } from "./ui.js";
import { icon } from "../../ui/icon.js";
import { showCellTooltip, hideTooltip } from "../../ui/tooltip.js";

const CSS_HREF = new URL("../../../css/dados.css", import.meta.url).href;
const TABS = [
  { id: "ficha", name: "Município", render: renderFicha },
  { id: "comparar", name: "Comparar", render: renderCompare },
  { id: "cruzar", name: "Cruzar lentes", render: renderCross },
  { id: "baixar", name: "Baixar", render: renderDownload },
];

function injectCss() {
  if (document.getElementById("dados-css")) return;
  const l = document.createElement("link");
  l.id = "dados-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

export function install(app) {
  injectCss();
  let model = null, loading = null, open = false, dockEl = null;
  const ctx = {
    app, get model() { return model; }, tab: "ficha", ficha: null, compare: [], cross: { a: null, b: null, unit: "hex" },
  };

  const btn = app.ui.addTopButton({
    id: "btn-dados", icon: "📊", label: "Dados",
    title: "Dados dos municípios: ficha completa, comparar cidades, cruzar lentes e baixar CSV",
    onClick: () => (open ? close() : show()),
  });
  btn?.setAttribute("aria-expanded", "false");
  // Celular: a barra do topo rola e esconde os botões; um botão redondo sobre o mapa abre o painel.
  const fab = document.createElement("button");
  fab.className = "panel dd-fab";
  fab.type = "button";
  fab.setAttribute("aria-label", "Abrir os dados dos municípios");
  fab.innerHTML = `<span class="emoji" aria-hidden="true">📊</span>`;
  fab.onclick = () => show();
  document.body.appendChild(fab);

  async function ensureModel() {
    if (model) return model;
    // Os valores das lentes (pacote de dados) chegam sob demanda: o painel usa todos, então espera por eles.
    loading = loading || Promise.all([app.loadCounties(), app.ensureLenses?.()]).then(([file]) => {
      if (!file || !Array.isArray(file.rows)) throw new Error("counties.json ausente");
      model = createModel(file, app.w);
      return model;
    });
    return loading;
  }

  // --- destaque no mapa ----------------------------------------------------------------------------------------
  let cellsByGeoid = null;
  function cellsOf(m) {
    if (!cellsByGeoid) {
      cellsByGeoid = new Map();
      const { county, counties } = app.w.raw;
      if (county && counties) {
        for (let i = 0; i < county.length; i++) {
          const k = county[i];
          if (k < 0) continue;
          const g = String(counties[k]?.geoid);
          if (!cellsByGeoid.has(g)) cellsByGeoid.set(g, []);
          cellsByGeoid.get(g).push(i);
        }
      }
    }
    const list = cellsByGeoid.get(m.geoid);
    return list && list.length ? list : m.cell != null ? [m.cell] : [];
  }
  let myHighlight = null;
  function restoreHighlight() {
    if (!open) return;
    let h = null;
    if (ctx.tab === "ficha" && ctx.ficha) h = { cells: new Set(cellsOf(ctx.ficha)), color: "#ffe08a" };
    else if (ctx.tab === "comparar" && ctx.compare.length) h = { cells: new Set(ctx.compare.flatMap(cellsOf)), color: COMPARE_COLORS[0] };
    if (!h && app.state.highlight && app.state.highlight !== myHighlight) return; // destaque de outro módulo: deixa
    myHighlight = h;
    app.setHighlight(h);
  }
  ctx.restoreHighlight = restoreHighlight;
  const clearMine = () => {
    if (myHighlight && app.state.highlight === myHighlight) app.setHighlight(null);
    myHighlight = null;
  };

  // --- ações -----------------------------------------------------------------------------------------------------
  ctx.flyToMuni = (m) => {
    const cells = cellsOf(m);
    if (!cells.length) return;
    const g = app.w.grid;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const i of cells) {
      const x = g.cx(i), y = g.cy(i);
      x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
    }
    const pad = g.R * 6;
    app.fitBounds(x0 - pad, y0 - pad, x1 + pad, y1 + pad, { maxScale: 1.6 });
  };
  ctx.openFicha = (m, { fly = false } = {}) => {
    if (!m) return;
    ctx.ficha = m;
    if (ctx.tab !== "ficha") ctx.tab = "ficha";
    render();
    if (fly) ctx.flyToMuni(m);
    app.hash.update();
  };
  ctx.addCompare = (m) => {
    if (!m || ctx.compare.includes(m) || ctx.compare.length >= 4) return;
    ctx.compare.push(m);
    render();
    app.hash.update();
  };
  ctx.removeCompare = (k) => {
    ctx.compare.splice(k, 1);
    render();
    app.hash.update();
  };
  ctx.setTab = (t) => {
    ctx.tab = t;
    render();
    app.hash.update();
  };
  ctx.rerender = () => { render(); app.hash.update(); };
  // O mapa bivariado acompanha as lentes escolhidas enquanto estiver ligado.
  ctx.refreshBiv = () => {
    if (!app.state.lens?.id?.startsWith(BIV_PREFIX)) return;
    const a = app.lensById.get(ctx.cross.a), b = app.lensById.get(ctx.cross.b);
    if (a && b && a !== b) app.setLens(bivariateLens(app, a, b));
  };

  // --- doca --------------------------------------------------------------------------------------------------------
  function render() {
    if (!open || !dockEl) return;
    const scroll = dockEl.querySelector(".dd-body")?.scrollTop || 0;
    const sameTab = dockEl.dataset.tab === ctx.tab;
    dockEl.dataset.tab = ctx.tab;
    dockEl.innerHTML = `
      <div class="dd-top">
        <div class="dd-title">${icon("pedia", "📊", { size: 15 })}<span>Dados dos municípios</span>
          <button class="icon-btn dd-close" aria-label="Fechar o painel de dados" title="Fechar (Esc)">${icon("close", "✕", { size: 11 })}</button></div>
        <div class="yr-tabs dd-tabs" role="tablist">${TABS.map((t) =>
          `<button role="tab" data-t="${t.id}" aria-selected="${t.id === ctx.tab}">${t.name}${t.id === "comparar" && ctx.compare.length ? ` <small>${ctx.compare.length}</small>` : ""}</button>`).join("")}</div>
      </div>
      <div class="dd-body" role="tabpanel"></div>`;
    dockEl.querySelector(".dd-close").onclick = close;
    dockEl.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => ctx.setTab(b.dataset.t)));
    const body = dockEl.querySelector(".dd-body");
    if (!model) {
      body.innerHTML = `<p class="dd-hint">Carregando a tabela dos municípios…</p>`;
      return;
    }
    try {
      TABS.find((t) => t.id === ctx.tab).render(body, ctx);
    } catch (err) {
      console.error("dados: falha ao desenhar a aba", ctx.tab, err);
      body.innerHTML = `<p class="dd-hint">Não foi possível montar esta aba (${String(err.message || err)}).</p>`;
    }
    if (sameTab) body.scrollTop = scroll;
    restoreHighlight();
  }

  async function show(tab) {
    if (tab) ctx.tab = tab;
    open = true;
    dockEl = app.ui.dock("right", { width: 430, label: "Dados dos municípios" });
    dockEl.classList.add("dd-dock");
    btn?.setAttribute("aria-expanded", "true");
    btn?.classList.add("active");
    document.body.classList.add("dd-open");
    render();
    try {
      await ensureModel();
      applyPending();
    } catch (err) {
      console.warn("dados:", err);
      app.ui.toast?.("A tabela dos municípios não está neste build.");
    }
    render();
    app.hash.update();
  }

  function close() {
    if (!open) return;
    open = false;
    clearMine();
    app.ui.undock("right");
    dockEl?.classList.remove("dd-dock");
    btn?.setAttribute("aria-expanded", "false");
    btn?.classList.remove("active");
    document.body.classList.remove("dd-open");
    app.hash.update();
  }

  // --- mapa: cliques e toque -----------------------------------------------------------------------------------
  app.on("mapclick", (ev) => {
    if (ev.pointerType && ev.pointerType !== "mouse" && ev.cell >= 0 && app.isMobile()) {
      // Toque: a dica do hex aparece no topo (o painel do estado ocupa a parte de baixo).
      const cell = ev.cell;
      setTimeout(() => {
        showCellTooltip(-8, 34, app.w, cell, app.state.lens, app.state.showResources);
        clearTimeout(tipTimer);
        tipTimer = setTimeout(hideTooltip, 4500);
      }, 40);
    }
    if (!open || !model || app.mode) return false;
    if (ctx.tab !== "ficha" && ctx.tab !== "comparar") return false;
    const m = model.atCell(ev.cell)[0];
    if (!m) return false;
    if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
    if (ctx.tab === "ficha") ctx.openFicha(m);
    else ctx.addCompare(m);
    return true;
  });
  let tipTimer = 0;

  app.on("select", (sel) => {
    if (!open || !model || ctx.tab !== "ficha" || sel?.kind !== "city") return;
    // Uma cidade escolhida na busca: a ficha mostra o município principal dela.
    const c = sel.city;
    const list = model.munis.filter((m) => m.city === c.id);
    const m = list.find((x) => x.name === c.name) || list.sort((p, q) => q.pop - p.pop)[0];
    if (m) ctx.openFicha(m);
  });
  app.on("lens", () => {
    if (open && (ctx.tab === "baixar" || ctx.tab === "cruzar")) render();
  });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });

  // --- URL -----------------------------------------------------------------------------------------------------
  let pending = null;
  function applyPending() {
    if (!pending || !model) return;
    const [tab, rest = ""] = pending;
    pending = null;
    ctx.tab = TABS.some((t) => t.id === tab) ? tab : "ficha";
    const parts = rest.split(",").filter(Boolean);
    if (ctx.tab === "ficha" && parts[0]) ctx.ficha = model.byGeoid.get(parts[0]) || ctx.ficha;
    if (ctx.tab === "comparar") ctx.compare = parts.map((g) => model.byGeoid.get(g)).filter(Boolean).slice(0, 4);
    if (ctx.tab === "cruzar") {
      if (parts[0]) ctx.cross.a = parts[0];
      if (parts[1]) ctx.cross.b = parts[1];
      if (parts[2] === "muni" || parts[2] === "hex") ctx.cross.unit = parts[2];
    }
  }
  app.hash.register("dados", {
    get() {
      if (!open) return null;
      if (ctx.tab === "ficha") return ctx.ficha ? `ficha.${ctx.ficha.geoid}` : "ficha";
      if (ctx.tab === "comparar") return `comparar.${ctx.compare.map((m) => m.geoid).join(",")}`;
      if (ctx.tab === "cruzar") return `cruzar.${[ctx.cross.a, ctx.cross.b, ctx.cross.unit].filter(Boolean).join(",")}`;
      return ctx.tab;
    },
    set(v) {
      if (!v) { close(); return; }
      const k = v.indexOf(".");
      pending = k < 0 ? [v, ""] : [v.slice(0, k), v.slice(k + 1)];
      if (open && model) { applyPending(); render(); } else show();
    },
  });

  // A busca do topo também acha os 5.570 municípios (a tabela carrega no primeiro foco da busca).
  let searchFed = false;
  document.getElementById("search-input")?.addEventListener("focus", () => {
    if (searchFed || !app.search?.addEntries) return;
    searchFed = true;
    ensureModel().then((md) => app.search.addEntries(md.munis.map((m) => ({
      name: m.name, sub: `Município · ${m.uf}`, full: `${m.uf} ${m.geoid}`, pop: m.pop, icon: "map",
      onPick: async () => { app.clearSelection(); await show("ficha"); ctx.openFicha(m, { fly: true }); },
    }))), (err) => { searchFed = false; console.warn("dados: busca de municípios indisponível", err); });
  });

  app.dados = { open: show, close, ctx, get model() { return model; } };
}
