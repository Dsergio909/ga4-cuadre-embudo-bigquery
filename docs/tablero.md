# Guía del tablero en Data Studio (antes Looker Studio)

Para armarlo clic por clic en la FASE B. El tablero lee una hoja de Google Sheets con los resultados
ya resumidos; no lee BigQuery en vivo (el porqué está en el README). Plan B si Sheets falla: el conector
«Upload CSV files» con los archivos de `resultados/maquina/`, uno por origen, con los mismos nombres.

La maqueta del estilo, con datos ficticios, está en `docs/maqueta_tablero.html` y `docs/maqueta_tablero.png`.
El tablero real se arma después de aprobar la maqueta.

## 1. Origen de datos

Una hoja de cálculo llamada `ga4-cuadre-embudo · resultados`, con una pestaña por archivo de
`resultados/maquina/`. La pestaña se llama igual que el archivo, sin `.csv`. Los números van como números
(no como texto) y la primera fila es el encabezado tal cual.

| Pestaña | Archivo | Para qué |
|---|---|---|
| `02_diario` | `resultados/maquina/02_diario.csv` | Página 3, serie diaria |
| `03_embudo` | `resultados/maquina/03_embudo.csv` | Página 2 |
| `04_cuadre` | `resultados/maquina/04_cuadre.csv` | Página 1 |
| `04_diferencias` | `evidencia/cuadre_diferencias.csv` | Página 1, compras que no cuadran por tamaño de la diferencia |
| `05_productos` | `resultados/maquina/05_productos.csv` | Página 3, tabla de productos |
| `06_fuentes` | `resultados/maquina/06_fuentes.csv` | Página 3, tabla por fuente y medio |

`00_perfil`, `01_calidad` y `control_totales` no van al tablero: se citan en el README.

En Data Studio: «Crear» > «Fuente de datos» > «Google Sheets», una fuente por pestaña, con
«Usar la primera fila como encabezados» marcado. Credenciales: las del propietario.
**No cambiar el nombre de ningún campo**: `scripts/cotejo_tablero.py` empareja por nombre.

### Tipos de cada campo

| Pestaña | Campo | Tipo en Data Studio | Agregación por defecto |
|---|---|---|---|
| 02_diario | fecha | Fecha (el CSV la trae como aaaa-mm-dd; que Data Studio la reconozca sola: sin comprobar) | No aplica |
| 02_diario | dispositivo | Texto | No aplica |
| 02_diario | usuarios, sesiones | Número | Suma (ojo: no se suman entre dispositivos, ver abajo) |
| 02_diario | compras | Número | Suma |
| 02_diario | ingreso, ingreso_media_movil_7d | Número (moneda USD, 2 decimales) | Suma |
| 03_embudo | corte, valor, paso | Texto | No aplica |
| 03_embudo | paso_orden, sesiones, caida_sesiones | Número | Suma |
| 03_embudo | pct_del_anterior, pct_del_inicio | Número (2 decimales) | Ninguna (se muestra tal cual) |
| 04_cuadre | tipo_fila, categoria, transaction_id | Texto | No aplica |
| 04_cuadre | fecha | Fecha (el CSV la trae como aaaa-mm-dd; que Data Studio la reconozca sola: sin comprobar) | No aplica |
| 04_cuadre | orden, transacciones | Número | Suma |
| 04_cuadre | ingreso_compra, ingreso_items, diferencia | Número (moneda USD, 2 decimales) | Suma |
| 04_diferencias | categoria | Texto | No aplica |
| 04_diferencias | diferencia_usd | Número (0 decimales), usado como dimensión | No aplica |
| 04_diferencias | compras, compra_mayor, compra_menor | Número | Suma |
| 05_productos | item_name | Texto | No aplica |
| 05_productos | item_ids_distintos | Número | Ninguna (se muestra tal cual) |
| 05_productos | sesiones_en_pantalla, sesiones_carrito, sesiones_compra | Número | Suma |
| 05_productos | pct_pantalla_a_carrito, pct_pantalla_a_compra | Número (2 decimales) | Ninguna |
| 06_fuentes | fuente_adquisicion, medio_adquisicion | Texto | No aplica |
| 06_fuentes | usuarios, sesiones, compras | Número | Suma |
| 06_fuentes | ingreso | Número (moneda USD, 2 decimales) | Suma |

Ojo con las sumas entre dispositivos en `02_diario`:
- `compras` e `ingreso` sí se suman.
- `usuarios` y `sesiones` no: un usuario (o una sesión) que usó dos dispositivos el mismo día está en las dos
  filas, y la suma da más que los únicos. En los datos de prueba pasa el 01/11/2020: desktop 2 + mobile 1 = 3,
  pero son 2 usuarios, porque u8 está en las dos filas (`pruebas_sql/esperado/02_diario.csv`). g08 no los muestra.
- `ingreso_media_movil_7d`: sumar los dispositivos da la media móvil del total solo de forma aproximada. Cada
  fila ya viene redondeada a 2 decimales (hasta medio centavo de error por fila), así que la suma puede diferir
  en algún centavo de la media del total. Y solo vale si ese día hay una fila por cada dispositivo: si un
  dispositivo no tuvo eventos ese día, su fila no existe y su parte de la media no entra en la suma.
- Sumar porcentajes no: los porcentajes solo se muestran con su fila completa.

## 2. Rango de fechas fijo

En «Archivo» > «Configuración del informe» > «Período predeterminado»: **Personalizado, del 01/11/2020 al
31/01/2021**. Con tablas por día, Data Studio muestra por defecto los últimos 28 días y para esta muestra
eso sale vacío. Cada gráfico con fecha usa el período del informe. Una captura lo comprueba.

## 3. Tema

| Elemento | Valor |
|---|---|
| Fondo de página y de gráficos | Blanco `#ffffff` |
| Texto | Grafito `#2b2d31` |
| Rejilla, bordes y líneas de tabla | `#d9dbe0`, 1 px |
| Acento (serie principal y título de página) | Ciruela `#5b3a6e` |
| Serie de comparación | Gris `#8a8f98` |
| Rojo `#b3261e` | Solo en filas del cuadre que no cuadran, y siempre con la palabra «no cuadra» al lado |
| Letra de títulos | Work Sans (si no está en el selector de letras, Roboto: sin comprobar) |
| Letra de texto y cifras | Roboto |
| Sombras, esquinas redondeadas, degradados | Ninguno |
| Cifras | Alineadas a la derecha, 2 decimales en dinero y porcentajes, 0 en conteos |

Página de 1280 px de ancho, todo alineado a la izquierda con una rejilla de 12 columnas.
Cada página empieza con su pregunta como título (Work Sans 26, ciruela) y termina con este pie (Roboto 10, gris):

> Fuente: muestra pública y ofuscada de GA4 (Google Merchandise Store), nov-2020 a ene-2021. No describe la tienda real.

## 4. Páginas y gráficos

El nombre de cada gráfico (columna «Gráfico») es el nombre del CSV exportado que espera
`docs/cotejo_mapa.csv`.

### Página 1 · Cuadre. Título: «¿Por qué no cuadran los dos ingresos?»

| Gráfico | Tipo | Origen | Dimensiones | Métricas | Orden | Filtro |
|---|---|---|---|---|---|---|
| g01_cuadre_categorias | Tabla | 04_cuadre | categoria | transacciones, ingreso_compra, ingreso_items, diferencia | orden, ascendente | tipo_fila = resumen |
| g02_diferencia_total | Cuadro de resultados | 04_cuadre | (ninguna) | diferencia | (ninguno) | tipo_fila = total |
| g03_no_cuadran | Tabla | 04_diferencias | categoria, diferencia_usd | compras, compra_mayor, compra_menor | compras, descendente | (ninguno) |

Columnas a la izquierda: g01 en 8 columnas y g02 en 4; g03 abajo, a todo el ancho.
Campo calculado `estado` en 04_cuadre: `CASE WHEN categoria = "cuadra" THEN "cuadra" ELSE "no cuadra" END`,
como segunda columna de g01. `scripts/cotejo_tablero.py` comprueba esa columna contra `categoria`.
g03 no lista compras ni `transaction_id`: cuenta cuántas compras hay por categoría y por tamaño de la diferencia, y
en cuántas la compra dice más (`compra_mayor`) o menos (`compra_menor`) que sus productos. Formato condicional en g01:
si `estado` es «no cuadra», texto rojo `#b3261e` en toda la fila (el color nunca va solo: la palabra está en la
columna `estado`). g03 va sin rojo, porque todas sus filas son de compras que no cuadran.

### Página 2 · Embudo. Título: «¿En qué paso del embudo se cae la compra?»

| Gráfico | Tipo | Origen | Dimensiones | Métricas | Orden | Filtro |
|---|---|---|---|---|---|---|
| g04_embudo_total | Barras horizontales | 03_embudo | paso | sesiones | paso_orden, ascendente | corte = total |
| g05_embudo_dispositivo | Tabla dinámica | 03_embudo | filas: valor; columnas: paso | pct_del_anterior | paso_orden, ascendente | corte = dispositivo |
| g06_embudo_pais | Tabla dinámica | 03_embudo | filas: valor; columnas: paso | sesiones | sesiones del paso 1, descendente | corte = pais |

Barras de g04 en ciruela, sin etiquetas de adorno, con el número a la derecha. g05 y g06 lado a lado (6 y 6 columnas).

### Página 3 · Productos y día a día. Título: «¿Qué productos salen mucho en pantalla y se compran poco?»

| Gráfico | Tipo | Origen | Dimensiones | Métricas | Orden | Filtro |
|---|---|---|---|---|---|---|
| g07_productos | Tabla | 05_productos | item_name | item_ids_distintos, sesiones_en_pantalla, sesiones_carrito, sesiones_compra, pct_pantalla_a_carrito, pct_pantalla_a_compra | sesiones_en_pantalla, descendente | (ninguno) |
| g08_diario | Serie temporal | 02_diario | fecha | ingreso (ciruela), ingreso_media_movil_7d (gris) | fecha, ascendente | (ninguno) |
| g09_fuentes | Tabla | 06_fuentes | fuente_adquisicion, medio_adquisicion | usuarios, sesiones, compras, ingreso | ingreso, descendente | (ninguno) |

g07 muestra 25 filas por página. Cada fila es un producto por su nombre limpio (sin espacios a los lados y con
`&quot;` escrito como `"`), no por `item_id`: en la muestra la lista de la página y la compra del mismo producto llegan
con ids distintos. `item_ids_distintos` dice cuántos ids se juntaron en esa fila. «En pantalla» es que el producto venía en la
lista de la página, no que alguien lo abriera; en el carrito cuenta solo el producto con cantidad (ver el README). Subtítulo de
g07: «Sesiones en que cada producto salió en pantalla, se agregó al carrito y se compró». En g08 la media móvil empieza el 07/11/2020 (antes no hay 7 días).
g09 va debajo de g08, a todo el ancho, con 25 filas por página y el subtítulo «Ingreso y sesiones por fuente y
medio con que llegó el usuario la primera vez». No es la fuente de cada sesión ni de cada compra: en el export de
GA4, `traffic_source` es la fuente de la primera adquisición del usuario (ver el README). Sumar usuarios o sesiones
de varias filas de g09 solo vale si cada usuario trae un único `traffic_source` en la muestra (sin comprobar);
compras e ingreso sí se suman.

## 5. Capturas que se toman (ancho 1280)

| Archivo en `capturas/` | Qué muestra |
|---|---|
| `01_cuadre.png` | Página 1 completa |
| `02_embudo.png` | Página 2 completa |
| `03_productos_diario.png` | Página 3 completa |
| `04_rango_fechas.png` | El selector de período con 01/11/2020 a 31/01/2021 (comprueba que no sale vacío) |

Más el PDF del informe en `evidencia/tablero.pdf` y un CSV exportado por gráfico en
`evidencia/tablero_export/<gráfico>.csv` para `scripts/cotejo_tablero.py`.

## 6. Cómo quedó (22-dic-2026)

Los 9 gráficos están hechos y el cotejo da 3.656 cifras y 0 diferencias. El informe es privado. Esto quedó distinto a la guía:

- **Período.** El rango fijo va solo en g08. Puesto en todo el informe borraba las filas de resumen del cuadre, que no
  traen fecha.
- **Página 2.** g05 y g06 van uno debajo del otro: lado a lado se cortaban columnas.
- **Letra.** Títulos en Roboto, no en Work Sans. Los títulos de cada gráfico son cuadros de texto.
- **g05** muestra `100` y `23,1` sin forzar los dos decimales.
- **g06** muestra los 12 países con más sesiones y corta «United Kingd…»: no encontré cómo ensanchar esa columna.
- **g02** se exportó desde un duplicado temporal en forma de tabla.
- **Bordes** en `#d9dbe0`: sin aplicar.
- **Capturas 01 a 03:** salen del PDF que exporta Data Studio, no de la pantalla.
- **g07 cambió el mismo 22-dic-2026.** La primera versión contaba como visto y agregado todo lo que venía en la lista de la
  página. Corregí `05_productos`, la pestaña de la hoja, los nombres de las columnas, el título y el subtítulo, y cotejé otra vez
  las 3.656 cifras.
- **PDF:** hay que bajarlo desde «Ver». Desde «Editar», g07 salió ordenada por `item_ids_distintos` y no por
  `sesiones_en_pantalla`, aunque en pantalla se veía bien.

Antes de compartir el informe con alguien: la hoja que lo alimenta sí tiene la lista compra por compra en la pestaña
`04_cuadre`. Habría que dejar ahí solo los resúmenes.
