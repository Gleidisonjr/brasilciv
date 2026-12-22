// Painel "Agro": agronegócio e crédito rural por município. Três abas:
//  - Município: ficha agro (valor da produção por origem, principais lavouras, crédito rural por finalidade e programa,
//    seguro rural, Garantia-Safra) com as medianas da UF e do Brasil ao lado;
//  - Ranking: os 25 maiores do Brasil ou de uma UF em cada métrica;
//  - Preços: médias mensais dos indicadores CEPEA/ESALQ 2015–2026 e o preço recebido pelo produtor na UF (Conab).
// Só estatística descritiva (somas, razões, médias mensais, medianas). Dados: data/agro.json
// (pipeline_br/agro_br.py). Metodologia: docs/metodologia/agro.md. URL: #agro=<geoid> | ranking | precos
import { esc, int, money, popShort } from "../../format.js";

const CSS_HREF = new URL("../../../css/agro.css", import.meta.url).href;
const DOC_URL = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/agro.md";
const TABS = [["ficha", "Município"], ["ranking", "Ranking"], ["precos", "Preços"]];
const PARTE_COR = { lavouras: "#e8c14a", animal: "#7ab2d6", aquicultura: "#4fb3a6", silvicultura: "#3f8f4f", extracao: "#a07a4a" };
const FIN_COR = { custeio: "#e8c14a", investimento: "#7ab2d6", comercializacao: "#c98a4a", industrializacao: "#9a7ad6" };
const PROG = [["pronaf", "Pronaf (agricultura familiar)", "#5fb36a"], ["pronamp", "Pronamp (médio produtor)", "#7ab2d6"], ["demais", "Demais (sem programa e outros)", "#c9a45c"]];
// métricas do ranking: chave da coluna, rótulo, formato, filtro mínimo e nota
const RANK = [
  { k: "vpa", l: "Valor da produção agropecuária", f: "money" },
  { k: "lavouras", l: "Valor das lavouras (PAM)", f: "money" },
  { k: "animal", l: "Produtos de origem animal (PPM)", f: "money" },
  { k: "credito", l: "Crédito rural contratado", f: "money" },
  { k: "pronaf", l: "Crédito do Pronaf", f: "money" },
  { k: "contratos", l: "Contratos de crédito rural", f: "int" },
  { k: "credito_ha", l: "Crédito rural por hectare", f: "rsha", min: ["area_agro", 1000], nota: "Só municípios com 1.000 ha ou mais de lavoura + pastagem." },
  { k: "pronaf_pct", l: "% do crédito que é Pronaf", f: "pct", min: ["credito", 1e6], nota: "Só municípios com R$ 1 milhão ou mais de crédito." },
  { k: "vpa_pib_2023", l: "Valor da produção / PIB (2023)", f: "pct" },
  { k: "psr_subvencao", l: "Subvenção ao seguro rural (PSR)", f: "money" },
  { k: "psr_area_pct", l: "Área com seguro rural (% das lavouras)", f: "pct", min: ["area_lavoura", 1000], nota: "Só municípios com 1.000 ha ou mais de lavouras." },
  { k: "gs_valor", l: "Garantia-Safra pago", f: "money" },
];

function injectCss() {
  if (document.getElementById("agro-css")) return;
  const l = document.createElement("link");
  l.id = "agro-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

const norm = (s) => String(s).normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
const dec = (v, d = 1) => (v == null ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));
function fmt(f, v) {
  if (v == null) return "–";
  if (f === "money") return money(v);
  if (f === "int") return int(v);
  if (f === "pct") return dec(v, 1) + "%";
  if (f === "rsha") return "R$ " + int(v) + "/ha";
  return dec(v, 2);
}

export function install(app) {
  injectCss();
  let open = false, dock = null, D = null, loading = null, sel = null, tab = "ficha", highlight = null;
  let rk = "vpa", rkUf = "", serie = "soja";

  const btn = app.ui.addTopButton({
    id: "btn-agro", icon: "🌾", label: "Agro",
    title: "Agronegócio e crédito rural: valor da produção, crédito rural (Pronaf, Pronamp), seguro rural e preços de commodities",
    onClick: () => (open ? close() : start()),
  });

  function load() {
    if (D) return Promise.resolve(D);
    loading ||= app.loadData("agro").then((d) => {
      if (!d) throw new Error("data/agro.json não carregou");
      const c = Object.fromEntries(d.columns.map((k, i) => [k, i]));
      d.ci = c;
      d.byGeo = new Map(d.rows.map((r) => [r[c.geoid], r]));
      d.ufs = [...new Set(d.rows.map((r) => r[c.uf]))].sort();
      D = d;
      return d;
    });
    return loading;
  }
  const val = (r, k) => {
    const c = D.ci;
    if (k === "area_agro") return (r[c.area_lavoura] || 0) + (r[c.pasto_ha] || 0);
    return r[c[k]];
  };

  function start(arg = null) {
    open = true;
    dock = app.ui.dock("left", { width: 480, label: "Agro" });
    dock.classList.add("ag-dock");
    btn?.classList.add("active");
    dock.innerHTML = `<p class="ag-lead">Carregando…</p>`;
    if (arg === "ranking" || arg === "precos") tab = arg;
    load().then(() => {
      // ao abrir pelo link (#agro=<geoid>) o mapa ainda está montando: o voo espera um pouco
      if (arg && D.byGeo.has(arg)) { pick(arg); setTimeout(() => { if (open && sel === arg) pick(arg, { fly: true }); }, 1800); }
      else render();
    }).catch((e) => { if (dock) dock.innerHTML = `<p class="ag-lead ag-err">Não foi possível carregar os dados (${esc(e.message || e)}).</p>`; });
    app.hash.update();
  }

  function close() {
    open = false;
    clearHighlight();
    dock?.classList.remove("ag-dock");
    btn?.classList.remove("active");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  function clearHighlight() {
    if (highlight && app.state.highlight === highlight) app.setHighlight(null);
    highlight = null;
  }

  let cells = null;
  function cellIndex() {
    if (cells) return cells;
    cells = new Map();
    const { county, counties } = app.w.raw;
    if (county && counties) {
      for (let i = 0; i < county.length; i++) {
        const k = county[i];
        if (k < 0) continue;
        const g = counties[k]?.geoid;
        if (!g) continue;
        if (!cells.has(g)) cells.set(g, []);
        cells.get(g).push(i);
      }
    }
    return cells;
  }
  function geoAtCell(cell) {
    const k = app.w.raw.county?.[cell];
    return k == null || k < 0 ? null : app.w.raw.counties?.[k]?.geoid || null;
  }

  function pick(geo, { fly = false } = {}) {
    if (!D?.byGeo.has(geo)) return;
    sel = geo;
    tab = "ficha";
    render();
    clearHighlight();
    const cs = cellIndex().get(geo) || [];
    if (cs.length) {
      highlight = { cells: new Set(cs), dimOthers: false, color: "#ffe08a" };
      app.setHighlight(highlight);
      if (fly) {
        const b = app.highlightBounds(highlight);
        if (b) {
          const pad = Math.max(app.w.grid.R * 10, (b.x1 - b.x0 + b.y1 - b.y0) * 0.5);
          app.fitBounds(b.x0 - pad, b.y0 - pad, b.x1 + pad, b.y1 + pad, { maxScale: 40 / app.w.grid.R, ms: 650 });
        }
      }
    }
    app.hash.update();
  }

  // --- moldura ---------------------------------------------------------------------------------------------------
  function render() {
    if (!dock || !D) return;
    dock.innerHTML = `
      <div class="ag-head">
        <h2 class="ag-title"><span aria-hidden="true">🌾</span> Agro e crédito rural</h2>
        <button type="button" class="btn btn-icon ag-close" aria-label="Fechar" title="Fechar (Esc)">✕</button>
      </div>
      <div class="ag-tabs" role="tablist">${TABS.map(([id, n]) => `<button type="button" role="tab" class="ag-tab ${id === tab ? "on" : ""}" aria-selected="${id === tab}" data-t="${id}">${n}</button>`).join("")}</div>
      <div class="ag-body"></div>
      <p class="ag-fine"><b>Dado oficial:</b> crédito rural (SICOR/BCB), valor da produção e área (IBGE: PAM, PPM, PEVS), preços (CEPEA/ESALQ, Conab),
        seguro rural (PSR/MAPA), Garantia-Safra (Portal da Transparência). <b>Cálculo do projeto:</b> somas, razões (R$/ha, %), médias mensais,
        medianas e rankings. <a href="${DOC_URL}" target="_blank" rel="noopener">Metodologia e conferência dos totais</a>.</p>`;
    dock.querySelector(".ag-close").onclick = close;
    dock.querySelectorAll(".ag-tab").forEach((b) => { b.onclick = () => { tab = b.dataset.t; render(); app.hash.update(); }; });
    const body = dock.querySelector(".ag-body");
    if (tab === "ficha") renderFicha(body);
    else if (tab === "ranking") renderRanking(body);
    else renderPrecos(body);
  }

  function searchBox(host) {
    host.innerHTML = `<div class="ag-search">
        <input type="search" class="ag-input" placeholder="Buscar município" autocomplete="off" spellcheck="false" aria-label="Buscar município">
        <div class="ag-results" role="listbox" hidden></div></div>
      <p class="ag-hint">${app.isMobile() ? "Toque" : "Clique"} num hex do mapa ou busque pelo nome.</p>`;
    const input = host.querySelector(".ag-input"), box = host.querySelector(".ag-results");
    const c = D.ci;
    let res = [];
    input.addEventListener("input", () => {
      const q = norm(input.value.trim());
      if (!q) { box.hidden = true; return; }
      res = D.rows.filter((r) => norm(r[c.name]).includes(q))
        .sort((a, b) => (norm(a[c.name]).startsWith(q) ? 0 : 1) - (norm(b[c.name]).startsWith(q) ? 0 : 1) || (b[c.pop] || 0) - (a[c.pop] || 0)).slice(0, 12);
      box.innerHTML = res.length ? res.map((r, i) => `<div class="ag-opt" role="option" data-i="${i}"><b>${esc(r[c.name])}</b> <span class="muted">· ${esc(r[c.uf])}</span><span class="ag-pop">${r[c.pop] ? popShort(r[c.pop]) : ""}</span></div>`).join("")
        : `<div class="ag-opt muted">Nenhum município</div>`;
      box.hidden = false;
    });
    input.addEventListener("keydown", (e) => { if (e.key === "Enter" && res[0]) pick(res[0][c.geoid], { fly: true }); });
    box.addEventListener("click", (e) => {
      const o = e.target.closest("[data-i]");
      if (o) pick(res[+o.dataset.i][c.geoid], { fly: true });
    });
  }

  // barra empilhada horizontal
  const stack = (parts, total) => `<div class="ag-stack">${parts.filter((p) => p.v > 0).map((p) =>
    `<i style="width:${(p.v / total * 100).toFixed(2)}%;background:${p.cor}" title="${esc(p.l)}: ${esc(money(p.v))} (${dec(p.v / total * 100, 1)}%)"></i>`).join("")}</div>`;
  const legend = (parts, total) => `<ul class="ag-leg">${parts.filter((p) => p.v > 0).map((p) =>
    `<li><span class="ag-sw" style="background:${p.cor}"></span>${esc(p.l)} <b>${esc(money(p.v))}</b> <span class="muted">${dec(p.v / total * 100, 1)}%</span>${p.n != null ? ` <span class="muted">· ${int(p.n)} contratos</span>` : ""}</li>`).join("")}</ul>`;
  const lensBtn = (id, t = "Ver no mapa") => app.lensById?.get(id) ? `<button type="button" class="ag-lens" data-l="${id}" title="${t}">🗺 mapa</button>` : "";

  // --- ficha ---------------------------------------------------------------------------------------------------
  function renderFicha(el) {
    el.innerHTML = `<div class="ag-sbox"></div><div class="ag-ficha"></div>`;
    searchBox(el.querySelector(".ag-sbox"));
    const f = el.querySelector(".ag-ficha");
    const r = sel ? D.byGeo.get(sel) : null;
    if (!r) { f.innerHTML = resumoBrasil(); wireLens(f); return; }
    const c = D.ci, uf = r[c.uf], A = D.ano_producao, AC = D.ano_credito;
    const partes = D.partes_vpa.map((p) => ({ l: p.label, v: r[c[p.id]] || 0, cor: PARTE_COR[p.id] }));
    const vpa = r[c.vpa];
    const med = (k) => [D.resumo.uf[uf]?.[k]?.p50, D.resumo.brasil[k]?.p50];
    const cmp = (k, f2) => { const [mu, mb] = med(k); return `<span class="ag-med">mediana ${esc(uf)} ${esc(fmt(f2, mu))} · Brasil ${esc(fmt(f2, mb))}</span>`; };
    const top = r[c.top_produtos] || [];
    const ani = Object.entries(r[c.animal_detalhe] || {}).sort((a, b) => b[1] - a[1]);
    let h = `<h3 class="ag-name">${esc(r[c.name])} <span class="muted">· ${esc(uf)} · ${int(r[c.pop])} hab.</span></h3>`;
    // valor da produção
    h += `<section class="ag-sec"><h4>Valor da produção agropecuária ${A} ${lensBtn(`vpa_km2_${A}`)}</h4>`;
    if (vpa) {
      h += `<div class="ag-big">${esc(money(vpa))}</div>${stack(partes, vpa)}${legend(partes, vpa)}`;
      if (top.length) h += `<p class="ag-sub">Principais lavouras (valor ${A})</p><ol class="ag-top">${top.map(([n, v]) => `<li>${esc(n)} <b>${esc(money(v))}</b></li>`).join("")}</ol>`;
      if (ani.length) h += `<p class="ag-sub">Produtos de origem animal</p><ol class="ag-top">${ani.slice(0, 4).map(([n, v]) => `<li>${esc(n)} <b>${esc(money(v))}</b></li>`).join("")}</ol>`;
      h += `<p class="ag-kv">Área de lavouras: <b>${int(r[c.area_lavoura])} ha</b> · pastagem (MapBiomas 2024): <b>${int(r[c.pasto_ha])} ha</b></p>`;
      if (r[c.vpa_pib_2023] != null) h += `<p class="ag-kv">Valor da produção / PIB (2023): <b>${esc(fmt("pct", r[c.vpa_pib_2023]))}</b> ${lensBtn("vpa_pib_2023")}<br>${cmp("vpa_pib_2023", "pct")}</p>`;
      h += `<p class="ag-note">Não inclui o valor dos animais abatidos (o IBGE não publica por município). Valor bruto: inclui insumos, por isso não é comparável ao PIB agropecuário.</p>`;
    } else h += `<p class="ag-hint">Sem produção registrada no IBGE.</p>`;
    h += `</section>`;
    // crédito rural
    if (AC) {
      h += `<section class="ag-sec"><h4>Crédito rural contratado em ${AC} ${lensBtn(`credito_rural_ha_${AC}`)}</h4>`;
      if (r[c.credito]) {
        const tot = r[c.credito];
        const fins = D.credito.finalidades.map((x) => ({ l: x.label, v: r[c[x.id]] || 0, n: r[c[x.id + "_n"]], cor: FIN_COR[x.id] }));
        const progs = PROG.map(([k, l, cor]) => ({ l, v: r[c[k]] || 0, n: r[c[k + "_n"]], cor }));
        h += `<div class="ag-big">${esc(money(tot))} <small>${int(r[c.contratos])} contratos · média ${esc(money(tot / r[c.contratos]))} por contrato</small></div>
          <p class="ag-sub">Por finalidade</p>${stack(fins, tot)}${legend(fins, tot)}
          <p class="ag-sub">Por programa</p>${stack(progs, tot)}${legend(progs, tot)}
          <p class="ag-kv">Atividade: agrícola <b>${esc(money(r[c.agricola]))}</b> · pecuária <b>${esc(money(r[c.pecuaria]))}</b></p>
          <p class="ag-kv">Crédito por hectare (lavoura + pastagem): <b>${esc(fmt("rsha", r[c.credito_ha]))}</b><br>${cmp("credito_ha", "rsha")}</p>
          <p class="ag-kv">Participação do Pronaf: <b>${esc(fmt("pct", r[c.pronaf_pct]))}</b> ${lensBtn(`pronaf_pct_${AC}`)}<br>${cmp("pronaf_pct", "pct")}</p>`;
        if (r[c.credito_2026] != null) {
          const m = D.credito.anos["2026"]?.meses || [];
          h += `<p class="ag-kv">2026 (jan–${String(m[m.length - 1] || "").padStart(2, "0")}, ano incompleto): <b>${esc(money(r[c.credito_2026]))}</b> em ${int(r[c.contratos_2026])} contratos</p>`;
        }
        h += `<p class="ag-note">O crédito é registrado no município do empreendimento financiado. Valores nominais.</p>`;
      } else h += `<p class="ag-hint">Nenhum contrato de crédito rural registrado no município em ${AC}.</p>`;
      h += `</section>`;
    }
    // seguro e garantia-safra
    h += `<section class="ag-sec"><h4>Seguro rural (PSR) e Garantia-Safra, 2025 ${lensBtn("psr_area_pct_2025")}</h4>`;
    if (r[c.psr_apolices]) {
      h += `<p class="ag-kv">${int(r[c.psr_apolices])} apólices subvencionadas · <b>${int(r[c.psr_area])} ha</b> segurados
        (${esc(fmt("pct", r[c.psr_area_pct]))} da área de lavouras) · prêmio ${esc(money(r[c.psr_premio]))}, dos quais
        <b>${esc(money(r[c.psr_subvencao]))}</b> pagos pela subvenção federal · importância segurada ${esc(money(r[c.psr_lim_garantia]))}<br>${cmp("psr_area_pct", "pct")}</p>`;
    } else h += `<p class="ag-kv muted">Nenhuma apólice do PSR em 2025.</p>`;
    if (r[c.gs_valor]) h += `<p class="ag-kv">Garantia-Safra: <b>${esc(money(r[c.gs_valor]))}</b> pagos em 2025 (${int(r[c.gs_pagamentos])} pagamentos a agricultores familiares do Semiárido).</p>`;
    h += `</section>`;
    f.innerHTML = h;
    wireLens(f);
  }

  function resumoBrasil() {
    const AC = D.ano_credito, cb = D.credito.anos[String(AC)];
    const tot = D.partes_vpa.reduce((s, p) => s + p.total, 0);
    const partes = D.partes_vpa.map((p) => ({ l: p.label, v: p.total, cor: PARTE_COR[p.id] }));
    let h = `<h3 class="ag-name">Brasil</h3><section class="ag-sec"><h4>Valor da produção agropecuária ${D.ano_producao}</h4>
      <div class="ag-big">${esc(money(tot))}</div>${stack(partes, tot)}${legend(partes, tot)}
      <p class="ag-sub">Maiores lavouras</p><ol class="ag-top">${D.produtos_brasil.slice(0, 8).map(([n, v]) => `<li>${esc(n)} <b>${esc(money(v))}</b></li>`).join("")}</ol></section>`;
    if (cb) {
      const fins = D.credito.finalidades.map((x) => ({ l: x.label, v: cb[x.id], cor: FIN_COR[x.id] }));
      const progs = PROG.map(([k, l, cor]) => ({ l, v: cb[k], cor }));
      h += `<section class="ag-sec"><h4>Crédito rural ${AC}</h4><div class="ag-big">${esc(money(cb.valor))} <small>${int(cb.contratos)} contratos</small></div>
        <p class="ag-sub">Por finalidade</p>${stack(fins, cb.valor)}${legend(fins, cb.valor)}
        <p class="ag-sub">Por programa</p>${stack(progs, cb.valor)}${legend(progs, cb.valor)}</section>`;
    }
    const ps = D.psr["2025"], gs = D.garantia_safra["2025"];
    if (ps || gs) h += `<section class="ag-sec"><h4>Seguro rural e Garantia-Safra, 2025</h4>
      ${ps ? `<p class="ag-kv">PSR: ${int(ps.apolices)} apólices, ${int(ps.area_ha)} ha, subvenção de <b>${esc(money(ps.subvencao))}</b>.</p>` : ""}
      ${gs ? `<p class="ag-kv">Garantia-Safra: <b>${esc(money(gs.valor))}</b> em ${int(gs.pagamentos)} pagamentos, ${int(gs.municipios)} municípios.</p>` : ""}</section>`;
    return `<p class="ag-lead">Escolha um município para a ficha agro. Abaixo, o total do Brasil.</p>` + h;
  }

  function wireLens(el) {
    el.querySelectorAll(".ag-lens").forEach((b) => { b.onclick = () => app.setLens(b.dataset.l); });
  }

  // --- ranking -------------------------------------------------------------------------------------------------
  function renderRanking(el) {
    const m = RANK.find((x) => x.k === rk) || RANK[0];
    const c = D.ci;
    let rows = D.rows.filter((r) => r[c[m.k]] != null && r[c[m.k]] > 0 && (!rkUf || r[c.uf] === rkUf));
    if (m.min) rows = rows.filter((r) => (val(r, m.min[0]) || 0) >= m.min[1]);
    rows.sort((a, b) => b[c[m.k]] - a[c[m.k]]);
    const n = rows.length, top = rows.slice(0, 25), max = top[0]?.[c[m.k]] || 1;
    const sum = rows.reduce((s, r) => s + r[c[m.k]], 0);
    const somavel = m.f === "money" || m.f === "int";
    const s = [...rows].map((r) => r[c[m.k]]).sort((a, b) => a - b);
    const mediana = s.length ? s[Math.floor((s.length - 1) / 2)] : null;
    el.innerHTML = `
      <div class="ag-ctl">
        <label>Métrica <select class="ag-rk">${RANK.map((x) => `<option value="${x.k}" ${x.k === m.k ? "selected" : ""}>${esc(x.l)}</option>`).join("")}</select></label>
        <label>Onde <select class="ag-uf"><option value="">Brasil</option>${D.ufs.map((u) => `<option ${u === rkUf ? "selected" : ""}>${u}</option>`).join("")}</select></label>
      </div>
      <p class="ag-hint">${int(n)} municípios com valor${somavel ? ` · soma ${esc(fmt(m.f, sum))}` : ""} · mediana ${esc(fmt(m.f, mediana))}${somavel && top.length ? ` · os 25 primeiros somam ${dec(top.reduce((s2, r) => s2 + r[c[m.k]], 0) / sum * 100, 1)}%` : ""}</p>
      ${m.nota ? `<p class="ag-note">${esc(m.nota)}</p>` : ""}
      <ol class="ag-rank">${top.map((r) => `<li data-g="${r[c.geoid]}"><span class="ag-rn">${esc(r[c.name])} <span class="muted">${esc(r[c.uf])}</span></span>
        <span class="ag-rb"><i style="width:${(r[c[m.k]] / max * 100).toFixed(1)}%"></i></span><b>${esc(fmt(m.f, r[c[m.k]]))}</b></li>`).join("")}</ol>`;
    el.querySelector(".ag-rk").onchange = (e) => { rk = e.target.value; render(); };
    el.querySelector(".ag-uf").onchange = (e) => { rkUf = e.target.value; render(); };
    el.querySelectorAll(".ag-rank li").forEach((li) => { li.onclick = () => pick(li.dataset.g, { fly: true }); });
  }

  // --- preços --------------------------------------------------------------------------------------------------
  function renderPrecos(el) {
    const S = D.precos.find((p) => p.id === serie) || D.precos[0];
    if (!S) { el.innerHTML = `<p class="ag-hint">Sem séries de preços.</p>`; return; }
    serie = S.id;
    const v = S.valores, mm = S.meses, n = v.length;
    const ult = v[n - 1], ant = n > 12 ? v[n - 13] : null;
    let imin = 0, imax = 0;
    v.forEach((x, i) => { if (x < v[imin]) imin = i; if (x > v[imax]) imax = i; });
    const mes = (s) => { const [a, m] = s.split("-"); return `${m}/${a}`; };
    const r = sel ? D.byGeo.get(sel) : null, uf = r ? r[D.ci.uf] : null;
    const conabId = { cafe_arabica: "cafe", cafe_robusta: "cafe" }[S.id] || S.id;
    const cu = D.precos_uf[conabId];
    el.innerHTML = `
      <div class="ag-ctl"><label>Produto <select class="ag-se">${D.precos.map((p) => `<option value="${p.id}" ${p.id === S.id ? "selected" : ""}>${esc(p.nome)}</option>`).join("")}</select></label></div>
      <p class="ag-sub">${esc(S.indicador)} · ${esc(S.unidade)} · média mensal, R$ correntes</p>
      ${lineChart([{ x: mm, y: v, cor: "#e8c14a" }], { fmtY: (y) => dec(y, y < 10 ? 2 : 0) })}
      <table class="ag-tab2"><tbody>
        <tr><th>Último dia (${esc(S.ultimo.data.split("-").reverse().join("/"))})</th><td>${dec(S.ultimo.valor, 2)}</td></tr>
        <tr><th>Média de ${esc(mes(mm[n - 1]))}${S.obs[n - 1] < 15 ? " (mês em curso)" : ""}</th><td>${dec(ult, 2)}</td></tr>
        ${ant ? `<tr><th>Mesmo mês de ${mm[n - 13].slice(0, 4)}</th><td>${dec(ant, 2)} <small>(${ult >= ant ? "+" : ""}${dec((ult / ant - 1) * 100, 1)}%)</small></td></tr>` : ""}
        <tr><th>Menor média mensal desde ${mm[0].slice(0, 4)}</th><td>${dec(v[imin], 2)} <small>(${esc(mes(mm[imin]))})</small></td></tr>
        <tr><th>Maior média mensal desde ${mm[0].slice(0, 4)}</th><td>${dec(v[imax], 2)} <small>(${esc(mes(mm[imax]))})</small></td></tr>
      </tbody></table>
      <p class="ag-note">Preços nominais (sem descontar a inflação): parte da alta de longo prazo é só inflação. Média mensal = média simples dos dias com cotação.</p>
      ${cu ? precoUf(cu, uf, S) : ""}`;
    el.querySelector(".ag-se").onchange = (e) => { serie = e.target.value; render(); };
  }

  function precoUf(cu, uf, S) {
    const ufs = Object.keys(cu.uf).sort();
    const show = uf && cu.uf[uf] ? [uf] : [];
    const pal = ["#7ab2d6", "#5fb36a", "#d98a6a", "#b48ad6"];
    // UF do município escolhido + as de maior número de meses (até 3 no total), para comparação
    const extra = ufs.filter((u) => !show.includes(u)).sort((a, b) => cu.uf[b].length - cu.uf[a].length).slice(0, 3 - show.length);
    const lst = [...show, ...extra];
    const series = lst.map((u, i) => ({ x: cu.uf[u].map((p) => p[0]), y: cu.uf[u].map((p) => p[1]), cor: pal[i], nome: u }));
    return `<h4 class="ag-h4">Preço recebido pelo produtor por UF (Conab) · ${esc(cu.unidade)}</h4>
      ${lineChart(series, { fmtY: (y) => dec(y, y < 10 ? 2 : 0), legend: true })}
      <p class="ag-note">${uf && !cu.uf[uf] ? `A Conab não publica este produto para ${esc(uf)}. ` : ""}Conab: R$/kg convertido para ${esc(cu.unidade)};
        média simples das classificações do produto no mês. Não é o mesmo indicador do CEPEA (praça e prazo diferentes).
        UFs com dados: ${esc(ufs.join(", "))}.</p>`;
  }

  function lineChart(series, { fmtY, legend = false }) {
    const W = 440, H = 200, L = 46, R = 8, T = 10, B = 24;
    const xs = [...new Set(series.flatMap((s) => s.x))].sort();
    const ys = series.flatMap((s) => s.y);
    if (!xs.length) return "";
    let y0 = Math.min(...ys), y1 = Math.max(...ys);
    const pad = (y1 - y0) * 0.08 || 1;
    y0 = Math.max(0, y0 - pad); y1 += pad;
    const xi = new Map(xs.map((x, i) => [x, i]));
    const px = (x) => L + (W - L - R) * (xs.length > 1 ? xi.get(x) / (xs.length - 1) : 0.5);
    const py = (y) => T + (H - T - B) * (1 - (y - y0) / (y1 - y0));
    const ty = [0, 1, 2, 3, 4].map((i) => y0 + (y1 - y0) * i / 4);
    const anos = xs.filter((x) => x.endsWith("-01"));
    const tx = anos.length > 1 ? anos.filter((_, i) => i % Math.ceil(anos.length / 7) === 0) : xs.filter((_, i) => i % Math.ceil(xs.length / 6) === 0);
    const lab = (x) => (anos.length > 1 ? x.slice(0, 4) : x.slice(5) + "/" + x.slice(2, 4));
    return `<svg viewBox="0 0 ${W} ${H}" class="ag-svg" role="img" aria-label="Gráfico de linha dos preços mensais">
      ${ty.map((t) => `<line class="ag-grid" x1="${L}" x2="${W - R}" y1="${py(t)}" y2="${py(t)}"></line><text class="ag-tick" x="${L - 4}" y="${py(t) + 3}" text-anchor="end">${esc(fmtY(t))}</text>`).join("")}
      ${tx.map((x) => `<text class="ag-tick" x="${px(x)}" y="${H - 8}" text-anchor="middle">${esc(lab(x))}</text>`).join("")}
      ${series.map((s) => `<polyline fill="none" stroke="${s.cor}" stroke-width="1.8" points="${s.x.map((x, i) => `${px(x).toFixed(1)},${py(s.y[i]).toFixed(1)}`).join(" ")}"></polyline>`).join("")}
    </svg>${legend ? `<div class="ag-leg2">${series.map((s) => `<span><i style="background:${s.cor}"></i>${esc(s.nome)}</span>`).join("")}</div>` : ""}`;
  }

  // --- eventos -------------------------------------------------------------------------------------------------
  app.on("mapclick", (ev) => {
    if (!open || !D || app.mode || ev.cell == null || ev.cell < 0) return false;
    const geo = geoAtCell(ev.cell);
    if (!geo || !D.byGeo.has(geo)) return false;
    if (app.state.selectedCity || app.state.selectedState != null) app.clearSelection();
    pick(geo);
    return true;
  });
  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register("agro", {
    get: () => (!open ? null : tab === "ficha" ? sel || "1" : tab),
    set: (v) => {
      if (v && !open) start(v);
      else if (v && open && /^\d{7}$/.test(v) && v !== sel) load().then(() => pick(v));
      else if (v && open && (v === "ranking" || v === "precos") && v !== tab) { tab = v; render(); }
      else if (!v && open) close();
    },
  });
  app.agro = { open: start, close, pick: (g) => (open ? load().then(() => pick(g, { fly: true })) : start(g)) };
}
