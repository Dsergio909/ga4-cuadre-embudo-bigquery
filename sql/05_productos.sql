-- 05_productos.sql
-- ¿Qué productos salen mucho en pantalla y se compran poco?
-- Por producto: en cuántas sesiones salió en pantalla, en cuántas se agregó al carrito y en cuántas se compró.
--
-- Qué se puede saber y qué no. En esta muestra, items no siempre es «el producto» del evento:
--   view_item   : trae la LISTA de la página (hasta 12 productos) y a veces ninguno. No dice cuál abrió la
--                 persona. Por eso la columna es sesiones_en_pantalla: el producto venía en la lista de la
--                 página. No significa que lo haya mirado.
--   add_to_cart : también trae la lista, pero en parte de los eventos UN solo producto viene con
--                 quantity > 0. Ese es el que cuento como agregado. En los demás no se sabe cuál fue y no
--                 cuentan para ningún producto: sesiones_carrito es un mínimo.
--   purchase    : aquí items sí son los productos de la compra.
-- Los conteos que lo muestran salen de sql/chequeos/lista_de_productos.sql (evidencia/lista_de_productos.md).
--
-- El producto es el NOMBRE limpio, no el item_id: en la muestra real la lista de la página y la compra del
-- mismo producto casi nunca llegan con el mismo item_id (la lista trae ids tipo GGOE... y las compras ids
-- numéricos), así que agrupar por item_id deja las pantallas en una fila y las compras en otra.
-- Nombre limpio: sin espacios a los lados y con &quot; escrito como " (en la muestra hay nombres
-- que solo difieren en eso). item_ids_distintos dice cuántos item_id distintos se juntaron bajo
-- ese nombre. Límite: dos productos distintos que se llamen igual quedan en una sola fila.
-- Una sesión cuenta una vez por producto, aunque salga o se compre con dos item_id distintos.
-- Los porcentajes son sobre las sesiones en que el producto SALIÓ EN PANTALLA:
--   pct_pantalla_a_carrito = sesiones en que salió y se agregó  / sesiones en que salió
--   pct_pantalla_a_compra  = sesiones en que salió y se compró  / sesiones en que salió
-- No son tasas de conversión de la ficha del producto: esa no se puede sacar de esta muestra.
-- Así ninguno pasa de 100, aunque haya compras de un producto que no salió en ninguna lista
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
    AND (event_name IN ('view_item', 'purchase')
         OR (event_name = 'add_to_cart' AND i.quantity > 0))  -- del carrito, solo el producto marcado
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
    LOGICAL_OR(event_name = 'view_item') AS en_pantalla,
    LOGICAL_OR(event_name = 'add_to_cart') AS agregado,
    LOGICAL_OR(event_name = 'purchase') AS comprado
  FROM con_sesion
  GROUP BY item_name, user_pseudo_id, ga_session_id
),

por_nombre AS (
  SELECT
    item_name,
    COUNTIF(en_pantalla) AS sesiones_en_pantalla,
    COUNTIF(agregado) AS sesiones_carrito,
    COUNTIF(comprado) AS sesiones_compra,
    ROUND(SAFE_DIVIDE(100 * COUNTIF(en_pantalla AND agregado), COUNTIF(en_pantalla)), 2) AS pct_pantalla_a_carrito,
    ROUND(SAFE_DIVIDE(100 * COUNTIF(en_pantalla AND comprado), COUNTIF(en_pantalla)), 2) AS pct_pantalla_a_compra
  FROM por_sesion
  GROUP BY item_name
)

SELECT
  n.item_name,
  d.item_ids_distintos,
  n.sesiones_en_pantalla,
  n.sesiones_carrito,
  n.sesiones_compra,
  n.pct_pantalla_a_carrito,
  n.pct_pantalla_a_compra
FROM por_nombre AS n
JOIN ids_por_nombre AS d ON d.item_name = n.item_name
ORDER BY n.sesiones_en_pantalla DESC, n.item_name
