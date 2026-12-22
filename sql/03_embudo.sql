-- 03_embudo.sql
-- ¿En qué paso del embudo se cae la compra? Total, por dispositivo y por país.
--
-- Embudo ORDENADO por sesión (user_pseudo_id + ga_session_id):
--   1 session_start → 2 view_item → 3 add_to_cart → 4 begin_checkout
--   → 5 add_shipping_info → 6 add_payment_info → 7 purchase
-- Para cada paso se toma la primera vez que pasó en la sesión (MIN(event_timestamp)).
-- Un paso cuenta solo si el paso anterior contó y pasó antes o en el mismo instante.
-- Así, una sesión que paga sin haber agregado al carrito se queda en el paso 2.
-- Se usa "<=" porque GA4 puede poner el mismo event_timestamp a dos eventos seguidos.
-- Las sesiones sin session_start o sin ga_session_id no entran (01_calidad.sql dice cuántas son).
-- Los pasos son EVENTOS, no lo que hizo la persona. view_item se llama «ver un producto», pero en esta muestra
-- también llega desde páginas con una lista de productos, y a veces sin ninguno: llegar al paso 2 quiere decir
-- que la sesión tuvo un view_item, no que alguien abrió la ficha de un producto (sql/chequeos/lista_de_productos.sql).
-- Dispositivo y país: los del primer evento de la sesión.

WITH eventos AS (
  SELECT
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    event_name,
    event_timestamp,
    COALESCE(NULLIF(device.category, ''), '(sin dato)') AS dispositivo,
    COALESCE(NULLIF(geo.country, ''), '(sin dato)') AS pais
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),

con_sesion AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    event_name,
    event_timestamp,
    dispositivo,
    pais,
    ROW_NUMBER() OVER (
      PARTITION BY user_pseudo_id, ga_session_id
      ORDER BY event_timestamp, event_name
    ) AS orden_en_sesion
  FROM eventos
  WHERE ga_session_id IS NOT NULL
),

tiempos AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    MAX(IF(orden_en_sesion = 1, dispositivo, NULL)) AS dispositivo,
    MAX(IF(orden_en_sesion = 1, pais, NULL)) AS pais,
    MIN(IF(event_name = 'session_start', event_timestamp, NULL)) AS t1,
    MIN(IF(event_name = 'view_item', event_timestamp, NULL)) AS t2,
    MIN(IF(event_name = 'add_to_cart', event_timestamp, NULL)) AS t3,
    MIN(IF(event_name = 'begin_checkout', event_timestamp, NULL)) AS t4,
    MIN(IF(event_name = 'add_shipping_info', event_timestamp, NULL)) AS t5,
    MIN(IF(event_name = 'add_payment_info', event_timestamp, NULL)) AS t6,
    MIN(IF(event_name = 'purchase', event_timestamp, NULL)) AS t7
  FROM con_sesion
  GROUP BY user_pseudo_id, ga_session_id
),

-- Cada paso exige el anterior: si p3 es 0, p4 a p7 también son 0.
pasos AS (
  SELECT
    dispositivo,
    pais,
    1 AS p1,
    IF(t2 >= t1, 1, 0) AS p2,
    IF(t2 >= t1 AND t3 >= t2, 1, 0) AS p3,
    IF(t2 >= t1 AND t3 >= t2 AND t4 >= t3, 1, 0) AS p4,
    IF(t2 >= t1 AND t3 >= t2 AND t4 >= t3 AND t5 >= t4, 1, 0) AS p5,
    IF(t2 >= t1 AND t3 >= t2 AND t4 >= t3 AND t5 >= t4 AND t6 >= t5, 1, 0) AS p6,
    IF(t2 >= t1 AND t3 >= t2 AND t4 >= t3 AND t5 >= t4 AND t6 >= t5 AND t7 >= t6, 1, 0) AS p7
  FROM tiempos
  WHERE t1 IS NOT NULL
),

por_corte AS (
  SELECT 'total' AS corte, 'total' AS valor,
         SUM(p1) AS s1, SUM(p2) AS s2, SUM(p3) AS s3, SUM(p4) AS s4, SUM(p5) AS s5, SUM(p6) AS s6, SUM(p7) AS s7
  FROM pasos
  UNION ALL
  SELECT 'dispositivo', dispositivo,
         SUM(p1), SUM(p2), SUM(p3), SUM(p4), SUM(p5), SUM(p6), SUM(p7)
  FROM pasos
  GROUP BY dispositivo
  UNION ALL
  SELECT 'pais', pais,
         SUM(p1), SUM(p2), SUM(p3), SUM(p4), SUM(p5), SUM(p6), SUM(p7)
  FROM pasos
  GROUP BY pais
),

-- De ancho a largo: una fila por corte, valor y paso (el CSV y el tablero lo leen así).
largo AS (
  SELECT corte, valor, 1 AS paso_orden, 'session_start' AS paso, s1 AS sesiones FROM por_corte
  UNION ALL SELECT corte, valor, 2, 'view_item', s2 FROM por_corte
  UNION ALL SELECT corte, valor, 3, 'add_to_cart', s3 FROM por_corte
  UNION ALL SELECT corte, valor, 4, 'begin_checkout', s4 FROM por_corte
  UNION ALL SELECT corte, valor, 5, 'add_shipping_info', s5 FROM por_corte
  UNION ALL SELECT corte, valor, 6, 'add_payment_info', s6 FROM por_corte
  UNION ALL SELECT corte, valor, 7, 'purchase', s7 FROM por_corte
)

SELECT
  corte,
  valor,
  paso_orden,
  paso,
  sesiones,
  -- Qué parte de las sesiones del paso anterior llegó a este (el paso 1 es la base: 100).
  ROUND(COALESCE(
    SAFE_DIVIDE(100 * sesiones,
                LAG(sesiones) OVER (PARTITION BY corte, valor ORDER BY paso_orden)),
    IF(paso_orden = 1, 100, NULL)), 2) AS pct_del_anterior,
  ROUND(SAFE_DIVIDE(100 * sesiones,
                    FIRST_VALUE(sesiones) OVER (PARTITION BY corte, valor ORDER BY paso_orden)), 2) AS pct_del_inicio,
  -- Cuántas sesiones se perdieron entre el paso anterior y este.
  COALESCE(LAG(sesiones) OVER (PARTITION BY corte, valor ORDER BY paso_orden) - sesiones, 0) AS caida_sesiones
FROM largo
ORDER BY corte, valor, paso_orden
