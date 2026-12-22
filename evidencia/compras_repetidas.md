# Chequeo: ¿las 335 duplicadas son la misma compra?

- Pregunta: `sql/04_cuadre.sql` llama `duplicada` a la compra cuyo `transaction_id` ya había salido antes. Solo mira el id. ¿Es la
  misma compra registrada dos veces, o son compras distintas que comparten el id?
- Resultado: de 335, 320 repiten el usuario, la sesión, el monto y los productos de una compra anterior con el mismo id. Suman 21518.
  De esas, 294 llegaron antes de un minuto y las otras 26 antes de media hora.
- Las otras 15 suman 1190. Ninguna coincide en el usuario ni en el monto, y todas llegaron más de media hora después: son compras
  distintas que comparten el id.
- Las dos partes suman lo mismo que la categoría `duplicada` del cuadre: 335 compras y 22708 (lo comprueba una prueba).
- Cuándo: 22-dic-2026, 16:56 (UTC-5). Job `job__xA-73yEDmI3oiG3DUdzyteHOA9h`; 1.93 GB estimados, procesados y facturados (texto de la
  consola; ver `bytes_consola.csv`).
- Cómo: se pegó en la consola `sql/chequeos/compras_repetidas.sql` (huella sha256 del archivo:
  `c077484c5d63a1cf919e5248fdb579c7e2d0c936a87f43f6ea9599049beeb302`) y el resultado se bajó con el botón de exportar.
  `evidencia/compras_repetidas.csv` es ese archivo, sin cambios. Solo trae cuentas: ningún `transaction_id` ni compra suelta.
- Qué significa: para sumar el ingreso hay que sacar las 320 repetidas, no las 335. El cuadre sigue marcando las 335 porque su
  regla es el id, y así se puede repetir.
- Límite: «usuario» es `user_pseudo_id`, un navegador o dispositivo. Las 906 compras sin id no se pueden revisar así. Que se
  registraran dos veces no dice por qué pasó (recargar la página de gracias es una causa común, pero no lo comprobé).
