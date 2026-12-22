# FASE B: correr el SQL sobre la muestra real y armar el tablero

El repo se hizo en dos fases. En la FASE A se construyó y se probó todo lo que no necesita una cuenta de Google
(el SQL con datos ficticios, los scripts y la maqueta). En la FASE B se corre el SQL contra la muestra real, se
arma el tablero y se toman las capturas. Estos son los pasos, con su lista de comprobación.

## Antes de empezar

1. Una cuenta de Google con BigQuery (`console.cloud.google.com/bigquery`) y un proyecto propio, sin facturación
   (sandbox). El ID del proyecto no va al repo: va en `config.toml` o en `.env`, que están en `.gitignore`.
2. Data Studio (`datastudio.google.com`, antes lookerstudio.google.com) abierto con la misma cuenta.
3. El entorno de Python del repo:
   `py -3.12 -m venv .venv`, `.venv\Scripts\python -m pip install -r requirements.txt` y
   `.venv\Scripts\python scripts/correr_pruebas.py`. Tiene que dar 0 fallidas.
4. Opcional, solo para la ruta automática: la CLI de Google Cloud y `gcloud auth application-default login`.
   Si no, todo sale por la ruta de la consola.
5. Para la maqueta y sus capturas: las letras Work Sans y Roboto de Google Fonts (ver `fuentes/LEEME.md`).

## Pasos, en orden

1. **Licencia.** Abrir la ficha de Marketplace de la muestra y copiar en `evidencia/licencia.md` la licencia o
   los términos de uso, con URL y fecha. Si no permite volver a publicar resúmenes, se publican solo el SQL,
   las pruebas, las capturas y `cifras.csv`, y `resultados/` sale del repo público.
2. **Tope de costo.** En «Query settings» de la consola, «Maximum bytes billed» igual al tope de
   `config.ejemplo.toml` (`tope_bytes_por_consulta`).
3. **Pruebas en BigQuery.** Pegar cada `pruebas_sql/bigquery/*.sql`. Anotar en `evidencia/bytes_consola.csv` los
   bytes que dice el validador (si no dicen 0, se anota: que cuesten 0 está sin comprobar). Correr y anotar el
   resultado: tiene que dar una fila con `coincide = true`. Si alguna da `false` o error, parar y revisar
   (puede ser una diferencia entre DuckDB y BigQuery, que es justo lo que esta prueba busca).
   Puntos sin comprobar que esta prueba resuelve: que BigQuery acepte la columna `_TABLE_SUFFIX` dentro de un
   CTE de datos literales, que acepte un `WITH` dentro de otro y que `ROUND` de un FLOAT64 dé lo mismo que en DuckDB
   (la regla del «cuadra» redondea la diferencia al centavo).
4. **Consultas reales, de `00` a `06` y `control_totales`.** `00_perfil` va primero.
   - Antes de pegar cada consulta, anotar la huella del archivo:
     `.venv\Scripts\python scripts/normalizar.py --huella <consulta>`.
   - Pegarla y anotar en `evidencia/bytes_consola.csv` los bytes que estima el validador (es el dry run).
   - Si pasa del tope, parar. Si no, correr, bajar el CSV («Save results» > «CSV (local file)») y anotar
     el `job_id` y los bytes facturados desde «Job history».
   - Crear la carpeta `entrada_consola/` (no viene en el repo), copiar ahí cada CSV como `<consulta>.csv` y correr:
     `.venv\Scripts\python scripts/normalizar.py <consulta> entrada_consola/<consulta>.csv --huella-sql <huella> --job-id <id> --bytes-estimados <n> --bytes-facturados <n>`.
     Si el `.sql` cambió desde que se anotó la huella, falla y hay que volver a correr la consulta.
   - Si `00_perfil` muestra que la muestra es más grande de lo esperado, recalcular el tope antes de seguir.
   - Ruta automática: `.venv\Scripts\python scripts/correr.py` hace lo mismo, con la huella, y anota la bitácora.
5. **Calidad.** Si `01_calidad` muestra que muchos eventos no traen `ga_session_id` (o muchas sesiones sin
   `session_start`), parar y decidir antes de seguir. El plan B es la sesión por 30 minutos de inactividad con
   `LAG`, y el README lo cuenta. Revisar también la moneda: `purchase_revenue` está en la moneda de la tienda e
   `item_revenue_in_usd` en USD (sin comprobar en la muestra); si hay compras en otra moneda, el cuadre diría
   «difiere» por la moneda y no por un error. Chequeo para pegar en la consola (anotar sus bytes estimados en
   `evidencia/bytes_consola.csv` y el resultado en `evidencia/moneda.md`):

   ```sql
   SELECT
     COUNTIF(ABS(ecommerce.purchase_revenue - ecommerce.purchase_revenue_in_usd) > 0.005) AS compras_en_otra_moneda,
     COUNT(*) AS compras
   FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
   WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
     AND event_name = 'purchase'
   ```

   Si `compras_en_otra_moneda` no da 0, anotarlo y decidir con el dueño cómo tratarlas antes de dar el cuadre por bueno.
   Revisar también la fila 24 de `01_calidad` (`item_id` con más de un `item_name`): si no da 0, `05_productos`
   parte esos productos en varias filas, y ese conteo decide si 05 pasa a agrupar solo por `item_id`.
   Contar también cuántos `transaction_id` valen `'<Other>'` en la muestra real (la fila 10 de `01_calidad` los
   cuenta) y anotarlo antes de dar el cuadre por bueno. `04_cuadre` no los trata como `sin_id`: si son más de 0, un
   `'<Other>'` repetido caería en `duplicada`. Si hay casos, decidir con el dueño si pasan a `sin_id`; ese cambio
   va en `01_calidad` (líneas 57 y 96), en `04_cuadre` (línea 70) y en su prueba.
   Revisar también `traffic_source` (filas 18 a 23 de `01_calidad` y el resultado de `06_fuentes`): si el
   relleno `<Other>` o `(sin dato)` se lleva casi todo el ingreso, la tabla g09 no dice nada y se anota así en el
   README. Comprobar además si un mismo `user_pseudo_id` trae más de un `traffic_source` en la muestra (debería
   ser uno solo, porque es la fuente de la primera visita); si trae varios, los usuarios y sesiones de `06_fuentes`
   se repiten entre filas y el README lo dice. Chequeo para pegar en la consola (lee solo esas tres columnas;
   anotar sus bytes estimados en `evidencia/bytes_consola.csv` y el resultado en `evidencia/fuente_por_usuario.md`):

   ```sql
   SELECT COUNTIF(n > 1) AS usuarios_con_varias_fuentes, COUNT(*) AS usuarios
   FROM (
     SELECT user_pseudo_id,
            COUNT(DISTINCT CONCAT(COALESCE(NULLIF(traffic_source.source, ''), '(sin dato)'), ' / ',
                                  COALESCE(NULLIF(traffic_source.medium, ''), '(sin dato)'))) AS n
     FROM `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`
     WHERE _TABLE_SUFFIX BETWEEN '20201101' AND '20210131'
     GROUP BY user_pseudo_id
   )
   ```
6. **Pruebas sobre lo real.** `.venv\Scripts\python scripts/correr_pruebas.py` con los resultados reales. Todo
   debe pasar, ya sin omitidas. Y `.venv\Scripts\python scripts/normalizar.py --verificar` debe decir
   «Manifiesto al día».
7. **Hoja de Sheets.** Crear la hoja, una pestaña por resultado (ver `docs/tablero.md`), desde
   `resultados/maquina/`. **Los números van como números**, no como texto (con la configuración regional de
   Colombia «12.5» no se lee como decimal). Después, comparar las sumas de cada columna de la
   hoja con las del CSV.
8. **Tablero.** En Data Studio, seguir `docs/tablero.md`: origen Google Sheets, credenciales del propietario,
   rango fijo, tema y las 3 páginas. Si Sheets falla, plan B: «Upload CSV files».
9. **Cotejo.** Exportar los datos de cada gráfico a `evidencia/tablero_export/<gráfico>.csv` y correr
   `.venv\Scripts\python scripts/cotejo_tablero.py --regional en`. Va `en` aunque el informe esté en español: la
   pantalla muestra «1.234,5», pero el CSV trae el número crudo («1234.5»). Los 9 gráficos dejaron exportar, y las
   tablas dinámicas (g05 y g06) exportaron una fila por paso, así que también se cotejan solas. Sacar las
   capturas (lista en `docs/tablero.md`) y bajar el PDF del informe a `evidencia/tablero.pdf`.
10. **Cifras del README.** Escribir el hallazgo desde `resultados/`: cada número va en `cifras.csv` y dentro del
    bloque `<!-- cifras -->` del README. Poner las capturas en el lugar marcado «pendiente». Correr
    `.venv\Scripts\python scripts/correr_pruebas.py` otra vez y copiar su línea `PRUEBAS:` al README.
11. **Nada se comparte ni se publica** en este paso: el informe, la hoja y el repo siguen privados hasta que el
    dueño de la cuenta lo decida con las capturas a la vista.

## Decisiones del paso 5 (datos reales del 14-dic-2026)

Las consultas corrieron en la consola de BigQuery el 14-dic-2026. Lo que sigue sale de `resultados/maquina/`. Las
cuentas que no son una celda se sacaron con Python leyendo esos CSV, y se dice cuál es la cuenta.

1. **Sesiones.** `01_calidad` fila 13: 0 eventos sin `ga_session_id` de 4.295.584. Fila 14: 5.272 sesiones sin
   `session_start` de 360.129 (5.272 / 360.129 = 1,46 %). Son pocas. **Decisión:** se sigue sin el plan B de
   sesión por inactividad. El embudo empieza en 354.857 sesiones (360.129 − 5.272; `03_embudo`, total, paso 1).
2. **`transaction_id = '<Other>'`.** Fila 10: 0 de 5.692. **Decisión:** nada que cambiar; la regla de `sin_id`
   (NULL, vacío y `'(not set)'`) queda como está.
3. **Compras sin `transaction_id`.** Fila 15: 906 de 5.692 (15,92 %). Fila 11: 23 en NULL; fila 12: 0 vacías. El
   resto, 906 − 23 = 883, dice `'(not set)'` (en el detalle que devolvió `04_cuadre`, que no va en el repo, hay 883 filas `sin_id` con ese texto).
   **Decisión:** se quedan en `sin_id` y el README dice que son casi una de cada seis compras.
4. **Repetidos.** Fila 16: 326 `transaction_id` repetidos de 4.451 distintos. Compras con id: 5.692 − 906 = 4.786.
   Copias de más: 4.786 − 4.451 = 335, igual a `duplicada` en `04_cuadre`. Que sean 335 y no 326 se debe a ids que
   salen tres veces o más.
5. **Compras sin productos.** Fila 17: 2. En `04_cuadre`, `sin_items` = 0: las dos caen antes en `sin_id` o en
   `duplicada` (el orden de las categorías). No es un error.
6. **`item_id` con más de un `item_name`.** (Desde el 22-dic-2026 lo que aquí se llama «vistas» es «en pantalla», y
   `tasa_compra_pct` es `pct_pantalla_a_compra`: ver «Correcciones del 22-dic-2026».) Fila 24: 6 de 1.375 (0,44 %). `05_productos` tiene 1.381 filas y 1.375
   `item_id` distintos: esos 6 salen en dos filas cada uno. En 2 de los 6 la diferencia es solo `&quot;` frente a `"`.
   **Hallazgo más grande:** de las 1.381 filas, solo 5 tienen vistas y compras a la vez; 806 tienen compras sin
   vistas y 425 vistas sin compras. Las compras están todas en ids numéricos (14.072 sesiones con compra) y ninguna
   en ids `GGOE...`, que son los que tienen las vistas. O sea, en esta muestra ver y comprar el mismo producto llegan
   con ids distintos, y la tasa de compra de `05_productos` no dice nada. **Decisión (primera):** no se cambia el SQL
   ahora. Agrupar solo por `item_id` no lo arregla; habría que probar por `item_name`. Lo decide el dueño.
   **Comprobación por nombre (14-dic-2026, Python sobre `resultados/maquina/05_productos.csv`):** agrupando las
   1.381 filas por el nombre limpio (sin espacios a los lados y con `&quot;` como `"`) quedan 429 nombres; 388
   tienen vistas y compras a la vez, 8 solo compras y 33 solo vistas. De las sesiones de compra sumadas por fila
   (14.481), 13.902 (96,00 %) caen en nombres que también tienen vistas; por `item_id` eran 578 (3,99 %). Es una
   aproximación: sumar sesiones entre filas puede contar dos veces una sesión que compró el mismo producto con dos
   ids. **Decisión (nueva):** `05_productos` agrupa por el nombre limpio y trae `item_ids_distintos`.
   **Resultado real (14-dic-2026, 17:39, `job_3DooNXfcJprPWgR_KdGvNWGVYFRI`):** 429 filas, igual a los 429 nombres de la
   premisa. Cuentas con `scripts/resumen_productos.py` (guarda `evidencia/productos_resumen.csv`): 388 nombres con
   vistas y compras, 33 con vistas y sin compras, 8 con compras y sin vistas (388 + 33 + 8 = 429); 413 nombres juntan
   más de un id. Las tasas no pasan de 100. Los 5 ejemplos del README salen de este criterio: nombres con 4.000
   sesiones de vista o más y al menos una compra (93 de 98 con 4.000 o más), ordenados por `tasa_compra_pct` de menor
   a mayor. Advertencia: varios de los 33 y de los 8 parecen la misma prenda escrita distinto («Google F/C Long
   Sleeve Tee Charcoal» con 11.681 vistas y 0 compras frente a «Google F/C Longsleeve Charcoal» con 121 compras y 0
   vistas). Se ve por el nombre, no se comprobó con los ids, y por eso la tasa de compra es un piso.
7. **Fuente de tráfico.** Filas 18 y 21: `<Other>` en el 26,33 % de los eventos (fuente) y el 13,91 % (medio).
   En `06_fuentes`, las filas con fuente `<Other>` suman 81.099 de ingreso (81.099 / 362.165 = 22,39 %) y la
   fuente `(data deleted)` suma 50.064 (13,82 %). Juntas, 131.163 (36,22 %). **Decisión:** la tabla g09 sirve, con
   esa advertencia en el README.
8. **Una fuente por usuario.** Chequeo de la consola (`evidencia/fuente_por_usuario.md`): 42.260 de 270.154
   usuarios traen más de una fuente (42.260 / 270.154 = 15,64 %). Se corrió dos veces (17:10 copiado a mano, 17:41
   con el CSV exportado) y dio lo mismo. En `06_fuentes` los usuarios suman 333.388, más
   que los 270.154 únicos: se repiten entre filas. Las sesiones suman 360.129, lo mismo que la base de la fila 14 de
   `01_calidad`: no se repiten. Compras (5.692) e ingreso (362.165) dan el total.
9. **Moneda.** Chequeo `compras_en_otra_moneda` (bloque del paso 5), corrido el 14-dic-2026, 17:40, `job_y_aCjI_w1sZUVNBzYWP1Xt3wXgV1`:
   0 de 5.692 compras traen `purchase_revenue` distinto de `purchase_revenue_in_usd` (umbral 0,005). Las 5.692 son las
   mismas de `04_cuadre` y `control_totales`. Detalle en `evidencia/moneda.md` y `evidencia/moneda.csv`. **Decisión:** la
   moneda no explica la diferencia del cuadre. Lo que ve el cuadre: ningún ingreso trae centavos, y de las 833
   compras que difieren, 754 difieren en 1 dólar (399 hacia arriba y 355 hacia abajo), 73 en 2, 4 en 3 y 2 en 4;
   ninguna en más (`evidencia/cuadre_diferencias.csv`). Es consistente con redondeos u ofuscación, pero eso es una lectura, no una prueba. Límite: el
   chequeo no mira `item_revenue_in_usd`.

## Correcciones del 22-dic-2026

1. **Los productos de `items` son la lista de la página.** `05_productos` contaba como visto y como agregado al carrito cada
   producto que venía en el evento. La pista fue que salían 18,05 productos distintos por sesión con carrito (274.141 pares
   en 15.188 sesiones). El chequeo `sql/chequeos/lista_de_productos.sql` lo confirmó (`evidencia/lista_de_productos.md`).
   **Decisión:** la pregunta 3 pasa a ser «¿Qué productos salen mucho en pantalla y se compran poco?». `sesiones_vista` se
   llama ahora `sesiones_en_pantalla` y conserva sus cifras, porque lo que estaba mal era lo que yo decía de ellas.
   `sesiones_carrito` cuenta solo el producto con `quantity` mayor que cero: los pares bajan de 274.141 a 29.591. Las tasas
   se llaman `pct_pantalla_a_carrito` y `pct_pantalla_a_compra`. La de compra no cambia; la de carrito sí.
   **Resultado:** `job_i0wEF8bdKXPe-BXZQMlr1UrIIZ7V`, 429 filas, los mismos nombres. Los 5 ejemplos del README son los mismos.
   Una de esas filas es `(not set)` (409 sesiones con compra) y no es un producto: quedan 428 nombres, y los que tienen pantalla
   y compra son 387, no 388.
2. **«Ver productos» en el embudo.** `view_item` también sale en páginas con lista y a veces sin ningún producto. El embudo
   cuenta el evento y no los productos, así que sus cifras no cambian. **Decisión:** se aclara en `sql/03_embudo.sql` y en el
   README. La consulta corrió otra vez (`job_3HHaRQxEWmhr2QV6vPc8fiNH-7T2`) y sus 791 filas salieron idénticas.
3. **Las 335 duplicadas.** Comparando usuario, sesión, monto y productos, 320 son registros repetidos de una compra que
   ya estaba y 15 son compras distintas que comparten el id (1.190). Detrás de los 320 registros hay 314 compras. Sobran 21.518
   en la suma por compra y 21.509 en la suma por productos. Es el chequeo `sql/chequeos/compras_repetidas.sql`
   (`evidencia/compras_repetidas.md`). **Decisión:** `04_cuadre` sigue igual, porque su regla es el id. Lo que cambia es el
   consejo: para sumar el ingreso se sacan los 320 registros repetidos, no los 335.
4. **Las 906 compras sin id.** Busqué repetidas con el mismo criterio, sin el id (`sql/chequeos/compras_sin_id.sql`,
   `evidencia/compras_sin_id.md`). 450 valen 0 en los dos ingresos. De las 456 con ingreso, 30 son iguales a otra anterior y
   suman 1.110. No alcanza para decir que son repetidas: entre compras con ids distintos también pasa, en 176 de 4.466.
   **Decisión:** se quedan todas en `sin_id` y el README lo cuenta como un indicio, no como una prueba.

## Lista de comprobación final

Estado al 22-dic-2026.

- [ ] `evidencia/licencia.md` con URL, fecha y texto de los términos. A medias: se buscó y no se encontró texto de
  licencia. **Decisión del dueño (22-dic-2026):** se publican solo resúmenes con crédito a Google; la lista compra por
  compra de `04_cuadre` sale con `scripts/recortar_detalle.py`.
- [x] `evidencia/bytes_consola.csv`: bytes estimados de cada consulta y de cada prueba (texto de la consola, redondeado).
- [x] Las 8 pruebas de `pruebas_sql/bigquery/` dieron `coincide = true` el 14-dic-2026. Cambiaron los eventos de prueba
  y `05_productos.sql`, y las 7 que leen eventos se volvieron a correr ese día (17:36 a 17:38): las 7 dieron `true`.
  Volvieron a cambiar el 22-dic-2026 y las 7 se corrieron por tercera vez (16:50 a 16:53): las 7 dieron `true`.
- [x] `resultados/maquina/`, `resultados/excel/` y `resultados/manifiesto.json` con las 8 consultas (`05_productos`
  y `03_embudo` corridas de nuevo el 22-dic-2026 y normalizadas con su huella).
- [x] Chequeo de moneda en `evidencia/moneda.md` (paso 5): 0 de 5.692 compras en otra moneda.
- [x] `scripts/correr_pruebas.py`: 170 aprobadas, 0 omitidas, 0 fallidas (22-dic-2026).
- [x] `scripts/normalizar.py --verificar`: «Manifiesto al día».
- [x] Días con datos = tablas que reporta `00_perfil` (lo revisa una prueba): 92 y 92.
- [x] Hoja de Sheets con números como números. En vez de leer 5 celdas se compararon las sumas de cada columna con los CSV
  (14-dic-2026) y, en la pestaña `04_diferencias`, las 11 filas completas (22-dic-2026). En `05_productos` se compararon las 429
  filas completas después de corregirla (22-dic-2026).
- [x] Tablero armado (22-dic-2026). El rango fijo 01/11/2020 a 31/01/2021 va en g08, no en todo el informe (ver «Cómo
  quedó» en `docs/tablero.md`).
- [x] `evidencia/cotejo_tablero.csv` sin filas distintas de «si»: 3.656 cifras, 0 diferencias (22-dic-2026).
- [x] 4 capturas en `capturas/` y `evidencia/tablero.pdf`.
- [x] README: hallazgo desde `cifras.csv`, capturas puestas, línea `PRUEBAS:` actualizada y `scripts/verificar_cifras.py`
  sin problemas.
- [x] Búsqueda en el historial de git: 0 claves, correos, rutas personales e IDs de proyecto. Hecha el 14-dic-2026
  con `git log -p --all` hasta el commit de este paso: 0 IDs de proyecto, 0 rutas de usuario de Windows, 0 claves
  de API de Google, y `@gmail` solo aparece dentro del patrón de la prueba de privacidad. Hay que repetirla antes de
  publicar.
- [ ] Nada compartido ni publicado sin el sí del dueño de la cuenta.

Nota sobre `sql/01_calidad.sql`: sus comentarios (cerca de las líneas 42-43 y 118-119) dicen que usa la misma limpieza que `05_productos` y que la fila 24 decide si 05 agrupa por `item_id`. Ya no es cierto: 05 agrupa por el nombre limpio. No se corrigieron porque la huella del `.sql` se calcula sobre todo el texto, comentarios incluidos, y cambiarlos obligaría a repetir la consulta en BigQuery.
