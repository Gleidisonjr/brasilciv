// Desenho dos cartões num canvas fora da tela. Três formatos (LinkedIn 1200×627, quadrado 1080×1080, stories
// 1080×1920) com a mesma identidade do site: fundo azul-noite, filetes dourados, títulos em serifa e o emblema.
// O mapa é desenhado direto da grade de hexes (world.json): cores da lente ativa (w.colors) ou um mapa de
// localização em tons neutros com o município/UF em destaque.
import { formatLensTick } from "../../ui/lenses.js";
import { drawIcon, hasIcon } from "../../icons.js";
import { SITE_LABEL } from "./content.js";

export const FORMATS = {
  linkedin: { w: 1200, h: 627, name: "LinkedIn", hint: "1200 × 627" },
  quadrado: { w: 1080, h: 1080, name: "Quadrado", hint: "Instagram / WhatsApp · 1080 × 1080" },
  stories: { w: 1080, h: 1920, name: "Stories", hint: "1080 × 1920" },
};

const SERIF = '"Palatino Linotype", Palatino, "Book Antiqua", Georgia, serif';
const SANS = '-apple-system, "Segoe UI", system-ui, "Helvetica Neue", Arial, sans-serif';
const C = {
  bg0: "#16222f", bg1: "#0c141d", ink: "#efe4c6", dim: "#b9ab88", faint: "rgba(239,228,198,.55)",
  gold: "#c9a45c", gold2: "#ecd08e", line: "rgba(201,164,92,.45)", tile: "rgba(255,255,255,.035)",
  land: "#33414f", landUf: "#5d7186", hi: "#ffd36b", water: "#0e2236", track: "rgba(239,228,198,.16)",
};

// --- utilitários de texto ------------------------------------------------------------------------------------------
const font = (ctx, size, { serif = false, weight = "", italic = false } = {}) =>
  (ctx.font = `${italic ? "italic " : ""}${weight ? weight + " " : ""}${Math.round(size)}px ${serif ? SERIF : SANS}`);
const spacing = (ctx, px) => { if ("letterSpacing" in ctx) ctx.letterSpacing = `${px}px`; };

/** Quebra `text` em até maxLines linhas de largura maxW (reticências na última). */
export function wrap(ctx, text, maxW, maxLines = 3) {
  const words = String(text || "").split(/\s+/).filter(Boolean);
  const lines = [];
  let cur = "";
  for (let i = 0; i < words.length; i++) {
    const t = cur ? cur + " " + words[i] : words[i];
    if (ctx.measureText(t).width <= maxW || !cur) cur = t;
    else {
      lines.push(cur);
      cur = words[i];
      if (lines.length === maxLines) { cur = null; break; }
    }
  }
  if (cur) lines.push(cur);
  if (lines.length > maxLines || (cur === null && lines.length === maxLines)) {
    lines.length = maxLines;
    let last = lines[maxLines - 1];
    while (last.length > 1 && ctx.measureText(last + "…").width > maxW) last = last.slice(0, -1).trimEnd();
    lines[maxLines - 1] = last + "…";
  }
  return lines.map((l) => {
    let s = l;
    while (s.length > 1 && ctx.measureText(s).width > maxW) s = s.slice(0, -2) + "…";
    return s;
  });
}
/** Maior fonte (≤ size, ≥ min) em que `text` cabe em maxW. */
function fitSize(ctx, text, maxW, size, min, opts) {
  let s = size;
  for (; s > min; s -= 2) { font(ctx, s, opts); if (ctx.measureText(text).width <= maxW) break; }
  font(ctx, s, opts);
  return s;
}

// --- moldura, emblema, rodapé -------------------------------------------------------------------------------------------
function star(ctx, x, y, r, color) {
  ctx.beginPath();
  for (let k = 0; k < 10; k++) {
    const a = -Math.PI / 2 + (k * Math.PI) / 5, rr = k % 2 ? r * 0.42 : r;
    ctx.lineTo(x + rr * Math.cos(a), y + rr * Math.sin(a));
  }
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
}
function emblem(ctx, x, y, r) {
  const ring = (rr, c) => { ctx.beginPath(); ctx.arc(x, y, rr, 0, Math.PI * 2); ctx.fillStyle = c; ctx.fill(); };
  ring(r, "#120d06"); ring(r * 0.93, C.gold); ring(r * 0.8, "#238a4f");
  star(ctx, x, y + r * 0.04, r * 0.48, "#f8f0d8");
}
function background(ctx, W, H) {
  const g = ctx.createLinearGradient(0, 0, W * 0.3, H);
  g.addColorStop(0, C.bg0);
  g.addColorStop(1, C.bg1);
  ctx.fillStyle = g;
  ctx.fillRect(0, 0, W, H);
  const m = Math.round(Math.min(W, H) * 0.018);
  ctx.strokeStyle = C.line;
  ctx.lineWidth = 2;
  ctx.strokeRect(m, m, W - 2 * m, H - 2 * m);
  ctx.strokeStyle = "rgba(201,164,92,.18)";
  ctx.lineWidth = 1;
  ctx.strokeRect(m + 6, m + 6, W - 2 * m - 12, H - 2 * m - 12);
}
/** Rodapé: emblema + brasilciv à esquerda, link à direita, linha de fontes acima. */
function footer(ctx, r, c, s) {
  const { x, y, w, h } = r;
  // fontes e nota
  let yy = y;
  font(ctx, 13 * s);
  ctx.fillStyle = C.faint;
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  const src = wrap(ctx, `Fonte: ${c.sources || "—"}`, w, 2);
  const note = c.note ? wrap(ctx, c.note, w, 2) : [];
  for (const l of [...src, ...note]) { ctx.fillText(l, x, yy); yy += 17 * s; }
  // marca
  const by = y + h - 22 * s;
  ctx.fillStyle = C.line;
  ctx.fillRect(x, by - 24 * s, w, 1);
  emblem(ctx, x + 16 * s, by, 16 * s);
  ctx.textBaseline = "middle";
  font(ctx, 22 * s, { serif: true, weight: "bold" });
  spacing(ctx, 2 * s);
  ctx.fillStyle = C.gold2;
  ctx.fillText("brasilciv", x + 42 * s, by + 1);
  spacing(ctx, 0);
  font(ctx, 16 * s, { weight: "600" });
  ctx.textAlign = "right";
  ctx.fillStyle = C.ink;
  ctx.fillText(SITE_LABEL, x + w, by + 1);
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
}
function header(ctx, r, c, s, { titleSize = 58, align = "left" } = {}) {
  const { x, y, w } = r;
  ctx.textAlign = align;
  const ax = align === "center" ? x + w / 2 : x;
  ctx.textBaseline = "alphabetic";
  font(ctx, 15 * s, { weight: "700" });
  spacing(ctx, 3 * s);
  ctx.fillStyle = C.gold;
  ctx.fillText(c.kicker.toUpperCase(), ax, y + 16 * s);
  spacing(ctx, 0);
  ctx.fillStyle = C.gold2;
  const lines = (() => {
    const one = fitSize(ctx, c.title, w, titleSize * s, Math.max(30, titleSize * 0.62) * s, { serif: true });
    if (ctx.measureText(c.title).width <= w) return [[c.title], one];
    font(ctx, titleSize * 0.62 * s, { serif: true });
    return [wrap(ctx, c.title, w, 2), titleSize * 0.62 * s];
  })();
  let yy = y + 16 * s + lines[1] * 1.08;
  for (const l of lines[0]) { ctx.fillText(l, ax, yy); yy += lines[1] * 1.05; }
  yy += -lines[1] * 1.05 + 30 * s;
  if (c.sub) {
    font(ctx, 19 * s);
    ctx.fillStyle = C.dim;
    ctx.fillText(wrap(ctx, c.sub, w, 1)[0], ax, yy);
    yy += 10 * s;
  }
  ctx.textAlign = "left";
  return yy;
}

// --- mapa de hexes --------------------------------------------------------------------------------------------------
let landBox = null;
function boxOf(w, pred) {
  const g = w.grid;
  let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
  for (let i = 0; i < g.size; i++) {
    if (!pred(i)) continue;
    const x = g.cx(i), y = g.cy(i);
    if (x < x0) x0 = x; if (x > x1) x1 = x; if (y < y0) y0 = y; if (y > y1) y1 = y;
  }
  return { x0: x0 - g.W, y0: y0 - g.R, x1: x1 + g.W, y1: y1 + g.R };
}
/** Desenha os hexes do Brasil cabendo no retângulo r; colorOf(i) → cor ou null. Devolve a função mundo→tela. */
function hexMap(ctx, w, r, colorOf, { pad = 0 } = {}) {
  const g = w.grid, own = w.raw.owner;
  landBox = landBox || boxOf(w, (i) => own[i] >= 0);
  const b = landBox;
  const k = Math.min((r.w - 2 * pad) / (b.x1 - b.x0), (r.h - 2 * pad) / (b.y1 - b.y0));
  const ox = r.x + (r.w - (b.x1 - b.x0) * k) / 2 - b.x0 * k, oy = r.y + (r.h - (b.y1 - b.y0) * k) / 2 - b.y0 * k;
  const corners = g.corners.map(([cx, cy]) => [cx * k * 1.04, cy * k * 1.04]);
  const byColor = new Map();
  for (let i = 0; i < g.size; i++) {
    if (own[i] < 0) continue;
    const c = colorOf(i);
    if (!c) continue;
    if (!byColor.has(c)) byColor.set(c, []);
    byColor.get(c).push(i);
  }
  for (const [c, cells] of byColor) {
    ctx.beginPath();
    for (const i of cells) {
      const x = ox + g.cx(i) * k, y = oy + g.cy(i) * k;
      ctx.moveTo(x + corners[0][0], y + corners[0][1]);
      for (let d = 1; d < 6; d++) ctx.lineTo(x + corners[d][0], y + corners[d][1]);
      ctx.closePath();
    }
    ctx.fillStyle = c;
    ctx.fill();
  }
  return { at: (i) => [ox + g.cx(i) * k, oy + g.cy(i) * k], k };
}
function ufIndex(w, abbr) { return (w.raw.states || []).findIndex((s) => s.abbr === abbr); }

function locatorMap(ctx, app, r, hl) {
  const w = app.w;
  const own = w.raw.owner;
  const si = hl.uf ? ufIndex(w, hl.uf) : -1;
  const cells = new Set();
  if (hl.geoid) {
    const cs = w.raw.counties || [];
    for (let i = 0; i < w.grid.size; i++) if (w.raw.county[i] >= 0 && String(cs[w.raw.county[i]]?.geoid) === hl.geoid) cells.add(i);
    if (!cells.size && hl.cell != null) cells.add(hl.cell);
  }
  const map = hexMap(ctx, w, r, (i) => (cells.has(i) ? C.hi : own[i] === si ? C.landUf : C.land));
  if (hl.geoid && cells.size) {
    // Anel em volta do município: os pequenos ocupam um hex só (ou nenhum) e sumiriam no mapa do Brasil.
    let sx = 0, sy = 0;
    for (const i of cells) { const [x, y] = map.at(i); sx += x; sy += y; }
    const cx = sx / cells.size, cy = sy / cells.size;
    let rad = 0;
    for (const i of cells) { const [x, y] = map.at(i); rad = Math.max(rad, Math.hypot(x - cx, y - cy)); }
    rad = Math.max(rad + map.k * w.grid.R * 2.2, Math.min(r.w, r.h) * 0.045);
    ctx.lineWidth = Math.max(2, rad * 0.12);
    ctx.strokeStyle = "rgba(12,20,29,.85)";
    ctx.beginPath(); ctx.arc(cx, cy, rad, 0, Math.PI * 2); ctx.stroke();
    ctx.lineWidth = Math.max(2, rad * 0.07);
    ctx.strokeStyle = C.hi;
    ctx.beginPath(); ctx.arc(cx, cy, rad, 0, Math.PI * 2); ctx.stroke();
  }
}

// --- blocos de indicadores -------------------------------------------------------------------------------------------
const ord = (n) => `${Math.round(n).toLocaleString("pt-BR")}º`;
function tile(ctx, r, it, s, kind) {
  const { x, y, w, h } = r;
  ctx.fillStyle = C.tile;
  ctx.fillRect(x, y, w, h);
  ctx.fillStyle = C.gold;
  ctx.fillRect(x, y, 3 * s, h);
  const px = x + 16 * s;
  const iw = w - 28 * s;
  ctx.textBaseline = "alphabetic";
  font(ctx, 14.5 * s, { weight: "600" });
  ctx.fillStyle = C.dim;
  ctx.fillText(wrap(ctx, it.label + (it.calc ? " *" : ""), iw, 1)[0], px, y + 22 * s);
  // valor + unidade
  const vs = fitSize(ctx, it.value, iw * (it.unit ? 0.72 : 1), 34 * s, 20 * s, { serif: true });
  ctx.fillStyle = C.ink;
  ctx.fillText(it.value, px, y + 22 * s + vs * 1.1);
  if (it.unit) {
    const vw = ctx.measureText(it.value).width;
    font(ctx, 13.5 * s);
    ctx.fillStyle = C.dim;
    ctx.fillText(wrap(ctx, it.unit, iw - vw - 8 * s, 1)[0], px + vw + 8 * s, y + 22 * s + vs * 1.1);
  }
  // posição
  if (it.rank) {
    const ty = y + h - 30 * s;
    ctx.fillStyle = C.track;
    ctx.fillRect(px, ty, iw, 3 * s);
    const mx = px + iw * Math.max(0, Math.min(1, it.rank.pct));
    ctx.fillStyle = C.gold2;
    ctx.beginPath(); ctx.arc(mx, ty + 1.5 * s, 5 * s, 0, Math.PI * 2); ctx.fill();
    font(ctx, 13 * s);
    ctx.fillStyle = C.faint;
    const txt = kind === "uf" ? `${ord(it.rank.nat)} de ${it.rank.natN} UFs`
      : `${ord(it.rank.nat)} de ${it.rank.natN.toLocaleString("pt-BR")} no Brasil · ${ord(it.rank.sub)} de ${it.rank.subN} em ${it.rank.subName}`;
    ctx.fillText(wrap(ctx, txt, iw, 1)[0], px, y + h - 9 * s);
  }
}
function grid(r, n, cols, gap) {
  const rows = Math.ceil(n / cols);
  const tw = (r.w - gap * (cols - 1)) / cols, th = (r.h - gap * (rows - 1)) / rows;
  return Array.from({ length: n }, (_, k) => ({ x: r.x + (k % cols) * (tw + gap), y: r.y + Math.floor(k / cols) * (th + gap), w: tw, h: th }));
}

// --- cartão de números (município / UF) ------------------------------------------------------------------------------
function numbersCard(ctx, app, c, fmt) {
  const { w: W, h: H } = fmt;
  const s = fmt.id === "linkedin" ? 1 : fmt.id === "quadrado" ? 1.12 : 1.5;
  background(ctx, W, H);
  const P = Math.round(Math.min(W, H) * 0.055);
  if (fmt.id === "linkedin") {
    const mapR = { x: P - 6, y: P, w: 400, h: H - 2 * P - 70 };
    const right = { x: mapR.x + mapR.w + 28, y: P - 4, w: W - P - (mapR.x + mapR.w + 28) };
    const yy = header(ctx, right, c, s, { titleSize: 50 });
    const items = c.items.slice(0, 6);
    grid({ x: right.x, y: yy + 6, w: right.w, h: H - P - 84 - (yy + 6) }, items.length, 2, 12).forEach((r, k) => tile(ctx, r, items[k], 0.92, c.kind));
    locatorMap(ctx, app, mapR, c.highlight);
    footer(ctx, { x: P, y: H - P - 82, w: W - 2 * P, h: 82 + P * 0.45 }, c, 0.9);
  } else if (fmt.id === "quadrado") {
    const yy = header(ctx, { x: P, y: P, w: W - 2 * P }, c, s, { titleSize: 60 });
    const mapR = { x: P - 10, y: yy + 4, w: 420, h: 440 };
    const items = c.items.slice(0, 8);
    const colR = { x: mapR.x + mapR.w + 20, y: yy + 4, w: W - P - (mapR.x + mapR.w + 20), h: 440 };
    const cells = [...grid(colR, Math.min(4, items.length), 1, 10)];
    const rest = items.length - cells.length;
    const lowY = colR.y + colR.h + 10;
    if (rest > 0) cells.push(...grid({ x: P, y: lowY, w: W - 2 * P, h: Math.min(Math.ceil(rest / 2) * 122, H - P - 112 - lowY) }, rest, 2, 10));
    cells.forEach((r, k) => tile(ctx, r, items[k], 0.95, c.kind));
    locatorMap(ctx, app, mapR, c.highlight);
    footer(ctx, { x: P, y: H - P - 100, w: W - 2 * P, h: 100 + P * 0.4 }, c, 1.05);
  } else {
    const yy = header(ctx, { x: P, y: P + 40, w: W - 2 * P }, c, s, { titleSize: 62, align: "center" });
    const mapR = { x: P, y: yy + 10, w: W - 2 * P, h: 660 };
    locatorMap(ctx, app, mapR, c.highlight);
    const items = c.items.slice(0, 8);
    grid({ x: P, y: mapR.y + mapR.h + 30, w: W - 2 * P, h: Math.ceil(items.length / 2) * 168 }, items.length, 2, 18).forEach((r, k) => tile(ctx, r, items[k], 1.12, c.kind));
    footer(ctx, { x: P, y: H - P - 150, w: W - 2 * P, h: 150 + P * 0.4 }, c, 1.35);
  }
}

// --- cartão da lente -------------------------------------------------------------------------------------------------
function lensMap(ctx, app, r, c) {
  const w = app.w;
  const map = hexMap(ctx, w, r, (i) => w.colors?.[i] || C.land);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  const rad = Math.max(11, Math.min(r.w, r.h) * 0.026);
  // Marcadores numerados; municípios vizinhos (Saquarema e Maricá) se empurram para fora com uma linha-guia.
  const cx0 = r.x + r.w / 2, cy0 = r.y + r.h / 2;
  const placed = [];
  const marks = [];
  for (const t of c.top || []) {
    if (t.cell == null) continue;
    const [x, y] = map.at(t.cell);
    let mx = x, my = y;
    const free = (a, b) => placed.every(([px, py]) => Math.hypot(a - px, b - py) >= rad * 2.3);
    if (!free(mx, my)) {
      const base = Math.atan2(y - cy0, x - cx0);
      search: for (let d = 1; d <= 6; d++) {
        for (const da of [0, 0.5, -0.5, 1, -1, 1.6, -1.6, 2.3, -2.3, Math.PI]) {
          const a = base + da, nx = x + Math.cos(a) * rad * 2.4 * d, ny = y + Math.sin(a) * rad * 2.4 * d;
          if (free(nx, ny)) { mx = nx; my = ny; break search; }
        }
      }
    }
    placed.push([mx, my]);
    marks.push({ t, x, y, mx, my });
  }
  for (const m of marks) {
    if (m.mx === m.x && m.my === m.y) continue;
    ctx.strokeStyle = "rgba(12,20,29,.9)"; ctx.lineWidth = 4;
    ctx.beginPath(); ctx.moveTo(m.x, m.y); ctx.lineTo(m.mx, m.my); ctx.stroke();
    ctx.strokeStyle = C.gold2; ctx.lineWidth = 1.6;
    ctx.beginPath(); ctx.moveTo(m.x, m.y); ctx.lineTo(m.mx, m.my); ctx.stroke();
    ctx.beginPath(); ctx.arc(m.x, m.y, 3.5, 0, Math.PI * 2); ctx.fillStyle = C.gold2; ctx.fill();
  }
  for (const { t, mx: x, my: y } of marks) {
    ctx.beginPath(); ctx.arc(x, y, rad + 2.5, 0, Math.PI * 2); ctx.fillStyle = "rgba(12,20,29,.9)"; ctx.fill();
    ctx.beginPath(); ctx.arc(x, y, rad, 0, Math.PI * 2); ctx.fillStyle = C.gold2; ctx.fill();
    font(ctx, rad * 1.15, { weight: "700" });
    ctx.fillStyle = "#1a1308";
    ctx.fillText(String(t.k), x, y + 1);
  }
  ctx.textAlign = "left";
  ctx.textBaseline = "alphabetic";
}
function legendBase(ctx, r, lens, s) {
  if (!lens) return r.y;
  let y = r.y;
  ctx.textBaseline = "alphabetic";
  if (lens.format === "category" && lens.categories?.length) {
    const cats = lens.categories.slice(0, 8);
    font(ctx, 14 * s);
    const cols = r.w > 520 * s ? 2 : 1, cw = r.w / cols;
    cats.forEach((cat, k) => {
      const cx = r.x + (k % cols) * cw, cy = y + Math.floor(k / cols) * 24 * s;
      ctx.fillStyle = cat.color || C.land;
      ctx.fillRect(cx, cy, 14 * s, 14 * s);
      ctx.fillStyle = C.ink;
      ctx.fillText(wrap(ctx, cat.name, cw - 26 * s, 1)[0], cx + 22 * s, cy + 12 * s);
    });
    return y + Math.ceil(cats.length / cols) * 24 * s + 6 * s;
  }
  if (!lens.ramp?.length || !lens.domain) return y;
  const rh = 14 * s;
  const gr = ctx.createLinearGradient(r.x, 0, r.x + r.w, 0);
  lens.ramp.forEach((col, i) => gr.addColorStop(i / (lens.ramp.length - 1), col));
  ctx.fillStyle = gr;
  ctx.fillRect(r.x, y, r.w, rh);
  font(ctx, 13.5 * s);
  ctx.fillStyle = C.dim;
  for (let k = 0; k < 5; k++) {
    if (r.w < 430 * s && k % 2) continue; // legenda estreita: três marcas em vez de cinco
    const t = k / 4;
    ctx.textAlign = k === 0 ? "left" : k === 4 ? "right" : "center";
    let lab = "";
    try { lab = formatLensTick(lens, t, k); } catch { lab = ""; }
    ctx.fillRect(r.x + r.w * t - (k === 4 ? 1 : 0), y + rh, 1, 5 * s);
    ctx.fillText(lab, r.x + r.w * t, y + rh + 22 * s);
  }
  ctx.textAlign = "left";
  y += rh + 26 * s;
  font(ctx, 13 * s, { italic: true });
  ctx.fillStyle = C.faint;
  ctx.fillText(wrap(ctx, `${lens.unit || ""}${lens.scale === "log" ? " · escala logarítmica" : ""}`, r.w, 1)[0] || "", r.x, y + 14 * s);
  y += 26 * s;
  if (r.noData) {
    ctx.fillStyle = "#55534d";
    ctx.fillRect(r.x, y + 2 * s, 12 * s, 12 * s);
    font(ctx, 13 * s);
    ctx.fillStyle = C.faint;
    ctx.fillText("sem dado", r.x + 18 * s, y + 13 * s);
    y += 22 * s;
  }
  return y;
}
function topList(ctx, r, c, s) {
  let y = r.y;
  ctx.textBaseline = "alphabetic";
  font(ctx, 13 * s, { weight: "700" });
  spacing(ctx, 2 * s);
  ctx.fillStyle = C.gold;
  ctx.fillText(c.top.length ? "DESTAQUES" : "", r.x, y + 14 * s);
  spacing(ctx, 0);
  if (!c.top.length) {
    if (c.topNote) {
      font(ctx, 14 * s, { italic: true });
      ctx.fillStyle = C.faint;
      const ls = wrap(ctx, c.topNote, r.w, 3);
      ls.forEach((l, k) => ctx.fillText(l, r.x, y + 14 * s + k * 19 * s));
      return y + 14 * s + ls.length * 19 * s;
    }
    return y;
  }
  y += 24 * s;
  const rowH = Math.min(36 * s, (r.h - 50 * s) / c.top.length);
  for (const t of c.top) {
    const cy = y + rowH / 2;
    ctx.beginPath(); ctx.arc(r.x + 12 * s, cy, 11 * s, 0, Math.PI * 2); ctx.fillStyle = C.gold2; ctx.fill();
    ctx.textAlign = "center"; ctx.textBaseline = "middle";
    font(ctx, 13 * s, { weight: "700" }); ctx.fillStyle = "#1a1308";
    ctx.fillText(String(t.k), r.x + 12 * s, cy + 1);
    ctx.textAlign = "right"; font(ctx, 19 * s, { serif: true }); ctx.fillStyle = C.ink;
    ctx.fillText(t.value, r.x + r.w, cy);
    const vw = ctx.measureText(t.value).width;
    ctx.textAlign = "left"; font(ctx, 17 * s);
    ctx.fillStyle = C.ink;
    const name = wrap(ctx, `${t.name}`, r.w - 34 * s - vw - 60 * s, 1)[0];
    ctx.fillText(name, r.x + 32 * s, cy);
    const nw = ctx.measureText(name).width;
    font(ctx, 14 * s); ctx.fillStyle = C.dim;
    ctx.fillText(t.uf, r.x + 38 * s + nw, cy);
    ctx.fillStyle = "rgba(239,228,198,.08)";
    ctx.fillRect(r.x, y + rowH - 1, r.w, 1);
    y += rowH;
  }
  ctx.textBaseline = "alphabetic";
  font(ctx, 12.5 * s, { italic: true });
  ctx.fillStyle = C.faint;
  ctx.fillText(wrap(ctx, c.topNote, r.w, 1)[0], r.x, y + 18 * s);
  return y + 28 * s;
}
/** Descrição da lente no espaço que sobrar entre y0 e y1. */
function describe(ctx, c, x, y0, w, y1, s) {
  const lh = 18 * s, n = Math.floor((y1 - y0 - 10 * s) / lh);
  if (!c.description || n < 2) return;
  font(ctx, 14 * s);
  ctx.fillStyle = C.dim;
  ctx.textBaseline = "alphabetic";
  wrap(ctx, c.description, w, Math.min(n, 6)).forEach((l, k) => ctx.fillText(l, x, y0 + 10 * s + (k + 1) * lh - 4 * s));
}
function lensIcon(ctx, c, x, y, size) {
  const id = c.lens?.icon;
  if (id && hasIcon(id)) { drawIcon(ctx, id, x, y, size, { shadow: true }); return true; }
  return false;
}
function warnLine(ctx, c, x, y, w, s) {
  if (!c.warn) return y;
  font(ctx, 14 * s, { weight: "700" });
  ctx.fillStyle = "#f3a25f";
  ctx.fillText("⚠ " + wrap(ctx, c.warn, w - 20 * s, 1)[0], x, y + 16 * s);
  return y + 26 * s;
}
function lensCard(ctx, app, c, fmt) {
  const { w: W, h: H } = fmt;
  const own = app.w.raw.owner, vals = c.lens?.values;
  let noData = false;
  if (vals && c.lens.format !== "category") for (let i = 0; i < own.length && !noData; i++) if (own[i] >= 0 && vals[i] == null) noData = true;
  const legend = (ctx2, r, lens, s) => legendBase(ctx2, { ...r, noData }, lens, s);
  background(ctx, W, H);
  const P = Math.round(Math.min(W, H) * 0.055);
  if (fmt.id === "linkedin") {
    const mapR = { x: P - 14, y: P - 8, w: 560, h: H - 2 * P + 16 };
    lensMap(ctx, app, mapR, c);
    const rx = mapR.x + mapR.w + 22, rw = W - P - rx;
    let y = header(ctx, { x: rx, y: P - 4, w: rw - 60 }, c, 1, { titleSize: 44 });
    lensIcon(ctx, c, rx + rw - 48, P - 2, 48);
    y = warnLine(ctx, c, rx, y - 4, rw, 1);
    y = legend(ctx, { x: rx, y: y + 4, w: rw }, c.lens, 0.95);
    const ye = topList(ctx, { x: rx, y: y + 6, w: rw, h: Math.min(250, H - P - 92 - (y + 6)) }, c, 0.9);
    describe(ctx, c, rx, ye, rw, H - P - 86, 0.9);
    footer(ctx, { x: rx, y: H - P - 80, w: rw, h: 80 + P * 0.45 }, c, 0.85);
  } else if (fmt.id === "quadrado") {
    let y = header(ctx, { x: P, y: P, w: W - 2 * P - 80 }, c, 1.1, { titleSize: 54 });
    lensIcon(ctx, c, W - P - 64, P, 64);
    y = warnLine(ctx, c, P, y - 6, W - 2 * P, 1.05);
    const fy = H - P - 96;
    const mapR = { x: P - 16, y, w: 600, h: fy - y - 16 };
    lensMap(ctx, app, mapR, c);
    const rx = mapR.x + mapR.w + 16, rw = W - P - rx;
    let ly = legend(ctx, { x: rx, y: y + 10, w: rw }, c.lens, 1);
    const ye = topList(ctx, { x: rx, y: ly + 8, w: rw, h: 250 }, c, 0.95);
    describe(ctx, c, rx, ye, rw, fy - 20, 1);
    footer(ctx, { x: P, y: fy, w: W - 2 * P, h: 96 + P * 0.4 }, c, 1);
  } else {
    let y = header(ctx, { x: P, y: P + 40, w: W - 2 * P }, c, 1.45, { titleSize: 58, align: "center" });
    y = warnLine(ctx, c, P, y, W - 2 * P, 1.3);
    const mapR = { x: P - 20, y: y + 6, w: W - 2 * P + 40, h: 900 };
    lensMap(ctx, app, mapR, c);
    y = legend(ctx, { x: P + 40, y: mapR.y + mapR.h + 20, w: W - 2 * P - 80 }, c.lens, 1.4);
    const ye = topList(ctx, { x: P + 40, y: y + 16, w: W - 2 * P - 80, h: 330 }, c, 1.4);
    describe(ctx, c, P + 40, ye + 4, W - 2 * P - 80, H - P - 160, 1.3);
    footer(ctx, { x: P, y: H - P - 150, w: W - 2 * P, h: 150 + P * 0.4 }, c, 1.35);
  }
}

/** Desenha o cartão `c` no formato `fmtId` e devolve o canvas. */
export function renderCard(app, c, fmtId) {
  const fmt = { id: fmtId, ...FORMATS[fmtId] };
  const cv = document.createElement("canvas");
  cv.width = fmt.w;
  cv.height = fmt.h;
  const ctx = cv.getContext("2d");
  if (c.kind === "lens") lensCard(ctx, app, c, fmt);
  else numbersCard(ctx, app, c, fmt);
  return cv;
}
