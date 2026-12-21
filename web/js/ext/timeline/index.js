// Linha do tempo: o PIB dos Municípios ano a ano (2002–2023, em reais de 2025 pelo IPCA).
// Um botão no topo abre um painel com um controle deslizante de anos. O mapa recebe uma lente montada na hora
// (PIB per capita do ano ou crescimento desde o primeiro ano) e os estandartes das cidades passam a mostrar a
// população, o PIB e os setores daquele ano. Fechar o painel devolve os números originais (2021, nominais).
// Dados: data/timeseries.json (pipeline_br/analysis_br.py).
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

  function lensFor(k) {
    const size = app.w.grid.size;
    const values = new Array(size).fill(null);
    const y = ts.years[k];
    const cur = ts.pibpc[k], first = ts.pibpc[0];
    ts.cells.forEach((cell, j) => {
      const v = cur[j];
      if (v == null) return;
      if (metric === "pibpc") values[cell] = v;
      else if (first[j] > 0) values[cell] = v / first[j] - 1;
    });
    const base = {
      id: `${PREFIX}${metric}:${y}`, group: "analysis", source: "ibge_pib_serie", values, higher_is: "good",
    };
    if (metric === "pibpc") {
      return { ...base, name: `PIB per capita ${y}`, icon: "l-income", emoji: "💵", unit: `R$ de ${ts.price_year} por habitante`,
        format: "usd", scale: "log", domain: ts.domain.pibpc, ramp: RAMP_PC,
        description: `PIB de ${y} dividido pela população, somando os municípios de cada hex, em reais de ${ts.price_year} (IPCA). A escala é a mesma em todos os anos, para comparar.`,
        note: "PIB por habitante não é renda: mede onde a produção acontece." };
    }
    return { ...base, name: `Crescimento ${ts.years[0]}–${y}`, icon: "l-income", emoji: "📈", unit: `desde ${ts.years[0]}`,
      format: "pct", scale: "linear", domain: ts.domain.growth, ramp: RAMP_GR,
      description: `Variação real do PIB per capita entre ${ts.years[0]} e ${y}, em reais de ${ts.price_year} (IPCA).` };
  }

  function render() {
    const k = yi, y = ts.years[k], n = ts.nation;
    const pib = n.pib[k] * 1e6, pop = n.pop[k];
    const pcs = n.pib.map((v, i) => (v * 1e6) / n.pop[i]);
    const ch = pcs[k] / pcs[0] - 1;
    const noSectors = y > ts.last_sectors;
    panel.innerHTML = `
      <div class="tl-head">
        <div class="tl-title">${icon("layers", "⏳", { size: 15 })}<span>Linha do tempo · PIB dos Municípios</span></div>
        <button class="icon-btn tl-close" aria-label="Fechar a linha do tempo" title="Fechar">${icon("close", "✕", { size: 11 })}</button>
      </div>
      <div class="tl-row">
        <button class="tl-play btn btn-icon" aria-label="${timer ? "Pausar" : "Animar os anos"}" title="${timer ? "Pausar" : "Animar"}">${timer ? "❚❚" : "▶"}</button>
        <div class="tl-year">${y}</div>
        <div class="tl-seg" role="group" aria-label="Medida">
          <button data-m="pibpc" aria-pressed="${metric === "pibpc"}">PIB per capita</button>
          <button data-m="growth" aria-pressed="${metric === "growth"}">Crescimento desde ${ts.years[0]}</button>
        </div>
      </div>
      <input class="tl-range" type="range" min="0" max="${ts.years.length - 1}" step="1" value="${k}" aria-label="Ano">
      <div class="tl-ticks"><span>${ts.years[0]}</span><span>${ts.years[Math.floor((ts.years.length - 1) / 2)]}</span><span>${ts.years.at(-1)}</span></div>
      <div class="tl-stats">
        <div><span>PIB do Brasil</span><b>${money(pib)}</b></div>
        <div><span>Habitantes</span><b>${compact(pop)}</b></div>
        <div><span>PIB per capita</span><b>${money(pcs[k])}</b><small class="${ch >= 0 ? "good" : "bad"}">${k ? `${ch >= 0 ? "+" : ""}${pct(ch)} desde ${ts.years[0]}` : ""}</small></div>
      </div>
      ${sparkline(pcs, k)}
      <p class="tl-note">Reais de ${ts.price_year}, corrigidos pelo IPCA (não é crescimento em volume). Os estandartes mostram a população e o PIB de ${y}${
        noSectors ? `; os setores só existem até ${ts.last_sectors}` : ""}.</p>`;
    panel.querySelector(".tl-close").onclick = close;
    panel.querySelector(".tl-range").oninput = (e) => go(+e.target.value);
    panel.querySelector(".tl-play").onclick = togglePlay;
    panel.querySelectorAll("[data-m]").forEach((b) => (b.onclick = () => { metric = b.dataset.m; go(yi); }));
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
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.timeline = { open: start, close, go: (y) => ts && go(ts.years.indexOf(y)), get year() { return ts?.years[yi]; } };
}
