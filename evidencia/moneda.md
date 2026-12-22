# Chequeo: compras en otra moneda

- Pregunta (`docs/FASE_B.md`, paso 5): ¿alguna compra trae `purchase_revenue` distinto de `purchase_revenue_in_usd`?
  Si fuera así, el cuadre las compararía en monedas distintas.
- Resultado: `compras_en_otra_moneda` = 0 de `compras` = 5692. Ninguna compra difiere entre las dos columnas
  (umbral: diferencia mayor que 0,005). Las 5692 compras coinciden con `transacciones` del total de `04_cuadre`
  y con `compras` de `control_totales`.
- Cuándo: 14-dic-2026, 17:40 (hora local de la consola, sin zona horaria). Job `job_y_aCjI_w1sZUVNBzYWP1Xt3wXgV1`;
  53.45 MB estimados y procesados, 54 MB facturados (texto de la consola; ver `bytes_consola.csv`).
- Cómo: se pegó en la consola el bloque SQL del paso 5 (misma huella sha256 en la bitácora de la corrida:
  `e97170ae1c413d1ca727cda8e181e6b8772152cae1ffd5c21aa4c3dca85f1077`), y el resultado se bajó con el botón de
  exportar de la consola. `evidencia/moneda.csv` es ese archivo, sin cambios.
- Qué significa: en esta muestra, `purchase_revenue` y `purchase_revenue_in_usd` son iguales en todas las compras,
  así que la moneda no explica las 833 compras que difieren en `04_cuadre`.
- Límite: comprueba las compras (`event_name = 'purchase'`) entre el 1-nov-2020 y el 31-ene-2021. No comprueba
  `item_revenue_in_usd`, que es la columna de los productos.
- Sin comprobar: que la consulta pegada fuera idéntica al bloque de `docs/FASE_B.md` más allá del hash que anotó quien la corrió
  (el bloque vive en el documento, no en un `.sql`, y su hash no se comparó con un archivo del repo).
