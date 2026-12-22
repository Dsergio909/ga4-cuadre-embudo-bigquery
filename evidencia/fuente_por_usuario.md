# Chequeo: usuarios con más de una fuente de tráfico

- Pregunta (`docs/FASE_B.md`, paso 5): ¿un mismo `user_pseudo_id` trae más de un `traffic_source` en la muestra?
- Resultado: 42260 usuarios con más de una fuente, de 270154 usuarios (15,6 %; 42260 / 270154 = 0,1564).
- Cuándo: 14-dic-2026. Primera corrida a las 17:10, job `job_q69yUEBolZBYI5TE3K9ZAgB-KS_9`; segunda corrida a las 17:41,
  job `job_CnA5h9xaSKhTGg_g9PpLREsEhrqe`. En las dos, 169.59 MB estimados y procesados y 170 MB facturados (texto de la
  consola; ver `bytes_consola.csv`). Horas locales de la consola, sin zona horaria.
- Cómo: se pegó en la consola de BigQuery el bloque SQL del paso 5 de `docs/FASE_B.md` (versión con COALESCE/NULLIF).
  La primera vez el resultado se copió a mano de la pantalla. La segunda se bajó con el botón de exportar, y
  `evidencia/fuente_por_usuario.csv` es ese archivo exportado (reemplazó la copia a mano).
- Las dos corridas dan los mismos números: 42260 y 270154.
- Qué significa: la suposición del repo («un solo `traffic_source` por usuario, el de la primera visita») no se cumple en
  este conjunto. Los usuarios y sesiones de `06_fuentes` se repiten entre filas y el README debe decirlo.
- Sin comprobar: que el SQL pegado fuera idéntico al del documento en la primera corrida. En la segunda, la bitácora
  guarda la huella sha256 del texto pegado (`1790b455944c25fbcddd39550d76ff5a6a3367b15d92b9ab62a7d33aa2e7163f`), que
  no se comparó con un archivo del repo (el bloque vive en `docs/FASE_B.md`, no en un `.sql`).
