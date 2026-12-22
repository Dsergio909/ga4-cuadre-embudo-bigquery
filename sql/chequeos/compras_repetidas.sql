-- compras_repetidas.sql (chequeo)
-- Las compras que 04_cuadre llama «duplicada» solo repiten el transaction_id. ¿Son la misma compra?
-- Cada una se compara con las compras anteriores del mismo transaction_id, en el mismo orden que usa 04_cuadre:
--   misma_compra : hay una anterior con el mismo usuario, la misma sesión, el mismo monto y los mismos productos
--                  (id, nombre y cantidad de cada uno).
--   otra_compra  : ninguna anterior coincide en todo eso: es otra compra que comparte el id.
-- con_mismo_usuario y con_mismo_monto: en cuántas hay una anterior del mismo id que coincide al menos en eso.
-- hasta_1_min, hasta_30_min y mas_de_30_min: cuánto pasó desde la primera compra igual (o, en otra_compra, desde
-- la primera compra con ese id).
-- «registros» son los que sobran, no compras: una compra que quedó cuatro veces suma 3. «compras_distintas» dice cuántas
-- compras hay detrás de esos registros.
-- «Usuario» es user_pseudo_id: un navegador o dispositivo, no una persona con nombre.
-- Salida: una fila por tipo, solo cuentas. Ningún transaction_id ni compra suelta sale de aquí.

WITH compras AS (
  SELECT
    event_date,
    event_timestamp,
    user_pseudo_id,
    COALESCE((SELECT p.value.int_value FROM UNNEST(event_params) AS p WHERE p.key = 'ga_session_id'), -1) AS ga_session_id,
    ecommerce.transaction_id AS transaction_id,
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

numeradas AS (
  SELECT
    event_timestamp,
    ingreso_compra,
    ingreso_items,
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id
      ORDER BY event_timestamp, user_pseudo_id, event_date, ingreso_compra, ingreso_items, productos
    ) AS vez,
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id, user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
      ORDER BY event_timestamp, event_date
    ) AS vez_igual,
    ROW_NUMBER() OVER (PARTITION BY transaction_id, user_pseudo_id ORDER BY event_timestamp) AS vez_usuario,
    ROW_NUMBER() OVER (
      PARTITION BY transaction_id, CAST(ingreso_compra AS STRING) ORDER BY event_timestamp
    ) AS vez_monto,
    MIN(event_timestamp) OVER (PARTITION BY transaction_id) AS primera_del_id,
    MIN(event_timestamp) OVER (
      PARTITION BY transaction_id, user_pseudo_id, ga_session_id, CAST(ingreso_compra AS STRING), lista
    ) AS primera_igual
  FROM compras
  WHERE transaction_id IS NOT NULL AND transaction_id NOT IN ('', '(not set)')
),

duplicadas AS (
  SELECT
    IF(vez_igual > 1, 'misma_compra', 'otra_compra') AS tipo,
    ingreso_compra,
    ingreso_items,
    vez_igual,
    vez_usuario,
    vez_monto,
    (event_timestamp - IF(vez_igual > 1, primera_igual, primera_del_id)) / 60000000 AS minutos
  FROM numeradas
  WHERE vez > 1
)

SELECT
  tipo,
  COUNT(*) AS registros,
  -- En misma_compra, la segunda vez de cada compra sale una sola vez; en otra_compra todas son la primera
  COUNTIF(vez_igual <= 2) AS compras_distintas,
  ROUND(SUM(ingreso_compra), 2) AS ingreso_compra,
  ROUND(SUM(ingreso_items), 2) AS ingreso_items,
  COUNTIF(vez_usuario > 1) AS con_mismo_usuario,
  COUNTIF(vez_monto > 1) AS con_mismo_monto,
  COUNTIF(minutos <= 1) AS hasta_1_min,
  COUNTIF(minutos > 1 AND minutos <= 30) AS hasta_30_min,
  COUNTIF(minutos > 30) AS mas_de_30_min
FROM duplicadas
GROUP BY tipo
ORDER BY tipo
