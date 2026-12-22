// Doca de lentes: atalhos (terreno + 3 lentes favoritas ou recentes), o botão que abre o seletor
// (ui/seletorLentes.js) e a legenda: nome, ano e fonte da lente, histograma dos hexes cuja escala filtra o mapa, e
// "o que é e como se calcula" sob demanda.
import { compact, esc } from "../format.js";
import { lensScale } from "../world.js";
import { rampColor, parseHex } from "../color.js";
import { glyph } from "./icon.js";
import { ico } from "./icones.js";
import { origem } from "./origem.js";
import { createSeletor } from "./seletorLentes.js";
import { nomeLente, anoLente, fonteLente, origemLente } from "./lenteInfo.js";

export { glyph };

// Whole numbers read as integers, but a real fractional value under 10 keeps 1–2 significant digits so a sparse
// cell (0.34 people/km²) never shows as "0".
const intish = (v) =>
  Number.isInteger(v) || Math.abs(v) >= 10 ? compact(v) : Math.abs(v) < 1 ? String(+v.toPrecision(1)) : v.toFixed(1);

export function formatLensValue(lens, v) {
  if (v == null || !Number.isFinite(v)) return "sem dados";
  switch (lens.format) {
    case "category": return lens.categories?.[Math.round(v)]?.name ?? "sem dados";
    case "usd": return "R$ " + compact(v);
    case "pct": return (v * 100).toFixed(v < 0.1 ? 1 : 0).replace(".", ",") + "%";
    case "int": return intish(v) + (lens.unit?.startsWith("hab") ? " /km²" : lens.unit ? " " + lens.unit : "");
    case "minutes": return v.toFixed(0) + " min";
    case "years": return v.toFixed(1).replace(".", ",") + " anos";
    case "float": return (v < 10 ? v.toFixed(lens.id === "idhm" ? 3 : 1).replace(".", ",") : compact(v)) + (lens.unit && lens.id !== "idhm" ? " " + lens.unit : "");
  }
  if (lens.unit?.includes("$")) return "R$ " + compact(v);
  return (v < 10 ? v.toFixed(1).replace(".", ",") : compact(v)) + (lens.unit?.startsWith("hab") ? " /km²" : "");
}

// A legend tick: the number alone (a long unit such as "adherents per 100 residents" is printed once on the legend's
// unit line instead, so five ticks never overprint), "0" rather than "≤ 0.0" when the scale starts at zero, and
// ≤ / ≥ on the ends because the ramp clamps values beyond its domain.
export function formatLensTick(lens, t, k = -1) {
  const raw = lensValueAt(lens, t);
  const v = lens.format === "int" && Number.isFinite(raw) ? Math.round(raw) : raw; // a count never reads "4.5"
  const short = (lens.format === "int" || lens.format === "float") && lens.unit && lens.unit.length > 4
    && !(lens.format === "int" && lens.unit.startsWith("hab")) ? { ...lens, unit: null } : lens;
  let s = formatLensValue(short, v);
  if (lens.format === "usd") s = s.replace("R$ ", ""); // a unidade já está na legenda
  const zero = Number.isFinite(v) && Math.abs(v) < 1e-9;
  if (zero) s = s.replace(/^((?:R\$ )?)0[.,]0+(?!\d)/, (_, d) => d + "0");
  if (k === 0 && !zero) s = "≤ " + s;
  else if (k === 4) s = "≥ " + s;
  return s;
}

// Value at position t (0..1) along the lens ramp: the inverse of world.js lensScale().
export function lensValueAt(lens, t) {
  const [d0, d1] = lens.domain;
  if (lens.scale === "log") return Math.exp(Math.log(d0) + t * (Math.log(d1) - Math.log(d0)));
  return d0 + t * (d1 - d0);
}

const TERRAIN = { id: null, icon: "terrain", emoji: "🗺️", name: "Terreno" };
const BINS = 40;
const HOVER_HALF = 0.08; // half-width of the hover band, in ramp units
const QUANT = 80; // band edges snap to 1/80 of the ramp so tiny mouse moves don't re-render the map

/**
 * opts: {lenses (lenses.json), sources (sources.json list), w (prepared world), onPick(lens|null), onBand(band|null)}
 */
export function initLensDock(opts) {
  const { lenses: lensFile, w } = opts;
  const lenses = lensFile?.lenses || [];
  const sources = opts.sources || [];
  const byId = new Map(lenses.map((l) => [l.id, l]));
  const quick = document.getElementById("lens-quick");
  const moreBtn = document.getElementById("btn-lenses");
  const legend = document.getElementById("legend");
  let active = null;
  let band = null;
  const histCache = new Map();

  // ---- atalhos + seletor --------------------------------------------------------------------------------------
  const isActive = (l) => (l.id ?? null) === (active?.id ?? null);
  const quickBtn = (l) =>
    `<button class="lens-btn ${isActive(l) ? "active" : ""}" data-id="${esc(l.id ?? "")}" aria-pressed="${isActive(l)}"
      title="${esc(l.id ? l.name : "Relevo e vegetação, sem lente")}">${l.id ? glyph(l, 16) : ico("mapa", 16)}<span>${esc(nomeLente(l))}</span></button>`;
  const seletor = createSeletor({
    lensFile, sources, botao: moreBtn, ativa: () => active,
    pick: (id) => opts.onPick(id ? byId.get(id) || null : null),
    aoAbrir: (on) => opts.onPicker?.(on),
    aoFavoritar: () => renderQuick(),
  });

  let naFila = []; // os atalhos só mudam de lugar quando entra uma lente nova, para os botões não pularem
  function renderQuick() {
    const quer = seletor.atalhos(3);
    if (naFila.length !== quer.length || (active && !naFila.some((l) => l.id === active.id)) || seletor.favoritas.some((id) => quer.some((l) => l.id === id) && !naFila.some((l) => l.id === id))) naFila = quer;
    quick.innerHTML = [TERRAIN, ...naFila].map(quickBtn).join("");
    moreBtn.innerHTML = `${ico("lentes", 16)}<span>Todas as lentes</span><i>${lenses.length}</i>`;
    moreBtn.title = "Escolher entre todas as lentes (L passa para a próxima)";
    moreBtn.hidden = !lenses.length;
  }
  quick.onclick = (e) => {
    const b = e.target.closest("button[data-id]");
    if (b) opts.onPick(b.dataset.id ? byId.get(b.dataset.id) || null : null);
  };
  moreBtn.onclick = () => (seletor.aberto ? seletor.fecha() : seletor.abre());

  // ---- legend ---------------------------------------------------------------------------------------------------
  function histogram(lens) {
    if (histCache.has(lens.id)) return histCache.get(lens.id);
    const counts = new Array(BINS).fill(0);
    const t = lensScale(lens);
    const owner = w.raw.owner;
    let n = 0;
    for (let i = 0; i < lens.values.length; i++) {
      const v = lens.values[i];
      if (v == null || owner[i] < 0) continue;
      const tv = t(v);
      if (!Number.isFinite(tv)) continue;
      counts[Math.max(0, Math.min(BINS - 1, Math.floor(tv * BINS)))]++;
      n++;
    }
    const h = { counts, n, max: Math.max(1, ...counts) };
    histCache.set(lens.id, h);
    return h;
  }

  // Cabeçalho da legenda: a lente que está no mapa, com o ano, a fonte e o botão de origem.
  const cabecalho = (l) => `
      <div class="lg-head"><span class="lg-ic">${glyph(l, 18)}</span>
        <div class="lg-tit"><span class="title">${esc(nomeLente(l))}</span>
          <span class="lg-src">${esc([anoLente(l, sources), fonteLente(l, sources)].filter(Boolean).join(", "))}${l.source ? origem(origemLente(l, sources)) : ""}</span></div>
        <button class="icon-btn lg-close" aria-label="Desligar a lente e voltar ao terreno" title="Voltar ao terreno">${ico("fechar", 16)}</button></div>`;
  const explica = (l) => `
      <details class="lg-det"${legendExpanded ? " open" : ""}><summary>O que é e como se calcula${ico("seta", 16)}</summary>
        ${l.description ? `<p>${esc(l.description)}</p>` : ""}${l.formula ? `<p><b>Conta:</b> ${esc(l.formula)}</p>` : ""}
        ${l.note ? `<p class="lg-note">${esc(l.note)}</p>` : ""}
        <p class="lg-dica">${isCategorical(l) ? "Toque numa categoria para ver só ela no mapa." : "Arraste na escala para ver no mapa só aquela faixa de valores."}</p></details>`;
  function ligaCabecalho() {
    legend.querySelector(".lg-close").onclick = () => opts.onPick(null);
    legend.querySelector(".lg-det").ontoggle = (e) => { legendExpanded = e.target.open; };
  }

  // Categorical lenses (format "category"): values are indices into lens.categories, whose colours are the ramp
  // stops (domain [0, n-1], linear), so world.js colours them exactly. The legend is a row of swatches; clicking
  // one shows only that category (the same band mechanism as the histogram).
  const isCategorical = (l) => l?.format === "category" && Array.isArray(l.categories) && l.categories.length > 0;
  const catBand = (l, k) => {
    const n = l.categories.length;
    if (n < 2) return [-Infinity, Infinity];
    const h = 0.5 / (n - 1);
    return [k === 0 ? -Infinity : k / (n - 1) - h, k === n - 1 ? Infinity : k / (n - 1) + h];
  };
  const catCounts = (l) => {
    const key = `cat:${l.id}`;
    if (histCache.has(key)) return histCache.get(key);
    const counts = new Array(l.categories.length).fill(0);
    const owner = w.raw.owner;
    for (let i = 0; i < l.values.length; i++) {
      const v = l.values[i];
      if (v == null || owner[i] < 0) continue;
      const k = Math.round(v);
      if (k >= 0 && k < counts.length) counts[k]++;
    }
    histCache.set(key, counts);
    return counts;
  };

  function renderCategoricalLegend(l) {
    const counts = catCounts(l);
    const sw = l.categories.map((c, k) => `<button type="button" class="lg-cat" data-k="${k}" aria-pressed="false"
        title="${esc(c.description || c.name)} (${counts[k]} hexes)"><i style="background:${esc(c.color || l.ramp[k] || "#888")}"></i><span>${esc(c.name)}</span></button>`).join("");
    legend.hidden = false;
    legend.innerHTML = `${cabecalho(l)}
      <div class="lg-cats" role="group" aria-label="Categorias de ${esc(l.name)}: escolha uma para ver só ela">${sw}</div>
      <div class="lg-hint" aria-live="polite"></div>${explica(l)}`;
    ligaCabecalho();
    legend.querySelector(".lg-cats").onclick = (e) => {
      const b = e.target.closest(".lg-cat");
      if (!b) return;
      const nb = catBand(l, +b.dataset.k);
      setBand(same(nb, band) ? null : nb);
    };
  }

  function showCategoricalBand() {
    const l = active;
    const hint = legend.querySelector(".lg-hint");
    let picked = -1;
    legend.querySelectorAll(".lg-cat").forEach((b) => {
      const on = !!band && same(catBand(l, +b.dataset.k), band);
      if (on) picked = +b.dataset.k;
      b.classList.toggle("on", on);
      b.setAttribute("aria-pressed", String(on));
    });
    legend.querySelector(".lg-cats")?.classList.toggle("filtered", !!band);
    if (hint) {
      hint.textContent = picked >= 0 ? `Mostrando só ${l.categories[picked].name}` : "";
      hint.classList.toggle("on", picked >= 0);
    }
  }

  let legendExpanded = false;
  function renderLegend() {
    if (!active) {
      legend.hidden = true;
      legend.innerHTML = "";
      return;
    }
    const l = active;
    if (isCategorical(l)) return renderCategoricalLegend(l);
    const ticks = [0, 0.25, 0.5, 0.75, 1]
      .map((t, k) => `<span style="left:${t * 100}%;transform:translateX(-${t * 100}%)">${esc(formatLensTick(l, t, k))}</span>`)
      .join("");
    legend.hidden = false;
    legend.innerHTML = `${cabecalho(l)}
      <div class="lg-scale" role="slider" tabindex="0" aria-label="Destacar uma faixa de valores de ${esc(l.name)}. Arraste ou use as setas; Esc limpa."
        aria-valuemin="0" aria-valuemax="100" aria-valuenow="50">
        <canvas class="lg-hist" aria-hidden="true"></canvas>
        <div class="ramp" style="background:linear-gradient(90deg, ${l.ramp.map(esc).join(",")})"><div class="band-mark" hidden></div></div>
      </div>
      <div class="ticks">${ticks}</div>
      ${l.unit ? `<div class="lg-unit">${esc(l.unit)}</div>` : ""}
      <div class="lg-hint" aria-live="polite"></div>${explica(l)}`;
    ligaCabecalho();
    wireScale(legend.querySelector(".lg-scale"));
    drawHist();
  }

  function drawHist() {
    const cv = legend.querySelector(".lg-hist");
    if (!cv || !active) return;
    const dpr = window.devicePixelRatio || 1;
    const cssW = cv.clientWidth || 256, cssH = cv.clientHeight || 38;
    if (cv.width !== Math.round(cssW * dpr)) cv.width = Math.round(cssW * dpr);
    if (cv.height !== Math.round(cssH * dpr)) cv.height = Math.round(cssH * dpr);
    const ctx = cv.getContext("2d");
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    if (!active.ramp) return;
    ctx.clearRect(0, 0, cssW, cssH);
    const h = histogram(active);
    const stops = active.ramp.map(parseHex);
    const bw = cssW / BINS;
    for (let b = 0; b < BINS; b++) {
      const c = h.counts[b];
      if (!c) continue;
      const tc = (b + 0.5) / BINS;
      const hh = Math.max(1.5, Math.sqrt(c / h.max) * (cssH - 2));
      const inBand = !band || (tc >= band[0] && tc <= band[1]);
      const [r, g, bl] = rampColor(stops, tc);
      ctx.fillStyle = `rgba(${r | 0},${g | 0},${bl | 0},${inBand ? 1 : 0.22})`;
      ctx.fillRect(b * bw + 0.5, cssH - hh, Math.max(1, bw - 1), hh);
    }
    ctx.fillStyle = "rgba(201,164,92,.45)";
    ctx.fillRect(0, cssH - 1, cssW, 1);
  }

  function showBand() {
    if (isCategorical(active)) return showCategoricalBand();
    const mark = legend.querySelector(".band-mark");
    const hint = legend.querySelector(".lg-hint");
    const scale = legend.querySelector(".lg-scale");
    if (!mark || !active) return;
    if (!band) {
      mark.hidden = true;
      hint.textContent = "";
      hint.classList.remove("on");
    } else {
      const a = Math.max(0, band[0]), b = Math.min(1, band[1]);
      mark.hidden = false;
      mark.style.left = a * 100 + "%";
      mark.style.width = Math.max(0.5, (b - a) * 100) + "%";
      const lo = band[0] <= 0 ? "≤ " + formatLensValue(active, lensValueAt(active, b)) : null;
      const hi = band[1] >= 1 ? "≥ " + formatLensValue(active, lensValueAt(active, a)) : null;
      const txt = band[0] <= 0 && band[1] >= 1 ? "todos os valores"
        : lo || hi || `${formatLensValue(active, lensValueAt(active, a))} – ${formatLensValue(active, lensValueAt(active, b))}`;
      hint.textContent = `Mostrando só ${txt}`;
      hint.classList.add("on");
      scale.setAttribute("aria-valuenow", String(Math.round(((a + b) / 2) * 100)));
    }
    drawHist();
  }

  // Normalise a raw [t0, t1] into a quantised band that reaches past the ends of the ramp when it touches them
  // (so "the top" includes values above the domain).
  function normBand(t0, t1) {
    let a = Math.min(t0, t1), b = Math.max(t0, t1);
    a = Math.round(a * QUANT) / QUANT;
    b = Math.round(b * QUANT) / QUANT;
    if (b - a < 1 / QUANT) b = a + 1 / QUANT;
    return [a <= 0 ? -Infinity : a, b >= 1 ? Infinity : b];
  }
  const same = (p, q) => (p === q) || (p && q && p[0] === q[0] && p[1] === q[1]);
  function setBand(b) {
    if (same(b, band)) return;
    band = b;
    showBand();
    opts.onBand(b);
  }

  function wireScale(el) {
    let dragFrom = null;
    let center = 0.5;
    const tAt = (e) => {
      const r = el.getBoundingClientRect();
      return Math.max(0, Math.min(1, (e.clientX - r.left) / Math.max(1, r.width)));
    };
    el.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      dragFrom = tAt(e);
      setBand(normBand(dragFrom - HOVER_HALF / 2, dragFrom + HOVER_HALF / 2));
    });
    el.addEventListener("pointermove", (e) => {
      const t = tAt(e);
      center = t;
      if (dragFrom != null) {
        if (Math.abs(t - dragFrom) > 0.01) setBand(normBand(dragFrom, t));
      } else if (e.pointerType === "mouse") {
        // Near either end the band runs off the ramp, so "the top" includes values above the domain.
        let a = t - HOVER_HALF, b = t + HOVER_HALF;
        if (b > 0.96) b = 1;
        if (a < 0.04) a = 0;
        setBand(normBand(a, b));
      }
    });
    const end = (e) => {
      if (dragFrom == null) return;
      const wasTap = Math.abs(tAt(e) - dragFrom) <= 0.01;
      dragFrom = null;
      // Touch: a tap with no drag clears the highlight; a drag keeps it until the next tap.
      if (e.pointerType !== "mouse" && wasTap) setBand(null);
    };
    el.addEventListener("pointerup", end);
    el.addEventListener("pointercancel", () => (dragFrom = null));
    el.addEventListener("pointerleave", (e) => {
      if (e.pointerType === "mouse" && dragFrom == null) setBand(null);
    });
    el.addEventListener("keydown", (e) => {
      const step = { ArrowRight: 0.05, ArrowUp: 0.05, ArrowLeft: -0.05, ArrowDown: -0.05 }[e.key];
      if (step) {
        e.preventDefault();
        center = Math.max(0, Math.min(1, center + step));
        setBand(normBand(center - HOVER_HALF, center + HOVER_HALF));
      } else if (e.key === "Escape" && band) {
        e.stopPropagation();
        setBand(null);
      }
    });
    el.addEventListener("blur", () => band && dragFrom == null && setBand(null));
  }

  window.addEventListener("resize", () => drawHist());

  return {
    // Called by main whenever the lens changes (band is reset by main at the same time).
    render(lens, b = null) {
      active = lens;
      band = b;
      legend.classList.remove("carregando");
      renderQuick();
      seletor.atualiza();
      renderLegend();
      showBand();
    },
    remember(id) {
      seletor.lembra(id);
      renderQuick();
    },
    /** Os valores da lente escolhida ainda estão chegando: a legenda diz isso. */
    loading(lens) {
      legend.hidden = false;
      legend.classList.add("carregando");
      legend.innerHTML = `<div class="lg-head"><span class="lg-ic">${glyph(lens, 18)}</span><div class="lg-tit"><span class="title">${esc(nomeLente(lens))}</span><span class="lg-src">Carregando os valores…</span></div></div>`;
    },
    openPicker: (tema) => seletor.abre(tema),
    closePicker: (devolve) => seletor.fecha(devolve),
    temTema: seletor.temTema,
    clearBand() { setBand(null); },
    get pickerOpen() { return seletor.aberto; },
    get band() { return band; },
  };
}
