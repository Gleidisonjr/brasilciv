// Conteúdo do relatório (independente do PDF): recebe os arquivos de dados e devolve uma lista de blocos
// (títulos, parágrafos, tabelas, gráficos) que pdf.js diagrama no padrão ABNT. Só estatística descritiva: valores
// publicados, razões, totais, medianas, posições e percentis. Nenhuma coluna de previsão (pib_prev_*, cresc_prev_*)
// é lida aqui. Todas as frases são montadas por regras fixas a partir dos números (mesmos dados → mesmo texto).
import { IND, valor, agregado, posicao, fmt, num } from "./indicadores.js";
import { referencias } from "./referencias.js";

export const UF_NOME = {
  AC: "Acre", AL: "Alagoas", AM: "Amazonas", AP: "Amapá", BA: "Bahia", CE: "Ceará", DF: "Distrito Federal",
  ES: "Espírito Santo", GO: "Goiás", MA: "Maranhão", MG: "Minas Gerais", MS: "Mato Grosso do Sul", MT: "Mato Grosso",
  PA: "Pará", PB: "Paraíba", PE: "Pernambuco", PI: "Piauí", PR: "Paraná", RJ: "Rio de Janeiro", RN: "Rio Grande do Norte",
  RO: "Rondônia", RR: "Roraima", RS: "Rio Grande do Sul", SC: "Santa Catarina", SE: "Sergipe", SP: "São Paulo", TO: "Tocantins",
};
const REGIAO = { 1: "Norte", 2: "Nordeste", 3: "Sudeste", 4: "Sul", 5: "Centro-Oeste" };
// artigo + preposição para cada UF ("no Mato Grosso", "em São Paulo", "na Bahia")
const UF_PREP = {
  AC: "no", AL: "em", AM: "no", AP: "no", BA: "na", CE: "no", DF: "no", ES: "no", GO: "em", MA: "no", MG: "em", MS: "em",
  MT: "em", PA: "no", PB: "na", PE: "em", PI: "no", PR: "no", RJ: "no", RN: "no", RO: "em", RR: "em", RS: "no", SC: "em",
  SE: "em", SP: "em", TO: "em",
};
const UF_DE = { no: "do", na: "da", em: "de" };
export const deUF = (uf) => `${UF_DE[UF_PREP[uf]]} ${UF_NOME[uf]}`;
export const emUF = (uf) => `${UF_PREP[uf]} ${UF_NOME[uf]}`;

export const SIGLAS = [
  ["CadÚnico", "Cadastro Único para Programas Sociais"], ["CAGED", "Cadastro Geral de Empregados e Desempregados"],
  ["CNES", "Cadastro Nacional de Estabelecimentos de Saúde"], ["CNUC", "Cadastro Nacional de Unidades de Conservação"],
  ["DCA", "Declaração de Contas Anuais"], ["DETER", "Detecção de Desmatamento em Tempo Real"], ["FOB", "Free on board (valor da mercadoria no embarque)"],
  ["IBGE", "Instituto Brasileiro de Geografia e Estatística"], ["IDEB", "Índice de Desenvolvimento da Educação Básica"],
  ["IDHM", "Índice de Desenvolvimento Humano Municipal"], ["INEP", "Instituto Nacional de Estudos e Pesquisas Educacionais Anísio Teixeira"],
  ["INPE", "Instituto Nacional de Pesquisas Espaciais"], ["IPCA", "Índice Nacional de Preços ao Consumidor Amplo"],
  ["IPTU", "Imposto Predial e Territorial Urbano"], ["ISS", "Imposto Sobre Serviços de Qualquer Natureza"],
  ["PIB", "Produto Interno Bruto"], ["PRODES", "Projeto de Monitoramento do Desmatamento por Satélite"],
  ["RAIS", "Relação Anual de Informações Sociais"], ["SICONFI", "Sistema de Informações Contábeis e Fiscais do Setor Público Brasileiro"],
  ["SIDRA", "Sistema IBGE de Recuperação Automática"], ["SIM", "Sistema de Informações sobre Mortalidade"],
  ["SINASC", "Sistema de Informações sobre Nascidos Vivos"], ["SINISA", "Sistema Nacional de Informações em Saneamento Básico"],
  ["UF", "Unidade da Federação"], ["UTI", "Unidade de Terapia Intensiva"], ["VAB", "Valor Adicionado Bruto"],
];

const ord = (n, g = "a") => `${num(n)}${g === "a" ? "ª" : "º"}`;
const pct1 = (x) => `${num(100 * x, 1)}%`;
/** Valor em reais por extenso curto: R$ 39,05 bilhões, R$ 812,4 milhões, R$ 950 mil. */
export function brl(v) {
  if (v == null || !Number.isFinite(v)) return "...";
  const a = Math.abs(v);
  if (a >= 1e12) return `R$ ${num(v / 1e12, 2)} trilhões`;
  if (a >= 1e9) return `R$ ${num(v / 1e9, 2)} bilhões`;
  if (a >= 1e6) return `R$ ${num(v / 1e6, 1)} milhões`;
  if (a >= 1e3) return `R$ ${num(v / 1e3, 0)} mil`;
  return `R$ ${num(v, 0)}`;
}
const usd = (v) => (v == null ? "..." : Math.abs(v) >= 1e9 ? `US$ ${num(v / 1e9, 2)} bilhões` : Math.abs(v) >= 1e6 ? `US$ ${num(v / 1e6, 1)} milhões` : `US$ ${num(v / 1e3, 0)} mil`);
const median = (arr) => {
  const v = arr.filter((x) => x != null && Number.isFinite(x)).sort((a, b) => a - b);
  if (!v.length) return null;
  const m = v.length >> 1;
  return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
};
/** Célula de tabela no padrão IBGE: "..." dado não disponível; "–" zero absoluto. */
const cel = (ind, v) => (v == null || !Number.isFinite(v) ? "..." : v === 0 ? "–" : fmt(ind, v));

/** Linhas de counties.json ({columns, rows}) como objetos, só municípios com UF. */
export function linhas(counties) {
  const c = counties.columns;
  return counties.rows.map((r) => Object.fromEntries(c.map((k, i) => [k, r[i]]))).filter((r) => r.state && UF_NOME[r.state]);
}

/**
 * @param {object} o
 * @param {Array} o.rows     linhas(counties.json)
 * @param {Array} o.sources  sources.json
 * @param {object} o.ufDoc   data/relatorio/<UF>.json
 * @param {{kind: "muni", geoid: string} | {kind: "uf", uf: string}} o.alvo
 * @param {Date} [o.hoje]
 */
export function montarRelatorio({ rows, sources, ufDoc, alvo, hoje = new Date() }) {
  const uf = alvo.kind === "uf" ? alvo.uf : rows.find((r) => r.geoid === alvo.geoid)?.state;
  if (!uf) throw new Error("município não encontrado");
  const isM = alvo.kind === "muni";
  const r0 = isM ? rows.find((r) => r.geoid === alvo.geoid) : null;
  const ufRows = rows.filter((r) => r.state === uf);
  const reg = REGIAO[(isM ? r0.geoid : ufRows[0].geoid)[0]];
  const nomeEnt = isM ? r0.name : UF_NOME[uf];
  const ondeEnt = isM ? `${r0.name} (${uf})` : UF_NOME[uf];
  const doEst = uf === "DF" ? "do Distrito Federal" : `do estado ${deUF(uf)}`;
  const nomeEst = uf === "DF" ? "Distrito Federal" : `Estado ${deUF(uf)}`;
  const doEnt = isM ? `do município de ${r0.name}` : `do estado ${deUF(uf)}`;
  const oEnt = isM ? "o município" : (uf === "DF" ? "o Distrito Federal" : "o estado");
  const ent = isM ? "Município" : "UF";
  const ufs = Object.keys(UF_NOME);
  const rowsByUf = new Map(ufs.map((u) => [u, rows.filter((r) => r.state === u)]));

  const usados = new Set(["ibge_pib_serie", "ibge_ipca", "ibge_pib_setores", "ibge_tabular", "ipea_idhm"]);
  for (const ind of Object.values(IND)) ind.src.forEach((s) => usados.add(s));
  const refs = referencias([...usados], sources, hoje);
  const C = (id) => refs.cite(id);
  const blocos = [];
  const h1 = (t) => blocos.push({ t: "h1", text: t });
  const h2 = (t) => blocos.push({ t: "h2", text: t });
  const p = (t) => t && blocos.push({ t: "p", text: t });
  const fonte = (ids, extra = "") => ({ ids: [...new Set(ids)], extra });

  // --- indicadores: valor, medianas, posição -----------------------------------------------------------------
  const ufVals = {};
  function calc(key) {
    const ind = IND[key];
    ind.src.forEach((s) => usados.add(s));
    const valsBr = rows.map((r) => valor(ind, r));
    const valsUf = ufRows.map((r) => valor(ind, r));
    const medUf = median(valsUf);
    const medBr = median(valsBr);
    if (isM) {
      const v = valor(ind, r0);
      const ps = posicao(v, valsBr), pu = posicao(v, valsUf);
      return { key, ind, v, medUf, medBr, pos: ps, posUf: pu, pct: ps ? ps.pct : null };
    }
    if (!ufVals[key]) ufVals[key] = ufs.map((u) => agregado(ind, rowsByUf.get(u)));
    const v = agregado(ind, ufRows), br = agregado(ind, rows);
    const ps = posicao(v, ufVals[key]);
    return { key, ind, v, br, medUf, medBr, pos: ps, pct: ps ? ps.pct : null };
  }
  const todos = [];
  function tabelaInd(titulo, keys, notaExtra = "") {
    const cs = keys.map(calc);
    todos.push(...cs);
    const head = isM
      ? ["Indicador (unidade, referência)", ent, `Mediana dos municípios ${deUF(uf)}`, "Mediana dos municípios do Brasil", "Percentil no Brasil (1)"]
      : ["Indicador (unidade, referência)", UF_NOME[uf], "Brasil", `Mediana dos municípios ${deUF(uf)}`, "Posição entre as 27 UFs"];
    const body = cs.map((c) => {
      const u = c.ind.fmt === "pct" ? "%" : c.ind.fmt === "brl_mi" ? "R$ milhões" : c.ind.fmt === "usd_mi" ? "US$ milhões" : c.ind.un;
      const lab = `${c.ind.rot} (${u}, ${c.ind.ano})`;
      return isM
        ? [lab, cel(c.ind, c.v), cel(c.ind, c.medUf), cel(c.ind, c.medBr), c.pos ? num(Math.round(c.pos.pct)) : "..."]
        : [lab, cel(c.ind, c.v), cel(c.ind, c.br), cel(c.ind, c.medUf), c.pos ? `${ord(c.pos.pos)} de ${c.pos.n}` : "..."];
    });
    const notas = [];
    if (isM) notas.push("(1) Percentual dos municípios brasileiros com dado cujo valor é menor ou igual ao do município.");
    else notas.push("Valores da UF e do Brasil: somas dos municípios ou razões entre somas (Apêndice A); IDHM e IDEB: mediana dos municípios.");
    if (notaExtra) notas.push(notaExtra);
    const temNd = body.some((l) => l.includes("...")), temZero = body.some((l) => l.includes("–"));
    const sinais = [temNd && "... dado numérico não disponível", temZero && "– dado numérico igual a zero não resultante de arredondamento"].filter(Boolean);
    if (sinais.length) notas.push(`Sinais convencionais: ${sinais.join("; ")}.`);
    blocos.push({ t: "table", titulo, head, rows: body, widths: [0.44, 0.14, 0.14, 0.14, 0.14], fonte: fonte(cs.flatMap((c) => c.ind.src)), notas });
    return Object.fromEntries(cs.map((c) => [c.key, c]));
  }
  // frase de comparação com a mediana (determinística)
  function valTxt(ind, v) {
    const f = fmt(ind, v);
    if (ind.fmt === "pct") return `${f}%`;
    if (ind.fmt === "brl") return `R$ ${f}${ind.un.includes("mês") ? " por mês" : ind.un.includes("hab") ? " por habitante" : ""}`;
    if (ind.fmt === "brl_mi") return `R$ ${f} milhões`;
    if (ind.fmt === "usd_mi") return `US$ ${f} milhões`;
    if (ind.un.startsWith("índice")) return f;
    return `${f} ${ind.un}`;
  }
  function frase(c, { nome = c.ind.rot.toLowerCase() } = {}) {
    if (c.v == null) return `Não há dado de ${nome.replace(/^(o|a|os|as) /, "")} para ${isM ? "o município" : "a UF"} na fonte utilizada.`;
    const ref = isM ? c.medUf : c.br;
    const alvoTxt = isM ? `da mediana dos municípios ${deUF(uf)}` : "do valor do Brasil";
    let cmp = "";
    if (ref != null && Number.isFinite(ref)) {
      const rv = fmt(c.ind, ref) + (c.ind.fmt === "pct" ? "%" : "");
      if (fmt(c.ind, c.v) === fmt(c.ind, ref)) cmp = `, igual ${isM ? `à mediana dos municípios ${deUF(uf)}` : "ao valor do Brasil"}`;
      else cmp = `, ${c.v > ref ? "acima" : "abaixo"} ${alvoTxt} (${rv})`;
    }
    const posTxt = c.pos ? (isM ? `; no Brasil, está no percentil ${num(Math.round(c.pos.pct))}` : `; é o ${om(c.pos.pos, "o")}maior valor entre as 27 UFs`) : "";
    return `${cap(nome)} (${c.ind.ano}) foi de ${valTxt(c.ind, c.v)}${cmp}${posTxt}.`;
  }

  // --- PIB (relatorio/<UF>.json) ----------------------------------------------------------------------------
  const Y = ufDoc.years, L = Y.length - 1, defl = ufDoc.deflator;
  const serEnt = isM ? ufDoc.municipios[r0.geoid] : ufDoc.estado;
  if (!serEnt) throw new Error(`O IBGE não publicou o PIB de ${nomeEnt}: o município foi instalado depois de 2023, último ano do PIB dos Municípios. O relatório ainda não pode ser gerado.`);
  const real = (s) => s.pib.map((v, i) => (v == null ? null : v * defl[Y[i]])); // R$ mil de 2025
  const pc = (s) => s.pib.map((v, i) => (v == null || !s.pop[i] ? null : (v * 1000) / s.pop[i]));
  const pcReal = (s) => pc(s).map((v, i) => (v == null ? null : v * defl[Y[i]]));
  const viz = isM ? { a: ufDoc.estado, an: nomeEst, b: ufDoc.brasil, bn: "Brasil" } : { a: ufDoc.regiao, an: `Região ${reg}`, b: ufDoc.brasil, bn: "Brasil" };
  const pib23 = serEnt.pib[L] * 1000, ano = Y[L];
  const shareUf = isM ? serEnt.pib[L] / ufDoc.estado.pib[L] : null;
  const shareBr = serEnt.pib[L] / ufDoc.brasil.pib[L];
  const munis = Object.entries(ufDoc.municipios).map(([cod, m]) => ({ cod, ...m }));
  const rankUfPib = isM ? 1 + munis.filter((m) => (m.pib[L] ?? -1) > serEnt.pib[L]).length : null;
  const cresc = (s, y0, y1) => {
    const i0 = Y.indexOf(y0), i1 = Y.indexOf(y1);
    const a = s.pib[i0], b = s.pib[i1];
    return a > 0 && b > 0 ? Math.pow((b * defl[y1]) / (a * defl[y0]), 1 / (y1 - y0)) - 1 : null;
  };
  const rEnt = real(serEnt);
  const i0 = rEnt.findIndex((v) => v != null);
  const varTot = rEnt[i0] > 0 ? rEnt[L] / rEnt[i0] - 1 : null;
  const anoBase = Y[i0];
  const g1023 = cresc(serEnt, 2010, ano), g1023a = cresc(viz.a, 2010, ano), g1023b = cresc(viz.b, 2010, ano);

  // --- 1 INTRODUÇÃO -----------------------------------------------------------------------------------------
  h1("INTRODUÇÃO");
  p(`Este relatório técnico descreve a economia e as condições sociais ${doEnt}${isM ? ` (${UF_NOME[uf]}, Região ${reg})` : ` (Região ${reg})`} a partir de dados públicos de órgãos oficiais. O objetivo é reunir, em um só documento, os principais números ${doEnt} e situá-los em relação ${isM ? `aos demais municípios ${deUF(uf)} e do Brasil` : "às demais Unidades da Federação e ao Brasil"}.`);
  p(`A análise é exclusivamente descritiva: são apresentados valores publicados, totais, razões entre totais (por exemplo, valor por habitante), taxas de variação, medianas, posições e percentis. Não há projeções, modelos estatísticos ou inferência causal, e as comparações não devem ser lidas como avaliação de políticas públicas.`);
  p(`O relatório foi gerado automaticamente pelo projeto BrasilCiv, no próprio navegador, a partir dos arquivos de dados do projeto. As fontes estão indicadas abaixo de cada tabela e de cada gráfico e listadas nas Referências; as fórmulas de cada indicador estão no Apêndice A. As tabelas seguem as normas de apresentação tabular de ${C("ibge_tabular")}.`);

  // --- 2 IDENTIFICAÇÃO ------------------------------------------------------------------------------------
  h1(isM ? "IDENTIFICAÇÃO DO MUNICÍPIO" : "IDENTIFICAÇÃO DA UNIDADE DA FEDERAÇÃO");
  if (isM) p(`${r0.name} é um município ${doEst}, na Região ${reg}, com código IBGE ${r0.geoid}. ${ufRows.length === 1 ? "O Distrito Federal não se divide em municípios: Brasília ocupa todo o seu território, e por isso as comparações com a UF repetem o próprio valor do município." : `${cap(doEst.replace(/^do /, "o "))} tem ${num(ufRows.length)} municípios.`}`);
  else p(`${UF_NOME[uf]} (${uf}) é uma Unidade da Federação da Região ${reg}, com ${num(ufRows.length)} município${ufRows.length > 1 ? "s" : ""}.`);
  const tId = tabelaInd(`Indicadores demográficos e territoriais ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["populacao", "pop_censo", "area", "densidade", "idosos", "eleitores"]);
  p([frase(tId.populacao, { nome: "a população estimada" }), frase(tId.densidade, { nome: "a densidade demográfica" })].join(" "));

  // --- 3 ECONOMIA ---------------------------------------------------------------------------------------------
  h1("ECONOMIA");
  h2("Produto Interno Bruto");
  p(`Em ${ano}, o Produto Interno Bruto (PIB) ${doEnt} foi de ${brl(pib23)} a preços correntes, segundo o ${C("ibge_pib_serie")}. ${isM ? `Esse valor corresponde a ${pct1(shareUf)} do PIB ${doEst} e a ${num(100 * shareBr, 3)}% do PIB do Brasil; ${munis.length > 1 ? `é o ${rankUfPib === 1 ? "" : `${ord(rankUfPib, "o")} `}maior PIB entre os ${num(munis.length)} municípios da UF e o` : "é o"} ${serEnt.rank_pib_br === 1 ? "o maior" : ord(serEnt.rank_pib_br, "o")} entre os ${num(ufDoc.n_br)} do país.` : `Esse valor corresponde a ${pct1(shareBr)} do PIB do Brasil, somados os municípios.`}`);
  p(`Para comparar anos diferentes, o PIB foi convertido a preços médios de ${ufDoc.price_year} pelo IPCA, conforme ${C("ibge_ipca")}. Entre ${anoBase} e ${ano}, o PIB real ${doEnt} ${varTot >= 0 ? "cresceu" : "diminuiu"} ${num(Math.abs(100 * varTot), 1)}% no total.${g1023 != null ? ` De 2010 a ${ano}, a taxa média de variação real foi de ${num(100 * g1023, 2)}% ao ano, ante ${num(100 * g1023a, 2)}% ${isM ? doEst : `da Região ${reg}`} e ${num(100 * g1023b, 2)}% do Brasil${isM && serEnt.cresc_rank_br ? `; é a ${om(serEnt.cresc_rank_br)}maior taxa entre ${num(ufDoc.n_br_cresc)} municípios` : !isM ? `; é a ${om(ufDoc.estado.cresc_rank)}maior entre as 27 UFs` : ""}.` : ""}`);
  // tabela anual
  const pcE = pc(serEnt);
  blocos.push({
    t: "table", titulo: `PIB e PIB per capita ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}, ${Y[0]}–${ano}`,
    head: ["Ano", "PIB a preços correntes (R$ mil)", `PIB a preços de ${ufDoc.price_year} (R$ mil)`, "Variação real anual (%)", "População (1)", "PIB per capita corrente (R$)"],
    widths: [0.1, 0.2, 0.2, 0.15, 0.17, 0.18],
    rows: Y.map((y, i) => [String(y), serEnt.pib[i] == null ? "..." : num(serEnt.pib[i]), rEnt[i] == null ? "..." : num(rEnt[i]),
      i === 0 || rEnt[i] == null || rEnt[i - 1] == null ? "..." : num(100 * (rEnt[i] / rEnt[i - 1] - 1), 1), serEnt.pop[i] == null ? "..." : num(serEnt.pop[i]), pcE[i] == null ? "..." : num(pcE[i])]),
    fonte: fonte(["ibge_pib_serie", "ibge_ipca"]),
    notas: ["(1) População usada pelo IBGE no cálculo do PIB per capita (estimativas até 2021; Censo 2022 depois).",
      `PIB a preços de ${ufDoc.price_year}: valor corrente multiplicado pela razão entre o IPCA médio de ${ufDoc.price_year} e o do ano.`,
      "Sinal convencional: ... dado numérico não disponível."],
  });
  blocos.push({
    t: "fig", kind: "line", titulo: `PIB real ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}, ${anoBase}–${ano} (R$ milhões de ${ufDoc.price_year})`,
    x: Y, series: [{ nome: nomeEnt, v: rEnt.map((v) => (v == null ? null : v / 1000)) }], yfmt: (v) => num(v, v < 10 ? 1 : 0),
    fonte: fonte(["ibge_pib_serie", "ibge_ipca"]),
  });
  const idx = (s) => { const r = real(s); return r.map((v) => (v == null || !(r[i0] > 0) ? null : (100 * v) / r[i0])); };
  blocos.push({
    t: "fig", kind: "line", titulo: `Índice do PIB real: ${nomeEnt}, ${viz.an} e ${viz.bn}, ${anoBase}–${ano} (${anoBase} = 100)`,
    x: Y, series: [{ nome: nomeEnt, v: idx(serEnt) }, { nome: viz.an, v: idx(viz.a) }, { nome: viz.bn, v: idx(viz.b) }], yfmt: (v) => num(v, 0),
    fonte: fonte(["ibge_pib_serie", "ibge_ipca"]),
  });
  if (!isM) {
    const top = munis.filter((m) => m.pib[L] != null).sort((a, b) => b.pib[L] - a.pib[L]).slice(0, 10);
    const tot = ufDoc.estado.pib[L];
    const acum = top.reduce((s, m) => s + m.pib[L], 0);
    p(`Os dez municípios com maior PIB ${emUF(uf)} somavam ${pct1(acum / tot)} do PIB estadual em ${ano} (tabela a seguir).`);
    blocos.push({
      t: "table", titulo: `Municípios com os dez maiores PIBs ${deUF(uf)}, ${ano}`,
      head: ["Posição", "Município", "PIB (R$ mil)", "Participação na UF (%)", "PIB per capita (R$)"],
      widths: [0.1, 0.36, 0.2, 0.16, 0.18],
      rows: top.map((m, i) => [`${i + 1}ª`, m.nome, num(m.pib[L]), num((100 * m.pib[L]) / tot, 1), m.pibpc23 == null ? "..." : num(m.pibpc23)]),
      fonte: fonte(["ibge_pib_serie"]), notas: [],
    });
  }

  h2("PIB per capita");
  const pcBr = (ufDoc.brasil.pib[L] * 1000) / ufDoc.brasil.pop[L];
  if (isM) {
    p(`O PIB per capita ${doEnt} em ${ano} foi de R$ ${num(serEnt.pibpc23)}. Esse valor está no percentil ${num(Math.round(100 * serEnt.pct_br))} nacional: é maior ou igual ao de ${num(Math.round(100 * serEnt.pct_br))}% dos ${num(ufDoc.n_br)} municípios brasileiros. ${cap(oEnt)} ocupa a ${ord(serEnt.rank_br)} posição no Brasil${ufDoc.n_uf > 1 ? ` e a ${ord(serEnt.rank_uf)} entre os ${num(ufDoc.n_uf)} municípios ${deUF(uf)}` : ""}. Para comparação, a mediana dos municípios ${deUF(uf)} foi de R$ ${num(ufDoc.pibpc23_mediana.uf)}, a dos municípios brasileiros, de R$ ${num(ufDoc.pibpc23_mediana.brasil)}, e o PIB per capita do Brasil (PIB total ÷ população total), de R$ ${num(pcBr)}.`);
  } else {
    p(`O PIB per capita ${doEnt} em ${ano} (PIB total ÷ população total) foi de R$ ${num(ufDoc.estado.pibpc23)}, o ${om(ufDoc.estado.rank_pibpc, "o")}maior entre as 27 UFs; o do Brasil foi de R$ ${num(pcBr)}. A mediana do PIB per capita dos municípios ${deUF(uf)} foi de R$ ${num(ufDoc.pibpc23_mediana.uf)}, e a dos municípios brasileiros, de R$ ${num(ufDoc.pibpc23_mediana.brasil)}.`);
  }
  blocos.push({
    t: "fig", kind: "line", titulo: `PIB per capita real: ${nomeEnt}, ${viz.an} e ${viz.bn}, ${anoBase}–${ano} (R$ de ${ufDoc.price_year} por habitante)`,
    x: Y, series: [{ nome: nomeEnt, v: pcReal(serEnt) }, { nome: viz.an, v: pcReal(viz.a) }, { nome: viz.bn, v: pcReal(viz.b) }], yfmt: (v) => num(v, 0),
    fonte: fonte(["ibge_pib_serie", "ibge_ipca"]),
  });

  h2("Estrutura produtiva");
  const SET = [["agro", "Agropecuária"], ["industria", "Indústria"], ["servicos", "Serviços (exceto administração pública)"], ["adm_publica", "Administração pública (1)"]];
  const vabE = serEnt.vab, sy = ufDoc.sector_year;
  const sh = (v) => { if (!v) return null; const t = SET.reduce((s, [k]) => s + (v[k] || 0), 0); return Object.fromEntries(SET.map(([k]) => [k, t ? (v[k] || 0) / t : null])); };
  const sE = sh(vabE), sA = sh(viz.a.vab), sB = sh(viz.b.vab);
  if (sE) {
    const maior = SET.slice().sort((a, b) => sE[b[0]] - sE[a[0]])[0];
    p(`O IBGE divulgou o valor adicionado bruto (VAB) por atividade até ${sy}; para ${sy + 1} e ${sy + 2}, publicou apenas o PIB total, conforme ${C("ibge_pib_setores")}. Em ${sy}, a maior parte do VAB ${doEnt} veio ${maior[0] === "adm_publica" ? "da administração pública" : maior[0] === "servicos" ? "dos serviços, exceto administração pública," : maior[0] === "industria" ? "da indústria" : "da agropecuária"} (${pct1(sE[maior[0]])}). A agropecuária respondia por ${pct1(sE.agro)} do VAB, ante ${pct1(sA.agro)} ${isM ? doEst : `da Região ${reg}`} e ${pct1(sB.agro)} do Brasil; a indústria, por ${pct1(sE.industria)} (${pct1(sA.industria)} e ${pct1(sB.industria)}).`);
    const tot = SET.reduce((s, [k]) => s + (vabE[k] || 0), 0);
    blocos.push({
      t: "table", titulo: `Valor adicionado bruto por atividade: ${nomeEnt}, ${viz.an} e ${viz.bn}, ${sy}`,
      head: ["Atividade", `${nomeEnt} (R$ mil)`, `${nomeEnt} (%)`, `${viz.an} (%)`, `${viz.bn} (%)`],
      widths: [0.36, 0.19, 0.15, 0.15, 0.15],
      rows: [...SET.map(([k, n]) => [n, vabE[k] == null ? "..." : num(vabE[k]), num(100 * sE[k], 1), num(100 * sA[k], 1), num(100 * sB[k], 1)]),
        ["Total do VAB", num(tot), "100,0", "100,0", "100,0"]],
      fonte: fonte(["ibge_pib_setores"]),
      notas: ["(1) Inclui defesa, educação e saúde públicas e seguridade social.", "Percentuais sobre o VAB total (sem os impostos líquidos de subsídios)."],
    });
    blocos.push({
      t: "fig", kind: "stack", titulo: `Composição do valor adicionado bruto por atividade: ${nomeEnt}, ${viz.an} e ${viz.bn}, ${sy} (%)`,
      cats: SET.map(([, n]) => n.replace(" (1)", "").replace(" (exceto administração pública)", "")),
      barras: [{ nome: nomeEnt, v: SET.map(([k]) => sE[k]) }, { nome: viz.an, v: SET.map(([k]) => sA[k]) }, { nome: viz.bn, v: SET.map(([k]) => sB[k]) }],
      fonte: fonte(["ibge_pib_setores"]),
    });
  } else p(`Não há divisão do valor adicionado por atividade para ${isM ? "o município" : "a UF"} na tabela do IBGE.`);

  h2("Mercado de trabalho formal");
  const tT = tabelaInd(`Mercado de trabalho ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["vinculos", "vinculos_hab", "admissoes", "desligamentos", "saldo", "saldo_rel", "desocupacao", "rend_trab"],
    "RAIS e Novo CAGED cobrem apenas o emprego formal; desocupação e rendimento vêm do Censo 2022 e incluem o trabalho informal.");
  const sd = tT.saldo.v;
  p(`Em 31 de dezembro de 2025, havia ${num(tT.vinculos.v)} vínculos formais ativos nos estabelecimentos ${isM ? "do município" : "da UF"}, ou ${fmt(IND.vinculos_hab, tT.vinculos_hab.v)} por 100 habitantes (${isM ? `mediana ${deUF(uf)}: ${fmt(IND.vinculos_hab, tT.vinculos_hab.medUf)}` : `Brasil: ${fmt(IND.vinculos_hab, tT.vinculos_hab.br)}`}). De janeiro a outubro de 2026, o Novo CAGED registrou ${num(tT.admissoes.v)} admissões e ${num(tT.desligamentos.v)} desligamentos, ${sd == null ? "sem saldo calculável" : `um saldo ${sd >= 0 ? "positivo" : "negativo"} de ${num(Math.abs(sd))} postos (${fmt(IND.saldo_rel, tT.saldo_rel.v)}% do estoque da RAIS)`}. ${frase(tT.desocupacao, { nome: "a taxa de desocupação do Censo" })}`);

  h2("Comércio exterior");
  const tX = tabelaInd(`Comércio exterior ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["exp25", "imp25", "exp26", "imp26", "exp_hab"],
    "Os valores são atribuídos ao município de domicílio fiscal da empresa exportadora ou importadora, que pode ser diferente do local de produção.");
  const e25 = tX.exp25.v, m25 = tX.imp25.v;
  p(`Em 2025, as empresas com domicílio fiscal ${isM ? "no município" : "na UF"} exportaram ${usd(e25)} e importaram ${usd(m25)} (valores FOB), ${e25 != null && m25 != null ? `um saldo comercial ${e25 - m25 >= 0 ? "positivo" : "negativo"} de ${usd(Math.abs(e25 - m25))}` : "sem saldo calculável"}.${isM && r0.exportacao_principal ? ` O principal produto exportado em 2026 foi: ${r0.exportacao_principal}.` : ""}`);

  // --- 4 FINANÇAS ---------------------------------------------------------------------------------------------
  h1(isM ? "FINANÇAS MUNICIPAIS" : "FINANÇAS DOS MUNICÍPIOS DA UF");
  if (!isM) p(`Os números desta seção somam as prefeituras ${deUF(uf)} que entregaram a Declaração de Contas Anuais (DCA) de 2025; não incluem as contas do governo estadual.`);
  const tF = tabelaInd(`Finanças ${isM ? `da prefeitura de ${r0.name} (${uf})` : `das prefeituras ${deUF(uf)}`}, 2025`, ["receita", "despesa", "receita_hab", "iptu_iss", "iptu_iss_rec", "dependencia"],
    "Receita corrente líquida de deduções (FUNDEB e restituições); dependência: transferências correntes ÷ receita corrente bruta.");
  p(`${isM ? "A prefeitura" : "As prefeituras"} declarou${isM ? "" : "aram"} ${brl(tF.receita.v)} de receitas correntes em 2025 (R$ ${fmt(IND.receita_hab, tF.receita_hab.v)} por habitante) e ${brl(tF.despesa.v)} de despesa orçamentária liquidada. ${frase(tF.iptu_iss_rec, { nome: "a participação do IPTU e do ISS na receita corrente" })} ${frase(tF.dependencia, { nome: "a dependência de transferências correntes" })}`);

  // --- 5 SOCIAL -----------------------------------------------------------------------------------------------
  h1("INDICADORES SOCIAIS");
  h2("Desenvolvimento humano e assistência social");
  const tS = tabelaInd(`Desenvolvimento humano e assistência social ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["idhm", "bf_familias", "bf_repasse", "bf_hab", "cad_pessoas", "cad_pobreza"]);
  p(`${frase(tS.idhm, { nome: "o IDHM" })} O IDHM disponível por município é o de 2010, calculado com o Censo daquele ano, conforme ${C("ipea_idhm")}. ${frase(tS.cad_pobreza, { nome: "a parcela da população inscrita no CadÚnico em situação de pobreza" })}`);
  h2("Saúde");
  const tH = tabelaInd(`Indicadores de saúde ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["nascidos", "mort_inf", "leitos_hab", "uti_hab", "homicidios"],
    "Taxas de municípios pequenos variam muito de um ano para outro porque se baseiam em poucos eventos.");
  p(`${frase(tH.mort_inf, { nome: "a mortalidade infantil" })} ${frase(tH.leitos_hab, { nome: "a oferta de leitos de internação" })} ${frase(tH.homicidios, { nome: "a taxa de homicídios" })}`);
  h2("Educação");
  const tE = tabelaInd(`Indicadores de educação ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["ideb", "superior"]);
  p(`${frase(tE.ideb, { nome: "o IDEB dos anos iniciais da rede municipal" })} ${frase(tE.superior, { nome: "a parcela de adultos com ensino superior completo" })}`);

  // --- 6 INFRAESTRUTURA ---------------------------------------------------------------------------------------
  h1("INFRAESTRUTURA");
  const tI = tabelaInd(`Saneamento, conectividade e frota ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["esgoto", "lixo", "internet", "bl_hab", "fibra", "veic_hab"]);
  p(`${frase(tI.esgoto, { nome: "a parcela de domicílios ligados à rede geral de esgoto" })} ${frase(tI.lixo, { nome: "a cobertura da coleta de lixo" })} ${frase(tI.bl_hab, { nome: "a densidade de acessos de banda larga fixa" })}`);

  // --- 7 MEIO AMBIENTE ----------------------------------------------------------------------------------------
  h1("MEIO AMBIENTE");
  const tA = tabelaInd(`Indicadores ambientais ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`, ["prodes_acum", "prodes_area", "prodes_ano", "deter", "focos", "focos_km2", "ti", "uc"],
    "PRODES e DETER cobrem apenas os biomas Amazônia e Cerrado; fora deles, o dado não se aplica.");
  p(`${tA.prodes_acum.v == null ? `${cap(oEnt)} não tem área nos biomas monitorados pelo PRODES (Amazônia e Cerrado). ` : `${frase(tA.prodes_area, { nome: "o desmatamento acumulado mapeado pelo PRODES em relação à área" })} `}${frase(tA.focos_km2, { nome: "a densidade de focos de queimadas" })} ${frase(tA.uc, { nome: "a parcela da área em unidades de conservação (sem APAs)" })}`);

  // --- 8 SÍNTESE ----------------------------------------------------------------------------------------------
  h1("SÍNTESE COMPARATIVA");
  const comDir = todos.filter((c) => c.ind.melhor && c.pct != null && c.v != null);
  const fav = (c) => (c.ind.melhor === "alto" ? c.pct : 100 - c.pct);
  if (isM) {
    const acima = comDir.filter((c) => c.medUf != null && (c.ind.melhor === "alto" ? c.v > c.medUf : c.v < c.medUf));
    p(`O PIB per capita ${doEnt} está no percentil ${num(Math.round(100 * serEnt.pct_br))} nacional e na ${ord(serEnt.rank_uf)} posição ${emUF(uf)}.${g1023 != null ? ` A taxa média de variação real do PIB entre 2010 e ${ano} (${num(100 * g1023, 2)}% ao ano) está no percentil ${num(Math.round(100 * serEnt.cresc_pct_br))} nacional.` : ""}`);
    p(`Dos ${comDir.length} indicadores deste relatório para os quais se adotou uma direção de comparação (Apêndice A), ${oEnt} fica do lado mais favorável da mediana dos municípios ${deUF(uf)} em ${acima.length}.`);
  } else {
    const acima = comDir.filter((c) => c.br != null && (c.ind.melhor === "alto" ? c.v > c.br : c.v < c.br));
    p(`O PIB per capita ${doEnt} é o ${om(ufDoc.estado.rank_pibpc, "o")}maior entre as 27 UFs, e a taxa média de variação real do PIB entre 2010 e ${ano} (${num(100 * g1023, 2)}% ao ano) é a ${om(ufDoc.estado.cresc_rank)}maior.`);
    p(`Dos ${comDir.length} indicadores deste relatório para os quais se adotou uma direção de comparação (Apêndice A), ${oEnt} fica do lado mais favorável do valor do Brasil em ${acima.length}.`);
  }
  const lado = (c) => (isM ? `percentil ${num(Math.round(c.pct))}` : `${ord(c.pos.pos)} de 27`);
  const topo = comDir.filter((c) => fav(c) >= 75).sort((a, b) => fav(b) - fav(a));
  const base = comDir.filter((c) => fav(c) <= 25).sort((a, b) => fav(a) - fav(b));
  const lst = (cs) => cs.map((c) => `${lc(c.ind.rot.replace(/ \(.*\)$/, ""))} (${lado(c)}${c.ind.melhor === "baixo" ? "; valor baixo é favorável" : ""})`).join("; ");
  const grupo = isM ? "dos municípios brasileiros" : "das UFs";
  p(topo.length ? `Está entre os 25% ${grupo} com situação mais favorável em: ${lst(topo)}.` : `Não há indicador em que esteja entre os 25% ${grupo} com situação mais favorável.`);
  p(base.length ? `Está entre os 25% ${grupo} com situação menos favorável em: ${lst(base)}.` : `Não há indicador em que esteja entre os 25% ${grupo} com situação menos favorável.`);
  const sel = ["vinculos_hab", "rend_trab", "desocupacao", "iptu_iss_rec", "dependencia", "mort_inf", "ideb", "esgoto", "internet", "lixo", "cad_pobreza", "homicidios"]
    .map((k) => todos.find((c) => c.key === k)).filter((c) => c && c.pct != null);
  blocos.push({
    t: "fig", kind: "pct", titulo: `${isM ? "Percentil no Brasil" : "Percentil entre as 27 UFs"} de indicadores selecionados ${isM ? `de ${r0.name} (${uf})` : deUF(uf)}`,
    itens: [{ nome: "PIB per capita (2023)", pct: isM ? 100 * serEnt.pct_br : (100 * (28 - ufDoc.estado.rank_pibpc)) / 27, melhor: "alto" }, ...sel.map((c) => ({ nome: `${c.ind.rot.replace(/ \(.*\)$/, "")} (${c.ind.ano})`, pct: c.pct, melhor: c.ind.melhor }))].filter((x) => x.pct != null),
    fonte: fonte(sel.flatMap((c) => c.ind.src).concat("ibge_pib_serie")),
    nota: "Percentil: percentual das unidades com valor menor ou igual. Barras escuras: indicadores em que valor alto é considerado favorável; claras: valor baixo é favorável.",
  });

  // --- 9 CONSIDERAÇÕES FINAIS ---------------------------------------------------------------------------------
  h1("CONSIDERAÇÕES FINAIS");
  p(`O relatório reuniu ${todos.length + 3} indicadores ${doEnt}, de ${refs.lista.length - 1} referências de dados oficiais, com as respectivas posições ${isM ? "entre os municípios da UF e do Brasil" : "entre as UFs"}. Os números refletem as edições mais recentes disponíveis em cada fonte, que têm anos de referência diferentes (de 2010, no IDHM, a 2026, no CAGED e no comércio exterior); por isso, comparações entre indicadores de anos distintos devem ser feitas com cautela.`);
  p(`Por ser descritivo, o documento não explica as causas das diferenças observadas nem projeta valores futuros. As posições e percentis dependem do conjunto de municípios com dado em cada fonte e mudam a cada nova edição. Recomenda-se consultar as fontes originais, indicadas nas Referências, antes de usar os números em decisões.`);

  // --- referências e apêndice ---------------------------------------------------------------------------------
  const apendice = Object.entries(IND).filter(([k]) => todos.some((c) => c.key === k)).map(([k, ind]) => {
    const f = ind.tipo === "soma" ? "valor publicado (agregados: soma)" : ind.tipo === "mediana" ? "valor publicado (agregados: mediana dos municípios)" : ind.tipo === "pond" ? "valor publicado (agregados: média ponderada pela população)" : `numerador ÷ denominador${ind.k && ind.k !== 1 ? ` × ${num(ind.k)}` : ""} (agregados: soma dos numeradores ÷ soma dos denominadores)`;
    return [ind.rot, f, ind.melhor === "alto" ? "maior" : ind.melhor === "baixo" ? "menor" : "–", ind.src.map((s) => refs.cite(s)).join("; ")];
  });

  const titulo = "Relatório econômico " + (isM ? "municipal" : "estadual");
  const resumo = `Este relatório técnico descreve, com dados públicos oficiais, a economia e as condições sociais ${doEnt}${isM ? ` (${uf})` : ""}. Em ${ano}, o PIB foi de ${brl(pib23)}${isM ? `, ${pct1(shareUf)} do PIB ${doEst}` : `, ${pct1(shareBr)} do PIB do Brasil`}, e o PIB per capita, de R$ ${num(isM ? serEnt.pibpc23 : ufDoc.estado.pibpc23)}, ${isM ? `no percentil ${num(Math.round(100 * serEnt.pct_br))} nacional` : `o ${om(ufDoc.estado.rank_pibpc, "o")}maior entre as 27 UFs`}. ${g1023 != null ? `Entre 2010 e ${ano}, o PIB real variou ${num(100 * g1023, 2)}% ao ano, em média. ` : ""}${sE ? `Em ${sy}, ${{ agro: "a agropecuária", industria: "a indústria", servicos: "o setor de serviços (exceto administração pública)", adm_publica: "a administração pública" }[SET.slice().sort((a, b) => sE[b[0]] - sE[a[0]])[0][0]]} respondia pela maior parcela do valor adicionado (${pct1(Math.max(...Object.values(sE)))}). ` : ""}O documento apresenta ainda indicadores de mercado de trabalho formal, comércio exterior, finanças ${isM ? "municipais" : "das prefeituras"}, assistência social, saúde, educação, infraestrutura e meio ambiente, sempre comparados ${isM ? `à mediana dos municípios ${deUF(uf)} e do Brasil` : "ao Brasil e às demais UFs"}. A análise é exclusivamente descritiva, com totais, razões, medianas e percentis, sem projeções nem inferência.`;
  return {
    meta: { titulo, nome: nomeEnt, onde: ondeEnt, uf, ufNome: UF_NOME[uf], regiao: reg, isM, geoid: isM ? r0.geoid : uf, hoje },
    resumo, palavras: ["Economia regional", "Indicadores socioeconômicos", "Produto Interno Bruto", isM ? "Municípios" : "Unidades da Federação", nomeEnt],
    blocos, refs, apendice, siglas: SIGLAS,
  };
}

function lc(s) { return s && !(s.length > 1 && s[1] === s[1].toUpperCase() && /[A-Z]/.test(s[1])) ? s[0].toLowerCase() + s.slice(1) : s; }
function om(n, g = "a") { return n === 1 ? "" : `${ord(n, g)} `; }
function cap(s) { return s ? s[0].toUpperCase() + s.slice(1) : s; }
