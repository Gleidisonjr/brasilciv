// Painel "Comércio": comércio exterior por município (ComexStat/MDIC), 2025 e 2026 acumulado. Análise descritiva:
// valores oficiais (US$ FOB) e cálculos simples sobre eles (participações, contagem de destinos, HHI, variação).
// Abas: Município (cesta: parceiros e produtos), Brasil (rankings e conferência com a API oficial) e Rotas
// (URF → país; liga a camada de arcos no mapa, desligada por padrão).
// Dados: data/comex.json (só baixado quando o painel abre ou a camada é ligada) e counties.json (nomes, busca).
// URL: #comex=mun.<geoid> | brasil | rotas
import { makeRotasLayer } from "./rotas.js";
import { criarPainel, carregarDados, metodologia, esc, num, int, pct, usd, sinal, secao, tabela, cartao, nota, paragrafo, controles, segmentos, vazio, ligar, lentes,
  OFICIAL as OF, CALCULO as CA, composicao, barras, CORES, NEUTRA } from "../kit/index.js";

export { usd };
const ABAS = [{ id: "mun", nome: "Município", municipal: true }, { id: "brasil", nome: "Brasil", municipal: true }, { id: "rotas", nome: "Rotas" }];
const FAT = { "01": CORES[3], "02": CORES[0], "03": CORES[2], "?": NEUTRA };
const pc = (x, d = 1) => pct(Number.isFinite(x) ? x : null, d);
const varia = (x) => sinal(Number.isFinite(x) ? x * 100 : null, (v) => `${num(v, 1)}%`);
const hhiLabel = (h) => (h == null ? "" : h < 1500 ? "pouco concentrado" : h <= 2500 ? "concentração moderada" : "muito concentrado");

export function install(app) {
  const M = app.municipio;
  const st = { data: null, on: false, period: "2026", hl: null };
  let flow = "e";

  const layer = makeRotasLayer(app, st);
  app.registerStaticLayer(layer);
  const loadData = async () => {
    st.data ||= await carregarDados(app, "comex");
    app.requestDraw();
  };
  app.ui.addMapToggle({
    id: "comex-rotas", label: "Rotas de exportação", icon: "t-trade", default: false,
    title: "Arcos das principais URFs (portos, aeroportos, fronteiras) até os principais países de destino (ComexStat)",
    get: () => st.on,
    set: (v) => { st.on = !!v; if (v) loadData().catch((e) => app.ui.toast(e.message)); app.requestDraw(); if (p.aberto && p.aba === "rotas") p.redesenhar(); },
  });

  const p = criarPainel(app, {
    id: "comex", botao: "btn-comex", icone: "t-trade", rotulo: "Comércio exterior", grupo: "economia",
    dica: "Comércio exterior por município: parceiros, produtos, concentração e rotas (ComexStat 2025–2026)",
    titulo: "Comércio exterior", abas: ABAS, chave: "comex",
    lerLink: (aba) => (aba === "mun" && M.get() ? `mun.${M.get()}` : aba),
    abrirLink: (v) => { const [t, g] = v.split("."); if (g) M.set(g, { origem: "link", voar: true }); return ABAS.some((x) => x.id === t) ? t : "brasil"; },
    carregar: loadData,
    aoAbrir: () => { st.hl = null; }, aoFechar: () => { if (st.hl) { st.hl = null; app.requestDraw(); } },
    desenhar(el, aba) {
      ({ mun: renderMun, brasil: renderBrasil, rotas: renderRotas })[aba](el);
      ligar(app, el, { segmento: (q, v) => { if (q === "period") { st.period = v; app.requestDraw(); } else flow = v; p.redesenhar(); } });
    },
    fontes: (aba) => `<p>ComexStat (MDIC/SECEX). Valores em US$ FOB correntes, sem ajuste de inflação ou câmbio. ${esc(P("2026"))} é o último mês publicado.</p>
      ${aba === "rotas" ? "<p>Rotas pela base NCM do ComexStat (URF de embarque × via × país). A URF é onde a mercadoria foi desembaraçada para sair, não onde foi produzida. Petróleo das plataformas aparece em URFs do RJ (Campos, Niterói).</p>"
        : "<p>Por município do <b>domicílio fiscal da empresa</b>, nem sempre onde se produz (sedes e tradings concentram valores).</p>"}<p>${metodologia("comex")}.</p>`,
  });

  // --- peças ----------------------------------------------------------------------------------------------------------
  const D = () => st.data;
  const P = (k) => D().periodos[k];
  const pname = (c) => D().paises[c]?.[0] || `país ${c}`;
  const sname = (c) => D().produtos[c] || `SH ${c}`;
  const lista = (l, total, nome, { clique = false } = {}) => (l?.length ? barras(l.map(([c, v]) => ({ nome: nome(c), v, texto: `${usd(v)}${total ? ` <small>${pc(v / total)}</small>` : ""}`, chave: clique ? c : null, on: clique && c === M.get() })))
    : nota("Sem registros neste período."));
  // arr = {01, 02, 03, ?} em US$
  const fator = (arr, total) => composicao(["01", "02", "03", "?"].filter((k) => arr[k] > 0 && (k !== "?" || arr[k] / total > 0.005)).map((k) => ({ nome: D().fatores[k], v: arr[k], cor: FAT[k] })), { fmt: usd, total, rotulo: "Fator agregado" });
  const periodo = () => segmentos("period", [["2026", P("2026")], ["2025", "2025 (ano)"]], st.period, "Período");
  const fluxo = () => segmentos("flow", [["e", "Exportações"], ["i", "Importações"]], flow, "Fluxo");
  const dl = (l) => `<dl class="k-dl">${l.map(([t, v, x]) => `<div${x ? ` title="${esc(x)}"` : ""}><dt>${t}</dt><dd>${v}</dd></div>`).join("")}</dl>`;

  // --- abas -----------------------------------------------------------------------------------------------------------
  function renderMun(el) {
    const geo = M.get();
    if (!geo) { renderBrasil(el); el.insertAdjacentHTML("afterbegin", nota(`Escolha um município para ver a cesta dele: ${int(Object.keys(D().mun).length)} registraram exportação ou importação em 2025–2026. Abaixo, o Brasil.`)); return; }
    const m = D().mun[geo];
    if (!m) { el.innerHTML = `<h3 class="k-nome">${esc(M.nome(geo))}</h3>${vazio("Nenhuma operação registrada", "Nenhuma empresa com domicílio fiscal no município exportou ou importou em 2025 e 2026. O que se produz aqui pode sair por empresas de outra cidade.")}`; return; }
    const k = st.period, y = k.slice(2), idx = k === "2026" ? 2 : 0, e = m.e || [0, 0, 0], im = m.i || [0, 0, 0], x = m[`x${y}`], tot = flow === "e" ? e[idx] : im[idx];
    const cresc = (a) => (a[1] >= 1e5 ? a[2] / a[1] - 1 : null), sub = (a) => (k === "2026" ? `${varia(cresc(a))} vs ${esc(P("2025ytd"))} ${CA}` : "");
    let destinos = "";
    if (x && e[idx] > 0) {
      const [china, nd, maior, hhi, f1, f2, f3, f0] = x, top = m[`ep${y}`]?.[0];
      destinos = secao(`Destinos das exportações ${CA}`, `${dl([["Para a China", pc(china / e[idx])], ["Países de destino", int(nd)], [`Maior destino${top ? `: ${esc(pname(top[0]))}` : ""}`, pc(maior)],
        ["Concentração (HHI)", `${int(hhi)} <small>${hhiLabel(hhi)}</small>`, "Soma dos quadrados das participações (%) de cada país. 10.000 = um só destino."]])}
        <h4 class="k-h4">Fator agregado (MDIC)</h4>${fator({ "01": f1, "02": f2, "03": f3, "?": f0 }, e[idx])}`);
    }
    el.innerHTML = `<h3 class="k-nome">${esc(M.nome(geo))}</h3>${controles(periodo())}
      <div class="k-kpis">${cartao({ rotulo: "Exportações", valor: usd(e[idx]), sub: sub(e), tipo: "of" })}${cartao({ rotulo: "Importações", valor: usd(im[idx]), sub: sub(im), tipo: "of" })}
        ${cartao({ rotulo: "Saldo", valor: usd(e[idx] - im[idx]), sub: "exportações − importações", tipo: "ca" })}</div>
      ${destinos}${secao(`A cesta do município ${OF}`, `${controles(fluxo())}<h4 class="k-h4">${flow === "e" ? "Para onde vende" : "De onde compra"}</h4>${lista(m[`${flow}p${y}`], tot, pname)}
        <h4 class="k-h4">${flow === "e" ? "O que vende" : "O que compra"} (posições SH4)</h4>${lista(m[`${flow}s${y}`], tot, sname)}
        ${nota(`Até 8 itens; a porcentagem é a parcela do total do município (${esc(P(k))}).`)}`)}
      ${lentes(app, [["exportacoes_2026", "Exportações"], ["comex_china_pct", "Parcela para a China"], ["comex_hhi_destinos", "Concentração"]])}`;
  }

  function renderBrasil(el) {
    const b = D().brasil, k = st.period, f = b.fator[k], c = b.conc[k], tot = flow === "e" ? b.exp[k] : b.imp[k], fl = flow === "e" ? "exp" : "imp";
    const sub = (o) => (k === "2026" ? `${varia(o["2026"] / o["2025ytd"] - 1)} vs ${esc(P("2025ytd"))}` : "");
    el.innerHTML = `${controles(periodo())}
      <div class="k-kpis">${cartao({ rotulo: "Exportações", valor: usd(b.exp[k]), sub: sub(b.exp), tipo: "of" })}${cartao({ rotulo: "Importações", valor: usd(b.imp[k]), sub: sub(b.imp), tipo: "of" })}
        ${cartao({ rotulo: "Saldo", valor: usd(b.exp[k] - b.imp[k]), sub: "exportações − importações", tipo: "ca" })}</div>
      ${secao(`Destinos das exportações do Brasil ${CA}`, `${dl([["Para a China", pc(c.china / b.exp[k])], ["Países de destino", int(c.ndest)], ["Maior destino", pc(c.maior)], ["Concentração (HHI)", `${int(c.hhi)} <small>${hhiLabel(c.hhi)}</small>`]])}
        <h4 class="k-h4">Fator agregado</h4>${fator(f, b.exp[k])}`)}
      ${secao(`Rankings ${OF}`, `${controles(fluxo())}<h4 class="k-h4">Parceiros</h4>${lista(b[`${fl}_paises`][k].slice(0, 10), tot, pname)}<h4 class="k-h4">Produtos (SH4)</h4>${lista(b[`${fl}_produtos`][k].slice(0, 10), tot, sname)}
        <h4 class="k-h4">Municípios</h4>${lista(b[`${fl}_municipios`][k].slice(0, 10), tot, M.nome, { clique: true })}${nota("Toque num município para abrir a cesta dele.")}`)}
      ${secao("Conferência com o total oficial", `${nota("Soma dos arquivos por município × total da API do ComexStat (api-comexstat.mdic.gov.br).")}
        ${tabela(["Fluxo", "Período", { t: "Arquivos", n: 1 }, { t: "API oficial", n: 1 }, { t: "Diferença", n: 1 }], b.conferencia.map((r) => [r.fluxo === "exp" ? "Exportação" : "Importação", esc(P(r.periodo)), usd(r.soma_arquivos), usd(r.oficial_api), r.dif_pct == null ? "–" : `${num(r.dif_pct, 3)}%`]))}`)}`;
    el.querySelectorAll("[data-chave]").forEach((li) => (li.onclick = () => { M.set(li.dataset.chave, { origem: "ranking", voar: true }); p.ir("mun"); }));
  }

  function renderRotas(el) {
    const r = D().rotas, k = st.period, cov = r.cobertura[k];
    const rotas = r.ranking[k].slice(0, 15).map(([u, nome, pais, v]) => [`${r.urfs[u]?.nome || nome.replace(/^\d+ - /, "")} → ${pname(pais)}`, v]);
    const urfs = Object.entries(r.urfs).filter(([, U]) => U.total?.[k]).sort((a, b) => b[1].total[k] - a[1].total[k]);
    el.innerHTML = `<label class="k-chave"><input type="checkbox" ${st.on ? "checked" : ""}> Mostrar as rotas no mapa</label>${controles(periodo())}
      ${paragrafo(`Cada arco liga uma <b>URF</b> (unidade da Receita Federal onde a mercadoria deixou o país: porto, aeroporto ou ponte
      de fronteira) a um dos seus 3 maiores destinos, para as ${new Set(r.arcos[k].map((a) => a[0])).size} maiores URFs. As ${urfs.length} URFs da lista
      abaixo somam ${pc(cov.urfs_no_mapa, 0)} das exportações; os arcos do mapa, ${pc(cov.arcos, 0)}. O país fica na borda do mapa, só na <b>direção</b> geográfica aproximada.`)}
      ${secao(`Maiores rotas, da URF ao país ${OF}`, lista(rotas, cov.total, (a) => a))}
      ${secao("URFs no mapa", `${nota("Toque numa URF para ir até ela e destacar os seus arcos.")}${lista(urfs.map(([u, U]) => [u, U.total[k]]), cov.total, (u) => `${r.urfs[u].nome} (${r.urfs[u].via})`, { clique: true })}`)}`;
    el.querySelector(".k-chave input").onchange = (ev) => { st.on = ev.target.checked; app.requestDraw(); app.hash.update(); };
    el.querySelectorAll("[data-chave]").forEach((li) => {
      li.onmouseenter = li.onfocus = () => { st.hl = li.dataset.chave; app.requestDraw(); };
      li.onmouseleave = li.onblur = () => { st.hl = null; app.requestDraw(); };
      li.onclick = () => { const U = r.urfs[li.dataset.chave]; st.on = true; st.hl = li.dataset.chave; el.querySelector(".k-chave input").checked = true; app.flyTo(U.x, U.y, app.cam.scale); app.requestDraw(); };
    });
  }

  app.comex = { open: (t) => p.abrir(t ?? (M.get() ? "mun" : "brasil")), close: () => p.fechar(), state: st };
}
