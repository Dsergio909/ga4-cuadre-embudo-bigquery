import sys
from pathlib import Path

import pytest

AQUI = Path(__file__).resolve().parent
RAIZ = AQUI.parent
sys.path.insert(0, str(AQUI))
sys.path.insert(0, str(RAIZ / "scripts"))

import apoyo_sql  # noqa: E402


@pytest.fixture(scope="session")
def con(tmp_path_factory):
    """DuckDB con los eventos FICTICIOS de prueba."""
    return apoyo_sql.conexion_prueba(tmp_path_factory.mktemp("duckdb"))


@pytest.fixture(scope="session")
def resultados_prueba(con):
    """Cada consulta de sql/ corrida sobre los datos de prueba: {nombre: (columnas, filas)}."""
    salida = {}
    for archivo in sorted(apoyo_sql.CARPETA_SQL.glob("*.sql")):
        salida[archivo.stem] = apoyo_sql.correr(con, archivo)
    return salida
