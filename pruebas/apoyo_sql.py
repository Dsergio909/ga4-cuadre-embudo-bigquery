"""Corre las consultas de sql/ sobre los eventos FICTICIOS de prueba, con DuckDB.

Cómo: lee el .sql, cambia la tabla de la línea marcada con «-- FUENTE» por la tabla de
prueba, traduce de BigQuery a DuckDB con sqlglot y corre. El SQL del repo no se toca.
"""
from __future__ import annotations

import csv
import datetime as dt
import decimal
import json
import re
from pathlib import Path

import duckdb
import sqlglot

RAIZ = Path(__file__).resolve().parents[1]
CARPETA_SQL = RAIZ / "sql"
CARPETA_PRUEBAS = RAIZ / "pruebas_sql"
EVENTOS_PRUEBA = CARPETA_PRUEBAS / "eventos_prueba.json"
ESPERADO = CARPETA_PRUEBAS / "esperado"

# Tabla de origen en BigQuery -> tabla de prueba en DuckDB
REEMPLAZOS = {
    "`bigquery-public-data.ga4_obfuscated_sample_ecommerce.events_*`": "eventos_prueba",
    "`bigquery-public-data.ga4_obfuscated_sample_ecommerce.__TABLES__`": "tablas_prueba",
}

TIPO_VALOR = "STRUCT(string_value VARCHAR, int_value BIGINT, float_value DOUBLE, double_value DOUBLE)"
COLUMNAS_EVENTOS = {
    "event_date": "VARCHAR",
    "event_timestamp": "BIGINT",
    "event_name": "VARCHAR",
    "user_pseudo_id": "VARCHAR",
    "event_params": f"STRUCT(key VARCHAR, value {TIPO_VALOR})[]",
    "device": "STRUCT(category VARCHAR)",
    "geo": "STRUCT(country VARCHAR)",
    "traffic_source": "STRUCT(medium VARCHAR, source VARCHAR)",
    "ecommerce": "STRUCT(transaction_id VARCHAR, purchase_revenue DOUBLE)",
    "items": "STRUCT(item_id VARCHAR, item_name VARCHAR, quantity BIGINT, item_revenue_in_usd DOUBLE)[]",
    "_TABLE_SUFFIX": "VARCHAR",
}
COLUMNAS_TABLAS = {"table_id": "VARCHAR", "row_count": "BIGINT", "size_bytes": "BIGINT"}


def conexion_prueba(carpeta_tmp: Path, eventos: list[dict] | None = None) -> duckdb.DuckDBPyConnection:
    """DuckDB en memoria con eventos_prueba y tablas_prueba cargadas desde el JSON ficticio.
    Con `eventos`, la tabla de eventos lleva esos (para casos chicos armados dentro de una prueba)."""
    doc = json.loads(EVENTOS_PRUEBA.read_text(encoding="utf-8"))
    if eventos is not None:
        doc["eventos"] = eventos
    con = duckdb.connect()
    for nombre, filas, columnas in (
        ("eventos_prueba", doc["eventos"], COLUMNAS_EVENTOS),
        ("tablas_prueba", doc["tablas"], COLUMNAS_TABLAS),
    ):
        ruta = carpeta_tmp / f"{nombre}.ndjson"
        with ruta.open("w", encoding="utf-8") as f:
            for fila in filas:
                f.write(json.dumps({k: fila.get(k) for k in columnas}, ensure_ascii=False) + "\n")
        spec = "{" + ", ".join(f"'{k}': '{v}'" for k, v in columnas.items()) + "}"
        con.execute(
            f"CREATE TABLE {nombre} AS SELECT * FROM read_json(?, format='newline_delimited', columns={spec})",
            [str(ruta)],
        )
    return con


def linea_fuente(texto: str) -> list[str]:
    return [l for l in texto.splitlines() if re.search(r"--\s*FUENTE\b", l)]


def sql_para_prueba(texto: str) -> str:
    """Cambia SOLO la tabla de la línea -- FUENTE por la tabla de prueba."""
    lineas = texto.splitlines()
    salida = []
    cambios = 0
    for l in lineas:
        if re.search(r"--\s*FUENTE\b", l):
            for origen, destino in REEMPLAZOS.items():
                if origen in l:
                    l = l.replace(origen, destino)
                    cambios += 1
        salida.append(l)
    if cambios != 1:
        raise ValueError(f"Se esperaba 1 reemplazo en la línea -- FUENTE y hubo {cambios}")
    return "\n".join(salida)


def traducir(texto_bigquery: str) -> str:
    return sqlglot.transpile(texto_bigquery, read="bigquery", write="duckdb")[0]


def correr(con: duckdb.DuckDBPyConnection, archivo_sql: Path) -> tuple[list[str], list[tuple]]:
    sql = traducir(sql_para_prueba(archivo_sql.read_text(encoding="utf-8")))
    cur = con.execute(sql)
    columnas = [d[0] for d in cur.description]
    return columnas, cur.fetchall()


def canonico(valor) -> str:
    """Forma única de un valor para comparar: vacío, número con 6 decimales o texto."""
    if valor is None:
        return ""
    if isinstance(valor, (dt.date, dt.datetime)):
        return valor.isoformat()
    if isinstance(valor, bool):
        return "true" if valor else "false"
    if isinstance(valor, (int, float, decimal.Decimal)):
        return f"{float(valor):.6f}"
    texto = str(valor)
    if texto == "":
        return ""
    try:
        return f"{float(texto):.6f}"
    except ValueError:
        return texto


def leer_esperado(nombre: str) -> tuple[list[str], list[tuple]]:
    """Lee pruebas_sql/esperado/<nombre>.csv. La columna 'por_que' explica el número y no se compara."""
    with (ESPERADO / f"{nombre}.csv").open(encoding="utf-8", newline="") as f:
        filas = list(csv.reader(f))
    encabezado = filas[0]
    quitar = encabezado.index("por_que") if "por_que" in encabezado else None
    def sin_por_que(fila):
        return [v for i, v in enumerate(fila) if i != quitar]
    return sin_por_que(encabezado), [tuple(sin_por_que(f)) for f in filas[1:] if f]


def filas_canonicas(filas) -> list[tuple]:
    return sorted(tuple(canonico(v) for v in fila) for fila in filas)
