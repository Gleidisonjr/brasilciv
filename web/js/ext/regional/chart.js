// Gráfico de linhas em SVG para o painel Regional: um eixo y, grade discreta, rótulos diretos no fim de cada linha,
// legenda e cruz de leitura com dica ao passar o mouse (ou o dedo). Sem dependências.
const NS = "http://www.w3.org/2000/svg";
const fmt = (v, d) => (v == null ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));

function niceTicks(lo, hi, n = 4) {
  const span = hi - lo || 1;
  const step0 = span / n;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= step0);
  const out = [];
  for (let v = Math.ceil(lo / step) * step; v <= hi + 1e-9; v += step) out.push(+v.toFixed(10));
  return out;
}

export function lineChart(host, xs, series, { digits = 2, zero = false, height = 210 } = {}) {
  const W = 460, H = height, m = { l: 44, r: 92, t: 10, b: 26 };
  const all = series.flatMap((s) => s.values).filter((v) => v != null);
  let lo = zero ? 0 : Math.min(...all), hi = Math.max(...all);
  const pad = (hi - lo) * 0.08 || 0.01;
  lo = zero ? 0 : lo - pad;
  hi += pad;
  const X = (i) => m.l + (i / (xs.length - 1)) * (W - m.l - m.r);
  const Y = (v) => m.t + (1 - (v - lo) / (hi - lo)) * (H - m.t - m.b);
  const ticks = niceTicks(lo, hi);
  const xt = xs.filter((x, i) => i === 0 || i === xs.length - 1 || x % 5 === 0);
  // rótulos diretos: no fim de cada linha, afastados para não colidir
  const ends = series.map((s) => ({ s, y: Y(s.values[s.values.length - 1]) })).sort((a, b) => a.y - b.y);
  for (let k = 1; k < ends.length; k++) if (ends[k].y - ends[k - 1].y < 14) ends[k].y = ends[k - 1].y + 14;
  host.innerHTML = `<div class="rg-legend">${series.map((s) => `<span><i style="background:${s.color}"></i>${s.name}</span>`).join("")}</div>
    <svg viewBox="0 0 ${W} ${H}" class="rg-svg" role="img" aria-label="${series.map((s) => s.name).join(", ")}, ${xs[0]}–${xs[xs.length - 1]}">
      ${ticks.map((t) => `<line class="grid" x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}"/><text class="ax" x="${m.l - 6}" y="${Y(t) + 4}" text-anchor="end">${fmt(t, digits > 2 ? 2 : digits)}</text>`).join("")}
      ${xt.map((x) => `<text class="ax" x="${X(xs.indexOf(x))}" y="${H - 8}" text-anchor="middle">${x}</text>`).join("")}
      ${series.map((s) => `<path d="${s.values.map((v, i) => `${i ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`).join("")}" fill="none" stroke="${s.color}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`).join("")}
      ${ends.map(({ s, y }) => `<text class="lbl" x="${W - m.r + 6}" y="${y + 4}">${s.name}</text>`).join("")}
      <line class="cross" y1="${m.t}" y2="${H - m.b}" x1="0" x2="0" visibility="hidden"/>
      <g class="dots" visibility="hidden">${series.map((s) => `<circle r="4" fill="${s.color}" stroke="#101923" stroke-width="2"/>`).join("")}</g>
      <rect class="hit" x="${m.l}" y="0" width="${W - m.l - m.r}" height="${H}" fill="transparent"/>
    </svg><div class="rg-tip" hidden></div>`;
  const svg = host.querySelector("svg"), tip = host.querySelector(".rg-tip");
  const cross = svg.querySelector(".cross"), dots = svg.querySelector(".dots");
  const move = (ev) => {
    const r = svg.getBoundingClientRect();
    const px = ((ev.clientX - r.left) / r.width) * W;
    const i = Math.max(0, Math.min(xs.length - 1, Math.round(((px - m.l) / (W - m.l - m.r)) * (xs.length - 1))));
    cross.setAttribute("x1", X(i)); cross.setAttribute("x2", X(i));
    cross.setAttribute("visibility", "visible"); dots.setAttribute("visibility", "visible");
    [...dots.children].forEach((c, k) => { c.setAttribute("cx", X(i)); c.setAttribute("cy", Y(series[k].values[i])); });
    tip.innerHTML = `<b>${xs[i]}</b>${series.map((s) => `<div><i style="background:${s.color}"></i>${s.name}: ${fmt(s.values[i], digits)}</div>`).join("")}`;
    tip.hidden = false;
    const left = (X(i) / W) * r.width;
    tip.style.left = `${left > r.width / 2 ? left - tip.offsetWidth - 10 : left + 10}px`;
  };
  const leave = () => { cross.setAttribute("visibility", "hidden"); dots.setAttribute("visibility", "hidden"); tip.hidden = true; };
  const hit = svg.querySelector(".hit");
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointerleave", leave);
}
