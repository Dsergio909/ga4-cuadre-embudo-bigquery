-- 01_calidad.sql
-- Antes de contar nada: ¿qué tan sucios vienen los campos que usan las demás consultas?
-- La fuente avisa que algunos campos traen valores de relleno: '<Other>', NULL y ''.
-- Una fila por chequeo: cuántos casos, sobre qué base y qué porcentaje.

WITH eventos AS (
  SELECT
    event_name,
    user_pseudo_id,
    (SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id') AS ga_session_id,
    device.category AS dispositivo,
    geo.country AS pais,
    traffic_source.source AS fuente,
    traffic_source.medium AS medio,
    ecommerce.transaction_id AS transaction_id,
    items
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
),

compras AS (
  SELECT transaction_id, items
  FROM eventos
  WHERE event_name = 'purchase'
),

productos AS (
  SELECT i.item_name
  FROM eventos, UNNEST(items) AS i
),

sesiones AS (
  SELECT
    user_pseudo_id,
    ga_session_id,
    COUNTIF(event_name = 'session_start') AS inicios
  FROM eventos
  WHERE ga_session_id IS NOT NULL
  GROUP BY user_pseudo_id, ga_session_id
),

-- Nombres por producto, con el mismo universo y la misma limpieza del nombre que 05_productos
-- (vista, carrito o compra, con sesión; '' y NULL son '(sin dato)', en el nombre y en el id): cuántas filas de 05 tendría cada item_id
nombres_por_id AS (
  SELECT
    COALESCE(NULLIF(i.item_id, ''), '(sin dato)') AS item_id,
    COUNT(DISTINCT COALESCE(NULLIF(i.item_name, ''), '(sin dato)')) AS nombres
  FROM eventos, UNNEST(items) AS i
  WHERE event_name IN ('view_item', 'add_to_cart', 'purchase')
    AND ga_session_id IS NOT NULL
  GROUP BY 1
),

ids AS (
  SELECT transaction_id, COUNT(*) AS veces
  FROM compras
  WHERE transaction_id IS NOT NULL AND transaction_id NOT IN ('', '(not set)')
  GROUP BY transaction_id
),

chequeos AS (
  -- Valores de relleno, por columna usada
  SELECT 1 AS orden, 'relleno' AS chequeo, 'device.category = <Other>' AS detalle,
         COUNTIF(dispositivo = '<Other>') AS casos, COUNT(*) AS base FROM eventos
  UNION ALL
  SELECT 2, 'relleno', 'device.category es NULL', COUNTIF(dispositivo IS NULL), COUNT(*) FROM eventos
  UNION ALL
  SELECT 3, 'relleno', 'device.category vacío', COUNTIF(dispositivo = ''), COUNT(*) FROM eventos
  UNION ALL
  SELECT 4, 'relleno', 'geo.country = <Other>', COUNTIF(pais = '<Other>'), COUNT(*) FROM eventos
  UNION ALL
  SELECT 5, 'relleno', 'geo.country es NULL', COUNTIF(pais IS NULL), COUNT(*) FROM eventos
  UNION ALL
  SELECT 6, 'relleno', 'geo.country vacío', COUNTIF(pais = ''), COUNT(*) FROM eventos
  UNION ALL
  SELECT 7, 'relleno', 'items.item_name = <Other>', COUNTIF(item_name = '<Other>'), COUNT(*) FROM productos
  UNION ALL
  SELECT 8, 'relleno', 'items.item_name es NULL', COUNTIF(item_name IS NULL), COUNT(*) FROM productos
  UNION ALL
  SELECT 9, 'relleno', 'items.item_name vacío', COUNTIF(item_name = ''), COUNT(*) FROM productos
  UNION ALL
  SELECT 10, 'relleno', 'ecommerce.transaction_id = <Other>', COUNTIF(transaction_id = '<Other>'), COUNT(*) FROM compras
  UNION ALL
  SELECT 11, 'relleno', 'ecommerce.transaction_id es NULL', COUNTIF(transaction_id IS NULL), COUNT(*) FROM compras
  UNION ALL
  SELECT 12, 'relleno', 'ecommerce.transaction_id vacío', COUNTIF(transaction_id = ''), COUNT(*) FROM compras
  UNION ALL
  -- Eventos que no se pueden asignar a una sesión
  SELECT 13, 'sesion', 'eventos sin ga_session_id', COUNTIF(ga_session_id IS NULL), COUNT(*) FROM eventos
  UNION ALL
  -- Sesiones que no traen session_start: el embudo empieza en ese paso, así que no entran
  SELECT 14, 'sesion', 'sesiones sin session_start', COUNTIF(inicios = 0), COUNT(*) FROM sesiones
  UNION ALL
  -- Compras que el cuadre no puede identificar (NULL, '' o '(not set)')
  SELECT 15, 'compra', 'compras sin transaction_id',
         COUNTIF(transaction_id IS NULL OR transaction_id IN ('', '(not set)')), COUNT(*) FROM compras
  UNION ALL
  -- transaction_id que aparece en más de un evento purchase (base: transaction_id distintos)
  SELECT 16, 'compra', 'transaction_id repetidos', COUNTIF(veces > 1), COUNT(*) FROM ids
  UNION ALL
  -- items NULL también es «sin productos» (ARRAY_LENGTH(NULL) es NULL), igual que en 04_cuadre
  SELECT 17, 'compra', 'compras sin productos', COUNTIF(COALESCE(ARRAY_LENGTH(items), 0) = 0), COUNT(*) FROM compras
  UNION ALL
  -- Relleno en la fuente y el medio de adquisición (los usa 06_fuentes.sql; van al final
  -- para no cambiar el número de orden de los chequeos de arriba)
  SELECT 18, 'relleno', 'traffic_source.source = <Other>', COUNTIF(fuente = '<Other>'), COUNT(*) FROM eventos
  UNION ALL
  SELECT 19, 'relleno', 'traffic_source.source es NULL', COUNTIF(fuente IS NULL), COUNT(*) FROM eventos
  UNION ALL
  SELECT 20, 'relleno', 'traffic_source.source vacío', COUNTIF(fuente = ''), COUNT(*) FROM eventos
  UNION ALL
  SELECT 21, 'relleno', 'traffic_source.medium = <Other>', COUNTIF(medio = '<Other>'), COUNT(*) FROM eventos
  UNION ALL
  SELECT 22, 'relleno', 'traffic_source.medium es NULL', COUNTIF(medio IS NULL), COUNT(*) FROM eventos
  UNION ALL
  SELECT 23, 'relleno', 'traffic_source.medium vacío', COUNTIF(medio = ''), COUNT(*) FROM eventos
  UNION ALL
  -- item_id con más de un item_name: 05_productos agrupa por los dos y partiría ese producto en
  -- varias filas. En la FASE B este conteo decide si 05 agrupa solo por item_id (base: item_id distintos)
  SELECT 24, 'producto', 'item_id con más de un item_name', COUNTIF(nombres > 1), COUNT(*) FROM nombres_por_id
)

SELECT
  orden,
  chequeo,
  detalle,
  casos,
  base,
  ROUND(SAFE_DIVIDE(100 * casos, base), 2) AS pct
FROM chequeos
ORDER BY orden
