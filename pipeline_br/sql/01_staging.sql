-- Camada staging: uma tabela por arquivo bruto, só tipagem e nomes limpos (nenhuma regra de negócio).
-- As tabelas raw_* são registradas pelo warehouse.py (CSV lido pelo DuckDB; XLS, GeoJSON e pickle via Python).

CREATE OR REPLACE TABLE stg_pib_municipal AS
SELECT
    lpad(CAST(cod AS VARCHAR), 7, '0')          AS cod_municipio,
    regexp_replace(nome, ' - [A-Z]{2}$', '')    AS nome,
    CAST(ano AS INTEGER)                        AS ano,
    CAST(pib AS DOUBLE) * 1000                  AS pib,
    CAST(vab_agro AS DOUBLE) * 1000             AS vab_agro,
    CAST(vab_industria AS DOUBLE) * 1000        AS vab_industria,
    CAST(vab_servicos AS DOUBLE) * 1000         AS vab_servicos,
    CAST(vab_adm_publica AS DOUBLE) * 1000      AS vab_adm_publica,
    CAST(impostos AS DOUBLE) * 1000             AS impostos,
    CAST(populacao AS DOUBLE)                   AS populacao,
    CAST(vab_negativo AS BOOLEAN)               AS vab_negativo
FROM raw_pib_municipal;

CREATE OR REPLACE TABLE stg_perfil AS
SELECT lpad(CAST(cod AS VARCHAR), 7, '0') AS cod_municipio, CAST(grupo AS INTEGER) AS grupo, perfil
FROM raw_perfil WHERE cod IS NOT NULL;

CREATE OR REPLACE TABLE stg_idhm AS
SELECT lpad(CAST("Código" AS VARCHAR), 7, '0') AS cod_municipio, "Sigla" AS uf, CAST(idh AS DOUBLE) AS idhm_2010
FROM raw_idhm WHERE idh IS NOT NULL;

CREATE OR REPLACE TABLE stg_sede AS
SELECT lpad(CAST(codigo_ibge AS VARCHAR), 7, '0') AS cod_municipio, nome,
       CAST(latitude AS DOUBLE) AS lat, CAST(longitude AS DOUBLE) AS lon,
       capital = 1 AS capital_estadual, lpad(CAST(codigo_uf AS VARCHAR), 2, '0') AS cod_uf, ddd, fuso_horario
FROM raw_sede;

CREATE OR REPLACE TABLE stg_rm AS
SELECT DISTINCT tipo, cod_categoria, nome_categoria, cod_municipio
FROM raw_rm;

CREATE OR REPLACE TABLE stg_malha AS
SELECT cod_municipio, nome, area_km2 FROM raw_malha;

CREATE OR REPLACE TABLE stg_usina AS
SELECT gppd_idnr AS id_usina, name AS nome, CAST(capacity_mw AS DOUBLE) AS capacidade_mw,
       CAST(latitude AS DOUBLE) AS lat, CAST(longitude AS DOUBLE) AS lon, primary_fuel AS combustivel,
       TRY_CAST(split_part(CAST(commissioning_year AS VARCHAR), '.', 1) AS INTEGER) AS ano_inicio, owner AS proprietario
FROM raw_gppd WHERE country = 'BRA';

CREATE OR REPLACE TABLE stg_municipio_hex AS
SELECT cod_municipio, cell, n_pontos FROM raw_municipio_hex;

CREATE OR REPLACE TABLE stg_hex AS
SELECT * FROM raw_hex;
