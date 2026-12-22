-- 02_diario.sql
-- Día a día y por dispositivo: usuarios, sesiones, compras e ingreso, con media móvil de 7 días.
--
-- Definiciones:
--   usuario = user_pseudo_id (un navegador o dispositivo, no una persona).
--   sesión  = user_pseudo_id + ga_session_id. Los eventos sin ga_session_id no cuentan como sesión.
--   compra  = un evento purchase (los transaction_id repetidos cuentan las dos veces;
--             04_cuadre.sql los separa).
--   ingreso = suma de ecommerce.purchase_revenue de esos eventos.
-- La fecha es event_date, que GA4 escribe en la zona horaria de la propiedad.
-- event_timestamp está en microsegundos UTC, por eso no se usa para el día.

WITH eventos AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS fecha,
    COALESCE(NULLIF(device.category, ''), '(sin dato)') AS dispositivo,
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    event_name,
    ecommerce.purchase_revenue AS ingreso_compra
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),

por_dia AS (
  SELECT
    fecha,
    dispositivo,
    COUNT(DISTINCT user_pseudo_id) AS usuarios,
    COUNT(DISTINCT IF(ga_session_id IS NULL, NULL,
                      CONCAT(user_pseudo_id, '-', CAST(ga_session_id AS STRING)))) AS sesiones,
    COUNTIF(event_name = 'purchase') AS compras,
    SUM(IF(event_name = 'purchase', COALESCE(ingreso_compra, 0), 0)) AS ingreso
  FROM eventos
  GROUP BY fecha, dispositivo
)

SELECT
  fecha,
  dispositivo,
  usuarios,
  sesiones,
  compras,
  ROUND(ingreso, 2) AS ingreso,
  -- Media móvil de 7 días de calendario: los días sin compras cuentan como 0.
  -- Antes del 7-nov-2020 no hay 7 días completos en el rango, así que queda vacía.
  IF(fecha >= DATE '2020-11-07',
     ROUND(SUM(ingreso) OVER (
       PARTITION BY dispositivo
       ORDER BY UNIX_DATE(fecha)
       RANGE BETWEEN 6 PRECEDING AND CURRENT ROW
     ) / 7, 2),
     NULL) AS ingreso_media_movil_7d
FROM por_dia
ORDER BY fecha, dispositivo
