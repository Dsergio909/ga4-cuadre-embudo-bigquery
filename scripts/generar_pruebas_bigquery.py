"""Genera pruebas_sql/bigquery/*.sql: las mismas pruebas de la lógica, listas para BigQuery.

Cada archivo generado:
  1. escribe los eventos FICTICIOS de pruebas_sql/eventos_prueba.json como datos literales
     (WITH eventos_prueba AS (SELECT ... UNION ALL ...)), así no lee ninguna tabla;
  2. corre la consulta de sql/ tal cual, con la línea -- FUENTE apuntando a esos datos;
  3. la compara con pruebas_sql/esperado/<consulta>.csv y devuelve una fila:
     filas_obtenidas, filas_esperadas y coincide (TRUE o FALSE).

Se corren en la consola de BigQuery en la FASE B. En la FASE A, pruebas/test_pruebas_bigquery.py
las traduce a DuckDB y comprueba que den coincide = TRUE, y que estén al día con este script.

Uso: python scripts/generar_pruebas_bigquery.py
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
CARPETA_SQL = RAIZ / "sql"
CARPETA_PRUEBAS = RAIZ / "pruebas_sql"
SALIDA = CARPETA_PRUEBAS / "bigquery"

ORIGEN_EVENTOS = "`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`"
ORIGEN_TABLAS = "`bigquery-public-data.ga4_obfuscated_sample_ecommerce.__TABLES__`"

T_VALOR = "STRUCT<string_value STRING, int_value INT64, float_value FLOAT64, double_value FLOAT64>"
T_PARAM = f"STRUCT<key STRING, value {T_VALOR}>"
T_ITEM = "STRUCT<item_id STRING, item_name STRING, quantity INT64, item_revenue_in_usd FLOAT64>"
T_DEVICE = "STRUCT<category STRING>"
T_GEO = "STRUCT<country STRING>"
T_TRAFICO = "STRUCT<medium STRING, source STRING>"
T_ECOM = "STRUCT<transaction_id STRING, purchase_revenue FLOAT64>"

FECHA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def texto(v) -> str:
    if v is None:
        return "NULL"
    return "'" + str(v).replace("\\", "\\\\").replace("'", "\\'") + "'"


def numero(v) -> str:
    return "NULL" if v is None else repr(v)


def literal_evento(e: dict) -> str:
    params = ", ".join(
        f"{T_PARAM}({texto(p['key'])}, {T_VALOR}({texto(p['value']['string_value'])}, "
        f"{numero(p['value']['int_value'])}, {numero(p['value']['float_value'])}, "
        f"{numero(p['value']['double_value'])}))"
        for p in e["event_params"]
    )
    items = ", ".join(
        f"{T_ITEM}({texto(i['item_id'])}, {texto(i['item_name'])}, {numero(i['quantity'])}, "
        f"{numero(i['item_revenue_in_usd'])})"
        for i in e["items"]
    )
    return (
        f"SELECT {texto(e['event_date'])} AS event_date, {e['event_timestamp']} AS event_timestamp, "
        f"{texto(e['event_name'])} AS event_name, {texto(e['user_pseudo_id'])} AS user_pseudo_id, "
        f"ARRAY<{T_PARAM}>[{params}] AS event_params, "
        f"{T_DEVICE}({texto(e['device']['category'])}) AS device, "
        f"{T_GEO}({texto(e['geo']['country'])}) AS geo, "
        f"{T_TRAFICO}({texto(e['traffic_source']['medium'])}, {texto(e['traffic_source']['source'])}) AS traffic_source, "
        f"{T_ECOM}({texto(e['ecommerce']['transaction_id'])}, {numero(e['ecommerce']['purchase_revenue'])}) AS ecommerce, "
        f"ARRAY<{T_ITEM}>[{items}] AS items, "
        f"{texto(e['_TABLE_SUFFIX'])} AS _TABLE_SUFFIX"
    )


def literal_tabla(t: dict) -> str:
    return (
        f"SELECT {texto(t['table_id'])} AS table_id, {t['row_count']} AS row_count, "
        f"{t['size_bytes']} AS size_bytes"
    )


def canonico(v: str) -> str:
    """Igual que pruebas/apoyo_sql.canonico para valores leídos del CSV esperado."""
    if v == "":
        return ""
    try:
        return f"{float(v):.6f}"
    except ValueError:
        return v


def leer_esperado(nombre: str) -> tuple[list[str], list[list[str]]]:
    with (CARPETA_PRUEBAS / "esperado" / f"{nombre}.csv").open(encoding="utf-8", newline="") as f:
        filas = [f for f in csv.reader(f) if f]
    enc = filas[0]
    quitar = enc.index("por_que") if "por_que" in enc else None
    columnas = [c for i, c in enumerate(enc) if i != quitar]
    datos = [[v for i, v in enumerate(f) if i != quitar] for f in filas[1:]]
    return columnas, datos


def tipo_columna(valores: list[str]) -> str:
    llenos = [v for v in valores if v != ""]
    if llenos and all(FECHA.match(v) for v in llenos):
        return "fecha"
    try:
        for v in llenos:
            float(v)
        return "numero" if llenos else "texto"
    except ValueError:
        return "texto"


def a_texto(columna: str, tipo: str) -> str:
    if tipo == "numero":
        return f"COALESCE(FORMAT('%.6f', CAST({columna} AS FLOAT64)), '')"
    return f"COALESCE(CAST({columna} AS STRING), '')"


def generar(archivo_sql: Path, doc: dict) -> str:
    nombre = archivo_sql.stem
    original = archivo_sql.read_text(encoding="utf-8").strip().rstrip(";")
    if ORIGEN_TABLAS in original:
        origen, cte, filas = ORIGEN_TABLAS, "tablas_prueba", [literal_tabla(t) for t in doc["tablas"]]
    else:
        origen, cte, filas = ORIGEN_EVENTOS, "eventos_prueba", [literal_evento(e) for e in doc["eventos"]]
    lineas = []
    for l in original.splitlines():
        if re.search(r"--\s*FUENTE\b", l):
            l = l.replace(origen, cte)
        lineas.append(l)
    consulta = "\n".join("  " + l if l else "" for l in lineas)

    columnas, datos = leer_esperado(nombre)
    tipos = [tipo_columna([f[i] for f in datos]) for i in range(len(columnas))]
    fila_obtenida = ", '|', ".join(a_texto(c, t) for c, t in zip(columnas, tipos))
    esperadas = "\n  UNION ALL ".join(
        "SELECT " + texto("|".join(canonico(v) for v in f)) + " AS fila" for f in datos
    )
    datos_literales = "\n  UNION ALL ".join(filas)

    return f"""-- PRUEBA PARA BIGQUERY de sql/{archivo_sql.name}. Generada por scripts/generar_pruebas_bigquery.py: no editar a mano.
-- Usa los datos FICTICIOS de pruebas_sql/eventos_prueba.json escritos como literales: no lee ninguna tabla.
-- Resultado esperado: una fila con coincide = true.
WITH {cte} AS (
  {datos_literales}
),

obtenido AS (
{consulta}
),

obtenido_texto AS (
  SELECT CONCAT({fila_obtenida}) AS fila
  FROM obtenido
),

esperado AS (
  {esperadas}
)

SELECT
  (SELECT COUNT(*) FROM obtenido_texto) AS filas_obtenidas,
  (SELECT COUNT(*) FROM esperado) AS filas_esperadas,
  COALESCE((SELECT STRING_AGG(fila, '\\n' ORDER BY fila) FROM obtenido_texto), '')
    = COALESCE((SELECT STRING_AGG(fila, '\\n' ORDER BY fila) FROM esperado), '') AS coincide
"""


def todo() -> dict[str, str]:
    doc = json.loads((CARPETA_PRUEBAS / "eventos_prueba.json").read_text(encoding="utf-8"))
    return {f"prueba_{a.stem}.sql": generar(a, doc) for a in sorted(CARPETA_SQL.glob("*.sql"))}


def main() -> int:
    SALIDA.mkdir(parents=True, exist_ok=True)
    for nombre, contenido in todo().items():
        (SALIDA / nombre).write_text(contenido, encoding="utf-8", newline="\n")
        print("escrito", SALIDA.relative_to(RAIZ) / nombre)
    return 0


if __name__ == "__main__":
    sys.exit(main())
