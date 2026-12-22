// Indicadores do relatório: cada um é uma razão Σnum ÷ Σden × k calculada da mesma forma para o município, para a
// UF, para a região e para o Brasil (agregados = soma dos municípios, não média de razões). Índices sem base aditiva
// (IDHM, IDEB) usam a mediana dos municípios; parcelas medidas sobre a população usam média ponderada pela população.
// Tudo vem de data/counties.json; "src" aponta ids de data/sources.json (viram referências ABNT).
//
// tipo: "razao" (Σnum/Σden·k), "soma" (Σnum), "mediana" (mediana dos valores municipais), "pond" (Σ(v·pop)/Σpop)
// fmt: int | dec1 | dec2 | dec3 | pct | brl | brl_mi | usd_mi | km2 | txt
// melhor: "alto" | "baixo" | null (só para a síntese; a tabela apenas informa a posição)

const g = (r, k) => (r[k] == null || r[k] === "" ? null : r[k]);
const pop = (r) => g(r, "population");

export const IND = {
  // --- identificação -------------------------------------------------------------------------------------------
  populacao: { rot: "População estimada", un: "habitantes", ano: "2026", fmt: "int", tipo: "soma", num: pop, src: ["ibge_censo2022"] },
  pop_censo: { rot: "População recenseada", un: "habitantes", ano: "2022", fmt: "int", tipo: "soma", num: (r) => g(r, "pop_censo2022"), src: ["ibge_censo2022"] },
  area: { rot: "Área territorial", un: "km²", ano: "2025", fmt: "km2", tipo: "soma", num: (r) => g(r, "land_km2"), src: ["ibge_malha"] },
  densidade: { rot: "Densidade demográfica", un: "hab./km²", ano: "2026", fmt: "dec1", tipo: "razao", num: pop, den: (r) => g(r, "land_km2"), k: 1, src: ["ibge_censo2022", "ibge_malha"] },
  idosos: { rot: "População com 65 anos ou mais", un: "% da população", ano: "2025", fmt: "pct", tipo: "pond", num: (r) => g(r, "idosos_65_2025"), src: ["ibge_pop_idade"] },
  eleitores: { rot: "Eleitorado", un: "eleitores", ano: "jun./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "eleitores_2026"), src: ["tse_eleitorado"] },

  // --- mercado de trabalho ------------------------------------------------------------------------------------
  vinculos: { rot: "Vínculos formais ativos em 31/12", un: "vínculos", ano: "2025", fmt: "int", tipo: "soma", num: (r) => g(r, "vinculos_rais_2025"), src: ["rais_2025"] },
  vinculos_hab: { rot: "Vínculos formais por 100 habitantes", un: "por 100 hab.", ano: "2025", fmt: "dec1", tipo: "razao", num: (r) => g(r, "vinculos_rais_2025"), den: pop, k: 100, melhor: "alto", src: ["rais_2025", "ibge_censo2022"] },
  admissoes: { rot: "Admissões (Novo CAGED)", un: "admissões", ano: "jan.–out./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "caged_admissoes_2026"), src: ["mte_caged"] },
  desligamentos: { rot: "Desligamentos (Novo CAGED)", un: "desligamentos", ano: "jan.–out./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "caged_desligamentos_2026"), src: ["mte_caged"] },
  saldo: { rot: "Saldo de empregos formais (Novo CAGED)", un: "postos", ano: "jan.–out./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "caged_saldo_2026"), src: ["mte_caged"] },
  saldo_rel: { rot: "Saldo do CAGED em relação ao estoque da RAIS", un: "% dos vínculos", ano: "2026/2025", fmt: "pct", tipo: "razao", num: (r) => g(r, "caged_saldo_2026"), den: (r) => g(r, "vinculos_rais_2025"), k: 1, melhor: "alto", src: ["mte_caged", "rais_2025"] },
  desocupacao: { rot: "Taxa de desocupação (Censo)", un: "% da força de trabalho", ano: "2022", fmt: "pct", tipo: "pond", num: (r) => g(r, "unemployment"), melhor: "baixo", src: ["ibge_censo2022"] },
  rend_trab: { rot: "Rendimento médio mensal do trabalho (Censo)", un: "R$ correntes por mês", ano: "2022", fmt: "brl", tipo: "pond", num: (r) => g(r, "work_income"), melhor: "alto", src: ["ibge_censo2022"] },

  // --- comércio exterior --------------------------------------------------------------------------------------
  exp25: { rot: "Exportações", un: "US$ milhões FOB", ano: "2025", fmt: "usd_mi", tipo: "soma", num: (r) => g(r, "exportacoes_2025"), src: ["mdic_comexstat"] },
  imp25: { rot: "Importações", un: "US$ milhões FOB", ano: "2025", fmt: "usd_mi", tipo: "soma", num: (r) => g(r, "importacoes_2025"), src: ["mdic_comexstat"] },
  exp26: { rot: "Exportações", un: "US$ milhões FOB", ano: "jan.–nov./2026", fmt: "usd_mi", tipo: "soma", num: (r) => g(r, "exportacoes_2026"), src: ["mdic_comexstat"] },
  imp26: { rot: "Importações", un: "US$ milhões FOB", ano: "jan.–nov./2026", fmt: "usd_mi", tipo: "soma", num: (r) => g(r, "importacoes_2026"), src: ["mdic_comexstat"] },
  exp_hab: { rot: "Exportações por habitante", un: "US$ por hab.", ano: "2025", fmt: "int", tipo: "razao", num: (r) => g(r, "exportacoes_2025"), den: pop, k: 1, src: ["mdic_comexstat", "ibge_censo2022"] },

  // --- finanças municipais ------------------------------------------------------------------------------------
  receita: { rot: "Receita corrente líquida de deduções", un: "R$ milhões", ano: "2025", fmt: "brl_mi", tipo: "soma", num: (r) => g(r, "receita_corrente"), src: ["stn_siconfi"] },
  despesa: { rot: "Despesa orçamentária liquidada", un: "R$ milhões", ano: "2025", fmt: "brl_mi", tipo: "soma", num: (r) => g(r, "despesa_prefeitura"), src: ["stn_siconfi"] },
  receita_hab: { rot: "Receita corrente por habitante", un: "R$ por hab.", ano: "2025", fmt: "brl", tipo: "razao", num: (r) => (g(r, "receita_corrente_pc") == null ? null : g(r, "receita_corrente_pc") * pop(r)), den: (r) => (g(r, "receita_corrente_pc") == null ? null : pop(r)), k: 1, src: ["stn_siconfi_receitas"] },
  iptu_iss: { rot: "Arrecadação de IPTU e ISS", un: "R$ milhões", ano: "2025", fmt: "brl_mi", tipo: "soma", num: (r) => g(r, "iptu_iss"), src: ["stn_siconfi"] },
  iptu_iss_rec: { rot: "IPTU e ISS sobre a receita corrente", un: "%", ano: "2025", fmt: "pct", tipo: "razao", num: (r) => g(r, "iptu_iss"), den: (r) => g(r, "receita_corrente"), k: 1, melhor: "alto", src: ["stn_siconfi"] },
  dependencia: { rot: "Dependência de transferências correntes", un: "% da receita corrente bruta", ano: "2025", fmt: "pct", tipo: "razao", num: (r) => (g(r, "dependencia_transferencias") == null || g(r, "receita_corrente") == null ? null : r.dependencia_transferencias * r.receita_corrente), den: (r) => (g(r, "dependencia_transferencias") == null ? null : g(r, "receita_corrente")), k: 1, melhor: "baixo", src: ["stn_siconfi"] },

  // --- social -------------------------------------------------------------------------------------------------
  idhm: { rot: "IDHM", un: "índice (0 a 1)", ano: "2010", fmt: "dec3", tipo: "mediana", num: (r) => g(r, "idhm"), melhor: "alto", src: ["ipea_idhm"] },
  bf_familias: { rot: "Famílias beneficiárias do Bolsa Família", un: "famílias", ano: "dez./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "bf_familias"), src: ["mds_bolsa_familia"] },
  bf_repasse: { rot: "Repasse mensal do Bolsa Família", un: "R$ milhões", ano: "dez./2026", fmt: "brl_mi", tipo: "soma", num: (r) => g(r, "bf_repasse"), src: ["mds_bolsa_familia"] },
  bf_hab: { rot: "Famílias no Bolsa Família por mil habitantes", un: "por mil hab.", ano: "dez./2026", fmt: "dec1", tipo: "razao", num: (r) => g(r, "bf_familias"), den: pop, k: 1000, src: ["mds_bolsa_familia", "ibge_censo2022"] },
  cad_pessoas: { rot: "Pessoas inscritas no CadÚnico", un: "pessoas", ano: "dez./2026", fmt: "int", tipo: "soma", num: (r) => g(r, "cadunico_pessoas"), src: ["mds_cadunico"] },
  cad_pobreza: { rot: "Pessoas do CadÚnico em pobreza (renda até R$ 218)", un: "% da população", ano: "dez./2026", fmt: "pct", tipo: "razao", num: (r) => g(r, "cadunico_pessoas_pobreza"), den: pop, k: 1, melhor: "baixo", src: ["mds_cadunico", "ibge_censo2022"] },
  ideb: { rot: "IDEB, anos iniciais, rede municipal", un: "índice (0 a 10)", ano: "2023", fmt: "dec1", tipo: "mediana", num: (r) => g(r, "ideb_2023"), melhor: "alto", src: ["inep_ideb"] },
  superior: { rot: "Pessoas de 18 anos ou mais com ensino superior completo (Censo)", un: "% das pessoas de 18 anos ou mais", ano: "2022", fmt: "pct", tipo: "pond", num: (r) => g(r, "bachelors"), melhor: "alto", src: ["ibge_censo2022"] },
  nascidos: { rot: "Nascidos vivos", un: "nascidos", ano: "2025", fmt: "int", tipo: "soma", num: (r) => g(r, "nascidos_2025"), src: ["sinasc_nascidos"] },
  mort_inf: { rot: "Mortalidade infantil", un: "óbitos < 1 ano por mil nascidos vivos", ano: "2025", fmt: "dec1", tipo: "razao", num: (r) => (g(r, "nascidos_2025") ? g(r, "obitos_infantis_2025") ?? 0 : null), den: (r) => g(r, "nascidos_2025"), k: 1000, melhor: "baixo", src: ["sim_obitos", "sinasc_nascidos"] },
  leitos_hab: { rot: "Leitos de internação por mil habitantes", un: "por mil hab.", ano: "abr./2025", fmt: "dec2", tipo: "razao", num: (r) => g(r, "leitos_hosp") ?? 0, den: pop, k: 1000, melhor: "alto", src: ["cnes_leitos", "ibge_censo2022"] },
  uti_hab: { rot: "Leitos de UTI por 100 mil habitantes", un: "por 100 mil hab.", ano: "abr./2025", fmt: "dec1", tipo: "razao", num: (r) => g(r, "leitos_uti") ?? 0, den: pop, k: 1e5, melhor: "alto", src: ["cnes_leitos", "ibge_censo2022"] },
  homicidios: { rot: "Homicídios por 100 mil habitantes", un: "por 100 mil hab.", ano: "2025", fmt: "dec1", tipo: "razao", num: (r) => (g(r, "obitos_2025") == null ? null : g(r, "homicidios_2025") ?? 0), den: pop, k: 1e5, melhor: "baixo", src: ["sim_obitos", "ibge_censo2022"] },

  // --- infraestrutura -----------------------------------------------------------------------------------------
  esgoto: { rot: "Domicílios com esgoto por rede geral (Censo)", un: "% dos domicílios", ano: "2022", fmt: "pct", tipo: "pond", num: (r) => g(r, "sewer"), melhor: "alto", src: ["ibge_censo2022"] },
  internet: { rot: "Moradores de 10 anos ou mais com internet em casa (Censo)", un: "% dos moradores de 10 anos ou mais", ano: "2022", fmt: "pct", tipo: "pond", num: (r) => g(r, "broadband"), melhor: "alto", src: ["ibge_censo2022"] },
  lixo: { rot: "População atendida pela coleta de lixo", un: "% da população", ano: "2024", fmt: "pct", tipo: "pond", num: (r) => g(r, "coleta_lixo_2024"), melhor: "alto", src: ["sinisa_2025"] },
  bl_hab: { rot: "Acessos de banda larga fixa por 100 habitantes", un: "por 100 hab.", ano: "out./2026", fmt: "dec1", tipo: "razao", num: (r) => g(r, "banda_larga_acessos"), den: pop, k: 100, melhor: "alto", src: ["anatel_banda_larga", "ibge_censo2022"] },
  fibra: { rot: "Participação da fibra óptica na banda larga fixa", un: "% dos acessos", ano: "out./2026", fmt: "pct", tipo: "razao", num: (r) => g(r, "banda_larga_fibra"), den: (r) => g(r, "banda_larga_acessos"), k: 1, melhor: "alto", src: ["anatel_banda_larga"] },
  veic_hab: { rot: "Veículos por 100 habitantes", un: "por 100 hab.", ano: "out./2026", fmt: "dec1", tipo: "razao", num: (r) => g(r, "veiculos_2026"), den: pop, k: 100, src: ["senatran_frota", "ibge_censo2022"] },

  // --- meio ambiente ------------------------------------------------------------------------------------------
  prodes_acum: { rot: "Desmatamento acumulado (PRODES)", un: "km²", ano: "até 2025/2026", fmt: "km2", tipo: "soma", num: (r) => g(r, "prodes_acum"), src: ["inpe_prodes"] },
  prodes_area: { rot: "Desmatamento acumulado sobre a área", un: "% da área", ano: "até 2025/2026", fmt: "pct", tipo: "razao", num: (r) => g(r, "prodes_acum"), den: (r) => (g(r, "prodes_acum") == null ? null : g(r, "land_km2")), k: 1, melhor: "baixo", src: ["inpe_prodes", "ibge_malha"] },
  prodes_ano: { rot: "Desmatamento no último ano PRODES", un: "km²", ano: "2025/2026", fmt: "dec1", tipo: "soma", num: (r) => g(r, "prodes_ultimo_ano"), src: ["inpe_prodes"] },
  deter: { rot: "Alertas de desmatamento (DETER)", un: "km²", ano: "2026", fmt: "dec1", tipo: "soma", num: (r) => g(r, "deter_2026_km2"), src: ["inpe_deter"] },
  focos: { rot: "Focos de queimadas", un: "focos", ano: "2026", fmt: "int", tipo: "soma", num: (r) => g(r, "focos_2026"), src: ["inpe_queimadas"] },
  focos_km2: { rot: "Focos de queimadas por mil km²", un: "por mil km²", ano: "2026", fmt: "dec1", tipo: "razao", num: (r) => g(r, "focos_2026") ?? 0, den: (r) => g(r, "land_km2"), k: 1000, melhor: "baixo", src: ["inpe_queimadas", "ibge_malha"] },
  ti: { rot: "Terras indígenas sobre a área", un: "% da área", ano: "2026", fmt: "pct", tipo: "razao", num: (r) => g(r, "ti_km2") ?? 0, den: (r) => g(r, "land_km2"), k: 1, src: ["funai_ti", "ibge_malha"] },
  uc: { rot: "Unidades de conservação (sem APA) sobre a área", un: "% da área", ano: "2026", fmt: "pct", tipo: "razao", num: (r) => g(r, "uc_km2") ?? 0, den: (r) => g(r, "land_km2"), k: 1, src: ["mma_cnuc", "ibge_malha"] },
};

/** Valor do indicador numa linha (município). */
export function valor(ind, r) {
  if (ind.tipo === "soma" || ind.tipo === "mediana" || ind.tipo === "pond") {
    const v = ind.num(r);
    return v == null || !Number.isFinite(+v) ? null : +v;
  }
  const n = ind.num(r), d = ind.den(r);
  if (n == null || d == null || !(d > 0)) return null;
  return (n / d) * (ind.k ?? 1);
}

/** Valor agregado de um conjunto de municípios (UF, região, Brasil). */
export function agregado(ind, rows) {
  if (ind.tipo === "soma") {
    let s = 0, n = 0;
    for (const r of rows) { const v = ind.num(r); if (v != null && Number.isFinite(+v)) { s += +v; n++; } }
    return n ? s : null;
  }
  if (ind.tipo === "mediana") {
    const v = rows.map((r) => ind.num(r)).filter((x) => x != null && Number.isFinite(+x)).map(Number).sort((a, b) => a - b);
    if (!v.length) return null;
    const m = v.length >> 1;
    return v.length % 2 ? v[m] : (v[m - 1] + v[m]) / 2;
  }
  if (ind.tipo === "pond") {
    let s = 0, w = 0;
    for (const r of rows) { const v = ind.num(r), p = pop(r); if (v != null && p > 0) { s += v * p; w += p; } }
    return w ? s / w : null;
  }
  let sn = 0, sd = 0, n = 0;
  for (const r of rows) {
    const a = ind.num(r), b = ind.den(r);
    if (a == null || b == null || !(b > 0)) continue;
    sn += +a; sd += +b; n++;
  }
  return n && sd > 0 ? (sn / sd) * (ind.k ?? 1) : null;
}

/** Posição (1 = maior) e percentil (% de unidades com valor ≤ x) entre os valores de `pool`. */
export function posicao(x, pool) {
  if (x == null) return null;
  const v = pool.filter((p) => p != null && Number.isFinite(p));
  let maior = 0, menorIgual = 0;
  for (const p of v) { if (p > x) maior++; if (p <= x) menorIgual++; }
  return { pos: maior + 1, n: v.length, pct: (100 * menorIgual) / v.length };
}

// --- formatação (pt-BR) ---------------------------------------------------------------------------------------
const nf = (d) => new Intl.NumberFormat("pt-BR", { minimumFractionDigits: d, maximumFractionDigits: d });
const F = { 0: nf(0), 1: nf(1), 2: nf(2), 3: nf(3) };
export const num = (v, d = 0) => (v == null || !Number.isFinite(v) ? "–" : F[d].format(v));
export function fmt(ind, v) {
  if (v == null || !Number.isFinite(v)) return "–";
  switch (ind.fmt) {
    case "int": return num(v, 0);
    case "dec1": return num(v, 1);
    case "dec2": return num(v, 2);
    case "dec3": return num(v, 3);
    case "pct": return num(v * 100, Math.abs(v) < 0.001 && v !== 0 ? 2 : 1);
    case "brl": return num(v, 0);
    case "brl_mi": case "usd_mi": return num(v / 1e6, 1);
    case "km2": return num(v, v < 100 ? 1 : 0);
    default: return String(v);
  }
}
/** Unidade para o cabeçalho/linha da tabela (padrão IBGE: unidade entre parênteses na linha). */
export function unidade(ind) {
  return ind.fmt === "pct" ? "%" : ind.un;
}
