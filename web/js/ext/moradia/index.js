// Painel "Moradia": dados publicados sobre habitação, só estatística descritiva.
// - Déficit habitacional (Fundação João Pinheiro, 2022–2024) por região, UF e região metropolitana, com componentes;
// - Preços anunciados de venda e aluguel (Índice FipeZAP, R$/m²) por cidade e o IVG-R do Banco Central;
// - Condição de ocupação dos domicílios (Censo 2022) por UF.
// Dados: data/moradia.json (pipeline_br/moradia_br.py). Metodologia: docs/metodologia/moradia.md.
import { esc } from "../../format.js";

const CSS_HREF = new URL("../../../css/moradia.css", import.meta.url).href;
const COMP = [ // componentes do déficit (cores: slots 1–3 da paleta categórica, versão escura)
  ["precaria", "Habitação precária", "#338ced"],
  ["coabitacao", "Coabitação", "#e76624"],
  ["onus", "Ônus excessivo com aluguel", "#00a888"],
];
const OCUP = [["proprio_quitado", "Próprio quitado"], ["proprio_pagando", "Próprio pagando"], ["alugado", "Alugado"],
  ["cedido", "Cedido"], ["outra", "Outra"]];
const DOC = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/moradia.md";

const int = (v) => (v == null ? "–" : Math.round(v).toLocaleString("pt-BR"));
const pct = (v, d = 1) => (v == null ? "–" : (v * 100).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }) + "%");
const brl = (v, d = 0) => (v == null ? "–" : "R$ " + v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const OFICIAL = '<span class="mo-tag of" title="Número publicado pela fonte, sem alteração">dado oficial</span>';
const CALC = '<span class="mo-tag ca" title="Conta simples feita aqui com números oficiais">cálculo</span>';

function injectCss() {
  if (document.getElementById("moradia-css")) return;
  const l = document.createElement("link");
  l.id = "moradia-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

// mês "AAAA-MM" + k meses → "MM/AAAA"
function mes(inicio, k) {
  const [y, m] = inicio.split("-").map(Number);
  const t = y * 12 + (m - 1) + k;
  return `${String((t % 12) + 1).padStart(2, "0")}/${Math.floor(t / 12)}`;
}

// gráfico de linha de UMA série (sem eixo duplo), com cruz e dica ao passar o mouse
function lineChart(vals, inicio, { fmt, color, label, idx = 0 }) {
  const W = 380, H = 150, L = 46, R = 8, T = 10, B = 22;
  const pts = vals.map((v, i) => [i, v]).filter(([, v]) => v != null);
  if (pts.length < 2) return `<p class="mo-hint">Sem série para ${esc(label)}.</p>`;
  const n = vals.length;
  let lo = Math.min(...pts.map((p) => p[1])), hi = Math.max(...pts.map((p) => p[1]));
  if (hi === lo) hi = lo + 1;
  const x = (i) => L + (i / (n - 1)) * (W - L - R);
  const y = (v) => T + (1 - (v - lo) / (hi - lo)) * (H - T - B);
  const path = pts.map(([i, v], k) => `${k ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
  const y0 = Number(inicio.slice(0, 4));
  const ticks = [], passo = n > 96 ? 4 : n > 36 ? 2 : 1;
  for (let yr = Math.ceil(y0 / passo) * passo; ; yr += passo) {
    const i = (yr - y0) * 12 - (Number(inicio.slice(5)) - 1);
    if (i > n - 1) break;
    if (i >= 0) ticks.push(`<text x="${x(i)}" y="${H - 6}" text-anchor="middle">${yr}</text>`);
  }
  const grid = [lo, (lo + hi) / 2, hi].map((v) =>
    `<line x1="${L}" x2="${W - R}" y1="${y(v)}" y2="${y(v)}" class="mo-grid"/><text x="${L - 4}" y="${y(v) + 3}" text-anchor="end">${esc(fmt(v))}</text>`).join("");
  return `<figure class="mo-chart" data-i="${idx}" data-n="${n}" data-l="${L}" data-r="${R}" data-w="${W}">
    <figcaption>${esc(label)}</figcaption>
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(label)}">${grid}${ticks.join("")}
      <path d="${path}" fill="none" stroke="${color}" stroke-width="2" stroke-linejoin="round"/>
      <line class="mo-cross" y1="${T}" y2="${H - B}" x1="-10" x2="-10"/>
      <circle class="mo-dot" r="4" cx="-10" cy="-10" fill="${color}" stroke="#101923" stroke-width="2"/>
      <rect class="mo-hit" x="${L}" y="0" width="${W - L - R}" height="${H}" fill="transparent"/>
    </svg><div class="mo-tip" hidden></div></figure>`;
}

function wireCharts(root, series) {
  root.querySelectorAll(".mo-chart").forEach((fig) => {
    const s = series[+fig.dataset.i];
    if (!s) return;
    const svg = fig.querySelector("svg"), tip = fig.querySelector(".mo-tip");
    const n = +fig.dataset.n, L = +fig.dataset.l, R = +fig.dataset.r, W = +fig.dataset.w;
    const path = fig.querySelector("path");
    const cross = fig.querySelector(".mo-cross"), dot = fig.querySelector(".mo-dot");
    const hide = () => { tip.hidden = true; cross.setAttribute("x1", -10); cross.setAttribute("x2", -10); dot.setAttribute("cx", -10); };
    svg.addEventListener("mouseleave", hide);
    svg.addEventListener("mousemove", (e) => {
      const r = svg.getBoundingClientRect();
      const px = ((e.clientX - r.left) / r.width) * W;
      let i = Math.round(((px - L) / (W - L - R)) * (n - 1));
      i = Math.max(0, Math.min(n - 1, i));
      const v = s.vals[i];
      if (v == null) return hide();
      const xx = L + (i / (n - 1)) * (W - L - R);
      // y do ponto: lê da própria trilha (mesma escala do desenho)
      const seg = path.getAttribute("d").split(/[ML]/).filter(Boolean).map((p) => p.split(",").map(Number));
      const near = seg.reduce((a, b) => (Math.abs(b[0] - xx) < Math.abs(a[0] - xx) ? b : a));
      cross.setAttribute("x1", xx); cross.setAttribute("x2", xx);
      dot.setAttribute("cx", near[0]); dot.setAttribute("cy", near[1]);
      tip.hidden = false;
      tip.innerHTML = `<b>${mes(s.inicio, i)}</b> ${esc(s.fmt(v))}`;
      tip.style.left = `${Math.min(r.width - 120, Math.max(0, (xx / W) * r.width - 50))}px`;
    });
  });
}

function stackBar(row) {
  const tot = COMP.reduce((a, [k]) => a + (row[k] || 0), 0);
  if (!tot) return "";
  let acc = 0;
  const segs = COMP.map(([k, nome, c]) => {
    const w = (row[k] || 0) / tot * 100;
    const s = `<span style="left:${acc}%;width:calc(${w}% - 2px);background:${c}" title="${esc(nome)}: ${int(row[k])} (${pct(row[k] / tot)})"></span>`;
    acc += w;
    return s;
  }).join("");
  return `<div class="mo-stack" role="img" aria-label="componentes do déficit">${segs}</div>`;
}

export function install(app) {
  injectCss();
  let open = false, dock = null, data = null;
  const st = { tab: "deficit", ano: null, nivel: "uf", sort: "relativo", cidade: "Brasil (Índice FipeZAP, 50 cidades)", usort: "alugado" };

  const btn = app.ui.addTopButton({
    id: "btn-moradia", icon: "🏠", label: "Moradia",
    title: "Moradia: déficit habitacional (FJP), preços de imóveis (FipeZAP, IVG-R) e casa própria × aluguel (Censo 2022)",
    onClick: () => (open ? close() : show()),
  });

  async function show(tab) {
    if (tab) st.tab = tab;
    open = true;
    dock = app.ui.dock("left", { width: 440, label: "Moradia" });
    dock.classList.add("mo-dock");
    btn?.classList.add("active");
    dock.innerHTML = '<p class="mo-hint">Carregando dados de moradia…</p>';
    data = await app.loadData("moradia");
    if (!data) {
      dock.innerHTML = '<p class="mo-hint">data/moradia.json não está neste build.</p>';
      return;
    }
    st.ano = st.ano || Object.keys(data.fjp || {}).sort().at(-1);
    render();
    app.hash.update();
  }

  function close() {
    open = false;
    btn?.classList.remove("active");
    dock?.classList.remove("mo-dock");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  app.hash.register("moradia", {
    get: () => (open ? st.tab : null),
    set: (v) => { if (v && !open) show(v); else if (!v && open) close(); },
  });

  function render() {
    if (!dock) return;
    const tabs = [["deficit", "Déficit"], ["precos", "Preços"], ["censo", "Casa própria"], ["sobre", "Sobre"]];
    dock.innerHTML = `<div class="mo-top"><div class="mo-title"><span>🏠 Moradia</span>
        <button class="mo-x" aria-label="Fechar">✕</button></div>
      <div class="yr-tabs mo-tabs" role="tablist">${tabs.map(([k, n]) =>
        `<button role="tab" data-tab="${k}" aria-selected="${st.tab === k}">${n}</button>`).join("")}</div></div>
      <div class="mo-body">${{ deficit, precos, censo, sobre }[st.tab]()}</div>`;
    dock.querySelector(".mo-x").onclick = close;
    dock.querySelectorAll("[data-tab]").forEach((b) => (b.onclick = () => { st.tab = b.dataset.tab; render(); app.hash.update(); }));
    wire();
  }

  // ---------------------------------------------------------------- déficit
  function deficit() {
    const f = data.fjp?.[st.ano];
    if (!f) return '<p class="mo-hint">Sem dados da FJP.</p>';
    const br = f.linhas.find((r) => r.tipo === "brasil");
    const rows = f.linhas.filter((r) => r.tipo === st.nivel).slice()
      .sort((a, b) => (b[st.sort] ?? -1) - (a[st.sort] ?? -1));
    const faixas = (br.faixas || []).map((v, i) => `<tr><td>${esc(f.faixas[i] || "")}</td><td>${int(v)}</td><td>${pct(v / br.total)}</td></tr>`).join("");
    return `<p class="mo-p">Déficit habitacional = domicílios que precisam ser repostos ou criados: moradias
        <b>precárias</b> (improvisadas ou rústicas), famílias em <b>coabitação</b> (cômodos ou família convivente que quer
        casa própria) e famílias de baixa renda com <b>ônus excessivo com aluguel</b> (mais de 30% da renda).</p>
      <div class="mo-ctl"><label>Edição <select data-k="ano">${Object.keys(data.fjp).sort().map((a) =>
        `<option ${a === st.ano ? "selected" : ""}>${a}</option>`).join("")}</select></label>
        <label>Recorte <select data-k="nivel">${[["uf", "Estados"], ["rm", "Regiões metropolitanas"], ["regiao", "Grandes regiões"]].map(([k, n]) =>
          `<option value="${k}" ${k === st.nivel ? "selected" : ""}>${n}</option>`).join("")}</select></label></div>
      <div class="mo-card"><div class="mo-big">${int(br.total)} <small>domicílios em déficit no Brasil (${esc(st.ano)})</small></div>
        <div>${pct(br.relativo, 2)} dos domicílios ocupados ${OFICIAL}</div>
        ${stackBar(br)}
        <ul class="mo-legend">${COMP.map(([k, n, c]) => `<li><i style="background:${c}"></i>${n}: ${int(br[k])} (${pct(br[k] / br.total)})</li>`).join("")}</ul>
        <p class="mo-hint">Participação de cada componente = componente ÷ déficit total ${CALC}</p></div>
      ${faixas ? `<details class="mo-det"><summary>Por faixa de renda (Brasil)</summary><table class="mo-t"><tr><th>Faixa</th><th>Déficit</th><th>% do total</th></tr>${faixas}</table></details>` : ""}
      <table class="mo-t mo-sort"><thead><tr><th>${st.nivel === "uf" ? "UF" : "Recorte"}</th>
        ${[["total", "Déficit"], ["relativo", "% dos domicílios"]].map(([k, n]) => `<th data-sort="${k}" class="${st.sort === k ? "on" : ""}">${n}</th>`).join("")}
        <th>Componentes</th></tr></thead><tbody>
        ${rows.map((r) => `<tr><td>${esc(r.nome)}</td><td>${int(r.total)}</td><td>${pct(r.relativo)}</td><td>${stackBar(r)}</td></tr>`).join("")}
      </tbody></table>
      <p class="mo-hint">Fonte: Fundação João Pinheiro, Déficit Habitacional no Brasil (PNAD Contínua + CadÚnico). Números
        oficiais; a FJP não publica mais o déficit por município (o último é de 2010, na lente “Déficit habitacional por município (2010)”).</p>`;
  }

  // ---------------------------------------------------------------- preços
  function precos() {
    const fz = data.fipezap;
    if (!fz) return '<p class="mo-hint">Sem dados do FipeZAP.</p>';
    const nomes = Object.keys(fz.series);
    const s = fz.series[st.cidade] || fz.series[nomes[0]];
    const lastI = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return i; return -1; };
    const var12 = (a) => { const i = lastI(a); return i >= 12 && a[i - 12] ? a[i] / a[i - 12] - 1 : null; };
    const iv = lastI(s.venda_m2), ia = lastI(s.aluguel_m2);
    const iv12 = var12(s.venda_m2), ia12 = var12(s.aluguel_m2);
    const ivg = data.ivgr;
    return `<p class="mo-p">Preço médio <b>anunciado</b> por metro quadrado de imóveis residenciais (Índice FipeZAP, média móvel
        de 3 meses). São preços pedidos em anúncios, não valores de venda fechados.</p>
      <div class="mo-ctl"><label>Cidade <select data-k="cidade">${nomes.map((n) =>
        `<option ${n === st.cidade ? "selected" : ""}>${esc(n)}</option>`).join("")}</select></label></div>
      <div class="mo-kpis">
        <div><small>Venda (${iv >= 0 ? mes(s.inicio, iv) : "–"}) ${OFICIAL}</small><b>${brl(s.venda_m2[iv])}/m²</b>
          <span>${iv12 == null ? "" : `${pct(iv12)} em 12 meses ${CALC}`}</span></div>
        <div><small>Aluguel (${ia >= 0 ? mes(s.inicio, ia) : "–"}) ${OFICIAL}</small><b>${brl(s.aluguel_m2[ia], 2)}/m² ao mês</b>
          <span>${ia12 == null ? "" : `${pct(ia12)} em 12 meses ${CALC}`}</span></div>
      </div>
      ${lineChart(s.venda_m2, s.inicio, { fmt: (v) => brl(v), color: "#338ced", label: "Venda: preço médio anunciado (R$/m²)" })}
      ${lineChart(s.aluguel_m2, s.inicio, { fmt: (v) => brl(v, 2), color: "#e76624", label: "Aluguel: preço médio anunciado (R$/m² ao mês)", idx: 1 })}
      ${lineChart(s.rentab.map((v) => (v == null ? null : v * 100)), s.inicio, { fmt: (v) => v.toLocaleString("pt-BR", { maximumFractionDigits: 2 }) + "%", color: "#00a888", label: "Rentabilidade do aluguel (% ao mês, publicada pela Fipe)", idx: 2 })}
      ${ivg ? `<h4 class="mo-h">IVG-R — Banco Central (Brasil)</h4>
        <p class="mo-p">Índice do valor de avaliação dos imóveis dados em garantia de financiamentos habitacionais (base mar/2001 = 100).
        Mede imóveis efetivamente financiados, não anúncios. ${OFICIAL}</p>
        ${lineChart(ivg.valores, ivg.inicio, { fmt: (v) => v.toLocaleString("pt-BR", { maximumFractionDigits: 1 }), color: "#338ced", label: "IVG-R (índice, mar/2001 = 100)", idx: 3 })}` : ""}
      <p class="mo-hint">Variação em 12 meses = valor do último mês ÷ valor de 12 meses antes − 1. Fontes: Fipe/ZAP; Banco Central (SGS 21340).</p>`;
  }

  // ---------------------------------------------------------------- censo
  function censo() {
    const c = data.censo;
    if (!c?.ocupacao_uf) return '<p class="mo-hint">Sem dados do Censo.</p>';
    const b = c.ocupacao_brasil;
    const rows = Object.entries(c.ocupacao_uf).sort((x, y) => y[1][st.usort] - x[1][st.usort]);
    const COL = ["#338ced", "#00a888", "#e76624", "#d28e05", "#9887ef"];
    let acc = 0;
    const bar = OCUP.map(([k, n], i) => { const w = b[k] * 100; const s = `<span style="left:${acc}%;width:calc(${w}% - 2px);background:${COL[i]}" title="${n}: ${pct(b[k])}"></span>`; acc += w; return s; }).join("");
    return `<p class="mo-p">Como as famílias moram, segundo o Censo 2022: domicílios particulares permanentes ocupados por
        condição de ocupação (próprio, alugado, cedido).</p>
      <div class="mo-card"><div class="mo-big">${int(c.brasil?.domicilios)} <small>domicílios ocupados · ${c.brasil?.media?.toLocaleString("pt-BR")} moradores por domicílio ${OFICIAL}</small></div>
        <div class="mo-stack">${bar}</div>
        <ul class="mo-legend">${OCUP.map(([k, n], i) => `<li><i style="background:${COL[i]}"></i>${n}: ${pct(b[k])}</li>`).join("")}</ul>
        <p class="mo-hint">Percentual = domicílios na condição ÷ total de domicílios ocupados ${CALC}</p></div>
      <table class="mo-t mo-sort"><thead><tr><th>UF</th>${[["proprio", "Próprio"], ["proprio_pagando", "Pagando"], ["alugado", "Alugado"], ["cedido", "Cedido"]].map(([k, n]) =>
        `<th data-usort="${k}" class="${st.usort === k ? "on" : ""}">${n}</th>`).join("")}</tr></thead><tbody>
        ${rows.map(([uf, r]) => `<tr><td>${esc(uf)}</td><td>${pct(r.proprio)}</td><td>${pct(r.proprio_pagando)}</td><td>${pct(r.alugado)}</td><td>${pct(r.cedido)}</td></tr>`).join("")}
      </tbody></table>
      <p class="mo-hint">No mapa: lentes “Domicílios alugados”, “Casa própria”, “Casa própria ainda pagando”, “Domicílios cedidos” e
        “Moradores por domicílio” (grupo Moradia). Fonte: IBGE, Censo 2022 (SIDRA 4712 e 9928).</p>`;
  }

  function sobre() {
    return `<p class="mo-p">Este painel só reúne e descreve números publicados: nada é estimado, previsto ou modelado. As contas feitas
        aqui são razões simples (percentuais e variações), marcadas com ${CALC}; números copiados da fonte levam ${OFICIAL}.</p>
      <ul class="mo-list"><li><b>Déficit habitacional</b>: Fundação João Pinheiro, edições ${Object.keys(data.fjp || {}).join(", ")} (UF e RM) e 2010 (municípios).</li>
        <li><b>Domicílios</b>: IBGE, Censo Demográfico 2022.</li>
        <li><b>Preços anunciados</b>: Índice FipeZAP (Fipe), até ${esc(data.fipezap?.ultimo_mes || "–")}.</li>
        <li><b>IVG-R</b>: Banco Central do Brasil, série SGS 21340.</li>
        <li><b>Minha Casa Minha Vida</b>: ${esc(data.mcmv?.nota || "")}</li></ul>
      <p class="mo-p"><a href="${DOC}" target="_blank" rel="noopener">Metodologia, fórmulas e limitações</a></p>`;
  }

  function wire() {
    dock.querySelectorAll("select[data-k]").forEach((s) => (s.onchange = () => { st[s.dataset.k] = s.value; render(); }));
    dock.querySelectorAll("th[data-sort]").forEach((th) => (th.onclick = () => { st.sort = th.dataset.sort; render(); }));
    dock.querySelectorAll("th[data-usort]").forEach((th) => (th.onclick = () => { st.usort = th.dataset.usort; render(); }));
    if (st.tab === "precos") {
      const s = data.fipezap.series[st.cidade] || Object.values(data.fipezap.series)[0];
      const list = [
        { vals: s.venda_m2, inicio: s.inicio, fmt: (v) => brl(v) + "/m²" },
        { vals: s.aluguel_m2, inicio: s.inicio, fmt: (v) => brl(v, 2) + "/m²" },
        { vals: s.rentab.map((v) => (v == null ? null : v * 100)), inicio: s.inicio, fmt: (v) => v.toFixed(2).replace(".", ",") + "% a.m." },
      ];
      if (data.ivgr) list.push({ vals: data.ivgr.valores, inicio: data.ivgr.inicio, fmt: (v) => v.toLocaleString("pt-BR") });
      wireCharts(dock, list);
    }
  }
}
