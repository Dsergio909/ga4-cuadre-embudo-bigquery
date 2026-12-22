-- 00_perfil.sql
-- ¿Cuántas tablas diarias events_YYYYMMDD tiene la muestra, de qué fechas, cuántas filas y cuántos bytes?
-- Sale de los metadatos del dataset (__TABLES__), sin leer los eventos.
-- Ninguna cifra de tamaño se publica antes de que esta consulta la dé.
--
-- Ojo: size_bytes es lo que ocupa la tabla guardada. No es lo que cobra una consulta:
-- BigQuery cobra solo las columnas que se piden, y eso lo dice el dry run de cada archivo.

WITH tablas AS (
  SELECT
    table_id,
    PARSE_DATE('%Y%m%d', SUBSTR(table_id, 8)) AS fecha_tabla,
    SUBSTR(table_id, 8) AS sufijo,
    row_count,
    size_bytes
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.__TABLES__`  -- FUENTE
  WHERE REGEXP_CONTAINS(table_id, '^events_[0-9]{8}$')
)

SELECT
  COUNT(*) AS tablas_dataset,
  MIN(fecha_tabla) AS primera_tabla,
  MAX(fecha_tabla) AS ultima_tabla,
  -- El rango del análisis va como constante, igual que el filtro _TABLE_SUFFIX de las demás consultas.
  COUNTIF(sufijo BETWEEN '20201101' AND '20210131') AS tablas_en_rango,
  SUM(IF(sufijo BETWEEN '20201101' AND '20210131', row_count, 0)) AS filas_en_rango,
  SUM(IF(sufijo BETWEEN '20201101' AND '20210131', size_bytes, 0)) AS bytes_en_rango,
  SUM(size_bytes) AS bytes_dataset
FROM tablas
