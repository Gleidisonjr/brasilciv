// Mapa por UF do painel de conjuntura: os hexes de cada estado (world.json `owner`) pintados com o valor da UF,
// num canvas próprio dentro do painel (não mexe na lente do mapa principal). Escala sequencial (um tom, escuro → claro)
// ou divergente (vermelho ← cinza → azul, zero no meio), em 5 classes de mesmo intervalo; legenda e ranking em tabela.
import { stateOutline } from "../../world.js";
import { fmtVal } from "./fmt.js";

// passos da rampa azul (dataviz, modo escuro: valor baixo perto da superfície, alto mais claro)
const SEQ = ["#0e3d7e", "#1b64be", "#338ced", "#6aabf1", "#b6d5f8"];
const DIV = ["#c23b3c", "#e98a8a", "#858a91", "#84b9f3", "#257de0"];
const SEM = "#232c37";

export function classes(ind, vals) {
  const vs = vals.filter((v) => v != null);
  if (!vs.length) return { cor: () => SEM, cortes: [], paleta: [] };
  if (ind.escala === "div") {
    // a = percentil 90 dos valores absolutos (um estado muito grande, como SP no saldo do CAGED, não apaga os outros)
    const abs = vs.map(Math.abs).sort((x, y) => x - y);
    const a = abs[Math.min(abs.length - 1, Math.floor(0.9 * (abs.length - 1)))] || 1;
    // 5 classes: < −a/2, −a/2..−a/10, faixa neutra ±a/10, a/10..a/2, ≥ a/2
    const c = [-a / 2, -a / 10, a / 10, a / 2];
    const cor = (v) => (v == null ? SEM : DIV[c.findIndex((t) => v < t) === -1 ? 4 : c.findIndex((t) => v < t)]);
    return { cor, cortes: c, paleta: DIV };
  }
  const lo = Math.min(...vs), hi = Math.max(...vs), st = (hi - lo) / 5 || 1;
  const c = [1, 2, 3, 4].map((k) => lo + k * st);
  const cor = (v) => (v == null ? SEM : SEQ[c.findIndex((t) => v < t) === -1 ? 4 : c.findIndex((t) => v < t)]);
  return { cor, cortes: c, paleta: SEQ, lo, hi };
}

export function renderMapa(host, app, ind, idx, onHover) {
  const w = app.w, g = w.grid, owner = w.raw.owner, states = w.raw.states;
  const ufVal = new Map(states.map((s) => [s.abbr, ind.valores[s.abbr]?.[idx] ?? null]));
  const esc = classes(ind, [...ufVal.values()]);
  // limites dos hexes do Brasil
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let i = 0; i < g.size; i++) {
    if (owner[i] < 0) continue;
    const cx = g.cx(i), cy = g.cy(i);
    if (cx < x0) x0 = cx; if (cx > x1) x1 = cx; if (cy < y0) y0 = cy; if (cy > y1) y1 = cy;
  }
  x0 -= g.R; y0 -= g.R; x1 += g.R; y1 += g.R;
  const W = Math.max(260, host.clientWidth || 440), H = Math.round(W * (y1 - y0) / (x1 - x0));
  const dpr = window.devicePixelRatio || 1;
  const cv = document.createElement("canvas");
  cv.width = W * dpr; cv.height = H * dpr;
  cv.style.width = `${W}px`; cv.style.height = `${H}px`;
  cv.className = "cj-map";
  cv.setAttribute("role", "img");
  cv.setAttribute("aria-label", `Mapa por UF: ${ind.nome}. Os valores estão na tabela abaixo.`);
  const ctx = cv.getContext("2d");
  const s = (W / (x1 - x0)) * dpr;
  ctx.setTransform(s, 0, 0, s, -x0 * s, -y0 * s);
  const hex = new Path2D();
  g.corners.forEach(([cx, cy], k) => (k ? hex.lineTo(cx * 1.04, cy * 1.04) : hex.moveTo(cx * 1.04, cy * 1.04)));
  hex.closePath();
  for (let i = 0; i < g.size; i++) {
    const o = owner[i];
    if (o < 0) continue;
    ctx.fillStyle = esc.cor(ufVal.get(states[o].abbr));
    ctx.save(); ctx.translate(g.cx(i), g.cy(i)); ctx.fill(hex); ctx.restore();
  }
  // contornos dos estados (2 px de superfície entre as áreas)
  ctx.strokeStyle = "#101923";
  ctx.lineWidth = 2 / s * dpr;
  ctx.lineJoin = "round";
  states.forEach((_, k) => { const o = stateOutline(w, k); if (o?.path) ctx.stroke(o.path); });
  host.append(cv);

  let hov = -1;
  const outline = (k) => {
    if (k < 0) return;
    const o = stateOutline(w, k);
    if (!o?.path) return;
    ctx.save(); ctx.strokeStyle = "#ecd08e"; ctx.lineWidth = 2.5 / s * dpr; ctx.stroke(o.path); ctx.restore();
  };
  let base = null;
  cv.addEventListener("pointermove", (ev) => {
    const r = cv.getBoundingClientRect();
    const wx = x0 + ((ev.clientX - r.left) / r.width) * (x1 - x0), wy = y0 + ((ev.clientY - r.top) / r.height) * (y1 - y0);
    const c = g.cellAt(wx, wy), o = c >= 0 ? owner[c] : -1;
    if (o === hov) { onHover(o >= 0 ? states[o].abbr : null, ev.clientX - r.left, ev.clientY - r.top); return; }
    if (!base) base = ctx.getImageData(0, 0, cv.width, cv.height);
    ctx.putImageData(base, 0, 0);
    hov = o;
    outline(o);
    onHover(o >= 0 ? states[o].abbr : null, ev.clientX - r.left, ev.clientY - r.top);
  });
  cv.addEventListener("pointerleave", () => {
    if (base) ctx.putImageData(base, 0, 0);
    hov = -1;
    onHover(null);
  });
  return { escala: esc, ufVal };
}

/** Legenda das classes: faixas com os limites. */
export function legenda(ind, esc) {
  const d = ind.decimais ?? 1;
  const f = (v) => fmtVal(v, ind.unidade, ind.unidade === "vagas" ? 0 : d, true);
  if (!esc.cortes.length) return "";
  const c = esc.cortes;
  const labels = [`< ${f(c[0])}`, `${f(c[0])} a ${f(c[1])}`, `${f(c[1])} a ${f(c[2])}`, `${f(c[2])} a ${f(c[3])}`, `≥ ${f(c[3])}`];
  return labels.map((l, k) => `<span class="cj-lg"><i style="background:${esc.paleta[k]}"></i>${l}</span>`).join("")
    + `<span class="cj-lg"><i style="background:${SEM}"></i>sem dado</span>`;
}
