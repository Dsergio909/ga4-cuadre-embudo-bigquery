# Cómo leer `bytes_consola.csv`

- La consola de BigQuery muestra los bytes como texto redondeado («2.02 GB», «94.37 MB»), no como número exacto.
  Las columnas `*_texto_consola` son ese texto tal cual. Las columnas `*_entero_aprox` son una conversión aproximada
  a un entero, no una medida exacta: el error puede ser de hasta medio centésimo de la unidad (en «1 GB» sería
  de unos 5 MB hacia cada lado).
- Base usada: 1024 (1 KB = 1024 B, 1 MB = 1024^2 B, 1 GB = 1024^3 B). Razón: la documentación de precios de BigQuery
  define sus unidades en potencias de 2. Esa definición no se volvió a abrir al escribir esta nota (sin comprobar);
  con base 1000 los enteros saldrían unos 7 % más bajos en GB.
- Un dato que sí se puede cruzar: `00_perfil` dio `bytes_en_rango` = 3.583.657.854 (con puntos de miles) para todo el rango; en base 1024
  son 3.34 GB, y ninguna consulta de la tabla pasó de 2.02 GB estimados.
- `bytes_facturados` de `control_totales` es 95 MB frente a 94.37 MB procesados: la consola ya lo muestra redondeado hacia arriba.
- `job_id` va sin el ID del proyecto de Google (la consola lo antepone): aquí solo la parte `job_...`.
- Las 8 pruebas de `pruebas_sql/bigquery/` y las 8 consultas están en la tabla, más el chequeo de fuente por usuario.
- Las filas `*_2a_corrida` son la segunda corrida del mismo día (14-dic-2026), después de cambiar `05_productos.sql` y los eventos de
  prueba: 7 pruebas (todas menos `prueba_00_perfil.sql`), la consulta `05_productos.sql` y el chequeo de fuente por usuario.
  Las filas de la primera corrida se dejan tal cual. La fila `chequeo` es el chequeo de moneda. En las pruebas 03 y 04 no se leyó
  el texto de bytes estimados del validador (solo que procesaron 0 B), por eso esas dos celdas dicen «no leido» y no llevan entero.
- `hora_local_consola` es la hora que mostraba la consola el 14-dic-2026; no se anotó su zona horaria.
