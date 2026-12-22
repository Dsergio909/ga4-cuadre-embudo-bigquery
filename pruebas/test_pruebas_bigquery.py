"""7. Las pruebas para BigQuery (pruebas_sql/bigquery/) están al día y dan coincide = TRUE.

En la FASE A se traducen a DuckDB para comprobar que los datos literales y la comparación
están bien escritos. En BigQuery se corren en la FASE B (su costo en bytes: sin comprobar).
"""
from pathlib import Path

import duckdb
import pytest
import sqlglot

import apoyo_sql
import generar_pruebas_bigquery as gen

CARPETA = Path(gen.SALIDA)
GENERADAS = gen.todo()


def test_archivos_al_dia_con_el_generador():
    en_disco = {p.name: p.read_text(encoding="utf-8") for p in CARPETA.glob("*.sql")}
    assert set(en_disco) == set(GENERADAS), "corre: python scripts/generar_pruebas_bigquery.py"
    for nombre, contenido in GENERADAS.items():
        assert en_disco[nombre].replace("\r\n", "\n") == contenido, f"{nombre} está viejo: vuelve a generar"


def test_no_leen_ninguna_tabla():
    for nombre, contenido in GENERADAS.items():
        assert "`" not in contenido, f"{nombre} referencia una tabla"


@pytest.mark.parametrize("nombre", sorted(GENERADAS))
def test_coinciden_al_traducirlas_a_duckdb(nombre):
    sql = sqlglot.transpile(GENERADAS[nombre], read="bigquery", write="duckdb")[0]
    filas_obtenidas, filas_esperadas, coincide = duckdb.sql(sql).fetchall()[0]
    assert filas_obtenidas == filas_esperadas
    assert coincide is True


def test_la_comparacion_detecta_un_error():
    """Si cambio un valor esperado, la prueba para BigQuery tiene que dar FALSE."""
    original = GENERADAS["prueba_control_totales.sql"]
    # El primer valor esperado de control_totales es el número de eventos: se le suma 1
    eventos = apoyo_sql.leer_esperado("control_totales")[1][0][0]
    alterada = original.replace(f"'{float(eventos):.6f}|", f"'{float(eventos) + 1:.6f}|", 1)
    assert alterada != original
    sql = sqlglot.transpile(alterada, read="bigquery", write="duckdb")[0]
    assert duckdb.sql(sql).fetchall()[0][2] is False
