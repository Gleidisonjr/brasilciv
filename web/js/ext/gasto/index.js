// Painel "Gasto e resultados": gasto das prefeituras em educação e saúde (SICONFI/DCA) ao lado de resultados
// (IDEB, mortalidade infantil, leitos). Só estatística descritiva: dispersão gasto × resultado dos municípios do
// mesmo porte, com as medianas do grupo marcadas (sem linha de tendência), e a ficha do município comparada com as
// medianas do grupo, da UF e do Brasil. Dados: data/gasto.json (pipeline_br/gasto_br.py). Metodologia:
// docs/metodologia/gasto.md.
import { esc, int, pct, popShort } from "../../format.js";

const CSS_HREF = new URL("../../../css/gasto.css", import.meta.url).href;
const HASH_KEY = "gasto";
const DOC_URL = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/gasto.md";
const PARES = { // eixo x (gasto) → resultados que fazem sentido ao lado
  educ_hab: ["ideb"], educ_aluno: ["ideb"], pct_educ: ["ideb"],
  saude_hab: ["mort_inf", "leitos_mil"], pct_saude: ["mort_inf", "leitos_mil"],
};
const LENTE = { educ_hab: "gasto_educ_hab", educ_aluno: "gasto_educ_aluno", pct_educ: "gasto_pct_educ", saude_hab: "gasto_saude_hab",
  pct_saude: "gasto_pct_saude", ideb: "ideb_2023", mort_inf: "mortalidade_infantil_2025", leitos_mil: "leitos_mil_hab" };
const QNOME = ["", "1º quartil (25% menores)", "2º quartil", "3º quartil", "4º quartil (25% maiores)"];

function injectCss() {
  if (document.getElementById("gasto-css")) return;
  const l = document.createElement("link");
  l.id = "gasto-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

const norm = (s) => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

function fmt(m, v) {
  if (v == null) return "–";
  if (m.format === "pct") return pct(v, 1);
  if (m.format === "money") return "R$ " + Math.round(v).toLocaleString("pt-BR");
  return v.toLocaleString("pt-BR", { maximumFractionDigits: 2 });
}

export function install(app) {
  injectCss();
  let open = false, dock = null, D = null, loading = null, sel = null, gx = "educ_hab", gy = "ideb", grp = null, highlight = null;
  let btn = null;

  btn = app.ui.addTopButton({
    id: "btn-gasto", icon: "💰", label: "Gasto",
    title: "Gasto público e resultados: educação e saúde nas prefeituras, comparadas com municípios do mesmo porte",
    onClick: () => (open ? close() : start()),
  });

  function load() {
    if (D) return Promise.resolve(D);
    loading ||= app.loadData("gasto").then((d) => {
      if (!d) throw new Error("data/gasto.json não carregou");
      const c = Object.fromEntries(d.columns.map((k, i) => [k, i]));
      d.ci = c;
      d.met = Object.fromEntries(d.metricas.map((m) => [m.key, m]));
      d.byGeo = new Map(d.rows.map((r) => [r[c.geoid], r]));
      d.grupoLabel = Object.fromEntries(d.grupos.map((g) => [g.id, g.label]));
      D = d;
      return d;
    });
    return loading;
  }

  function start(geo = sel) {
    open = true;
    dock = app.ui.dock("left", { width: 470, label: "Gasto e resultados" });
    dock.classList.add("gs-dock");
    btn?.classList.add("active");
    dock.innerHTML = `<p class="gs-lead">Carregando…</p>`;
    load().then(() => {
      if (geo && D.byGeo.has(geo)) pick(geo, { fly: true });
      else render();
    }).catch((e) => { if (dock) dock.innerHTML = `<p class="gs-lead gs-err">Não foi possível carregar os dados (${esc(e.message || e)}).</p>`; });
    app.hash.update();
  }

  function close() {
    open = false;
    clearHighlight();
    dock?.classList.remove("gs-dock");
    btn?.classList.remove("active");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  function clearHighlight() {
    if (highlight && app.state.highlight === highlight) app.setHighlight(null);
    highlight = null;
  }

  // geoid → hexes (world.json county), com a sede como reserva
  let cells = null;
  function cellIndex() {
    if (cells) return cells;
    cells = new Map();
    const { county, counties } = app.w.raw;
    if (county && counties) {
      for (let i = 0; i < county.length; i++) {
        const k = county[i];
        if (k < 0) continue;
        const g = counties[k]?.geoid;
        if (!g) continue;
        if (!cells.has(g)) cells.set(g, []);
        cells.get(g).push(i);
      }
    }
    return cells;
  }
  function geoAtCell(cell) {
    const k = app.w.raw.county?.[cell];
    return k == null || k < 0 ? null : app.w.raw.counties?.[k]?.geoid || null;
  }

  function pick(geo, { fly = false } = {}) {
    if (!D?.byGeo.has(geo)) return;
    sel = geo;
    grp = null;
    render();
    clearHighlight();
    const cs = cellIndex().get(geo) || [];
    if (cs.length) {
      highlight = { cells: new Set(cs), dimOthers: false, color: "#ffe08a" };
      app.setHighlight(highlight);
      if (fly) {
        const b = app.highlightBounds(highlight);
        if (b) {
          const pad = Math.max(app.w.grid.R * 10, (b.x1 - b.x0 + b.y1 - b.y0) * 0.5);
          app.fitBounds(b.x0 - pad, b.y0 - pad, b.x1 + pad, b.y1 + pad, { maxScale: 40 / app.w.grid.R, ms: 650 });
        }
      }
    }
    app.hash.update();
  }

  // --- painel ------------------------------------------------------------------------------------------------
  function render() {
    if (!dock || !D) return;
    const c = D.ci;
    const r = sel ? D.byGeo.get(sel) : null;
    const g = grp || (r ? r[c.grupo] : "5a20");
    const gastos = D.metricas.filter((m) => m.tipo === "gasto");
    if (!PARES[gx].includes(gy)) gy = PARES[gx][0];
    dock.innerHTML = `
      <div class="gs-head">
        <h2 class="gs-title"><span aria-hidden="true">💰</span> Gasto e resultados</h2>
        <button type="button" class="btn btn-icon gs-close" aria-label="Fechar" title="Fechar (Esc)">✕</button>
      </div>
      <p class="gs-lead">Quanto cada prefeitura gastou em <b>educação</b> e <b>saúde</b> (DCA ${D.ano_dca}, SICONFI) e, ao lado,
        resultados já publicados. Compare só com municípios do <b>mesmo porte</b>. É uma descrição: não mede eficiência nem causa.</p>
      <div class="gs-search">
        <input type="search" class="gs-input" placeholder="Buscar município" autocomplete="off" spellcheck="false" aria-label="Buscar município">
        <div class="gs-results" role="listbox" hidden></div>
      </div>
      <p class="gs-hint">${app.isMobile() ? "Toque" : "Clique"} num hex do mapa, num ponto do gráfico ou busque pelo nome.</p>
      <div class="gs-ctl">
        <label>Gasto <select class="gs-x">${gastos.map((m) => `<option value="${m.key}" ${m.key === gx ? "selected" : ""}>${esc(m.label)}</option>`).join("")}</select></label>
        <label>Resultado <select class="gs-y">${PARES[gx].map((k) => `<option value="${k}" ${k === gy ? "selected" : ""}>${esc(D.met[k].label)}</option>`).join("")}</select></label>
        <label>Porte <select class="gs-g">${D.grupos.map((x) => `<option value="${x.id}" ${x.id === g ? "selected" : ""}>${esc(x.label)}</option>`).join("")}</select></label>
      </div>
      <div class="gs-plot"></div>
      <div class="gs-ficha"></div>
      <p class="gs-fine"><b>Dado oficial:</b> despesa liquidada (SICONFI), receita corrente, matrículas (Censo Escolar ${D.totais.ano_matriculas}),
        IDEB, óbitos e nascidos (SIM/SINASC), leitos (CNES), população (IBGE). <b>Cálculo do projeto:</b> valores por habitante e por aluno,
        % da receita, medianas e quartis. <a href="${DOC_URL}" target="_blank" rel="noopener">Como cada conta é feita</a>.</p>`;
    dock.querySelector(".gs-close").onclick = close;
    dock.querySelector(".gs-x").onchange = (e) => { gx = e.target.value; render(); };
    dock.querySelector(".gs-y").onchange = (e) => { gy = e.target.value; render(); };
    dock.querySelector(".gs-g").onchange = (e) => { grp = e.target.value; render(); };
    wireSearch();
    plot(dock.querySelector(".gs-plot"), g);
    ficha(dock.querySelector(".gs-ficha"), r);
  }

  function wireSearch() {
    const input = dock.querySelector(".gs-input"), box = dock.querySelector(".gs-results");
    const c = D.ci;
    let res = [];
    const show = () => {
      const q = norm(input.value.trim());
      if (!q) { box.hidden = true; return; }
      res = D.rows.filter((r) => norm(r[c.name]).includes(q)).sort((a, b) => (norm(a[c.name]).startsWith(q) ? 0 : 1) - (norm(b[c.name]).startsWith(q) ? 0 : 1) || b[c.pop] - a[c.pop]).slice(0, 12);
      box.innerHTML = res.length ? res.map((r, i) => `<div class="gs-opt" role="option" data-i="${i}"><b>${esc(r[c.name])}</b> <span class="muted">· ${esc(r[c.uf])}</span><span class="gs-pop">${popShort(r[c.pop])}</span></div>`).join("")
        : `<div class="gs-opt muted">Nenhum município</div>`;
      box.hidden = false;
    };
    input.addEventListener("input", show);
    input.addEventListener("keydown", (e) => { if (e.key === "Enter" && res[0]) pick(res[0][c.geoid], { fly: true }); });
    box.addEventListener("click", (e) => {
      const o = e.target.closest("[data-i]");
      if (o) pick(res[+o.dataset.i][c.geoid], { fly: true });
    });
  }

  // --- dispersão gasto × resultado (SVG) ------------------------------------------------------------------------
  function plot(el, g) {
    const c = D.ci, mx = D.met[gx], my = D.met[gy];
    const pts = D.rows.filter((r) => r[c.grupo] === g && r[c[gx]] != null && r[c[gy]] != null);
    const med = D.resumo.grupo[g];
    const W = 430, H = 300, L = 52, R = 10, T = 12, B = 40;
    if (pts.length < 3) { el.innerHTML = `<p class="gs-hint">Poucos municípios com os dois dados neste grupo.</p>`; return; }
    // eixos cortados nos percentis 1 e 99 para os extremos não esmagarem o gráfico (os de fora ficam na borda)
    const q = (arr, p) => { const s = [...arr].sort((a, b) => a - b); return s[Math.floor(p * (s.length - 1))]; };
    const xs = pts.map((r) => r[c[gx]]), ys = pts.map((r) => r[c[gy]]);
    const logx = mx.format === "money";
    let x0 = q(xs, 0.01), x1 = q(xs, 0.99), y0 = q(ys, 0.01), y1 = q(ys, 0.99);
    if (logx) { x0 = Math.log10(Math.max(x0, 1)); x1 = Math.log10(Math.max(x1, 1)); }
    if (x1 <= x0) x1 = x0 + 1;
    if (y1 <= y0) y1 = y0 + 1;
    const px = (v) => L + (W - L - R) * Math.min(1, Math.max(0, ((logx ? Math.log10(Math.max(v, 1)) : v) - x0) / (x1 - x0)));
    const py = (v) => T + (H - T - B) * (1 - Math.min(1, Math.max(0, (v - y0) / (y1 - y0))));
    const ticks = (a, b, n, log) => {
      const out = [];
      for (let i = 0; i <= n; i++) { const t = a + (b - a) * i / n; out.push(log ? 10 ** t : t); }
      return out;
    };
    const tx = ticks(x0, x1, 4, logx), ty = ticks(y0, y1, 4, false);
    const short = (m, v) => m.format === "pct" ? pct(v, 0) : m.format === "money" ? (v >= 1000 ? `R$ ${(v / 1000).toLocaleString("pt-BR", { maximumFractionDigits: 1 })} mil` : `R$ ${Math.round(v)}`) : v.toLocaleString("pt-BR", { maximumFractionDigits: 1 });
    const mX = med?.[gx]?.p50, mY = med?.[gy]?.p50;
    const selRow = sel ? D.byGeo.get(sel) : null;
    const dots = pts.map((r, i) => r[c.geoid] === sel ? "" : `<circle class="gs-dot" cx="${px(r[c[gx]]).toFixed(1)}" cy="${py(r[c[gy]]).toFixed(1)}" r="3.2" data-i="${i}"></circle>`).join("");
    const me = selRow && selRow[c.grupo] === g && selRow[c[gx]] != null && selRow[c[gy]] != null
      ? `<circle class="gs-me" cx="${px(selRow[c[gx]])}" cy="${py(selRow[c[gy]])}" r="6"></circle>` : "";
    el.innerHTML = `
      <div class="gs-chart-title">${esc(my.label)} × ${esc(mx.label)} · ${esc(D.grupoLabel[g])} (${int(pts.length)} municípios)</div>
      <svg viewBox="0 0 ${W} ${H}" class="gs-svg" role="img" aria-label="Dispersão de ${esc(mx.label)} e ${esc(my.label)} nos municípios do grupo ${esc(D.grupoLabel[g])}">
        ${tx.map((t, i) => `<line class="gs-grid" x1="${px(t)}" x2="${px(t)}" y1="${T}" y2="${H - B}"></line><text class="gs-tick" x="${px(t)}" y="${H - B + 14}" text-anchor="${i === 0 ? "start" : i === tx.length - 1 ? "end" : "middle"}">${esc(short(mx, t))}</text>`).join("")}
        ${ty.map((t) => `<line class="gs-grid" x1="${L}" x2="${W - R}" y1="${py(t)}" y2="${py(t)}"></line><text class="gs-tick" x="${L - 5}" y="${py(t) + 3}" text-anchor="end">${esc(short(my, t))}</text>`).join("")}
        ${dots}
        ${mX != null ? `<line class="gs-med" x1="${px(mX)}" x2="${px(mX)}" y1="${T}" y2="${H - B}"></line><text class="gs-medl" x="${px(mX) + 3}" y="${T + 9}">mediana ${esc(short(mx, mX))}</text>` : ""}
        ${mY != null ? `<line class="gs-med" x1="${L}" x2="${W - R}" y1="${py(mY)}" y2="${py(mY)}"></line><text class="gs-medl" x="${W - R - 2}" y="${py(mY) - 4}" text-anchor="end">mediana ${esc(short(my, mY))}</text>` : ""}
        ${me}
        <text class="gs-axis" x="${(L + W - R) / 2}" y="${H - 6}" text-anchor="middle">${esc(mx.label)}${logx ? " (escala log)" : ""}</text>
      </svg>
      <div class="gs-tip" hidden></div>
      <p class="gs-fine">Cada ponto é um município do grupo. As linhas tracejadas são as medianas do grupo: metade dos municípios fica de cada
        lado. Não há linha de tendência: o gráfico só mostra onde cada um está. ${my.higher_is === "bad" ? "Neste resultado, <b>menor é melhor</b>." : ""}
        ${gy === "mort_inf" ? "Em municípios pequenos poucos óbitos mudam muito a taxa." : ""} Eixos cortados nos percentis 1 e 99 (extremos na borda).</p>`;
    const svg = el.querySelector("svg"), tip = el.querySelector(".gs-tip");
    svg.addEventListener("mousemove", (e) => {
      const d = e.target.closest(".gs-dot");
      if (!d) { tip.hidden = true; return; }
      const r = pts[+d.dataset.i];
      tip.innerHTML = `<b>${esc(r[c.name])}</b> · ${esc(r[c.uf])}<br>${esc(mx.label)}: ${esc(fmt(mx, r[c[gx]]))}<br>${esc(my.label)}: ${esc(fmt(my, r[c[gy]]))}`;
      const bb = el.getBoundingClientRect();
      tip.style.left = `${Math.min(e.clientX - bb.left + 12, bb.width - 190)}px`;
      tip.style.top = `${e.clientY - bb.top + 12}px`;
      tip.hidden = false;
    });
    svg.addEventListener("mouseleave", () => { tip.hidden = true; });
    svg.addEventListener("click", (e) => {
      const d = e.target.closest(".gs-dot");
      if (d) pick(pts[+d.dataset.i][c.geoid], { fly: true });
    });
  }

  // --- ficha: município × medianas do grupo, da UF e do Brasil ----------------------------------------------------
  function ficha(el, r) {
    if (!r) { el.innerHTML = `<p class="gs-hint">Escolha um município para ver a ficha comparada com as medianas.</p>`; return; }
    const c = D.ci, g = r[c.grupo], uf = r[c.uf];
    const ano = r[c.ano_dca];
    const linha = (m) => {
      const v = r[c[m.key]], qn = r[c["q_" + m.key]];
      const mg = D.resumo.grupo[g]?.[m.key]?.p50, mu = D.resumo.uf[uf]?.[m.key]?.p50, mb = D.resumo.brasil[m.key]?.p50;
      return `<tr><th scope="row" title="${esc(m.label)}">${esc(m.label)}${m.higher_is === "bad" ? ' <small class="muted">(menor é melhor)</small>' : ""}
          <button type="button" class="gs-lens" data-l="${LENTE[m.key]}" title="Ver no mapa">🗺</button></th>
        <td class="gs-v">${esc(fmt(m, v))}${qn ? `<small>${esc(QNOME[qn])}</small>` : ""}</td>
        <td>${esc(fmt(m, mg))}</td><td>${esc(fmt(m, mu))}</td><td>${esc(fmt(m, mb))}</td></tr>`;
    };
    const bloco = (titulo, keys) => `<tr class="gs-sec"><td colspan="5">${titulo}</td></tr>${keys.map((k) => linha(D.met[k])).join("")}`;
    el.innerHTML = `
      <h3 class="gs-name">${esc(r[c.name])} <span class="muted">· ${esc(uf)} · ${int(r[c.pop])} hab. · ${esc(D.grupoLabel[g])}</span></h3>
      ${ano == null ? `<p class="gs-warn">A prefeitura não entregou a DCA de ${D.ano_dca} nem a do ano anterior: sem dados de gasto.</p>`
        : ano !== D.ano_dca ? `<p class="gs-warn">Gasto da DCA de ${ano}: a de ${D.ano_dca} não foi entregue.</p>` : ""}
      ${D.inconsistentes.includes(r[c.geoid]) ? `<p class="gs-warn">A declaração tem gasto acima da receita corrente: % da receita omitido.</p>` : ""}
      <table class="gs-table">
        <thead><tr><th></th><th>Município</th><th>Mediana do porte</th><th>Mediana ${esc(uf)}</th><th>Mediana Brasil</th></tr></thead>
        <tbody>${bloco("Educação", ["educ_hab", "educ_aluno", "pct_educ", "ideb"])}${bloco("Saúde", ["saude_hab", "pct_saude", "mort_inf", "leitos_mil"])}</tbody>
      </table>
      <p class="gs-fine">Quartil = posição dentro do grupo de porte (1º = entre os 25% menores valores; 4º = entre os 25% maiores).
        Os % da receita corrente <b>não</b> são os índices constitucionais (25% em educação, 15% em saúde), que usam outra base
        (impostos e transferências) e são apurados no SIOPE e no SIOPS.</p>`;
    el.querySelectorAll(".gs-lens").forEach((b) => { b.onclick = () => app.setLens(b.dataset.l); });
  }

  // --- eventos -------------------------------------------------------------------------------------------------
  app.on("mapclick", (ev) => {
    if (!open || !D || app.mode || ev.cell == null || ev.cell < 0) return false;
    const geo = geoAtCell(ev.cell);
    if (!geo || !D.byGeo.has(geo)) return false;
    if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
    pick(geo);
    return true;
  });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register(HASH_KEY, {
    get: () => (open ? sel || "1" : null),
    set: (v) => {
      if (v && !open) start(/^\d{7}$/.test(v) ? v : null);
      else if (v && open && /^\d{7}$/.test(v) && v !== sel) load().then(() => pick(v));
      else if (!v && open) close();
    },
  });
  app.gasto = { open: start, close, pick: (g) => (open ? load().then(() => pick(g, { fly: true })) : start(g)) };
}
