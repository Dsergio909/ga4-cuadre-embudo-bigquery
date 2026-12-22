-- 05_productos.sql
-- ¿Qué productos se ven mucho y se compran poco?
-- Por producto: en cuántas sesiones se vio, se agregó al carrito y se compró.
-- El producto es el NOMBRE limpio, no el item_id: en la muestra real la vista y la compra del mismo
-- producto casi nunca llegan con el mismo item_id (las vistas traen ids tipo GGOE... y las compras ids
-- numéricos), así que agrupar por item_id deja las vistas en una fila y las compras en otra.
-- Nombre limpio: sin espacios a los lados y con &quot; escrito como " (en la muestra hay nombres
-- que solo difieren en eso). item_ids_distintos dice cuántos item_id distintos se juntaron bajo
-- ese nombre. Límite: dos productos distintos que se llamen igual quedan en una sola fila.
-- Una sesión cuenta una vez por producto, aunque lo vea o lo compre con dos item_id distintos.
-- Las tasas se calculan sobre las sesiones que VIERON el producto:
--   tasa_carrito_pct = sesiones que lo vieron y lo agregaron / sesiones que lo vieron
--   tasa_compra_pct  = sesiones que lo vieron y lo compraron / sesiones que lo vieron
-- Así ninguna tasa pasa de 100, aunque haya compras sin vista registrada
-- (esas sí cuentan en sesiones_compra).
-- Sesión = user_pseudo_id + ga_session_id; los eventos sin ga_session_id no entran.
-- item_id e item_name NULL o '' (también un nombre que queda vacío al limpiarlo) son el mismo
-- dato que falta: los dos se escriben '(sin dato)'.

WITH productos_evento AS (
  SELECT
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    event_name,
    COALESCE(NULLIF(i.item_id, ''), '(sin dato)') AS item_id,
    COALESCE(NULLIF(TRIM(REPLACE(i.item_name, '&quot;', '"')), ''), '(sin dato)') AS item_name
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`, UNNEST(items) AS i  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name IN ('view_item', 'add_to_cart', 'purchase')
),

con_sesion AS (
  SELECT item_id, item_name, user_pseudo_id, ga_session_id, event_name
  FROM productos_evento
  WHERE ga_session_id IS NOT NULL
),

ids_por_nombre AS (
  SELECT
    item_name,
    COUNT(DISTINCT item_id) AS item_ids_distintos
  FROM con_sesion
  GROUP BY item_name
),

por_sesion AS (
  SELECT
    item_name,
    user_pseudo_id,
    ga_session_id,
    LOGICAL_OR(event_name = 'view_item') AS vio,
    LOGICAL_OR(event_name = 'add_to_cart') AS agrego,
    LOGICAL_OR(event_name = 'purchase') AS compro
  FROM con_sesion
  GROUP BY item_name, user_pseudo_id, ga_session_id
),

por_nombre AS (
  SELECT
    item_name,
    COUNTIF(vio) AS sesiones_vista,
    COUNTIF(agrego) AS sesiones_carrito,
    COUNTIF(compro) AS sesiones_compra,
    ROUND(SAFE_DIVIDE(100 * COUNTIF(vio AND agrego), COUNTIF(vio)), 2) AS tasa_carrito_pct,
    ROUND(SAFE_DIVIDE(100 * COUNTIF(vio AND compro), COUNTIF(vio)), 2) AS tasa_compra_pct
  FROM por_sesion
  GROUP BY item_name
)

SELECT
  n.item_name,
  d.item_ids_distintos,
  n.sesiones_vista,
  n.sesiones_carrito,
  n.sesiones_compra,
  n.tasa_carrito_pct,
  n.tasa_compra_pct
FROM por_nombre AS n
JOIN ids_por_nombre AS d ON d.item_name = n.item_name
ORDER BY n.sesiones_vista DESC, n.item_name
