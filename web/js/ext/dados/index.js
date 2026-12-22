// Painel "Dados": comparar de 2 a 4 municípios, cruzar duas lentes (dispersão com correlação e mapa bivariado 3×3) e
// baixar tabelas em CSV. A ficha de um município é a página do município (ext/municipio).
// Tudo é lido de data/counties.json e data/lenses.json sem listas fixas: colunas e lentes novas aparecem sozinhas.
// URL: #dados=comparar.<geoid>,<geoid> | cruzar.<lenteX>,<lenteY>,<hex|muni> | baixar   (#dados=ficha.<geoid> leva à página)
import { criarPainel, injetarCss } from "../kit/index.js";
import { renderCompare } from "./compare.js";
import { renderCross, bivariateLens, BIV_PREFIX } from "./cross.js";
import { renderDownload } from "./download.js";

export function install(app) {
  injetarCss(new URL("../../../css/dados.css", import.meta.url).href);
  const M = app.municipio;
  let model = null, pedidos = null, meu = null;
  const ctx = { app, get model() { return model; }, compare: [], cross: { a: null, b: null, unit: "hex" } };

  const p = criarPainel(app, {
    id: "dados", botao: "btn-dados", icone: "layers", rotulo: "Dados", grupo: "ferramentas",
    dica: "Dados dos municípios: comparar cidades, cruzar lentes e baixar CSV", titulo: "Dados dos municípios", chave: "dados",
    abas: [{ id: "comparar", nome: "Comparar" }, { id: "cruzar", nome: "Cruzar lentes" }, { id: "baixar", nome: "Baixar" }],
    lerLink: (aba) => (aba === "comparar" ? `comparar.${ctx.compare.map((m) => m.geoid).join(",")}` : aba === "cruzar" ? `cruzar.${[ctx.cross.a, ctx.cross.b, ctx.cross.unit].filter(Boolean).join(",")}` : aba),
    abrirLink(v) {
      const [aba, resto = ""] = v.split("."), partes = resto.split(",").filter(Boolean);
      if (aba === "ficha") { if (partes[0]) M.abrirPagina(partes[0]); else M.abrirPagina(); return false; }
      if (aba === "comparar") { pedidos = partes; if (model) aplicaPedidos(); }
      if (aba === "cruzar") {
        if (partes[0]) ctx.cross.a = partes[0];
        if (partes[1]) ctx.cross.b = partes[1];
        if (partes[2] === "muni" || partes[2] === "hex") ctx.cross.unit = partes[2];
      }
      return aba;
    },
    // Os valores das lentes (pacote de dados) chegam sob demanda: cruzar e baixar usam todos, então espera por eles.
    carregar: async () => { [model] = await Promise.all([M.modelo(), app.ensureLenses?.()]); aplicaPedidos(); },
    aoAbrir: () => { if (!pedidos && !ctx.compare.length && M.get() && model) ctx.compare = [model.byGeoid.get(M.get())].filter(Boolean); },
    aoFechar: solta,
    captura: (aba) => aba === "comparar", // clicar no mapa acrescenta o município (por aoMunicipio)
    aoMunicipio(m) { if (m && p.aberto && p.aba === "comparar" && model) ctx.addCompare(m.geoid); },
    desenhar(el, aba) {
      ({ comparar: renderCompare, cruzar: renderCross, baixar: renderDownload })[aba](el, ctx);
      ctx.restoreHighlight();
    },
    fontes: () => `<p>${model.vintage}. A fonte de cada coluna está no dicionário, na aba Baixar, e no <a href="catalogo.html" target="_blank" rel="noopener">catálogo</a>.</p>`,
  });

  function aplicaPedidos() {
    const l = pedidos ?? (ctx.compare.length ? null : [M.get()]);
    pedidos = null;
    if (l) ctx.compare = l.map((g) => model.byGeoid.get(g)).filter(Boolean).slice(0, 4);
  }
  function solta() { if (meu && app.state.highlight === meu) app.setHighlight(null); meu = null; }
  /** Os municípios comparados ficam em destaque no mapa. */
  ctx.restoreHighlight = () => {
    const h = p.aba === "comparar" && ctx.compare.length > 1 ? { cells: new Set(ctx.compare.flatMap((m) => M.hexes(m.geoid))), color: "#ffe08a" } : null;
    if (!h) return solta();
    app.setHighlight((meu = h));
  };
  ctx.addCompare = (g) => {
    const m = model.byGeoid.get(String(g));
    if (!m || ctx.compare.includes(m) || ctx.compare.length >= 4) return;
    ctx.compare.push(m);
    ctx.rerender();
  };
  ctx.removeCompare = (k) => { ctx.compare.splice(k, 1); ctx.rerender(); };
  ctx.rerender = () => { p.redesenhar(); app.hash.update(); };
  ctx.abrirPagina = (g) => M.abrirPagina(g);
  // O mapa bivariado acompanha as lentes escolhidas enquanto estiver ligado.
  ctx.refreshBiv = () => {
    if (!app.state.lens?.id?.startsWith(BIV_PREFIX)) return;
    const a = app.lensById.get(ctx.cross.a), b = app.lensById.get(ctx.cross.b);
    if (a && b && a !== b) app.setLens(bivariateLens(app, a, b));
  };

  app.on("lens", () => { if (p.aberto && p.aba !== "comparar") p.redesenhar(); });

  app.dados = {
    open: (t) => (t === "ficha" ? M.abrirPagina() : p.abrir(t)), close: () => p.fechar(), ctx, get model() { return model; },
    /** Abre a comparação com o município (e os que já estavam nela). */
    comparar: async (g) => { if (!ctx.compare.length) pedidos = [String(g)]; await p.abrir("comparar"); ctx.addCompare(g); },
  };
}
