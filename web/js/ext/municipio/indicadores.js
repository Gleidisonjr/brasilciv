// Quais colunas de counties.json entram em cada seção da página do município, e o que se diz de cada uma. As colunas
// não listadas em "principais" vão sozinhas para "Mais indicadores" da seção da sua fonte (POR_FONTE); uma coluna nova,
// de fonte desconhecida, cai em "Economia". Nada aqui traz valores: rótulos, unidades e fontes vêm do arquivo.

export const SECOES = [
  { id: "resumo", nome: "Resumo", ic: "l-developed" },
  { id: "economia", nome: "Economia", ic: "g-prosperity", painel: ["regional", "Regional"], metodologia: "regional",
    principais: ["gdp", "income", "services_share", "industry_share", "government_share", "agro_share"] },
  { id: "trabalho", nome: "Trabalho", ic: "i-construction", painel: ["trabalho", "Trabalho"], metodologia: "trabalho",
    principais: ["vinculos_rais_2025", "rais_rem_media_2025", "rais_rem_mediana_2025", "caged_saldo_2026", "work_income", "unemployment", "rais_razao_mulheres_homens", "rais_razao_negros_brancos", "censo_nao_contrib_prev", "especializacao_principal_2025"] },
  { id: "financas", nome: "Finanças", ic: "d-commercial-hub", painel: ["receitas", "Receitas"], painel2: ["gasto", "Gasto"], metodologia: "receitas",
    principais: ["receita_corrente", "receita_corrente_pc", "receita_propria_pc", "dependencia_transferencias", "receita_iss_icms_pct", "receita_fpm_pct", "despesa_prefeitura", "gasto_educ_hab", "gasto_saude_hab"] },
  { id: "agro", nome: "Agro", ic: "i-agriculture", painel: ["agro", "Agro"], metodologia: "agro",
    principais: ["vpa_2025", "vpa_pib_2023", "area_lavouras_2025", "credito_rural_2025", "credito_pronaf_2025", "bovinos_2025", "psr_subvencao_2025"] },
  { id: "comercio", nome: "Comércio exterior", ic: "t-trade", painel: ["comex", "Comércio exterior"], metodologia: "comex",
    principais: ["exportacoes_2026", "importacoes_2026", "comex_exp_cresc_pct", "comex_n_destinos", "comex_maior_destino", "comex_china_pct", "comex_hhi_destinos", "exportacao_principal"] },
  { id: "populacao", nome: "População", ic: "people", painel: ["demografia", "População"], metodologia: "demografia",
    principais: ["population", "pop_censo2022", "cresc_pop_2010_2022", "density", "envelhecimento_2022", "dependencia_2022", "taxa_imigracao_2022", "origem_principal_2022"] },
  { id: "social", nome: "Social e saúde", ic: "i-health",
    principais: ["idhm", "bf_familias", "cadunico_pessoas_pobreza", "inss_benef_100hab_2025", "inss_pct_pib", "mortalidade_infantil_2025", "leitos_hosp", "leitos_uti", "homicidios_2025", "obitos_transito_2025", "dengue_2026"] },
  { id: "educacao", nome: "Educação", ic: "i-education", painel: ["gasto", "Gasto"], metodologia: "gasto",
    principais: ["ideb_2023", "bachelors", "matriculas_municipais_2025", "gasto_educ_aluno", "gasto_pct_educ"] },
  { id: "moradia", nome: "Moradia e serviços", ic: "l-home", painel: ["moradia", "Moradia"], metodologia: "moradia",
    principais: ["domicilios_2022", "moradores_domicilio_2022", "pct_alugado_2022", "sewer", "broadband", "coleta_lixo_2024", "mcmv_uh_2009_2026", "fipezap_venda_m2", "fipezap_aluguel_m2"] },
  { id: "ambiente", nome: "Ambiente e clima", ic: "g-hazards", tema: ["ambiente", "clima"],
    principais: ["land_km2", "forest", "prodes_acum", "focos_2026", "chuva_anomalia_2026", "temp_anomalia_2026", "desastres_registros", "risco_pct_mapeadas", "adapta_estresse_hidrico", "uc_km2"] },
  { id: "energia", nome: "Energia", ic: "i-utilities", tema: ["energia"],
    principais: ["gd_kw", "gd_kw_por_mil_hab", "gd_crescimento", "tarifa_residencial", "distribuidora", "consumo_uf_mwh_hab", "consumo_uf_residencial_kwh_mes"] },
];

const POR_FONTE = {
  economia: ["ibge_pib"], trabalho: ["rais", "rais_2025", "rais_2025_micro", "mte_caged", "mte_rais_microdados", "ibge_censo2022_previdencia"],
  financas: ["stn_siconfi", "stn_siconfi_receitas", "stn_siconfi_funcao"], agro: ["ibge_ppm", "ibge_pevs", "ibge_vpa", "bcb_sicor", "mapa_psr", "cgu_garantia_safra"],
  comercio: ["mdic_comexstat", "mdic_comexstat_destinos"],
  populacao: ["ibge_censo2022", "ibge_censo2022_idade", "ibge_censo2022_migracao", "ibge_censo2010", "ibge_pop_idade", "tse_eleitorado", "sinasc_2024"],
  social: ["ipea_idhm", "mds_bolsa_familia", "mds_cadunico", "mps_inss_municipios", "cnes_leitos", "sim_obitos", "sinasc_nascidos", "sinan_dengue"],
  educacao: ["inep_ideb", "inep_censo_escolar"],
  moradia: ["ibge_censo2022_domicilios", "fjp_deficit_2010", "fipezap", "mcid_mcmv_subsidiado", "mcid_mcmv_fgts", "sinisa_2025", "senatran_frota", "anatel_banda_larga"],
  ambiente: ["modis_igbp", "ibge_malha", "inpe_prodes", "inpe_deter", "inpe_queimadas", "funai_ti", "mma_cnuc", "midr_atlas", "ibge_risco", "casacivil_suscetiveis", "cemaden_lista", "adaptabrasil", "chirps", "noaa_cpc"],
  energia: ["aneel_gd", "aneel_tarifas", "epe_consumo"],
};
const FONTE_SECAO = new Map(Object.entries(POR_FONTE).flatMap(([s, l]) => l.map((f) => [f, s])));
// Colunas que servem ao site (chaves e controle), não ao leitor.
const FORA = new Set(["geoid", "name", "state", "cbsa", "cell", "receita_dca_ano", "gasto_dca_ano", "porte_grupo", "emprego_rais_2025_microdados", "formal_jobs"]);
const PRINCIPAL = new Map(SECOES.flatMap((s) => (s.principais || []).map((k) => [k, s.id])));
const SECAO_FIXA = { gasto_educacao_2025: "educacao", gasto_pct_saude: "financas" };

/** Colunas da seção: {principais, outras}, só as que existem no arquivo. */
export function camposDa(secao, model) {
  const porChave = new Map(model.fields.map((f) => [f.key, f]));
  const principais = (secao.principais || []).map((k) => porChave.get(k)).filter(Boolean);
  const outras = model.fields.filter((f) => !FORA.has(f.key) && !PRINCIPAL.has(f.key)
    && (SECAO_FIXA[f.key] || FONTE_SECAO.get(f.source) || "economia") === secao.id);
  return { principais, outras };
}

// Contas do projeto (razões, parcelas, índices). O resto é número publicado pela fonte. Se a coluna trouxer "tipo" no
// arquivo, vale o do arquivo.
const CALCULO = /^(density|.*_share|forest|crop|pasture|developed|unemployment|bachelors|broadband|sewer|idosos_65_.*|fecundidade_.*|mortalidade_.*|dependencia_.*|receita_(iss|icms|iss_icms|fpm)_pct|receita_.*_pc|gasto_(educ|saude)_(hab|aluno)|gasto_pct_.*|desastres_prejuizo_hab|risco_pct_.*|prodes_.*|ti_km2|uc_.*|chuva_.*|temp_.*|gd_crescimento|gd_kw_por_mil_hab|consumo_uf_.*|comex_.*|pct_.*|moradores_domicilio_.*|envelhecimento_.*|cresc_.*|taxa_.*|origem_principal_.*|inss_(benef_100hab|valor_hab|pct_pib).*|rais_.*|censo_nao_contrib.*|vpa_.*|especializac.*|ql_max.*|n_setores.*|hhi_.*|entropia_.*|ss_.*|mcmv_uh_.*|iptu_iss|perfil|exportacao_principal|caged_saldo.*)$/;
export const tipoDe = (f) => (f.tipo ? (/calc/.test(f.tipo) ? "calculo" : "oficial") : CALCULO.test(f.key) ? "calculo" : "oficial");

const ANO = { ibge_malha: "2025", modis_igbp: "2019", ipea_idhm: "2010" };
/** Nome sem o parêntese final e o período do número: "PIB 2023" → ["PIB", "2023"]. */
export function nomeEAno(f, fonte) {
  let nome = String(f.label || f.key), ano = "";
  const par = /^(.*?)\s*\(([^()]*)\)\s*$/.exec(nome);
  if (par && /\d{4}|\d{2}\/\d{2}/.test(par[2])) { nome = par[1]; ano = par[2]; }
  else {
    const fim = /^(.*?)[\s,]+((?:19|20)\d\d(?:\s*[–-]\s*(?:19|20)?\d\d)?)$/.exec(nome) || /^(.*?)\s*[—:]\s*(?:índice|classe)?\s*((?:19|20)\d\d)$/.exec(nome);
    if (fim) { nome = fim[1]; ano = fim[2]; }
  }
  if (!ano && /_share$|^perfil$/.test(f.key)) ano = "2021";
  ano = ano.replace(/,?\s*US\$/, "").replace(/,?\s*%$/, "").trim();
  return [nome, ano || ANO[f.source] || (/^\D*(?:19|20)\d\d\D*$/.test(fonte?.vintage || "") ? /(?:19|20)\d\d/.exec(fonte.vintage)[0] : fonte?.vintage || "")];
}

// Por que um número não existe para este município (por fonte).
const PORQUE = {
  fipezap: "o Índice FipeZAP só acompanha dezenas de cidades grandes",
  mdic_comexstat: "nenhuma empresa com domicílio fiscal aqui registrou operação no período",
  mdic_comexstat_destinos: "sem exportação registrada no período, não há destinos a contar",
  stn_siconfi: "a prefeitura não entregou essa declaração ao Tesouro", stn_siconfi_receitas: "a prefeitura não entregou essa declaração ao Tesouro",
  stn_siconfi_funcao: "a prefeitura não entregou essa declaração ao Tesouro",
  ibge_ppm: "o IBGE não registrou produção", ibge_pevs: "o IBGE não registrou produção", ibge_vpa: "o IBGE não registrou produção",
  bcb_sicor: "nenhum contrato registrado no município", mapa_psr: "nenhuma apólice com subvenção", cgu_garantia_safra: "o programa atende só o Semiárido",
  rais_2025_micro: "há poucos vínculos em algum grupo para publicar a média", mte_rais_microdados: "nenhum setor passa do mínimo de vínculos",
  ibge_risco: "o município não entrou no levantamento de áreas de risco", casacivil_suscetiveis: "o município não está na lista federal",
  cemaden_lista: "o Cemaden não monitora o município", midr_atlas: "sem ocorrência informada à Defesa Civil",
  inep_ideb: "a rede municipal não teve nota divulgada", inpe_prodes: "fora da área medida (Amazônia e Cerrado)", inpe_deter: "nenhum alerta na área medida (Amazônia e Cerrado)",
  funai_ti: "não há terra indígena no município", mma_cnuc: "não há unidade de conservação cadastrada", mcid_mcmv_subsidiado: "nenhuma unidade contratada", mcid_mcmv_fgts: "nenhuma unidade contratada",
  fjp_deficit_2010: "o município não existia ou não foi publicado em 2010", ibge_censo2010: "o município não existia no Censo 2010", ibge_pib: "o município foi instalado depois do último PIB municipal",
  cnes_leitos: "nenhum leito cadastrado", sinisa_2025: "a prefeitura não respondeu ao SINISA",
};
export const porque = (f) => PORQUE[f.source] || "a fonte não traz esse número para o município";

// --- frases do resumo --------------------------------------------------------------------------------------------------
// Uma frase por indicador, montada por regra fixa: entra o que fica mais longe do meio da lista dos municípios do Brasil,
// no máximo um por tema. Mesmos dados, mesmo texto. Só diz a posição; não explica nem avalia.
const SUJEITOS = [
  ["income", "economia", "O PIB per capita"], ["vpa_pib_2023", "agro", "O valor da produção agropecuária em relação ao PIB"],
  ["work_income", "renda", "O rendimento médio do trabalho"], ["rais_rem_mediana_2025", "renda", "A remuneração mediana do emprego formal"],
  ["unemployment", "trabalho", "A desocupação"], ["censo_nao_contrib_prev", "trabalho", "A parcela de ocupados sem previdência"],
  ["bachelors", "educacao", "A parcela de adultos com ensino superior"], ["ideb_2023", "educacao", "A nota do IDEB dos anos iniciais"],
  ["idhm", "social", "O IDHM"], ["inss_pct_pib", "social", "O valor pago pelo INSS em relação ao PIB"],
  ["sewer", "servicos", "A parcela de casas com esgoto por rede"], ["broadband", "servicos", "A parcela de casas com internet"],
  ["receita_propria_pc", "financas", "A receita própria da prefeitura por habitante"], ["dependencia_transferencias", "financas", "A dependência de transferências da prefeitura"],
  ["cresc_pop_2010_2022", "populacao", "O crescimento da população entre 2010 e 2022"], ["envelhecimento_2022", "populacao", "O índice de envelhecimento"],
  ["taxa_imigracao_2022", "populacao", "A parcela de moradores que chegaram há menos de cinco anos"], ["pct_alugado_2022", "moradia", "A parcela de casas alugadas"],
  ["gd_kw_por_mil_hab", "energia", "A potência de painéis solares e outras gerações próprias por habitante"],
];
export function frases(m, model, fmt) {
  const porChave = new Map(model.fields.map((f) => [f.key, f]));
  const c = SUJEITOS.map(([k, tema, s]) => {
    const f = porChave.get(k), r = f && model.rank(m, f);
    if (!r || r.natN < 1000) return null;
    return { tema, s, p: r.pct, fora: Math.abs(r.pct - 0.5), v: fmt(f, model.value(m, k)) };
  }).filter(Boolean).sort((a, b) => b.fora - a.fora);
  const temas = new Set(), out = [];
  for (const x of c) {
    if (temas.has(x.tema) || out.length === 3) continue;
    temas.add(x.tema);
    const alto = x.p >= 0.5, q = Math.min(99, Math.max(50, Math.floor((alto ? x.p : 1 - x.p) * 100)));
    out.push(`${x.s} (<b>${x.v}</b>) é ${alto ? "maior" : "menor"} que ${/^A /.test(x.s) ? "a" : "o"} de ${q}% dos municípios do país.`);
  }
  return out;
}
