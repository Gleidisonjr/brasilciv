// Painel "População": pirâmide etária (Brasil, UF ou município; Censo 2022 com o contorno de 2010), crescimento
// observado entre os censos, migração de data fixa (saldo das UFs, recém-chegados e origem de cada município) e
// benefícios do INSS 2025. Só dados oficiais e razões simples entre eles (docs/metodologia/demografia.md).
// Lê data/demografia.json (UFs e Brasil), data/demografia_piramides.json (sob demanda) e as colunas do counties.json.
// Camada opcional: os 15 maiores fluxos entre UFs como arcos entre as capitais (desligada por padrão).
// URL: #pop=<aba>.<BR|UF|geoid>
import { icon } from "../../ui/icon.js";

const CSS_HREF = new URL("../../../css/demografia.css", import.meta.url).href;
const TABS = [
  { id: "piramide", name: "Idade" },
  { id: "migracao", name: "Migração" },
  { id: "inss", name: "INSS" },
];
const COR_H = "#338ced", COR_M = "#e76624"; // séries 1 e 2 da paleta validada (modo escuro)

const nf = new Intl.NumberFormat("pt-BR");
const int = (x) => (x == null ? "–" : nf.format(Math.round(x)));
const dec = (x, d = 1) => (x == null ? "–" : x.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (x, d = 1) => (x == null ? "–" : `${dec(x * 100, d)}%`);
const sgn = (x, f = int) => (x == null ? "–" : `${x > 0 ? "+" : x < 0 ? "−" : ""}${f(Math.abs(x))}`);
const brl = (x) => (x == null ? "–" : x >= 1e9 ? `R$ ${dec(x / 1e9, 1)} bi` : x >= 1e6 ? `R$ ${dec(x / 1e6, 1)} mi` : `R$ ${int(x)}`);
const esc = (s) => String(s ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

function injectCss() {
  if (document.getElementById("demografia-css")) return;
  const l = document.createElement("link");
  l.id = "demografia-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

/** Pirâmide em SVG: homens à esquerda, mulheres à direita, em % da população; 2010 como contorno. */
function pyramidSvg(grupos, h22, m22, h10, m10) {
  const t22 = h22.reduce((a, b) => a + b, 0) + m22.reduce((a, b) => a + b, 0) || 1;
  const t10 = h10 ? h10.reduce((a, b) => a + b, 0) + m10.reduce((a, b) => a + b, 0) || 1 : 1;
  const share = (v, t) => v / t;
  let mx = 0;
  for (let g = 0; g < grupos.length; g++) {
    mx = Math.max(mx, share(h22[g], t22), share(m22[g], t22));
    if (h10) mx = Math.max(mx, share(h10[g], t10), share(m10[g], t10));
  }
  mx = Math.ceil(mx * 100) / 100 || 0.01;
  const W = 400, mid = W / 2, lab = 22, half = mid - lab - 4, row = 13, top = 18, H = top + grupos.length * row + 22;
  const x = (v) => (v / mx) * half;
  let s = `<svg class="dg-pyr" viewBox="0 0 ${W} ${H}" role="img" aria-label="Pirâmide etária: homens à esquerda, mulheres à direita">`;
  s += `<text x="${mid - lab - 4}" y="12" text-anchor="end" class="dg-ax">Homens</text><text x="${mid + lab + 4}" y="12" class="dg-ax">Mulheres</text>`;
  for (let g = 0; g < grupos.length; g++) {
    const k = grupos.length - 1 - g; // mais velhos em cima
    const y = top + g * row;
    const hv = share(h22[k], t22), mv = share(m22[k], t22);
    const tip = `${grupos[k]} anos · homens ${int(h22[k])} (${pct(hv)}) · mulheres ${int(m22[k])} (${pct(mv)})`
      + (h10 ? ` · em 2010: ${pct(share(h10[k], t10))} e ${pct(share(m10[k], t10))}` : "");
    s += `<g class="dg-row"><title>${esc(tip)}</title><rect x="0" y="${y}" width="${W}" height="${row}" fill="transparent"/>`;
    s += `<rect x="${mid - lab - x(hv)}" y="${y + 1.5}" width="${Math.max(0.5, x(hv))}" height="${row - 3}" rx="2" fill="${COR_H}"/>`;
    s += `<rect x="${mid + lab}" y="${y + 1.5}" width="${Math.max(0.5, x(mv))}" height="${row - 3}" rx="2" fill="${COR_M}"/>`;
    if (h10) {
      const h0 = x(share(h10[k], t10)), m0 = x(share(m10[k], t10));
      s += `<path d="M${mid - lab - h0} ${y + 1} v${row - 2}" class="dg-old"/><path d="M${mid + lab + m0} ${y + 1} v${row - 2}" class="dg-old"/>`;
    }
    s += `<text x="${mid}" y="${y + row - 3}" text-anchor="middle" class="dg-age">${grupos[k]}</text></g>`;
  }
  const yb = top + grupos.length * row + 12;
  s += `<text x="4" y="${yb}" class="dg-ax">${pct(mx, 0)}</text><text x="${W - 4}" y="${yb}" text-anchor="end" class="dg-ax">${pct(mx, 0)}</text>`;
  s += `<text x="${mid}" y="${yb}" text-anchor="middle" class="dg-ax">% da população</text></svg>`;
  return s;
}

export function install(app) {
  injectCss();
  let open = false, dock = null, doc = null, pir = null, counties = null, loading = null;
  const st = { tab: "piramide", sel: "BR", flows: false, flowYear: "2022", ufSort: "saldo" };

  app.ui.addTopButton({
    id: "btn-demografia", icon: "👥", label: "População",
    title: "População: pirâmide etária, crescimento entre os censos, migração e benefícios do INSS",
    onClick: () => (open ? close() : show()),
  });

  function ensure() {
    loading = loading || Promise.all([app.loadData("demografia"), app.loadCounties()]).then(([d, c]) => {
      if (!d) throw new Error("demografia.json ausente");
      doc = d;
      counties = c;
      return d;
    });
    return loading;
  }
  function ensurePir() {
    return app.loadData("demografia_piramides").then((p) => (pir = p));
  }

  // --- leitura das colunas do counties.json --------------------------------------------------------------------
  let rowByGeoid = null;
  function muni(geoid) {
    if (!counties) return null;
    if (!rowByGeoid) {
      const gi = counties.columns.indexOf("geoid");
      rowByGeoid = new Map(counties.rows.map((r) => [String(r[gi]), r]));
    }
    const r = rowByGeoid.get(String(geoid));
    if (!r) return null;
    const o = {};
    counties.columns.forEach((c, j) => (o[c] = r[j]));
    return o;
  }
  const ufRow = (sig) => doc.ufs.find((u) => u.uf === sig);

  // --- render ---------------------------------------------------------------------------------------------------
  function render() {
    if (!open || !dock) return;
    const body = dock.querySelector(".dg-body");
    const scroll = body?.scrollTop || 0;
    dock.innerHTML = `
      <div class="dg-top">
        <div class="dg-title">${icon("people", "👥", { size: 15 })}<span>População</span>
          <button class="icon-btn dg-close" aria-label="Fechar o painel de população" title="Fechar (Esc)">${icon("close", "✕", { size: 11 })}</button></div>
        <div class="yr-tabs dg-tabs" role="tablist">${TABS.map((t) => `<button role="tab" data-t="${t.id}" aria-selected="${t.id === st.tab}">${t.name}</button>`).join("")}</div>
        ${doc ? selector() : ""}
      </div>
      <div class="dg-body" role="tabpanel">${doc ? "" : `<p class="dg-hint">Carregando…</p>`}</div>`;
    dock.querySelector(".dg-close").onclick = close;
    dock.querySelectorAll("[data-t]").forEach((b) => (b.onclick = () => { st.tab = b.dataset.t; render(); app.hash.update(); }));
    const sel = dock.querySelector(".dg-sel");
    if (sel) sel.onchange = () => { st.sel = sel.value; render(); app.hash.update(); };
    if (!doc) return;
    const b2 = dock.querySelector(".dg-body");
    try {
      b2.innerHTML = st.tab === "piramide" ? tabIdade() : st.tab === "migracao" ? tabMigracao() : tabInss();
      wire(b2);
    } catch (err) {
      console.error("demografia: falha ao desenhar", err);
      b2.innerHTML = `<p class="dg-hint">Não foi possível montar esta aba (${esc(err.message || err)}).</p>`;
    }
    b2.scrollTop = scroll;
  }

  function selector() {
    const isMun = /^\d{7}$/.test(st.sel);
    const m = isMun ? muni(st.sel) : null;
    return `<div class="dg-selrow"><select class="dg-sel" aria-label="Recorte">
      <option value="BR"${st.sel === "BR" ? " selected" : ""}>Brasil</option>
      ${doc.ufs.map((u) => `<option value="${u.uf}"${st.sel === u.uf ? " selected" : ""}>${esc(u.nome)}</option>`).join("")}
      ${m ? `<option value="${st.sel}" selected>${esc(m.name)} (${m.state})</option>` : ""}
    </select><span class="dg-hint2">ou clique num município no mapa</span></div>`;
  }

  const lensBtn = (id, txt) => (app.lensById.get(id) ? `<button class="dg-chip" data-lens="${id}">🗺️ ${txt}</button>` : "");
  const tag = (k) => (k === "calc" ? `<span class="dg-tag calc" title="Cálculo do projeto a partir de dados oficiais">cálculo</span>`
    : `<span class="dg-tag of" title="Número publicado pela fonte oficial">oficial</span>`);
  const kv = (label, val, kind = "of", sub = "") => `<div class="dg-kv"><span>${label} ${tag(kind)}</span><b>${val}</b>${sub ? `<small>${sub}</small>` : ""}</div>`;

  function tabIdade() {
    let titulo, h22, m22, h10, m10, info;
    const isMun = /^\d{7}$/.test(st.sel);
    if (isMun) {
      const m = muni(st.sel);
      if (!pir) {
        ensurePir().then(render);
        return `<p class="dg-hint">Carregando as pirâmides dos municípios…</p>`;
      }
      const r = pir.mun[st.sel];
      if (!r) return `<p class="dg-hint">Sem pirâmide para este município.</p>`;
      [h22, m22] = [r.slice(0, 21), r.slice(21, 42)];
      if (r.length >= 84) [h10, m10] = [r.slice(42, 63), r.slice(63, 84)];
      titulo = `${esc(m.name)} (${m.state})`;
      info = { pop2010: m.pop_censo2010, pop2022: m.pop_censo2022, pop2026: m.population, cresc: m.cresc_pop_2010_2022,
        env22: m.envelhecimento_2022, env10: m.envelhecimento_2010, dep22: m.dependencia_2022, dep10: m.dependencia_2010, idosos: m.idosos_65_2022 };
    } else {
      const u = st.sel === "BR" ? null : ufRow(st.sel);
      const p = u ? { "2022": u.piramide2022, "2010": u.piramide2010 } : doc.brasil.piramide;
      [h22, m22] = p["2022"];
      if (p["2010"]) [h10, m10] = p["2010"];
      titulo = u ? esc(u.nome) : "Brasil";
      const b = doc.brasil;
      const tot22 = h22.reduce((a, c) => a + c, 0) + m22.reduce((a, c) => a + c, 0);
      const old = [...h22.slice(13), ...m22.slice(13)].reduce((a, c) => a + c, 0);
      info = u ? { pop2010: u.pop2010, pop2022: u.pop2022, pop2026: u.pop2026, cresc: u.cresc_2010_2022, env22: u.envelhecimento2022,
        env10: u.envelhecimento2010, dep22: u.dependencia2022, dep10: u.dependencia2010, idosos: old / tot22 }
        : { pop2010: b.pop2010, pop2022: b.pop2022, pop2026: b.pop2026, cresc: b.cresc_2010_2022, env22: b.ind2022.envelhecimento,
          env10: b.ind2010?.envelhecimento, dep22: b.ind2022.dependencia, dep10: b.ind2010?.dependencia, idosos: old / tot22 };
    }
    return `
      <h3 class="dg-h">${titulo}</h3>
      <div class="dg-legend"><span><i style="background:${COR_H}"></i>Homens</span><span><i style="background:${COR_M}"></i>Mulheres</span>
        ${h10 ? `<span><i class="dg-old-key"></i>Censo 2010</span>` : ""}<span class="dg-src">Censo 2022, universo</span></div>
      ${pyramidSvg(doc.brasil.piramide.grupos, h22, m22, h10, m10)}
      <div class="dg-grid">
        ${kv("População 2010", int(info.pop2010), "of", "Censo 2010")}
        ${kv("População 2022", int(info.pop2022), "of", "Censo 2022")}
        ${kv("Crescimento 2010–2022", info.cresc == null ? "–" : `${sgn(info.cresc * 100, (v) => dec(v, 2))}% ao ano`, "calc", "taxa geométrica anual")}
        ${kv("Estimativa 2026", int(info.pop2026), "of", "IBGE; base ajustada, não comparar com o Censo")}
        ${kv("Índice de envelhecimento", `${dec(info.env22)}`, "calc", `idosos 65+ por 100 jovens 0–14 · 2010: ${dec(info.env10)}`)}
        ${kv("Razão de dependência", `${dec(info.dep22)}`, "calc", `0–14 e 65+ por 100 de 15–64 · 2010: ${dec(info.dep10)}`)}
        ${kv("Pessoas de 65+", pct(info.idosos), "calc", "da população em 2022")}
      </div>
      <div class="dg-chips">${lensBtn("envelhecimento_2022", "Envelhecimento")}${lensBtn("dependencia_2022", "Dependência")}${lensBtn("cresc_pop_2010_2022", "Crescimento 2010–2022")}</div>
      <p class="dg-note">A estimativa de 2026 parte da população de 2022 corrigida pelo IBGE para pessoas que o Censo não contou
        (pesquisa de pós-enumeração); por isso a diferença entre ela e o Censo não é crescimento. Barras: 2022; traços: 2010.</p>`;
  }

  function tabMigracao() {
    const isMun = /^\d{7}$/.test(st.sel);
    let head = "";
    if (isMun) {
      const m = muni(st.sel);
      head = `<h3 class="dg-h">${esc(m.name)} (${m.state})</h3><div class="dg-grid">
        ${kv("Chegaram nos 5 anos antes do Censo 2022", int(m.imigrantes_2022), "of", "pessoas de 5 anos ou mais")}
        ${kv("Taxa de imigração 2022", pct(m.taxa_imigracao_2022), "calc", `da pop. de 5+ anos · 2010: ${pct(m.taxa_imigracao_2010)}`)}
        ${kv("Vieram de outra UF", int(m.imigrantes_outra_uf_2022), "of")}
        ${kv("Vieram do exterior", int(m.imigrantes_exterior_2022), "of")}
        ${kv("Principal UF de origem", esc(m.origem_principal_2022 || "–"), "calc", "parcela entre os que vieram de outra UF")}
      </div><p class="dg-note">O Censo 2022 publica quem chegou a cada município, mas ainda não quem saiu; por isso não há saldo por município.</p>`;
    } else if (st.sel !== "BR") {
      const u = ufRow(st.sel);
      const a = u.mig2022, b = u.mig2010;
      head = `<h3 class="dg-h">${esc(u.nome)}</h3><div class="dg-grid">
        ${kv("Chegaram de outras UFs", int(a.imigrantes), "of", `2010: ${int(b?.imigrantes)}`)}
        ${kv("Saíram para outras UFs", int(a.emigrantes), "calc", `soma da matriz origem × destino · 2010: ${int(b?.emigrantes)}`)}
        ${kv("Saldo", sgn(a.saldo), "calc", `2010: ${sgn(b?.saldo)}`)}
        ${kv("Taxa líquida", `${sgn(a.taxa_liquida, (v) => dec(v))} por mil`, "calc", `por mil hab. de 5+ anos · 2010: ${sgn(b?.taxa_liquida, (v) => dec(v))}`)}
        ${kv("Vieram do exterior", int(a.do_exterior), "of")}
      </div>`;
    }
    const k = st.ufSort;
    const rows = [...doc.ufs].sort((p, q) => (q.mig2022?.[k] ?? 0) - (p.mig2022?.[k] ?? 0));
    const mx = Math.max(...doc.ufs.map((u) => Math.abs(u.mig2022.taxa_liquida)));
    const tbl = `<table class="dg-tbl"><caption>Migração entre UFs: 5 anos antes do Censo 2022 (2010 entre parênteses)</caption>
      <thead><tr><th>UF</th><th><button data-sort="imigrantes">Chegaram</button></th><th><button data-sort="emigrantes">Saíram</button></th>
      <th><button data-sort="saldo">Saldo</button></th><th><button data-sort="taxa_liquida">‰</button></th></tr></thead><tbody>
      ${rows.map((u) => {
        const t = u.mig2022.taxa_liquida, w = Math.round((Math.abs(t) / mx) * 40);
        return `<tr data-uf="${u.uf}" class="${u.uf === st.sel ? "on" : ""}"><td>${u.uf}</td><td>${int(u.mig2022.imigrantes)}</td><td>${int(u.mig2022.emigrantes)}</td>
        <td>${sgn(u.mig2022.saldo)}</td><td class="dg-bar"><i class="${t < 0 ? "neg" : "pos"}" style="width:${w}px"></i>${sgn(t, (v) => dec(v))} <small>(${sgn(u.mig2010?.taxa_liquida, (v) => dec(v))})</small></td></tr>`;
      }).join("")}</tbody></table>`;
    const fl = doc.fluxos[st.flowYear] || [];
    return `${head}
      <div class="dg-flow"><label><input type="checkbox" class="dg-flows"${st.flows ? " checked" : ""}> Mostrar os 15 maiores fluxos entre UFs no mapa</label>
        <select class="dg-fy" aria-label="Censo">${["2022", "2010"].map((y) => `<option${y === st.flowYear ? " selected" : ""}>${y}</option>`).join("")}</select></div>
      <ol class="dg-top5">${fl.slice(0, 5).map((f) => `<li>${f.de} → ${f.para}: <b>${int(f.pessoas)}</b></li>`).join("")}</ol>
      ${tbl}
      <div class="dg-chips">${lensBtn("imigracao_2022", "Recém-chegados por município")}</div>
      <p class="dg-note">Migração de data fixa: compara onde a pessoa (de 5 anos ou mais) morava 5 anos antes do Censo com onde mora
        na data do Censo. Saldo = chegaram − saíram; taxa líquida = saldo ÷ população de 5 anos ou mais × 1.000. Dados da amostra do Censo.</p>`;
  }

  function tabInss() {
    const isMun = /^\d{7}$/.test(st.sel);
    let head;
    if (isMun) {
      const m = muni(st.sel);
      head = `<h3 class="dg-h">${esc(m.name)} (${m.state})</h3><div class="dg-grid">
        ${kv("Benefícios em dez/2025", int(m.inss_beneficios_dez2025), "of", `${int(m.inss_aposentadorias_dez2025)} aposentadorias · ${int(m.inss_bpc_dez2025)} assistenciais`)}
        ${kv("Por 100 habitantes", dec(m.inss_benef_100hab_2025), "calc")}
        ${kv("Pago em 2025", brl(m.inss_valor_2025), "of")}
        ${kv("Por habitante", brl(m.inss_valor_hab_2025), "calc", "no ano de 2025")}
        ${kv("Em relação ao PIB", pct(m.inss_pct_pib), "calc", "pago em 2025 ÷ PIB 2023")}
      </div>`;
    } else {
      const x = st.sel === "BR" ? doc.brasil.inss : ufRow(st.sel).inss;
      head = `<h3 class="dg-h">${st.sel === "BR" ? "Brasil" : esc(ufRow(st.sel).nome)}</h3><div class="dg-grid">
        ${kv("Benefícios em dez/2025", int(x.beneficios_dez2025), "of")}
        ${kv("Por 100 habitantes", dec(x.por_100hab), "calc")}
        ${kv("Pago em 2025", brl(x.valor_2025), "of")}
        ${kv("Por habitante", brl(x.valor_hab), "calc")}
        ${kv("Em relação ao PIB", pct(x.pct_pib), "calc", "pago em 2025 ÷ PIB 2023")}
      </div>`;
    }
    const rows = [...doc.ufs].sort((p, q) => q.inss.pct_pib - p.inss.pct_pib);
    return `${head}
      <table class="dg-tbl"><caption>UFs por peso do INSS na economia</caption><thead><tr><th>UF</th><th>por 100 hab.</th><th>R$/hab. no ano</th><th>% do PIB</th></tr></thead>
      <tbody>${rows.map((u) => `<tr data-uf="${u.uf}" class="${u.uf === st.sel ? "on" : ""}"><td>${u.uf}</td><td>${dec(u.inss.por_100hab)}</td><td>${int(u.inss.valor_hab)}</td><td>${pct(u.inss.pct_pib)}</td></tr>`).join("")}</tbody></table>
      <div class="dg-chips">${lensBtn("inss_benef_hab_2025", "Benefícios por habitante")}${lensBtn("inss_pct_pib", "INSS ÷ PIB")}</div>
      <p class="dg-note">Fonte: Ministério da Previdência (benefícios emitidos por município, dados do INSS). Inclui aposentadorias,
        pensões, auxílios e benefícios assistenciais (BPC). O PIB municipal mais recente é o de 2023; como os anos são diferentes, a razão
        serve para comparar municípios, não como participação exata. A planilha municipal de 2026 ainda não foi publicada.</p>`;
  }

  function wire(el) {
    el.querySelectorAll("[data-lens]").forEach((b) => (b.onclick = () => { const l = app.lensById.get(b.dataset.lens); if (l) app.setLens(l); }));
    el.querySelectorAll("tr[data-uf]").forEach((tr) => (tr.onclick = () => { st.sel = tr.dataset.uf; render(); app.hash.update(); }));
    el.querySelectorAll("[data-sort]").forEach((b) => (b.onclick = () => { st.ufSort = b.dataset.sort; render(); }));
    const cb = el.querySelector(".dg-flows");
    if (cb) cb.onchange = () => { st.flows = cb.checked; app.requestDraw(); };
    const fy = el.querySelector(".dg-fy");
    if (fy) fy.onchange = () => { st.flowYear = fy.value; render(); app.requestDraw(); };
  }

  // --- camada dos fluxos (arcos entre capitais) -----------------------------------------------------------------
  app.registerOverlay({
    id: "demografia-fluxos", z: 90, space: "world",
    draw(ctx, cam) {
      if (!open || !st.flows || !doc) return;
      const g = app.w.grid;
      const fl = (doc.fluxos[st.flowYear] || []).slice(0, 15).filter((f) => f.cell_de != null && f.cell_para != null);
      if (!fl.length) return;
      const s = cam.scale, mx = fl[0].pessoas;
      ctx.lineCap = "round";
      for (const f of fl.slice().reverse()) {
        const x0 = g.cx(f.cell_de), y0 = g.cy(f.cell_de), x1 = g.cx(f.cell_para), y1 = g.cy(f.cell_para);
        const mxp = (x0 + x1) / 2, myp = (y0 + y1) / 2, dx = x1 - x0, dy = y1 - y0;
        const cx = mxp - dy * 0.22, cy = myp + dx * 0.22;
        const w = (1.5 + 5 * (f.pessoas / mx)) / s;
        ctx.strokeStyle = "rgba(10,8,4,.55)";
        ctx.lineWidth = w + 2 / s;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(cx, cy, x1, y1); ctx.stroke();
        ctx.strokeStyle = "rgba(255,211,106,.9)";
        ctx.lineWidth = w;
        ctx.beginPath(); ctx.moveTo(x0, y0); ctx.quadraticCurveTo(cx, cy, x1, y1); ctx.stroke();
        // ponta no destino
        ctx.fillStyle = "#fff3c4";
        ctx.beginPath(); ctx.arc(x1, y1, (3 + w * s * 0.5) / s, 0, Math.PI * 2); ctx.fill();
      }
    },
  });

  // --- abrir / fechar ---------------------------------------------------------------------------------------------
  async function show() {
    // a doca da esquerda é compartilhada com o "Pergunte": fecha-o antes, pelo próprio botão
    if (document.querySelector(".app-dock-left.pg-dock")) document.getElementById("btn-pergunte")?.click();
    open = true;
    dock = app.ui.dock("left", { width: 430, label: "População" });
    dock.classList.add("dg-dock");
    document.getElementById("btn-demografia")?.classList.add("active");
    render();
    try {
      await ensure();
    } catch (err) {
      console.warn("demografia:", err);
      app.ui.toast?.("Os dados de população não estão neste build.");
      return close();
    }
    render();
    app.hash.update();
  }
  function close() {
    if (!open) return;
    open = false;
    dock?.classList.remove("dg-dock");
    app.ui.undock("left");
    dock = null;
    document.getElementById("btn-demografia")?.classList.remove("active");
    app.requestDraw();
    app.hash.update();
  }

  app.on("mapclick", (ev) => {
    if (!open || !doc || app.mode || ev.cell == null || ev.cell < 0) return false;
    if (app.dados?.ctx && document.body.classList.contains("dd-open")) return false; // o painel Dados tem prioridade
    const { county, counties: cs } = app.w.raw;
    const k = county?.[ev.cell];
    if (k == null || k < 0) return false;
    const geoid = String(cs[k]?.geoid);
    if (!muni(geoid)) return false;
    st.sel = geoid;
    render();
    app.hash.update();
    return true;
  });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register("pop", {
    get() { return open ? `${st.tab}.${st.sel}` : null; },
    set(v) {
      if (!v) { close(); return; }
      const [t, s] = v.split(".");
      if (TABS.some((x) => x.id === t)) st.tab = t;
      if (s) st.sel = s;
      if (open) render(); else show();
    },
  });
  app.demografia = { open: show, close, st };
}
