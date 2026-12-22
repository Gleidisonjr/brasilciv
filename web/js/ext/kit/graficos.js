// Gráficos básicos dos painéis, em SVG/HTML, sem dependências: barras, linha (e colunas no tempo), pirâmide,
// dispersão e composição. Cores: paleta categórica da skill dataviz (modo escuro), na ordem fixa, conferida com
// scripts/validate_palette.js sobre a superfície do painel (#141f2b): todas as provas passam. Todo gráfico de linha
// tem dica (mouse, dedo e setas do teclado) e tabela com os mesmos números.
import { esc, num, pct } from "./fmt.js";
import { tabela, detalhes } from "./pecas.js";

export const CORES = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef", "#eb6263"];
export const NEUTRA = "#7a8592"; // "outros"
export const POS = CORES[0], NEG = CORES[1];
const FUNDO = "#141f2b";

/** Texto preto ou branco sobre uma cor de preenchimento. */
const tinta = (hex) => {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255).map((c) => (c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b > 0.34 ? "#0b0b0b" : "#ffffff";
};

export const legenda = (itens) => `<ul class="k-leg">${itens.map((s) =>
  `<li><i class="${s.traco ? "traco" : ""}" style="background:${s.cor}"></i><span>${esc(s.nome)}${s.valor != null ? ` <b>${s.valor}</b>` : ""}${s.sub ? ` <small>${s.sub}</small>` : ""}</span></li>`).join("")}</ul>`;

/**
 * Composição de um total. partes: [{nome, v, cor?, sub?}]; fmt(v) escreve o valor (null: só a parcela). A barra mostra a parcela quando cabe;
 * a legenda traz nome, valor e parcela de cada parte.
 */
export function composicao(partes, { fmt = (v) => num(v), total = null, rotulo = "Composição", legenda: comLegenda = true, fina = false } = {}) {
  const ps = partes.map((p, i) => ({ ...p, cor: p.cor || CORES[i % CORES.length] })).filter((p) => p.v > 0);
  const tot = total ?? ps.reduce((s, p) => s + p.v, 0);
  if (!(tot > 0)) return "";
  return `<div class="k-comp${fina ? " fina" : ""}" role="img" aria-label="${esc(`${rotulo}: ${ps.map((p) => `${p.nome} ${pct(p.v / tot)}`).join(", ")}`)}">${ps.map((p) => {
    const f = p.v / tot;
    return `<i style="flex:${f} 1 0;background:${p.cor};color:${tinta(p.cor)}" title="${esc(fmt ? `${p.nome}: ${fmt(p.v)} (${pct(f)})` : `${p.nome}: ${pct(f)}`)}">${!fina && f >= 0.12 ? pct(f, 0) : ""}</i>`;
  }).join("")}</div>${comLegenda ? legenda(ps.map((p) => ({ nome: p.nome, cor: p.cor, valor: fmt ? esc(fmt(p.v)) : pct(p.v / tot), sub: `${fmt ? pct(p.v / tot) : ""}${p.sub ? `, ${esc(p.sub)}` : ""}` }))) : ""}`;
}

/**
 * Barras horizontais. itens: [{nome, v, texto, sub?, chave?, on?}]. chave torna a linha clicável (data-chave).
 * ref: {v, nome} desenha um traço de referência (mediana).
 */
export function barras(itens, { cor = CORES[0], numeradas = true, max = null, ref = null } = {}) {
  if (!itens.length) return "";
  const lo = Math.min(0, ...itens.map((i) => i.v)), hi = max ?? Math.max(...itens.map((i) => i.v), ref?.v ?? -Infinity, 0);
  const esp = hi - lo || 1, x = (v) => ((v - lo) / esp) * 100;
  return `<ol class="k-barras${numeradas ? "" : " semn"}">${itens.map((it, i) => {
    const a = x(Math.min(0, it.v)), l = Math.max(it.v ? 0.6 : 0, x(Math.max(0, it.v)) - a);
    const miolo = `${numeradas ? `<span class="k-b-n">${i + 1}</span>` : ""}<span class="k-b-l">${esc(it.nome)}${it.sub ? ` <small>${esc(it.sub)}</small>` : ""}</span>
      <span class="k-b-v">${it.texto}</span><span class="k-b-t"><i style="left:${a.toFixed(1)}%;width:${l.toFixed(1)}%;background:${it.cor || cor}"></i>${ref ? `<u style="left:${x(ref.v).toFixed(1)}%" title="${esc(ref.nome)}"></u>` : ""}</span>`;
    return `<li class="${it.on ? "on" : ""}">${it.chave != null ? `<button type="button" class="k-b" data-chave="${esc(it.chave)}">${miolo}</button>` : `<div class="k-b">${miolo}</div>`}</li>`;
  }).join("")}</ol>`;
}

/** Pirâmide etária em % da população; h0/m0 (censo anterior) como traço claro. Devolve HTML com legenda. */
export function piramide(grupos, h, m, h0 = null, m0 = null, { ano = "2022", ano0 = "2010" } = {}) {
  const som = (a) => a.reduce((x, y) => x + y, 0);
  const t = som(h) + som(m) || 1, t0 = h0 ? som(h0) + som(m0) || 1 : 1;
  let mx = 0;
  grupos.forEach((_, g) => { mx = Math.max(mx, h[g] / t, m[g] / t, h0 ? h0[g] / t0 : 0, h0 ? m0[g] / t0 : 0); });
  mx = Math.ceil(mx * 100) / 100 || 0.01;
  const int = (v) => num(v, 0);
  const linhas = grupos.map((_, i) => {
    const g = grupos.length - 1 - i, H = h[g] / t, M = m[g] / t; // mais velhos em cima
    const dica = `${grupos[g]} anos: homens ${int(h[g])} (${pct(H)}), mulheres ${int(m[g])} (${pct(M)})${h0 ? `; em ${ano0}: ${pct(h0[g] / t0)} e ${pct(m0[g] / t0)}` : ""}`;
    const lado = (v, v0, cls, cor) => `<span class="k-pi-l ${cls}"><i style="width:${(v / mx * 100).toFixed(1)}%;background:${cor}"></i>${v0 != null ? `<u style="${cls === "h" ? "right" : "left"}:${(v0 / mx * 100).toFixed(1)}%"></u>` : ""}</span>`;
    return `<div class="k-pi-r" title="${esc(dica)}">${lado(H, h0 ? h0[g] / t0 : null, "h", CORES[0])}<b>${grupos[g]}</b>${lado(M, h0 ? m0[g] / t0 : null, "m", CORES[1])}</div>`;
  }).join("");
  const tab = tabela(["Idade", { t: "Homens", n: 1 }, { t: "%", n: 1 }, { t: "Mulheres", n: 1 }, { t: "%", n: 1 }],
    grupos.map((_, i) => { const g = grupos.length - 1 - i; return [grupos[g], int(h[g]), pct(h[g] / t), int(m[g]), pct(m[g] / t)]; }), { alta: true });
  return `${legenda([{ nome: `Homens, ${ano}`, cor: CORES[0] }, { nome: `Mulheres, ${ano}`, cor: CORES[1] }, ...(h0 ? [{ nome: `Censo ${ano0}`, cor: "#efe4c6", traco: true }] : [])])}
    <div class="k-pi" role="img" aria-label="Pirâmide etária em porcentagem da população: homens à esquerda, mulheres à direita">${linhas}
    <div class="k-pi-e"><span>${pct(mx, 0)}</span><span>% da população</span><span>${pct(mx, 0)}</span></div></div>${detalhes("Tabela da pirâmide", tab)}`;
}

export function marcas(lo, hi, n = 4) {
  if (lo === hi) { lo -= 1; hi += 1; }
  const p0 = (hi - lo) / n, mag = 10 ** Math.floor(Math.log10(p0));
  const p = [1, 2, 2.5, 5, 10].map((k) => k * mag).find((s) => s >= p0 * 0.999) || 10 * mag;
  const out = [];
  for (let v = Math.floor(lo / p) * p; v <= hi + p * 0.5; v += p) out.push(+v.toFixed(10));
  return out;
}

/**
 * Gráfico no tempo. host: elemento vazio. x: [rótulos ordenados]; series: [{nome, v: [números|null], cor?}].
 * opções: tipo "linha" | "colunas" (uma série, sinal pela cor) | "pilha" (colunas empilhadas), fmt(v) para dica e
 * tabela, eixo(v) para o eixo, rotX(x, i) texto do eixo x ou null, zero, altura, titulo, dicaX(x).
 */
export function noTempo(host, x, series, op = {}) {
  const { tipo = "linha", fmt = (v) => num(v, 2), eixo = fmt, rotX = null, zero = tipo !== "linha", altura = 200, titulo = "", dicaX = (v) => v, tabela: comTab = true, largura = 0 } = op;
  host.textContent = "";
  host.classList.add("k-graf");
  const n = x.length, S = series.map((s, k) => ({ ...s, cor: s.cor || CORES[k % CORES.length] }));
  const pilha = tipo === "pilha", col = tipo === "colunas" || pilha;
  const somas = pilha ? x.map((_, i) => S.reduce((a, s) => a + (s.v[i] || 0), 0)) : null;
  const todos = (pilha ? somas : S.flatMap((s) => s.v)).filter((v) => v != null && Number.isFinite(v));
  if (todos.length < 2) { host.innerHTML = `<p class="k-nota">Sem série para mostrar.</p>`; return; }
  let lo = Math.min(...todos), hi = Math.max(...todos);
  if (zero) { lo = Math.min(0, lo); hi = Math.max(0, hi); } else { const f = (hi - lo) * 0.05 || Math.abs(hi) * 0.05 || 1; lo -= f; hi += f; if (todos.every((v) => v >= 0)) lo = Math.max(0, lo); }
  const tk = marcas(lo, hi);
  lo = Math.min(lo, tk[0]); hi = Math.max(hi, tk.at(-1));
  const W = Math.max(260, Math.round(largura || host.clientWidth || 440)), H = altura;
  const rot = tk.map((t) => eixo(t));
  const L = Math.min(96, Math.max(30, 10 + Math.max(...rot.map((r) => String(r).length)) * 6.7)), R = 12, T = 10, B = 26;
  const iw = W - L - R, ih = H - T - B, bw = iw / n;
  const X = (i) => L + (col ? (i + 0.5) * bw : n === 1 ? iw / 2 : (i / (n - 1)) * iw), Y = (v) => T + ih - ((v - lo) / (hi - lo)) * ih;
  let ult = -1e9;
  const passo = Math.max(1, Math.ceil(n / Math.max(3, Math.floor(iw / 48))));
  const xt = x.map((v, i) => {
    const r = rotX ? rotX(v, i) : i % passo === 0 ? v : null;
    if (r == null || X(i) - ult < 44) return "";
    ult = X(i);
    return `<text x="${X(i).toFixed(1)}" y="${H - 7}" text-anchor="${i === 0 && !col ? "start" : i === n - 1 && !col ? "end" : "middle"}">${esc(r)}</text>`;
  }).join("");
  let marcasS = "";
  if (pilha) {
    const g = bw > 5 ? 1 : 0.4;
    x.forEach((_, i) => { let a = 0; S.forEach((s) => { const v = s.v[i] || 0; if (v > 0) marcasS += `<rect x="${(X(i) - bw / 2 + g).toFixed(1)}" width="${Math.max(0.8, Math.min(24, bw - 2 * g)).toFixed(1)}" y="${Y(a + v).toFixed(1)}" height="${Math.max(0, Y(a) - Y(a + v) - (a ? 1.5 : 0)).toFixed(1)}" fill="${s.cor}"/>`; a += v; }); });
  } else if (col) {
    const g = bw > 5 ? 1 : 0.2;
    S[0].v.forEach((v, i) => { if (v != null) marcasS += `<rect x="${(X(i) - bw / 2 + g).toFixed(1)}" width="${Math.max(0.6, bw - 2 * g).toFixed(1)}" y="${Math.min(Y(0), Y(v)).toFixed(1)}" height="${Math.max(0.5, Math.abs(Y(v) - Y(0))).toFixed(1)}" rx="${Math.min(2, bw / 4)}" fill="${v >= 0 ? POS : NEG}"/>`; });
  } else {
    marcasS = S.map((s) => {
      let d = "", pen = false;
      s.v.forEach((v, i) => { if (v == null || !Number.isFinite(v)) { pen = false; return; } d += `${pen ? "L" : "M"}${X(i).toFixed(1)},${Y(v).toFixed(1)}`; pen = true; });
      return `<path d="${d}" fill="none" stroke="${s.cor}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>`;
    }).join("");
  }
  host.innerHTML = `${titulo ? `<p class="k-graf-t">${esc(titulo)}</p>` : ""}${S.length > 1 ? legenda(S.map((s) => ({ nome: s.nome, cor: s.cor, traco: !col }))) : ""}
    <div class="k-graf-p"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`${titulo || S.map((s) => s.nome).join(", ")}, de ${dicaX(x[0])} a ${dicaX(x[n - 1])}`)}">
      ${tk.map((t, i) => `<line class="${t === 0 && lo < 0 ? "zero" : "grade"}" x1="${L}" x2="${W - R}" y1="${Y(t).toFixed(1)}" y2="${Y(t).toFixed(1)}"/><text x="${L - 6}" y="${(Y(t) + 4).toFixed(1)}" text-anchor="end">${esc(rot[i])}</text>`).join("")}${xt}${marcasS}
      <line class="cruz" y1="${T}" y2="${T + ih}" visibility="hidden"/>${col ? "" : S.map((s) => `<circle r="4" fill="${s.cor}" stroke="${FUNDO}" stroke-width="2" visibility="hidden"/>`).join("")}
      <rect class="alvo" x="${L}" y="${T}" width="${iw}" height="${ih}" fill="transparent" tabindex="0" aria-label="Use as setas para ler os valores"/></svg>
      <div class="k-dica" hidden></div></div>
    ${comTab ? detalhes("Tabela", "") : ""}`;
  const svg = host.querySelector("svg"), dica = host.querySelector(".k-dica"), cruz = svg.querySelector(".cruz"), pts = [...svg.querySelectorAll("circle")], alvo = svg.querySelector(".alvo");
  let cur = n - 1;
  const mostra = (i) => {
    cur = Math.max(0, Math.min(n - 1, i));
    cruz.setAttribute("x1", X(cur)); cruz.setAttribute("x2", X(cur)); cruz.setAttribute("visibility", "visible");
    pts.forEach((c, k) => { const v = S[k].v[cur]; c.setAttribute("visibility", v == null ? "hidden" : "visible"); if (v != null) { c.setAttribute("cx", X(cur)); c.setAttribute("cy", Y(v)); } });
    dica.innerHTML = `<b>${esc(dicaX(x[cur]))}</b>${S.map((s) => `<div><i style="background:${tipo === "colunas" ? (s.v[cur] >= 0 ? POS : NEG) : s.cor}"></i><strong>${esc(fmt(s.v[cur]))}</strong>${S.length > 1 ? ` ${esc(s.nome)}` : ""}</div>`).join("")}${pilha ? `<div>Total <strong>${esc(fmt(somas[cur]))}</strong></div>` : ""}`;
    dica.hidden = false;
    const r = svg.getBoundingClientRect(), px = (X(cur) / W) * r.width;
    dica.style.left = `${Math.max(0, px + 12 + dica.offsetWidth > r.width ? px - 12 - dica.offsetWidth : px + 12)}px`;
  };
  const some = () => { dica.hidden = true; cruz.setAttribute("visibility", "hidden"); pts.forEach((c) => c.setAttribute("visibility", "hidden")); };
  const em = (e) => { const r = svg.getBoundingClientRect(), p = ((e.clientX - r.left) / r.width) * W; return col ? Math.floor((p - L) / bw) : Math.round(((p - L) / iw) * (n - 1)); };
  alvo.addEventListener("pointermove", (e) => mostra(em(e)));
  alvo.addEventListener("pointerdown", (e) => mostra(em(e)));
  alvo.addEventListener("pointerleave", some);
  alvo.addEventListener("focus", () => alvo.matches(":focus-visible") && mostra(cur));
  alvo.addEventListener("blur", some);
  alvo.addEventListener("keydown", (e) => { const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (d) { mostra(cur + d); e.preventDefault(); e.stopPropagation(); } });
  const det = host.querySelector("details");
  det?.addEventListener("toggle", () => {
    if (!det.open || det.querySelector("table")) return;
    det.insertAdjacentHTML("beforeend", tabela(["Período", ...S.map((s) => ({ t: esc(s.nome), n: 1 }))], x.map((v, i) => [esc(dicaX(v)), ...S.map((s) => esc(fmt(s.v[i])))]).reverse(), { alta: true }));
  });
}

/** Linha de tendência miúda, sem eixos, com o último ponto marcado. */
export function faisca(vals, { cor = CORES[0], w = 150, h = 34, marca = null, rotulo = "" } = {}) {
  const v = vals.filter((x) => x != null);
  if (v.length < 2) return "";
  const lo = Math.min(...v), hi = Math.max(...v), X = (i) => 4 + (i / (vals.length - 1)) * (w - 8), Y = (y) => h - 5 - ((y - lo) / (hi - lo || 1)) * (h - 10);
  let d = "", pen = false, fim = null;
  vals.forEach((y, i) => { if (y == null) { pen = false; return; } d += `${pen ? "L" : "M"}${X(i).toFixed(1)},${Y(y).toFixed(1)}`; pen = true; fim = i; });
  const k = marca ?? fim;
  return `<svg class="k-faisca" viewBox="0 0 ${w} ${h}" ${rotulo ? `role="img" aria-label="${esc(rotulo)}"` : 'aria-hidden="true"'}><path d="${d}" fill="none" stroke="${cor}" stroke-width="2" stroke-linejoin="round"/>${vals[k] != null ? `<circle cx="${X(k).toFixed(1)}" cy="${Y(vals[k]).toFixed(1)}" r="4" fill="${cor}" stroke="${FUNDO}" stroke-width="2"/>` : ""}</svg>`;
}

/**
 * Dispersão com medianas. pts: [{x, y, nome, chave}]; op: {rotX, rotY, fmtX, fmtY, eixoX, eixoY, logX, medX, medY, sel, onPick}.
 * Eixos cortados nos percentis 1 e 99; os extremos ficam na borda.
 */
export function dispersao(host, pts, op) {
  const { rotX, rotY, fmtX, fmtY, eixoX = fmtX, eixoY = fmtY, logX = false, medX = null, medY = null, sel = null, onPick = null, titulo = "" } = op;
  host.classList.add("k-graf");
  const W = Math.max(280, host.clientWidth || 440), H = Math.round(Math.min(330, W * 0.74)), B = 44, R = 12, T = 14;
  const q = (a, p) => { const s = [...a].sort((m, n) => m - n); return s[Math.floor(p * (s.length - 1))]; };
  const xs = pts.map((p) => p.x), ys = pts.map((p) => p.y), lx = (v) => (logX ? Math.log10(Math.max(v, 1)) : v);
  let x0 = lx(q(xs, 0.01)), x1 = lx(q(xs, 0.99)), y0 = q(ys, 0.01), y1 = q(ys, 0.99);
  if (x1 <= x0) x1 = x0 + 1;
  if (y1 <= y0) y1 = y0 + 1;
  const div = (a, b, n) => Array.from({ length: n + 1 }, (_, i) => a + ((b - a) * i) / n);
  const tx = div(x0, x1, W < 380 ? 3 : 4).map((t) => (logX ? 10 ** t : t)), ty = div(y0, y1, 4);
  const L = 12 + Math.max(...ty.map((t) => eixoY(t).length)) * 6.8;
  const lim = (v) => Math.min(1, Math.max(0, v));
  const X = (v) => L + (W - L - R) * lim((lx(v) - x0) / (x1 - x0)), Y = (v) => T + (H - T - B) * (1 - lim((v - y0) / (y1 - y0)));
  const eu = sel != null ? pts.find((p) => p.chave === sel) : null;
  host.innerHTML = `${titulo ? `<p class="k-graf-t">${esc(titulo)}</p>` : ""}<div class="k-graf-p"><svg viewBox="0 0 ${W} ${H}" role="img" aria-label="${esc(`Dispersão de ${rotX} e ${rotY}, ${pts.length} municípios`)}">
    ${tx.map((t, i) => `<line class="grade" x1="${X(t)}" x2="${X(t)}" y1="${T}" y2="${H - B}"/><text x="${X(t)}" y="${H - B + 16}" text-anchor="${i === 0 ? "start" : i === tx.length - 1 ? "end" : "middle"}">${esc(eixoX(t))}</text>`).join("")}
    ${ty.map((t) => `<line class="grade" x1="${L}" x2="${W - R}" y1="${Y(t)}" y2="${Y(t)}"/><text x="${L - 6}" y="${Y(t) + 4}" text-anchor="end">${esc(eixoY(t))}</text>`).join("")}
    <g class="k-pts">${pts.map((p) => (p === eu ? "" : `<circle cx="${(p.px = X(p.x)).toFixed(1)}" cy="${(p.py = Y(p.y)).toFixed(1)}" r="3"/>`)).join("")}</g>
    ${medX != null ? `<line class="med" x1="${X(medX)}" x2="${X(medX)}" y1="${T}" y2="${H - B}"/><text class="medt" x="${X(medX) + (X(medX) > W * 0.62 ? -5 : 5)}" y="${T + 10}" text-anchor="${X(medX) > W * 0.62 ? "end" : "start"}">mediana ${esc(eixoX(medX))}</text>` : ""}
    ${medY != null ? `<line class="med" x1="${L}" x2="${W - R}" y1="${Y(medY)}" y2="${Y(medY)}"/><text class="medt" x="${W - R - 2}" y="${Y(medY) - 5}" text-anchor="end">mediana ${esc(eixoY(medY))}</text>` : ""}
    ${eu ? `<circle class="eu" cx="${(eu.px = X(eu.x))}" cy="${(eu.py = Y(eu.y))}" r="7"/>` : ""}
    <circle class="foco" r="6" visibility="hidden"/>
    <text class="eixo" x="${L + (W - L - R) / 2}" y="${H - 6}" text-anchor="middle">${esc(rotX)}${logX ? " (escala log)" : ""}</text></svg><div class="k-dica" hidden></div></div>`;
  const svg = host.querySelector("svg"), dica = host.querySelector(".k-dica"), foco = svg.querySelector(".foco");
  const perto = (e) => {
    const r = svg.getBoundingClientRect(), mx = ((e.clientX - r.left) / r.width) * W, my = ((e.clientY - r.top) / r.height) * H;
    let b = null, bd = 400;
    for (const p of pts) { const d = (p.px - mx) ** 2 + (p.py - my) ** 2; if (d < bd) { bd = d; b = p; } }
    return b;
  };
  const some = () => { dica.hidden = true; foco.setAttribute("visibility", "hidden"); };
  const mostra = (e) => {
    const p = perto(e);
    if (!p) return some(), null;
    foco.setAttribute("cx", p.px); foco.setAttribute("cy", p.py); foco.setAttribute("visibility", "visible");
    dica.innerHTML = `<b>${esc(p.nome)}</b><div>${esc(rotX)}: <strong>${esc(fmtX(p.x))}</strong></div><div>${esc(rotY)}: <strong>${esc(fmtY(p.y))}</strong></div>`;
    dica.hidden = false;
    const r = svg.getBoundingClientRect(), px = (p.px / W) * r.width, py = (p.py / H) * r.height;
    dica.style.left = `${Math.max(0, px + 14 + dica.offsetWidth > r.width ? px - 14 - dica.offsetWidth : px + 14)}px`;
    dica.style.top = `${Math.max(0, Math.min(r.height - dica.offsetHeight, py - 10))}px`;
    return p;
  };
  svg.addEventListener("pointermove", mostra);
  svg.addEventListener("pointerleave", some);
  svg.addEventListener("click", (e) => { const p = mostra(e); if (p && onPick) onPick(p); });
}
