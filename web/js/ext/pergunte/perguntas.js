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
    titulo: "Renda do trabalho vs IDEB, por estado",
    sql: `SELECT state AS uf,
       round(sum(work_income * pop_censo2022) / sum(pop_censo2022)) AS renda_trabalho_2022,
       round(sum(ideb_2023 * population) / sum(population), 2) AS ideb_2023,
       round(corr(work_income, ideb_2023), 2) AS correlacao_entre_municipios
FROM municipios
WHERE work_income IS NOT NULL AND ideb_2023 IS NOT NULL
GROUP BY state
ORDER BY renda_trabalho_2022 DESC`,
  },
  {
    id: "renda_ideb_geral", grupo: "Educação",
    titulo: "A renda explica o IDEB? (correlação e reta)",
    sql: `SELECT count(*) AS municipios,
       round(corr(ln(work_income), ideb_2023), 3) AS correlacao_log_renda_ideb,
       round(regr_slope(ideb_2023, ln(work_income)), 2) AS ideb_a_mais_por_log_renda,
       round(regr_r2(ideb_2023, ln(work_income)), 3) AS r2
FROM municipios
WHERE work_income > 0 AND ideb_2023 IS NOT NULL`,
  },
  {
    id: "ideb_surpresa", grupo: "Educação",
    titulo: "IDEB acima do esperado para a renda (top 15, mais de 20 mil hab.)",
    sql: `WITH r AS (
  SELECT regr_slope(ideb_2023, ln(work_income)) AS b, regr_intercept(ideb_2023, ln(work_income)) AS a
  FROM municipios WHERE work_income > 0 AND ideb_2023 IS NOT NULL)
SELECT geoid, name AS municipio, state AS uf, ideb_2023,
       round(a + b * ln(work_income), 2) AS ideb_esperado,
       round(ideb_2023 - (a + b * ln(work_income)), 2) AS acima_do_esperado
FROM municipios, r
WHERE work_income > 0 AND ideb_2023 IS NOT NULL AND population > 20000
ORDER BY acima_do_esperado DESC
LIMIT 15`,
  },
  {
    id: "prev_cresc", grupo: "Economia",
    titulo: "Quem mais deve crescer até 2026 (previsão, mais de 100 mil hab.)",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       round(cresc_prev_2026 * 100, 1) AS crescimento_previsto_pct,
       round(pib_prev_2026 / 1e9, 2) AS pib_previsto_2026_bi
FROM municipios
WHERE population > 100000 AND cresc_prev_2026 IS NOT NULL
ORDER BY cresc_prev_2026 DESC
LIMIT 15`,
  },
  {
    id: "prev_uf", grupo: "Economia",
    titulo: "PIB previsto 2026 por estado (estimativa)",
    sql: `SELECT state AS uf,
       round(sum(pib_prev_2026) / 1e9, 1) AS pib_previsto_2026_bi,
       round(sum(pib_prev_2026) / sum(population)) AS pib_per_capita_previsto,
       round((sum(pib_prev_2026) / sum(pib_prev_2026 / (1 + cresc_prev_2026)) - 1) * 100, 1) AS crescimento_2023_2026_pct
FROM municipios
WHERE pib_prev_2026 IS NOT NULL
GROUP BY state
ORDER BY pib_previsto_2026_bi DESC`,
  },
  {
    id: "agro", grupo: "Economia",
    titulo: "Capitais do agro: maior peso da agropecuária (mais de 50 mil hab.)",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       round(agro_share * 100, 1) AS agro_pct_do_pib,
       income AS pib_per_capita
FROM municipios
WHERE population > 50000
ORDER BY agro_share DESC
LIMIT 15`,
  },
  {
    id: "emprego", grupo: "Economia",
    titulo: "Onde o emprego formal mais cresceu (RAIS 2024 → 2025, mais de 20 mil hab.)",
    sql: `SELECT geoid, name AS municipio, state AS uf,
       formal_jobs AS empregos_2024, vinculos_rais_2025 AS empregos_2025,
       round((vinculos_rais_2025 / formal_jobs - 1) * 100, 1) AS variacao_pct
FROM municipios
WHERE population > 20000 AND formal_jobs > 2000 AND vinculos_rais_2025 IS NOT NULL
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
       round(sum(gdp) / sum(population)) AS pib_per_capita_2021,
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
    titulo: "Internet em casa vs ensino superior (correlação por região)",
    sql: `SELECT regiao, count(*) AS municipios,
       round(corr(broadband, bachelors), 2) AS correlacao,
       round(avg(broadband) * 100, 1) AS internet_media_pct,
       round(avg(bachelors) * 100, 1) AS superior_medio_pct
FROM municipios
GROUP BY regiao
ORDER BY correlacao DESC`,
  },
];

export const REGIAO = {
  1: "Norte", 2: "Nordeste", 3: "Sudeste", 4: "Sul", 5: "Centro-Oeste",
};
