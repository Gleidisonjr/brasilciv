// Painel "Agro": agronegócio e crédito rural por município. Três abas:
//  - Município: ficha agro (valor da produção por origem, principais lavouras, crédito rural por finalidade e programa,
//    seguro rural, Garantia-Safra) com as medianas da UF e do Brasil ao lado;
//  - Ranking: os 25 maiores do Brasil ou de uma UF em cada métrica;
//  - Preços: médias mensais dos indicadores CEPEA/ESALQ 2015–2026 e o preço recebido pelo produtor na UF (Conab).
// Só estatística descritiva (somas, razões, médias mensais, medianas). Dados: data/agro.json
// (pipeline_br/agro_br.py). Metodologia: docs/metodologia/agro.md. URL: #agro=<geoid> | ranking | precos
import { criarPainel, carregarDados, metodologia, esc, int, ate, num, pctv, reais, sinal, secao, tabela, cartao, nota, controles, escolha, vazio, ligar, botaoLente,
  composicao, barras, noTempo, CORES, NEUTRA } from "../kit/index.js";

const ABAS = [{ id: "ficha", nome: "Produção e crédito", municipal: true }, { id: "ranking", nome: "Ranking", municipal: true }, { id: "precos", nome: "Preços", municipal: true }];
const PARTE_COR = { lavouras: CORES[0], animal: CORES[1], aquicultura: CORES[2], silvicultura: CORES[3], extracao: CORES[4] };
const FIN_COR = { custeio: CORES[0], investimento: CORES[1], comercializacao: CORES[2], industrializacao: CORES[3] };
const PROG = [["pronaf", "Pronaf (agricultura familiar)", CORES[0]], ["pronamp", "Pronamp (médio produtor)", CORES[1]], ["demais", "Demais (sem programa e outros)", NEUTRA]];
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

function fmt(f, v) {
  if (v == null) return "–";
  if (f === "money") return reais(v);
  if (f === "int") return int(v);
  if (f === "pct") return pctv(v);
  if (f === "rsha") return `R$ ${int(v)}/ha`;
  return num(v, 2);
}

export function install(app) {
  const M = app.municipio;
  let D = null, rk = "vpa", rkUf = "", serie = "soja";

  const p = criarPainel(app, {
    id: "agro", botao: "btn-agro", icone: "i-agriculture", rotulo: "Agro", grupo: "economia",
    dica: "Agronegócio e crédito rural: valor da produção, crédito rural (Pronaf, Pronamp), seguro rural e preços de commodities",
    titulo: "Agro e crédito rural", abas: ABAS, chave: "agro",
    lerLink: (aba) => (aba === "ficha" ? M.get() || "1" : aba),
    abrirLink: (v) => { if (/^\d{7}$/.test(v)) M.set(v, { origem: "link", voar: true }); return v === "ranking" || v === "precos" ? v : "ficha"; },
    carregar: async () => {
      const d = await carregarDados(app, "agro");
      d.ci = Object.fromEntries(d.columns.map((k, i) => [k, i]));
      d.byGeo = new Map(d.rows.map((r) => [r[d.ci.geoid], r]));
      d.ufs = [...new Set(d.rows.map((r) => r[d.ci.uf]))].sort();
      D = d;
    },
    desenhar: (el, aba) => ({ ficha: renderFicha, ranking: renderRanking, precos: renderPrecos })[aba](el),
    fontes: () => `<p><b>Dado oficial:</b> crédito rural (SICOR/BCB), valor da produção e área (IBGE: PAM, PPM, PEVS), preços (CEPEA/ESALQ, Conab),
        seguro rural (PSR/MAPA), Garantia-Safra (Portal da Transparência).</p><p><b>Cálculo do projeto:</b> somas, razões (R$/ha, %), médias mensais,
        medianas e rankings. ${metodologia("agro", "Metodologia e conferência dos totais")}.</p><p>Edição: ${esc(D.vintage)}.</p>`,
  });
  const val = (r, k) => (k === "area_agro" ? (r[D.ci.area_lavoura] || 0) + (r[D.ci.pasto_ha] || 0) : r[D.ci[k]]);
  const comp = (partes, total, rotulo) => composicao(partes.map((x) => ({ nome: x.l, v: x.v, cor: x.cor, sub: x.n != null ? `${int(x.n)} contrato${x.n === 1 ? "" : "s"}` : "" })), { fmt: reais, total, rotulo });
  const lista = (pares) => barras(pares.map(([nome, v]) => ({ nome, v, texto: reais(v) })));
  const mapa = (id) => botaoLente(app, id, "Ver no mapa");

  // --- ficha ---------------------------------------------------------------------------------------------------
  function renderFicha(el) {
    const r = M.get() ? D.byGeo.get(M.get()) : null;
    el.innerHTML = r ? municipio(r) : (M.get() ? vazio("Sem produção rural nem crédito registrados", `O IBGE e o Banco Central não registram produção agropecuária nem crédito rural em ${esc(M.nome(M.get()))}. Abaixo, o Brasil.`) : "") + resumoBrasil();
    ligar(app, el);
  }

  function municipio(r) {
    const c = D.ci, uf = r[c.uf], A = D.ano_producao, AC = D.ano_credito;
    const med = (k, f) => `Mediana ${esc(uf)} ${esc(fmt(f, D.resumo.uf[uf]?.[k]?.p50))}, Brasil ${esc(fmt(f, D.resumo.brasil[k]?.p50))}`;
    const vpa = r[c.vpa], ani = Object.entries(r[c.animal_detalhe] || {}).sort((a, b) => b[1] - a[1]);
    let h = `<h3 class="k-nome">${esc(r[c.name])} <small>${esc(uf)}, ${int(r[c.pop])} hab.</small></h3>`;
    h += secao(`Valor da produção agropecuária ${A}`, vpa ? `<div class="k-grande">${esc(reais(vpa))}</div>${comp(D.partes_vpa.map((x) => ({ l: x.label, v: r[c[x.id]] || 0, cor: PARTE_COR[x.id] })), vpa, "Valor da produção por origem")}
      ${(r[c.top_produtos] || []).length ? `<h4 class="k-h4">Principais lavouras (valor ${A})</h4>${lista(r[c.top_produtos])}` : ""}
      ${ani.length ? `<h4 class="k-h4">Produtos de origem animal</h4>${lista(ani.slice(0, 4))}` : ""}
      <div class="k-kpis">${cartao({ rotulo: "Área de lavouras", valor: `${int(r[c.area_lavoura])} ha`, tipo: "of" })}${cartao({ rotulo: "Pastagem (MapBiomas 2024)", valor: `${int(r[c.pasto_ha])} ha`, tipo: "of" })}
        ${r[c.vpa_pib_2023] != null ? cartao({ rotulo: "Valor da produção / PIB (2023)", valor: esc(fmt("pct", r[c.vpa_pib_2023])), sub: med("vpa_pib_2023", "pct"), tipo: "ca" }) : ""}</div>
      ${nota("Não inclui o valor dos animais abatidos (o IBGE não publica por município). Valor bruto: inclui insumos, por isso não é comparável ao PIB agropecuário.")}
      <div class="k-chips">${mapa(`vpa_km2_${A}`)}</div>` : nota("Sem produção registrada no IBGE."));
    if (AC) {
      const tot = r[c.credito], m = D.credito.anos["2026"]?.meses || [];
      h += secao(`Crédito rural contratado em ${AC}`, tot ? `<div class="k-grande">${esc(reais(tot))} <small>${int(r[c.contratos])} contratos, média de ${esc(reais(tot / r[c.contratos]))} por contrato</small></div>
        <h4 class="k-h4">Por finalidade</h4>${comp(D.credito.finalidades.map((x) => ({ l: x.label, v: r[c[x.id]] || 0, n: r[c[`${x.id}_n`]], cor: FIN_COR[x.id] })), tot, "Crédito por finalidade")}
        <h4 class="k-h4">Por programa</h4>${comp(PROG.map(([k, l, cor]) => ({ l, v: r[c[k]] || 0, n: r[c[`${k}_n`]], cor })), tot, "Crédito por programa")}
        <div class="k-kpis">${cartao({ rotulo: "Atividade agrícola", valor: esc(reais(r[c.agricola])), tipo: "of" })}${cartao({ rotulo: "Atividade pecuária", valor: esc(reais(r[c.pecuaria])), tipo: "of" })}
          ${cartao({ rotulo: "Crédito por hectare (lavoura + pastagem)", valor: esc(fmt("rsha", r[c.credito_ha])), sub: med("credito_ha", "rsha"), tipo: "ca" })}
          ${cartao({ rotulo: "Participação do Pronaf", valor: esc(fmt("pct", r[c.pronaf_pct])), sub: med("pronaf_pct", "pct"), tipo: "ca" })}
          ${r[c.credito_2026] != null ? cartao({ rotulo: `2026 (jan–${String(m.at(-1) || "").padStart(2, "0")}, ano incompleto)`, valor: esc(reais(r[c.credito_2026])), sub: `${int(r[c.contratos_2026])} contratos`, tipo: "of" }) : ""}</div>
        ${nota("O crédito é registrado no município do empreendimento financiado. Valores nominais.")}<div class="k-chips">${mapa(`credito_rural_ha_${AC}`)}${botaoLente(app, `pronaf_pct_${AC}`, "Pronaf no mapa")}</div>`
        : nota(`Nenhum contrato de crédito rural registrado no município em ${AC}.`));
    }
    h += secao("Seguro rural (PSR) e Garantia-Safra, 2025", (r[c.psr_apolices] ? `<div class="k-kpis">${cartao({ rotulo: "Apólices com subvenção", valor: int(r[c.psr_apolices]), tipo: "of" })}
        ${cartao({ rotulo: "Área segurada", valor: `${int(r[c.psr_area])} ha`, sub: `${esc(fmt("pct", r[c.psr_area_pct]))} da área de lavouras. ${med("psr_area_pct", "pct")}`, tipo: "of" })}
        ${cartao({ rotulo: "Prêmio do seguro", valor: esc(reais(r[c.psr_premio])), sub: `dos quais ${esc(reais(r[c.psr_subvencao]))} pagos pela subvenção federal`, tipo: "of" })}
        ${cartao({ rotulo: "Importância segurada", valor: esc(reais(r[c.psr_lim_garantia])), tipo: "of" })}</div><div class="k-chips">${mapa("psr_area_pct_2025")}</div>` : nota("Nenhuma apólice do PSR em 2025."))
      + (r[c.gs_valor] ? nota(`Garantia-Safra: <b>${esc(reais(r[c.gs_valor]))}</b> pagos em 2025 (${int(r[c.gs_pagamentos])} pagamentos a agricultores familiares do Semiárido).`) : ""));
    return h;
  }

  function resumoBrasil() {
    const AC = D.ano_credito, cb = D.credito.anos[String(AC)], tot = D.partes_vpa.reduce((s, x) => s + x.total, 0), ps = D.psr["2025"], gs = D.garantia_safra["2025"];
    return `<h3 class="k-nome">Brasil</h3>${secao(`Valor da produção agropecuária ${D.ano_producao}`, `<div class="k-grande">${esc(reais(tot))}</div>${comp(D.partes_vpa.map((x) => ({ l: x.label, v: x.total, cor: PARTE_COR[x.id] })), tot, "Valor da produção por origem")}
      <h4 class="k-h4">Maiores lavouras</h4>${lista(D.produtos_brasil.slice(0, 8))}`)}
      ${cb ? secao(`Crédito rural ${AC}`, `<div class="k-grande">${esc(reais(cb.valor))} <small>${int(cb.contratos)} contratos</small></div>
        <h4 class="k-h4">Por finalidade</h4>${comp(D.credito.finalidades.map((x) => ({ l: x.label, v: cb[x.id], cor: FIN_COR[x.id] })), cb.valor, "Crédito por finalidade")}
        <h4 class="k-h4">Por programa</h4>${comp(PROG.map(([k, l, cor]) => ({ l, v: cb[k], cor })), cb.valor, "Crédito por programa")}`) : ""}
      ${ps || gs ? secao("Seguro rural e Garantia-Safra, 2025", `<div class="k-kpis">${ps ? cartao({ rotulo: "Seguro rural (PSR): subvenção", valor: esc(reais(ps.subvencao)), sub: `${int(ps.apolices)} apólices, ${int(ps.area_ha)} ha`, tipo: "of" }) : ""}
        ${gs ? cartao({ rotulo: "Garantia-Safra", valor: esc(reais(gs.valor)), sub: `${int(gs.pagamentos)} pagamentos em ${int(gs.municipios)} municípios`, tipo: "of" }) : ""}</div>`) : ""}`;
  }

  // --- ranking -------------------------------------------------------------------------------------------------
  function renderRanking(el) {
    const m = RANK.find((x) => x.k === rk) || RANK[0], c = D.ci, eu = M.get();
    let rows = D.rows.filter((r) => r[c[m.k]] != null && r[c[m.k]] > 0 && (!rkUf || r[c.uf] === rkUf));
    if (m.min) rows = rows.filter((r) => (val(r, m.min[0]) || 0) >= m.min[1]);
    rows.sort((a, b) => b[c[m.k]] - a[c[m.k]]);
    const n = rows.length, top = rows.slice(0, 25), max = top[0]?.[c[m.k]] || 1, sum = rows.reduce((s, r) => s + r[c[m.k]], 0);
    const somavel = m.f === "money" || m.f === "int", mediana = n ? rows[n - 1 - Math.floor((n - 1) / 2)][c[m.k]] : null;
    const k = rows.findIndex((r) => r[c.geoid] === eu);
    const item = (r) => ({ nome: r[c.name], sub: r[c.uf], v: r[c[m.k]], texto: esc(fmt(m.f, r[c[m.k]])), chave: r[c.geoid], on: r[c.geoid] === eu });
    el.innerHTML = `${controles(escolha("rk", "Métrica", RANK.map((x) => [x.k, x.l]), m.k), escolha("uf", "Onde", [["", "Brasil"], ...D.ufs.map((u) => [u, u])], rkUf))}
      ${nota(`${int(n)} municípios com valor${somavel ? `, soma ${esc(fmt(m.f, sum))}` : ""}, mediana ${esc(fmt(m.f, mediana))}${somavel && top.length ? `; os 25 primeiros somam ${pctv(top.reduce((s2, r) => s2 + r[c[m.k]], 0) / sum * 100)}` : ""}.`)}
      ${m.nota ? nota(esc(m.nota)) : ""}${k >= 0 ? nota(`<b>${esc(rows[k][c.name])}</b> é o ${int(k + 1)}º desta lista, com <b>${esc(fmt(m.f, rows[k][c[m.k]]))}</b>.`) : ""}
      ${barras(top.map(item), { max })}`;
    ligar(app, el, { escolhe: (q, v) => { if (q === "rk") rk = v; else rkUf = v; p.redesenhar(); } });
    el.querySelectorAll("[data-chave]").forEach((b) => (b.onclick = () => { M.set(b.dataset.chave, { origem: "ranking", voar: true }); p.ir("ficha"); }));
  }

  // --- preços --------------------------------------------------------------------------------------------------
  const anoDe = (x) => (x.endsWith("-01") ? x.slice(0, 4) : null);
  const mes = (s) => s.split("-").reverse().join("/");
  function renderPrecos(el) {
    const S = D.precos.find((q) => q.id === serie) || D.precos[0];
    if (!S) { el.innerHTML = vazio("Sem séries de preços"); return; }
    serie = S.id;
    const v = S.valores, mm = S.meses, n = v.length, ult = v[n - 1], ant = n > 12 ? v[n - 13] : null;
    let imin = 0, imax = 0;
    v.forEach((x, i) => { if (x < v[imin]) imin = i; if (x > v[imax]) imax = i; });
    const uf = M.info()?.uf || null, cu = D.precos_uf[{ cafe_arabica: "cafe", cafe_robusta: "cafe" }[S.id] || S.id];
    el.innerHTML = `${controles(escolha("serie", "Produto", D.precos.map((q) => [q.id, q.nome]), S.id))}
      ${nota(`${esc(S.indicador)}. ${esc(S.unidade)}, média mensal em R$ correntes.`)}<div class="g1"></div>
      ${tabela(["", { t: "Preço", n: 1 }], [
        [`Último dia (${esc(mes(S.ultimo.data))})`, num(S.ultimo.valor, 2)],
        [`Média de ${esc(mes(mm[n - 1]))}${S.obs[n - 1] < 15 ? " (mês em curso)" : ""}`, num(ult, 2)],
        ...(ant ? [[`Mesmo mês de ${mm[n - 13].slice(0, 4)}`, `${num(ant, 2)} <small>(${sinal((ult / ant - 1) * 100, (x) => pctv(x))})</small>`]] : []),
        [`Menor média mensal desde ${mm[0].slice(0, 4)}`, `${num(v[imin], 2)} <small>(${esc(mes(mm[imin]))})</small>`],
        [`Maior média mensal desde ${mm[0].slice(0, 4)}`, `${num(v[imax], 2)} <small>(${esc(mes(mm[imax]))})</small>`]])}
      ${nota("Preços nominais (sem descontar a inflação): parte da alta de longo prazo é só inflação. Média mensal = média simples dos dias com cotação.")}
      ${cu ? secao(`Preço recebido pelo produtor por UF (Conab)`, `<div class="g2"></div>${nota(`${uf && !cu.uf[uf] ? `A Conab não publica este produto para ${esc(uf)}. ` : ""}Conab: R$/kg convertido para ${esc(cu.unidade)};
        média simples das classificações do produto no mês. Não é o mesmo indicador do CEPEA (praça e prazo diferentes). UFs com dados: ${esc(Object.keys(cu.uf).sort().join(", "))}.`)}`) : ""}`;
    const fy = (y) => num(y, 2), ey = (y) => ate(y, y < 10 ? 2 : 0);
    noTempo(el.querySelector(".g1"), mm, [{ nome: S.nome, v }], { titulo: `${S.nome}, ${S.unidade}`, fmt: fy, eixo: ey, rotX: anoDe, dicaX: mes });
    if (cu) {
      const ufs = Object.keys(cu.uf).sort(), show = uf && cu.uf[uf] ? [uf] : [];
      const lst = [...show, ...ufs.filter((u) => !show.includes(u)).sort((a, b) => cu.uf[b].length - cu.uf[a].length).slice(0, 3 - show.length)];
      const xs = [...new Set(lst.flatMap((u) => cu.uf[u].map((q) => q[0])))].sort();
      noTempo(el.querySelector(".g2"), xs, lst.map((u) => { const mp = new Map(cu.uf[u]); return { nome: u, v: xs.map((x) => mp.get(x) ?? null) }; }), { titulo: cu.unidade, fmt: fy, eixo: ey, rotX: (x, i) => (xs.length > 30 ? anoDe(x) : i % 3 === 0 ? `${x.slice(5)}/${x.slice(2, 4)}` : null), dicaX: mes });
    }
    ligar(app, el, { escolhe: (_, v2) => { serie = v2; p.redesenhar(); } });
  }

  app.agro = {
    open: (arg) => { if (/^\d{7}$/.test(arg || "")) { M.set(arg, { voar: true }); arg = "ficha"; } return p.abrir(arg); },
    close: () => p.fechar(), pick: (g) => { M.set(g, { voar: true }); return p.abrir("ficha"); },
  };
}
