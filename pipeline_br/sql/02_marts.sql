-- Camada marts: o modelo dimensional usado por análises (e o que web/data deriva).

CREATE OR REPLACE TABLE dim_uf AS
SELECT cod_uf, sigla, nome, regiao FROM raw_uf;

CREATE OR REPLACE TABLE dim_regiao_metropolitana AS
WITH m AS (
    SELECT r.tipo || r.cod_categoria AS id_rm, r.tipo, r.nome_categoria AS nome, r.cod_municipio, p.populacao
    FROM stg_rm r LEFT JOIN stg_pib_municipal p USING (cod_municipio)
)
SELECT id_rm, any_value(tipo) AS tipo, any_value(nome) AS nome, count(*) AS n_municipios,
       sum(populacao) AS populacao
FROM m GROUP BY id_rm;

CREATE OR REPLACE TABLE bridge_municipio_rm AS
SELECT DISTINCT tipo || cod_categoria AS id_rm, cod_municipio FROM stg_rm;

CREATE OR REPLACE TABLE dim_municipio AS
SELECT
    p.cod_municipio,
    coalesce(s.nome, p.nome)                         AS nome,
    u.sigla                                          AS uf,
    substr(p.cod_municipio, 1, 2)                    AS cod_uf,
    u.regiao,
    s.lat, s.lon,
    coalesce(s.capital_estadual, FALSE)              AS capital_estadual,
    p.cod_municipio = '5300108'                      AS capital_federal,
    m.area_km2,
    m.cod_municipio IS NOT NULL                      AS tem_poligono,
    pf.perfil                                        AS perfil_economico,
    i.idhm_2010,
    c.id_cidade
FROM stg_pib_municipal p
LEFT JOIN stg_sede s USING (cod_municipio)
LEFT JOIN stg_malha m USING (cod_municipio)
LEFT JOIN stg_perfil pf USING (cod_municipio)
LEFT JOIN stg_idhm i USING (cod_municipio)
LEFT JOIN dim_uf u ON u.cod_uf = substr(p.cod_municipio, 1, 2)
LEFT JOIN raw_cidade_municipio c USING (cod_municipio);

CREATE OR REPLACE TABLE fct_pib_municipal AS
SELECT cod_municipio, ano, pib, vab_agro, vab_industria, vab_servicos, vab_adm_publica, impostos, populacao,
       pib / nullif(populacao, 0) AS pib_per_capita,
       vab_agro + vab_industria + vab_servicos + vab_adm_publica AS vab_total,
       vab_negativo
FROM stg_pib_municipal;

CREATE OR REPLACE TABLE dim_cidade AS
SELECT * FROM raw_cidade;

CREATE OR REPLACE TABLE fct_usina AS
SELECT u.*, h.cell, h.cod_municipio
FROM stg_usina u LEFT JOIN raw_usina_hex h USING (id_usina);

CREATE OR REPLACE TABLE bridge_municipio_hex AS
SELECT cod_municipio, cell, n_pontos,
       n_pontos / sum(n_pontos) OVER (PARTITION BY cod_municipio) AS parcela_do_municipio,
       n_pontos / sum(n_pontos) OVER (PARTITION BY cell)          AS parcela_do_hex
FROM stg_municipio_hex;

CREATE OR REPLACE TABLE dim_hex AS
SELECT * FROM stg_hex;

-- Uma visão analítica pronta: indicadores por UF a partir dos fatos municipais.
CREATE OR REPLACE VIEW vw_uf_indicadores AS
SELECT d.uf, any_value(d.regiao) AS regiao, count(*) AS municipios, sum(f.populacao) AS populacao, sum(f.pib) AS pib,
       sum(f.pib) / sum(f.populacao) AS pib_per_capita,
       sum(f.vab_agro) / sum(f.vab_total) AS peso_agro,
       sum(f.vab_industria) / sum(f.vab_total) AS peso_industria,
       sum(d.idhm_2010 * f.populacao) FILTER (WHERE d.idhm_2010 IS NOT NULL)
         / sum(f.populacao) FILTER (WHERE d.idhm_2010 IS NOT NULL) AS idhm_2010_ponderado
FROM fct_pib_municipal f
JOIN dim_municipio d USING (cod_municipio)
GROUP BY d.uf;
