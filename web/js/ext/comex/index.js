// Painel "Comércio": comércio exterior por município (ComexStat/MDIC), 2025 e 2026 acumulado. Análise descritiva:
// valores oficiais (US$ FOB) e cálculos simples sobre eles (participações, contagem de destinos, HHI, variação).
// Abas: Município (cesta: parceiros e produtos), Brasil (rankings e conferência com a API oficial) e Rotas
// (URF → país; liga a camada de arcos no mapa, desligada por padrão).
// Dados: data/comex.json (só baixado quando o painel abre ou a camada é ligada) e counties.json (nomes, busca).
// URL: #comex=mun.<geoid> | brasil | rotas
import { createModel } from "../dados/model.js";
import { muniPicker } from "../dados/ui.js";
import { makeRotasLayer } from "./rotas.js";
import { icon } from "../../ui/icon.js";
import { esc } from "../../format.js";

const CSS = ["../../../css/dados.css", "../../../css/comex.css"].map((p) => new URL(p, import.meta.url).href);
const TABS = [{ id: "mun", name: "Município" }, { id: "brasil", name: "Brasil" }, { id: "rotas", name: "Rotas" }];
const FAT_COLORS = { "01": "#c9a45c", "02": "#7fa7c9", "03": "#9bc27a", "?": "#777" };
const nf = (v, d = 0) => Number(v).toLocaleString("pt-BR", { maximumFractionDigits: d, minimumFractionDigits: d });
export const usd = (v) => (v == null ? "–" : Math.abs(v) >= 1e9 ? `US$ ${nf(v / 1e9, 2)} bi` : Math.abs(v) >= 1e6 ? `US$ ${nf(v / 1e6, 1)} mi`
  : Math.abs(v) >= 1e3 ? `US$ ${nf(v / 1e3, 0)} mil` : `US$ ${nf(v)}`);
const pc = (x, d = 1) => (x == null || !isFinite(x) ? "–" : `${nf(x * 100, d)}%`);
const signed = (x) => (x == null || !isFinite(x) ? "–" : `${x >= 0 ? "+" : "−"}${nf(Math.abs(x) * 100, 1)}%`);
const OF = `<span class="cx-tag of" title="Valor publicado pelo MDIC (ComexStat)">oficial</span>`;
const CA = `<span class="cx-tag ca" title="Conta feita neste site sobre os valores oficiais (ver metodologia)">cálculo</span>`;

function hhiLabel(h) {
  if (h == null) return "";
  return h < 1500 ? "pouco concentrado" : h <= 2500 ? "concentração moderada" : "muito concentrado";
}

export function install(app) {
  for (const href of CSS) {
    if ([...document.querySelectorAll("link[rel=stylesheet]")].some((l) => l.href === href)) continue;
    const l = document.createElement("link");
    l.rel = "stylesheet";
    l.href = href;
    document.head.appendChild(l);
  }
  const st = { data: null, on: false, period: "2026", hl: null };
  let model = null, open = false, dockEl = null, tab = "brasil", geo = null, flow = "e", loading = null;

  const layer = makeRotasLayer(app, st);
  app.registerStaticLayer(layer);
  const loadData = () => (loading = loading || app.loadData("comex").then((d) => {
    st.data = d;
    app.requestDraw();
    return d;
  }));
  app.ui.addMapToggle({
    id: "comex-rotas", label: "Rotas de exportação", icon: "t-trade", default: false,
    title: "Arcos das principais URFs (portos, aeroportos, fronteiras) até os principais países de destino (ComexStat)",
    get: () => st.on,
    set: (v) => { st.on = !!v; if (v) loadData(); app.requestDraw(); if (open && tab === "rotas") render(); },
  });

  const btn = app.ui.addTopButton({
    id: "btn-comex", icon: "🚢", label: "Comércio",
    title: "Comércio exterior por município: parceiros, produtos, concentração e rotas (ComexStat 2025–2026)",
    onClick: () => (isMine() ? close() : show()),
  });
  btn?.setAttribute("aria-expanded", "false");

  const isMine = () => open && dockEl && dockEl.querySelector(".cx-root");

  async function ensure() {
    const [d, file] = await Promise.all([loadData(), model ? null : app.loadCounties()]);
    if (!d) throw new Error("comex.json ausente");
    if (!model && file) model = createModel(file, app.w);
  }

  // --- destaque do município ------------------------------------------------------------------------------------------
  function cellsOf(g) {
    const out = [];
    const { county, counties } = app.w.raw;
    if (county && counties) for (let i = 0; i < county.length; i++) if (county[i] >= 0 && String(counties[county[i]]?.geoid) === g) out.push(i);
    if (!out.length) { const m = model?.byGeoid.get(g); if (m?.cell != null) out.push(m.cell); }
    return out;
  }
  let myHl = null;
  function highlight() {
    const h = open && tab === "mun" && geo ? { cells: new Set(cellsOf(geo)), color: "#ffe08a" } : null;
    if (!h && app.state.highlight && app.state.highlight !== myHl) return;
    myHl = h;
    app.setHighlight(h);
  }
  function fly(g) {
    const cells = cellsOf(g);
    if (!cells.length) return;
    const G = app.w.grid;
    let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
    for (const i of cells) { const x = G.cx(i), y = G.cy(i); x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y); }
    const pad = G.R * 6;
    app.fitBounds(x0 - pad, y0 - pad, x1 + pad, y1 + pad, { maxScale: 1.6 });
  }

  // --- peças ----------------------------------------------------------------------------------------------------------
  const D = () => st.data;
  const P = (k) => D().periodos[k];
  const pname = (c) => D().paises[c]?.[0] || `país ${c}`;
  const sname = (c) => D().produtos[c] || `SH ${c}`;
  function bars(list, total, label, { click = null } = {}) {
    if (!list?.length) return `<p class="dd-hint">Sem registros neste período.</p>`;
    const max = list[0][1] || 1;
    return `<ol class="cx-bars">${list.map(([c, v], i) => `<li ${click ? `data-k="${esc(c)}" class="clk"` : ""} title="${esc(label(c))}: ${usd(v)}">
      <span class="cx-n">${i + 1}</span><span class="cx-l">${esc(label(c))}</span>
      <span class="cx-v">${usd(v)}${total ? ` <small>${pc(v / total)}</small>` : ""}</span>
      <span class="cx-t"><i style="width:${Math.max(1.5, (v / max) * 100).toFixed(1)}%"></i></span></li>`).join("")}</ol>`;
  }
  function fatorBar(arr, total) {
    // arr = {01, 02, 03, ?} em US$
    const keys = ["01", "02", "03", "?"].filter((k) => arr[k] > 0);
    if (!total) return "";
    return `<div class="cx-stack" role="img" aria-label="Fator agregado">${keys.map((k) =>
      `<i style="flex:${arr[k] / total};background:${FAT_COLORS[k]}" title="${esc(D().fatores[k])}: ${pc(arr[k] / total)}"></i>`).join("")}</div>
      <div class="cx-legend">${keys.filter((k) => k !== "?" || arr[k] / total > 0.005).map((k) =>
        `<span><b class="sw" style="background:${FAT_COLORS[k]}"></b>${esc(D().fatores[k])} <b>${pc(arr[k] / total)}</b></span>`).join("")}</div>`;
  }
  const seg = (name, opts, cur) => `<div class="yr-tabs cx-seg" data-seg="${name}">${opts.map(([v, l]) =>
    `<button data-v="${v}" aria-selected="${v === cur}">${esc(l)}</button>`).join("")}</div>`;
  const pers = () => [["2026", P("2026")], ["2025", "2025 (ano)"]];

  // --- abas -----------------------------------------------------------------------------------------------------------
  function renderMun(el) {
    el.innerHTML = `<div class="dd-pick"></div><p class="dd-hint">${app.isMobile() ? "Toque" : "Clique"} num município do mapa ou busque pelo nome.</p><div class="cx-box"></div>`;
    muniPicker(el.querySelector(".dd-pick"), model, (m) => { geo = m.geoid; render(); fly(geo); app.hash.update(); });
    const box = el.querySelector(".cx-box");
    const mm = geo && model.byGeoid.get(geo);
    if (!mm) {
      box.innerHTML = `<div class="dd-empty-state">${icon("search", "🔎", { size: 28 })}<p>Nenhum município escolhido.</p>
        <p class="muted">${nf(Object.keys(D().mun).length)} municípios registraram exportação ou importação em 2025–2026.</p></div>`;
      return;
    }
    const m = D().mun[geo] || {};
    const k = st.period, y = k.slice(2), idx = k === "2026" ? 2 : 0;
    const e = m.e || [0, 0, 0], im = m.i || [0, 0, 0];
    const x = m[`x${y}`];
    const tot = flow === "e" ? e[idx] : im[idx];
    const cresc = (a) => (a[1] >= 1e5 ? a[2] / a[1] - 1 : null);
    let lentes = "";
    if (x && e[idx] > 0) {
      const [china, nd, maior, hhi, f1, f2, f3, f0] = x;
      const top = m[`ep${y}`]?.[0];
      lentes = `<section class="cp-section dd-sec"><h3>${icon("t-trade", "", { size: 14 })}Destinos das exportações ${CA}</h3>
        <div class="dd-row"><span class="dd-lbl">Para a China</span><span class="dd-val">${pc(china / e[idx])}</span></div>
        <div class="dd-row"><span class="dd-lbl">Países de destino</span><span class="dd-val">${nf(nd)}</span></div>
        <div class="dd-row"><span class="dd-lbl">Maior destino${top ? `: ${esc(pname(top[0]))}` : ""}</span><span class="dd-val">${pc(maior)}</span></div>
        <div class="dd-row" title="Soma dos quadrados das participações (%) de cada país. 10.000 = um só destino."><span class="dd-lbl">Concentração (HHI) <small class="muted">${hhiLabel(hhi)}</small></span><span class="dd-val">${nf(hhi)}</span></div>
        <h3 class="cx-h3">Fator agregado (MDIC) ${CA}</h3>${fatorBar({ "01": f1, "02": f2, "03": f3, "?": f0 }, e[idx])}</section>`;
    }
    box.innerHTML = `
      <div class="cp-head dd-head-muni"><span class="stripe" style="background:#c9a45c"></span>
        <div class="cp-kind">Município · ${esc(mm.uf)}</div><h2 class="cp-name">${esc(mm.name)}</h2>
        <div class="dd-actions"><button class="btn cx-fly">${icon("map", "🗺️", { size: 13 })}<span>Ver no mapa</span></button></div></div>
      <div class="cx-ctl">${seg("period", pers(), k)}</div>
      <div class="cx-tiles">
        <div class="cx-tile"><span>Exportações ${OF}</span><b>${usd(e[idx])}</b>${k === "2026" ? `<small>${signed(cresc(e))} vs ${esc(P("2025ytd"))} ${CA}</small>` : ""}</div>
        <div class="cx-tile"><span>Importações ${OF}</span><b>${usd(im[idx])}</b>${k === "2026" ? `<small>${signed(cresc(im))} vs ${esc(P("2025ytd"))} ${CA}</small>` : ""}</div>
        <div class="cx-tile"><span>Saldo ${CA}</span><b>${usd(e[idx] - im[idx])}</b><small>exportações − importações</small></div>
      </div>
      ${lentes}
      <section class="cp-section dd-sec"><h3>${icon("t-trade", "", { size: 14 })}A cesta do município ${OF}</h3>
        <div class="cx-ctl">${seg("flow", [["e", "Exportações"], ["i", "Importações"]], flow)}</div>
        <h3 class="cx-h3">${flow === "e" ? "Para onde vende" : "De onde compra"}</h3>${bars(m[`${flow}p${y}`], tot, pname)}
        <h3 class="cx-h3">${flow === "e" ? "O que vende" : "O que compra"} (posições SH4)</h3>${bars(m[`${flow}s${y}`], tot, sname)}
        <p class="dd-hint">Até 8 itens; a porcentagem é a parcela do total do município (${esc(P(k))}).</p></section>
      <div class="cp-foot">Fonte: ComexStat (MDIC/SECEX), por município do <b>domicílio fiscal da empresa</b> — nem sempre onde se produz
        (sedes e tradings concentram valores). Valores em US$ FOB correntes. Metodologia: docs/metodologia/comex.md.</div>`;
    box.querySelector(".cx-fly").onclick = () => fly(geo);
  }

  function renderBrasil(el) {
    const b = D().brasil, k = st.period, f = b.fator[k], c = b.conc[k];
    const tot = flow === "e" ? b.exp[k] : b.imp[k], fl = flow === "e" ? "exp" : "imp";
    const rows = b.conferencia.map((r) => `<tr><td>${r.fluxo === "exp" ? "Exportação" : "Importação"}</td><td>${esc(P(r.periodo))}</td>
      <td>${usd(r.soma_arquivos)}</td><td>${usd(r.oficial_api)}</td><td>${r.dif_pct == null ? "–" : `${nf(r.dif_pct, 3)}%`}</td></tr>`).join("");
    el.innerHTML = `<div class="cx-pad">
      <div class="cx-ctl">${seg("period", pers(), k)}</div>
      <div class="cx-tiles">
        <div class="cx-tile"><span>Exportações ${OF}</span><b>${usd(b.exp[k])}</b>${k === "2026" ? `<small>${signed(b.exp["2026"] / b.exp["2025ytd"] - 1)} vs ${esc(P("2025ytd"))}</small>` : ""}</div>
        <div class="cx-tile"><span>Importações ${OF}</span><b>${usd(b.imp[k])}</b>${k === "2026" ? `<small>${signed(b.imp["2026"] / b.imp["2025ytd"] - 1)} vs ${esc(P("2025ytd"))}</small>` : ""}</div>
        <div class="cx-tile"><span>Saldo ${CA}</span><b>${usd(b.exp[k] - b.imp[k])}</b></div>
      </div>
      <section class="cp-section dd-sec"><h3>Destinos das exportações do Brasil ${CA}</h3>
        <div class="dd-row"><span class="dd-lbl">Para a China</span><span class="dd-val">${pc(c.china / b.exp[k])}</span></div>
        <div class="dd-row"><span class="dd-lbl">Países de destino</span><span class="dd-val">${nf(c.ndest)}</span></div>
        <div class="dd-row"><span class="dd-lbl">Maior destino</span><span class="dd-val">${pc(c.maior)}</span></div>
        <div class="dd-row"><span class="dd-lbl">Concentração (HHI) <small class="muted">${hhiLabel(c.hhi)}</small></span><span class="dd-val">${nf(c.hhi)}</span></div>
        <h3 class="cx-h3">Fator agregado ${CA}</h3>${fatorBar(f, b.exp[k])}</section>
      <section class="cp-section dd-sec"><h3>Rankings ${OF}</h3>
        <div class="cx-ctl">${seg("flow", [["e", "Exportações"], ["i", "Importações"]], flow)}</div>
        <h3 class="cx-h3">Parceiros</h3>${bars(b[`${fl}_paises`][k].slice(0, 10), tot, pname)}
        <h3 class="cx-h3">Produtos (SH4)</h3>${bars(b[`${fl}_produtos`][k].slice(0, 10), tot, sname)}
        <h3 class="cx-h3">Municípios <small class="muted">(clique para abrir)</small></h3>${bars(b[`${fl}_municipios`][k].slice(0, 10), tot,
          (g) => { const m = model.byGeoid.get(g); return m ? `${m.name} (${m.uf})` : g; }, { click: true })}</section>
      <section class="cp-section dd-sec"><h3>Conferência com o total oficial</h3>
        <p class="dd-hint">Soma dos arquivos por município × total da API do ComexStat (api-comexstat.mdic.gov.br).</p>
        <table class="cx-table"><thead><tr><th>Fluxo</th><th>Período</th><th>Arquivos</th><th>API oficial</th><th>Dif.</th></tr></thead><tbody>${rows}</tbody></table></section>
      <div class="cp-foot">Valores em US$ FOB correntes, sem ajuste de inflação ou câmbio. ${esc(P("2026"))} é o último mês publicado.</div></div>`;
    el.querySelectorAll(".cx-bars li.clk").forEach((li) => (li.onclick = () => { geo = li.dataset.k; tab = "mun"; render(); fly(geo); app.hash.update(); }));
  }

  function renderRotas(el) {
    const r = D().rotas, k = st.period, cov = r.cobertura[k];
    const list = r.ranking[k].slice(0, 15).map(([u, nome, p, v]) => [u + "|" + p, v, `${(r.urfs[u]?.nome || nome.replace(/^\d+ - /, ""))} → ${pname(p)}`]);
    const urfs = Object.entries(r.urfs).filter(([, U]) => U.total?.[k]).sort((a, b) => b[1].total[k] - a[1].total[k]);
    el.innerHTML = `<div class="cx-pad">
      <label class="cx-switch"><input type="checkbox" ${st.on ? "checked" : ""}> Mostrar as rotas no mapa</label>
      <div class="cx-ctl">${seg("period", pers(), k)}</div>
      <p class="dd-p">Cada arco liga uma <b>URF</b> (unidade da Receita Federal onde a mercadoria deixou o país: porto, aeroporto ou ponte
      de fronteira) a um dos seus 3 maiores destinos, para as ${new Set(r.arcos[k].map((a) => a[0])).size} maiores URFs. As ${urfs.length} URFs da lista
      abaixo somam ${pc(cov.urfs_no_mapa, 0)} das exportações; os arcos do mapa, ${pc(cov.arcos, 0)}. O país fica na borda do mapa, só na <b>direção</b> geográfica aproximada.</p>
      <h3 class="cx-h3">Maiores rotas URF → país ${OF}</h3>
      ${bars(list.map(([a, v]) => [a, v]), cov.total, (a) => list.find((x) => x[0] === a)?.[2] || a)}
      <h3 class="cx-h3">URFs no mapa <small class="muted">(passe o mouse para destacar)</small></h3>
      ${bars(urfs.map(([u, U]) => [u, U.total[k]]), cov.total, (u) => `${r.urfs[u].nome} · ${r.urfs[u].via}`, { click: true })}
      <div class="cp-foot">Rotas pela base NCM do ComexStat (URF de embarque × via × país). A URF é onde a mercadoria foi desembaraçada para
      sair, não onde foi produzida. Petróleo das plataformas aparece em URFs do RJ (Campos, Niterói).</div></div>`;
    el.querySelector(".cx-switch input").onchange = (ev) => { st.on = ev.target.checked; app.requestDraw(); app.hash.update(); };
    el.querySelectorAll(".cx-bars li.clk").forEach((li) => {
      li.onmouseenter = () => { st.hl = li.dataset.k; app.requestDraw(); };
      li.onmouseleave = () => { st.hl = null; app.requestDraw(); };
      li.onclick = () => { const U = r.urfs[li.dataset.k]; st.on = true; app.flyTo(U.x, U.y, app.cam.scale); app.requestDraw(); render(); };
    });
  }

  // --- doca -----------------------------------------------------------------------------------------------------------
  function render() {
    if (!open || !dockEl) return;
    dockEl.innerHTML = `<div class="cx-root"><div class="dd-top">
        <div class="dd-title">${icon("t-trade", "🚢", { size: 15 })}<span>Comércio exterior</span>
          <button class="icon-btn dd-close" aria-label="Fechar o painel de comércio" title="Fechar (Esc)">${icon("close", "✕", { size: 11 })}</button></div>
        <div class="yr-tabs dd-tabs" role="tablist">${TABS.map((t) => `<button role="tab" data-t="${t.id}" aria-selected="${t.id === tab}">${t.name}</button>`).join("")}</div>
      </div><div class="dd-body" role="tabpanel"></div></div>`;
    dockEl.querySelector(".dd-close").onclick = close;
    dockEl.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => { tab = b.dataset.t; render(); app.hash.update(); }));
    const body = dockEl.querySelector(".dd-body");
    if (!st.data || !model) { body.innerHTML = `<p class="dd-hint">Carregando o comércio exterior…</p>`; return; }
    try {
      ({ mun: renderMun, brasil: renderBrasil, rotas: renderRotas })[tab](body);
    } catch (err) {
      console.error("comex: falha ao desenhar", tab, err);
      body.innerHTML = `<p class="dd-hint">Não foi possível montar esta aba (${esc(String(err.message || err))}).</p>`;
    }
    body.querySelectorAll(".cx-seg").forEach((s) => s.querySelectorAll("button").forEach((b) => (b.onclick = () => {
      if (s.dataset.seg === "period") { st.period = b.dataset.v; app.requestDraw(); } else flow = b.dataset.v;
      render();
    })));
    highlight();
  }

  async function show(t) {
    if (t) tab = t;
    if (app.dados?.ctx && document.body.classList.contains("dd-open")) app.dados.close();
    open = true;
    dockEl = app.ui.dock("right", { width: 430, label: "Comércio exterior" });
    btn?.setAttribute("aria-expanded", "true");
    btn?.classList.add("active");
    render();
    try {
      await ensure();
    } catch (err) {
      console.warn("comex:", err);
      app.ui.toast?.("Os dados de comércio exterior não estão neste build.");
    }
    render();
    app.hash.update();
  }
  function close() {
    if (!open) return;
    open = false;
    if (myHl && app.state.highlight === myHl) app.setHighlight(null);
    myHl = null;
    if (dockEl?.querySelector(".cx-root")) app.ui.undock("right");
    btn?.setAttribute("aria-expanded", "false");
    btn?.classList.remove("active");
    app.hash.update();
  }

  app.on("mapclick", (ev) => {
    if (!isMine() || !model || tab !== "mun" || app.mode) return false;
    const m = model.atCell(ev.cell)[0];
    if (!m) return false;
    if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
    geo = m.geoid;
    render();
    app.hash.update();
    return true;
  });
  app.on("escape", () => { if (!isMine()) return false; close(); return true; });

  app.hash.register("comex", {
    get() {
      if (!isMine()) return null;
      return tab === "mun" && geo ? `mun.${geo}` : tab;
    },
    set(v) {
      if (!v) { close(); return; }
      const [t, g] = v.split(".");
      tab = TABS.some((x) => x.id === t) ? t : "brasil";
      if (g) geo = g;
      show();
    },
  });
  app.comex = { open: show, close, state: st };
}
