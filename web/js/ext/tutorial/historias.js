// Histórias guiadas: roteiros curtos que movem a câmera, trocam a lente, ligam camadas e abrem painéis, com um texto
// em cada passo. Arquivo DECLARATIVO: para escrever uma história nova, copie um bloco e troque os campos.
// Guia completo: docs/TUTORIAL.md.
//
// Regra de ouro: NENHUM número escrito à mão no texto. Todo número vem de `valores(D)` (calculado dos dados que o app
// carregou) e entra no texto pelo marcador {nome}. Tudo descritivo: somas, parcelas, medianas e rankings.
//
// Campos de uma história:
//   id        texto curto sem espaço (vai no link: #historia=<id>&passo=<n>)
//   titulo    nome no menu
//   icone     emoji
//   resumo    uma frase no menu
//   valores   (D) → {nome: "texto já formatado"}   números comuns a todos os passos (opcional)
//   passos    lista de passos (5 a 8)
// Campos de um passo:
//   titulo    título curto
//   texto     texto com marcadores {nome} (pode usar <b>…</b>)
//   valores   (D, V) → {…}   números só deste passo (opcional; V = valores da história)
//   camera    "brasil" | {uf: "MT"} | {ufs: [...]} | {regiao: "CO"} | {municipio: "<código IBGE>"}
//             ou (D, V) → um desses (ex.: o maior município de um ranking)
//   lente     id de uma lente (veja "Todas as lentes"); null = sem lente (só o terreno); omitido = mantém a atual
//   camadas   {id: true|false} (ids do botão "Camadas": roads, rail, hubs, power, wonders, territorios, comex-rotas, usinas)
//   painel    {id: "agro", arg: "ranking"} abre app.agro.open("ranking"); {id, abrir(app)} para casos especiais
//   fonte     de onde vêm os dados do passo (texto curto)
//
// D (o contexto de dados, js/ext/tutorial/dados.js): D.soma(col, filtro), D.mediana, D.razao(num, den, filtro, mult),
// D.parcela(col, filtro), D.mediaPonderada(col, peso, filtro), D.top(col, filtro, n, {min}), D.contar(filtro, cond),
// D.porRegiao(fn), D.extremo(obj, maior), D.muni(geoid), D.nomeUf(uf) e os formatadores D.F (int, compacto, reais,
// dolares, pct, dec, km2). Filtros: null (Brasil), "MT", ["MT","GO"], {regiao: "CO"}. Colunas: as da tabela de
// municípios (painel Dados → Baixar mostra todas).

const nomeMuni = (t) => (t ? `${t.nome} (${t.uf})` : "–");
const listaTop = (lista, fmt) => lista.map((t) => `${t.nome} (${t.uf}, ${fmt(t.valor)})`).join(", ") || "–";
const porHab = (num, mult = 100) => (r, g) => {
  const a = g(r, num), p = g(r, "population");
  return typeof a === "number" && p ? (a / p) * mult : null;
};

export const HISTORIAS = [
  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "agro-centro-oeste",
    titulo: "O agro do Centro-Oeste",
    icone: "🌾",
    resumo: "Quanto do que o campo brasileiro produz sai de Mato Grosso, Goiás, Mato Grosso do Sul e DF.",
    valores: (D) => {
      const CO = { regiao: "CO" };
      return {
        pop_pct: D.F.pct(D.parcela("population", CO)),
        vpa: D.F.reais(D.soma("vpa_2025", CO)),
        vpa_pct: D.F.pct(D.parcela("vpa_2025", CO)),
        mt_vpa_pct: D.F.pct(D.parcela("vpa_2025", "MT")),
      };
    },
    passos: [
      {
        titulo: "Pouca gente, muita produção",
        camera: "brasil",
        lente: "agro_share",
        texto: "O Centro-Oeste tem <b>{pop_pct}</b> da população do país, mas respondeu por <b>{vpa_pct}</b> do valor da produção agropecuária de 2025 (<b>{vpa}</b>). A lente mostra o peso do agro na economia de cada lugar: quanto mais forte a cor, mais a economia local depende do campo.",
        fonte: "IBGE: PAM, PPM e PEVS 2025; PIB dos Municípios 2023; estimativa da população 2026",
      },
      {
        titulo: "Onde está o valor",
        camera: { regiao: "CO" },
        lente: "vpa_km2_2025",
        valores: (D) => ({ top: listaTop(D.top("vpa_2025", { regiao: "CO" }, 3), D.F.reais) }),
        texto: "Valor da produção por km². Os três municípios da região que mais produziram em 2025: <b>{top}</b>.",
        fonte: "IBGE: PAM, PPM e PEVS 2025",
      },
      {
        titulo: "Lavouras",
        camera: { regiao: "CO" },
        lente: "agriculture_mb",
        valores: (D) => ({
          ha: D.F.compacto(D.soma("area_lavouras_2025", { regiao: "CO" })),
          pct: D.F.pct(D.parcela("area_lavouras_2025", { regiao: "CO" })),
        }),
        texto: "A região tem <b>{ha} hectares</b> plantados ou colhidos, <b>{pct}</b> da área de lavouras do país. A lente mostra a parte de cada hex coberta por agricultura no mapa do MapBiomas.",
        fonte: "IBGE: PAM 2025 (área); MapBiomas (lente)",
      },
      {
        titulo: "O rebanho",
        camera: { regiao: "CO" },
        lente: "bois_km2_2025",
        valores: (D) => ({
          bois: D.F.compacto(D.soma("bovinos_2025", { regiao: "CO" })),
          pct: D.F.pct(D.parcela("bovinos_2025", { regiao: "CO" })),
          por_pessoa: D.F.dec(D.razao("bovinos_2025", "population", { regiao: "CO" }), 1),
        }),
        texto: "São <b>{bois}</b> cabeças de gado bovino, <b>{pct}</b> do rebanho nacional: <b>{por_pessoa}</b> bois para cada morador da região.",
        fonte: "IBGE: PPM 2025",
      },
      {
        titulo: "O crédito rural",
        camera: { regiao: "CO" },
        lente: "credito_rural_ha_2025",
        valores: (D) => ({
          cred: D.F.reais(D.soma("credito_rural_2025", { regiao: "CO" })),
          pct: D.F.pct(D.parcela("credito_rural_2025", { regiao: "CO" })),
        }),
        texto: "Em 2025 foram contratados <b>{cred}</b> de crédito rural na região, <b>{pct}</b> do total do país. A lente divide o crédito pela área de lavoura e pasto de cada município.",
        fonte: "Banco Central: SICOR 2025",
      },
      {
        titulo: "Mato Grosso puxa a fila",
        camera: { uf: "MT" },
        lente: "vpa_km2_2025",
        painel: { id: "agro", arg: "ranking" },
        texto: "Só Mato Grosso respondeu por <b>{mt_vpa_pct}</b> do valor da produção agropecuária do Brasil. No painel <b>Agro</b>, aberto agora, está o ranking completo; escolha a métrica e a UF para comparar.",
        fonte: "IBGE: PAM, PPM e PEVS 2025",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "desigualdade",
    titulo: "Desigualdade Norte–Sul",
    icone: "⚖️",
    resumo: "Renda, desenvolvimento, esgoto e Bolsa Família comparados entre as cinco regiões.",
    passos: [
      {
        titulo: "PIB por habitante",
        camera: "brasil",
        lente: "income",
        valores: (D) => {
          const m = D.porRegiao((f) => D.mediana("income", f));
          const hi = D.extremo(m, true), lo = D.extremo(m, false);
          return { hi_n: hi?.nome, hi_v: D.F.reaisInt(hi?.valor), lo_n: lo?.nome, lo_v: D.F.reaisInt(lo?.valor), x: D.F.dec(hi && lo ? hi.valor / lo.valor : null, 1) };
        },
        texto: "No município típico (a mediana) do <b>{hi_n}</b>, o PIB por habitante é de <b>{hi_v}</b>; no <b>{lo_n}</b>, de <b>{lo_v}</b>: uma diferença de <b>{x} vezes</b>. A lente mostra o PIB per capita de cada lugar.",
        fonte: "IBGE: PIB dos Municípios 2023; estimativa da população 2026",
      },
      {
        titulo: "O salário de quem trabalha",
        camera: { regiao: "NE" },
        lente: "work_income",
        valores: (D) => ({
          ne: D.F.reaisInt(D.mediana("work_income", { regiao: "NE" })),
          s: D.F.reaisInt(D.mediana("work_income", { regiao: "S" })),
        }),
        texto: "O rendimento médio do trabalho no município típico do Nordeste era de <b>{ne}</b> por mês em 2022; no Sul, <b>{s}</b>. A lente mostra o rendimento de quem trabalha, formal ou informal.",
        fonte: "IBGE: Censo 2022",
      },
      {
        titulo: "Desenvolvimento humano",
        camera: { regiao: "N" },
        lente: "idhm",
        valores: (D) => {
          const m = D.porRegiao((f) => D.mediana("idhm", f));
          return { n: D.F.dec(m.N, 3), ne: D.F.dec(m.NE, 3), s: D.F.dec(m.S, 3), se: D.F.dec(m.SE, 3) };
        },
        texto: "Mediana do IDHM dos municípios: Norte <b>{n}</b>, Nordeste <b>{ne}</b>, Sudeste <b>{se}</b>, Sul <b>{s}</b> (escala de 0 a 1). O IDHM junta renda, educação e longevidade; o último de todos os municípios é de 2010.",
        fonte: "Atlas do Desenvolvimento Humano (PNUD, Ipea, FJP), 2010",
      },
      {
        titulo: "Esgoto",
        camera: { regiao: "N" },
        lente: "sewer",
        valores: (D) => ({
          n: D.F.pct(D.mediana("sewer", { regiao: "N" }), 0),
          se: D.F.pct(D.mediana("sewer", { regiao: "SE" }), 0),
        }),
        texto: "No município típico do Norte, <b>{n}</b> dos domicílios estão ligados à rede de esgoto; no Sudeste, <b>{se}</b>.",
        fonte: "IBGE: Censo 2022",
      },
      {
        titulo: "Bolsa Família",
        camera: "brasil",
        lente: "bolsa_familia_2026",
        valores: (D) => ({
          ne: D.F.dec(D.razao("bf_familias", "population", { regiao: "NE" }, 100), 1),
          s: D.F.dec(D.razao("bf_familias", "population", { regiao: "S" }, 100), 1),
          br: D.F.dec(D.razao("bf_familias", "population", null, 100), 1),
        }),
        texto: "Famílias no Bolsa Família para cada 100 habitantes: <b>{ne}</b> no Nordeste, <b>{s}</b> no Sul e <b>{br}</b> no Brasil.",
        fonte: "MDS: Bolsa Família 12/2026; IBGE: estimativa da população 2026",
      },
      {
        titulo: "Medir a desigualdade",
        camera: "brasil",
        lente: "income",
        painel: { id: "regional", arg: "desigualdade" },
        texto: "O painel <b>Regional</b> mostra, na aba Desigualdade, como o PIB per capita se espalha entre os municípios de cada estado. Tudo é descritivo: mostra as diferenças, não explica as causas.",
        fonte: "IBGE: PIB dos Municípios",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "desmatamento",
    titulo: "Desmatamento e queimadas",
    icone: "🔥",
    resumo: "O que os satélites do INPE mapearam na Amazônia e no Cerrado.",
    passos: [
      {
        titulo: "O que já foi aberto",
        camera: { ufs: ["PA", "MT", "RO", "AM", "AC", "TO", "MA"] },
        lente: "prodes_acum",
        valores: (D) => ({
          acum: D.F.km2(D.soma("prodes_acum")),
          n: D.F.int(D.contar(null, (v) => v("prodes_acum") != null)),
        }),
        texto: "Somando todo o desmatamento mapeado pelo PRODES na Amazônia e no Cerrado chega-se a <b>{acum}</b>, em <b>{n}</b> municípios. A lente mostra a parte da área de cada lugar já desmatada.",
        fonte: "INPE: PRODES (Amazônia 2025, Cerrado 2026)",
      },
      {
        titulo: "O último ano",
        camera: { ufs: ["PA", "MT", "RO", "AM", "AC", "TO", "MA"] },
        lente: "prodes_ultimo_ano",
        valores: (D) => ({
          ult: D.F.km2(D.soma("prodes_ultimo_ano")),
          top: listaTop(D.top("prodes_ultimo_ano", null, 3), (v) => D.F.km2(v)),
        }),
        texto: "No último ano de cada bioma o PRODES mapeou <b>{ult}</b> de corte raso. Os municípios com mais área desmatada: <b>{top}</b>.",
        fonte: "INPE: PRODES",
      },
      {
        titulo: "Alertas de 2026",
        camera: (D) => ({ municipio: D.top("deter_2026_km2", null, 1)[0]?.geoid }),
        lente: "deter_2026",
        valores: (D) => {
          const t = D.top("deter_2026_km2", null, 1)[0];
          return { deter: D.F.km2(D.soma("deter_2026_km2")), top: nomeMuni(t), top_v: D.F.km2(t?.valor) };
        },
        texto: "O DETER, o sistema de alertas rápidos, apontou <b>{deter}</b> de desmatamento em 2026 (até dezembro). O município com mais área em alerta foi <b>{top}</b>, com <b>{top_v}</b>.",
        fonte: "INPE: DETER 2026",
      },
      {
        titulo: "Focos de queimadas",
        camera: "brasil",
        lente: "focos_2026",
        valores: (D) => {
          const ufs = D.estados.map((s) => ({ uf: s.abbr, v: D.soma("focos_2026", s.abbr) })).filter((x) => x.v != null).sort((a, b) => b.v - a.v);
          return { focos: D.F.int(D.soma("focos_2026")), uf: D.nomeUf(ufs[0]?.uf), uf_v: D.F.int(ufs[0]?.v) };
        },
        texto: "O satélite de referência do INPE detectou <b>{focos}</b> focos de calor em 2026. O estado com mais focos foi <b>{uf}</b> (<b>{uf_v}</b>).",
        fonte: "INPE: Programa Queimadas 2026",
      },
      {
        titulo: "Terras protegidas",
        camera: { ufs: ["PA", "MT", "RO", "AM", "AC", "TO", "MA", "RR", "AP"] },
        lente: "terras_indigenas",
        camadas: { territorios: true },
        valores: (D) => ({
          ti: D.F.km2(D.soma("ti_km2")),
          pct: D.F.pct((D.soma("ti_km2") ?? NaN) / D.soma("land_km2")),
        }),
        texto: "As terras indígenas somam <b>{ti}</b>, <b>{pct}</b> da área do país. A camada <b>Terras indígenas e UCs</b> (botão Camadas) desenha os limites delas e das unidades de conservação.",
        fonte: "FUNAI; MMA: CNUC",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "exportacoes",
    titulo: "Para onde vai o que o Brasil exporta",
    icone: "🚢",
    resumo: "Quem exporta, quanto, para quem e o quê (jan–nov/2026).",
    passos: [
      {
        titulo: "Quanto o Brasil vendeu",
        camera: "brasil",
        lente: "exportacoes_pc_2026",
        valores: (D) => ({
          exp: D.F.dolares(D.soma("exportacoes_2026")),
          n: D.F.int(D.contar(null, (v) => v("exportacoes_2026") > 0)),
        }),
        texto: "De janeiro a novembro de 2026, empresas de <b>{n}</b> municípios exportaram <b>{exp}</b>. A lente divide as exportações pela população: cores fortes marcam onde a venda ao exterior pesa mais.",
        fonte: "MDIC: ComexStat (jan–nov/2026)",
      },
      {
        titulo: "Poucos lugares concentram muito",
        camera: (D) => ({ municipio: D.top("exportacoes_2026", null, 1)[0]?.geoid }),
        lente: "exportacoes_pc_2026",
        valores: (D) => {
          const t = D.top("exportacoes_2026", null, 10);
          const tot = D.soma("exportacoes_2026");
          return { top: listaTop(t.slice(0, 3), D.F.dolares), pct10: D.F.pct(tot ? t.reduce((a, b) => a + b.valor, 0) / tot : null) };
        },
        texto: "Os dez municípios que mais exportam respondem por <b>{pct10}</b> do total. Os três primeiros: <b>{top}</b>. O valor fica no município da empresa exportadora, que nem sempre é onde o produto foi feito.",
        fonte: "MDIC: ComexStat (jan–nov/2026)",
      },
      {
        titulo: "A China",
        camera: "brasil",
        lente: "comex_china_pct",
        valores: (D) => ({ china: D.F.pct(D.mediaPonderada("comex_china_pct", "exportacoes_2026")) }),
        texto: "Somando o que cada município vendeu, <b>{china}</b> das exportações foram para a China. A lente mostra essa parcela em cada lugar.",
        fonte: "MDIC: ComexStat por município e destino",
      },
      {
        titulo: "Produtos básicos",
        camera: "brasil",
        lente: "comex_basicos_pct",
        camadas: { "comex-rotas": true },
        valores: (D) => ({ bas: D.F.pct(D.mediaPonderada("comex_fator_basicos_pct", "exportacoes_2026")) }),
        texto: "<b>{bas}</b> do valor exportado são produtos básicos (grãos, minério, petróleo, carne), pela classificação do MDIC. As linhas da camada <b>Rotas de exportação</b> ligam os municípios aos portos de saída.",
        fonte: "MDIC: ComexStat, fator agregado",
      },
      {
        titulo: "O painel Comércio",
        camera: "brasil",
        lente: "comex_basicos_pct",
        painel: { id: "comex", arg: "brasil" },
        valores: (D) => {
          const t = D.top("exportacoes_2026", null, 1)[0];
          return { top: nomeMuni(t), prod: t ? D.muni(t.geoid)?.raw("exportacao_principal") || "–" : "–" };
        },
        texto: "No painel <b>Comércio</b> estão os parceiros e produtos do Brasil e de cada município. Exemplo: no município que mais exporta, <b>{top}</b>, o principal produto é <b>{prod}</b>.",
        fonte: "MDIC: ComexStat",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "transferencias",
    titulo: "Quem depende do Bolsa Família e do INSS",
    icone: "🤝",
    resumo: "O tamanho das transferências de renda e dos benefícios do INSS em cada lugar.",
    passos: [
      {
        titulo: "Bolsa Família",
        camera: "brasil",
        lente: "bolsa_familia_2026",
        valores: (D) => ({ fam: D.F.compacto(D.soma("bf_familias")), rep: D.F.reais(D.soma("bf_repasse")) }),
        texto: "Em dezembro de 2026, <b>{fam}</b> famílias receberam o Bolsa Família, num repasse de <b>{rep}</b> no mês. A lente mostra famílias atendidas por 100 habitantes.",
        fonte: "MDS: Bolsa Família 12/2026",
      },
      {
        titulo: "Onde pesa mais",
        camera: (D) => ({ municipio: D.top(porHab("bf_familias"), null, 1, { min: ["population", 10000] })[0]?.geoid }),
        lente: "bolsa_familia_2026",
        valores: (D) => {
          const t = D.top(porHab("bf_familias"), null, 1, { min: ["population", 10000] })[0];
          const ne = D.razao("bf_familias", "population", { regiao: "NE" }, 100);
          return { top: nomeMuni(t), top_v: D.F.dec(t?.valor, 1), ne: D.F.dec(ne, 1) };
        },
        texto: "Entre os municípios com 10 mil habitantes ou mais, <b>{top}</b> tem a maior proporção: <b>{top_v}</b> famílias no programa por 100 habitantes (no Nordeste todo, <b>{ne}</b>).",
        fonte: "MDS 12/2026; IBGE: estimativa da população 2026",
      },
      {
        titulo: "Benefícios do INSS",
        camera: "brasil",
        lente: "inss_benef_hab_2025",
        valores: (D) => ({
          ben: D.F.compacto(D.soma("inss_beneficios_dez2025")),
          val: D.F.reais(D.soma("inss_valor_2025")),
          med: D.F.dec(D.mediana("inss_benef_100hab_2025"), 1),
        }),
        texto: "Em dezembro de 2025 o INSS pagou <b>{ben}</b> benefícios (aposentadorias, pensões, BPC e outros); no ano, <b>{val}</b>. No município típico há <b>{med}</b> benefícios por 100 habitantes.",
        fonte: "Ministério da Previdência: benefícios por município 2025",
      },
      {
        titulo: "INSS × tamanho da economia",
        camera: { regiao: "NE" },
        lente: "inss_pct_pib",
        valores: (D) => ({
          n: D.F.int(D.contar(null, (v) => v("inss_pct_pib") > 0.2)),
          ne: D.F.int(D.contar({ regiao: "NE" }, (v) => v("inss_pct_pib") > 0.2)),
        }),
        texto: "Em <b>{n}</b> municípios o que o INSS pagou em 2025 equivale a mais de 20% do PIB local (o de 2023, o último publicado); <b>{ne}</b> deles ficam no Nordeste. São anos diferentes: compara tamanhos, não é uma fatia exata do PIB.",
        fonte: "Ministério da Previdência 2025; IBGE: PIB dos Municípios 2023",
      },
      {
        titulo: "Pobreza no Cadastro Único",
        camera: "brasil",
        lente: "cadunico_pobreza_2026",
        valores: (D) => ({ pes: D.F.compacto(D.soma("cadunico_pessoas_pobreza")), pct: D.F.pct(D.razao("cadunico_pessoas_pobreza", "population")) }),
        texto: "<b>{pes}</b> pessoas do Cadastro Único tinham renda de até R$ 218 por pessoa em dezembro de 2026, o equivalente a <b>{pct}</b> da população estimada.",
        fonte: "MDS: CadÚnico 12/2026",
      },
      {
        titulo: "O painel População",
        camera: "brasil",
        lente: "inss_benef_hab_2025",
        painel: { id: "demografia", abrir: (app) => { if (app.demografia?.st) app.demografia.st.tab = "inss"; app.demografia?.open(); } },
        texto: "Na aba <b>INSS</b> do painel <b>População</b> estão os benefícios por tipo e por estado.",
        fonte: "Ministério da Previdência",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "envelhecimento",
    titulo: "Envelhecimento e migração",
    icone: "👵",
    resumo: "Onde há mais idosos que crianças, quem perdeu gente e para onde as pessoas se mudaram.",
    passos: [
      {
        titulo: "Mais idosos que crianças",
        camera: "brasil",
        lente: "envelhecimento_2022",
        valores: (D) => ({
          n22: D.F.int(D.contar(null, (v) => v("envelhecimento_2022") > 100)),
          n10: D.F.int(D.contar(null, (v) => v("envelhecimento_2010") > 100)),
        }),
        texto: "O índice de envelhecimento conta idosos de 65+ para cada 100 crianças de 0 a 14 anos. Acima de 100, há mais idosos que crianças: eram <b>{n10}</b> municípios em 2010 e <b>{n22}</b> em 2022.",
        fonte: "IBGE: Censos 2010 e 2022",
      },
      {
        titulo: "Sul envelhece antes",
        camera: { regiao: "S" },
        lente: "envelhecimento_2022",
        valores: (D) => ({ s: D.F.dec(D.mediana("envelhecimento_2022", { regiao: "S" }), 0), n: D.F.dec(D.mediana("envelhecimento_2022", { regiao: "N" }), 0) }),
        texto: "No município típico do Sul são <b>{s}</b> idosos para cada 100 crianças; no Norte, <b>{n}</b>.",
        fonte: "IBGE: Censo 2022",
      },
      {
        titulo: "Quem perdeu população",
        camera: "brasil",
        lente: "cresc_pop_2010_2022",
        valores: (D) => {
          const n = D.contar(null, (v) => v("cresc_pop_2010_2022") < 0);
          const tot = D.contar(null, (v) => v("cresc_pop_2010_2022") != null);
          return { n: D.F.int(n), pct: D.F.pct(tot ? n / tot : null, 0) };
        },
        texto: "Entre os censos de 2010 e 2022, <b>{n}</b> municípios (<b>{pct}</b> do total) perderam moradores. A lente mostra o crescimento médio por ano.",
        fonte: "IBGE: Censos 2010 e 2022",
      },
      {
        titulo: "Para onde se mudaram",
        camera: (D) => ({ municipio: D.top("taxa_imigracao_2022", null, 1, { min: ["pop_censo2022", 50000] })[0]?.geoid }),
        lente: "imigracao_2022",
        valores: (D) => {
          const t = D.top("taxa_imigracao_2022", null, 1, { min: ["pop_censo2022", 50000] })[0];
          return { top: nomeMuni(t), pct: D.F.pct(t?.valor, 0), orig: t ? D.muni(t.geoid)?.raw("origem_principal_2022") || "–" : "–" };
        },
        texto: "Entre as cidades com 50 mil habitantes ou mais, <b>{top}</b> tem a maior parcela de recém-chegados: <b>{pct}</b> dos moradores de 5 anos ou mais não viviam lá cinco anos antes. Dos que vieram de outro estado, a maior parte veio de <b>{orig}</b>.",
        fonte: "IBGE: Censo 2022 (migração de data fixa, amostra)",
      },
      {
        titulo: "O painel População",
        camera: "brasil",
        lente: "imigracao_2022",
        painel: { id: "demografia", abrir: (app) => { if (app.demografia?.st) app.demografia.st.tab = "piramide"; app.demografia?.open(); } },
        valores: (D) => ({ id22: D.F.pct(D.razao((r, g) => (g(r, "idosos_65_2022") ?? 0) * (g(r, "pop_censo2022") ?? 0), "pop_censo2022")) }),
        texto: "Em 2022, <b>{id22}</b> dos brasileiros tinham 65 anos ou mais. O painel <b>População</b> mostra a pirâmide etária de cada estado e, na aba Migração, os fluxos entre estados.",
        fonte: "IBGE: Censo 2022",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "solar",
    titulo: "Energia solar que vem dos telhados",
    icone: "☀️",
    resumo: "A geração distribuída: painéis em casas, comércios e fazendas ligados à rede.",
    passos: [
      {
        titulo: "Uma usina espalhada",
        camera: "brasil",
        lente: "gd_kw_mil_hab",
        valores: (D) => ({
          gw: D.F.dec((D.soma("gd_kw") ?? NaN) / 1e6, 1),
          sis: D.F.compacto(D.soma("gd_sistemas")),
          sol: D.F.pct((D.soma("gd_solar_kw") ?? NaN) / D.soma("gd_kw")),
        }),
        texto: "A geração distribuída (pequenas usinas ligadas à rede, quase sempre painéis solares) soma <b>{gw} GW</b> em <b>{sis}</b> sistemas; <b>{sol}</b> da potência é solar. A lente mostra kW por mil habitantes.",
        fonte: "ANEEL: geração distribuída",
      },
      {
        titulo: "Os telhados das casas",
        camera: "brasil",
        lente: "gd_parcela_residencial",
        valores: (D) => ({ res: D.F.pct(D.razao("gd_solar_kw_residencial", "gd_solar_kw")) }),
        texto: "<b>{res}</b> da potência solar distribuída está em residências; o resto, em comércio, propriedades rurais e indústrias.",
        fonte: "ANEEL: geração distribuída por classe",
      },
      {
        titulo: "Por região",
        camera: { regiao: "CO" },
        lente: "gd_kw_mil_hab",
        valores: (D) => {
          const m = D.porRegiao((f) => D.razao("gd_kw", "population", f, 1000));
          const hi = D.extremo(m, true), lo = D.extremo(m, false);
          return { hi_n: hi?.nome, hi_v: D.F.int(hi?.valor), lo_n: lo?.nome, lo_v: D.F.int(lo?.valor) };
        },
        texto: "Por habitante, a região com mais geração distribuída é o <b>{hi_n}</b> (<b>{hi_v} kW</b> por mil habitantes); a com menos, o <b>{lo_n}</b> (<b>{lo_v} kW</b>).",
        fonte: "ANEEL; IBGE: estimativa da população 2026",
      },
      {
        titulo: "O campeão",
        camera: (D) => ({ municipio: D.top("gd_kw_por_mil_hab", null, 1, { min: ["population", 20000] })[0]?.geoid }),
        lente: "gd_kw_mil_hab",
        valores: (D) => {
          const t = D.top("gd_kw_por_mil_hab", null, 1, { min: ["population", 20000] })[0];
          return { top: nomeMuni(t), v: D.F.int(t?.valor), br: D.F.int(D.razao("gd_kw", "population", null, 1000)) };
        },
        texto: "Entre os municípios com 20 mil habitantes ou mais, <b>{top}</b> tem a maior potência por habitante: <b>{v} kW</b> por mil (no Brasil, <b>{br}</b>).",
        fonte: "ANEEL; IBGE",
      },
      {
        titulo: "Crescimento recente",
        camera: "brasil",
        lente: "gd_crescimento",
        valores: (D) => {
          const novo = D.soma("gd_kw"), ate24 = D.soma("gd_kw_ate_2024");
          return { cresc: D.F.pct(novo != null && ate24 ? (novo - ate24) / ate24 : null, 0) };
        },
        texto: "A potência instalada cresceu <b>{cresc}</b> em relação à que existia até o fim de 2024. A lente mostra esse crescimento em cada município.",
        fonte: "ANEEL: data de conexão dos sistemas",
      },
      {
        titulo: "Onde bate mais sol",
        camera: "brasil",
        lente: "irradiacao_solar",
        camadas: { usinas: true },
        texto: "A lente mostra a irradiação solar média: o sol forte do Nordeste e do Centro-Oeste. A camada <b>Usinas planejadas</b> mostra as grandes usinas com outorga da ANEEL ainda não em operação.",
        fonte: "INPE: Atlas Brasileiro de Energia Solar; ANEEL: SIGA",
      },
    ],
  },

  // ---------------------------------------------------------------------------------------------------------------
  {
    id: "mato-grosso",
    titulo: "Mato Grosso em números",
    icone: "🐂",
    resumo: "População, economia, agro, exportações e meio ambiente do estado.",
    valores: (D) => ({ uf: D.nomeUf("MT") }),
    passos: [
      {
        titulo: "O território",
        camera: { uf: "MT" },
        lente: null,
        valores: (D) => ({
          pop: D.F.compacto(D.soma("population", "MT")),
          n: D.F.int(D.linhas("MT").length),
          area: D.F.km2(D.soma("land_km2", "MT")),
          area_pct: D.F.pct(D.parcela("land_km2", "MT")),
          pop_pct: D.F.pct(D.parcela("population", "MT")),
        }),
        texto: "{uf} tem <b>{area}</b> (<b>{area_pct}</b> do país) e <b>{pop}</b> moradores (<b>{pop_pct}</b> da população), em <b>{n}</b> municípios.",
        fonte: "IBGE: malha municipal; estimativa da população 2026",
      },
      {
        titulo: "A economia",
        camera: { uf: "MT" },
        lente: "income",
        valores: (D) => ({
          pib: D.F.reais(D.soma("gdp", "MT")),
          pct: D.F.pct(D.parcela("gdp", "MT")),
          pc: D.F.reaisInt(D.razao("gdp", "population", "MT")),
          pc_br: D.F.reaisInt(D.razao("gdp", "population")),
        }),
        texto: "O PIB de 2023 foi de <b>{pib}</b> (<b>{pct}</b> do Brasil). Por habitante: <b>{pc}</b>, contra <b>{pc_br}</b> no país.",
        fonte: "IBGE: PIB dos Municípios 2023",
      },
      {
        titulo: "O maior produtor",
        camera: (D) => ({ municipio: D.top("vpa_2025", "MT", 1)[0]?.geoid }),
        lente: "vpa_km2_2025",
        valores: (D) => {
          const t = D.top("vpa_2025", "MT", 1)[0];
          return { top: t?.nome || "–", v: D.F.reais(t?.valor), pct: D.F.pct(D.parcela("vpa_2025", "MT")) };
        },
        texto: "O estado produziu <b>{pct}</b> do valor agropecuário do país em 2025. O município que mais produziu foi <b>{top}</b>, com <b>{v}</b>.",
        fonte: "IBGE: PAM, PPM e PEVS 2025",
      },
      {
        titulo: "Mais bois que gente",
        camera: { uf: "MT" },
        lente: "bois_hab_2025",
        valores: (D) => ({ bois: D.F.compacto(D.soma("bovinos_2025", "MT")), por: D.F.dec(D.razao("bovinos_2025", "population", "MT"), 1) }),
        texto: "São <b>{bois}</b> cabeças de gado: <b>{por}</b> por morador.",
        fonte: "IBGE: PPM 2025",
      },
      {
        titulo: "Exportações",
        camera: { uf: "MT" },
        lente: "exportacoes_pc_2026",
        valores: (D) => ({
          exp: D.F.dolares(D.soma("exportacoes_2026", "MT")),
          pct: D.F.pct(D.parcela("exportacoes_2026", "MT")),
          china: D.F.pct(D.mediaPonderada("comex_china_pct", "exportacoes_2026", "MT")),
        }),
        texto: "Empresas do estado exportaram <b>{exp}</b> de janeiro a novembro de 2026 (<b>{pct}</b> do país); <b>{china}</b> foi para a China.",
        fonte: "MDIC: ComexStat",
      },
      {
        titulo: "Desmatamento",
        camera: { uf: "MT" },
        lente: "prodes_ultimo_ano",
        valores: (D) => ({ km2: D.F.km2(D.soma("prodes_ultimo_ano", "MT")), pct: D.F.pct(D.parcela("prodes_ultimo_ano", "MT")) }),
        texto: "No último ano do PRODES, <b>{km2}</b> foram desmatados no estado, <b>{pct}</b> do total mapeado na Amazônia e no Cerrado.",
        fonte: "INPE: PRODES",
      },
      {
        titulo: "Crescimento da população",
        camera: { uf: "MT" },
        lente: "cresc_pop_2010_2022",
        valores: (D) => {
          const g = (f) => {
            const a = D.soma("pop_censo2022", f), b = D.soma("pop_censo2010", f);
            return a && b ? Math.pow(a / b, 1 / 12) - 1 : null;
          };
          return { mt: D.F.pct(g("MT"), 2), br: D.F.pct(g(null), 2) };
        },
        texto: "Entre os censos de 2010 e 2022 a população do estado cresceu <b>{mt}</b> ao ano, contra <b>{br}</b> no Brasil. Para um retrato completo, abra <b>Relatório em PDF</b>, no menu Ferramentas, e gere o PDF de Mato Grosso.",
        fonte: "IBGE: Censos 2010 e 2022",
      },
    ],
  },
];
