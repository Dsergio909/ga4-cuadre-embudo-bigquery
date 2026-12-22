# Cuadre de ingresos y embudo de una tienda en línea con BigQuery

![Pruebas](https://github.com/Dsergio909/ga4-cuadre-embudo-bigquery/actions/workflows/pruebas.yml/badge.svg)

El área comercial de una tienda en línea tiene dos «ingresos del trimestre» y no coinciden. Uno sale de sumar
lo que dice cada compra y el otro de sumar cada producto vendido. No sabe en cuál confiar, y tampoco sabe en qué
paso del sitio se pierde la compra. Lo armé con SQL para BigQuery sobre la muestra pública de GA4 (Google
Analytics 4, la analítica web de Google). Las consultas corrieron en BigQuery el 14-dic-2026 sobre esa muestra.
La hoja de cálculo que alimenta el tablero ya está hecha (6 pestañas, privada). Con ella armé el tablero en Data Studio (antes Looker Studio), también privado: aquí van sus capturas.

La historia del área comercial es inventada para darle un caso al análisis. Los datos son públicos y van con su fuente.

> **Estado (22-dic-2026):** el SQL corrió sobre la muestra real y los resultados están en `resultados/`. La hoja de
> Google Sheets está cargada y comprobada contra los CSV. El tablero está armado y cotejado contra `resultados/`: 3.656 cifras,
> 0 diferencias.

## Las tres preguntas

1. ¿Por qué no cuadran los dos ingresos? Cada compra cae en un tipo de diferencia y se explica cuánto pesa cada uno.
2. ¿En qué paso del embudo se cae la compra, por dispositivo y por país?
3. ¿Qué productos se ven mucho y se compran poco?

## Lo que encontré

Cada número de esta parte sale de `cifras.csv`, que dice de qué archivo y de qué fila de `resultados/` viene.
Una prueba lo revisa. Los ingresos están en dólares.

<!-- cifras -->
**Los dos ingresos.** Sumando lo que dice cada compra da 362.165. Sumando cada producto vendido da 362.110. La
diferencia es de 55 sobre 5.692 compras.

Es poca plata, pero el total engaña porque sale de partes que se cancelan:

| Tipo de compra | Compras | Compra menos productos |
|---|---|---|
| Cuadra (sin diferencia) | 3.618 | 0 |
| Difiere | 833 | 78 |
| Duplicada (el `transaction_id` ya había salido antes) | 335 | 10 |
| Sin productos | 0 | 0 |
| Sin `transaction_id` | 906 | -33 |
| Total | 5.692 | 55 |

- Lo que más mueve la diferencia son las 833 compras que difieren: en ellas la compra dice 78 más que sus productos.
  Pero cada una difiere por pocos dólares, unas hacia arriba y otras hacia abajo, y ningún ingreso de la muestra
  trae centavos (el desglose está debajo de este bloque). Mi lectura probable es que son redondeos o efecto de la
  ofuscación de la muestra, más que errores de la tienda. Con estos datos no lo puedo comprobar.
- Las 906 compras sin `transaction_id` van al revés (-33) y tapan parte de eso. Mirando solo el total parece que
  casi cuadra, y no es así.
- Las 335 duplicadas casi no cambian la diferencia, pero las dos sumas las cuentan, y por el lado de la compra
  valen 22.708. Si son la misma compra registrada dos veces, los dos ingresos están inflados en esa plata. Con
  estos datos no lo puedo comprobar.

¿En cuál confiar? En ninguna de las dos tal cual. Primero hay que sacar las duplicadas y decidir qué hacer con las
compras sin id. La moneda no es la causa: ninguna compra viene en otra moneda (ver «Qué tan sucios vienen los
datos reales»).

**El embudo.** De 354.857 sesiones que empiezan, solo 75.261 ven un producto (21,21 %). Ahí se pierden 279.596
sesiones: es la caída más grande en número. En proporción, el paso más duro es el siguiente, de ver el producto a
agregarlo al carrito: pasa el 19,76 % (14.870 sesiones) y se pierden 60.391.

Por dispositivo casi no cambia. Ver un producto: 21,28 % en desktop, 21,12 % en mobile y 21,04 % en tablet.
Agregarlo al carrito: 19,64 %, 19,96 % y 19,06 %.

Al final, 539 sesiones hacen todo el camino en orden, el 0,15 % de las que empiezan. Ojo: eso no se compara con
las 5.692 compras. El embudo es estricto: una sesión que paga sin pasar por el carrito, o que hace un paso antes
que el anterior, no llega al final.
<!-- /cifras -->

<!-- cifras -->
De las 833 que difieren, 754 difieren en un dólar, 73 en dos, 4 en tres y 2 en cuatro. Ninguna en más. De las 335 duplicadas, 269
no tienen diferencia entre la compra y sus productos, y de las 906 sin id, 804 tampoco.
<!-- /cifras -->

Ese conteo está en `evidencia/cuadre_diferencias.csv`. La lista compra por compra no va en el repo: quien la quiera la
saca corriendo `sql/04_cuadre.sql` en BigQuery, que en el sandbox es gratis.

**Los productos.** `sql/05_productos.sql` agrupa por el nombre limpio del producto y no por su `item_id`, porque en
la muestra la vista y la compra del mismo producto llegan con ids distintos.

<!-- cifras -->
Salen 429 nombres. De ellos, 388 tienen vistas y compras, 33 tienen vistas y ninguna compra, y 8 tienen compras y
ninguna vista.
<!-- /cifras -->

Para responder la pregunta 3 tomé los productos que más se ven: los que tienen 4.000 sesiones de vista o más y al
menos una compra. De esos, estos 5 tienen la tasa de compra más baja. La tasa es las sesiones que vieron el
producto y también lo compraron, entre las sesiones que lo vieron. No es «compras entre vistas»: la columna
«Sesiones que lo compran» cuenta también sesiones que compraron sin haberlo visto, por eso
4 compras entre 4.596 vistas darían 0,09 y la tabla dice 0,07:

<!-- cifras -->
| Producto | Ids juntados | Sesiones que lo ven | Sesiones que lo compran | De las que lo vieron, % que lo compró |
|---|---|---|---|---|
| YouTube Women's Favorite Tee White | 3 | 8.261 | 5 | 0,06 |
| Google Bottle Cleaner | 2 | 4.596 | 4 | 0,07 |
| Google Land & Sea Women's Eco Tee | 6 | 7.073 | 10 | 0,13 |
| Google Laptop Sleeve Charcoal | 2 | 7.840 | 12 | 0,14 |
| Android Small Trace Journal Black | 2 | 8.959 | 14 | 0,15 |
<!-- /cifras -->

Tres advertencias sobre estas cifras:

- **Una fila no siempre es un solo producto.** Dos productos distintos con el mismo nombre quedan en una sola fila.
  Y en <!-- cifras -->413 de los 429 nombres<!-- /cifras --> se juntaron más de un id. No comprobé si esos ids son
  variantes del mismo producto (talla o color) o ids repetidos para lo mismo.
- **La tasa de compra es un piso, no una medida exacta.** El nombre con que se ve un producto y el nombre con que se
  compra no siempre se escriben igual. Por ejemplo, <!-- cifras -->«Google F/C Long Sleeve Tee Charcoal» tiene 11.681
  sesiones de vista y 0 de compra, y «Google F/C Longsleeve Charcoal» tiene 121 de compra y 0 de vista<!-- /cifras -->.
  Por el nombre parecen la misma prenda, pero no lo comprobé con los ids. Algo así explica varios de los 33 nombres
  con vistas y sin compras y de los 8 con compras y sin vistas, y puede estar bajando también las tasas de la tabla.
- **Es una muestra ofuscada de 3 meses**, no la tienda real: sirve para mostrar el método, no para decidir qué
  producto sacar del catálogo.

## Qué tan sucios vienen los datos reales

Lo mide `sql/01_calidad.sql`. Lo que encontré y lo que decidí:

<!-- cifras -->
- **Sesiones.** Hay 0 eventos sin `ga_session_id` en 4.295.584. Hay 5.272 sesiones sin `session_start` de
  360.129 (1,46 %). Son pocas, así que no hace falta el plan B de armar la sesión por tiempo sin actividad. Esas
  sesiones quedan fuera del embudo, y por eso el embudo empieza en 354.857.
- **Compras sin id.** 906 compras (15,92 %) no traen `transaction_id`: 23 vienen en NULL y el resto dice
  `(not set)`. Es casi una de cada seis compras, y el cuadre no las puede revisar.
- **`<Other>` en `transaction_id`.** 0. La regla de `sin_id` no cambia nada aquí.
- **Ids repetidos.** 326 `transaction_id` salen en más de una compra, de 4.451 distintos. Como algunos salen tres
  veces o más, dan 335 copias de más: son las duplicadas del cuadre.
- **Compras sin productos.** sql/01_calidad.sql cuenta 2, pero en el cuadre la categoría sin productos queda en 0.
  Las dos caen antes en sin id o en duplicada, porque cada compra va a la primera categoría que cumple.
- **Productos con más de un nombre.** 6 `item_id` de 1.375 traen dos nombres. Eso es poco. Lo grave es otra cosa:
  en esta muestra, ver un producto y comprarlo casi nunca llegan con el mismo `item_id` (las vistas traen ids tipo
  `GGOE…` y las compras ids numéricos). La primera versión de sql/05_productos.sql agrupaba por `item_id`, así
  que dejaba las vistas en una fila y las compras en otra, y la tasa de compra salía en cero casi siempre. Por eso
  la cambié para agrupar por el nombre limpio del producto, y la corrí de nuevo: salen 429 nombres (ver «Los
  productos»).
- **Fuente de tráfico.** `traffic_source.source` viene en `<Other>` en el 26,33 % de los eventos y el medio en el
  13,91 %. En sql/06_fuentes.sql la fuente que más ingreso trae es google / organic (95.775), y después del
  directo aparece `(data deleted)` con 50.064. `<Other>` / `<Other>` trae 35.470. El relleno no se lleva casi todo
  el ingreso, pero sí más de un tercio. La tabla sirve, con esa advertencia.
- **Una fuente por usuario.** No se cumple: 42.260 de 270.154 usuarios traen más de una fuente (chequeo de la consola,
  corrido dos veces con el mismo resultado; el CSV exportado está en evidencia/fuente_por_usuario.csv). Por eso en sql/06_fuentes.sql los usuarios se repiten
  entre filas y no se pueden sumar. Las sesiones no se repiten: sumadas dan 360.129, lo mismo que cuenta
  sql/01_calidad.sql.
- **Moneda.** Comprobada: de 5.692 compras, 0 traen `purchase_revenue` distinto de `purchase_revenue_in_usd`
  (evidencia/moneda.md). La moneda no explica las compras que difieren en el cuadre. Límite: el chequeo mira las
  compras, no `item_revenue_in_usd`, la columna de los productos.
<!-- /cifras -->

Las cuentas que no son una celda de `resultados/` (por ejemplo, cuánto ingreso viene con fuente `<Other>`) están en
[docs/FASE_B.md](docs/FASE_B.md), en «Decisiones del paso 5», con cómo se sacaron.

## El tablero

Son 3 páginas en Data Studio, una por pregunta. El informe es privado, así que lo muestro en capturas (salen del PDF que
exporta Data Studio, [evidencia/tablero.pdf](evidencia/tablero.pdf)).

**1. Cuadre**

![Página 1 del tablero: compras por categoría, diferencia total de 55 dólares y compras que no cuadran por tamaño de la diferencia](capturas/01_cuadre.png)

**2. Embudo**

![Página 2 del tablero: sesiones por paso del embudo, por dispositivo y por país](capturas/02_embudo.png)

**3. Productos y día a día**

![Página 3 del tablero: productos más vistos, ingreso por día con su media móvil y fuentes de adquisición](capturas/03_productos_diario.png)

Exporté los datos de los 9 gráficos y los comparé uno por uno con `resultados/`: 3.656 cifras, 0 diferencias
([evidencia/cotejo_tablero.csv](evidencia/cotejo_tablero.csv), lo hace `scripts/cotejo_tablero.py`). Los nombres de las columnas
son los mismos de los resultados a propósito: así el cotejo es automático.

## De dónde salen los datos

- **Fuente:** `bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`, la muestra oficial del export de
  GA4 a BigQuery de la Google Merchandise Store, del 1 de noviembre de 2020 al 31 de enero de 2021.
  Página oficial: [GA4 ecommerce demo dataset](https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset)
  (leída el 12-dic-2026).
- **Advertencias de Google sobre la muestra** (traducidas):
  - Es una muestra ofuscada de una tienda real y no se puede comparar con la cuenta demo de Google Analytics.
  - Algunos campos traen valores de relleno: `<Other>`, NULL y `''`. `sql/01_calidad.sql` cuenta cuántos hay en
    cada columna que uso.
  - Por la ofuscación, la coherencia interna de los datos puede ser limitada.
- `traffic_source` es la fuente y el medio que trajeron al usuario **la primera vez**, no los de cada sesión, y no
  cambian si después vuelve por otra campaña
  ([documentación de GA4](https://support.google.com/analytics/answer/7029846), leída el 12-dic-2026). Por eso
  `sql/06_fuentes.sql` dice «el ingreso de los usuarios que llegaron la primera vez por tal fuente», no «el ingreso
  que trajo tal fuente». En la muestra eso no se cumple del todo: hay usuarios con más de una fuente (ver «Qué tan
  sucios vienen los datos reales»).
- Ninguna cifra de este repo describe la tienda real de Google.
- El repo no copia la muestra: guarda solo los resúmenes que sacan las consultas, que son pocas filas.

## Cómo está armado

```mermaid
flowchart LR
    A[BigQuery: muestra pública de GA4] -->|sql/ en la consola o scripts/correr.py| B[CSV de cada consulta]
    B -->|scripts/normalizar.py| C[resultados/maquina y resultados/excel]
    C --> D[Hoja de Google Sheets]
    D --> E[Tablero de Data Studio]
    C -->|cifras.csv y pytest| F[README: cada cifra comprobada]
```

| Pregunta | Consulta |
|---|---|
| ¿Cuántas tablas diarias hay, de qué fechas y cuánto pesan? | `sql/00_perfil.sql` (lee metadatos, no eventos) |
| ¿Qué tan sucios vienen los campos que uso? | `sql/01_calidad.sql` |
| ¿Cómo va cada día, por dispositivo? Con media móvil de 7 días | `sql/02_diario.sql` |
| ¿En qué paso se cae la compra? | `sql/03_embudo.sql` |
| ¿Por qué no cuadran los dos ingresos? | `sql/04_cuadre.sql` |
| ¿Qué productos se ven mucho y se compran poco? | `sql/05_productos.sql` |
| ¿Cuánto ingreso y cuántas sesiones hay por fuente y medio con que llegó el usuario la primera vez? | `sql/06_fuentes.sql` |
| ¿Los totales dan igual por otro camino? | `sql/control_totales.sql` |

Algunas decisiones:

- **El cuadre.** Comparo, compra por compra, `ecommerce.purchase_revenue` con la suma de
  `items.item_revenue_in_usd`. Cada compra cae en una sola categoría, en este orden: `sin_id` (no trae
  `transaction_id`: NULL, vacío o `(not set)`; `'<Other>'` no cuenta como sin_id: es un valor escrito, no un dato que falta, así que se trata como un id y, repetido, caería en `duplicada`. En la muestra real no hay ninguno: fila 10 de `01_calidad`), `duplicada` (el id ya apareció antes, lo marco con `ROW_NUMBER()`), `sin_items` (no trae
  productos), `cuadra` o `difiere`. La tolerancia del «cuadra» es un centavo y está escrita al inicio del archivo.
  La diferencia se redondea al centavo antes de comparar: en FLOAT64, 10,01 menos 10,00 no da 0,01 exacto, y sin
  redondear el mismo centavo caería unas veces en `cuadra` y otras en `difiere`.
- **Moneda.** `purchase_revenue` viene en la moneda de la tienda e `item_revenue_in_usd` en dólares. El cuadre los
  compara tal cual: si la muestra trae compras en otra moneda, caerían en `difiere` por la moneda y no por un error.
  El chequeo (paso 5 de [docs/FASE_B.md](docs/FASE_B.md)) lo corrí: ninguna compra de la muestra viene en otra
  moneda (`evidencia/moneda.md`).
- **Productos.** `05_productos` agrupa por el nombre limpio del producto (sin espacios a los lados y con `&quot;`
  escrito como `"`), no por `item_id`. Una sesión cuenta una vez por producto aunque lo vea con un id y lo compre
  con otro. La columna `item_ids_distintos` dice cuántos ids se juntaron bajo ese nombre. Límite: dos productos
  distintos con el mismo nombre quedan en una sola fila. `item_id` e `item_name` vacíos o NULL se juntan en
  `(sin dato)`.
- **El embudo es ordenado.** Por sesión tomo la primera vez de cada paso y un paso solo cuenta si el anterior pasó
  antes o en el mismo instante. Una sesión que paga sin pasar por el carrito se queda en «view_item». Como cuenta la
  primera vez de cada paso, una sesión que agrega al carrito antes de ver el producto también se queda en
  «view_item», aunque después repita todo en orden. La caída entre pasos sale con `LAG`.
- **Sesión** es `user_pseudo_id` + `ga_session_id`. El día es `event_date`, no `event_timestamp`, que está en
  microsegundos UTC.
- **El tablero no lee BigQuery en vivo.** Lee una hoja de Google Sheets con los resultados. Hay tres razones. El
  sandbox de BigQuery borra sus tablas y vistas a los 60 días. Las consultas con comodín (`events_*`) no usan caché,
  así que cada recarga volvería a cobrar. Y así quien vea el tablero no dispara consultas. Si Sheets falla, el plan B es subir los CSV
  de `resultados/maquina/` directo a Data Studio. Una tercera opción sería un origen BigQuery con «Custom query»
  contra `bigquery-public-data`, con credenciales del propietario y frescura de 12 horas. No la uso.

SQL que se usa: CTE (subconsultas con nombre, en `WITH`), funciones de ventana (`ROW_NUMBER`, `LAG`, `FIRST_VALUE`,
suma móvil con `RANGE`), `UNNEST` (abre los campos anidados en filas), `COUNTIF`, `LOGICAL_OR` y `SAFE_DIVIDE`.

## Cómo cuido el costo

- El filtro `_TABLE_SUFFIX BETWEEN '20201101' AND '20210131'` va como constante en cada consulta. Si no, BigQuery
  lee todas las tablas diarias.
- Pido solo las columnas que uso. Nunca `SELECT *`. Tampoco uso `LIMIT` para ahorrar, porque no baja los bytes leídos.
- No creo tablas ni vistas en el proyecto: el SQL solo lee.
- `scripts/correr.py` hace primero un dry run (simulacro: BigQuery estima los bytes sin correr nada), que no
  cobra. Si la estimación pasa del tope de `config.toml`, se detiene sin correr. Si no, corre con `maximum_bytes_billed` = estimación + 20 %, con un piso de 10 MiB para
  que una consulta muy pequeña no falle por el mínimo que cobra BigQuery (ese mínimo está sin comprobar), y nunca
  más que el tope. Si el piso pasa del tope, no corre nada. Anota cada corrida en `resultados/bitacora_corridas.csv`.
- Una prueba revisa en cada `.sql` que el filtro `_TABLE_SUFFIX` sea constante, que no haya `SELECT *`, `LIMIT` ni
  nada que escriba, y que las tablas citadas sean de `bigquery-public-data`. Que cada consulta pida solo las
  columnas que usa lo revisé leyéndolas, no con una prueba.

Lo que leyó cada consulta el 14-dic-2026, según la consola de BigQuery. Es el texto que muestra la consola, ya
redondeado y con punto decimal, no una medida exacta (detalle en `evidencia/bytes_consola.csv` y
`evidencia/bytes_consola_nota.md`):

| Consulta | Procesados | Facturados |
|---|---|---|
| `00_perfil` | 0 B | 0 B |
| `01_calidad` | 2.02 GB | 2.02 GB |
| `02_diario` | 1 GB | 1 GB |
| `03_embudo` | 1.04 GB | 1.04 GB |
| `04_cuadre` | 1.14 GB | 1.14 GB |
| `05_productos` | 1.09 GB | 1.09 GB |
| `06_fuentes` | 1.01 GB | 1.01 GB |
| `control_totales` | 94.37 MB | 95 MB |
| Chequeo de una fuente por usuario | 169.59 MB | 170 MB |
| Chequeo de moneda | 53.45 MB | 54 MB |
| Las 8 pruebas de `pruebas_sql/bigquery/` | 0 B cada una | 0 B cada una |

`05_productos` y el chequeo de fuente por usuario se corrieron dos veces el 14-dic-2026 (la primera de `05_productos`
fue con la versión que agrupaba por `item_id`). La tabla trae los bytes de la corrida vigente; las dos están en
`evidencia/bytes_consola.csv`.

Ninguna pasó del tope por consulta de `config.ejemplo.toml` (10 GiB).

## Cómo correrlo

Necesitas Python 3.12 y Git. Las pruebas no se conectan a Google y tardan pocos segundos.

En Windows, en PowerShell o cmd (sin activar el entorno: cada comando usa el Python de `.venv`):

```powershell
git clone https://github.com/Dsergio909/ga4-cuadre-embudo-bigquery.git
cd ga4-cuadre-embudo-bigquery
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python -m pytest
```

O, para que además guarde la salida en `resultados_pruebas/`: `.venv\Scripts\python scripts/correr_pruebas.py`.

En Mac o Linux es lo mismo con `python3.12 -m venv .venv` y `.venv/bin/python` en vez de `.venv\Scripts\python`.

Para volver a correr las consultas sobre la muestra real hay dos caminos (abajo, `python` es el de `.venv`):

1. **La consola de BigQuery**, sin instalar nada: antes de pegar cada archivo de `sql/`, anota su huella con
   `python scripts/normalizar.py --huella <consulta>`. Pega, revisa los bytes que estima el validador, corre, baja
   el CSV a una carpeta `entrada_consola/` (créala: no viene en el repo) y pásalo por
   `python scripts/normalizar.py <consulta> entrada_consola/<consulta>.csv --huella-sql <huella> --job-id <id>`.
   Si el `.sql` cambió entre pegarlo y normalizar, falla.
2. **`python scripts/correr.py`**: necesita la CLI de Google Cloud con `gcloud auth application-default login` y el
   ID del proyecto en la variable `GA4_PROYECTO_FACTURACION` (copia `.env.ejemplo` o `config.ejemplo.toml`).

Los pasos completos para correr sobre la muestra real y armar el tablero (lo que llamo FASE B; la FASE A es
todo lo que se pudo hacer y probar sin cuenta), con su lista de comprobación, están en
[docs/FASE_B.md](docs/FASE_B.md). La guía del tablero, gráfico por gráfico, en [docs/tablero.md](docs/tablero.md).

## Cómo lo probé

El SQL no se puede probar contra BigQuery sin una cuenta, así que armé un juego de eventos **ficticios** con la
misma forma anidada del export de GA4 (`pruebas_sql/eventos_prueba.json`). Tiene a propósito los casos difíciles:

- una sesión que compra en orden, otra que paga sin pasar por el carrito y otra que agrega al carrito antes de ver el producto;
- dos pasos en el mismo microsegundo;
- dos usuarios con el mismo `ga_session_id` y la misma fuente, y una sesión que cambia de dispositivo;
- un `transaction_id` repetido cuyas copias no suman igual, una compra sin productos y otra sin id;
- una compra que difiere en un centavo justo y otra que solo difiere por el redondeo de FLOAT64;
- días a 3 y a 7 días de distancia para la media móvil;
- un evento sin `ga_session_id` y un evento que no es compra pero trae ingreso;
- valores `<Other>`, NULL y vacíos (también una fuente vacía con el medio lleno y un medio NULL con la fuente llena);
- un producto que se ve con un `item_id` y se compra con otro, y su nombre escrito una vez con `&quot;` y espacios;
- un evento de un día fuera del rango.

Las respuestas esperadas las calculé a mano en `pruebas_sql/esperado/`, con una columna que explica cada número.

- **La lógica:** cada `.sql` corre en DuckDB sobre esos eventos (sqlglot traduce de BigQuery a DuckDB) y se compara
  fila por fila con lo esperado. DuckDB es solo para las pruebas, no para el análisis.
- **Invariantes** (cosas que siempre deben cumplirse):
  - el embudo nunca sube de un paso al siguiente;
  - las categorías del cuadre suman el total;
  - lo diario suma lo mismo que `control_totales`;
  - las compras y el ingreso son los mismos en `02`, `04`, `06` (sumado por fuente) y `control`;
  - las fechas caen en el rango;
  - ningún porcentaje pasa de 100;
  - los días con datos son los mismos que las tablas que cuenta `00_perfil`.

  Corren sobre los datos de prueba y sobre los resultados reales de `resultados/`.
- **Para BigQuery:** `pruebas_sql/bigquery/` tiene las mismas pruebas con los eventos escritos dentro de la consulta,
  sin leer ninguna tabla. Las corrí en la consola el 14-dic-2026: las 8 dieron una fila con `coincide = true` y
  0 B leídos. Después corrieron las 8 consultas reales (`resultados/manifiesto.json` guarda la huella del SQL, el
  `job_id` y los bytes de cada una). Ese mismo día cambié `05_productos.sql` y los eventos de prueba, y volví a correr en
  la consola las 7 pruebas que leen eventos (todas menos la de `00_perfil`) y la consulta `05_productos`: las 7
  dieron una fila con `coincide = true` y 0 B procesados, y `05_productos` salió con la huella nueva en el
  manifiesto. La prueba de `05_productos` da 3 filas obtenidas contra 3 esperadas.
- **Lo demás:** el formato español de ida y vuelta de `normalizar.py` (también el CSV que guarda Excel en Windows),
  las huellas del manifiesto (si un `.sql` cambia después de correrlo, falla), `correr.py` con un cliente falso,
  que cada cifra del hallazgo salga de `cifras.csv` y de los resultados, y que no haya datos personales ni claves
  en el repo.

Último resultado, de `resultados_pruebas/pytest_ultimo.txt`. Ya no hay omitidas: las que esperaban los resultados
reales ahora corren sobre ellos.

PRUEBAS: 150 aprobadas · 0 omitidas (esperan FASE B) · 0 fallidas

Ninguna falla ni queda omitida. `test_manifiesto_al_dia` volvió a pasar al correr `05_productos` de nuevo y normalizar su
resultado (`scripts/normalizar.py --verificar` dice «Manifiesto al día»).

La prueba de privacidad ya no confunde con un celular el número de bytes de `00_perfil` (`bytes_en_rango` y
`bytes_dataset`): esas dos columnas de ese archivo se saltan por su nombre. Una prueba comprueba que un celular
escrito en cualquier otra columna, o en cualquier otro archivo, sigue saltando.

## Lo que todavía no

- El tablero no tiene enlace público ni filtros para el que lo mira: es una foto de 3 páginas. Lo que quedó distinto a la
  guía está en [docs/tablero.md](docs/tablero.md), en «Cómo quedó».
- La licencia de los datos. Busqué y no encontré un texto que diga si se pueden volver a publicar resúmenes de la
  muestra (`evidencia/licencia.md`). Por eso `resultados/` trae solo totales y resúmenes, con el crédito a Google, y
  no la lista compra por compra.
- La pregunta 3 queda respondida con una advertencia: la tasa de compra por producto es un piso, porque un mismo
  producto puede verse con un nombre y comprarse con otro. Hay que mirar con los ids cuáles son el mismo producto
  antes de decidir algo con esas tasas.
- `correr.py` solo se probó con un cliente falso. La corrida real fue por la consola.
- Los bytes de cada consulta son el texto redondeado de la consola, y la hora de cada corrida se anotó sin zona
  horaria.
- No se actualiza solo: el sandbox no tiene facturación y los datos de la muestra no cambian.
- El tablero lee una foto fija de los resultados, no BigQuery en vivo.
- Las cifras describen una muestra ofuscada, no la tienda real.

## Cómo explicarlo en 2 minutos

> Quería practicar BigQuery con datos de verdad de un sitio de comercio electrónico, así que tomé la muestra pública
> de GA4 de la tienda de Google y me inventé un caso: un área comercial con dos ingresos del trimestre que no cuadran.
>
> La primera consulta mide qué tan sucios vienen los datos, porque Google avisa que algunos campos traen valores
> de relleno. Después viene el cuadre compra por compra: comparo lo que dice cada compra con la suma de sus
> productos, y cada compra cae en un tipo de diferencia: sin id, repetida, sin productos, o con un valor distinto. Así la diferencia
> total queda explicada por partes.
>
> También armé el embudo, pero ordenado: un paso solo cuenta si el anterior pasó antes (o a la vez). Si alguien paga sin pasar por
> el carrito, no lo cuento como una compra del embudo completo.
>
> Lo que más cuidé fue que todo se pueda comprobar. Probé el SQL sin cuenta, con eventos ficticios que tienen a
> propósito los casos raros que listo arriba, y con respuestas que calculé a mano. Ninguna cifra del hallazgo se escribe a
> mano: una prueba la compara con los resultados. Y cada consulta tiene un tope de costo antes de correr.
>
> Después lo corrí en BigQuery sobre la muestra real. Los dos ingresos casi coinciden, pero el total engaña: unas
> compras dan de más, otras de menos, y casi una de cada seis compras no trae id.
>
> Con esos resultados armé un tablero de 3 páginas y comparé cada cifra que muestra con la que salió de BigQuery: no hubo diferencias.

## Qué hay en el repo

| Carpeta | Qué tiene |
|---|---|
| `sql/` | Las 8 consultas, comentadas |
| `scripts/` | `correr.py` (ruta automática con tope de costo), `normalizar.py` (formatos y manifiesto), `verificar_cifras.py`, `recortar_detalle.py` (saca del cuadre la lista compra por compra y la deja contada), `resumen_productos.py` (las cuentas de `05_productos` que citan las cifras), `cotejo_tablero.py`, `correr_pruebas.py` y los generadores de la maqueta y de las pruebas para BigQuery |
| `pruebas/` | Las pruebas con pytest |
| `pruebas_sql/` | Los eventos ficticios, las respuestas esperadas y las pruebas para BigQuery |
| `resultados/` | Los resultados resumidos de cada consulta sobre la muestra real, en formato máquina y en formato Excel en español, y el manifiesto con huellas |
| `evidencia/` | Lo que se anotó de la consola: bytes y `job_id` de cada corrida, el conteo de las compras que no cuadran, los chequeos de moneda y de fuente por usuario, y la búsqueda de la licencia |
| `docs/` | La guía del tablero, los pasos para correr sobre la muestra real y la maqueta |
| `revision/` | Script para pedirle una segunda opinión a una IA local por ángulos |
| `cifras.csv` | De dónde sale cada cifra del README |
| `requirements.txt` | Las librerías de Python que usan las pruebas y los scripts |
| `config.ejemplo.toml` | Modelo de configuración de `scripts/correr.py`: se copia como `config.toml` (ese no va a git) |
| `.env.ejemplo` | Modelo de variables de entorno: se copia como `.env` (no va a git) y deja vacío el ID del proyecto de Google Cloud |

## Sobre cómo lo hice

El código lo escribió Claude (IA). Yo definí el problema y las preguntas, y revisé. Las pruebas automáticas están
para que nada de esto dependa de creerme.

## Licencia

- Código (SQL, Python y documentos): [MIT](LICENSE), a nombre de Sergio García Celis.
- La licencia no cubre los datos de Google: la muestra de GA4 y los resúmenes de `resultados/` siguen los términos de
  Google. Los busqué y no encontré un texto que diga si se pueden volver a publicar (`evidencia/licencia.md`).
