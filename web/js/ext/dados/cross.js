// Cruzar duas lentes: dispersão (por hex ou por município) com correlação, e o mapa bivariado 3×3 (tercis de cada lente).
import { esc, numericLenses, lensValueForMuni, pearson, spearman, describeR, quantileBreaks } from "./model.js";
import { formatLensValue } from "../../ui/lenses.js";
import { icon } from "../../ui/icon.js";
import { int } from "../../format.js";

// Paleta bivariada 3×3 (Joshua Stevens): índice = linhaY * 3 + colunaX; X cresce para o vermelho, Y para o azul.
export const BIV = ["#e8e8e8", "#e4acac", "#c85a5a", "#b0d5df", "#ad9ea5", "#985356", "#64acbe", "#627f8c", "#574249"];
const LVL = ["baixo", "médio", "alto"];
export const BIV_PREFIX = "biv:";

const tf = (lens) => (lens.scale === "log" ? (v) => (v > 0 ? Math.log(v) : null) : (v) => v);
const inv = (lens) => (lens.scale === "log" ? (t) => Math.exp(t) : (t) => t);
const shortName = (l) => (l.name.length > 22 ? l.name.slice(0, 21) + "…" : l.name);

/** Pontos [{x, y, cell, muni?}] das duas lentes. */
function points(ctx, a, b, unit) {
  const out = [];
  const fa = tf(a), fb = tf(b);
  const push = (x, y, cell, muni) => {
    if (typeof x !== "number" || typeof y !== "number" || !Number.isFinite(x) || !Number.isFinite(y)) return;
    const tx = fa(x), ty = fb(y);
    if (tx == null || ty == null || !Number.isFinite(tx) || !Number.isFinite(ty)) return;
    out.push({ x, y, tx, ty, cell, muni });
  };
  if (unit === "muni") {
    for (const m of ctx.model.munis) push(lensValueForMuni(ctx.model, a, m).v, lensValueForMuni(ctx.model, b, m).v, m.cell, m);
  } else {
    const owner = ctx.app.w.raw.owner;
    for (let i = 0; i < a.values.length; i++) if (owner[i] >= 0) push(a.values[i], b.values[i], i, null);
  }
  return out;
}

/** Lente sintética do mapa bivariado (tercis de cada lente sobre os hexes do Brasil). */
export function bivariateLens(app, a, b) {
  const owner = app.w.raw.owner;
  const xs = [], ys = [];
  for (let i = 0; i < a.values.length; i++) {
    const x = a.values[i], y = b.values[i];
    if (owner[i] >= 0 && Number.isFinite(x) && Number.isFinite(y) && x != null && y != null) { xs.push(x); ys.push(y); }
  }
  const bx = quantileBreaks(xs), by = quantileBreaks(ys);
  const cls = (v, br) => (v <= br[0] ? 0 : v <= br[1] ? 1 : 2);
  const values = new Array(a.values.length).fill(null);
  for (let i = 0; i < values.length; i++) {
    const x = a.values[i], y = b.values[i];
    if (owner[i] >= 0 && x != null && y != null && Number.isFinite(x) && Number.isFinite(y)) values[i] = cls(y, by) * 3 + cls(x, bx);
  }
  const range = (l, br, k) => (k === 0 ? `até ${formatLensValue(l, br[0])}` : k === 1 ? `${formatLensValue(l, br[0])} a ${formatLensValue(l, br[1])}` : `acima de ${formatLensValue(l, br[1])}`);
  const categories = BIV.map((color, k) => {
    const ix = k % 3, iy = Math.floor(k / 3);
    return { id: k, color, name: `${shortName(a)} ${LVL[ix]} · ${shortName(b)} ${LVL[iy]}`,
      description: `${a.name}: ${range(a, bx, ix)}; ${b.name}: ${range(b, by, iy)}` };
  });
  return {
    id: `${BIV_PREFIX}${a.id}+${b.id}`, group: "analysis", name: `${a.name} × ${b.name}`, icon: "layers", emoji: "🔀",
    unit: "", format: "category", scale: "linear", higher_is: "neutral", source: a.source, categories, ramp: BIV, domain: [0, 8], values,
    description: `Mapa bivariado: cada hex é pintado pelo tercil de ${a.name} (do cinza ao vermelho) e pelo de ${b.name} (do cinza ao azul). Tercis calculados sobre os hexes do Brasil com as duas lentes.`,
    note: "Correlação não é causalidade.", _biv: { a: a.id, b: b.id, bx, by },
  };
}

export function renderCross(el, ctx) {
  const { app } = ctx;
  const lenses = numericLenses(app.data.lenses);
  const st = ctx.cross;
  const byId = new Map(lenses.map((l) => [l.id, l]));
  if (!byId.has(st.a)) st.a = (byId.has(app.state.lens?.id) && app.state.lens.id) || lenses.find((l) => l.id === "income")?.id || lenses[0]?.id;
  if (!byId.has(st.b) || st.b === st.a) st.b = lenses.find((l) => l.id !== st.a && (l.id === "idhm" || l.id === "bachelors"))?.id || lenses.find((l) => l.id !== st.a)?.id;
  const a = byId.get(st.a), b = byId.get(st.b);
  if (!a || !b) {
    el.innerHTML = `<p class="dd-hint">É preciso ter ao menos duas lentes numéricas em lenses.json.</p>`;
    return;
  }
  const groups = app.data.lenses.groups || [];
  const opts = (sel) => {
    const gname = (id) => groups.find((g) => g.id === id)?.name || "Outras";
    const byG = new Map();
    for (const l of lenses) { const g = gname(l.group); if (!byG.has(g)) byG.set(g, []); byG.get(g).push(l); }
    return [...byG].map(([g, ls]) => `<optgroup label="${esc(g)}">${ls.map((l) => `<option value="${esc(l.id)}" ${l.id === sel ? "selected" : ""}>${esc(l.name)}</option>`).join("")}</optgroup>`).join("");
  };
  const bivOn = app.state.lens?.id === `${BIV_PREFIX}${a.id}+${b.id}`;
  el.innerHTML = `
    <div class="dd-form">
      <label><span><i class="dd-sw" style="background:${BIV[2]}"></i>Lente X (horizontal)</span><select class="dd-a">${opts(a.id)}</select></label>
      <button class="icon-btn dd-swap" title="Trocar X e Y" aria-label="Trocar X e Y">⇅</button>
      <label><span><i class="dd-sw" style="background:${BIV[6]}"></i>Lente Y (vertical)</span><select class="dd-b">${opts(b.id)}</select></label>
    </div>
    <div class="dd-ctl">
      <div class="yr-modes" role="group" aria-label="Unidade">
        <button data-u="hex" aria-pressed="${st.unit === "hex"}">Por hex</button><button data-u="muni" aria-pressed="${st.unit === "muni"}">Por município</button>
      </div>
      <button class="btn dd-biv ${bivOn ? "active" : ""}" aria-pressed="${bivOn}">${icon("layers", "▦", { size: 13 })}<span>${bivOn ? "Mapa bivariado ligado" : "Pintar mapa bivariado"}</span></button>
    </div>
    <div class="dd-stats"></div>
    <div class="dd-plot"><canvas class="dd-scatter" role="img"></canvas><div class="dd-key"></div></div>
    <div class="dd-pt muted">${app.isMobile() ? "Toque" : "Passe o mouse"} num ponto para ver o ${st.unit === "muni" ? "município" : "hex"}${st.unit === "muni" ? "; clique para abrir a ficha" : ""}.</div>
    <p class="cp-foot">Cores dos pontos e do mapa: tercis de cada lente (3×3). Pearson usa a escala do mapa (log quando a lente é log); Spearman usa só a ordem. ${st.unit === "muni" ? "Por município: a coluna de mesmo nome em counties.json quando existe; senão, o valor do hex do município." : "Por hex: cada hexágono do Brasil com as duas lentes."} Correlação não é causalidade.</p>`;
  const onSel = (k) => (e) => { st[k] = e.target.value; if (st.a === st.b) st[k === "a" ? "b" : "a"] = null; ctx.refreshBiv(); ctx.rerender(); };
  el.querySelector(".dd-a").onchange = onSel("a");
  el.querySelector(".dd-b").onchange = onSel("b");
  el.querySelector(".dd-swap").onclick = () => { [st.a, st.b] = [st.b, st.a]; ctx.refreshBiv(); ctx.rerender(); };
  el.querySelectorAll("[data-u]").forEach((x) => (x.onclick = () => { st.unit = x.dataset.u; ctx.rerender(); }));
  el.querySelector(".dd-biv").onclick = () => {
    if (bivOn) app.setLens(null);
    else app.setLens(bivariateLens(app, a, b));
    ctx.rerender();
  };

  const pts = points(ctx, a, b, st.unit);
  const r = pearson(pts.map((p) => p.tx), pts.map((p) => p.ty));
  const rho = spearman(pts.map((p) => p.x), pts.map((p) => p.y));
  const f2 = (v) => (v == null ? "–" : v.toFixed(2).replace(".", ",").replace("-", "−"));
  el.querySelector(".dd-stats").innerHTML = `
    <div><span>Pearson r</span><b>${f2(r)}</b></div>
    <div><span>Spearman ρ</span><b>${f2(rho)}</b></div>
    <div><span>${st.unit === "muni" ? "Municípios" : "Hexes"}</span><b>${int(pts.length)}</b></div>
    <p class="dd-verdict">${esc(describeR(rho ?? r))[0].toUpperCase() + esc(describeR(rho ?? r)).slice(1)}${r != null ? ` (r² = ${f2(r * r)})` : ""}.</p>`;
  drawScatter(el, ctx, a, b, pts);
}

function drawScatter(el, ctx, a, b, pts) {
  const cv = el.querySelector(".dd-scatter");
  const key = el.querySelector(".dd-key");
  const W = Math.max(240, Math.min(420, cv.parentElement.clientWidth || 360)), H = Math.round(W * 0.78);
  const dpr = window.devicePixelRatio || 1;
  cv.width = W * dpr;
  cv.height = H * dpr;
  cv.style.width = W + "px";
  cv.style.height = H + "px";
  cv.setAttribute("aria-label", `Dispersão de ${a.name} (X) contra ${b.name} (Y), ${pts.length} pontos`);
  const g = cv.getContext("2d");
  g.setTransform(dpr, 0, 0, dpr, 0, 0);
  const L = 46, R = 10, T = 10, B = 34;
  g.fillStyle = "rgba(0,0,0,.28)";
  g.fillRect(0, 0, W, H);
  if (pts.length < 3) {
    g.fillStyle = "#b9ab88";
    g.font = "13px sans-serif";
    g.fillText("Sem pontos suficientes com as duas lentes.", 14, H / 2);
    key.innerHTML = "";
    return;
  }
  const pctl = (arr, q) => { const s = Float64Array.from(arr).sort(); return s[Math.min(s.length - 1, Math.max(0, Math.floor(q * (s.length - 1))))]; };
  const txs = pts.map((p) => p.tx), tys = pts.map((p) => p.ty);
  let x0 = pctl(txs, 0.005), x1 = pctl(txs, 0.995), y0 = pctl(tys, 0.005), y1 = pctl(tys, 0.995);
  if (x1 - x0 < 1e-12) { x0 -= 1; x1 += 1; }
  if (y1 - y0 < 1e-12) { y0 -= 1; y1 += 1; }
  const px = (t) => L + ((Math.min(x1, Math.max(x0, t)) - x0) / (x1 - x0)) * (W - L - R);
  const py = (t) => H - B - ((Math.min(y1, Math.max(y0, t)) - y0) / (y1 - y0)) * (H - T - B);
  // tercis (classes) dos pontos mostrados
  const bx = quantileBreaks(pts.map((p) => p.x)), by = quantileBreaks(pts.map((p) => p.y));
  const cls = (v, br) => (v <= br[0] ? 0 : v <= br[1] ? 1 : 2);
  const fa = tf(a), fb = tf(b);
  // grade dos tercis
  g.strokeStyle = "rgba(201,164,92,.35)";
  g.setLineDash([3, 3]);
  g.lineWidth = 1;
  for (const v of bx) { const t = fa(v); if (t != null) { g.beginPath(); g.moveTo(px(t), T); g.lineTo(px(t), H - B); g.stroke(); } }
  for (const v of by) { const t = fb(v); if (t != null) { g.beginPath(); g.moveTo(L, py(t)); g.lineTo(W - R, py(t)); g.stroke(); } }
  g.setLineDash([]);
  const rad = pts.length > 8000 ? 1.4 : pts.length > 2000 ? 1.8 : 2.4;
  g.globalAlpha = pts.length > 8000 ? 0.55 : 0.7;
  for (const p of pts) {
    p.sx = px(p.tx);
    p.sy = py(p.ty);
    p.k = cls(p.y, by) * 3 + cls(p.x, bx);
    g.fillStyle = BIV[p.k];
    g.beginPath();
    g.arc(p.sx, p.sy, rad, 0, Math.PI * 2);
    g.fill();
  }
  g.globalAlpha = 1;
  // reta de tendência (mínimos quadrados na escala do mapa)
  const n = pts.length;
  let mx = 0, my = 0;
  for (const p of pts) { mx += p.tx; my += p.ty; }
  mx /= n; my /= n;
  let sxy = 0, sxx = 0;
  for (const p of pts) { sxy += (p.tx - mx) * (p.ty - my); sxx += (p.tx - mx) ** 2; }
  if (sxx > 0) {
    const k = sxy / sxx;
    g.strokeStyle = "#ecd08e";
    g.lineWidth = 1.6;
    g.beginPath();
    g.save();
    g.rect(L, T, W - L - R, H - T - B);
    g.clip();
    g.moveTo(px(x0), py(my + k * (x0 - mx)));
    g.lineTo(px(x1), py(my + k * (x1 - mx)));
    g.stroke();
    g.restore();
  }
  // eixos
  g.strokeStyle = "rgba(201,164,92,.7)";
  g.beginPath();
  g.moveTo(L, T); g.lineTo(L, H - B); g.lineTo(W - R, H - B);
  g.stroke();
  g.fillStyle = "#b9ab88";
  g.font = "10.5px sans-serif";
  const ia = inv(a), ib = inv(b);
  const tick = (l, v) => formatLensValue(l, v).replace(/ (habitantes|hab\. \/ km²).*$/, "");
  g.textAlign = "center";
  for (const q of [0, 0.5, 1]) {
    const t = x0 + q * (x1 - x0);
    g.textAlign = q === 0 ? "left" : q === 1 ? "right" : "center";
    g.fillText(tick(a, ia(t)), px(t), H - B + 13);
  }
  g.textAlign = "right";
  for (const q of [0, 0.5, 1]) {
    const t = y0 + q * (y1 - y0);
    g.save();
    g.translate(L - 4, py(t) + (q === 1 ? 8 : q === 0 ? -2 : 3));
    g.fillText(tick(b, ib(t)), 0, 0);
    g.restore();
  }
  g.fillStyle = "#ecd08e";
  g.font = "11.5px Georgia, serif";
  g.textAlign = "center";
  g.fillText(`${a.name}${a.scale === "log" ? " (log)" : ""} →`, L + (W - L - R) / 2, H - 6);
  g.save();
  g.translate(11, T + (H - T - B) / 2);
  g.rotate(-Math.PI / 2);
  g.fillText(`${b.name}${b.scale === "log" ? " (log)" : ""} →`, 0, 0);
  g.restore();

  // legenda 3×3
  key.innerHTML = `<div class="dd-key-grid" aria-label="Legenda do mapa bivariado">${[6, 7, 8, 3, 4, 5, 0, 1, 2].map((k) =>
    `<i style="background:${BIV[k]}" title="${esc(`${a.name} ${LVL[k % 3]} · ${b.name} ${LVL[Math.floor(k / 3)]}`)}"></i>`).join("")}</div>
    <div class="dd-key-txt">Cor do ponto e do mapa: tercil de <b>${esc(a.name)}</b> (→ vermelho) e de <b>${esc(b.name)}</b> (↑ azul); os dois altos ficam escuros.</div>`;

  // passar o mouse / tocar
  const info = el.querySelector(".dd-pt");
  const nearest = (mx2, my2) => {
    let best = null, bd = 100;
    for (const p of pts) {
      const d = (p.sx - mx2) ** 2 + (p.sy - my2) ** 2;
      if (d < bd) { bd = d; best = p; }
    }
    return best;
  };
  const label = (p) => {
    const where = p.muni ? `<b>${esc(p.muni.name)}</b> · ${esc(p.muni.uf)}` : `<b>Hex ${p.cell}</b>${muniName(ctx, p.cell)}`;
    return `${where}: ${esc(a.name)} ${esc(formatLensValue(a, p.x))} · ${esc(b.name)} ${esc(formatLensValue(b, p.y))}`;
  };
  const pick = (e) => {
    const r = cv.getBoundingClientRect();
    return nearest(e.clientX - r.left, e.clientY - r.top);
  };
  cv.onpointermove = (e) => {
    const p = pick(e);
    if (!p) return;
    info.innerHTML = label(p);
    info.classList.remove("muted");
    if (p.cell != null) ctx.app.setHighlight({ cells: new Set([p.cell]), color: "#ffe08a" });
  };
  cv.onpointerleave = () => ctx.restoreHighlight();
  cv.onclick = (e) => {
    const p = pick(e);
    if (!p) return;
    const m = p.muni || ctx.model.atCell(p.cell)[0];
    if (m) { ctx.openFicha(m, { fly: true }); ctx.setTab("ficha"); }
  };
}

function muniName(ctx, cell) {
  const m = ctx.model.atCell(cell)[0];
  return m ? ` <span class="muted">(${esc(m.name)}, ${esc(m.uf)})</span>` : "";
}
