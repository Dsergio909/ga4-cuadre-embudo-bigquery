-- control_totales.sql
-- Control por otro camino: los mismos totales que 02_diario.sql y 04_cuadre.sql,
-- calculados en una sola pasada, sin CTE ni agrupaciones intermedias.
-- Una prueba exige que coincidan. Si no coinciden, alguna consulta cuenta mal.

SELECT
  COUNT(*) AS eventos,
  COUNT(DISTINCT event_date) AS dias_con_datos,
  COUNTIF(event_name = 'purchase') AS compras,
  ROUND(SUM(CASE WHEN event_name = 'purchase' THEN IFNULL(ecommerce.purchase_revenue, 0) ELSE 0 END), 2) AS ingreso_compras,
  MIN(PARSE_DATE('%Y%m%d', event_date)) AS primera_fecha,
  MAX(PARSE_DATE('%Y%m%d', event_date)) AS ultima_fecha
FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
