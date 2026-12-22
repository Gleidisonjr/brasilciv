// Perguntas prontas do "Pergunte ao mapa": cada uma vira SQL (DuckDB) sobre a tabela `municipios`
// (uma linha por município, as colunas de data/counties.json + `regiao`). Consultas que listam municípios
// devolvem `geoid`, e o mapa realça esses municípios; consultas por UF devolvem `uf`, e o mapa realça os estados.

export const PERGUNTAS = [
  {
    id: "bois", grupo: "Campo",
    titulo: "10 municípios com mais bois por habitante",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       bovinos_2025 AS bois,
       round(bovinos_2025 / population, 1) AS bois_por_habitante
FROM municipios
WHERE population > 0 AND bovinos_2025 IS NOT NULL
ORDER BY bois_por_habitante DESC
LIMIT 10`,
  },
  {
    id: "renda_ideb", grupo: "Educação",
    titulo: "Renda do trabalho e IDEB, por estado",
    sql: `SELECT state AS uf,
       round(sum(work_income * pop_censo2022) / sum(pop_censo2022)) AS renda_trabalho_2022,
       round(sum(ideb_2023 * population) / sum(population), 2) AS ideb_2023
FROM municipios
WHERE work_income IS NOT NULL AND ideb_2023 IS NOT NULL
GROUP BY state
ORDER BY renda_trabalho_2022 DESC`,
  },
  {
    id: "renda_ideb_geral", grupo: "Educação",
    titulo: "IDEB do município do meio em cada faixa de renda",
    // Comparação descritiva: municípios em cinco grupos de mesmo tamanho pela renda. Não indica causa.
    sql: `WITH faixas AS (
  SELECT work_income, ideb_2023, ntile(5) OVER (ORDER BY work_income) AS faixa
  FROM municipios
  WHERE work_income IS NOT NULL AND ideb_2023 IS NOT NULL
)
SELECT faixa AS faixa_de_renda, count(*) AS municipios,
       round(min(work_income)) AS renda_de, round(max(work_income)) AS renda_ate,
       round(median(ideb_2023), 1) AS ideb_mediano_2023
FROM faixas
GROUP BY faixa
ORDER BY faixa`,
  },
  {
    id: "agro", grupo: "Economia",
    titulo: "Capitais do agro: maior peso da agropecuária (mais de 50 mil hab.)",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       round(agro_share * 100, 1) AS agro_pct_do_valor_adicionado,
       income AS pib_per_capita
FROM municipios
WHERE population > 50000
ORDER BY agro_share DESC
LIMIT 15`,
  },
  {
    id: "emprego", grupo: "Economia",
    titulo: "Onde o emprego formal mais cresceu (RAIS, 2015 a 2025, mais de 20 mil hab.)",
    aviso: "Altas muito grandes podem vir de mudança na forma de registro da RAIS, principalmente na administração pública, e não de vagas novas. Não verificamos caso a caso.",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       emprego_rais_2015 AS empregos_2015, emprego_rais_2015 + ss_variacao AS empregos_2025,
       round(ss_variacao / emprego_rais_2015 * 100, 1) AS variacao_pct
FROM municipios
WHERE population > 20000 AND emprego_rais_2015 > 2000 AND ss_variacao IS NOT NULL
ORDER BY variacao_pct DESC
LIMIT 15`,
  },
  {
    id: "uti", grupo: "Saúde",
    titulo: "Mais leitos de UTI por 10 mil habitantes (mais de 50 mil hab.)",
    sql: `SELECT geoid, name AS municipio, state AS uf, leitos_uti,
       round(leitos_uti / population * 1e4, 1) AS uti_por_10_mil
FROM municipios
WHERE population > 50000 AND leitos_uti IS NOT NULL
ORDER BY uti_por_10_mil DESC
LIMIT 15`,
  },
  {
    id: "sem_uti", grupo: "Saúde",
    titulo: "Maiores municípios sem nenhum leito de UTI",
    sql: `SELECT geoid, name AS municipio, state AS uf, population AS populacao, leitos_hosp
FROM municipios
WHERE coalesce(leitos_uti, 0) = 0
ORDER BY population DESC
LIMIT 15`,
  },
  {
    id: "bolsa", grupo: "Social",
    titulo: "Bolsa Família: mais famílias por 100 habitantes",
    sql: `SELECT geoid, name AS municipio, state AS uf, bf_familias AS familias,
       round(bf_familias / population * 100, 1) AS familias_por_100_hab
FROM municipios
WHERE population > 0 AND bf_familias IS NOT NULL
ORDER BY familias_por_100_hab DESC
LIMIT 15`,
  },
  {
    id: "regioes", grupo: "Social",
    titulo: "Resumo por região",
    sql: `SELECT regiao, count(*) AS municipios, sum(population) AS populacao,
       round(sum(income * pop_censo2022) / sum(pop_censo2022)) AS pib_per_capita_2023,
       round(sum(bf_familias) / sum(population) * 100, 1) AS bolsa_familia_por_100_hab,
       round(sum(veiculos_2026) / sum(population) * 100, 1) AS veiculos_por_100_hab
FROM municipios
GROUP BY regiao
ORDER BY populacao DESC`,
  },
  {
    id: "velhos", grupo: "Pessoas",
    titulo: "Municípios mais envelhecidos (65+ em 2025)",
    sql: `SELECT geoid, name AS municipio, state AS uf, population AS populacao,
       round(idosos_65_2025 * 100, 1) AS pct_65_mais
FROM municipios
WHERE population > 5000 AND idosos_65_2025 IS NOT NULL
ORDER BY pct_65_mais DESC
LIMIT 15`,
  },
  {
    id: "carros", grupo: "Pessoas",
    titulo: "Veículos por 100 habitantes, por estado (out/2026)",
    sql: `SELECT state AS uf,
       round(sum(veiculos_2026) / sum(population) * 100, 1) AS veiculos_por_100_hab,
       round(sum(idade_frota_2026 * veiculos_2026) / sum(veiculos_2026), 1) AS idade_media_frota
FROM municipios
WHERE veiculos_2026 IS NOT NULL
GROUP BY state
ORDER BY veiculos_por_100_hab DESC`,
  },
  {
    id: "internet", grupo: "Pessoas",
    titulo: "Internet em casa e ensino superior, por região",
    sql: `SELECT regiao, count(*) AS municipios,
       round(avg(broadband) * 100, 1) AS internet_media_pct,
       round(avg(bachelors) * 100, 1) AS superior_medio_pct
FROM municipios
GROUP BY regiao
ORDER BY internet_media_pct DESC`,
  },
];

export const REGIAO = {
  1: "Norte", 2: "Nordeste", 3: "Sudeste", 4: "Sul", 5: "Centro-Oeste",
};
