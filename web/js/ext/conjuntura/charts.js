// Gráficos do painel de conjuntura: linha (várias séries, mesmo eixo) e barras (uma série, sinal pela cor), em SVG,
// com cruz de leitura (crosshair) que lista todas as séries na data apontada, legenda com traço e tabela de dados.
// Cores: paleta categórica validada para fundo escuro (dataviz: slots na ordem fixa; nunca reciclados).
import { esc } from "../../format.js";
import { fmtVal, fmtData } from "./fmt.js";

export const SERIES_CORES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"];
const POS = "#338ced", NEG = "#eb6263";
const NS = "http://www.w3.org/2000/svg";

function niceTicks(lo, hi, n = 4) {
  if (lo === hi) { lo -= 1; hi += 1; }
  const span = hi - lo, step0 = span / n, mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= step0) || 10 * mag;
  const t0 = Math.floor(lo / step) * step, out = [];
  for (let t = t0; t <= hi + step * 0.5; t += step) out.push(+t.toFixed(10));
  return out;
}

const el = (tag, attrs = {}) => {
  const e = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  return e;
};

/**
 * renderChart(host, {grafico, series: [serie], idx0}) — idx0: índice da primeira data visível (seletor de período).
 * Todas as séries de um gráfico têm a mesma frequência; as datas são a união, em ordem.
 */
export function renderChart(host, { grafico, series, desde }) {
  host.textContent = "";
  const datas = [...new Set(series.flatMap((s) => s.datas))].sort().filter((d) => !desde || d >= desde);
  if (!datas.length) { host.textContent = "Sem dados no período."; return; }
  const val = series.map((s) => { const m = new Map(s.datas.map((d, i) => [d, s.valores[i]])); return datas.map((d) => m.get(d) ?? null); });
  const rot = new Map(series[0].rotulos ? series[0].datas.map((d, i) => [d, series[0].rotulos[i]]) : []);
  const bar = grafico.tipo === "barra";
  const all = val.flat().filter((v) => v != null);
  let lo = Math.min(...all), hi = Math.max(...all);
  if (bar) { lo = Math.min(0, lo); hi = Math.max(0, hi); }
  else { const pad = (hi - lo) * 0.06 || 1; lo -= pad; hi += pad; }
  const ticks = niceTicks(lo, hi);
  lo = Math.min(lo, ticks[0]); hi = Math.max(hi, ticks[ticks.length - 1]);

  const W = Math.max(280, host.clientWidth || 460), H = 190, m = { l: series[0].unidade === "vagas" ? 60 : 46, r: 10, t: 8, b: 22 };
  const iw = W - m.l - m.r, ih = H - m.t - m.b, n = datas.length;
  const bw = iw / n;
  const x = (i) => m.l + (bar ? (i + 0.5) * bw : n === 1 ? iw / 2 : (i / (n - 1)) * iw);
  const y = (v) => m.t + ih - ((v - lo) / (hi - lo)) * ih;
  const dec = series[0].decimais ?? 2;

  // legenda (≥ 2 séries), acima do gráfico, com traço da cor da série
  if (series.length > 1) {
    const lg = document.createElement("div");
    lg.className = "cj-legend";
    series.forEach((s, k) => {
      const it = document.createElement("span");
      it.className = "cj-key";
      const sw = document.createElement("i");
      sw.style.background = SERIES_CORES[k];
      it.append(sw, document.createTextNode(s.nome));
      lg.append(it);
    });
    host.append(lg);
  }

  const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, width: W, height: H, class: "cj-svg", role: "img",
    "aria-label": `${grafico.titulo}: ${series.map((s) => s.nome).join(", ")}, ${fmtData(datas[0], series[0])} a ${fmtData(datas[n - 1], series[0])}` });
  // grade e eixo y
  for (const t of ticks) {
    svg.append(el("line", { x1: m.l, x2: W - m.r, y1: y(t), y2: y(t), class: t === 0 && lo < 0 ? "cj-zero" : "cj-grid" }));
    const tx = el("text", { x: m.l - 6, y: y(t) + 3.5, class: "cj-tick", "text-anchor": "end" });
    tx.textContent = fmtVal(t, series[0].unidade, Math.abs(t) >= 1000 ? 0 : (hi - lo) < 2 ? 2 : (hi - lo) < 20 ? 1 : 0, true);
    svg.append(tx);
  }
  // eixo x: anos (ou meses, em janelas curtas)
  const curto = n <= 14;
  let ultimoX = -1e9;
  datas.forEach((d, i) => {
    const inicioAno = /-01$|T1$/.test(d);
    const lbl = curto ? fmtData(d, series[0], true) : inicioAno ? d.slice(0, 4) : null;
    if (!lbl || x(i) - ultimoX < (curto ? 46 : 34)) return;
    ultimoX = x(i);
    const tx = el("text", { x: x(i), y: H - 6, class: "cj-tick", "text-anchor": "middle" });
    tx.textContent = lbl;
    svg.append(tx);
  });

  if (bar) {
    const g = el("g");
    const gap = bw > 4 ? 1 : 0;
    val[0].forEach((v, i) => {
      if (v == null) return;
      const y0 = y(0), y1 = y(v);
      g.append(el("rect", { x: x(i) - bw / 2 + gap, width: Math.max(0.6, bw - 2 * gap), y: Math.min(y0, y1),
        height: Math.max(0.5, Math.abs(y1 - y0)), fill: v >= 0 ? POS : NEG, rx: Math.min(2, bw / 4) }));
    });
    svg.append(g);
  } else {
    val.forEach((vs, k) => {
      let dstr = "", pen = false;
      vs.forEach((v, i) => {
        if (v == null) { pen = false; return; }
        dstr += `${pen ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`;
        pen = true;
      });
      svg.append(el("path", { d: dstr, fill: "none", stroke: SERIES_CORES[k], "stroke-width": k === 0 && series.length > 3 ? 2.5 : 2,
        "stroke-linejoin": "round", "stroke-linecap": "round" }));
    });
  }
  // cruz de leitura
  const cross = el("line", { y1: m.t, y2: m.t + ih, class: "cj-cross", visibility: "hidden" });
  const dots = series.map((_, k) => el("circle", { r: 4, fill: SERIES_CORES[k], stroke: "#101923", "stroke-width": 2, visibility: "hidden" }));
  svg.append(cross, ...(bar ? [] : dots));
  const hit = el("rect", { x: m.l, y: m.t, width: iw, height: ih, fill: "transparent", tabindex: 0 });
  svg.append(hit);
  host.append(svg);

  const tip = document.createElement("div");
  tip.className = "cj-tip";
  tip.hidden = true;
  host.append(tip);
  host.style.position = "relative";

  let cur = n - 1;
  function show(i) {
    cur = Math.max(0, Math.min(n - 1, i));
    const cx = x(cur);
    cross.setAttribute("x1", cx); cross.setAttribute("x2", cx); cross.setAttribute("visibility", "visible");
    dots.forEach((d, k) => {
      const v = val[k][cur];
      if (v == null || bar) { d.setAttribute("visibility", "hidden"); return; }
      d.setAttribute("cx", cx); d.setAttribute("cy", y(v)); d.setAttribute("visibility", "visible");
    });
    tip.textContent = "";
    const h = document.createElement("div");
    h.className = "cj-tip-d";
    h.textContent = rot.get(datas[cur]) || fmtData(datas[cur], series[0]);
    tip.append(h);
    series.forEach((s, k) => {
      const row = document.createElement("div");
      row.className = "cj-tip-r";
      const key = document.createElement("i");
      key.style.background = bar ? (val[k][cur] >= 0 ? POS : NEG) : SERIES_CORES[k];
      const b = document.createElement("b");
      b.textContent = fmtVal(val[k][cur], s.unidade, s.decimais ?? dec);
      const sp = document.createElement("span");
      sp.textContent = s.nome;
      row.append(key, b, sp);
      tip.append(row);
    });
    tip.hidden = false;
    const tw = tip.offsetWidth;
    const left = cx + 12 + tw > W ? cx - 12 - tw : cx + 12;
    tip.style.left = `${Math.max(0, left)}px`;
    tip.style.top = `${(series.length > 1 ? host.querySelector(".cj-legend").offsetHeight : 0) + 6}px`;
  }
  function hide() {
    tip.hidden = true;
    cross.setAttribute("visibility", "hidden");
    dots.forEach((d) => d.setAttribute("visibility", "hidden"));
  }
  const idxAt = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    return bar ? Math.floor((px - m.l) / bw) : Math.round(((px - m.l) / iw) * (n - 1));
  };
  hit.addEventListener("pointermove", (ev) => show(idxAt(ev)));
  hit.addEventListener("pointerleave", hide);
  hit.addEventListener("focus", () => show(cur));
  hit.addEventListener("blur", hide);
  hit.addEventListener("keydown", (ev) => {
    if (ev.key === "ArrowLeft") { show(cur - 1); ev.preventDefault(); }
    if (ev.key === "ArrowRight") { show(cur + 1); ev.preventDefault(); }
  });

  // tabela (o mesmo período, mais recente primeiro)
  const det = document.createElement("details");
  det.className = "cj-table";
  const sm = document.createElement("summary");
  sm.textContent = "Tabela";
  det.append(sm);
  det.addEventListener("toggle", () => {
    if (!det.open || det.querySelector("table")) return;
    const rows = datas.map((d, i) => `<tr><td>${esc(rot.get(d) || fmtData(d, series[0]))}</td>${val.map((vs, k) => `<td class="num">${esc(fmtVal(vs[i], series[k].unidade, series[k].decimais ?? dec))}</td>`).join("")}</tr>`).reverse();
    det.insertAdjacentHTML("beforeend", `<div class="cj-tablewrap"><table><thead><tr><th>Período</th>${series.map((s) => `<th>${esc(s.nome)}</th>`).join("")}</tr></thead><tbody>${rows.join("")}</tbody></table></div>`);
  });
  host.append(det);
}
