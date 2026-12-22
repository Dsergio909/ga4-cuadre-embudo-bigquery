# Licencia de la muestra GA4 (ga4_obfuscated_sample_ecommerce)

Fecha de la consulta: 14-dic-2026.

URL revisada (la ficha oficial de ayuda de Google):
https://developers.google.com/analytics/bigquery/web-ecommerce-demo-dataset

## Resultado: NO encontré texto de licencia ni de términos de uso de los datos

- La página dice que el conjunto `ga4_obfuscated_sample_ecommerce` está "disponible a través del programa de conjuntos de datos públicos de BigQuery" y trae tres meses de datos ofuscados (1-nov-2020 a 31-ene-2021) de la Google Merchandise Store.
- Sobre el uso, solo dice que el modo sandbox gratis de BigQuery alcanza para explorarlo y que el nivel gratuito "debería ser suficiente". No habla de si se pueden publicar resúmenes ni de atribución.
- Advertencia de la propia página (frase clave): "internal consistency of the dataset might be somewhat limited".
- La página tampoco da una licencia para los datos. Revisé además:
  - https://cloud.google.com/bigquery/public-data (redirige a docs.cloud.google.com/bigquery/public-data) y https://cloud.google.com/datasets: sin palabras "license", "terms" ni "Creative Commons" en el texto que leí.
  - Búsqueda en Marketplace de la consola ("ga4_obfuscated_sample_ecommerce" y "Google Analytics Sample"): no hay ficha propia de este conjunto de datos entre los resultados que vi, así que no hay pestaña de licencia que copiar.

## Qué queda sin comprobar

- Si los términos del programa de conjuntos de datos públicos de Google Cloud o los términos del servicio de Google Analytics permiten volver a publicar resúmenes de estos datos. **Decisión del dueño del repo (22-dic-2026):** se publican solo totales y resúmenes, con el crédito a Google, y no la lista compra por compra (`scripts/recortar_detalle.py`).

## Nota de procedencia

Este texto lo redactó el ayudante que corrió la consola el 14-dic-2026 y se copió aquí sin datos de cuenta. Los términos no se leyeron de una ficha de Marketplace (no existe ficha propia para este conjunto, según el mismo ayudante).
