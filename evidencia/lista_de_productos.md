# Chequeo: ¿los productos de un evento son el que se vio o agregó, o la lista de la página?

- Pregunta: `sql/05_productos.sql` contaba como visto y como agregado al carrito cada producto que venía en `items`. ¿Eso es
  cierto? La duda salió del resultado viejo: 274141 pares de sesión y producto en 15188 sesiones con carrito son 18,05 productos
  distintos por sesión.
- Resultado en `add_to_cart`: 58543 eventos, 11,4 productos en promedio y 12 de mediana. En 37257 (63,64 %) exactamente un producto
  trae `quantity` mayor que cero: 35410 dentro de una lista y 1847 con un solo producto. Nunca hay dos. Los otros 21286 no traen
  cantidad en ninguno.
- Resultado en `view_item`: 386068 eventos, 12 productos de mediana, 144192 sin ninguno y 8726 con uno solo. Solo 19125 traen cantidad.
- ¿La cantidad sirve de marca? En las sesiones que terminaron en compra, de los 9508 productos con cantidad en el carrito se
  compraron 4586 (48,23 %). De los 66936 que solo venían en la lista, 2274 (3,4 %).
- Cuándo: 22-dic-2026, 16:56 (UTC-5). Job `job_gMB1pfni2zEEB0fIAIHjj2gNY4h1`; 1.89 GB estimados, procesados y facturados (texto de la
  consola; ver `bytes_consola.csv`).
- Cómo: se pegó en la consola `sql/chequeos/lista_de_productos.sql` (huella sha256 del archivo:
  `b001e0a54da14d9b4b62344de339be53ebc87ee6ec9e63eb5ed369ef8fba4faf`) y el resultado se bajó con el botón de exportar.
  `evidencia/lista_de_productos.csv` es ese archivo, sin cambios.
- Qué significa: en esta muestra `items` trae la lista de la página. De `view_item` solo se puede decir que el producto salió en
  pantalla. De `add_to_cart`, el producto agregado es el que trae cantidad. Con esa regla los pares bajan de 274141 a 29591, y los
  productos por sesión de 18,05 a 1,95.
- Límite: el carrito queda como un mínimo. La marca falta cada vez más: 8,78 % de los eventos en noviembre, 37,19 % en diciembre y
  48,1 % en enero. No sé por qué falta.
- Sin comprobar: que la cantidad signifique lo mismo en otras tiendas. Es lo que se ve en esta muestra, no una regla de GA4.
