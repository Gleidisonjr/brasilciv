// Painel "Receitas": de onde vem o dinheiro de cada prefeitura (DCA do SICONFI) e o que a reforma tributária
// (EC 132/2023, LC 214/2025) vai substituir: o ISS e a cota-parte do ICMS. Só descritivo: valores declarados pelas
// prefeituras e comparações com medianas; não estima ganho nem perda com a reforma.
// Dados: data/receitas.json (pipeline_br/receitas_br.py) e data/counties.json (nomes, busca). Doca à direita.
// URL: #receitas=<geoid> | #receitas=reforma | #receitas=sobre
import { createModel } from "../dados/model.js";
import { muniPicker } from "../dados/ui.js";
import { renderMuni } from "./muni.js";
import { renderReforma, renderSobre } from "./reforma.js";

const CSS_HREF = new URL("../../../css/receitas.css", import.meta.url).href;
const TABS = [
  { id: "muni", name: "Município" },
  { id: "reforma", name: "A reforma" },
  { id: "sobre", name: "Sobre os dados" },
];

function injectCss() {
  if (document.getElementById("receitas-css")) return;
  const l = document.createElement("link");
  l.id = "receitas-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

export function install(app) {
  injectCss();
  let open = false, dockEl = null, data = null, model = null, loading = null, muni = null, tab = "muni", pending = null;

  const btn = app.ui.addTopButton({
    id: "btn-receitas", icon: "💰", label: "Receitas",
    title: "Receitas das prefeituras: de onde vem o dinheiro e o que a reforma tributária substitui (ISS e ICMS)",
    onClick: () => (open ? close() : show()),
  });
  btn?.setAttribute("aria-expanded", "false");

  async function ensure() {
    if (data && model) return;
    loading = loading || Promise.all([
      fetch("data/receitas.json").then((r) => { if (!r.ok) throw new Error(`data/receitas.json: HTTP ${r.status}`); return r.json(); }),
      app.loadCounties(),
    ]).then(([d, file]) => { data = d; model = createModel(file, app.w); });
    await loading;
  }

  // --- destaque do município no mapa -------------------------------------------------------------------------------
  let cellsByGeoid = null, myHl = null;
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
  function highlight() {
    if (!open) return;
    const h = tab === "muni" && muni ? { cells: new Set(cellsOf(muni)), color: "#ffe08a" } : null;
    if (!h && app.state.highlight && app.state.highlight !== myHl) return;
    myHl = h;
    app.setHighlight(h);
  }
  function flyTo(m) {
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
  }

  const ctx = {
    app,
    get data() { return data; },
    get model() { return model; },
    get muni() { return muni; },
    pick(m, { fly = false } = {}) { muni = m; tab = "muni"; render(); if (fly) flyTo(m); app.hash.update(); },
    setTab(t) { tab = t; render(); app.hash.update(); },
    showLens(id) { const l = app.lensById.get(id); if (l) app.setLens(l); },
    flyTo,
  };

  function render() {
    if (!open || !dockEl) return;
    dockEl.innerHTML = `
      <div class="dd-top">
        <div class="dd-title"><span aria-hidden="true">💰</span><span>Receitas e reforma tributária</span>
          <button class="icon-btn dd-close" aria-label="Fechar o painel de receitas" title="Fechar (Esc)">✕</button></div>
        <div class="yr-tabs dd-tabs" role="tablist">${TABS.map((t) =>
          `<button role="tab" data-t="${t.id}" aria-selected="${t.id === tab}">${t.name}</button>`).join("")}</div>
      </div>
      <div class="dd-body rc-body" role="tabpanel"></div>`;
    dockEl.querySelector(".dd-close").onclick = close;
    dockEl.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => ctx.setTab(b.dataset.t)));
    const body = dockEl.querySelector(".dd-body");
    if (!data) {
      body.innerHTML = `<p class="dd-hint">Carregando as receitas dos municípios…</p>`;
      return;
    }
    try {
      if (tab === "muni") {
        body.innerHTML = `<div class="dd-pick"></div>
          <p class="dd-hint">${app.isMobile() ? "Toque" : "Clique"} num hex do mapa ou busque pelo nome.</p><div class="rc-muni"></div>`;
        muniPicker(body.querySelector(".dd-pick"), model, (m) => ctx.pick(m, { fly: true }));
        renderMuni(body.querySelector(".rc-muni"), ctx);
      } else if (tab === "reforma") renderReforma(body, ctx);
      else renderSobre(body, ctx);
    } catch (err) {
      console.error("receitas: falha ao desenhar a aba", tab, err);
      body.innerHTML = `<p class="dd-hint">Não foi possível montar esta aba (${String(err.message || err)}).</p>`;
    }
    highlight();
  }

  async function show(t) {
    if (t) tab = t;
    if (app.dados?.ctx && document.body.classList.contains("dd-open")) app.dados.close(); // mesma doca
    open = true;
    dockEl = app.ui.dock("right", { width: 440, label: "Receitas e reforma tributária" });
    dockEl.classList.add("dd-dock", "rc-dock");
    btn?.setAttribute("aria-expanded", "true");
    btn?.classList.add("active");
    render();
    try {
      await ensure();
      applyPending();
    } catch (err) {
      console.warn("receitas:", err);
      app.ui.toast?.("As receitas municipais não estão neste build.");
    }
    render();
    app.hash.update();
  }

  function close() {
    if (!open) return;
    open = false;
    if (myHl && app.state.highlight === myHl) app.setHighlight(null);
    myHl = null;
    app.ui.undock("right");
    dockEl?.classList.remove("dd-dock", "rc-dock");
    btn?.setAttribute("aria-expanded", "false");
    btn?.classList.remove("active");
    app.hash.update();
  }

  app.on("mapclick", (ev) => {
    if (!open || !model || app.mode || tab !== "muni") return false;
    const m = model.atCell(ev.cell)[0];
    if (!m) return false;
    if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
    ctx.pick(m);
    return true;
  });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });

  function applyPending() {
    if (pending == null || !model) return;
    const v = pending;
    pending = null;
    if (v === "reforma" || v === "sobre") tab = v;
    else if (model.byGeoid.get(v)) { tab = "muni"; muni = model.byGeoid.get(v); }
  }
  app.hash.register("receitas", {
    get() {
      if (!open) return null;
      if (tab === "muni") return muni ? muni.geoid : "municipio";
      return tab;
    },
    set(v) {
      if (!v) { close(); return; }
      pending = v;
      if (open && model) { applyPending(); render(); } else show();
    },
  });

  app.receitas = { open: show, close, ctx };
}
