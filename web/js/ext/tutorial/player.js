// Tocador das Histórias guiadas (definidas em historias.js). Para cada passo: fecha o painel do passo anterior, liga
// as camadas, troca a lente, abre o painel, move a câmera e mostra o texto com os números calculados na hora.
// Ao sair, devolve a lente, as camadas e o destaque como estavam.
import { esc } from "../../format.js";
import { ico } from "../../ui/icones.js";
import { createContext } from "./dados.js";

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

export function createPlayer(app, historias) {
  let D = null, carregando = null;
  let hist = null, idx = -1, V = {}, card = null, menu = null, token = 0;
  let painelAberto = null; // {id, fechar()}
  let antes = null; // estado do app antes da história: {lens, toggles: Map}
  const porId = new Map(historias.map((h) => [h.id, h]));

  function dados() {
    if (D) return Promise.resolve(D);
    carregando ||= Promise.resolve(app.loadCounties()).then((f) => {
      if (!f) throw new Error("a tabela de municípios não carregou");
      D = createContext(app, f);
      return D;
    });
    return carregando;
  }

  // --- menu ------------------------------------------------------------------------------------------------------
  function abrirMenu() {
    if (menu) return fecharMenu();
    menu = document.createElement("div");
    menu.className = "hs-menu-wrap";
    menu.innerHTML = `<div class="hs-menu panel" role="dialog" aria-modal="true" aria-labelledby="hs-menu-t">
      <button type="button" class="icon-btn hs-x" aria-label="Fechar">${ico("fechar", 18)}</button>
      <h2 id="hs-menu-t">Histórias guiadas</h2>
      <p class="hs-lead">Roteiros curtos: a câmera viaja pelo mapa, troca a lente e abre os painéis enquanto o texto conta o que
        os dados mostram. Todos os números são calculados na hora a partir dos dados oficiais carregados no mapa.</p>
      <ul class="hs-lista">${historias.map((h) => `<li><button type="button" data-h="${esc(h.id)}">
        <span class="hs-ic" aria-hidden="true">${esc(h.icone || "•")}</span>
        <span><b>${esc(h.titulo)}</b><small>${esc(h.resumo || "")} ${h.passos.length} passos.</small></span></button></li>`).join("")}</ul>
    </div>`;
    document.body.appendChild(menu);
    document.getElementById("btn-historias")?.setAttribute("aria-expanded", "true");
    menu.addEventListener("click", (e) => {
      if (e.target === menu || e.target.closest(".hs-x")) return fecharMenu();
      const b = e.target.closest("[data-h]");
      if (b) { fecharMenu(); iniciar(b.dataset.h); }
    });
    menu.querySelector("[data-h]")?.focus();
  }
  function fecharMenu() {
    menu?.remove();
    menu = null;
    document.getElementById("btn-historias")?.setAttribute("aria-expanded", "false");
  }

  // --- história ---------------------------------------------------------------------------------------------------
  async function iniciar(id, passo = 0) {
    const h = porId.get(id);
    if (!h) { app.ui.toast?.(`História “${id}” não encontrada`); return false; }
    if (hist && hist !== h) sair({ silencioso: true });
    fecharMenu();
    if (!antes) {
      antes = { lens: app.state.lens?.id ?? null, toggles: new Map((app.ui.mapToggles?.() || []).map((t) => [t.id, t.on])) };
    }
    hist = h;
    montarCard();
    card.querySelector(".hs-texto").innerHTML = `<p>Carregando os dados…</p>`;
    try {
      await dados();
    } catch (err) {
      card.querySelector(".hs-texto").innerHTML = `<p>Não foi possível carregar os dados (${esc(err.message || err)}).</p>`;
      return false;
    }
    if (hist !== h) return false;
    V = {};
    try { V = h.valores ? h.valores(D) || {} : {}; } catch (err) { console.error(`história ${h.id}: valores()`, err); }
    await ir(Math.max(0, Math.min(h.passos.length - 1, passo | 0)));
    return true;
  }

  function montarCard() {
    if (!card) {
      card = document.createElement("section");
      card.className = "hs-card panel";
      card.setAttribute("role", "region");
      card.setAttribute("aria-live", "polite");
      document.body.appendChild(card);
      card.addEventListener("click", (e) => {
        const b = e.target.closest("button");
        if (!b) return;
        if (b.classList.contains("hs-sair")) sair();
        else if (b.classList.contains("hs-ant")) ir(idx - 1);
        else if (b.classList.contains("hs-prox")) idx >= hist.passos.length - 1 ? sair() : ir(idx + 1);
        else if (b.dataset.p != null) ir(+b.dataset.p);
      });
    }
    card.setAttribute("aria-label", `História: ${hist.titulo}`);
    card.innerHTML = `
      <div class="hs-head"><span class="hs-ic" aria-hidden="true">${esc(hist.icone || "•")}</span>
        <span class="hs-nome">${esc(hist.titulo)}</span>
        <button type="button" class="icon-btn hs-sair" aria-label="Sair da história" title="Sair (Esc)">${ico("fechar", 16)}</button></div>
      <div class="hs-dots">${hist.passos.map((p, i) => `<button type="button" data-p="${i}" aria-label="Passo ${i + 1}: ${esc(p.titulo)}"></button>`).join("")}</div>
      <h3 class="hs-titulo"></h3>
      <div class="hs-texto"></div>
      <p class="hs-fonte"></p>
      <div class="hs-acoes"><button type="button" class="btn hs-ant">Anterior</button><span class="hs-cont"></span><button type="button" class="btn hs-prox">Próximo</button></div>`;
    document.body.classList.add("hs-on");
  }

  const preencher = (txt, vals) => String(txt || "").replace(/\{(\w+)\}/g, (_, k) => esc(vals[k] ?? "–"));

  async function ir(i) {
    if (!hist || !D || i < 0 || i >= hist.passos.length) return;
    const meu = ++token;
    idx = i;
    const p = hist.passos[i];
    // 1. painel do passo anterior
    const querPainel = p.painel ? p.painel.id : null;
    if (painelAberto && painelAberto.id !== querPainel) fecharPainel();
    // 2. camadas
    if (p.camadas) for (const [id, on] of Object.entries(p.camadas)) app.ui.setMapToggle?.(id, !!on);
    // 3. lente (undefined = mantém)
    if (p.lente !== undefined) {
      const ok = p.lente == null || app.lensById?.get(p.lente);
      if (ok) app.setLens(p.lente ?? null);
      else console.warn(`história ${hist.id}: lente "${p.lente}" não existe`);
    }
    // 4. painel
    if (p.painel && painelAberto?.id !== p.painel.id) abrirPainel(p.painel);
    // 5. texto
    let vals = { ...V };
    try { if (p.valores) Object.assign(vals, p.valores(D, V) || {}); } catch (err) { console.error(`história ${hist.id} passo ${i + 1}: valores()`, err); }
    card.querySelector(".hs-titulo").textContent = p.titulo;
    card.querySelector(".hs-texto").innerHTML = `<p>${preencher(p.texto, vals)}</p>`;
    card.querySelector(".hs-fonte").innerHTML = p.fonte
      ? `<b>Fonte:</b> ${esc(p.fonte)}. <span title="Os números do texto são calculados agora, no seu navegador, a partir dos dados oficiais carregados no mapa (somas, parcelas, medianas e rankings).">Números calculados a partir dos dados do mapa.</span>`
      : "";
    card.querySelector(".hs-cont").textContent = `${i + 1} de ${hist.passos.length}`;
    card.querySelector(".hs-ant").disabled = i === 0;
    card.querySelector(".hs-prox").textContent = i === hist.passos.length - 1 ? "Concluir" : "Próximo";
    card.querySelectorAll(".hs-dots button").forEach((b, k) => { b.classList.toggle("on", k === i); b.classList.toggle("feito", k < i); });
    card.dataset.passo = String(i + 1);
    app.hash.update();
    // 6. câmera (depois que o painel abriu e a área livre do mapa mudou)
    await sleep(p.painel ? 160 : 30);
    if (meu !== token || !hist) return;
    let cam = p.camera;
    try { if (typeof cam === "function") cam = cam(D, V); } catch (err) { console.error(err); cam = null; }
    camera(cam);
  }

  function abrirPainel(pn) {
    try {
      if (typeof pn.abrir === "function") pn.abrir(app);
      else if (app[pn.id]?.open) app[pn.id].open(pn.arg);
      else document.getElementById(`btn-${pn.id}`)?.click();
      painelAberto = pn;
    } catch (err) { console.error(`história: painel ${pn.id}`, err); }
  }
  function fecharPainel() {
    const pn = painelAberto;
    painelAberto = null;
    if (!pn) return;
    try {
      if (app[pn.id]?.close) app[pn.id].close();
      else {
        const b = document.getElementById(`btn-${pn.id}`);
        if (b && (b.classList.contains("active") || b.getAttribute("aria-expanded") === "true")) b.click();
      }
    } catch (err) { console.error(`história: fechar painel ${pn.id}`, err); }
  }

  // --- câmera -----------------------------------------------------------------------------------------------------
  let cellsPorGeo = null;
  function cellsDe(geo) {
    if (!cellsPorGeo) {
      cellsPorGeo = new Map();
      const { county, counties } = app.w.raw;
      if (county && counties) for (let i = 0; i < county.length; i++) {
        const k = county[i];
        if (k < 0) continue;
        const g = String(counties[k]?.geoid ?? "");
        if (!g) continue;
        if (!cellsPorGeo.has(g)) cellsPorGeo.set(g, []);
        cellsPorGeo.get(g).push(i);
      }
    }
    return cellsPorGeo.get(String(geo)) || [];
  }
  function camera(c) {
    if (app.state.highlight?._hist) app.setHighlight(null);
    if (!c || c === "brasil") { app.home(); return; }
    let h = null;
    if (c.municipio) {
      const cs = cellsDe(c.municipio);
      if (cs.length) h = { cells: new Set(cs), color: "#ffe08a", _hist: true };
    } else {
      const ufs = c.uf ? [c.uf] : c.ufs ? c.ufs : c.regiao ? D.REGIOES[c.regiao]?.ufs || [] : [];
      const idxs = ufs.map((u) => app.w.raw.states.findIndex((s) => s.abbr === u)).filter((k) => k >= 0);
      if (idxs.length) h = { states: new Set(idxs), color: "#ffe08a", _hist: true };
    }
    if (!h) { app.home(); return; }
    app.setHighlight(h);
    const b = app.highlightBounds(h);
    if (!b) return;
    const R = app.w.grid.R;
    const pad = c.municipio ? Math.max(R * 14, (b.x1 - b.x0 + b.y1 - b.y0) * 0.6) : R * 2;
    // deixa livre o canto ocupado pelo cartão da história (à esquerda no computador, em cima no celular)
    const opts = { maxScale: 30 / R, ms: 800 };
    const cr = card?.getBoundingClientRect(), va = app.visibleArea();
    if (cr && va) {
      if (matchMedia("(max-width: 700px)").matches) opts.padTop = Math.max(24, cr.bottom - va.y0 + 8);
      else opts.padLeft = Math.max(24, Math.min(cr.right - va.x0 + 12, (va.x1 - va.x0) * 0.4));
    }
    app.fitBounds(b.x0 - pad, b.y0 - pad, b.x1 + pad, b.y1 + pad, opts);
  }

  function sair({ silencioso = false } = {}) {
    if (!hist) return;
    token++;
    fecharPainel();
    if (app.state.highlight?._hist) app.setHighlight(null);
    if (antes && !silencioso) {
      for (const t of app.ui.mapToggles?.() || []) {
        const era = antes.toggles.get(t.id);
        if (era != null && era !== t.on) app.ui.setMapToggle(t.id, era);
      }
      if ((app.state.lens?.id ?? null) !== antes.lens) app.setLens(antes.lens);
      antes = null;
      app.home();
    }
    hist = null;
    idx = -1;
    if (!silencioso) {
      card?.remove();
      card = null;
      document.body.classList.remove("hs-on");
    }
    app.hash.update();
  }

  return {
    abrirMenu, fecharMenu, iniciar, sair, ir,
    dados,
    get ativa() { return hist?.id ?? null; },
    get passo() { return idx; },
    get menuAberto() { return !!menu; },
    historias,
  };
}
