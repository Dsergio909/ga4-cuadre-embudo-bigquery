"""1. Revisión del SQL: costo y seguridad, sin conectarse a nada."""
import re

import pytest

from apoyo_sql import CARPETA_SQL

ARCHIVOS = sorted(CARPETA_SQL.glob("*.sql"))
CHEQUEOS = sorted((CARPETA_SQL / "chequeos").glob("*.sql"))
PROHIBIDAS = ["LIMIT", "CREATE", "INSERT", "UPDATE", "DELETE", "MERGE", "DROP", "ALTER", "TRUNCATE"]


def sin_comentarios_ni_textos(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", " ", sql)
    sql = re.sub(r"/\*.*?\*/", " ", sql, flags=re.S)
    return re.sub(r"'(?:[^'\\]|\\.)*'", "''", sql)


def test_estan_todas_las_consultas():
    nombres = {a.stem for a in ARCHIVOS}
    assert nombres == {"00_perfil", "01_calidad", "02_diario", "03_embudo", "04_cuadre",
                       "05_productos", "06_fuentes", "control_totales"}
    assert {a.stem for a in CHEQUEOS} == {"lista_de_productos", "compras_repetidas", "compras_sin_id"}


@pytest.mark.parametrize("archivo", ARCHIVOS + CHEQUEOS, ids=lambda a: a.name)
def test_una_sola_linea_fuente_con_la_tabla(archivo):
    lineas = [l for l in archivo.read_text(encoding="utf-8").splitlines() if re.search(r"--\s*FUENTE\b", l)]
    assert len(lineas) == 1, "debe haber exactamente una línea -- FUENTE"
    assert "`bigquery-public-data." in lineas[0]


@pytest.mark.parametrize("archivo", ARCHIVOS + CHEQUEOS, ids=lambda a: a.name)
def test_sin_select_asterisco_ni_escritura(archivo):
    codigo = sin_comentarios_ni_textos(archivo.read_text(encoding="utf-8")).upper()
    assert not re.search(r"\bSELECT\s+\*", codigo), "nada de SELECT *: se cobra cada columna"
    for palabra in PROHIBIDAS:
        assert not re.search(rf"\b{palabra}\b", codigo), f"{palabra} no se permite"


@pytest.mark.parametrize("archivo", ARCHIVOS + CHEQUEOS, ids=lambda a: a.name)
def test_solo_tablas_de_bigquery_public_data(archivo):
    texto = archivo.read_text(encoding="utf-8")
    for ref in re.findall(r"`([^`]+)`", texto):
        assert ref.startswith("bigquery-public-data.ga4_obfuscated_sample_ecommerce."), ref


@pytest.mark.parametrize("archivo", ARCHIVOS + CHEQUEOS, ids=lambda a: a.name)
def test_filtro_table_suffix_constante(archivo):
    texto = archivo.read_text(encoding="utf-8")
    if "events_*" not in texto:
        # 00_perfil lee solo los metadatos (__TABLES__): no necesita _TABLE_SUFFIX
        assert "__TABLES__" in texto and "events_*" not in texto
        return
    codigo = sin_comentarios_ni_textos(texto)
    usos = [l for l in texto.splitlines() if "_TABLE_SUFFIX" in l.split("--")[0]]
    assert usos, "falta el filtro _TABLE_SUFFIX"
    for u in usos:
        assert re.search(r"_TABLE_SUFFIX BETWEEN '20201101' AND '20210131'", u), u
    assert codigo.count("_TABLE_SUFFIX") == 1
