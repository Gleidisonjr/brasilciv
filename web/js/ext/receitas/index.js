// Painel "Receitas": de onde vem o dinheiro de cada prefeitura (DCA do SICONFI) e o que a reforma tributária
// (EC 132/2023, LC 214/2025) vai substituir: o ISS e a cota-parte do ICMS. Só descritivo: valores declarados pelas
// prefeituras e comparações com medianas; não estima ganho nem perda com a reforma.
// Dados: data/receitas.json (pipeline_br/receitas_br.py) e data/counties.json (nomes, busca). Doca à direita.
// URL: #receitas=<geoid> | #receitas=reforma | #receitas=sobre
import { renderMuni } from "./muni.js";
import { renderReforma, renderSobre } from "./reforma.js";
import { criarPainel, carregarDados, injetarCss, metodologia } from "../kit/index.js";

export function install(app) {
  injetarCss(new URL("../../../css/receitas.css", import.meta.url).href);
  const M = app.municipio;
  let data = null, model = null;
  const ctx = { app, get data() { return data; }, get model() { return model; }, get muni() { return M.get() ? model.byGeoid.get(M.get()) : null; }, setTab: (t) => p.ir(t) };
  const p = criarPainel(app, {
    id: "receitas", botao: "btn-receitas", icone: "d-commercial-hub", rotulo: "Receitas", grupo: "economia",
    dica: "Receitas das prefeituras: de onde vem o dinheiro e o que a reforma tributária substitui (ISS e ICMS)",
    titulo: "Receitas das prefeituras",
    abas: [{ id: "muni", nome: "De onde vem", municipal: true }, { id: "reforma", nome: "A reforma tributária", municipal: true }, { id: "sobre", nome: "Sobre os dados" }],
    chave: "receitas",
    lerLink: (aba) => (aba === "muni" ? M.get() || "municipio" : aba),
    abrirLink: (v) => { if (v === "reforma" || v === "sobre") return v; if (/^\d{7}$/.test(v)) M.set(v, { origem: "link", voar: true }); return "muni"; },
    carregar: async () => { [data, model] = await Promise.all([carregarDados(app, "receitas"), M.modelo()]); },
    desenhar: (el, aba) => ({ muni: renderMuni, reforma: renderReforma, sobre: renderSobre })[aba](el, ctx),
    fontes: () => `<p><b>Dado oficial:</b> valores em R$ declarados pelas prefeituras ao Tesouro (SICONFI, ${data.vintage}, Anexo I-C) e população estimada pelo IBGE.</p>
      <p><b>Cálculo do projeto:</b> valores por habitante, percentuais e medianas. ${metodologia("receitas")}.</p>`,
  });
  app.receitas = { open: (t) => p.abrir(t), close: () => p.fechar(), ctx };
}
