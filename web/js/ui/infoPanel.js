// Shared building blocks for the city and state panels (both render into #city-panel).
import { compact, dollars, esc, int, money, pct, yieldValue } from "../format.js";
import { icon, glyph } from "./icon.js";

// Industry → a "district" glyph: SVG icons i-<key> from icons.js; these emoji are only the fallback.
export const DISTRICT_ICON = {
  agriculture: "🌾", mining: "⛏️", construction: "🏗️", manufacturing: "🏭", wholesale: "📦", retail: "🛍️",
  transportation: "🚢", utilities: "⚡", information: "📡", finance: "🏦", real_estate: "🏘️", professional: "🔬",
  management: "🏢", admin: "🗂️", education: "🎓", health: "🏥", arts: "🎭", accommodation: "🍽️", other: "🔧",
  public_admin: "🏛️",
};

const panelEl = () => document.getElementById("city-panel");

// Yield tiles; `ranks` (optional) adds "#3 of 49" under each.
export function yieldGrid(nation, yields, ranks = null, rankOf = 0) {
  return nation.yields
    .map((y) => {
      const v = yields?.[y.key];
      const r = ranks?.[y.key];
      const label = y.key === "gold" ? "PIB" : y.label; // os outros contam empregos formais (o título da seção diz)
      return `<div class="yield-tile" title="${esc(y.label)}: ${esc(y.description || "")}">
        <div class="ico" style="color:${esc(y.color)}">${glyph(y, 20)}</div>
        <div class="val" style="color:${esc(y.color)}">${yieldValue(y, v)}</div>
        <div class="lbl">${esc(label)}</div>
        ${r ? `<div class="rank" title="Posição entre as ${rankOf} unidades da federação (1 = maior)">${r}º de ${rankOf}</div>` : ""}</div>`;
    })
    .join("");
}

// One "value ▲ US value" row. higherIsGood: true / false / null (neutral).
export function statRow(ic, fallback, label, v, nv, fmt, higherIsGood) {
  let cmp = "";
  if (v != null && nv != null && nv !== 0) {
    const ratio = v / nv;
    const cls = Math.abs(ratio - 1) < 0.03 || higherIsGood == null ? "" : (higherIsGood ? ratio >= 1 : ratio <= 1) ? "good" : "bad";
    // Até 3% do valor do Brasil conta como igual: sem seta e sem cor.
    const arrow = Math.abs(ratio - 1) < 0.03 ? "≈" : ratio > 1 ? "▲" : "▼";
    cmp = `<span class="cmp ${cls}">${arrow} BR ${fmt(nv)}</span>`;
  }
  return `<div class="stat-row"><span class="sl">${icon(ic, fallback, { size: 14 })}${esc(label)}</span><span><b>${fmt(v)}</b>${cmp}</span></div>`;
}

export function amenities(o, n) {
  const pc = (x) => (x?.gdp_per_capita != null ? x.gdp_per_capita : x?.gdp != null && x?.population ? x.gdp / x.population : null);
  const f3 = (x) => (x == null ? "–" : x.toFixed(3).replace(".", ","));
  return `
    ${statRow("l-income", "💵", "PIB por habitante", pc(o), pc(n), dollars, true)}
    ${statRow("l-income", "💼", "Rendimento do trabalho (2022)", o.work_income, n.work_income, dollars, true)}
    ${statRow("unemployment", "😐", "Desocupação (2022)", o.unemployment, n.unemployment_censo2022 ?? n.unemployment, (x) => pct(x), false)}
    ${statRow("l-bachelors", "🎓", "Ensino superior (2022)", o.bachelors, n.bachelors, (x) => pct(x), true)}
    ${statRow("l-bachelors", "📈", "IDHM (2010)", o.idhm, n.idhm, f3, true)}`;
}

// Empregos formais por setor (RAIS), com especialização em relação ao Brasil. limit = máximo de linhas (0 = todas).
export function jobsByIndustry(o, nation, limit = 0) {
  const n = nation.nation;
  const total = o.formal_jobs || Object.values(o.jobs || {}).reduce((a, b) => a + b, 0) || 1;
  const nTotal = n.formal_jobs || Object.values(n.jobs || {}).reduce((a, b) => a + b, 0) || 1;
  let rows = Object.entries(o.jobs || {}).filter(([, v]) => v > 0).sort((a, b) => b[1] - a[1]);
  if (limit) rows = rows.slice(0, limit);
  if (!rows.length) return `<p class="muted">Sem dados de emprego formal.</p>`;
  const maxShare = rows[0][1] / total;
  const f1 = (x) => x.toFixed(1).replace(".", ",");
  return `<div class="muted" style="margin-bottom:6px">${int(total)} vínculos formais${o.jobs_year ? ` em 31/12/${o.jobs_year}` : ""}</div>` + rows
    .map(([k, v]) => {
      const share = v / total;
      const nShare = (n.jobs?.[k] || 0) / nTotal;
      const lq = nShare > 0 ? share / nShare : 1;
      const tip = `A parcela de empregos deste setor é ${f1(lq)}× a do Brasil`;
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${f1(lq)}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${f1(lq)}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${icon(`i-${k}`, DISTRICT_ICON[k] || "•")}</span>
        <span>${esc(nation.industries?.[k] || k)}${badge}</span><span class="n">${compact(v)} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
}

// Valor adicionado por setor, com a especialização em relação ao Brasil ("×N" = N vezes a participação nacional).
export function industries(o, nation, limit = 0) {
  const n = nation.nation;
  const keys = ["agriculture", "industry", "services", "government"];
  const ICON = { agriculture: ["i-agriculture", "🌾"], industry: ["i-manufacturing", "🏭"], services: ["i-retail", "🏪"], government: ["i-public_admin", "🏛️"] };
  const g = o.gdp_by_industry || {}, ng = n.gdp_by_industry || {};
  const tot = keys.reduce((a, k) => a + (g[k] || 0), 0), ntot = keys.reduce((a, k) => a + (ng[k] || 0), 0);
  if (!tot) return `<p class="muted">Sem dados por setor.</p>`;
  let rows = keys.map((k) => [k, g[k] || 0]).sort((a, b) => b[1] - a[1]);
  if (limit) rows = rows.slice(0, limit);
  const maxShare = rows[0][1] / tot;
  return rows
    .map(([k, v]) => {
      const share = v / tot;
      const nShare = ntot ? (ng[k] || 0) / ntot : 0;
      const lq = nShare > 0 ? share / nShare : 1;
      const tip = `A participação deste setor é ${lq.toFixed(1).replace(".", ",")}× a participação no Brasil`;
      const badge = lq >= 1.3 ? `<span class="lq hi" title="${tip}">×${lq.toFixed(1).replace(".", ",")}</span>`
        : lq <= 0.6 ? `<span class="lq lo" title="${tip}">×${lq.toFixed(1).replace(".", ",")}</span>` : "";
      return `<div class="ind"><span aria-hidden="true">${icon(ICON[k][0], ICON[k][1])}</span>
        <span>${esc(nation.gdp_industries?.[k] || k)}${badge}</span><span class="n">${money(v)} · ${pct(share, 0)}</span>
        <div class="bar"><i style="width:${(share / maxShare) * 100}%;background:${lq >= 1.3 ? "#9fd76a" : "#c9a45c"}"></i></div></div>`;
    })
    .join("");
}

export const gdpRow = (o) =>
  o.gdp != null
    ? `<div class="stat-row"><span class="sl">${icon("y-gold", "💰", { size: 14 })}PIB${o.gdp_year ? ` (${o.gdp_year})` : ""}</span><span><b>${money(o.gdp)}</b></span></div>`
    : "";

// " · ▲ 3.4% since 2021" from growth / growth_years (cities and states), compared with the U.S. in the tooltip.
// Empty when growth is missing (null means "not measured", never zero).
export function growthSpan(o, n = null) {
  if (!Number.isFinite(o?.growth)) return "";
  const yrs = Array.isArray(o.growth_years) && o.growth_years.length === 2 ? o.growth_years : null;
  const p = (g) => `${g >= 0 ? "+" : "−"}${Math.abs(g * 100).toFixed(1)}%`;
  const period = yrs ? `${yrs[0]}–${yrs[1]}` : "nos últimos anos";
  const us = Number.isFinite(n?.growth) ? ` (Brasil ${p(n.growth)})` : "";
  const tip = `Variação da população ${period}: ${p(o.growth)}${us}`;
  const cls = o.growth >= 0 ? "good" : "bad";
  return ` · <span class="growth ${cls}" title="${esc(tip)}">${o.growth >= 0 ? "▲" : "▼"} ${Math.abs(o.growth * 100).toFixed(1)}%${
    yrs ? ` <span class="since">desde ${yrs[0]}</span>` : ""}</span>`;
}

export const popLine = (o, extra = "") =>
  `<div class="cp-pop">${icon("pop", "👥", { size: 16 })} <b>${int(o.population)}</b> habitantes${
    o.municipalities > 1 ? ` · ${o.municipalities} municípios` : ""}${o.employed != null ? ` · ${int(o.employed)} ocupados (2022)` : ""}${extra}</div>`;

/**
 * Fill and show the panel.
 * spec: {kind: "city"|"state", stripe, title, sub, headExtra, sections: [{title, html}], foot, onClose, onPedia, wire(panel)}
 */
export function showPanel(spec) {
  const panel = panelEl();
  panel.dataset.kind = spec.kind;
  panel.setAttribute("aria-label", `${spec.kind === "state" ? "Estado" : "Cidade"}: ${spec.title}`);
  panel.innerHTML = `
    <div class="sheet-grip" aria-hidden="true"></div>
    <div class="cp-head">
      <div class="stripe" style="background:${spec.stripe}"></div>
      <button class="icon-btn cp-close" aria-label="Fechar painel (Esc)" title="Fechar (Esc)">${icon("close", "✕", { size: 13 })}</button>
      <div class="cp-kind">${spec.kind === "state" ? "Estado" : "Cidade"}</div>
      <h2 class="cp-name">${spec.titleHtml ?? esc(spec.title)}</h2>
      ${spec.sub ? `<div class="cp-full">${spec.sub}</div>` : ""}
      ${spec.headExtra || ""}
    </div>
    ${spec.sections.filter(Boolean).map((s) => `<section class="cp-section"><h3>${s.title}</h3>${s.html}</section>`).join("")}
    <div class="cp-foot">${spec.foot || ""} <a href="#" data-pedia>Almanaque ›</a></div>`;
  panel.hidden = false;
  panel.scrollTop = 0;
  panel.classList.remove("dragging-sheet");
  panel.style.transform = "";
  document.body.classList.add("panel-open");
  panel.querySelector(".cp-close").onclick = spec.onClose;
  panel.querySelector("[data-pedia]").onclick = (e) => {
    e.preventDefault();
    spec.onPedia?.();
  };
  spec.wire?.(panel);
}

export function hidePanel() {
  const panel = panelEl();
  panel.hidden = true;
  panel.innerHTML = "";
  delete panel.dataset.kind;
  document.body.classList.remove("panel-open");
}

// Bottom-sheet swipe-down to close (mobile). Installed once.
export function installSheetSwipe(onClose) {
  const panel = panelEl();
  let start = null;
  panel.addEventListener("pointerdown", (e) => {
    if (e.pointerType === "mouse" || !matchMedia("(max-width: 700px)").matches) return;
    // Only from the grip/head, or anywhere while the sheet is scrolled to the top.
    const fromHead = e.target.closest(".sheet-grip, .cp-head");
    if (!fromHead && panel.scrollTop > 0) return;
    if (e.target.closest("button, a, input")) return;
    start = { y: e.clientY, id: e.pointerId, dy: 0, head: !!fromHead };
  });
  panel.addEventListener("pointermove", (e) => {
    if (!start || e.pointerId !== start.id) return;
    start.dy = Math.max(0, e.clientY - start.y);
    if (start.dy > 6 && (start.head || panel.scrollTop <= 0)) {
      panel.classList.add("dragging-sheet");
      panel.style.transform = `translateY(${start.dy}px)`;
    }
  });
  const end = (e) => {
    if (!start || e.pointerId !== start.id) return;
    const dy = start.dy;
    start = null;
    panel.classList.remove("dragging-sheet");
    panel.style.transform = "";
    if (dy > 80) onClose();
  };
  panel.addEventListener("pointerup", end);
  panel.addEventListener("pointercancel", end);
}
