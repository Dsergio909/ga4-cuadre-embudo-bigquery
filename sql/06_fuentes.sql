-- 06_fuentes.sql
-- Ingreso y sesiones por fuente y medio de adquisición del usuario.
--
-- Ojo con el significado: en el export de GA4, traffic_source es la fuente y el medio que trajeron
-- al usuario LA PRIMERA VEZ, no los de cada sesión, y no cambian aunque el usuario vuelva después
-- por otra campaña (https://support.google.com/analytics/answer/7029846, leída el 12-dic-2026).
-- Por eso esta tabla dice «el ingreso de los usuarios que llegaron por primera vez por X», no
-- «el ingreso que trajo X».
--
-- Definiciones (las mismas de 02_diario.sql):
--   usuario = user_pseudo_id; sesión = user_pseudo_id + ga_session_id (sin ga_session_id no hay sesión);
--   compra  = un evento purchase; ingreso = suma de ecommerce.purchase_revenue.
-- NULL y '' van como '(sin dato)'; '<Other>' se deja tal cual (es un valor de relleno de la muestra,
-- y 01_calidad.sql lo cuenta). Cada evento cae en el grupo de su propio traffic_source, así las
-- compras y el ingreso sumados por fuente dan el total de 02_diario.sql y control_totales.sql.

WITH eventos AS (
  SELECT
    COALESCE(NULLIF(traffic_source.source, ''), '(sin dato)') AS fuente_adquisicion,
    COALESCE(NULLIF(traffic_source.medium, ''), '(sin dato)') AS medio_adquisicion,
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    event_name,
    ecommerce.purchase_revenue AS ingreso_compra
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
)

SELECT
  fuente_adquisicion,
  medio_adquisicion,
  COUNT(DISTINCT user_pseudo_id) AS usuarios,
  COUNT(DISTINCT IF(ga_session_id IS NULL, NULL,
                    CONCAT(user_pseudo_id, '-', CAST(ga_session_id AS STRING)))) AS sesiones,
  COUNTIF(event_name = 'purchase') AS compras,
  ROUND(SUM(IF(event_name = 'purchase', COALESCE(ingreso_compra, 0), 0)), 2) AS ingreso
FROM eventos
GROUP BY fuente_adquisicion, medio_adquisicion
ORDER BY ingreso DESC, sesiones DESC, fuente_adquisicion, medio_adquisicion
