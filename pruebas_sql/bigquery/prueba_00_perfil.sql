-- PRUEBA PARA BIGQUERY de sql/00_perfil.sql. Generada por scripts/generar_pruebas_bigquery.py: no editar a mano.
-- Usa los datos FICTICIOS de pruebas_sql/eventos_prueba.json escritos como literales: no lee ninguna tabla.
-- Resultado esperado: una fila con coincide = true.
WITH tablas_prueba AS (
  SELECT 'events_20201101' AS table_id, 10 AS row_count, 10000 AS size_bytes
  UNION ALL SELECT 'events_20201102' AS table_id, 7 AS row_count, 7000 AS size_bytes
  UNION ALL SELECT 'events_20201215' AS table_id, 9 AS row_count, 9000 AS size_bytes
  UNION ALL SELECT 'events_20201218' AS table_id, 7 AS row_count, 7000 AS size_bytes
  UNION ALL SELECT 'events_20201222' AS table_id, 2 AS row_count, 2000 AS size_bytes
  UNION ALL SELECT 'events_20210131' AS table_id, 3 AS row_count, 3000 AS size_bytes
  UNION ALL SELECT 'events_20210201' AS table_id, 3 AS row_count, 3000 AS size_bytes
),

obtenido AS (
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
    FROM tablas_prueba  -- FUENTE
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
),

obtenido_texto AS (
  SELECT CONCAT(COALESCE(FORMAT('%.6f', CAST(tablas_dataset AS FLOAT64)), ''), '|', COALESCE(CAST(primera_tabla AS STRING), ''), '|', COALESCE(CAST(ultima_tabla AS STRING), ''), '|', COALESCE(FORMAT('%.6f', CAST(tablas_en_rango AS FLOAT64)), ''), '|', COALESCE(FORMAT('%.6f', CAST(filas_en_rango AS FLOAT64)), ''), '|', COALESCE(FORMAT('%.6f', CAST(bytes_en_rango AS FLOAT64)), ''), '|', COALESCE(FORMAT('%.6f', CAST(bytes_dataset AS FLOAT64)), '')) AS fila
  FROM obtenido
),

esperado AS (
  SELECT '7.000000|2020-11-01|2021-02-01|6.000000|38.000000|38000.000000|41000.000000' AS fila
)

SELECT
  (SELECT COUNT(*) FROM obtenido_texto) AS filas_obtenidas,
  (SELECT COUNT(*) FROM esperado) AS filas_esperadas,
  COALESCE((SELECT STRING_AGG(fila, '\n' ORDER BY fila) FROM obtenido_texto), '')
    = COALESCE((SELECT STRING_AGG(fila, '\n' ORDER BY fila) FROM esperado), '') AS coincide
