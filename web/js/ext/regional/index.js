// Painel "Regional": indicadores DESCRITIVOS de economia regional calculados no passo pipeline_br/regional_br.py.
// Abas: Setores (emprego e QL por seção CNAE), Município (QL, shift-share, HHI e entropia de um município),
// Shift-share (por região e UF), Desigualdade (Gini e Theil T 2002–2023, decomposição entre/dentro) e Método
// (validação contra os totais oficiais, explicação de cada fórmula). Dados: data/regional.json e, sob demanda,
// data/regional_mun.json. Metodologia completa: docs/metodologia/regional.md. URL: #regional=<aba>[.<geoid>]
import { esc } from "../../format.js";
import { lineChart } from "./chart.js";

const CSS_HREF = new URL("../../../css/regional.css", import.meta.url).href;
const DOC_URL = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/regional.md";
const TABS = [
  { id: "setores", name: "Setores" },
  { id: "municipio", name: "Município" },
  { id: "shiftshare", name: "Shift-share" },
  { id: "desigualdade", name: "Desigualdade" },
  { id: "metodo", name: "Método" },
];
const OFICIAL = `<span class="rg-badge rg-of" title="Número publicado ou somado diretamente de dado oficial">dado oficial</span>`;
const CALC = `<span class="rg-badge rg-calc" title="Conta feita no brasilciv a partir de dados oficiais (ver Método)">cálculo</span>`;

const nf = (v, d = 0) => (v == null || !Number.isFinite(v) ? "–" : v.toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d }));
const pct = (v, d = 1) => (v == null || !Number.isFinite(v) ? "–" : `${(v * 100).toLocaleString("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d })}%`);
const sgn = (v, d = 0) => (v == null || !Number.isFinite(v) ? "–" : (v > 0 ? "+" : "") + nf(v, d));

function injectCss() {
  if (document.getElementById("regional-css")) return;
  const l = document.createElement("link");
  l.id = "regional-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

export function install(app) {
  injectCss();
  let open = false, dock = null, R = null, loading = null, munLoading = null;
  const st = { tab: "setores", geoid: null, sort: "e2025", desc: true };

  app.ui.addTopButton({
    id: "btn-regional", icon: "🗺️", label: "Regional",
    title: "Economia regional: especialização (QL), shift-share, diversificação e desigualdade entre municípios",
    onClick: () => (open ? close() : start()),
  });

  function ensure() {
    loading = loading || app.loadData("regional").then((d) => {
      if (!d) throw new Error("data/regional.json ausente");
      R = d;
      return d;
    });
    return loading;
  }
  const ensureMun = () => (munLoading = munLoading || app.loadData("regional_mun"));

  function start(tab = st.tab) {
    open = true;
    st.tab = tab;
    dock = app.ui.dock("left", { width: 500, label: "Economia regional" });
    dock.classList.add("rg-dock");
    dock.innerHTML = `<div class="rg-status">Carregando…</div>`;
    ensure().then(render, (e) => { if (dock) dock.innerHTML = `<div class="rg-status err">${esc(e.message || e)}</div>`; });
  }
  function close() {
    open = false;
    clearHighlight();
    dock?.classList.remove("rg-dock");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  // --- mapa: destaque e lentes --------------------------------------------------------------------------------
  let cellsByGeoid = null, myHl = null;
  function cellsOf(g) {
    if (!cellsByGeoid) {
      cellsByGeoid = new Map();
      const { county, counties } = app.w.raw;
      if (county && counties) {
        for (let i = 0; i < county.length; i++) {
          const k = county[i];
          if (k < 0) continue;
          const id = String(counties[k]?.geoid);
          if (!cellsByGeoid.has(id)) cellsByGeoid.set(id, []);
          cellsByGeoid.get(id).push(i);
        }
      }
    }
    return cellsByGeoid.get(String(g)) || [];
  }
  function highlight(geoids, fly = false) {
    const cells = geoids.flatMap(cellsOf);
    if (!cells.length) return;
    myHl = { cells: new Set(cells), color: "#ffe08a" };
    app.setHighlight(myHl);
    if (fly) {
      const g = app.w.grid;
      let x0 = Infinity, y0 = Infinity, x1 = -Infinity, y1 = -Infinity;
      for (const i of cells) {
        const x = g.cx(i), y = g.cy(i);
        x0 = Math.min(x0, x); y0 = Math.min(y0, y); x1 = Math.max(x1, x); y1 = Math.max(y1, y);
      }
      const pad = g.R * 8;
      app.fitBounds(x0 - pad, y0 - pad, x1 + pad, y1 + pad, { maxScale: 1.4 });
    }
  }
  function clearHighlight() {
    if (myHl && app.state.highlight === myHl) app.setHighlight(null);
    myHl = null;
  }
  const lensBtn = (id, label) => `<button class="btn rg-lens" data-lens="${id}" title="Pintar o mapa com esta lente">🗺️ ${esc(label)}</button>`;

  // --- render -------------------------------------------------------------------------------------------------
  function render() {
    if (!dock || !R) return;
    dock.innerHTML = `<div class="rg-head"><h2 class="rg-title">Economia regional</h2>
        <button class="btn rg-close" aria-label="Fechar">✕</button></div>
      <p class="rg-lead">Indicadores descritivos clássicos de economia regional (Haddad 1989) sobre dados oficiais: RAIS (MTE) e
        PIB dos Municípios (IBGE). ${OFICIAL} = número oficial; ${CALC} = conta feita aqui, explicada na aba Método. Nada aqui é previsão.</p>
      <div class="rg-tabs" role="tablist">${TABS.map((t) => `<button role="tab" class="rg-tab ${t.id === st.tab ? "on" : ""}" aria-selected="${t.id === st.tab}" data-tab="${t.id}">${t.name}</button>`).join("")}</div>
      <div class="rg-body"></div>`;
    dock.querySelector(".rg-close").onclick = close;
    dock.querySelectorAll(".rg-tab").forEach((b) => (b.onclick = () => { st.tab = b.dataset.tab; render(); app.hash.update(); }));
    const body = dock.querySelector(".rg-body");
    ({ setores: renderSetores, municipio: renderMunicipio, shiftshare: renderShift, desigualdade: renderDesig, metodo: renderMetodo })[st.tab](body);
    body.querySelectorAll(".rg-lens").forEach((b) => (b.onclick = () => app.setLens(b.dataset.lens)));
    body.querySelectorAll("[data-geo]").forEach((a) => (a.onclick = (e) => { e.preventDefault(); openMuni(a.dataset.geo); }));
  }

  const muniName = (g) => (R.nomes[g] ? `${R.nomes[g][0]} (${R.nomes[g][1]})` : g);
  const muniLink = (g) => (R.nomes[g] ? `<a href="#" data-geo="${esc(g)}">${esc(muniName(g))}</a>` : esc(g));
  function openMuni(g) {
    if (!R.nomes[g]) return;
    st.tab = "municipio";
    st.geoid = g;
    render();
    highlight([g], true);
    app.hash.update();
  }
  const sw = (s) => `<span class="rg-sw" style="background:${R.secoes[s]?.cor || "#777"}"></span>`;

  // Setores -----------------------------------------------------------------------------------------------------
  function renderSetores(body) {
    if (!R.setores) { body.innerHTML = `<p class="rg-status">Sem dados da RAIS neste build.</p>`; return; }
    const rows = R.setores.map((d) => ({ ...d, var: d.e2015 ? d.e2025 / d.e2015 - 1 : null }));
    const k = st.sort;
    rows.sort((a, b) => ((a[k] ?? -Infinity) > (b[k] ?? -Infinity) ? 1 : (a[k] ?? -Infinity) < (b[k] ?? -Infinity) ? -1 : 0) * (st.desc ? -1 : 1));
    const th = (id, label, tip) => `<th data-sort="${id}" title="${esc(tip)}" class="${k === id ? "on" : ""}">${label}${k === id ? (st.desc ? " ▾" : " ▴") : ""}</th>`;
    const min = R.parametros.min_emp;
    body.innerHTML = `<div class="rg-row">${lensBtn("especializacao_ql_2025", "Especialização")} ${lensBtn("ql_max_2025", "Maior QL")}
        ${lensBtn("ql_agro_2025", "QL agro")} ${lensBtn("ql_industria_2025", "QL indústria")}</div>
      <p class="rg-fine"><b>Quociente locacional (QL)</b> ${CALC}: quanto um setor pesa no emprego formal do município comparado com o peso
        dele no Brasil. QL = 2 → o setor tem o dobro do peso local que tem no país. O município é "especializado" num setor quando
        QL &gt; 1 e há ao menos ${min} vínculos nele (administração pública, serviços domésticos e organismos internacionais ficam fora).</p>
      <p class="rg-fine">Vínculos ativos em 31/12 ${OFICIAL} (soma dos microdados da RAIS por seção CNAE 2.0). Clique numa linha para ver os
        municípios com maior QL no setor.</p>
      <div class="rg-tablewrap"><table class="rg-table"><thead><tr>${th("sec", "Seção", "Seção CNAE 2.0")}${th("e2025", "Vínculos 2025", "Vínculos ativos em 31/12/2025")}
        ${th("var", "Δ 2015–25", "Variação dos vínculos entre 31/12/2015 e 31/12/2025")}${th("n_ql1", "QL&gt;1", "Municípios com QL > 1 e ao menos " + min + " vínculos no setor")}
        ${th("n_principal", "Principal", "Municípios em que este é o setor de maior QL")}</tr></thead>
      <tbody>${rows.map((d) => `<tr data-sec="${d.sec}" class="rg-click"><td>${sw(d.sec)}${d.sec} · ${esc(d.curto)}</td>
        <td class="n">${nf(d.e2025)}</td><td class="n">${d.var == null ? "–" : sgn(d.var * 100, 1) + "%"}</td><td class="n">${nf(d.n_ql1)}</td><td class="n">${nf(d.n_principal)}</td></tr>
        <tr class="rg-detail" data-for="${d.sec}" hidden><td colspan="5">${esc(d.nome)}. Maiores QL (≥ ${min} vínculos):
          ${d.top.map(([g, q, e]) => `${muniLink(g)} QL ${nf(q, 1)} (${nf(e)} vínc.)`).join(" · ") || "–"}</td></tr>`).join("")}</tbody></table></div>
      ${R.diversificacao ? `<h4 class="rg-h4">Diversificação do emprego ${CALC}</h4>
      <div class="rg-row">${lensBtn("hhi_emprego_2025", "HHI")} ${lensBtn("entropia_emprego_2025", "Entropia")}</div>
      <p class="rg-fine">HHI = soma dos quadrados das participações dos 21 setores no emprego (perto de 1 = tudo num setor só). Entropia relativa:
        0 = um setor só, 1 = emprego igualmente repartido. Brasil inteiro: HHI ${nf(R.diversificacao.hhi_brasil, 3)}, entropia ${nf(R.diversificacao.entropia_brasil, 3)};
        município mediano: HHI ${nf(R.diversificacao.hhi_mediana, 3)}, entropia ${nf(R.diversificacao.entropia_mediana, 3)}.</p>
      <div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>Faixa do HHI</th>${Object.keys(R.diversificacao.faixas_hhi).map((f) => `<th>${f.replace(".", ",").replace("1.01", "1")}</th>`).join("")}</tr></thead>
        <tbody><tr><td>Municípios</td>${Object.values(R.diversificacao.faixas_hhi).map((v) => `<td class="n">${nf(v)}</td>`).join("")}</tr></tbody></table></div>` : ""}`;
    body.querySelectorAll("th[data-sort]").forEach((h) => (h.onclick = () => {
      if (st.sort === h.dataset.sort) st.desc = !st.desc; else { st.sort = h.dataset.sort; st.desc = h.dataset.sort !== "sec"; }
      render();
    }));
    body.querySelectorAll("tr[data-sec]").forEach((tr) => (tr.onclick = (e) => {
      if (e.target.closest("a")) return;
      const det = body.querySelector(`tr[data-for="${tr.dataset.sec}"]`);
      det.hidden = !det.hidden;
      const d = R.setores.find((x) => x.sec === tr.dataset.sec);
      if (!det.hidden) highlight(d.top.map((t) => t[0]));
    }));
  }

  // Município ---------------------------------------------------------------------------------------------------
  function muniSearch(host) {
    host.innerHTML = `<input type="search" class="rg-input" placeholder="Buscar município (nome ou UF)" aria-label="Buscar município" autocomplete="off">
      <div class="rg-results" hidden></div>`;
    const inp = host.querySelector("input"), box = host.querySelector(".rg-results");
    const all = Object.entries(R.nomes);
    const norm = (s) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    inp.oninput = () => {
      const q = norm(inp.value.trim());
      if (!q) { box.hidden = true; return; }
      const hits = all.filter(([, [n, uf]]) => norm(`${n} ${uf}`).includes(q)).sort((a, b) => (norm(a[1][0]).startsWith(q) ? 0 : 1) - (norm(b[1][0]).startsWith(q) ? 0 : 1)).slice(0, 12);
      box.innerHTML = hits.map(([g, [n, uf]]) => `<div class="rg-opt" data-g="${g}">${esc(n)} <span class="muted">· ${uf}</span></div>`).join("") || `<div class="muted rg-opt">Nada encontrado</div>`;
      box.hidden = false;
    };
    inp.onkeydown = (e) => { if (e.key === "Enter") box.querySelector(".rg-opt[data-g]")?.click(); };
    box.onclick = (e) => { const o = e.target.closest(".rg-opt[data-g]"); if (o) openMuni(o.dataset.g); };
    return inp;
  }

  function renderMunicipio(body) {
    body.innerHTML = `<div class="rg-search"></div><div class="rg-muni"></div>`;
    const inp = muniSearch(body.querySelector(".rg-search"));
    const host = body.querySelector(".rg-muni");
    if (!st.geoid) {
      host.innerHTML = `<p class="rg-fine">Escolha um município para ver o quociente locacional de cada setor (2015 e 2025), a decomposição
        shift-share do emprego 2015–2025 e os índices de diversificação.</p>`;
      setTimeout(() => inp.focus(), 0);
      return;
    }
    host.innerHTML = `<div class="rg-status">Carregando o emprego por setor…</div>`;
    Promise.all([ensureMun(), app.loadCounties()]).then(([mun, cdoc]) => {
      if (!dock || st.tab !== "municipio") return;
      const g = st.geoid;
      const r = cdoc.rows.find((x) => String(x[0]) === g);
      const col = (k) => { const j = cdoc.columns.indexOf(k); return j >= 0 && r ? r[j] : null; };
      const [a25, a15] = mun.mun[g] || [mun.secs.map(() => 0), mun.secs.map(() => 0)];
      const sum = (v) => v.reduce((x, y) => x + y, 0);
      const e25 = sum(a25), e15 = sum(a15), t25 = sum(mun.nat2025), t15 = mun.nat2015 ? sum(mun.nat2015) : 0;
      const items = mun.secs.map((s, k) => ({
        s, a: a25[k], b: a15[k],
        ql25: e25 && mun.nat2025[k] ? (a25[k] / e25) / (mun.nat2025[k] / t25) : null,
        ql15: e15 && mun.nat2015?.[k] ? (a15[k] / e15) / (mun.nat2015[k] / t15) : null,
      })).filter((x) => x.a || x.b);
      items.sort((x, y) => (y.ql25 ?? 0) - (x.ql25 ?? 0));
      const ss = { var: col("ss_variacao"), nac: col("ss_nacional"), est: col("ss_estrutural"), dif: col("ss_diferencial") };
      const amc = ["5101837", "5107925", "5106240"].includes(g);
      const mx = Math.max(1, ...Object.values(ss).map((v) => Math.abs(v || 0)));
      const bar = (v) => `<span class="rg-bar ${v < 0 ? "neg" : "pos"}" style="width:${Math.min(50, (Math.abs(v) / mx) * 50).toFixed(1)}%"></span>`;
      const fora = new Set(R.parametros.fora_especializacao);
      host.innerHTML = `<h3 class="rg-h3">${esc(muniName(g))}</h3>
        <div class="rg-kpis">
          <div><b>${nf(e25)}</b><span>vínculos 2025 ${OFICIAL}</span></div>
          <div><b>${nf(e15)}</b><span>vínculos 2015 ${OFICIAL}</span></div>
          <div><b>${nf(col("hhi_emprego_2025"), 3)}</b><span>HHI ${CALC}</span></div>
          <div><b>${nf(col("entropia_emprego_2025"), 3)}</b><span>entropia relativa ${CALC}</span></div>
        </div>
        <p class="rg-fine"><b>Especialização 2025:</b> ${esc(col("especializacoes_top3_2025") || "nenhum setor com QL > 1 e ≥ " + R.parametros.min_emp + " vínculos")}.
          ${col("especializacao_principal_2015") ? `Em 2015 o setor principal era <b>${esc(col("especializacao_principal_2015"))}</b>.` : ""}</p>
        <h4 class="rg-h4">Shift-share do emprego formal 2015→2025 ${CALC}</h4>
        ${amc ? `<p class="rg-fine">Valores da área comparável Sorriso + Nova Ubiratã + Boa Esperança do Norte (MT), município instalado em 2025.</p>` : ""}
        <table class="rg-table rg-ss"><tbody>
          ${[["Variação observada", ss.var, "emprego 2025 − emprego 2015"], ["= Nacional", ss.nac, "quanto teria variado crescendo como o Brasil"],
             ["+ Estrutural", ss.est, "ganho/perda por ter em 2015 setores que cresceram mais/menos no país"],
             ["+ Diferencial", ss.dif, "quanto os setores locais foram melhor/pior que os mesmos setores no Brasil"]]
            .map(([l, v, t]) => `<tr title="${esc(t)}"><td>${esc(l)}<div class="muted rg-sub">${esc(t)}</div></td><td class="n">${sgn(v)}</td><td class="rg-barcell">${v == null ? "" : bar(v)}</td></tr>`).join("")}
        </tbody></table>
        <h4 class="rg-h4">Quociente locacional por setor ${CALC}</h4>
        <p class="rg-fine">QL = (emprego do setor no município ÷ emprego do município) ÷ (emprego do setor no Brasil ÷ emprego do Brasil).
          Linhas esmaecidas: menos de ${R.parametros.min_emp} vínculos (QL alto com poucos empregos diz pouco).</p>
        <div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>Seção</th><th>Vínc. 2025</th><th>QL 2025</th><th>Vínc. 2015</th><th>QL 2015</th></tr></thead>
        <tbody>${items.map((x) => `<tr class="${x.a < R.parametros.min_emp || fora.has(x.s) ? "dim" : ""} ${x.ql25 > 1 && x.a >= R.parametros.min_emp && !fora.has(x.s) ? "hi" : ""}"><td>${sw(x.s)}${x.s} · ${esc(R.secoes[x.s].curto)}</td>
          <td class="n">${nf(x.a)}</td><td class="n">${nf(x.ql25, 2)}</td><td class="n">${nf(x.b)}</td><td class="n">${nf(x.ql15, 2)}</td></tr>`).join("")}</tbody></table></div>`;
    }, (e) => { host.innerHTML = `<div class="rg-status err">${esc(e.message || e)}</div>`; });
  }

  // Shift-share -------------------------------------------------------------------------------------------------
  function renderShift(body) {
    const S = R.shiftshare;
    if (!S) { body.innerHTML = `<p class="rg-status">Sem shift-share neste build.</p>`; return; }
    const T = S.totais;
    const tbl = (obj, label) => `<div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>${label}</th><th title="Vínculos 2015">2015</th><th title="Vínculos 2025">2025</th>
        <th title="Efeito nacional">Nacional</th><th title="Efeito estrutural">Estrutural</th><th title="Efeito diferencial">Diferencial</th></tr></thead>
      <tbody>${Object.entries(obj).sort((a, b) => b[1].e1 - a[1].e1).map(([k, v]) => `<tr><td>${esc(k)}</td><td class="n">${nf(v.e0)}</td><td class="n">${nf(v.e1)}</td>
        <td class="n">${sgn(v.nac)}</td><td class="n ${v.est < 0 ? "neg" : "pos"}">${sgn(v.est)}</td><td class="n ${v.dif < 0 ? "neg" : "pos"}">${sgn(v.dif)}</td></tr>`).join("")}</tbody></table></div>`;
    const sec = Object.entries(S.r_setor).sort((a, b) => b[1] - a[1]);
    const lst = (arr, rel) => arr.map(([g, n, e0, x, y]) => `<li>${R.nomes[g] ? muniLink(g) : esc(n)} <span class="${(rel ? x : y) < 0 ? "neg" : "pos"}">${rel ? sgn(x * 100, 1) + "%" : sgn(y)}</span></li>`).join("");
    body.innerHTML = `<div class="rg-row">${lensBtn("ss_variacao_2015_2025", "Variação")} ${lensBtn("ss_estrutural_2015_2025", "Estrutural")} ${lensBtn("ss_diferencial_2015_2025", "Diferencial")}</div>
      <p class="rg-fine"><b>Shift-share</b> (Dunn 1960) ${CALC}: divide a variação do emprego formal de cada lugar entre 31/12/2015 e 31/12/2025 em três partes
        que somam exatamente a variação: <b>nacional</b> (crescer no ritmo do Brasil, r = ${pct(S.r)}), <b>estrutural</b> (ter mais emprego em
        setores que cresceram mais no país) e <b>diferencial</b> (os setores locais crescerem mais ou menos que os mesmos setores no Brasil).
        É uma conta contábil: descreve, não explica causas. Brasil: ${sgn(T.variacao)} = ${sgn(T.nacional)} + ${nf(T.estrutural)} + ${nf(T.diferencial)}
        (no país inteiro estrutural e diferencial somam zero).</p>
      <h4 class="rg-h4">Crescimento de cada setor no Brasil, 2015–2025 ${OFICIAL}</h4>
      <div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>Seção</th><th>2015</th><th>2025</th><th>rᵢ</th></tr></thead><tbody>
        ${sec.map(([s, r]) => `<tr><td>${sw(s)}${s} · ${esc(R.secoes[s].curto)}</td><td class="n">${nf(S.e_setor[s][0])}</td><td class="n">${nf(S.e_setor[s][1])}</td><td class="n ${r < S.r ? "neg" : "pos"}">${sgn(r * 100, 1)}%</td></tr>`).join("")}
      </tbody></table></div>
      <p class="rg-fine">Verde/vermelho: acima/abaixo do crescimento total (${pct(S.r)}); é isso que gera o efeito estrutural.</p>
      <h4 class="rg-h4">Por grande região</h4>${tbl(S.por_regiao, "Região")}
      <h4 class="rg-h4">Por UF</h4>${tbl(S.por_uf, "UF")}
      <h4 class="rg-h4">Maiores e menores efeitos diferenciais</h4>
      <p class="rg-fine">Em vínculos:</p>
      <div class="rg-two"><ol>${lst(S.top_dif)}</ol><ol>${lst(S.bottom_dif)}</ol></div>
      <p class="rg-fine">Em % do emprego de 2015 (só municípios com ao menos ${nf(S.min_rank)} vínculos em 2015):</p>
      <div class="rg-two"><ol>${lst(S.top_dif_rel, true)}</ol><ol>${lst(S.bottom_dif_rel, true)}</ol></div>`;
  }

  // Desigualdade ------------------------------------------------------------------------------------------------
  function renderDesig(body) {
    const D = R.desigualdade;
    if (!D) { body.innerHTML = `<p class="rg-status">Sem série do PIB neste build.</p>`; return; }
    const n = D.anos.length - 1;
    const ufs = Object.entries(D.ufs_ultimo_ano).sort((a, b) => b[1].parcela - a[1].parcela);
    body.innerHTML = `<p class="rg-fine">Desigualdade do <b>PIB per capita entre os municípios</b>, ${D.anos[0]}–${D.anos[n]} ${CALC}, sobre o PIB dos Municípios
        ${OFICIAL} (IBGE). Cada município pesa pela sua população. Mede onde a produção acontece, não a renda das famílias
        (que é medida por pesquisas domiciliares, como a PNAD).</p>
      <h4 class="rg-h4">Gini e Theil T</h4><div class="rg-chart" id="rg-c1"></div>
      <p class="rg-fine"><b>Gini</b>: 0 = todos os municípios com o mesmo PIB per capita; 1 = toda a produção num só. <b>Theil T</b>: 0 = igualdade;
        quanto maior, mais desigual (não tem teto fixo). O Gini "sem peso" trata cada município igual, do menor ao maior.</p>
      <h4 class="rg-h4">Theil T: entre UFs × dentro das UFs</h4><div class="rg-chart" id="rg-c2"></div>
      <p class="rg-fine">O Theil se divide exatamente em duas partes (Theil 1967): <b>entre</b> grupos (a desigualdade que sobraria se todo município
        tivesse o PIB per capita médio da sua UF) e <b>dentro</b> dos grupos (a desigualdade entre municípios de uma mesma UF).
        Em ${D.anos[n]}, ${pct(D.entre_uf[n] / D.theil_t[n], 0)} do Theil T é entre UFs e ${pct(D.entre_regiao[n] / D.theil_t[n], 0)} entre as cinco
        grandes regiões; em ${D.anos[0]} eram ${pct(D.entre_uf[0] / D.theil_t[0], 0)} e ${pct(D.entre_regiao[0] / D.theil_t[0], 0)}.</p>
      <details class="rg-details"><summary>Tabela anual</summary><div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>Ano</th><th>Municípios</th><th>Gini</th><th>Gini sem peso</th><th>Theil T</th><th>Entre UFs</th><th>Dentro UFs</th><th>Entre regiões</th><th>P90/P10</th></tr></thead>
        <tbody>${D.anos.map((a, i) => `<tr><td>${a}</td><td class="n">${nf(D.municipios[i])}</td><td class="n">${nf(D.gini[i], 3)}</td><td class="n">${nf(D.gini_simples[i], 3)}</td><td class="n">${nf(D.theil_t[i], 3)}</td><td class="n">${nf(D.entre_uf[i], 3)}</td><td class="n">${nf(D.dentro_uf[i], 3)}</td><td class="n">${nf(D.entre_regiao[i], 3)}</td><td class="n">${nf(D.p90_p10[i], 1)}</td></tr>`).join("")}</tbody></table></div></details>
      <h4 class="rg-h4">Desigualdade dentro de cada UF, ${D.ultimo_ano}</h4>
      <p class="rg-fine">Parcela no "dentro" = (PIB da UF ÷ PIB do Brasil) × Theil da UF; a soma das parcelas é o componente "dentro das UFs".</p>
      <div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>UF</th><th>Munic.</th><th>% do PIB</th><th>PIB pc ÷ Brasil</th><th>Gini</th><th>Theil T</th><th>Parcela</th></tr></thead>
        <tbody>${ufs.map(([u, v]) => `<tr><td>${esc(u)}</td><td class="n">${nf(v.n)}</td><td class="n">${pct(v.peso_pib)}</td><td class="n">${nf(v.pibpc_rel, 2)}</td><td class="n">${nf(v.gini, 3)}</td><td class="n">${nf(v.theil, 3)}</td><td class="n">${nf(v.parcela, 4)}</td></tr>`).join("")}</tbody></table></div>`;
    lineChart(body.querySelector("#rg-c1"), D.anos, [
      { name: "Gini", color: "#338ced", values: D.gini },
      { name: "Gini sem peso", color: "#9887ef", values: D.gini_simples },
      { name: "Theil T", color: "#e76624", values: D.theil_t },
    ], { digits: 3 });
    lineChart(body.querySelector("#rg-c2"), D.anos, [
      { name: "Dentro das UFs", color: "#338ced", values: D.dentro_uf },
      { name: "Entre UFs", color: "#e76624", values: D.entre_uf },
      { name: "Entre regiões", color: "#d28e05", values: D.entre_regiao },
    ], { digits: 3, zero: true });
  }

  // Método ------------------------------------------------------------------------------------------------------
  function renderMetodo(body) {
    const V = R.validacao || {};
    body.innerHTML = `<h4 class="rg-h4">Conferência da RAIS com os totais oficiais</h4>
      <div class="rg-tablewrap"><table class="rg-table"><thead><tr><th>Ano</th><th>Soma dos microdados</th><th>Divulgado pelo MTE</th><th>Diferença</th><th>Sem município</th></tr></thead>
      <tbody>${Object.values(V).map((v) => `<tr><td>${v.ano}</td><td class="n">${nf(v.microdados)}</td><td class="n"><a href="${esc(v.url_oficial)}" target="_blank" rel="noopener">${nf(v.oficial)}</a></td>
        <td class="n">${sgn(v.desvio * 100, 3)}%</td><td class="n">${nf(v.sem_municipio)}</td></tr>`).join("")}</tbody></table></div>
      ${Object.values(V).filter((v) => v.uf_desvio_max).map((v) => `<p class="rg-fine">${v.ano}: as 27 UFs conferidas com a tabela do MTE; maior diferença ${esc(v.uf_desvio_max[0])} (${sgn(v.uf_desvio_max[1] * 100, 3)}%).</p>`).join("")}
      ${Object.values(V).filter((v) => v.grupamentos).map((v) => `<p class="rg-fine">${v.ano}, grandes setores (microdados × MTE): ${Object.entries(v.grupamentos).map(([k, [a, b]]) => `${esc(k)} ${sgn((a / b - 1) * 100, 2)}%`).join("; ")}.</p>`).join("")}
      <h4 class="rg-h4">O que é cada coisa (em uma frase)</h4>
      <ul class="rg-list">
        <li><b>Quociente locacional</b> (Haddad 1989): peso do setor no emprego local ÷ peso dele no Brasil. QL &gt; 1 = o município concentra mais esse setor que o país.</li>
        <li><b>Shift-share</b> (Dunn 1960): divide a variação do emprego em nacional + estrutural + diferencial. As três somam a variação observada.</li>
        <li><b>HHI</b> (Hirschman-Herfindahl): soma dos quadrados das participações dos setores; alto = emprego concentrado.</li>
        <li><b>Entropia</b> (Shannon): −Σ s·ln(s) ÷ ln(21); perto de 1 = emprego bem repartido entre setores.</li>
        <li><b>Gini</b>: área entre a curva de Lorenz e a reta de igualdade; 0 a 1.</li>
        <li><b>Theil T</b> (Theil 1967): Σ (parcela do PIB) × ln(parcela do PIB ÷ parcela da população); divide-se em "entre" e "dentro" de grupos.</li>
      </ul>
      <p class="rg-fine">Limitações: a RAIS cobre só o emprego formal (fica de fora a informalidade, perto de 4 em cada 10 ocupados) e registra o vínculo no
        município do estabelecimento declarante; entre 2015 e 2025 a declaração migrou para o eSocial. O PIB per capita mede produção, não renda
        das pessoas. Tudo aqui é descritivo: nenhum número é previsão ou estimativa de modelo. Fórmulas com exemplos numéricos, fontes e
        referências: <a href="${DOC_URL}" target="_blank" rel="noopener">docs/metodologia/regional.md</a>.</p>`;
  }

  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register("regional", {
    get: () => (open ? st.tab + (st.tab === "municipio" && st.geoid ? `.${st.geoid}` : "") : null),
    set: (v) => {
      if (!v) { if (open) close(); return; }
      const [tab, g] = String(v).split(".");
      if (!TABS.some((t) => t.id === tab)) return;
      st.tab = tab;
      if (g) st.geoid = g;
      if (!open) start(tab);
      else render();
      if (g) ensure().then(() => highlight([g], true));
    },
  });
  app.regional = { open: start, close, muni: (g) => ensure().then(() => { if (!open) start("municipio"); openMuni(g); }) };
}
