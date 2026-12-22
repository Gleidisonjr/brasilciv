// Painel "Conjuntura": indicadores econômicos mensais oficiais (BCB/SGS, IBGE/SIDRA, MTE/Novo CAGED), sem projeções.
// Três abas: Resumo (cartões com o último valor, as variações e a data), Gráficos (linhas e barras mensais com seletor de
// período) e Mapa por UF (séries estaduais, com ranking em tabela). Dados: data/conjuntura.json (pipeline_br/conjuntura_br.py,
// contrato em docs/DATA_CONTRACTS.md). URL: #conjuntura=resumo | graficos.<periodo> | mapa.<indicador>
import { esc } from "../../format.js";
import { renderChart } from "./charts.js";
import { renderMapa, legenda } from "./mapa.js";
import { fmtVal, fmtDelta, fmtData, desdePeriodo } from "./fmt.js";

const CSS_HREF = new URL("../../../css/conjuntura.css", import.meta.url).href;
const HASH_KEY = "conjuntura";
const METODO = "https://github.com/Gleidisonjr/brasilciv/blob/main/docs/metodologia/conjuntura.md";
const ABAS = [["resumo", "Resumo"], ["graficos", "Gráficos"], ["mapa", "Mapa por UF"]];
const PERIODOS = [["12m", "12 meses"], ["24m", "24 meses"], ["5a", "5 anos"], ["tudo", "Desde 2015"]];

function injectCss() {
  if (document.getElementById("conjuntura-css")) return;
  const l = document.createElement("link");
  l.id = "conjuntura-css";
  l.rel = "stylesheet";
  l.href = CSS_HREF;
  document.head.appendChild(l);
}

export function install(app) {
  injectCss();
  let open = false, dock = null, doc = null, aba = "resumo", periodo = "5a", indId = null, idx = null;
  const byId = () => new Map(doc.series.map((s) => [s.id, s]));

  const btn = app.ui.addTopButton({
    id: "btn-conjuntura", icon: "📈", label: "Conjuntura",
    title: "Conjuntura econômica mensal: juros, inflação, câmbio, atividade, crédito e emprego (dados oficiais)",
    onClick: () => (open ? close() : show()),
  });
  btn?.setAttribute("aria-expanded", "false");

  async function show(a = aba) {
    aba = a;
    if (app.ui.isDockOpen("left") && !open) app.pergunte?.close?.();
    open = true;
    btn?.setAttribute("aria-expanded", "true");
    dock = app.ui.dock("left", { width: 520, label: "Conjuntura econômica" });
    dock.classList.add("cj-dock");
    dock.innerHTML = `<p class="cj-status">Carregando os indicadores…</p>`;
    try {
      doc = doc || (await app.loadData("conjuntura"));
      if (!doc) throw new Error("data/conjuntura.json não carregou");
    } catch (e) {
      dock.innerHTML = `<p class="cj-status err">Não foi possível carregar a conjuntura (${esc(e.message || e)}).</p>`;
      return;
    }
    if (open) render();
  }

  function close() {
    open = false;
    btn?.setAttribute("aria-expanded", "false");
    dock?.classList.remove("cj-dock");
    app.ui.undock("left");
    dock = null;
    app.hash.update();
  }

  function render() {
    const at = fmtData(doc.atualizado.slice(0, 7));
    dock.innerHTML = `
      <div class="cj-top">
        <div class="cj-head"><h2 class="cj-title">Conjuntura econômica</h2>
          <button class="btn cj-x" type="button" aria-label="Fechar">✕</button></div>
        <p class="cj-lead">Indicadores oficiais observados, sem expectativas nem projeções. Cada número traz a fonte e a data;
          variações, médias e somas de 12 meses são cálculos simples sobre esses dados
          (<a href="${METODO}" target="_blank" rel="noopener">metodologia</a>). Dados até ${esc(at)}.</p>
        <div class="cj-tabs" role="tablist">${ABAS.map(([id, nm]) => `<button type="button" role="tab" class="btn" data-aba="${id}" aria-selected="${id === aba}">${nm}</button>`).join("")}</div>
      </div>
      <div class="cj-body"></div>`;
    dock.querySelector(".cj-x").onclick = close;
    dock.querySelectorAll("[data-aba]").forEach((b) => (b.onclick = () => { aba = b.dataset.aba; render(); app.hash.update(); }));
    const body = dock.querySelector(".cj-body");
    if (aba === "resumo") renderResumo(body);
    else if (aba === "graficos") renderGraficos(body);
    else renderMapaAba(body);
  }

  // --- Resumo ----------------------------------------------------------------------------------------------------
  function renderResumo(body) {
    const S = byId();
    const cards = doc.cartoes.map((id) => {
      const s = S.get(id), u = s.ultimo;
      const data = s.rotulos ? s.rotulos[s.rotulos.length - 1] : fmtData(u.data, s);
      const ds = u.destaques.map((d) => {
        const nivel = !["p.p.", "%", "vagas"].includes(d.unidade) || d.rotulo.startsWith("último");
        const v = nivel ? fmtVal(d.valor, d.unidade, 4) : fmtDelta(d.valor, d.unidade);
        return `<li><span>${esc(d.rotulo)}</span><b>${esc(v)}</b></li>`;
      }).join("");
      const g = doc.graficos.find((gr) => gr.series.includes(id));
      return `<article class="cj-card" tabindex="0" data-graf="${g ? g.id : ""}" title="Ver no gráfico">
        <h3>${esc(s.nome)}</h3>
        <div class="cj-big">${esc(fmtVal(u.valor, s.unidade, s.decimais))}</div>
        <div class="cj-date">${esc(data)}</div>
        <ul>${ds}</ul>
        <div class="cj-src">${esc(s.fonte)} · ${esc(s.codigo)}</div>
      </article>`;
    }).join("");
    body.innerHTML = `<div class="cj-cards">${cards}</div>
      <p class="cj-fine">Variações em p.p. (pontos percentuais) para taxas; em % para níveis (dólar, índice, saldo de crédito em
      reais correntes). Clique num cartão para abrir o gráfico.</p>`;
    body.querySelectorAll(".cj-card").forEach((c) => {
      const go = () => { aba = "graficos"; render(); app.hash.update(); dock.querySelector(`#cj-g-${c.dataset.graf}`)?.scrollIntoView({ block: "start" }); };
      c.onclick = go;
      c.onkeydown = (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); go(); } };
    });
  }

  // --- Gráficos --------------------------------------------------------------------------------------------------
  function renderGraficos(body) {
    const S = byId();
    body.innerHTML = `<div class="cj-filtros" role="group" aria-label="Período">${PERIODOS.map(([id, nm]) => `<button type="button" class="btn" data-p="${id}" aria-pressed="${id === periodo}">${nm}</button>`).join("")}</div>
      ${doc.graficos.map((g) => `<section class="cj-chart" id="cj-g-${g.id}"><h3>${esc(g.titulo)}</h3>
        <div class="cj-unit">${esc(g.unidade)}</div><div class="cj-plot"></div>
        ${g.nota ? `<p class="cj-fine">${esc(g.nota)}</p>` : ""}
        <p class="cj-fonte">${g.series.map((id) => { const s = S.get(id); return `${esc(s.nome)}: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.fonte)}, ${esc(s.codigo)}</a>, até ${esc(s.rotulos ? s.rotulos[s.rotulos.length - 1] : fmtData(s.datas[s.datas.length - 1], s))}${s.nota ? ` <span class="cj-n">(${esc(s.nota)})</span>` : ""}`; }).join("<br>")}</p>
      </section>`).join("")}`;
    body.querySelectorAll("[data-p]").forEach((b) => (b.onclick = () => { periodo = b.dataset.p; render(); app.hash.update(); }));
    for (const g of doc.graficos) {
      const ss = g.series.map((id) => S.get(id));
      const ult = ss.map((s) => s.datas[s.datas.length - 1]).sort().pop();
      renderChart(body.querySelector(`#cj-g-${g.id} .cj-plot`), { grafico: g, series: ss, desde: desdePeriodo(ult, periodo) });
    }
  }

  // --- Mapa por UF -----------------------------------------------------------------------------------------------
  function renderMapaAba(body) {
    const ind = doc.uf.find((u) => u.id === indId) || doc.uf[0];
    indId = ind.id;
    if (idx == null || idx >= ind.datas.length) idx = ind.datas.length - 1;
    const per = ind.datas.map((d, i) => `<option value="${i}" ${i === idx ? "selected" : ""}>${esc(fmtData(d))}</option>`).reverse().join("");
    body.innerHTML = `<div class="cj-filtros">
        <select class="cj-sel" aria-label="Indicador">${doc.uf.map((u) => `<option value="${u.id}" ${u.id === ind.id ? "selected" : ""}>${esc(u.nome)}</option>`).join("")}</select>
        <select class="cj-sel cj-per" aria-label="Período">${per}</select></div>
      <div class="cj-mapwrap"><div class="cj-maptip" hidden></div></div>
      <div class="cj-legend cj-maplegend"></div>
      <p class="cj-fonte">Fonte: <a href="${esc(ind.url)}" target="_blank" rel="noopener">${esc(ind.fonte)}</a>, ${esc(fmtData(ind.datas[idx]))}.
        ${ind.nota ? `<span class="cj-n">${esc(ind.nota)}</span>` : ""}</p>
      <div class="cj-tablewrap cj-rank"></div>`;
    const [selI, selP] = body.querySelectorAll("select");
    selI.onchange = () => { indId = selI.value; idx = null; render(); app.hash.update(); };
    selP.onchange = () => { idx = +selP.value; render(); };
    const wrap = body.querySelector(".cj-mapwrap"), tip = body.querySelector(".cj-maptip");
    const nomeUf = new Map(app.w.raw.states.map((s) => [s.abbr, s.name]));
    const d = ind.unidade === "vagas" ? 0 : ind.decimais ?? 1;
    const rotulo = (uf) => `${nomeUf.get(uf) || uf}${ind.nomes?.[uf] && !ind.nomes[uf].startsWith("SGS") ? ` (${ind.nomes[uf]})` : ""}`;
    const { escala, ufVal } = renderMapa(wrap, app, ind, idx, (uf, x, y) => {
      if (!uf) { tip.hidden = true; return; }
      tip.textContent = "";
      const b = document.createElement("b");
      b.textContent = fmtVal(ufVal.get(uf), ind.unidade, d);
      const sp = document.createElement("span");
      sp.textContent = ufVal.get(uf) == null ? `${rotulo(uf)}: sem dado` : rotulo(uf);
      tip.append(ufVal.get(uf) == null ? "" : b, sp);
      tip.hidden = false;
      tip.style.left = `${Math.min(x + 12, wrap.clientWidth - tip.offsetWidth - 4)}px`;
      tip.style.top = `${y + 12}px`;
    });
    body.querySelector(".cj-maplegend").innerHTML = legenda(ind, escala);
    const rows = [...ufVal].filter(([, v]) => v != null).sort((a, b) => b[1] - a[1]);
    body.querySelector(".cj-rank").innerHTML = `<table><thead><tr><th>#</th><th>UF</th><th class="num">${esc(ind.unidade)}</th></tr></thead><tbody>${rows.map(([uf, v], k) => `<tr><td>${k + 1}</td><td>${esc(rotulo(uf))}</td><td class="num">${esc(fmtVal(v, ind.unidade, d))}</td></tr>`).join("")}</tbody></table>`;
  }

  app.on("escape", () => {
    if (!open) return false;
    close();
    return true;
  });
  app.hash.register(HASH_KEY, {
    get: () => (!open ? null : aba === "graficos" ? `graficos.${periodo}` : aba === "mapa" ? `mapa.${indId || ""}` : "resumo"),
    set: (v) => {
      if (!v) { if (open) close(); return; }
      const [a, arg] = v.split(".");
      if (!ABAS.some(([id]) => id === a)) return;
      if (a === "graficos" && PERIODOS.some(([id]) => id === arg)) periodo = arg;
      if (a === "mapa" && arg) { indId = arg; idx = null; }
      if (open && doc) { aba = a; render(); } else show(a);
    },
  });
  app.conjuntura = { open: show, close };
}
