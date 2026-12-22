# Chequeo: ¿las 335 duplicadas son la misma compra?

- Pregunta: `sql/04_cuadre.sql` llama `duplicada` a la compra cuyo `transaction_id` ya había salido antes. Solo mira el id. ¿Es la
  misma compra registrada dos veces, o son compras distintas que comparten el id?
- Resultado: de 335, 320 repiten el usuario, la sesión, el monto y los productos de una compra anterior con el mismo id. Son 320
  registros que sobran, no 320 compras: una compra registrada cuatro veces cuenta 3. Detrás hay 314 compras distintas. Sobran
  21518 en el ingreso por compra y 21509 en el ingreso por productos. De esas, 294 llegaron antes de un minuto y las otras 26 antes de media hora.
- Las otras 15 suman 1190 por compra y 1189 por productos. Ninguna coincide en el usuario ni en el monto, y todas llegaron más de media hora después: son compras
  distintas que comparten el id.
- Las dos partes suman lo mismo que la categoría `duplicada` del cuadre: 335 compras, 22708
  por compra y 22698 por productos (lo comprueba una prueba).
- Cuándo: 22-dic-2026, 17:31 (UTC-5). Job `job_uO_Yz5LNV4OjCtU6aMHqaadAbFpN`; 1.93 GB estimados, procesados y facturados (texto de la
  consola; ver `bytes_consola.csv`). Es la segunda corrida: la de las 16:56 no contaba las compras distintas ni el ingreso por productos, y
  lo demás salió igual.
- Cómo: se pegó en la consola `sql/chequeos/compras_repetidas.sql` (huella sha256 del archivo:
  `c08c77be2a957c0d304aa32dc75463c6a952e5958f0e0b16999d83d19ff97bc8`). El resultado se leyó en la vista JSON de la consola y se
  escribió en `evidencia/compras_repetidas.csv`. Solo trae cuentas: ningún `transaction_id` ni compra suelta.
- Qué significa: para sumar el ingreso hay que sacar los 320 registros repetidos, no los 335. El cuadre sigue marcando las 335 porque su
  regla es el id, y así se puede repetir.
- Límite: «usuario» es `user_pseudo_id`, un navegador o dispositivo. Las 906 compras sin id no entran aquí: se miraron
  aparte (`compras_sin_id.md`). Que se registraran otra vez no dice por qué pasó (recargar la página de gracias es una causa común, pero no lo comprobé).
