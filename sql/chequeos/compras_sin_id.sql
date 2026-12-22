-- compras_sin_id.sql (chequeo)
-- Las compras que 04_cuadre llama «sin_id» no traen transaction_id. ¿Hay repetidas entre ellas?
-- Sin el id no se puede probar. Lo que se puede es buscar compras iguales en todo lo demás: el mismo usuario, la misma
-- sesión, el mismo monto y los mismos productos (id, nombre y cantidad), que es el criterio de compras_repetidas.sql.
-- Una fila por grupo, solo cuentas:
--   sin_id_con_ingreso : sin id y con ingreso en la compra o en sus productos
--   sin_id_en_cero     : sin id y con los dos ingresos en 0
--   con_id             : para comparar. Una fila por compra con id, ya sin sus propios repetidos. Aquí dos compras
--                        iguales traen ids distintos: dice cuántas veces coincide todo sin que el id lo confirme
-- parecen_repetidas: registros con otro anterior igual dentro del grupo (en sin_id, entre todas las que no traen id).
-- compras_distintas: cuántas compras hay detrás de esos registros.
-- iguales_a_una_con_id: registros sin id con una compra igual que sí trae id.
-- «Usuario» es user_pseudo_id: un navegador o dispositivo, no una persona con nombre.

WITH compras AS (
  SELECT
    event_date,
    event_timestamp,
    user_pseudo_id,
    COALESCE((SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id'), -1) AS ga_session_id,
    IF(ecommerce.transaction_id IN ('', '(not set)'), NULL, ecommerce.transaction_id) AS id_compra,
    COALESCE(ecommerce.purchase_revenue, 0) AS ingreso_compra,
    COALESCE((SELECT SUM(i.item_revenue_in_usd) FROM UNNEST(items) AS i), 0) AS ingreso_items,
    COALESCE(ARRAY_LENGTH(items), 0) AS productos,
    COALESCE((
      SELECT STRING_AGG(ficha, ' ; ' ORDER BY ficha)
      FROM (
        SELECT CONCAT(COALESCE(i.item_id, ''), ' | ', COALESCE(i.item_name, ''), ' | ',
                      COALESCE(CAST(i.quantity AS STRING), '')) AS ficha
        FROM UNNEST(items) AS i
      )
    ), '') AS lista
  FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`  -- FUENTE
  WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
    AND event_name = 'purchase'
),

con_su_vez AS (
  SELECT
    event_date, event_timestamp, user_pseudo_id, ga_session_id, id_compra, ingreso_compra, ingreso_items, productos, lista,
    ROW_NUMBER() OVER (
      PARTITION BY id_compra, user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
      ORDER BY event_timestamp, event_date
    ) AS vez_con_su_id
  FROM compras
),

comparadas AS (
  SELECT
    id_compra,
    event_timestamp,
    ingreso_compra,
    ingreso_items,
    productos,
    ROW_NUMBER() OVER (
      PARTITION BY id_compra IS NULL, user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
      ORDER BY event_timestamp, event_date, id_compra
    ) AS vez_igual,
    MIN(event_timestamp) OVER (
      PARTITION BY id_compra IS NULL, user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
    ) AS primera_igual,
    COUNT(id_compra) OVER (
      PARTITION BY user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
    ) AS iguales_con_id
  FROM con_su_vez
  WHERE id_compra IS NULL OR vez_con_su_id = 1
),

agrupadas AS (
  SELECT
    CASE
      WHEN id_compra IS NOT NULL THEN 'con_id'
      WHEN ingreso_compra = 0 AND ingreso_items = 0 THEN 'sin_id_en_cero'
      ELSE 'sin_id_con_ingreso'
    END AS grupo,
    ingreso_compra,
    ingreso_items,
    productos,
    vez_igual,
    iguales_con_id,
    (event_timestamp - primera_igual) / 60000000 AS minutos
  FROM comparadas
)

SELECT
  grupo,
  COUNT(*) AS registros,
  COUNTIF(productos = 0) AS sin_productos,
  ROUND(SUM(ingreso_compra), 2) AS ingreso_compra,
  ROUND(SUM(ingreso_items), 2) AS ingreso_items,
  COUNTIF(vez_igual > 1) AS parecen_repetidas,
  COUNTIF(vez_igual = 2) AS compras_distintas,
  ROUND(SUM(IF(vez_igual > 1, ingreso_compra, 0)), 2) AS ingreso_compra_repetido,
  ROUND(SUM(IF(vez_igual > 1, ingreso_items, 0)), 2) AS ingreso_items_repetido,
  COUNTIF(vez_igual > 1 AND minutos <= 1) AS hasta_1_min,
  COUNTIF(vez_igual > 1 AND minutos > 1 AND minutos <= 30) AS hasta_30_min,
  COUNTIF(vez_igual > 1 AND minutos > 30) AS mas_de_30_min,
  COUNTIF(grupo != 'con_id' AND iguales_con_id > 0) AS iguales_a_una_con_id
FROM agrupadas
GROUP BY grupo
ORDER BY grupo
