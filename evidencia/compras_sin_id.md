# Chequeo: ¿hay repetidas entre las 906 compras sin id?

- Pregunta: `sql/04_cuadre.sql` deja en `sin_id` las compras que no traen `transaction_id`. Sin el id no se puede probar que dos
  sean la misma. ¿Hay algún indicio?
- Criterio: el mismo de `compras_repetidas.md`, sin el id. Una compra parece repetida si hay otra anterior sin id con el mismo
  usuario, la misma sesión, el mismo monto y los mismos productos (id, nombre y cantidad).
- Cuántas valen 0: 450 de 906, en los dos ingresos. Dos de ellas no traen productos. Las otras 456 suman 31817 por compra.
- Cuántas parecen repetidas: 30 de las 456 con ingreso (6,58 %). Detrás hay 13 compras, y suman 1110 por compra y 1109 por
  productos. De las 450 en cero, 39 (detrás hay 14 compras); esas no cambian ninguna suma.
- Ninguna de las 906 es igual a una compra que sí trae id.
- Para comparar: hice lo mismo con las 4466 compras con id, ya sin sus registros repetidos. 176 (3,94 %) son iguales a otra anterior
  que trae otro id.
- El tiempo tampoco ayuda. De los 320 registros con el mismo id, 294 llegaron antes de un minuto. De las 30 sin id llegó así 1, y
  de las 176 con otro id, ninguna.
- Qué significa: es un indicio, no una prueba. El porcentaje es algo mayor que el de las compras con ids distintos, pero ser iguales
  no alcanza para decir que una compra está repetida. Por eso las 906 se quedan en `sin_id`.
- Límite: tampoco sé si esas 176 son compras distintas o la misma con un id nuevo. «Usuario» es `user_pseudo_id`, un navegador o
  dispositivo.
- Cuándo: 22-dic-2026, 17:30 (UTC-5). Job `job_8l2BYYKTsx44q4ypJovbwIvLmjRg`; 1.93 GB procesados y facturados (texto de la consola;
  ver `bytes_consola.csv`). Es la segunda corrida: después de la de las 17:29 corregí un comentario, y las cifras salieron iguales.
- Cómo: se pegó en la consola `sql/chequeos/compras_sin_id.sql` (huella sha256 del archivo:
  `a086d02a5149e6b8dab989b268c1483c9aef46f32e5bd16057ca0cbe80bad289`). El resultado se leyó en la vista JSON de la consola y se
  escribió en `evidencia/compras_sin_id.csv`. Solo trae cuentas: ninguna compra suelta.
