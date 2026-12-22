"""6. verificar_cifras.py: ninguna cifra del README a mano."""
from pathlib import Path

import verificar_cifras

RAIZ = Path(__file__).resolve().parents[1]


def armar(tmp_path, bloque, cifras_filas=""):
    (tmp_path / "resultados" / "maquina").mkdir(parents=True)
    (tmp_path / "resultados" / "maquina" / "04_cuadre.csv").write_text(
        "tipo_fila,categoria,transacciones,diferencia,tasa,fecha\n"
        "resumen,difiere,1234,5.25,0.125,2020-11-01\ntotal,total,4000,22.0,,\n",
        encoding="utf-8")
    readme = tmp_path / "README.md"
    readme.write_text(f"# Prueba\nPython 3.12\n<!-- cifras -->\n{bloque}\n<!-- /cifras -->\n", encoding="utf-8")
    cifras = tmp_path / "cifras.csv"
    cifras.write_text("id,texto_readme,archivo,filtro,columna,valor,decimales\n" + cifras_filas, encoding="utf-8")
    return readme, cifras


FILA_OK = "difieren,1.234,resultados/maquina/04_cuadre.csv,tipo_fila=resumen;categoria=difiere,transacciones,1234,0\n"


def test_cifra_sembrada_que_no_esta_en_cifras_csv_falla(tmp_path):
    readme, cifras = armar(tmp_path, "Difieren 1.234 compras y sobran 99 dólares.", FILA_OK)
    problemas = verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt")
    assert any("«99»" in p for p in problemas)
    assert not any("«1.234»" in p for p in problemas)


def test_cifra_que_no_coincide_con_resultados_falla(tmp_path):
    # El dato es 5.25: escribir 5,4 en el README está mal
    fila = "dif,\"5,4\",resultados/maquina/04_cuadre.csv,tipo_fila=resumen;categoria=difiere,diferencia,5.4,1\n"
    readme, cifras = armar(tmp_path, "La diferencia es 5,4.", fila)
    problemas = verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt")
    assert any("dif" in p for p in problemas)


def test_redondea_la_mitad_hacia_arriba(tmp_path):
    """5.25 con 1 decimal es 5,3 (no 5,2 como haría round() de Python). Igual 0.125 -> 0,13."""
    filas = ("dif,\"5,3\",resultados/maquina/04_cuadre.csv,tipo_fila=resumen;categoria=difiere,diferencia,5.25,1\n"
             "tasa,\"0,13\",resultados/maquina/04_cuadre.csv,tipo_fila=resumen;categoria=difiere,tasa,0.125,2\n")
    readme, cifras = armar(tmp_path, "La diferencia es 5,3 y la tasa 0,13.", filas)
    assert verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt") == []


def test_una_fecha_es_una_sola_cifra(tmp_path):
    fila = "dia,01/11/2020,resultados/maquina/04_cuadre.csv,tipo_fila=resumen;categoria=difiere,fecha,2020-11-01,0\n"
    readme, cifras = armar(tmp_path, "El peor día fue el 01/11/2020.", fila)
    assert verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt") == []
    readme.write_text(readme.read_text(encoding="utf-8").replace("01/11/2020", "02/11/2020"), encoding="utf-8")
    assert verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt")


def test_cifras_correctas_pasan(tmp_path):
    readme, cifras = armar(tmp_path, "Difieren 1.234 compras.", FILA_OK)
    assert verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt") == []


def test_linea_pruebas_tiene_que_ser_la_del_ultimo_pytest(tmp_path):
    readme, cifras = armar(tmp_path, "", "")
    readme.write_text(readme.read_text(encoding="utf-8") + "\nPRUEBAS: 9 aprobadas · 0 omitidas (esperan FASE B) · 0 fallidas\n",
                      encoding="utf-8")
    txt = tmp_path / "pytest_ultimo.txt"
    txt.write_text("...\nPRUEBAS: 8 aprobadas · 0 omitidas (esperan FASE B) · 0 fallidas\n", encoding="utf-8")
    assert verificar_cifras.revisar(tmp_path, readme, cifras, txt)


def test_readme_del_repo_al_dia():
    problemas = verificar_cifras.revisar(RAIZ, RAIZ / "README.md", RAIZ / "cifras.csv",
                                         RAIZ / "resultados_pruebas" / "pytest_ultimo.txt")
    assert problemas == []


def test_pytest_ultimo_no_guarda_el_tiempo():
    """Si guardara «in 2.03s», correr las pruebas dos veces ensuciaría el árbol de git."""
    import correr_pruebas
    assert correr_pruebas.limpiar("79 passed, 8 skipped in 2.03s") == "79 passed, 8 skipped"
    assert correr_pruebas.limpiar("5 passed in 62.10s (0:01:02)") == "5 passed"


def armar_negativo(tmp_path, texto_readme, texto_cifras, dato):
    (tmp_path / "resultados" / "maquina").mkdir(parents=True)
    (tmp_path / "resultados" / "maquina" / "04_cuadre.csv").write_text(
        f"tipo_fila,diferencia\ntotal,{dato}\n", encoding="utf-8")
    readme = tmp_path / "README.md"
    readme.write_text(f"<!-- cifras -->\nLa diferencia total es {texto_readme}.\n<!-- /cifras -->\n", encoding="utf-8")
    cifras = tmp_path / "cifras.csv"
    cifras.write_text("id,texto_readme,archivo,filtro,columna,valor,decimales\n"
                      f"dif,\"{texto_cifras}\",resultados/maquina/04_cuadre.csv,tipo_fila=total,diferencia,{dato},2\n",
                      encoding="utf-8")
    return readme, cifras


def test_cifra_negativa_correcta_pasa(tmp_path):
    readme, cifras = armar_negativo(tmp_path, "-12,50", "-12,50", "-12.5")
    assert verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt") == []


def test_signo_equivocado_no_pasa_en_silencio(tmp_path):
    """El dato es +12,50 y cifras.csv lo dice bien, pero el README escribe -12,50: tiene que fallar."""
    readme, cifras = armar_negativo(tmp_path, "-12,50", "12,50", "12.5")
    problemas = verificar_cifras.revisar(tmp_path, readme, cifras, tmp_path / "no_existe.txt")
    assert any("«-12,50»" in p for p in problemas)


def test_guion_entre_palabras_o_rangos_no_es_signo():
    assert verificar_cifras.NUMERO.findall("nov-2020, pasos 1-5, saldo -3,5 y (-7)") == ["2020", "1", "5", "-3,5", "-7"]
