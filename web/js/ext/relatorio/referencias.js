// Referências no padrão ABNT NBR 6023:2018 (documento on-line / base de dados) geradas a partir de data/sources.json.
// sources.json traz título, publicador, edição e URLs; aqui só se acrescenta o que a norma pede e o arquivo não tem:
// a entrada da autoria (entidade por extenso, ou jurisdição + órgão), a sigla usada na citação (NBR 10520:2023),
// o local, a editora e o ano de publicação. Ano entre colchetes = data provável (NBR 6023, 8.6.1.3): a fonte não
// informa a data de divulgação e ela foi inferida da edição dos dados.
// Saída: { cite: "IBGE (2025a)", texto: [{t, b}] } — texto em trechos para o PDF pôr o título em negrito.

const IBGE = { autor: "INSTITUTO BRASILEIRO DE GEOGRAFIA E ESTATÍSTICA (IBGE)", cite: "IBGE", local: "Rio de Janeiro", editora: "IBGE" };
const MTE = { autor: "BRASIL. Ministério do Trabalho e Emprego", cite: "Brasil", local: "Brasília, DF", editora: "MTE" };
const MDS = { autor: "BRASIL. Ministério do Desenvolvimento e Assistência Social, Família e Combate à Fome", cite: "Brasil", local: "Brasília, DF", editora: "MDS" };
const MS = { autor: "BRASIL. Ministério da Saúde", cite: "Brasil", local: "Brasília, DF", editora: "DATASUS" };
const INPE = { autor: "INSTITUTO NACIONAL DE PESQUISAS ESPACIAIS (INPE)", cite: "INPE", local: "São José dos Campos", editora: "INPE" };

// título = título da obra (em negrito); comp = complemento (edição/abrangência) depois do título.
export const META = {
  ibge_pib_serie: { ...IBGE, ano: "2025", titulo: "Produto Interno Bruto dos Municípios", comp: "Séries 2002–2009 e 2010–2023" },
  ibge_pib_setores: { ...IBGE, ano: "2025", titulo: "Produto Interno Bruto dos Municípios: tabela 5938", comp: "Sistema IBGE de Recuperação Automática (SIDRA). Anos de referência 2021 a 2023" },
  ibge_pib: { ...IBGE, ano: "2025", titulo: "Produto Interno Bruto dos Municípios 2010–2023", comp: "" },
  ibge_ipca: { ...IBGE, ano: "[2026]", titulo: "Índice Nacional de Preços ao Consumidor Amplo (IPCA): tabela 1737", comp: "Número-índice, dez. 1979 a set. 2026" },
  ibge_censo2022: { ...IBGE, ano: "[2026]", titulo: "API de dados agregados: Censo Demográfico 2022 e estimativas da população 2026", comp: "Tabelas 4714, 6579, 9517, 10061, 10201, 10264, 10281 e 6805" },
  ibge_malha: { ...IBGE, ano: "[2026]", titulo: "Malha municipal 2025", comp: "Malhas territoriais" },
  ibge_pop_idade: { ...IBGE, ano: "[2025]", titulo: "Projeções e estimativas da população por município, sexo e idade", comp: "2010–2025" },
  tse_eleitorado: { autor: "BRASIL. Tribunal Superior Eleitoral", cite: "Brasil", local: "Brasília, DF", editora: "TSE", ano: "2026", titulo: "Perfil do eleitorado atual", comp: "Junho de 2026. Portal de dados abertos do TSE" },
  rais_2025: { ...MTE, ano: "[2026]", titulo: "Relação Anual de Informações Sociais (RAIS) 2025", comp: "Vínculos ativos em 31/12/2025" },
  rais: { ...MTE, ano: "2025", titulo: "Relação Anual de Informações Sociais (RAIS) 2024", comp: "Vínculos ativos em 31/12/2024" },
  mte_caged: { ...MTE, ano: "2026", titulo: "Novo Cadastro Geral de Empregados e Desempregados (Novo CAGED)", comp: "Microdados de janeiro a outubro de 2026. Programa de Disseminação das Estatísticas do Trabalho (PDET)" },
  mdic_comexstat: { autor: "BRASIL. Ministério do Desenvolvimento, Indústria, Comércio e Serviços. Secretaria de Comércio Exterior", cite: "Brasil", local: "Brasília, DF", editora: "MDIC", ano: "2026", titulo: "Comex Stat: exportações e importações por município", comp: "2025 e janeiro a novembro de 2026" },
  stn_siconfi: { autor: "BRASIL. Secretaria do Tesouro Nacional", cite: "Brasil", local: "Brasília, DF", editora: "STN", ano: "[2026]", titulo: "Sistema de Informações Contábeis e Fiscais do Setor Público Brasileiro (SICONFI): Declaração de Contas Anuais 2025", comp: "" },
  ipea_idhm: { autor: "PROGRAMA DAS NAÇÕES UNIDAS PARA O DESENVOLVIMENTO; INSTITUTO DE PESQUISA ECONÔMICA APLICADA; FUNDAÇÃO JOÃO PINHEIRO", cite: "PNUD; Ipea; FJP", local: "Brasília, DF", editora: "PNUD", ano: "2013", titulo: "Atlas do Desenvolvimento Humano no Brasil", comp: "IDHM 2010" },
  mds_bolsa_familia: { ...MDS, ano: "2026", titulo: "VIS DATA 3: Programa Bolsa Família por município", comp: "Dezembro de 2026" },
  mds_cadunico: { ...MDS, ano: "2026", titulo: "VIS DATA 3: Cadastro Único por município", comp: "Dezembro de 2026" },
  inep_ideb: { autor: "INSTITUTO NACIONAL DE ESTUDOS E PESQUISAS EDUCACIONAIS ANÍSIO TEIXEIRA (INEP)", cite: "INEP", local: "Brasília, DF", editora: "INEP", ano: "2024", titulo: "Índice de Desenvolvimento da Educação Básica (IDEB): resultados 2023", comp: "" },
  sinasc_nascidos: { ...MS, ano: "[2026]", titulo: "Sistema de Informações sobre Nascidos Vivos (SINASC)", comp: "Dados de 2025" },
  sim_obitos: { ...MS, ano: "[2026]", titulo: "Sistema de Informações sobre Mortalidade (SIM)", comp: "Dados de 2025" },
  cnes_leitos: { ...MS, editora: "OpenDataSUS", ano: "2025", titulo: "Hospitais e leitos: Cadastro Nacional de Estabelecimentos de Saúde (CNES)", comp: "Competência abril de 2025" },
  sinisa_2025: { autor: "BRASIL. Ministério das Cidades", cite: "Brasil", local: "Brasília, DF", editora: "MCID", ano: "2025", titulo: "Sistema Nacional de Informações em Saneamento Básico (SINISA) 2025", comp: "Resíduos sólidos urbanos, ano de referência 2024" },
  anatel_banda_larga: { autor: "AGÊNCIA NACIONAL DE TELECOMUNICAÇÕES (ANATEL)", cite: "Anatel", local: "Brasília, DF", editora: "Anatel", ano: "2026", titulo: "Acessos de banda larga fixa", comp: "Outubro de 2026. Painéis de dados" },
  senatran_frota: { autor: "BRASIL. Ministério dos Transportes. Secretaria Nacional de Trânsito", cite: "Brasil", local: "Brasília, DF", editora: "SENATRAN", ano: "2026", titulo: "Frota de veículos 2026", comp: "Outubro de 2026" },
  inpe_prodes: { ...INPE, ano: "2026", titulo: "PRODES: monitoramento do desmatamento por satélite", comp: "Amazônia 2025 e Cerrado 2026. TerraBrasilis" },
  inpe_deter: { ...INPE, ano: "2026", titulo: "DETER: sistema de detecção do desmatamento em tempo real", comp: "Alertas até 11/12/2026. TerraBrasilis" },
  inpe_queimadas: { ...INPE, ano: "2026", titulo: "Programa Queimadas: banco de dados de focos (BDQueimadas)", comp: "Focos do satélite de referência, 2026" },
  funai_ti: { autor: "FUNDAÇÃO NACIONAL DOS POVOS INDÍGENAS (FUNAI)", cite: "Funai", local: "Brasília, DF", editora: "Funai", ano: "2026", titulo: "Terras indígenas: geoprocessamento e mapas", comp: "" },
  mma_cnuc: { autor: "BRASIL. Ministério do Meio Ambiente e Mudança do Clima", cite: "Brasil", local: "Brasília, DF", editora: "MMA", ano: "2026", titulo: "Cadastro Nacional de Unidades de Conservação (CNUC)", comp: "Versão 2026_07" },
};

// Obras citadas no texto que não são fontes de dados do site.
export const EXTRA = {
  ibge_tabular: { ...IBGE, ano: "1993", titulo: "Normas de apresentação tabular", comp: "3. ed.", sem_url: true },
};

const MESES = ["jan.", "fev.", "mar.", "abr.", "maio", "jun.", "jul.", "ago.", "set.", "out.", "nov.", "dez."];
export const dataAcesso = (d) => `${d.getDate()} ${MESES[d.getMonth()]} ${d.getFullYear()}`;

/** Mirror (cópia intermediária) usado pelo site, para a nota "Dados obtidos de ...". */
function viaDe(src) {
  const m = /(?:via|coletado por) ([^,;()\s]+)/i.exec(src?.publisher || "");
  if (!m) return null;
  const r = m[1].trim();
  return /^[\w.-]+\/[\w.-]+$/.test(r) ? `https://github.com/${r}` : r;
}

/**
 * Monta as referências das fontes `ids` (na ordem alfabética da NBR 6023) e as chamadas de citação.
 * Autor + ano repetidos recebem letras (2026a, 2026b), como pede a NBR 10520.
 * @returns {{lista: Array<{id, cite, partes: Array<{t: string, b?: boolean}>}>, cite: (id) => string}}
 */
export function referencias(ids, sources, acesso = new Date()) {
  const byId = new Map((sources || []).map((s) => [s.id, s]));
  const uniq = [...new Set(ids)].filter((id) => META[id] || EXTRA[id] || byId.has(id));
  const itens = uniq.map((id) => {
    const s = byId.get(id);
    const m = META[id] || EXTRA[id] || {
      autor: (s.publisher || "Autor desconhecido").split(/[,(]/)[0].trim().toUpperCase(), cite: (s.publisher || "").split(/[,(]/)[0].trim(),
      local: "[S. l.]", editora: "[s. n.]", ano: "[2026]", titulo: s.title, comp: s.vintage || "",
    };
    return { id, m, s };
  });
  const chave = (x) => `${x.m.autor} ${x.m.ano.replace(/\D/g, "")} ${x.m.titulo}`.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  itens.sort((a, b) => chave(a).localeCompare(chave(b)));
  // letras para autor + ano repetidos (na ordem da lista)
  const grupos = new Map();
  for (const x of itens) {
    const k = `${x.m.cite}|${x.m.ano.replace(/\D/g, "")}`;
    if (!grupos.has(k)) grupos.set(k, []);
    grupos.get(k).push(x);
  }
  for (const g of grupos.values()) {
    g.forEach((x, i) => {
      const letra = g.length > 1 ? "abcdefghijklmnopqrstuvwxyz"[i] : "";
      const ano = x.m.ano.startsWith("[") ? x.m.ano.replace("]", `${letra}]`) : x.m.ano + letra;
      x.anoL = ano;
      x.cite = `${x.m.cite} (${ano})`;
    });
  }
  const ac = dataAcesso(acesso);
  const lista = itens.map((x) => {
    const { m, s } = x;
    const url = s?.homepage || "";
    const via = viaDe(s);
    const partes = [
      { t: `${m.autor}. ` },
      { t: m.titulo, b: true },
      { t: `. ${m.comp ? m.comp.replace(/\.$/, "") + ". " : ""}${m.local}: ${m.editora}, ${x.anoL}.` },
    ];
    if (!m.sem_url && url) partes.push({ t: ` Disponível em: ${url}. Acesso em: ${ac}.` });
    if (via) partes.push({ t: ` Dados obtidos por meio da cópia pública ${via}.` });
    return { id: x.id, cite: x.cite, partes };
  });
  const map = new Map(lista.map((r) => [r.id, r]));
  return {
    lista,
    cite: (id) => map.get(id)?.cite || id,
  };
}
