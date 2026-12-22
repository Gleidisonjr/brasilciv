// Painel "Conjuntura": indicadores econômicos mensais oficiais (BCB/SGS, IBGE/SIDRA, MTE/Novo CAGED), sem projeções.
// Três abas: Resumo (cartões com o último valor, as variações e a data), Gráficos (linhas e barras mensais com seletor de
// período) e Mapa por UF (séries estaduais, com ranking em tabela). Dados: data/conjuntura.json (pipeline_br/conjuntura_br.py,
// contrato em docs/DATA_CONTRACTS.md). URL: #conjuntura=resumo | graficos.<periodo> | mapa.<indicador>
import { renderChart } from "./charts.js";
import { renderMapa, legenda } from "./mapa.js";
import { fmtVal, fmtDelta, fmtData, desdePeriodo } from "./fmt.js";
import { criarPainel, carregarDados, injetarCss, metodologia, esc, tabela, nota, controles, segmentos, escolha, secao, ligar, clicavel } from "../kit/index.js";

const PERIODOS = [["12m", "12 meses"], ["24m", "24 meses"], ["5a", "5 anos"], ["tudo", "Desde 2015"]];

export function install(app) {
  injetarCss(new URL("../../../css/conjuntura.css", import.meta.url).href);
  let doc = null, periodo = "5a", indId = null, idx = null, alvo = null;
  const byId = () => new Map(doc.series.map((s) => [s.id, s]));

  const p = criarPainel(app, {
    id: "conjuntura", botao: "btn-conjuntura", icone: "g-prosperity", rotulo: "Conjuntura", grupo: "economia", largura: 520,
    dica: "Conjuntura econômica mensal: juros, inflação, câmbio, atividade, crédito e emprego (dados oficiais)",
    titulo: "Conjuntura econômica", chave: "conjuntura",
    abas: [{ id: "resumo", nome: "Resumo" }, { id: "graficos", nome: "Gráficos" }, { id: "mapa", nome: "Mapa por UF" }],
    lerLink: (aba) => (aba === "graficos" ? `graficos.${periodo}` : aba === "mapa" ? `mapa.${indId || ""}` : "resumo"),
    abrirLink: (v) => {
      const [a, arg] = v.split(".");
      if (a === "graficos" && PERIODOS.some(([id]) => id === arg)) periodo = arg;
      if (a === "mapa" && arg) { indId = arg; idx = null; }
      return a;
    },
    carregar: async () => { doc = await carregarDados(app, "conjuntura"); },
    desenhar: (el, aba) => ({ resumo: renderResumo, graficos: renderGraficos, mapa: renderMapaAba })[aba](el),
    fontes: () => `<p>Banco Central (SGS), IBGE (SIDRA) e Ministério do Trabalho (Novo CAGED). Indicadores oficiais observados, sem expectativas nem projeções. Dados até ${esc(fmtData(doc.atualizado.slice(0, 7)))}.</p>
      <p>Variações, médias e somas de 12 meses são cálculos simples sobre esses dados. ${metodologia("conjuntura")}.</p>`,
  });

  // --- Resumo ----------------------------------------------------------------------------------------------------
  function renderResumo(body) {
    const S = byId();
    body.innerHTML = `${nota("Indicadores do Brasil, cada um com fonte e data. Toque num cartão para abrir o gráfico.")}<div class="cj-cards">${doc.cartoes.map((id) => {
      const s = S.get(id), u = s.ultimo, g = doc.graficos.find((gr) => gr.series.includes(id));
      return `<div class="k-kpi cj-card" data-graf="${g ? g.id : ""}"><span class="k-kpi-r">${esc(s.nome)}</span><b>${esc(fmtVal(u.valor, s.unidade, s.decimais))}</b>
        <small>${esc(s.rotulos ? s.rotulos.at(-1) : fmtData(u.data, s))}</small><dl>${u.destaques.map((d) => {
        const nivel = !["p.p.", "%", "vagas"].includes(d.unidade) || d.rotulo.startsWith("último");
        return `<div><dt>${esc(d.rotulo)}</dt><dd>${esc(nivel ? fmtVal(d.valor, d.unidade, 4) : fmtDelta(d.valor, d.unidade))}</dd></div>`;
      }).join("")}</dl><small>${esc(s.fonte)}, ${esc(s.codigo)}</small></div>`;
    }).join("")}</div>${nota("Variações em p.p. (pontos percentuais) para taxas; em % para níveis (dólar, índice, saldo de crédito em reais correntes).")}`;
    clicavel(body, ".cj-card", (c) => { alvo = c.dataset.graf; p.ir("graficos"); });
  }

  // --- Gráficos --------------------------------------------------------------------------------------------------
  function renderGraficos(body) {
    const S = byId();
    body.innerHTML = `${controles(segmentos("periodo", PERIODOS, periodo, "Período"))}${doc.graficos.map((g) => `<section class="k-sec" id="cj-g-${g.id}"><h3>${esc(g.titulo)}</h3><p class="k-nota">${esc(g.unidade)}</p><div class="cj-plot"></div>
        ${g.nota ? nota(esc(g.nota)) : ""}${nota(g.series.map((id) => { const s = S.get(id); return `${esc(s.nome)}: <a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.fonte)}, ${esc(s.codigo)}</a>, até ${esc(s.rotulos ? s.rotulos.at(-1) : fmtData(s.datas.at(-1), s))}${s.nota ? ` (${esc(s.nota)})` : ""}`; }).join("<br>"))}</section>`).join("")}`;
    ligar(app, body, { segmento: (_, v) => { periodo = v; p.redesenhar(); app.hash.update(); } });
    for (const g of doc.graficos) {
      const ss = g.series.map((id) => S.get(id));
      renderChart(body.querySelector(`#cj-g-${g.id} .cj-plot`), { grafico: g, series: ss, desde: desdePeriodo(ss.map((s) => s.datas.at(-1)).sort().pop(), periodo) });
    }
    if (alvo) { const a = alvo; alvo = null; requestAnimationFrame(() => body.querySelector(`#cj-g-${a}`)?.scrollIntoView({ block: "start" })); }
  }

  // --- Mapa por UF -----------------------------------------------------------------------------------------------
  function renderMapaAba(body) {
    const ind = doc.uf.find((u) => u.id === indId) || doc.uf[0];
    indId = ind.id;
    if (idx == null || idx >= ind.datas.length) idx = ind.datas.length - 1;
    body.innerHTML = `${controles(escolha("ind", "Indicador", doc.uf.map((u) => [u.id, u.nome]), ind.id), escolha("per", "Período", ind.datas.map((d, i) => [i, fmtData(d)]).reverse(), idx))}
      <div class="cj-mapwrap k-graf"><div class="k-dica" hidden></div></div><div class="cj-maplegend"></div>
      ${nota(`Fonte: <a href="${esc(ind.url)}" target="_blank" rel="noopener">${esc(ind.fonte)}</a>, ${esc(fmtData(ind.datas[idx]))}. ${ind.nota ? esc(ind.nota) : ""}`)}<div class="cj-rank"></div>`;
    ligar(app, body, { escolhe: (k, v) => { if (k === "ind") { indId = v; idx = null; } else idx = +v; p.redesenhar(); app.hash.update(); } });
    const wrap = body.querySelector(".cj-mapwrap"), tip = body.querySelector(".k-dica");
    const nomeUf = new Map(app.w.raw.states.map((s) => [s.abbr, s.name])), d = ind.unidade === "vagas" ? 0 : ind.decimais ?? 1;
    const rotulo = (uf) => `${nomeUf.get(uf) || uf}${ind.nomes?.[uf] && !ind.nomes[uf].startsWith("SGS") ? ` (${ind.nomes[uf]})` : ""}`;
    const { escala, ufVal } = renderMapa(wrap, app, ind, idx, (uf, x, y) => {
      tip.hidden = !uf;
      if (!uf) return;
      tip.innerHTML = ufVal.get(uf) == null ? `${esc(rotulo(uf))}: sem dado` : `<b>${esc(fmtVal(ufVal.get(uf), ind.unidade, d))}</b> ${esc(rotulo(uf))}`;
      tip.style.left = `${Math.max(0, Math.min(x + 12, wrap.clientWidth - tip.offsetWidth - 4))}px`;
      tip.style.top = `${y + 12}px`;
    });
    body.querySelector(".cj-maplegend").innerHTML = legenda(ind, escala);
    const uf0 = app.municipio.info()?.uf;
    body.querySelector(".cj-rank").innerHTML = secao("Do maior para o menor", tabela(["#", "UF", { t: esc(ind.unidade), n: 1 }], [...ufVal].filter(([, v]) => v != null).sort((a, b) => b[1] - a[1]).map(([uf, v], k) => [[k + 1, esc(rotulo(uf)), esc(fmtVal(v, ind.unidade, d))], { cls: uf === uf0 ? "on" : "" }])));
  }

  app.conjuntura = { open: (t) => p.abrir(t), close: () => p.fechar() };
}
