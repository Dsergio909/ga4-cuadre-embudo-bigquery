"""cotejo_tablero.py con un export FALSO del tablero (el real llega en FASE B)."""
import pytest

import cotejo_tablero


def test_lee_numeros_en_varios_formatos():
    assert cotejo_tablero.numero_tablero("1,234.50") == 1234.5
    assert cotejo_tablero.numero_tablero("1.234,50") == 1234.5
    assert cotejo_tablero.numero_tablero("66,67 %") == 66.67
    assert cotejo_tablero.numero_tablero("US$22.00") == 22.0
    assert cotejo_tablero.numero_tablero("desktop") is None


@pytest.mark.parametrize("texto, sin_regional, es, en", [
    ("1.234", None, 1234.0, 1.234),       # ambiguo: miles en español, decimal en inglés
    ("1,234", None, 1.234, 1234.0),       # ambiguo, al revés
    ("1.234,5", 1234.5, 1234.5, None),    # solo puede ser español
    ("1,234.5", 1234.5, None, 1234.5),    # solo puede ser inglés
    ("12.3%", 12.3, None, 12.3),
    ("0.5", 0.5, None, 0.5),
    ("0,500", 0.5, 0.5, None),            # un grupo de miles no empieza por 0
    ("1234", 1234.0, 1234.0, 1234.0),
])
def test_un_numero_ambiguo_no_se_adivina(texto, sin_regional, es, en):
    assert cotejo_tablero.numero_tablero(texto) == sin_regional
    assert cotejo_tablero.numero_tablero(texto, "es") == es
    assert cotejo_tablero.numero_tablero(texto, "en") == en


def test_cifra_ambigua_se_marca_y_con_regional_se_resuelve(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "05.csv").write_text("item_id,sesiones_en_pantalla\nA,1234\nB,1.234\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng,r/05.csv,\n", encoding="utf-8")
    (tmp_path / "e").mkdir()
    # Tablero en español: «1.234» es 1234 (coincide con A) y «1,234» es 1,234 (coincide con B).
    (tmp_path / "e" / "g.csv").write_text('item_id,sesiones_en_pantalla\nA,1.234\nB,"1,234"\n', encoding="utf-8")
    sin_regional = {f["llave"]: f["coincide"] for f in cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")}
    assert sin_regional == {"A": "ambiguo", "B": "ambiguo"}
    en_espanol = {f["llave"]: f["coincide"] for f in cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e", "es")}
    assert en_espanol == {"A": "si", "B": "si"}
    en_ingles = {f["llave"]: f["coincide"] for f in cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e", "en")}
    assert en_ingles == {"A": "no", "B": "no"}


def test_coteja_y_marca_lo_que_no_coincide(tmp_path):
    (tmp_path / "resultados" / "maquina").mkdir(parents=True)
    (tmp_path / "resultados" / "maquina" / "02_diario.csv").write_text(
        "fecha,dispositivo,compras,ingreso\n2020-11-01,desktop,1,30.0\n2020-11-02,mobile,1,20.0\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng_diario,resultados/maquina/02_diario.csv,\n", encoding="utf-8")
    export = tmp_path / "export"
    export.mkdir()
    (export / "g_diario.csv").write_text(
        "fecha,dispositivo,ingreso\n01/11/2020,desktop,\"30,00\"\n2020-11-02,mobile,21.00\n", encoding="utf-8")
    filas = cotejo_tablero.cotejar(tmp_path, mapa, export)
    estado = {(f["llave"], f["columna"]): f["coincide"] for f in filas}
    assert estado[("2020-11-01 | desktop", "ingreso")] == "si"
    assert estado[("2020-11-02 | mobile", "ingreso")] == "no"


def test_suma_cuando_el_grafico_agrupa_mas(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "02.csv").write_text(
        "fecha,dispositivo,ingreso\n2020-11-01,desktop,30.0\n2020-11-01,mobile,20.0\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng,r/02.csv,\n", encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "g.csv").write_text("fecha,ingreso\n20201101,50\n", encoding="utf-8")
    filas = cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")
    assert [f["coincide"] for f in filas] == ["si"]


def test_no_deja_pasar_filas_que_faltan_ni_columnas_renombradas(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "05.csv").write_text(
        "item_id,sesiones_en_pantalla\nA,5\nB,3\nC,1\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng1,r/05.csv,\ng2,r/05.csv,\n", encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "g1.csv").write_text("item_id,sesiones_en_pantalla\nA,5\n", encoding="utf-8")
    (tmp_path / "e" / "g2.csv").write_text("item_id,Vistas\nA,999\nB,3\nC,1\n", encoding="utf-8")
    filas = cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")
    estados = {(f["grafico"], f["llave"], f["columna"], f["coincide"]) for f in filas}
    assert ("g1", "A", "sesiones_en_pantalla", "si") in estados
    assert ("g1", "B", "", "falta_en_tablero") in estados
    assert ("g1", "C", "", "falta_en_tablero") in estados
    assert ("g2", "", "Vistas", "columna_desconocida") in estados
    assert ("g2", "", "", "sin_cifras") in estados


@pytest.mark.parametrize("texto, valor", [
    ("-$5.00", -5.0), ("$-5.00", -5.0), ("-US$5.00", -5.0), ("-USD 5.00", -5.0),
    ("-12.34 US$", -12.34), ("12.34 USD", 12.34), ("-US$1,234.50", -1234.5),
])
def test_lee_negativos_con_la_moneda_antes_o_despues(texto, valor):
    """La diferencia del cuadre puede ser negativa: el signo puede ir antes o después de la moneda."""
    assert cotejo_tablero.numero_tablero(texto, "en") == valor


def test_celda_vacia_en_los_dos_lados_coincide(tmp_path):
    """La media móvil no existe los primeros 6 días: vacía en el repo y vacía (o «-») en el tablero es «si»."""
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "02.csv").write_text(
        "fecha,ingreso_media_movil_7d\n2020-11-01,\n2020-11-02,\n2020-11-07,5.0\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng,r/02.csv,\n", encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "g.csv").write_text(
        "fecha,ingreso_media_movil_7d\n2020-11-01,\n2020-11-02,-\n2020-11-07,\n", encoding="utf-8")
    estado = {f["llave"]: f["coincide"] for f in cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")}
    assert estado == {"2020-11-01": "si", "2020-11-02": "si", "2020-11-07": "no"}


def test_ids_numericos_son_llave_y_no_se_suman_ni_se_leen_como_fecha(tmp_path):
    """transaction_id numéricos: si se tomaran como cifra se sumarían entre sí, y uno de 8 dígitos
    se leería como fecha (12345678 -> 1234-56-78). La columna «llaves» del mapa los deja como llave."""
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "04.csv").write_text(
        "tipo_fila,fecha,transaction_id,diferencia\n"
        "detalle,2020-11-01,123456,1.0\ndetalle,2020-11-01,654321,2.0\ndetalle,2020-11-02,12345678,3.0\n",
        encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro,llaves\ng,r/04.csv,tipo_fila=detalle,transaction_id\n",
                    encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "g.csv").write_text(
        "fecha,transaction_id,diferencia\n2020-11-01,123456,1.00\n2020-11-01,654321,2.00\n02/11/2020,12345678,3.00\n",
        encoding="utf-8")
    filas = cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")
    assert {(f["llave"], f["coincide"]) for f in filas} == {
        ("2020-11-01 | 123456", "si"), ("2020-11-01 | 654321", "si"), ("2020-11-02 | 12345678", "si")}


def test_columna_estado_del_tablero_se_comprueba(tmp_path):
    """tablero.md pide el campo calculado «estado» en g01 y g03: no es columna_desconocida, se coteja."""
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "04.csv").write_text(
        "tipo_fila,categoria,transacciones\nresumen,cuadra,3\nresumen,difiere,2\nresumen,sin_id,1\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro\ng,r/04.csv,tipo_fila=resumen\n", encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "g.csv").write_text(
        "categoria,estado,transacciones\ncuadra,cuadra,3\ndifiere,no cuadra,2\nsin_id,cuadra,1\n", encoding="utf-8")
    estados = {(f["llave"], f["columna"]): f["coincide"]
               for f in cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e")}
    assert estados == {
        ("cuadra", "estado"): "si", ("cuadra", "transacciones"): "si",
        ("difiere", "estado"): "si", ("difiere", "transacciones"): "si",
        ("sin_id", "estado"): "no", ("sin_id", "transacciones"): "si",
    }


def test_lee_la_fecha_corta_que_exporta_data_studio():
    assert cotejo_tablero.fecha_tablero("1 nov 2020") == "2020-11-01"
    assert cotejo_tablero.fecha_tablero("31 ene 2021") == "2021-01-31"
    assert cotejo_tablero.fecha_tablero("1 xyz 2020") == "1 xyz 2020"


def test_una_llave_con_decimales_se_compara_como_numero_y_un_id_como_texto(tmp_path):
    (tmp_path / "r").mkdir()
    (tmp_path / "r" / "d.csv").write_text("diferencia_usd,compras\n1.0,754\n2.5,73\n", encoding="utf-8")
    (tmp_path / "r" / "i.csv").write_text("id,compras\n10,1\n010,2\n", encoding="utf-8")
    mapa = tmp_path / "mapa.csv"
    mapa.write_text("grafico,archivo_resultado,filtro,llaves\nd,r/d.csv,,diferencia_usd\ni,r/i.csv,,id\n",
                    encoding="utf-8")
    (tmp_path / "e").mkdir()
    (tmp_path / "e" / "d.csv").write_text("diferencia_usd,compras\n1,754\n2.5,74\n", encoding="utf-8")
    (tmp_path / "e" / "i.csv").write_text("id,compras\n10,1\n010,2\n", encoding="utf-8")
    filas = cotejo_tablero.cotejar(tmp_path, mapa, tmp_path / "e", "en")
    estado = {(f["grafico"], f["llave"]): f["coincide"] for f in filas}
    assert estado == {("d", "1.0"): "si", ("d", "2.5"): "no", ("i", "10"): "si", ("i", "010"): "si"}
