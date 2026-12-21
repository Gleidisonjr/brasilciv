// Linha do tempo: o PIB dos Municípios ano a ano (2002–2023, em reais de 2025 pelo IPCA).
// Um botão no topo abre um painel com um controle deslizante de anos. O mapa recebe uma lente montada na hora
// (PIB per capita do ano ou crescimento desde o primeiro ano) e os estandartes das cidades passam a mostrar a
// população, o PIB e os setores daquele ano. Fechar o painel devolve os números originais (2021, nominais).
// Dados: data/timeseries.json (pipeline_br/analysis_br.py). Sem lista fixa de séries: toda matriz [ano][hex] alinhada
// a "cells" vira uma medida do mapa (nível e crescimento), e toda série anual de nation/states/cities aparece no
// gráfico (do Brasil, ou do estado / da cidade selecionada). Rótulos opcionais em timeseries.json "labels".
import { esc, compact, int, pct } from "../../format.js";
import { icon } from "../../ui/icon.js";

const CSS_HREF = new URL("../../../css/timeline.css", import.meta.url).href;
const RAMP_PC = ["#3a1c0b", "#7a4413", "#b8781f", "#e3b23c", "#f6e27f", "#fffbe0"];
const RAMP_GR = ["#5e1742", "#a83f5f", "#d9836b", "#f2d0a0", "#9fd38a", "#2f9e5b"];
const PREFIX = "tl:";

function injectCss() {
  if (document.getElementById("timeline-css")) return;
  const l = document.createElement("link");
  l.id = "timeline-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

const money = (n) => (n == null || !Number.isFinite(n) ? "–" : "R$ " + compact(n));

function sparkline(values, k) {
  const v = values.map((x) => (Number.isFinite(x) ? x : null));
  const ok = v.filter((x) => x != null);
  if (ok.length < 2) return "";
  const lo = Math.min(...ok), hi = Math.max(...ok), W = 240, H = 40;
  const X = (i) => (i / (v.length - 1)) * W, Y = (x) => H - 4 - ((x - lo) / (hi - lo || 1)) * (H - 8);
  const d = v.map((x, i) => (x == null ? "" : `${i && v[i - 1] != null ? "L" : "M"}${X(i).toFixed(1)},${Y(x).toFixed(1)}`)).join("");
  return `<svg class="tl-spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" aria-hidden="true">
    <path d="${d}" fill="none" stroke="#ecd08e" stroke-width="1.6"/>
    ${v[k] != null ? `<circle cx="${X(k).toFixed(1)}" cy="${Y(v[k]).toFixed(1)}" r="3.2" fill="#ecd08e" stroke="#120d06"/>` : ""}</svg>`;
}

export function install(app) {
  injectCss();
  const panel = document.createElement("div");
  panel.id = "timeline-panel";
  panel.className = "panel tl-panel";
  panel.hidden = true;
  panel.setAttribute("role", "dialog");
  panel.setAttribute("aria-label", "Linha do tempo do PIB dos Municípios");
  document.body.appendChild(panel);

  let ts = null, yi = 0, metric = "pibpc", timer = null, saved = null, open = false;
  const btn = app.ui.addTopButton({
    id: "btn-timeline", icon: "⏳", label: "Linha do tempo",
    title: "Linha do tempo: o PIB de cada município de 2002 a 2023, em reais de 2025",
    onClick: () => (open ? close() : start()),
  });

  // Números originais das cidades, estados e do país (para restaurar ao fechar).
  function snapshot() {
    const keep = (o) => ({ o, population: o.population, gdp: o.gdp, yields: { ...o.yields } });
    return [...(app.data.cities || []).map(keep), ...(app.data.states || []).map(keep)];
  }
  function restore() {
    for (const s of saved || []) {
      s.o.population = s.population;
      s.o.gdp = s.gdp;
      s.o.yields = s.yields;
    }
    saved = null;
  }
  function setNumbers(o, row, k) {
    if (!o || !row) return;
    const m = (a) => (a?.[k] == null ? null : a[k] * 1e6);
    o.population = row.pop[k];
    o.gdp = m(row.pib);
    o.yields = { food: m(row.agro), production: m(row.ind), gold: m(row.pib), science: m(row.serv), culture: m(row.adm) };
  }

  // --- medidas do mapa (matrizes por hex) e séries anuais (Brasil, estados, cidades) ---------------------------
  const LABELS = { pibpc: "PIB per capita", pib: "PIB", pop: "População", agro: "Agropecuária", ind: "Indústria", serv: "Serviços",
    adm: "Administração pública", impostos: "Impostos" };
  const label = (k) => ts?.labels?.[k] || LABELS[k] || k;
  const isMoney = (k) => k !== "pop" && !/pop|hab|_n$|count|qtd/.test(k) && (ts.units?.[k] || ts.units?.pib || "").includes("reais");
  function cellKeys() {
    const n = ts.cells.length, Y = ts.years.length;
    return Object.keys(ts).filter((k) => Array.isArray(ts[k]) && ts[k].length === Y && Array.isArray(ts[k][0]) && ts[k][0].length === n);
  }
  const domCache = new Map();
  function domainOf(key, growth) {
    const id = `${key}:${growth ? "g" : "v"}`;
    if (key === "pibpc" && ts.domain?.[growth ? "growth" : "pibpc"]) return ts.domain[growth ? "growth" : "pibpc"];
    if (ts.domain?.[growth ? `${key}_growth` : key]) return ts.domain[growth ? `${key}_growth` : key];
    if (domCache.has(id)) return domCache.get(id);
    const all = [];
    const M = ts[key], first = M[0];
    for (let y = 0; y < M.length; y++) for (let j = 0; j < M[y].length; j++) {
      const v = M[y][j];
      if (v == null || !Number.isFinite(v)) continue;
      if (growth) { if (first[j] > 0) all.push(v / first[j] - 1); } else all.push(v);
    }
    all.sort((a, b) => a - b);
    const q = (p) => all[Math.min(all.length - 1, Math.floor(p * (all.length - 1)))];
    const d = all.length ? [q(0.02), q(0.98)] : [0, 1];
    if (!(d[1] > d[0])) d[1] = d[0] + 1;
    domCache.set(id, d);
    return d;
  }

  function lensFor(k) {
    const size = app.w.grid.size;
    const values = new Array(size).fill(null);
    const y = ts.years[k];
    const growth = metric === "growth" || metric.endsWith(":growth");
    const key = metric === "growth" || metric === "pibpc" ? "pibpc" : metric.replace(/:growth$/, "");
    const M = ts[key] || ts.pibpc;
    const cur = M[k], first = M[0];
    ts.cells.forEach((cell, j) => {
      const v = cur[j];
      if (v == null) return;
      if (!growth) values[cell] = v;
      else if (first[j] > 0) values[cell] = v / first[j] - 1;
    });
    const base = {
      id: `${PREFIX}${metric}:${y}`, group: "analysis", source: ts.sources?.[0] || "ibge_pib_serie", values, higher_is: "good",
    };
    if (key === "pibpc" && !growth) {
      return { ...base, name: `PIB per capita ${y}`, icon: "l-income", emoji: "💵", unit: `R$ de ${ts.price_year} por habitante`,
        format: "usd", scale: "log", domain: ts.domain.pibpc, ramp: RAMP_PC,
        description: `PIB de ${y} dividido pela população, somando os municípios de cada hex, em reais de ${ts.price_year} (IPCA). A escala é a mesma em todos os anos, para comparar.`,
        note: "PIB por habitante não é renda: mede onde a produção acontece." };
    }
    if (growth) {
      return { ...base, name: `${key === "pibpc" ? "Crescimento" : `${label(key)}: variação`} ${ts.years[0]}–${y}`, icon: "l-income", emoji: "📈", unit: `desde ${ts.years[0]}`,
        format: "pct", scale: "linear", domain: domainOf(key, true), ramp: RAMP_GR,
        description: `Variação ${key === "pibpc" ? "real do PIB per capita" : `de ${label(key)}`} entre ${ts.years[0]} e ${y}${key === "pibpc" ? `, em reais de ${ts.price_year} (IPCA)` : ""}.` };
    }
    const d = domainOf(key, false);
    const money = isMoney(key);
    return { ...base, name: `${label(key)} ${y}`, icon: "l-income", emoji: "📊", unit: ts.units?.[key] || "",
      format: money ? "usd" : "float", scale: d[0] > 0 && d[1] / d[0] > 20 ? "log" : "linear", domain: d, ramp: RAMP_PC,
      description: `${label(key)} em ${y}, por hex${ts.units?.[key] ? ` (${ts.units[key]})` : ""}. A escala é a mesma em todos os anos.` };
  }

  // Séries anuais de um registro {pop: [...], pib: [...], ...}: as que têm um valor por ano, mais o PIB per capita.
  function seriesOf(row) {
    if (!row) return [];
    const Y = ts.years.length;
    const keys = Object.keys(row).filter((k) => Array.isArray(row[k]) && row[k].length === Y && row[k].some((v) => v != null));
    const out = keys.map((k) => ({ key: k, name: label(k), values: row[k], money: isMoney(k), scale: isMoney(k) ? 1e6 : 1 }));
    if (row.pib && row.pop) {
      out.unshift({ key: "pibpc", name: "PIB per capita", money: true, scale: 1,
        values: row.pib.map((v, i) => (v == null || !row.pop[i] ? null : (v * 1e6) / row.pop[i])) });
    }
    return out;
  }
  // O Brasil, ou o estado / a cidade selecionada, se a série tiver dados dela.
  function scope() {
    const c = app.state.selectedCity, si = app.state.selectedState;
    if (c && ts.cities?.[c.id]) return { name: c.name, row: ts.cities[c.id] };
    if (si != null) {
      const st = app.data.states?.[si] || app.w.raw.states[si];
      if (st && ts.states?.[st.abbr]) return { name: st.name || st.abbr, row: ts.states[st.abbr] };
    }
    return { name: "Brasil", row: ts.nation };
  }
  let seriesKey = "pibpc";

  function metricButtons() {
    const ks = cellKeys();
    const out = [];
    for (const key of ks) {
      if (key === "pibpc") {
        out.push(["pibpc", "PIB per capita"], ["growth", `Crescimento desde ${ts.years[0]}`]);
      } else out.push([key, label(key)], [`${key}:growth`, `${label(key)}: variação`]);
    }
    return out;
  }

  function render() {
    const k = yi, y = ts.years[k], n = ts.nation;
    const pib = n.pib[k] * 1e6, pop = n.pop[k];
    const pcs = n.pib.map((v, i) => (v * 1e6) / n.pop[i]);
    const ch = pcs[k] / pcs[0] - 1;
    const noSectors = y > ts.last_sectors;
    const mb = metricButtons();
    const sc = scope();
    const series = seriesOf(sc.row);
    const cur = series.find((x) => x.key === seriesKey) || series[0];
    if (cur) seriesKey = cur.key;
    const fmt = (s2, v) => (v == null || !Number.isFinite(v) ? "–" : s2.money ? money(v * s2.scale) : compact(v * s2.scale));
    // Ano sem dado (ex.: os setores depois de last_sectors): mostra o último ano anterior que tem.
    let sk = k;
    while (cur && sk > 0 && cur.values[sk] == null) sk--;
    const sv = cur?.values[sk], s0 = cur?.values.find((v) => v != null);
    const sch = cur && sv != null && s0 ? sv / s0 - 1 : null;
    panel.innerHTML = `
      <div class="tl-head">
        <div class="tl-title">${icon("layers", "⏳", { size: 15 })}<span>Linha do tempo · PIB dos Municípios</span></div>
        <button class="icon-btn tl-close" aria-label="Fechar a linha do tempo" title="Fechar">${icon("close", "✕", { size: 11 })}</button>
      </div>
      <div class="tl-row">
        <button class="tl-play btn btn-icon" aria-label="${timer ? "Pausar" : "Animar os anos"}" title="${timer ? "Pausar" : "Animar"}">${timer ? "❚❚" : "▶"}</button>
        <div class="tl-year">${y}</div>
        <div class="tl-seg" role="group" aria-label="Medida do mapa">
          ${mb.map(([id, nm]) => `<button data-m="${esc(id)}" aria-pressed="${metric === id}">${esc(nm)}</button>`).join("")}
        </div>
      </div>
      <input class="tl-range" type="range" min="0" max="${ts.years.length - 1}" step="1" value="${k}" aria-label="Ano">
      <div class="tl-ticks"><span>${ts.years[0]}</span><span>${ts.years[Math.floor((ts.years.length - 1) / 2)]}</span><span>${ts.years.at(-1)}</span></div>
      <div class="tl-stats">
        <div><span>PIB do Brasil</span><b>${money(pib)}</b></div>
        <div><span>Habitantes</span><b>${compact(pop)}</b></div>
        <div><span>PIB per capita</span><b>${money(pcs[k])}</b><small class="${ch >= 0 ? "good" : "bad"}">${k ? `${ch >= 0 ? "+" : ""}${pct(ch)} desde ${ts.years[0]}` : ""}</small></div>
      </div>
      ${series.length ? `<div class="tl-series">
        <label class="tl-sl"><span>Série · ${esc(sc.name)}</span>
          <select class="tl-sel" aria-label="Série do gráfico">${series.map((x) => `<option value="${esc(x.key)}" ${x.key === seriesKey ? "selected" : ""}>${esc(x.name)}</option>`).join("")}</select></label>
        <div class="tl-sv"><b>${fmt(cur, sv)}${sk !== k && sv != null ? ` <small class="muted">(${ts.years[sk]})</small>` : ""}</b>${sch != null && sk ? `<small class="${sch >= 0 ? "good" : "bad"}">${sch >= 0 ? "+" : ""}${pct(sch)} de ${ts.years[cur.values.indexOf(s0)]} a ${ts.years[sk]}</small>` : ""}</div>
      </div>` : ""}
      ${cur ? sparkline(cur.values, k) : sparkline(pcs, k)}
      <p class="tl-note">Reais de ${ts.price_year}, corrigidos pelo IPCA (não é crescimento em volume). Os estandartes mostram a população e o PIB de ${y}${
        noSectors ? `; os setores só existem até ${ts.last_sectors}` : ""}. Selecione um estado ou uma cidade para ver a série dele.</p>`;
    panel.querySelector(".tl-close").onclick = close;
    panel.querySelector(".tl-range").oninput = (e) => go(+e.target.value);
    panel.querySelector(".tl-play").onclick = togglePlay;
    panel.querySelectorAll("[data-m]").forEach((b) => (b.onclick = () => { metric = b.dataset.m; go(yi); }));
    const sel = panel.querySelector(".tl-sel");
    if (sel) sel.onchange = () => { seriesKey = sel.value; render(); };
  }

  function go(k) {
    yi = Math.max(0, Math.min(ts.years.length - 1, k));
    for (const c of app.data.cities || []) setNumbers(c, ts.cities[c.id], yi);
    for (const s of app.data.states || []) setNumbers(s, ts.states[s.abbr], yi);
    app.setLens(lensFor(yi));
    app.invalidate();
    render();
    const r = panel.querySelector(".tl-range");
    if (r && document.activeElement !== r) r.value = String(yi);
  }

  function togglePlay() {
    if (timer) {
      clearInterval(timer);
      timer = null;
    } else {
      if (yi >= ts.years.length - 1) yi = -1;
      timer = setInterval(() => {
        if (yi >= ts.years.length - 1) return togglePlay();
        go(yi + 1);
      }, 900);
    }
    render();
  }

  async function start() {
    ts = ts || (await app.loadData("timeseries"));
    if (!ts) {
      app.ui.toast?.("A série histórica não está neste build.");
      return;
    }
    open = true;
    saved = saved || snapshot();
    panel.hidden = false;
    btn?.setAttribute("aria-expanded", "true");
    go(yi || ts.years.length - 1);
  }

  function close() {
    if (!open) return;
    open = false;
    if (timer) clearInterval(timer);
    timer = null;
    restore();
    panel.hidden = true;
    btn?.setAttribute("aria-expanded", "false");
    if (app.state.lens?.id?.startsWith(PREFIX)) app.setLens(null);
    app.invalidate();
  }

  // Outra lente escolhida (ou o terreno): a linha do tempo sai e devolve os números originais.
  app.on("lens", (l) => { if (open && !(l?.id || "").startsWith(PREFIX)) close(); });
  app.on("select", () => { if (open) render(); });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.timeline = { open: start, close, go: (y) => ts && go(ts.years.indexOf(y)), get year() { return ts?.years[yi]; } };
}
