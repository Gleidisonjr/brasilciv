// Painel "Moradia": dados publicados sobre habitação, só estatística descritiva.
// - Déficit habitacional (Fundação João Pinheiro, 2022–2024) por região, UF e região metropolitana, com componentes;
// - Preços anunciados de venda e aluguel (Índice FipeZAP, R$/m²) por cidade e o IVG-R do Banco Central;
// - Condição de ocupação dos domicílios (Censo 2022) por UF;
// - Minha Casa, Minha Vida: unidades subsidiadas (OGU) e financiadas (FGTS) por ano, faixa, modalidade e UF.
// Dados: data/moradia.json (pipeline_br/moradia_br.py). Metodologia: docs/metodologia/moradia.md.
import { criarPainel, carregarDados, metodologia, esc, int, pct, brl, ate, num, sinal, secao, tabela, cartoes, nota, paragrafo, controles, escolha, detalhes, vazio, ligar, lentes,
  OFICIAL, CALCULO as CALC, composicao, noTempo, CORES } from "../kit/index.js";

const COMP = [["precaria", "Habitação precária"], ["coabitacao", "Coabitação"], ["onus", "Ônus excessivo com aluguel"]]; // componentes do déficit
const OCUP = [["proprio_quitado", "Próprio quitado"], ["proprio_pagando", "Próprio pagando"], ["alugado", "Alugado"], ["cedido", "Cedido"], ["outra", "Outra"]];
const BR_FZ = "Brasil (Índice FipeZAP, 50 cidades)";
const varia = (v) => (v == null ? "" : sinal(v * 100, (x) => `${num(x, 1)}%`));

/** Mês "AAAA-MM" + k meses → "MM/AAAA". */
function mes(inicio, k) {
  const [y, m] = inicio.split("-").map(Number), t = y * 12 + (m - 1) + k;
  return `${String((t % 12) + 1).padStart(2, "0")}/${Math.floor(t / 12)}`;
}

export function install(app) {
  const M = app.municipio;
  let data = null, model = null;
  const st = { ano: null, nivel: "uf", sort: "relativo", cidade: BR_FZ, usort: "alugado", msort: "por_mil_dom" };

  const p = criarPainel(app, {
    id: "moradia", botao: "btn-moradia", icone: "l-homeownership", rotulo: "Moradia", grupo: "social", municipal: true,
    dica: "Moradia: déficit habitacional (FJP), preços de imóveis (FipeZAP, IVG-R), casa própria × aluguel (Censo 2022) e Minha Casa, Minha Vida",
    titulo: "Moradia", chave: "moradia",
    abas: [["deficit", "Déficit"], ["precos", "Preços"], ["censo", "Casa própria"], ["mcmv", "Minha Casa, Minha Vida"], ["sobre", "Sobre"]].map(([id, nome]) => ({ id, nome })),
    carregar: async () => { [data, model] = await Promise.all([carregarDados(app, "moradia"), M.modelo()]); st.ano ||= Object.keys(data.fjp || {}).sort().at(-1); cidadeAtual(); },
    aoMunicipio: () => cidadeAtual(),
    desenhar(el, aba) {
      el.innerHTML = { deficit, precos, censo, mcmv, sobre }[aba]();
      ligar(app, el, { escolhe: (k, v) => { st[k] = v; p.redesenhar(); }, ordena: (k) => { st[{ deficit: "sort", censo: "usort", mcmv: "msort" }[p.aba]] = k; p.redesenhar(); } });
      if (aba === "precos") graficosPreco(el);
      if (aba === "mcmv") graficoAnos(el);
    },
    fontes: () => `<p>Déficit: Fundação João Pinheiro. Domicílios: IBGE, Censo 2022 (SIDRA 4712 e 9928). Preços: Fipe/ZAP e Banco Central (SGS 21340). Minha Casa, Minha Vida: Ministério das Cidades/SNH.</p><p>${metodologia("moradia", "Metodologia, fórmulas e limitações")}.</p>`,
  });
  /** O FipeZAP cobre poucas cidades: se o município atual é uma delas, a aba Preços abre nele. */
  function cidadeAtual() {
    const i = M.info();
    if (!data?.fipezap) return;
    st.cidade = (i && Object.entries(data.fipezap.series).find(([n, s]) => s.uf === i.uf && n.replace(/\s*\(.*$/, "") === i.nome)?.[0]) || BR_FZ;
  }
  const meu = () => (M.get() ? model.byGeoid.get(M.get()) : null);
  const v = (m, k) => model.value(m, k);
  const noMunicipio = (m, l) => `<h3 class="k-nome">${esc(m.name)} <small>${esc(m.uf)}</small></h3>${cartoes(l)}<h3 class="k-h3">Os estados e o país</h3>`;
  const comp = (r, fina) => composicao(COMP.map(([k, nome]) => ({ nome, v: r[k] || 0 })), { fmt: int, rotulo: "Componentes do déficit", fina, legenda: !fina });

  function deficit() {
    const f = data.fjp?.[st.ano];
    if (!f) return vazio("Sem dados da FJP");
    const m = meu();
    const br = f.linhas.find((r) => r.tipo === "brasil");
    const rows = f.linhas.filter((r) => r.tipo === st.nivel).slice()
      .sort((a, b) => (b[st.sort] ?? -1) - (a[st.sort] ?? -1));
    return `${m ? noMunicipio(m, [{ rotulo: "Déficit em 2010", valor: int(v(m, "deficit_hab_2010")), sub: "domicílios; a FJP não publica mais por município", tipo: "of" }, { rotulo: "% dos domicílios em 2010", valor: pct(v(m, "deficit_rel_2010")), tipo: "of" }]) : ""}
      ${paragrafo(`Déficit habitacional = domicílios que precisam ser repostos ou criados: moradias
        <b>precárias</b> (improvisadas ou rústicas), famílias em <b>coabitação</b> (cômodos ou família convivente que quer
        casa própria) e famílias de baixa renda com <b>ônus excessivo com aluguel</b> (mais de 30% da renda).`)}
      ${controles(escolha("ano", "Edição", Object.keys(data.fjp).sort().map((a) => [a, a]), st.ano), escolha("nivel", "Recorte", [["uf", "Estados"], ["rm", "Regiões metropolitanas"], ["regiao", "Grandes regiões"]], st.nivel))}
      ${secao(`Brasil, ${esc(st.ano)} ${OFICIAL}`, `<div class="k-grande">${int(br.total)} <small>domicílios em déficit, ${pct(br.relativo, 2)} dos domicílios ocupados</small></div>${comp(br)}
        ${nota(`Participação de cada componente = componente ÷ déficit total ${CALC}`)}
        ${br.faixas?.length ? detalhes("Por faixa de renda (Brasil)", tabela(["Faixa", { t: "Déficit", n: 1 }, { t: "% do total", n: 1 }], br.faixas.map((x, i) => [esc(f.faixas[i] || ""), int(x), pct(x / br.total)]))) : ""}`)}
      ${secao(st.nivel === "uf" ? "Por estado" : st.nivel === "rm" ? "Por região metropolitana" : "Por grande região", `${tabela([st.nivel === "uf" ? "UF" : "Recorte", { t: "Déficit", n: 1, ordena: "total" }, { t: "% dos domicílios", n: 1, ordena: "relativo" }, "Componentes"],
        rows.map((r) => [[esc(r.nome), int(r.total), pct(r.relativo), comp(r, true)], { cls: r.uf && r.uf === m?.uf && st.nivel === "uf" ? "on" : "" }]), { ordem: st.sort })}
        ${nota("Fundação João Pinheiro, Déficit Habitacional no Brasil (PNAD Contínua + CadÚnico). Números oficiais; a FJP não publica mais o déficit por município (o último é de 2010).")}`)}
      ${lentes(app, [["deficit_rel_2010", "Déficit habitacional por município (2010)"]])}`;
  }

  // ---------------------------------------------------------------- preços
  const ultimo = (a) => { for (let i = a.length - 1; i >= 0; i--) if (a[i] != null) return i; return -1; };
  const var12 = (a) => { const i = ultimo(a); return i >= 12 && a[i - 12] ? a[i] / a[i - 12] - 1 : null; };
  const serieFz = () => data.fipezap.series[st.cidade] || Object.values(data.fipezap.series)[0];
  function precos() {
    const fz = data.fipezap;
    if (!fz) return vazio("Sem dados do FipeZAP");
    const s = serieFz(), iv = ultimo(s.venda_m2), ia = ultimo(s.aluguel_m2), m = meu(), dv = var12(s.venda_m2), da = var12(s.aluguel_m2);
    return `${m && st.cidade === BR_FZ ? `<p class="k-aviso">O Índice FipeZAP não acompanha ${esc(m.name)}. Abaixo, a média das cidades do índice; escolha outra na lista.</p>` : ""}
      ${paragrafo(`Preço médio <b>anunciado</b> por metro quadrado de imóveis residenciais (Índice FipeZAP, média móvel
        de 3 meses). São preços pedidos em anúncios, não valores de venda fechados.`)}
      ${controles(escolha("cidade", "Cidade", Object.keys(fz.series).map((n) => [n, n]), st.cidade))}
      ${cartoes([{ rotulo: `Venda (${iv >= 0 ? mes(s.inicio, iv) : "–"})`, valor: `${brl(s.venda_m2[iv])}/m²`, sub: dv == null ? "" : `${varia(dv)} em 12 meses ${CALC}`, tipo: "of" },
        { rotulo: `Aluguel (${ia >= 0 ? mes(s.inicio, ia) : "–"})`, valor: `${brl(s.aluguel_m2[ia], 2)}/m² ao mês`, sub: da == null ? "" : `${varia(da)} em 12 meses ${CALC}`, tipo: "of" }])}
      <div data-g="venda"></div><div data-g="aluguel"></div><div data-g="rentab"></div>
      ${data.ivgr ? secao(`IVG-R, Banco Central (Brasil) ${OFICIAL}`, `${paragrafo("Índice do valor de avaliação dos imóveis dados em garantia de financiamentos habitacionais (base mar/2001 = 100). Mede imóveis efetivamente financiados, não anúncios.")}<div data-g="ivgr"></div>`) : ""}
      ${nota("Variação em 12 meses = valor do último mês ÷ valor de 12 meses antes − 1.")}`;
  }
  function graficosPreco(el) {
    const s = serieFz(), g = (k, vals, inicio, op) => {
      const h = el.querySelector(`[data-g=${k}]`), i0 = vals.findIndex((y) => y != null);
      if (i0 < 0) { h.innerHTML = nota(`Sem série para esta cidade: ${esc(op.titulo)}.`); return; }
      noTempo(h, vals.map((_, i) => mes(inicio, i)).slice(i0), [{ nome: op.titulo, v: vals.slice(i0), cor: op.cor }], { altura: 170, rotX: (r) => (r.startsWith("01/") ? r.slice(3) : null), ...op });
    };
    g("venda", s.venda_m2, s.inicio, { titulo: "Venda: preço médio anunciado (R$/m²)", fmt: (y) => brl(y), eixo: int, cor: CORES[0] });
    g("aluguel", s.aluguel_m2, s.inicio, { titulo: "Aluguel: preço médio anunciado (R$/m² ao mês)", fmt: (y) => brl(y, 2), eixo: (y) => ate(y, 1), cor: CORES[1] });
    g("rentab", s.rentab.map((y) => (y == null ? null : y * 100)), s.inicio, { titulo: "Rentabilidade do aluguel (% ao mês, publicada pela Fipe)", fmt: (y) => `${num(y, 2)}%`, eixo: (y) => `${ate(y, 2)}%`, cor: CORES[2] });
    if (data.ivgr) g("ivgr", data.ivgr.valores, data.ivgr.inicio, { titulo: "IVG-R (índice, mar/2001 = 100)", fmt: (y) => num(y, 1), eixo: int, cor: CORES[0] });
  }

  // ---------------------------------------------------------------- censo
  function censo() {
    const c = data.censo;
    if (!c?.ocupacao_uf) return vazio("Sem dados do Censo");
    const b = c.ocupacao_brasil, m = meu();
    const rows = Object.entries(c.ocupacao_uf).sort((x, y) => y[1][st.usort] - x[1][st.usort]);
    return `${m ? noMunicipio(m, [{ rotulo: "Domicílios ocupados", valor: int(v(m, "domicilios_2022")), tipo: "of" }, { rotulo: "Próprios", valor: pct(v(m, "pct_proprio_2022")), sub: `${pct(v(m, "pct_proprio_pagando_2022"))} ainda pagando`, tipo: "ca" }, { rotulo: "Alugados", valor: pct(v(m, "pct_alugado_2022")), tipo: "ca" }, { rotulo: "Cedidos", valor: pct(v(m, "pct_cedido_2022")), tipo: "ca" }]) : ""}
      ${paragrafo("Como as famílias moram, segundo o Censo 2022: domicílios particulares permanentes ocupados por condição de ocupação (próprio, alugado, cedido).")}
      ${secao(`Brasil ${OFICIAL}`, `<div class="k-grande">${int(c.brasil?.domicilios)} <small>domicílios ocupados, ${ate(c.brasil?.media, 2)} moradores por domicílio</small></div>
        ${composicao(OCUP.map(([k, nome]) => ({ nome, v: b[k] })), { fmt: null, total: 1, rotulo: "Condição de ocupação" })}${nota(`Percentual = domicílios na condição ÷ total de domicílios ocupados ${CALC}`)}`)}
      ${secao("Por estado", tabela(["UF", { t: "Próprio", n: 1, ordena: "proprio" }, { t: "Pagando", n: 1, ordena: "proprio_pagando" }, { t: "Alugado", n: 1, ordena: "alugado" }, { t: "Cedido", n: 1, ordena: "cedido" }],
        rows.map(([uf, r]) => [[esc(uf), pct(r.proprio), pct(r.proprio_pagando), pct(r.alugado), pct(r.cedido)], { cls: uf === m?.uf ? "on" : "" }]), { ordem: st.usort }))}
      ${lentes(app, [["pct_alugado_2022", "Domicílios alugados"], ["pct_proprio_2022", "Casa própria"], ["pct_proprio_pagando_2022", "Casa própria ainda pagando"], ["pct_cedido_2022", "Domicílios cedidos"], ["moradores_domicilio_2022", "Moradores por domicílio"]])}`;
  }

  // ---------------------------------------------------------------- Minha Casa, Minha Vida
  const LENTES_MCMV = (app.data.lenses?.lenses || []).filter((l) => /^mcmv/.test(l.id)).map((l) => [l.id, l.name]);
  function graficoAnos(el) {
    const m = data.mcmv, h = el.querySelector("[data-g=anos]");
    if (h) noTempo(h, m.anos, [{ nome: "Financiado (FGTS)", v: m.serie_fgts }, { nome: "Subsidiado (OGU)", v: m.serie_ogu }], { tipo: "pilha", titulo: "Unidades contratadas por ano de assinatura", fmt: int, eixo: (y) => (y ? `${int(y / 1000)} mil` : "0") });
  }
  function mcmv() {
    const m = data.mcmv;
    if (!m || m.status !== "ok") return vazio("Sem dados do Minha Casa, Minha Vida", esc(m?.nota || ""));
    const b = m.brasil, c = m.conferencia, eu = meu(), fx = m.faixas_fgts, d1 = (x) => ate(x, 1);
    const rows = Object.entries(m.uf).sort((x, y) => y[1][st.msort] - x[1][st.msort]);
    const fxTot = fx?.valores ? fx.valores.map((l) => l.reduce((a, x) => a + x, 0)) : [], fxSum = fxTot.reduce((a, x) => a + x, 0);
    return `${eu ? noMunicipio(eu, [{ rotulo: "Contratadas 2009–2026", valor: int(v(eu, "mcmv_uh_2009_2026")), sub: `OGU ${int(v(eu, "mcmv_ogu_uh"))}, FGTS ${int(v(eu, "mcmv_fgts_uh"))}`, tipo: "ca" }, { rotulo: "Contratadas 2023–2026", valor: int(v(eu, "mcmv_uh_2023_2026")), tipo: "ca" }, { rotulo: "Subsidiadas entregues", valor: int(v(eu, "mcmv_ogu_entregues")), tipo: "of" }]) : ""}
      ${paragrafo(`Unidades habitacionais do <b>Minha Casa, Minha Vida</b> por ano de contratação, somando as duas bases
        oficiais do Ministério das Cidades: <b>subsidiado</b> (Orçamento Geral da União; famílias de menor renda, empreendimentos
        FAR, Entidades, Rural, Oferta Pública e FNHIS) e <b>financiado</b> (crédito com recursos do FGTS a pessoas físicas, nas faixas de renda do programa).`)}
      ${cartoes([{ rotulo: "Contratadas 2009–2026 (OGU + FGTS)", valor: int(b.total), sub: `OGU ${int(b.ogu)}, FGTS ${int(b.fgts)}`, tipo: "ca" }, { rotulo: "Contratadas 2023–2026 (OGU + FGTS)", valor: int(b.total_2023), sub: `OGU ${int(b.ogu_2023)}, FGTS ${int(b.fgts_2023)}`, tipo: "ca" },
        { rotulo: "Subsidiadas entregues", valor: int(b.ogu_entregues), sub: `${pct(b.ogu_entregues / b.ogu)} das contratadas OGU ${CALC}`, tipo: "of" }])}
      <div data-g="anos"></div>
      ${secao("Conferência com o número divulgado", nota(`Base: ${int(c.base_2023)} unidades contratadas em 2023–2026 (OGU até ${esc(m.posicao_ogu)}, FGTS até
          ${esc(m.posicao_fgts)}). ${esc(c.oficial_fonte)}. A diferença (${pct(c.base_2023 / c.oficial_2023 - 1)}) ${CALC} vem das datas
          de corte e de linhas que o balanço soma e estas bases não trazem (ver metodologia).`))}
      ${fx?.valores ? detalhes(`FGTS por faixa de renda (posição ${esc(fx.posicao)})`, `${tabela(["Faixa", { t: "Unidades 2009–2026", n: 1 }, { t: "% do FGTS", n: 1 }], fx.faixas.map((n, i) => [esc(n), int(fxTot[i]), pct(fxTot[i] / fxSum)]))}
        ${nota(`Faixa = compatibilidade da renda familiar com as faixas do MCMV, como informada pelo Ministério. A edição
          mais recente (${esc(m.posicao_fgts)}) não traz mais essa coluna; por isso a divisão usa a de ${esc(fx.posicao)}.`)}`) : ""}
      ${detalhes("Subsidiado (OGU) por modalidade", tabela(["Modalidade", { t: "Contratadas", n: 1 }, { t: "Entregues", n: 1 }, { t: "Distratadas", n: 1 }], m.modalidades.map((r) => [esc(r.nome), int(r.uh), int(r.entregues), int(r.distratadas)])))}
      ${detalhes("Municípios com mais unidades (2009–2026)", tabela(["Município", { t: "Unidades", n: 1 }, { t: "Por mil dom.", n: 1 }], m.top_municipios.map((r) => [`${esc(r.nome)} (${esc(r.uf)})`, int(r.uh), d1(r.por_mil_dom)])))}
      ${secao("Por estado", `${tabela(["UF", { t: "2009–26", n: 1, ordena: "total" }, { t: "por mil dom.", n: 1, ordena: "por_mil_dom" }, { t: "2023–26", n: 1, ordena: "total_2023" }, { t: "por mil dom.", n: 1, ordena: "por_mil_dom_2023" }],
        rows.map(([uf, r]) => [[esc(uf), int(r.total), d1(r.por_mil_dom), int(r.total_2023), d1(r.por_mil_dom_2023)], { cls: uf === eu?.uf ? "on" : "" }]), { ordem: st.msort })}
        ${nota(`“Por mil domicílios” = unidades contratadas ÷ domicílios ocupados do Censo 2022 × 1.000 ${CALC}: compara lugares de tamanhos diferentes, mas não é a parcela de famílias atendidas.`)}`)}
      ${lentes(app, LENTES_MCMV)}`;
  }

  function sobre() {
    return `${paragrafo(`Este painel só reúne e descreve números publicados: nada é estimado, previsto ou modelado. As contas feitas
        aqui são razões simples (percentuais e variações), marcadas com ${CALC}; números copiados da fonte levam ${OFICIAL}.`)}
      <ul class="k-lista"><li><b>Déficit habitacional</b>: Fundação João Pinheiro, edições ${Object.keys(data.fjp || {}).join(", ")} (UF e RM) e 2010 (municípios).</li>
        <li><b>Domicílios</b>: IBGE, Censo Demográfico 2022.</li>
        <li><b>Preços anunciados</b>: Índice FipeZAP (Fipe), até ${esc(data.fipezap?.ultimo_mes || "–")}.</li>
        <li><b>IVG-R</b>: Banco Central do Brasil, série SGS 21340.</li>
        <li><b>Minha Casa, Minha Vida</b>: ${data.mcmv?.status === "ok" ? `Ministério das Cidades/SNH, bases Subsidiado (OGU, posição
          ${esc(data.mcmv.posicao_ogu)}) e Financiado FGTS (posição ${esc(data.mcmv.posicao_fgts)}).` : esc(data.mcmv?.nota || "")}</li></ul>
      <p class="k-p">${metodologia("moradia", "Metodologia, fórmulas e limitações")}</p>`;
  }

  app.moradia = { open: (t) => p.abrir(t), close: () => p.fechar() };
}
