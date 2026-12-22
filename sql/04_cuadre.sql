-- 04_cuadre.sql
-- ¿Por qué no cuadran los dos "ingresos del trimestre"?
--   Ingreso A: suma de ecommerce.purchase_revenue (uno por evento purchase).
--   Ingreso B: suma de items.item_revenue_in_usd (uno por producto vendido).
-- Cada evento purchase cae en UNA categoría, en este orden:
--   sin_id    : no trae transaction_id (NULL, '' o '(not set)'): no se puede cuadrar.
--   duplicada : el transaction_id ya apareció en un purchase anterior (ROW_NUMBER > 1).
--   sin_items : la compra no trae productos, así que el ingreso B no la ve.
--   cuadra    : |A - B|, redondeada al centavo, es menor que la tolerancia (o sea, 0,00).
--   difiere   : |A - B|, redondeada al centavo, llega a la tolerancia o la pasa.
-- Salida: filas 'resumen' (una por categoría, siempre las 5), una fila 'total'
-- y filas 'detalle' con cada compra que NO cuadra.

-- Tolerancia del "cuadra": 0,01 USD (un centavo).
-- Por qué: los dos ingresos se guardan como FLOAT64 y se suman por caminos distintos,
-- así que pueden diferir en fracciones de centavo sin que haya un error de verdad.
-- Una diferencia de un centavo o más ya es plata que no aparece.
-- La diferencia se redondea al centavo ANTES de comparar: en FLOAT64, 20,01 - 20,00 da
-- 0,0100000000000016 y 10,01 - 10,00 da 0,0099999999999998. Sin redondear, el mismo centavo
-- caería unas veces en "cuadra" y otras en "difiere".
WITH parametros AS (
  SELECT 0.01 AS tolerancia_usd
),

compras AS (
  SELECT
    PARSE_DATE('%Y%m%d', event_date) AS fecha,
    event_timestamp,
    user_pseudo_id,
    ecommerce.transaction_id AS transaction_id,
    COALESCE(ecommerce.purchase_revenue, 0) AS ingreso_compra,
    COALESCE((SELECT SUM(i.item_revenue_in_usd) FROM UNNEST(items) AS i), 0) AS ingreso_items,
    -- items NULL cuenta como 0 productos. En la tabla de BigQuery una columna REPEATED nunca es
    -- NULL (llega como []), pero dentro de una consulta sí puede serlo, y ARRAY_LENGTH(NULL) es NULL:
    -- sin el COALESCE esa compra no caería en sin_items sino en difiere.
    COALESCE(ARRAY_LENGTH(items), 0) AS productos
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name = 'purchase'
),

numeradas AS (
  SELECT
    fecha,
    event_timestamp,
    user_pseudo_id,
    transaction_id,
    ingreso_compra,
    ingreso_items,
    productos,
    -- Cuál copia es la «primera» de un transaction_id: la más temprana. Si empatan en el
    -- momento y el usuario, desempatan, en este orden y de menor a mayor, la fecha, el ingreso de la
    -- compra, el de los productos y el número de productos. Así el resultado no depende del orden en
    -- que BigQuery lea las filas. Si empatan también en eso, las copias son iguales en todo lo que
    -- sale del cuadre, y da lo mismo cuál quede.
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id
      ORDER BY event_timestamp, user_pseudo_id, fecha, ingreso_compra, ingreso_items, productos
    ) AS vez
  FROM compras
),

clasificadas AS (
  SELECT
    n.fecha,
    n.transaction_id,
    n.ingreso_compra,
    n.ingreso_items,
    CASE
      WHEN n.transaction_id IS NULL OR n.transaction_id IN ('', '(not set)') THEN 'sin_id'
      WHEN n.vez > 1 THEN 'duplicada'
      WHEN n.productos = 0 THEN 'sin_items'
      WHEN ROUND(ABS(n.ingreso_compra - n.ingreso_items), 2) < p.tolerancia_usd THEN 'cuadra'
      ELSE 'difiere'
    END AS categoria
  FROM numeradas AS n
  CROSS JOIN parametros AS p
),

categorias AS (
  SELECT 1 AS orden, 'cuadra' AS categoria
  UNION ALL SELECT 2, 'difiere'
  UNION ALL SELECT 3, 'duplicada'
  UNION ALL SELECT 4, 'sin_items'
  UNION ALL SELECT 5, 'sin_id'
),

resumen AS (
  SELECT
    'resumen' AS tipo_fila,
    c.orden,
    c.categoria,
    CAST(NULL AS DATE) AS fecha,
    CAST(NULL AS STRING) AS transaction_id,
    COUNT(k.categoria) AS transacciones,
    COALESCE(SUM(k.ingreso_compra), 0) AS ingreso_compra,
    COALESCE(SUM(k.ingreso_items), 0) AS ingreso_items
  FROM categorias AS c
  LEFT JOIN clasificadas AS k ON k.categoria = c.categoria
  GROUP BY c.orden, c.categoria
),

total AS (
  SELECT
    'total' AS tipo_fila,
    6 AS orden,
    'total' AS categoria,
    CAST(NULL AS DATE) AS fecha,
    CAST(NULL AS STRING) AS transaction_id,
    COUNT(*) AS transacciones,
    COALESCE(SUM(ingreso_compra), 0) AS ingreso_compra,
    COALESCE(SUM(ingreso_items), 0) AS ingreso_items
  FROM clasificadas
),

detalle AS (
  SELECT
    'detalle' AS tipo_fila,
    c.orden,
    k.categoria,
    k.fecha,
    k.transaction_id,
    1 AS transacciones,
    k.ingreso_compra,
    k.ingreso_items
  FROM clasificadas AS k
  JOIN categorias AS c ON c.categoria = k.categoria
  WHERE k.categoria != 'cuadra'
),

todo AS (
  SELECT tipo_fila, orden, categoria, fecha, transaction_id, transacciones, ingreso_compra, ingreso_items FROM resumen
  UNION ALL SELECT tipo_fila, orden, categoria, fecha, transaction_id, transacciones, ingreso_compra, ingreso_items FROM total
  UNION ALL SELECT tipo_fila, orden, categoria, fecha, transaction_id, transacciones, ingreso_compra, ingreso_items FROM detalle
)

SELECT
  tipo_fila,
  orden,
  categoria,
  fecha,
  transaction_id,
  transacciones,
  ROUND(ingreso_compra, 2) AS ingreso_compra,
  ROUND(ingreso_items, 2) AS ingreso_items,
  ROUND(ingreso_compra - ingreso_items, 2) AS diferencia
FROM todo
ORDER BY
  CASE tipo_fila WHEN 'resumen' THEN 1 WHEN 'total' THEN 2 ELSE 3 END,
  orden, fecha, transaction_id
