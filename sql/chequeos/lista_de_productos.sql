-- lista_de_productos.sql (chequeo)
-- ¿Lo que viene en items es el producto que la persona vio o agregó, o la lista de la página?
-- Una fila por medida: evento, medida, valor. Solo cuentas, ningún evento suelto.
--   productos      : cuántos trae items en ese evento
--   con marca      : exactamente un producto trae quantity > 0 (nunca hay dos en view_item ni en add_to_cart)
--   pares          : combinaciones distintas de sesión y producto (por nombre limpio). «pares_en_lista» es lo que
--                    contaba la primera versión de 05_productos; «pares_con_marca», lo que cuenta ahora
-- El bloque «sesion con compra» prueba si la marca sirve: de los productos marcados en el carrito y de los que
-- solo venían en la lista, cuántos se compraron en esa misma sesión.
-- pct_sin_marca por mes: la marca falta más hacia el final de la muestra.

WITH eventos AS (
  SELECT
    event_name,
    event_date,
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    COALESCE(ARRAY_LENGTH(items), 0) AS productos,
    COALESCE((SELECT COUNTIF(i.quantity > 0) FROM UNNEST(items) AS i), 0) AS marcados,
    items
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name IN ('view_item', 'add_to_cart', 'purchase')
),

con_mediana AS (
  SELECT
    event_name, event_date, user_pseudo_id, ga_session_id, productos, marcados,
    PERCENTILE_CONT(productos, 0.5) OVER (PARTITION BY event_name) AS mediana
  FROM eventos
),

por_evento AS (
  SELECT
    event_name AS evento,
    COUNT(*) AS eventos,
    COUNTIF(productos = 0) AS sin_productos,
    COUNTIF(productos = 1) AS un_producto,
    COUNTIF(productos > 1) AS varios_productos,
    ROUND(AVG(productos), 2) AS productos_promedio,
    MAX(mediana) AS productos_mediana,
    MAX(productos) AS productos_maximo,
    COUNTIF(marcados = 1) AS con_marca,
    COUNTIF(marcados = 1 AND productos > 1) AS con_marca_en_lista,
    COUNTIF(marcados = 1 AND productos = 1) AS con_marca_un_producto,
    COUNTIF(marcados = 0) AS sin_marca,
    COUNTIF(marcados > 1) AS con_varias_marcas,
    ROUND(100 * COUNTIF(marcados = 1) / COUNT(*), 2) AS pct_con_marca,
    COUNT(DISTINCT CONCAT(user_pseudo_id, '|', CAST(ga_session_id AS STRING))) AS sesiones
  FROM con_mediana
  WHERE event_name IN ('view_item', 'add_to_cart')
  GROUP BY event_name
),

pares AS (
  SELECT
    e.event_name,
    e.user_pseudo_id,
    e.ga_session_id,
    COALESCE(NULLIF(TRIM(REPLACE(i.item_name, '&quot;', '"')), ''), '(sin dato)') AS item_name,
    LOGICAL_OR(COALESCE(i.quantity, 0) > 0) AS marcado
  FROM eventos AS e, UNNEST(e.items) AS i
  WHERE e.ga_session_id IS NOT NULL
  GROUP BY 1, 2, 3, 4
),

pares_por_evento AS (
  SELECT event_name AS evento, COUNT(*) AS pares_en_lista, COUNTIF(marcado) AS pares_con_marca
  FROM pares
  WHERE event_name IN ('view_item', 'add_to_cart')
  GROUP BY event_name
),

sesiones_con_compra AS (
  SELECT user_pseudo_id, ga_session_id
  FROM eventos
  WHERE event_name = 'purchase' AND ga_session_id IS NOT NULL
  GROUP BY 1, 2
),

prueba_de_la_marca AS (
  SELECT
    c.marcado,
    COUNT(*) AS productos,
    COUNTIF(p.item_name IS NOT NULL) AS comprados
  FROM pares AS c
  JOIN sesiones_con_compra AS s ON s.user_pseudo_id = c.user_pseudo_id AND s.ga_session_id = c.ga_session_id
  LEFT JOIN pares AS p
    ON p.event_name = 'purchase' AND p.user_pseudo_id = c.user_pseudo_id
    AND p.ga_session_id = c.ga_session_id AND p.item_name = c.item_name
  WHERE c.event_name = 'add_to_cart'
  GROUP BY c.marcado
),

por_mes AS (
  SELECT
    SUBSTR(event_date, 1, 6) AS mes,
    ROUND(100 * COUNTIF(marcados = 0) / COUNT(*), 2) AS pct_sin_marca
  FROM eventos
  WHERE event_name = 'add_to_cart'
  GROUP BY 1
),

todo AS (
  SELECT 1 AS bloque, e.evento, m.medida, CAST(m.valor AS FLOAT64) AS valor
  FROM por_evento AS e
  JOIN pares_por_evento AS p ON p.evento = e.evento
  CROSS JOIN UNNEST([
    STRUCT('eventos' AS medida, CAST(e.eventos AS FLOAT64) AS valor),
    STRUCT('sin_productos' AS medida, CAST(e.sin_productos AS FLOAT64) AS valor),
    STRUCT('un_producto' AS medida, CAST(e.un_producto AS FLOAT64) AS valor),
    STRUCT('varios_productos' AS medida, CAST(e.varios_productos AS FLOAT64) AS valor),
    STRUCT('productos_promedio' AS medida, CAST(e.productos_promedio AS FLOAT64) AS valor),
    STRUCT('productos_mediana' AS medida, CAST(e.productos_mediana AS FLOAT64) AS valor),
    STRUCT('productos_maximo' AS medida, CAST(e.productos_maximo AS FLOAT64) AS valor),
    STRUCT('con_marca' AS medida, CAST(e.con_marca AS FLOAT64) AS valor),
    STRUCT('con_marca_en_lista' AS medida, CAST(e.con_marca_en_lista AS FLOAT64) AS valor),
    STRUCT('con_marca_un_producto' AS medida, CAST(e.con_marca_un_producto AS FLOAT64) AS valor),
    STRUCT('sin_marca' AS medida, CAST(e.sin_marca AS FLOAT64) AS valor),
    STRUCT('con_varias_marcas' AS medida, CAST(e.con_varias_marcas AS FLOAT64) AS valor),
    STRUCT('pct_con_marca' AS medida, CAST(e.pct_con_marca AS FLOAT64) AS valor),
    STRUCT('sesiones' AS medida, CAST(e.sesiones AS FLOAT64) AS valor),
    STRUCT('pares_en_lista' AS medida, CAST(p.pares_en_lista AS FLOAT64) AS valor),
    STRUCT('pares_con_marca' AS medida, CAST(p.pares_con_marca AS FLOAT64) AS valor),
    STRUCT('productos_por_sesion_en_lista' AS medida, ROUND(p.pares_en_lista / e.sesiones, 2) AS valor),
    STRUCT('productos_por_sesion_con_marca' AS medida, ROUND(p.pares_con_marca / e.sesiones, 2) AS valor)
  ]) AS m
  UNION ALL
  SELECT 2, 'add_to_cart', CONCAT('pct_sin_marca_', mes), pct_sin_marca FROM por_mes
  UNION ALL
  SELECT 3, 'sesion con compra', IF(marcado, 'marcados_en_el_carrito', 'solo_en_la_lista_del_carrito'), productos
  FROM prueba_de_la_marca
  UNION ALL
  SELECT 3, 'sesion con compra', IF(marcado, 'marcados_y_comprados', 'solo_en_la_lista_y_comprados'), comprados
  FROM prueba_de_la_marca
  UNION ALL
  SELECT 3, 'sesion con compra', IF(marcado, 'pct_marcados_comprados', 'pct_solo_en_la_lista_comprados'),
         ROUND(100 * comprados / productos, 2)
  FROM prueba_de_la_marca
)

SELECT evento, medida, valor
FROM todo
ORDER BY bloque, evento, medida
