// Diagramação ABNT do relatório (jsPDF, unidades em mm). Recebe o conteúdo de dados.js e devolve o jsPDF pronto.
// Normas aplicadas:
//   NBR 14724:2011  A4; margens 3 cm (superior e esquerda) e 2 cm (inferior e direita); Times 12; espaçamento 1,5;
//                   citações, notas, fontes e legendas em tamanho menor (10) e espaço simples; paginação contada a
//                   partir da folha de rosto e impressa a partir da introdução, no canto superior direito (2 cm).
//   NBR 10719:2015  relatório técnico: capa, folha de rosto, resumo, listas, sumário, introdução, desenvolvimento,
//                   considerações finais, referências, apêndice.
//   NBR 6024:2012   seções numeradas; primárias em nova página, CAIXA ALTA negrito; secundárias CAIXA ALTA.
//   NBR 6027:2012   sumário com indicativo, título alinhado pelo indicativo mais extenso, pontilhado e página.
//   NBR 6023:2018   referências alinhadas à esquerda, espaço simples, separadas por uma linha em branco.
//   IBGE (1993)     tabelas: título acima, traços horizontais só no topo, sob o cabeçalho e no fim; sem traços
//                   verticais nas bordas; fonte e notas abaixo; "(continua)/(continuação)/(conclusão)" na quebra.
// A página é desenhada duas vezes: a 1ª passada descobre em que página cai cada seção, tabela e gráfico; a 2ª
// escreve o sumário e as listas com esses números.

const PT = 25.4 / 72; // mm por ponto
const PW = 210, PH = 297, ML = 30, MR = 20, MT = 30, MB = 20, TW = PW - ML - MR, YMAX = PH - MB;
const LH12 = 12 * 1.15 * 1.5 * PT; // 1,5 linha em Times 12 (≈ 7,3 mm)
const LS12 = 12 * 1.15 * PT; // simples em 12
const LS10 = 10 * 1.15 * PT; // simples em 10
const INDENT = 12.5; // recuo de primeira linha (1,25 cm)
const FONT = "times";
const COR = [[31, 78, 121], [214, 124, 46], [110, 110, 110]];
const TRACO = [null, [2.2, 1.1], [0.6, 0.9]];
const COR_SET = [[67, 129, 59], [120, 120, 120], [31, 78, 121], [196, 150, 30]];

// Times padrão do PDF usa WinAnsi: troca o que não existe nele.
const SAN = [[/≥/g, ">="], [/≤/g, "<="], [/Σ/g, "soma "], [/→/g, "->"], [/−/g, "-"], [/\u00a0|\u202f/g, " "]];
export const san = (s) => SAN.reduce((a, [r, t]) => a.replace(r, t), String(s ?? ""));

export function gerarPDF(jsPDF, rel, opts = {}) {
  let known = null, doc = null;
  for (let pass = 0; pass < 4; pass++) {
    doc = new jsPDF({ unit: "mm", format: "a4", compress: true });
    const got = desenhar(doc, rel, opts, known);
    const same = known && JSON.stringify(got) === JSON.stringify(known);
    known = got;
    if (same) break;
  }
  return doc;
}

function desenhar(doc, rel, opts, known) {
  const autor = san(opts.autor || "BrasilCiv (geração automática)");
  const local = san(opts.local || "[S. l.]");
  const ano = String(rel.meta.hoje.getFullYear());
  const out = { heads: [], tabs: [], figs: [], firstText: 0 };
  let y = MT;
  const page = () => doc.internal.getCurrentPageInfo().pageNumber;
  const newPage = () => { doc.addPage(); y = MT; };
  const font = (size, style = "normal") => { doc.setFont(FONT, style); doc.setFontSize(size); };
  doc.setProperties({ title: san(`${rel.meta.titulo}: ${rel.meta.onde}`), subject: "Relatório técnico descritivo (ABNT NBR 10719)", author: autor, creator: "BrasilCiv", keywords: rel.palavras.join("; ") });
  doc.setLineHeightFactor(1.15);

  // --- texto rico: palavras com negrito, ² sobrescrito, justificação manual --------------------------------
  const wOf = (s, b, size) => {
    font(size, b ? "bold" : "normal");
    if (!s.includes("²")) return doc.getTextWidth(s);
    const parts = s.split("²");
    let w = parts.reduce((a, p) => a + doc.getTextWidth(p), 0);
    font(size * 0.65, b ? "bold" : "normal");
    w += (parts.length - 1) * doc.getTextWidth("2");
    return w;
  };
  const drawWord = (s, x, yb, b, size, color) => {
    const parts = s.split("²");
    parts.forEach((p, i) => {
      font(size, b ? "bold" : "normal");
      if (color) doc.setTextColor(...color);
      if (p) { doc.text(p, x, yb); x += doc.getTextWidth(p); }
      if (i < parts.length - 1) { font(size * 0.65, b ? "bold" : "normal"); doc.text("2", x, yb - size * PT * 0.35); x += doc.getTextWidth("2"); }
    });
    doc.setTextColor(0, 0, 0);
    return x;
  };
  const toks = (parts, size) => {
    const out = [];
    for (const p of typeof parts === "string" ? [{ t: parts }] : parts) {
      const t = san(p.t);
      const ws = t.split(/(\s+)/);
      for (const w of ws) {
        if (!w) continue;
        if (/^\s+$/.test(w)) { out.push({ sp: true }); continue; }
        out.push({ s: w, b: !!p.b, w: wOf(w, !!p.b, size) });
      }
    }
    // junta palavras coladas (sem espaço entre trechos de estilo diferente)
    const res = [];
    for (const t of out) {
      if (t.sp) { res.push(t); continue; }
      const last = res[res.length - 1];
      if (last && !last.sp) { (last.g = last.g || [{ s: last.s, b: last.b, w: last.w }]).push(t); last.w += t.w; last.s += t.s; }
      else res.push({ ...t });
    }
    return res.filter((t, i, a) => !(t.sp && (i === 0 || a[i - 1].sp)));
  };
  const linhas = (tk, width, size, indent = 0, hang = 0) => {
    font(size);
    const sp = doc.getTextWidth(" ");
    const ls = [];
    let cur = [], w = 0, lim = width - indent;
    for (const t of tk) {
      if (t.sp) continue;
      const add = (cur.length ? sp : 0) + t.w;
      if (cur.length && w + add > lim) { ls.push({ ws: cur, w }); cur = []; w = 0; lim = width - hang; }
      w += (cur.length ? sp : 0) + t.w;
      cur.push(t);
    }
    if (cur.length) ls.push({ ws: cur, w });
    return { ls, sp };
  };
  const drawLine = (ln, x, yb, width, size, justify, sp, color) => {
    const gap = justify && ln.ws.length > 1 ? (width - ln.ws.reduce((a, t) => a + t.w, 0)) / (ln.ws.length - 1) : sp;
    let cx = x;
    for (const t of ln.ws) {
      if (t.g) { let gx = cx; for (const g of t.g) gx = drawWord(g.s, gx, yb, g.b, size, color); }
      else drawWord(t.s, cx, yb, t.b, size, color);
      cx += t.w + gap;
    }
  };
  const base = (lh, size) => lh / 2 + size * PT * 0.33;
  /** Parágrafo/bloco de texto a partir de y, quebrando página. */
  function texto(parts, { size = 12, lh = LH12, indent = INDENT, justify = true, align = "left", x = ML, width = TW, hang = 0, keep = 1 } = {}) {
    const { ls, sp } = linhas(toks(parts, size), width, size, indent, hang);
    if (y + Math.min(keep, ls.length) * lh > YMAX) newPage();
    ls.forEach((ln, i) => {
      if (y + lh > YMAX + 0.01) newPage();
      const off = i === 0 ? indent : hang;
      let lx = x + off;
      if (align === "center") lx = x + (width - ln.w) / 2;
      if (align === "right") lx = x + width - ln.w;
      drawLine(ln, lx, y + base(lh, size), width - off, size, justify && i < ls.length - 1, sp);
      y += lh;
    });
  }
  const centro = (s, size, style, yy) => { font(size, style); const t = san(s); doc.text(t, PW / 2 - doc.getTextWidth(t) / 2 + (ML - MR) / 2, yy); };
  const centroLinhas = (s, size, style, yy, lh) => {
    const { ls } = linhas(toks([{ t: s, b: style === "bold" }], size), TW, size);
    ls.forEach((ln, i) => drawLine(ln, ML + (TW - ln.w) / 2, yy + i * lh, TW, size, false, doc.getTextWidth(" ")));
    return ls.length;
  };

  // --- capa (não contada) --------------------------------------------------------------------------------------
  centro("BRASILCIV", 12, "bold", MT + 4);
  centro("Projeto de dados abertos sobre os municípios brasileiros", 12, "normal", MT + 4 + LH12);
  centro(autor.toUpperCase(), 12, "bold", MT + 4 + 5 * LH12);
  const ty = 125;
  const nT = centroLinhas(`${rel.meta.titulo.toUpperCase()}:`, 14, "bold", ty, LH12);
  centroLinhas(rel.meta.onde, 14, "normal", ty + nT * LH12, LH12);
  centro(local, 12, "normal", YMAX - LH12 - 4);
  centro(ano, 12, "normal", YMAX - 4);

  // --- folha de rosto (página 1 da contagem, sem número impresso) -----------------------------------------
  newPage();
  centro(autor.toUpperCase(), 12, "bold", MT + 4);
  const nT2 = centroLinhas(`${rel.meta.titulo.toUpperCase()}:`, 14, "bold", ty - 25, LH12);
  centroLinhas(rel.meta.onde, 14, "normal", ty - 25 + nT2 * LH12, LH12);
  y = ty + 15;
  texto(`Relatório técnico descritivo sobre ${rel.meta.isM ? "o município de " : ""}${rel.meta.onde}, elaborado automaticamente a partir de dados públicos oficiais (${rel.meta.isM ? "IBGE, Ministério do Trabalho e Emprego, Tesouro Nacional, Ministério da Saúde, INPE, entre outros" : "IBGE, Ministério do Trabalho e Emprego, Tesouro Nacional, Ministério da Saúde, INPE, entre outros"}), conforme as normas ABNT NBR 10719 e NBR 14724. Dados consultados em ${dataExt(rel.meta.hoje)}.`,
    { size: 10, lh: LS10, indent: 0, x: ML + TW / 2, width: TW / 2 });
  centro(local, 12, "normal", YMAX - LH12 - 4);
  centro(ano, 12, "normal", YMAX - 4);

  // --- resumo ------------------------------------------------------------------------------------------------
  const tituloPre = (t) => { newPage(); font(12, "bold"); centro(t, 12, "bold", y + base(LH12, 12)); y += 2 * LH12; };
  tituloPre("RESUMO");
  texto(rel.resumo, { indent: 0 });
  y += LH12;
  texto([{ t: "Palavras-chave: ", b: true }, { t: rel.palavras.join("; ") + "." }], { indent: 0, justify: false });

  // --- listas e sumário (números da passada anterior) ----------------------------------------------------------
  const pg = (p) => (known ? String(p - 1) : "00");
  function itemLista(rot, txt, p, { b = false, num = null, numW = 0, hang = 0 } = {}) {
    const size = 12;
    const nTxt = pg(p);
    font(size, b ? "bold" : "normal");
    const pw = doc.getTextWidth("000") + 2;
    const x0 = ML + numW;
    const tk = toks([{ t: rot ? `${rot} ` : "", b }, { t: txt, b }], size);
    const { ls, sp } = linhas(tk, TW - numW - pw, size, 0, hang);
    if (y + ls.length * LH12 > YMAX) newPage();
    if (num) drawWord(num, ML, y + base(LH12, size), b, size);
    ls.forEach((ln, i) => {
      const lx = x0 + (i ? hang : 0);
      drawLine(ln, lx, y + base(LH12, size), 0, size, false, sp);
      if (i === ls.length - 1) {
        font(size, b ? "bold" : "normal");
        const end = lx + ln.w + 1.2, pr = ML + TW - doc.getTextWidth(nTxt);
        const dot = doc.getTextWidth(". ");
        let dx = end;
        font(size, "normal");
        while (dx + dot < pr - 0.8) { doc.text(".", dx, y + base(LH12, size)); dx += dot; }
        font(size, b ? "bold" : "normal");
        doc.text(nTxt, pr, y + base(LH12, size));
      }
      y += LH12;
    });
  }
  const figs = known?.figs || [], tabs = known?.tabs || [], heads = known?.heads || [];
  const nFig = rel.blocos.filter((b) => b.t === "fig").length, nTab = rel.blocos.filter((b) => b.t === "table").length;
  tituloPre("LISTA DE ILUSTRAÇÕES");
  for (let i = 0; i < nFig; i++) { const f = figs[i] || {}; itemLista(`Gráfico ${i + 1} –`, f.titulo || "x".repeat(60), f.page || 3, { hang: 0 }); }
  tituloPre("LISTA DE TABELAS");
  for (let i = 0; i < nTab + 1; i++) { const f = tabs[i] || {}; itemLista(`Tabela ${i + 1} –`, f.titulo || "x".repeat(60), f.page || 3); }
  tituloPre("LISTA DE ABREVIATURAS E SIGLAS");
  font(12);
  for (const [s, d] of rel.siglas) {
    if (y + LH12 > YMAX) newPage();
    drawWord(san(s), ML, y + base(LH12, 12), false, 12);
    const { ls, sp } = linhas(toks(d, 12), TW - 28, 12);
    ls.forEach((ln) => { drawLine(ln, ML + 28, y + base(LH12, 12), 0, 12, false, sp); y += LH12; });
  }
  tituloPre("SUMÁRIO");
  font(12, "bold");
  const numW = Math.max(...heads.map((h) => doc.getTextWidth(h.num || "")), doc.getTextWidth("9.9")) + 3;
  if (known) {
    for (const h of heads) {
      if (h.num) itemLista("", h.text.toUpperCase(), h.page, { b: h.level === 1, num: h.num, numW });
      else itemLista("", h.text, h.page, { b: true });
    }
  } else for (let i = 0; i < rel.blocos.filter((b) => b.t === "h1" || b.t === "h2").length + 2; i++) itemLista("", "X", 3, { num: "1", numW });

  // --- parte textual -------------------------------------------------------------------------------------------
  let s1 = 0, s2 = 0, nf = 0, nt = 0;
  const citaFonte = (f) => `Fonte: ${f.ids.map((id) => rel.refs.cite(id)).join("; ")}${f.extra ? `; ${f.extra}` : ""}.`;
  function altFonte(fonte, notas = []) {
    const n = (t, h = 0) => linhas(toks(t, 10), TW, 10, 0, h).ls.length;
    let l = n(citaFonte(fonte)) + (notas.filter((x) => !/^\(\d+\)/.test(x)).length > 1 ? 1 : 0);
    for (const x of notas) l += n(`Notas: ${x}`, 3);
    return 1 + l * LS10;
  }
  function fonteNotas(fonte, notas = []) {
    y += 1;
    texto(citaFonte(fonte), { size: 10, lh: LS10, indent: 0, justify: false });
    const ch = notas.filter((n) => /^\(\d+\)/.test(n)), nt2 = notas.filter((n) => !/^\(\d+\)/.test(n));
    if (nt2.length === 1) texto(`Nota: ${nt2[0]}`, { size: 10, lh: LS10, indent: 0, justify: false });
    else if (nt2.length) { texto("Notas:", { size: 10, lh: LS10, indent: 0 }); nt2.forEach((n, i) => texto(`${i + 1}. ${n}`, { size: 10, lh: LS10, indent: 0, justify: false, hang: 3 })); }
    ch.forEach((n) => texto(n, { size: 10, lh: LS10, indent: 0, justify: false }));
  }
  function tituloIlus(rot, n, titulo) {
    // título acima, alinhado à esquerda, recuo deslocado após "Tabela n –"
    font(10);
    const lab = `${rot} ${n} – `;
    const lw = doc.getTextWidth(san(lab));
    const { ls, sp } = linhas(toks(titulo, 10), TW - lw, 10);
    ls.forEach((ln, i) => {
      if (i === 0) drawWord(san(lab), ML, y + base(LS10, 10), false, 10);
      drawLine(ln, ML + lw, y + base(LS10, 10), 0, 10, false, sp);
      y += LS10;
    });
    y += 1;
  }

  function tabela(b, titulo = b.titulo) {
    nt++;
    const size = 10, pad = 1.2;
    const ws = b.widths.map((f) => f * TW);
    const cellLines = (s, w) => linhas(toks(String(s), size), w - 2 * pad, size).ls;
    const head = b.head.map((h, i) => cellLines(h, ws[i]));
    const hH = Math.max(...head.map((l) => l.length)) * LS10 + 2 * pad;
    const rows = b.rows.map((r) => r.map((c, i) => cellLines(c, ws[i])));
    const rH = rows.map((r) => Math.max(...r.map((l) => l.length)) * LS10 + 1.0);
    const tl = cellLines(`Tabela ${nt} – ${titulo}`, TW).length * LS10 + 1;
    const fH = altFonte(b.fonte, b.notas);
    const total = tl + hH + rH.reduce((a, h) => a + h, 0) + fH + 1;
    y += LH12 / 2;
    if (y + Math.min(total, tl + hH + rH.slice(0, 3).reduce((a, h) => a + h, 0) + LS10) > YMAX) newPage();
    else if (y + total > YMAX && total < YMAX - MT) newPage();
    out.tabs.push({ titulo, page: page() });
    let k = 0, parte = 0;
    while (k < rows.length) {
      // quantas linhas cabem nesta página
      let hh = tl + hH + LS10 + 1, n = 0; // + linha de "(continua)" e respiro
      const reserva = LS10 * 2;
      while (k + n < rows.length && y + hh + rH[k + n] + reserva <= YMAX) { hh += rH[k + n]; n++; }
      // o último trecho precisa caber junto com a fonte e as notas
      if (k + n >= rows.length && y + hh + fH > YMAX && n > 0) {
        while (n > 1 && y + hh + fH > YMAX) { n--; hh -= rH[k + n]; }
        if (y + hh + fH > YMAX && n === 1 && rows.length - k > 1) n = Math.max(1, n);
      }
      if (n === 0) { newPage(); continue; }
      const ultima = k + n >= rows.length;
      const marca = rows.length > n || parte ? (parte === 0 ? "(continua)" : ultima ? "(conclusão)" : "(continuação)") : null;
      if (marca) { font(size); doc.text(marca, ML + TW - doc.getTextWidth(marca), y + base(LS10, size)); y += LS10; }
      tituloIlus("Tabela", nt, titulo);
      // cabeçalho
      doc.setLineWidth(0.35); doc.line(ML, y, ML + TW, y);
      let x = ML;
      head.forEach((ls, i) => {
        const h0 = y + (hH - ls.length * LS10) / 2;
        ls.forEach((ln, j) => drawLine(ln, x + (ws[i] - ln.w) / 2, h0 + j * LS10 + base(LS10, size), 0, size, false, doc.getTextWidth(" ")));
        x += ws[i];
      });
      y += hH;
      doc.setLineWidth(0.2); doc.line(ML, y, ML + TW, y);
      y += 0.5;
      for (let r = k; r < k + n; r++) {
        x = ML;
        rows[r].forEach((ls, i) => {
          ls.forEach((ln, j) => {
            const lx = i === 0 ? x + pad + (j ? 2 : 0) : x + ws[i] - pad - ln.w;
            drawLine(ln, lx, y + 0.5 + j * LS10 + base(LS10, size), 0, size, false, doc.getTextWidth(" "));
          });
          x += ws[i];
        });
        y += rH[r];
      }
      y += 0.5;
      if (ultima) { doc.setLineWidth(0.35); doc.line(ML, y, ML + TW, y); }
      k += n; parte++;
      if (!ultima) newPage();
    }
    fonteNotas(b.fonte, b.notas);
    y += LH12 / 2;
  }

  function figura(b) {
    nf++;
    const size = 8;
    let h;
    if (b.kind === "line") h = 72;
    else if (b.kind === "stack") h = 14 + b.barras.length * 11;
    else h = 16 + b.itens.length * 6.2;
    const tl = linhas(toks(b.titulo, 10), TW - 20, 10).ls.length * LS10 + 1;
    y += LH12 / 2;
    if (y + tl + h + altFonte(b.fonte, b.nota ? [b.nota] : []) > YMAX) newPage();
    out.figs.push({ titulo: b.titulo, page: page() });
    tituloIlus("Gráfico", nf, b.titulo);
    const x0 = ML, y0 = y;
    if (b.kind === "line") grafLinha(b, x0, y0, TW, h, size);
    else if (b.kind === "stack") grafPilha(b, x0, y0, TW, h, size);
    else grafPct(b, x0, y0, TW, h, size);
    y = y0 + h + 1;
    fonteNotas(b.fonte, b.nota ? [b.nota] : []);
    y += LH12 / 2;
  }

  const fmtN = (v, d = 0) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }).format(v);
  function nice(min, max, n = 5) {
    const span = max - min || Math.abs(max) || 1;
    const raw = span / n, mag = Math.pow(10, Math.floor(Math.log10(raw)));
    const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((s) => s >= raw);
    return { lo: Math.floor(min / step) * step, hi: Math.ceil(max / step) * step, step };
  }
  function grafLinha(b, x0, y0, w, h, size) {
    const all = b.series.flatMap((s) => s.v).filter((v) => v != null && Number.isFinite(v));
    let mn = Math.min(...all), mx = Math.max(...all);
    if (mn > 0 && mn < 0.35 * mx) mn = 0;
    const { lo, hi, step } = nice(mn, mx);
    const legH = b.series.length > 1 ? 7 : 0;
    font(size);
    const labs = [];
    for (let v = lo; v <= hi + step / 2; v += step) labs.push(v);
    const dec = step < 1 ? 1 : 0;
    const lw = Math.max(...labs.map((v) => doc.getTextWidth(fmtN(v, dec)))) + 2;
    const px = x0 + lw, pw = w - lw - 2, py = y0 + 4, ph = h - 10 - legH;
    const X = (i) => px + (i / (b.x.length - 1)) * pw;
    const Yv = (v) => py + ph - ((v - lo) / (hi - lo)) * ph;
    doc.setDrawColor(215, 215, 215); doc.setLineWidth(0.1);
    labs.forEach((v) => { doc.line(px, Yv(v), px + pw, Yv(v)); font(size); doc.setTextColor(60, 60, 60); doc.text(fmtN(v, dec), px - 1.5 - doc.getTextWidth(fmtN(v, dec)), Yv(v) + 1); });
    doc.setDrawColor(0, 0, 0); doc.setLineWidth(0.25); doc.line(px, py + ph, px + pw, py + ph);
    b.x.forEach((yr, i) => {
      if ((yr - b.x[0]) % 3 && i !== b.x.length - 1) return;
      doc.line(X(i), py + ph, X(i), py + ph + 1);
      font(size); doc.setTextColor(60, 60, 60); doc.text(String(yr), X(i) - doc.getTextWidth(String(yr)) / 2, py + ph + 4.2);
    });
    doc.setTextColor(0, 0, 0);
    b.series.forEach((s, k) => {
      doc.setDrawColor(...COR[k]); doc.setLineWidth(k === 0 ? 0.7 : 0.5);
      doc.setLineDashPattern(TRACO[k] || [], 0);
      let prev = null;
      s.v.forEach((v, i) => {
        if (v == null || !Number.isFinite(v)) { prev = null; return; }
        if (prev) doc.line(X(prev[0]), Yv(prev[1]), X(i), Yv(v));
        prev = [i, v];
      });
      doc.setLineDashPattern([], 0);
    });
    if (legH) legenda(b.series.map((s, k) => ({ nome: s.nome, k })), py + ph + 9, size, "line");
    doc.setDrawColor(0, 0, 0);
  }
  function legenda(itens, yy, size, tipo) {
    font(size);
    const ws = itens.map((it) => doc.getTextWidth(san(it.nome)) + 10);
    let x = ML + (TW - ws.reduce((a, v) => a + v, 0)) / 2;
    itens.forEach((it, i) => {
      if (tipo === "line") {
        doc.setDrawColor(...COR[it.k]); doc.setLineWidth(it.k === 0 ? 0.7 : 0.5); doc.setLineDashPattern(TRACO[it.k] || [], 0);
        doc.line(x, yy - 1, x + 6, yy - 1); doc.setLineDashPattern([], 0);
      } else { doc.setFillColor(...it.cor); doc.rect(x, yy - 2.6, 4, 3, "F"); }
      font(size); doc.text(san(it.nome), x + 7, yy);
      x += ws[i];
    });
    doc.setDrawColor(0, 0, 0);
  }
  function grafPilha(b, x0, y0, w, h, size) {
    font(size);
    const lw = Math.max(...b.barras.map((r) => doc.getTextWidth(san(r.nome)))) + 3;
    const px = x0 + lw, pw = w - lw - 2;
    b.barras.forEach((r, i) => {
      const yy = y0 + 2 + i * 11;
      font(size); doc.text(san(r.nome), px - 2 - doc.getTextWidth(san(r.nome)), yy + 4.6);
      let x = px;
      r.v.forEach((v, k) => {
        const ww = (v || 0) * pw;
        doc.setFillColor(...COR_SET[k]); doc.rect(x, yy, ww, 7, "F");
        if (ww > 9) { font(size); doc.setTextColor(255, 255, 255); const t = `${fmtN(100 * v, 1)}%`; doc.text(t, x + ww / 2 - doc.getTextWidth(t) / 2, yy + 4.6); doc.setTextColor(0, 0, 0); }
        x += ww;
      });
    });
    legenda(b.cats.map((c, k) => ({ nome: c, cor: COR_SET[k] })), y0 + 2 + b.barras.length * 11 + 4, size, "box");
  }
  function grafPct(b, x0, y0, w, h, size) {
    font(size);
    const lw = 72, px = x0 + lw, pw = w - lw - 14;
    const n = b.itens.length, ph = n * 6.2;
    doc.setDrawColor(215, 215, 215); doc.setLineWidth(0.1);
    [0, 25, 50, 75, 100].forEach((t) => {
      const xx = px + (t / 100) * pw;
      if (t === 50) { doc.setDrawColor(90, 90, 90); doc.setLineDashPattern([1, 1], 0); }
      doc.line(xx, y0 + 1, xx, y0 + 2 + ph);
      doc.setLineDashPattern([], 0); doc.setDrawColor(215, 215, 215);
      font(size); doc.setTextColor(60, 60, 60); doc.text(String(t), xx - doc.getTextWidth(String(t)) / 2, y0 + ph + 6);
    });
    doc.setTextColor(0, 0, 0);
    b.itens.forEach((it, i) => {
      const yy = y0 + 2 + i * 6.2;
      const nm = san(it.nome);
      const { ls, sp } = linhas(toks(nm, size), lw - 3, size);
      const l0 = ls.length > 1 ? [ls[0], { ws: ls.slice(1).flatMap((l) => l.ws), w: 0 }] : ls;
      drawLine(ls[0], x0 + lw - 3 - Math.min(ls[0].w, lw - 3), yy + (ls.length > 1 ? 2.2 : 3.6), 0, size, false, sp);
      if (ls.length > 1) { const r = ls.slice(1); const ww = r.reduce((a, l) => a + l.w, 0) + sp * (r.length - 1); let xx = x0 + lw - 3 - ww; r.forEach((l) => { drawLine(l, xx, yy + 5, 0, size, false, sp); xx += l.w + sp; }); }
      void l0;
      const cor = it.melhor === "alto" ? COR[0] : it.melhor === "baixo" ? [140, 175, 205] : [150, 150, 150];
      doc.setFillColor(...cor); doc.rect(px, yy + 1, (it.pct / 100) * pw, 3.6, "F");
      font(size); doc.text(fmtN(Math.round(it.pct)), px + (it.pct / 100) * pw + 1.2, yy + 3.9);
    });
    font(size); doc.text("Percentil", px + pw / 2 - doc.getTextWidth("Percentil") / 2, y0 + ph + 9.5);
  }

  // percorre os blocos
  let primeiro = true;
  for (const b of rel.blocos) {
    if (b.t === "h1") {
      s1++; s2 = 0;
      newPage();
      if (primeiro) { out.firstText = page(); primeiro = false; }
      out.heads.push({ level: 1, num: String(s1), text: b.text, page: page() });
      font(12, "bold"); drawWord(san(`${s1} ${b.text.toUpperCase()}`), ML, y + base(LH12, 12), true, 12);
      y += 2 * LH12;
    } else if (b.t === "h2") {
      s2++;
      if (y > MT + 1) y += LH12;
      if (y + 4 * LH12 > YMAX) newPage();
      out.heads.push({ level: 2, num: `${s1}.${s2}`, text: b.text, page: page() });
      texto(`${s1}.${s2} ${b.text.toUpperCase()}`, { indent: 0, justify: false });
      y += LH12;
    } else if (b.t === "p") texto(b.text, { keep: 2 });
    else if (b.t === "table") tabela(b);
    else if (b.t === "fig") figura(b);
  }

  // --- referências ---------------------------------------------------------------------------------------------
  newPage();
  out.heads.push({ level: 1, num: null, text: "REFERÊNCIAS", page: page() });
  centro("REFERÊNCIAS", 12, "bold", y + base(LH12, 12));
  y += 2 * LH12;
  for (const r of rel.refs.lista) {
    texto(r.partes, { size: 12, lh: LS12, indent: 0, justify: false, keep: 2 });
    y += LS12;
  }

  // --- apêndice ------------------------------------------------------------------------------------------------
  newPage();
  out.heads.push({ level: 1, num: null, text: "APÊNDICE A – NOTAS METODOLÓGICAS", page: page() });
  centro("APÊNDICE A – NOTAS METODOLÓGICAS", 12, "bold", y + base(LH12, 12));
  y += 2 * LH12;
  const ap = [
    `Valores reais. O PIB de cada ano t foi levado a preços médios de 2025 multiplicando-o pela razão entre o IPCA médio de 2025 e o IPCA médio de t (número-índice da tabela 1737 do SIDRA). A variação real anual é PIB real de t ÷ PIB real de t−1 − 1, e a taxa média de variação real entre 2010 e 2023 é (PIB real de 2023 ÷ PIB real de 2010) elevado a 1/13, menos 1.`,
    `PIB per capita. É o publicado pelo IBGE: PIB ÷ população usada pelo instituto no ano. Para a UF, a região e o Brasil, é a soma dos PIBs dos municípios dividida pela soma das populações. A estrutura produtiva é a participação de cada atividade na soma dos quatro valores adicionados (agropecuária, indústria, serviços e administração pública), sem os impostos.`,
    `Medianas, posições e percentis. A mediana é o valor central dos municípios que têm dado (metade fica acima e metade abaixo). A posição conta quantas unidades têm valor maior (1ª = maior valor). O percentil é o percentual de municípios (ou de UFs) com valor menor ou igual ao da unidade analisada. Municípios sem dado na fonte não entram nas medianas nem nas posições.`,
    `Direção favorável. Na Seção de síntese, para separar os indicadores em que a unidade está entre os 25% de situação mais e menos favorável, adotou-se a convenção da coluna “Valor favorável” do quadro abaixo. É uma convenção descritiva, sem pesos e sem índice composto; indicadores marcados com “–” não entram na síntese.`,
  ];
  ap.forEach((t) => texto(t));
  tabela({ titulo: "Cálculo, direção favorável e fonte dos indicadores", head: ["Indicador", "Cálculo", "Valor favorável", "Fonte"], widths: [0.3, 0.38, 0.12, 0.2], rows: rel.apendice, fonte: { ids: ["ibge_tabular"], extra: "elaboração própria com base nas fontes indicadas" }, notas: [] }, "Cálculo, direção favorável e fonte dos indicadores");

  // --- paginação: conta a partir da folha de rosto; imprime da introdução em diante -----------------------------
  const total = doc.getNumberOfPages();
  for (let p = out.firstText; p <= total; p++) {
    doc.setPage(p);
    font(10);
    const t = String(p - 1);
    doc.text(t, PW - MR - doc.getTextWidth(t), 20);
  }
  doc.setPage(total);
  return out;
}

function dataExt(d) {
  const M = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"];
  return `${d.getDate()} de ${M[d.getMonth()]} de ${d.getFullYear()}`;
}
