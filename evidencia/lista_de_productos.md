# Chequeo: ¿los productos de un evento son el que se vio o agregó, o la lista de la página?

- Pregunta: `sql/05_productos.sql` contaba como visto y como agregado al carrito cada producto que venía en `items`. ¿Eso es
  cierto? La duda salió del resultado viejo: 274141 pares de sesión y producto en 15188 sesiones con carrito son 18,05 productos
  distintos por sesión.
- Resultado en `add_to_cart`: 58543 eventos, 11,4 productos en promedio, 12 de mediana y 12 como máximo. En 37257 (63,64 %) exactamente un producto
  trae `quantity` mayor que cero: 35410 dentro de una lista y 1847 con un solo producto. Nunca hay dos. Los otros 21286 no traen
  cantidad en ninguno.
- Resultado en `view_item`: 386068 eventos, 12 productos de mediana y 12 como máximo, 144192 sin ninguno y 8726 con uno solo. Solo 19125 traen cantidad.
- ¿La cantidad sirve de marca? En las sesiones que terminaron en compra, de los 9508 productos con cantidad en el carrito se
  compraron 4586 (48,23 %). De los 66936 que solo venían en la lista, 2274 (3,4 %).
- Cuándo: 22-dic-2026, 17:32 (UTC-5). Job `job_Kk4q9KeM8326ctQMtkQTG364neob`; 1.89 GB estimados, procesados y facturados (texto de la
  consola; ver `bytes_consola.csv`). Es la segunda corrida: la de las 16:56 no traía el máximo, y lo demás salió igual.
- Cómo: se pegó en la consola `sql/chequeos/lista_de_productos.sql` (huella sha256 del archivo:
  `578f8a235e8d808b4ec56732bafd1ba6484e668d8be95015eff5a8cea655f63f`). El resultado se leyó en la vista JSON de la consola y se
  escribió en `evidencia/lista_de_productos.csv` (45 filas, comparadas por huella con lo que mostraba la consola).
- Qué significa: en esta muestra `items` trae la lista de la página. De `view_item` solo se puede decir que el producto salió en
  pantalla. De `add_to_cart`, cuento como agregado el que trae cantidad. Con esa regla los pares bajan de 274141 a 29591, y los
  productos por sesión de 18,05 a 1,95.
- Límite: el carrito queda como un mínimo. La marca falta cada vez más: 8,78 % de los eventos en noviembre, 37,19 % en diciembre y
  48,1 % en enero. No sé por qué falta.
- Caso raro: YouTube Twill Sandwich Cap Black tiene 1851 sesiones con carrito y 88 de compra (`resultados/maquina/05_productos.csv`).
  En el 18,6 % de las sesiones en que salió también está en el carrito; el que sigue, entre los de 4000 sesiones en pantalla o
  más, tiene 9,15 %. No sé si la agregaron tanto o si la cantidad ya venía puesta en la página.
- Sin comprobar: que la cantidad signifique lo mismo en otras tiendas. Es lo que se ve en esta muestra, no una regla de GA4.
