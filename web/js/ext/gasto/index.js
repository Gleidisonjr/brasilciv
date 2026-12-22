// Painel "Gasto e resultados": gasto das prefeituras em educação e saúde (SICONFI/DCA) ao lado de resultados
// (IDEB, mortalidade infantil, leitos). Só estatística descritiva: dispersão gasto × resultado dos municípios do
// mesmo porte, com as medianas do grupo marcadas (sem linha de tendência), e a ficha do município comparada com as
// medianas do grupo, da UF e do Brasil. Dados: data/gasto.json (pipeline_br/gasto_br.py). Metodologia:
// docs/metodologia/gasto.md.
import { criarPainel, carregarDados, metodologia, esc, int, ate, pct, brl, tabela, nota, controles, escolha, ligar, secao, detalhes, dispersao } from "../kit/index.js";

const PARES = { // eixo x (gasto) → resultados que fazem sentido ao lado
  educ_hab: ["ideb"], educ_aluno: ["ideb"], pct_educ: ["ideb"],
  saude_hab: ["mort_inf", "leitos_mil"], pct_saude: ["mort_inf", "leitos_mil"],
};
const LENTE = { educ_hab: "gasto_educ_hab", educ_aluno: "gasto_educ_aluno", pct_educ: "gasto_pct_educ", saude_hab: "gasto_saude_hab",
  pct_saude: "gasto_pct_saude", ideb: "ideb_2023", mort_inf: "mortalidade_infantil_2025", leitos_mil: "leitos_mil_hab" };
const QNOME = ["", "1º quartil (25% menores)", "2º quartil", "3º quartil", "4º quartil (25% maiores)"];

const fmt = (m, v) => (v == null ? "–" : m.format === "pct" ? pct(v) : m.format === "money" ? brl(v) : ate(v, 2));
const curto = (m, v) => (m.format === "pct" ? pct(v, 0) : m.format === "money" ? (v >= 1000 ? `R$ ${ate(v / 1000, 1)} mil` : brl(v)) : ate(v, 1));

export function install(app) {
  const M = app.municipio;
  let D = null, gx = "educ_hab", gy = "ideb", grp = null;

  const p = criarPainel(app, {
    id: "gasto", botao: "btn-gasto", icone: "i-public_admin", rotulo: "Gasto", grupo: "economia", municipal: true,
    dica: "Gasto público e resultados: educação e saúde nas prefeituras, comparadas com municípios do mesmo porte",
    titulo: "Gasto e resultados", chave: "gasto",
    abas: [{ id: "educacao", nome: "Educação" }, { id: "saude", nome: "Saúde" }],
    lerLink: () => M.get() || "1",
    abrirLink: (v) => { if (/^\d{7}$/.test(v)) M.set(v, { origem: "link", voar: true }); return null; },
    carregar: async () => {
      const d = await carregarDados(app, "gasto");
      d.ci = Object.fromEntries(d.columns.map((k, i) => [k, i]));
      d.met = Object.fromEntries(d.metricas.map((m) => [m.key, m]));
      d.byGeo = new Map(d.rows.map((r) => [r[d.ci.geoid], r]));
      d.grupoLabel = Object.fromEntries(d.grupos.map((g) => [g.id, g.label]));
      D = d;
    },
    aoMunicipio: () => { grp = null; },
    desenhar,
    fontes: () => `<p><b>Dado oficial:</b> despesa liquidada (SICONFI, DCA ${D.ano_dca}), receita corrente, matrículas (Censo Escolar ${D.totais.ano_matriculas}),
        IDEB, óbitos e nascidos (SIM/SINASC), leitos (CNES), população (IBGE).</p><p><b>Cálculo do projeto:</b> valores por habitante e por aluno,
        % da receita, medianas e quartis. ${metodologia("gasto")}.</p>`,
  });

  function desenhar(el, aba) {
    const c = D.ci, r = M.get() ? D.byGeo.get(M.get()) : null, g = grp || (r ? r[c.grupo] : "5a20");
    const gastos = D.metricas.filter((m) => m.tipo === "gasto" && (aba === "saude") === /saude/.test(m.key));
    if (!gastos.some((m) => m.key === gx)) gx = gastos[0].key;
    if (!PARES[gx].includes(gy)) gy = PARES[gx][0];
    el.innerHTML = `${ficha(r, g, aba)}${secao("Cada município do mesmo porte", `${controles(escolha("gx", "Gasto", gastos.map((m) => [m.key, m.label]), gx), escolha("gy", "Resultado", PARES[gx].map((k) => [k, D.met[k].label]), gy), escolha("grp", "Porte", D.grupos.map((x) => [x.id, x.label]), g))}<div class="g"></div>`)}`;
    grafico(el.querySelector(".g"), g);
    ligar(app, el, { escolhe: (k, v) => { if (k === "gx") gx = v; else if (k === "gy") gy = v; else grp = v; p.redesenhar(); } });
  }

  // --- dispersão gasto × resultado -------------------------------------------------------------------------------------
  function grafico(el, g) {
    const c = D.ci, mx = D.met[gx], my = D.met[gy], med = D.resumo.grupo[g];
    const pts = D.rows.filter((r) => r[c.grupo] === g && r[c[gx]] != null && r[c[gy]] != null).map((r) => ({ x: r[c[gx]], y: r[c[gy]], nome: `${r[c.name]} – ${r[c.uf]}`, chave: r[c.geoid] }));
    if (pts.length < 3) { el.innerHTML = nota("Poucos municípios com os dois dados neste grupo."); return; }
    dispersao(el, pts, { rotX: mx.label, rotY: my.label, fmtX: (v) => fmt(mx, v), fmtY: (v) => fmt(my, v), eixoX: (v) => curto(mx, v), eixoY: (v) => curto(my, v), logX: mx.format === "money",
      medX: med?.[gx]?.p50 ?? null, medY: med?.[gy]?.p50 ?? null, sel: M.get(), onPick: (q) => M.set(q.chave, { origem: "grafico", voar: true }),
      titulo: `${my.label} × ${mx.label}: ${D.grupoLabel[g]} (${int(pts.length)} municípios)` });
    el.insertAdjacentHTML("beforeend", nota(`Cada ponto é um município do grupo; toque num deles para escolhê-lo. As linhas tracejadas são as medianas do grupo: metade dos municípios fica de cada
        lado. Não há linha de tendência: o gráfico só mostra onde cada um está. ${my.higher_is === "bad" ? "Neste resultado, <b>menor é melhor</b>." : ""}
        ${gy === "mort_inf" ? "Em municípios pequenos poucos óbitos mudam muito a taxa." : ""} Eixos cortados nos percentis 1 e 99 (extremos na borda).`));
  }

  // --- ficha: município × medianas do grupo, da UF e do Brasil ----------------------------------------------------
  function ficha(r, g, aba) {
    const c = D.ci, uf = r?.[c.uf], G = r ? r[c.grupo] : g;
    const linha = (k) => {
      const m = D.met[k], qn = r?.[c[`q_${k}`]];
      const nome = `<button type="button" class="k-link" data-lente="${LENTE[k]}" title="Ver no mapa">${esc(m.label)}</button>${m.higher_is === "bad" ? " <small>(menor é melhor)</small>" : ""}`;
      const med = (o) => esc(fmt(m, o?.[k]?.p50));
      return r ? [nome, `<b>${esc(fmt(m, r[c[k]]))}</b>${qn ? `<small>${QNOME[qn]}</small>` : ""}`, med(D.resumo.grupo[G]), med(D.resumo.uf[uf]), med(D.resumo.brasil)] : [nome, med(D.resumo.grupo[G]), med(D.resumo.brasil)];
    };
    const linhas = (aba === "saude" ? ["saude_hab", "pct_saude", "mort_inf", "leitos_mil"] : ["educ_hab", "educ_aluno", "pct_educ", "ideb"]).map(linha);
    const col = r ? ["", { t: "Município", n: 1 }, { t: "Mediana do porte", n: 1 }, { t: `Mediana ${esc(uf)}`, n: 1 }, { t: "Mediana Brasil", n: 1 }] : ["", { t: `Mediana: ${esc(D.grupoLabel[G].toLowerCase())}`, n: 1 }, { t: "Mediana Brasil", n: 1 }];
    const ano = r?.[c.ano_dca];
    return `${r ? `<h3 class="k-nome">${esc(r[c.name])} <small>${esc(uf)}, ${int(r[c.pop])} hab., ${esc(D.grupoLabel[G].toLowerCase())}</small></h3>
      ${ano == null ? `<p class="k-aviso">A prefeitura não entregou a DCA de ${D.ano_dca} nem a do ano anterior: sem dados de gasto.</p>` : ano !== D.ano_dca ? `<p class="k-aviso">Gasto da DCA de ${ano}: a de ${D.ano_dca} não foi entregue.</p>` : ""}
      ${D.inconsistentes.includes(r[c.geoid]) ? `<p class="k-aviso">A declaração tem gasto acima da receita corrente: % da receita omitido.</p>` : ""}` : `<h3 class="k-nome">Brasil</h3>`}
      ${nota(`Quanto cada prefeitura gastou (DCA ${D.ano_dca}, SICONFI) e, ao lado, resultados já publicados. Compare só com municípios do <b>mesmo porte</b>. É uma descrição: não mede eficiência nem causa.`)}
      ${tabela(col, linhas)}
      ${detalhes("Como ler esta tabela", nota(`Quartil = posição dentro do grupo de porte (1º = entre os 25% menores valores; 4º = entre os 25% maiores). Toque no nome de um indicador para pintar o mapa.
        Os % da receita corrente <b>não</b> são os índices constitucionais (25% em educação, 15% em saúde), que usam outra base (impostos e transferências) e são apurados no SIOPE e no SIOPS.`))}`;
  }

  app.gasto = {
    open: (g) => { if (/^\d{7}$/.test(g || "")) M.set(g, { voar: true }); return p.abrir(/^\d/.test(g || "") ? null : g); },
    close: () => p.fechar(), pick: (g) => { M.set(g, { voar: true }); return p.abrir(); },
  };
}
