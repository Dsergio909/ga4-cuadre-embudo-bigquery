"""2. Lógica del SQL con los datos FICTICIOS de prueba, en DuckDB (traducido con sqlglot)."""
import pytest

import apoyo_sql

# Consultas que sqlglot no logre traducir: se prueban solo en BigQuery (FASE B). Hoy: ninguna.
SOLO_FASE_B: dict[str, str] = {}

ARCHIVOS = sorted(apoyo_sql.CARPETA_SQL.glob("*.sql"))


def test_los_datos_de_prueba_dicen_que_son_ficticios():
    texto = apoyo_sql.EVENTOS_PRUEBA.read_text(encoding="utf-8")
    assert "FICTICIOS" in texto[:300]


@pytest.mark.parametrize("archivo", ARCHIVOS, ids=lambda a: a.stem)
def test_consulta_da_lo_esperado(con, archivo):
    if archivo.stem in SOLO_FASE_B:
        pytest.skip(f"solo se prueba en FASE B: {SOLO_FASE_B[archivo.stem]}")
    columnas, filas = apoyo_sql.correr(con, archivo)
    col_esp, filas_esp = apoyo_sql.leer_esperado(archivo.stem)
    assert columnas == col_esp
    obtenidas = apoyo_sql.filas_canonicas(filas)
    esperadas = apoyo_sql.filas_canonicas(filas_esp)
    assert len(obtenidas) == len(esperadas)
    for o, e in zip(obtenidas, esperadas):
        assert o == e


def test_el_comparador_si_detecta_un_cambio(con):
    """Si cambio un número esperado, la comparación tiene que fallar (la prueba no es de adorno)."""
    columnas, filas = apoyo_sql.correr(con, apoyo_sql.CARPETA_SQL / "04_cuadre.sql")
    _, esperadas = apoyo_sql.leer_esperado("04_cuadre")
    alterada = [list(f) for f in esperadas]
    i = columnas.index("transacciones")
    alterada[0][i] = str(int(alterada[0][i]) + 1)
    assert apoyo_sql.filas_canonicas(filas) != apoyo_sql.filas_canonicas(alterada)


# Casos chicos armados aquí mismo (también FICTICIOS): prueban una regla sin cambiar las respuestas
# de pruebas_sql/esperado/, que dependen del juego completo de eventos.

def evento(nombre, usuario, ts, items=(), tid=None, ingreso=None, sesion=1, fecha="20201201"):
    """Un ítem es (id, nombre, ingreso) y lleva quantity 1, o (id, nombre, ingreso, quantity)."""
    return {
        "event_date": fecha, "event_timestamp": ts, "event_name": nombre, "user_pseudo_id": usuario,
        "event_params": [{"key": "ga_session_id", "value": {
            "string_value": None, "int_value": sesion, "float_value": None, "double_value": None}}],
        "device": {"category": "desktop"}, "geo": {"country": "Canada"},
        "traffic_source": {"medium": "(none)", "source": "(direct)"},
        "ecommerce": {"transaction_id": tid, "purchase_revenue": ingreso},
        "items": None if items is None else [
            {"item_id": i[0], "item_name": i[1], "quantity": i[3] if len(i) > 3 else 1, "item_revenue_in_usd": i[2]}
            for i in items],
        "_TABLE_SUFFIX": fecha,
    }


def correr_con(tmp_path, nombre_sql, eventos):
    tmp_path.mkdir(parents=True, exist_ok=True)
    con = apoyo_sql.conexion_prueba(tmp_path, eventos)
    columnas, filas = apoyo_sql.correr(con, apoyo_sql.CARPETA_SQL / f"{nombre_sql}.sql")
    return [dict(zip(columnas, f)) for f in filas]


def detalle_cuadre(filas):
    return sorted((f["categoria"], f["transaction_id"], float(f["ingreso_compra"]), float(f["ingreso_items"]))
                  for f in filas if f["tipo_fila"] == "detalle")


def test_duplicadas_en_el_mismo_microsegundo_dan_siempre_lo_mismo(tmp_path):
    """Dos purchase con el mismo id, momento y usuario, pero distinto ingreso. Sin desempate, cuál
    queda como «primera» depende del orden en que se leen; con el desempate, queda la de menor ingreso."""
    a = evento("purchase", "u1", 1606780800000000, [("X", "Taza", 50.0)], tid="T1", ingreso=50.0)
    b = evento("purchase", "u1", 1606780800000000, [("X", "Taza", 30.0)], tid="T1", ingreso=40.0)
    esperado = [("difiere", "T1", 40.0, 30.0), ("duplicada", "T1", 50.0, 50.0)]
    assert detalle_cuadre(correr_con(tmp_path / "ab", "04_cuadre", [a, b])) == esperado
    assert detalle_cuadre(correr_con(tmp_path / "ba", "04_cuadre", [b, a])) == esperado


def test_compra_con_items_null_es_sin_productos(tmp_path):
    """items NULL (posible en una consulta, aunque la tabla lo guarde como []) cuenta como sin productos."""
    eventos = [
        evento("purchase", "u1", 1606780800000000, None, tid="T1", ingreso=12.0),
        evento("purchase", "u2", 1606780900000000, [], tid="T2", ingreso=8.0, sesion=2),
    ]
    cuadre = correr_con(tmp_path / "c", "04_cuadre", eventos)
    assert detalle_cuadre(cuadre) == [("sin_items", "T1", 12.0, 0.0), ("sin_items", "T2", 8.0, 0.0)]
    calidad = {f["orden"]: f for f in correr_con(tmp_path / "q", "01_calidad", eventos)}
    assert (calidad[17]["casos"], calidad[17]["base"]) == (2, 2)


def test_item_id_con_dos_nombres_se_cuenta(tmp_path):
    """Fila 24 de 01_calidad: X trae dos nombres en 05 (se partiría en dos filas). Y trae '' y NULL,
    que 05 junta en «(sin dato)». W cambia de nombre solo en begin_checkout, que 05 no lee."""
    eventos = [
        evento("view_item", "u1", 1606780800000000, [("X", "Taza", None)]),
        evento("add_to_cart", "u1", 1606780810000000, [("X", "Taza blanca", None)]),
        evento("view_item", "u1", 1606780820000000, [("Y", "", None), ("Y", None, None)]),
        evento("view_item", "u1", 1606780830000000, [("Z", "Gorra", None)]),
        evento("view_item", "u1", 1606780840000000, [("W", "Libreta", None)]),
        evento("begin_checkout", "u1", 1606780850000000, [("W", "Libreta azul", None)]),
    ]
    calidad = {f["orden"]: f for f in correr_con(tmp_path, "01_calidad", eventos)}
    assert calidad[24]["detalle"] == "item_id con más de un item_name"
    assert (calidad[24]["casos"], calidad[24]["base"]) == (1, 4)
    productos = correr_con(tmp_path / "p", "05_productos", eventos)
    # 05 agrupa por nombre: los dos nombres de X son dos productos distintos, de un id cada uno
    assert sorted((f["item_name"], f["item_ids_distintos"]) for f in productos
                  if f["item_name"].startswith("Taza")) == [("Taza", 1), ("Taza blanca", 1)]


def test_item_id_vacio_y_null_son_un_solo_producto_sin_dato(tmp_path):
    """item_id NULL y '' son el mismo dato que falta: 05 los junta en «(sin dato)», que cuenta como un id."""
    eventos = [
        evento("view_item", "u1", 1606780800000000, [(None, "Taza", None)]),
        evento("view_item", "u2", 1606780900000000, [("", "Taza", None)], sesion=2),
    ]
    productos = correr_con(tmp_path, "05_productos", eventos)
    assert [(f["item_name"], f["item_ids_distintos"], f["sesiones_en_pantalla"]) for f in productos] == [("Taza", 1, 2)]
    calidad = {f["orden"]: f for f in correr_con(tmp_path / "q", "01_calidad", eventos)}
    assert (calidad[24]["casos"], calidad[24]["base"]) == (0, 1)


def test_productos_por_nombre_limpio(tmp_path):
    """Como en la muestra real: la pantalla llega con un id y la compra con otro, y un nombre trae &quot;.
    En la misma sesión, salir con un id y comprarse con otro es UNA sesión en que salió y se compró."""
    eventos = [
        evento("view_item", "u1", 1606780800000000, [("GG-1", "Botella", None)]),
        evento("purchase", "u1", 1606780810000000, [("900", " Botella ", 10.0)], tid="T1", ingreso=10.0),
        evento("view_item", "u2", 1606780900000000, [("GG-2", 'Sticker 4&quot;', None)], sesion=2),
        evento("view_item", "u2", 1606780910000000, [("GG-2", 'Sticker 4"', None)], sesion=2),
        evento("view_item", "u3", 1606781000000000, [("GG-3", "  ", None)], sesion=3),
    ]
    productos = {f["item_name"]: f for f in correr_con(tmp_path, "05_productos", eventos)}
    assert set(productos) == {"Botella", 'Sticker 4"', "(sin dato)"}
    b = productos["Botella"]
    assert (b["item_ids_distintos"], b["sesiones_en_pantalla"], b["sesiones_compra"], float(b["pct_pantalla_a_compra"])) == (2, 1, 1, 100.0)
    s = productos['Sticker 4"']
    assert (s["item_ids_distintos"], s["sesiones_en_pantalla"]) == (1, 1)


LISTA = [("A", "Taza", None, None), ("B", "Gorra", None, None), ("C", "Libreta", None, None)]


def test_la_lista_de_la_pagina_no_es_lo_que_se_vio_ni_lo_que_se_agrego(tmp_path):
    """El error de la primera versión: contaba como «agregado» cada producto de la lista del add_to_cart.
    Aquí hay dos carritos con la misma lista de 3: en uno la gorra trae quantity y en el otro ninguno. Solo la
    gorra cuenta, una vez. Los 3 salen en pantalla, y el view_item sin productos no suma a nadie."""
    marcada = [LISTA[0], ("B", "Gorra", None, 1), LISTA[2]]
    eventos = [
        evento("view_item", "u1", 1606780800000000, LISTA),
        evento("add_to_cart", "u1", 1606780810000000, marcada),
        evento("view_item", "u2", 1606780900000000, LISTA, sesion=2),
        evento("add_to_cart", "u2", 1606780910000000, LISTA, sesion=2),
        evento("view_item", "u3", 1606781000000000, [], sesion=3),
    ]
    productos = {f["item_name"]: f for f in correr_con(tmp_path, "05_productos", eventos)}
    assert {n: (f["sesiones_en_pantalla"], f["sesiones_carrito"]) for n, f in productos.items()} == {
        "Taza": (2, 0), "Gorra": (2, 1), "Libreta": (2, 0)}
    assert float(productos["Gorra"]["pct_pantalla_a_carrito"]) == 50.0


def test_quantity_cero_no_es_marca(tmp_path):
    """quantity 0 no dice que se agregó: ni 05 ni el chequeo la cuentan como marca."""
    eventos = [evento("add_to_cart", "u1", 1606780800000000, [("A", "Taza", None, 0), ("B", "Gorra", None, 2)])]
    productos = correr_con(tmp_path / "p", "05_productos", eventos)
    assert [(f["item_name"], f["sesiones_carrito"]) for f in productos] == [("Gorra", 1)]


# Los chequeos de sql/chequeos/ no son parte de las 8 consultas, pero sus cifras salen en el README.

def test_chequeo_lista_de_productos(con):
    """Con los eventos ficticios de pruebas_sql/: 7 view_item (uno sin productos, uno con lista de 2) y 5
    add_to_cart (3 de un producto y 2 con lista; en una de esas listas nadie trae quantity)."""
    _, filas = apoyo_sql.correr(con, apoyo_sql.CARPETA_SQL / "chequeos" / "lista_de_productos.sql")
    d = {(e, m): float(v) for e, m, v in filas}
    ver = {m: d["view_item", m] for m in ("eventos", "sin_productos", "un_producto", "varios_productos", "productos_maximo")}
    assert ver == {"eventos": 7, "sin_productos": 1, "un_producto": 5, "varios_productos": 1, "productos_maximo": 2}
    carro = {m: d["add_to_cart", m] for m in ("eventos", "con_marca", "con_marca_en_lista", "con_marca_un_producto",
                                              "sin_marca", "pct_con_marca", "productos_promedio", "pares_en_lista",
                                              "pares_con_marca", "productos_por_sesion_en_lista",
                                              "pct_sin_marca_202011", "pct_sin_marca_202012")}
    assert carro == {"eventos": 5, "con_marca": 4, "con_marca_en_lista": 1, "con_marca_un_producto": 3,
                     "sin_marca": 1, "pct_con_marca": 80, "productos_promedio": 1.4, "pares_en_lista": 7,
                     "pares_con_marca": 4, "productos_por_sesion_en_lista": 1.4,
                     "pct_sin_marca_202011": 0, "pct_sin_marca_202012": 33.33}
    # 101 de u1 y 301 marcan la camiseta y la compran; 901 trae dos sin marca y compra uno de ellos
    assert (d["sesion con compra", "marcados_en_el_carrito"], d["sesion con compra", "marcados_y_comprados"]) == (2, 2)
    assert (d["sesion con compra", "solo_en_la_lista_del_carrito"],
            d["sesion con compra", "solo_en_la_lista_y_comprados"]) == (2, 1)


def test_chequeo_compras_repetidas(tmp_path):
    """T1 va tres veces: la segunda es la misma compra 40 segundos después y la tercera es de otro usuario con otro
    monto. T2 queda registrada tres veces: son 2 registros que sobran y una sola compra. T3 sale una vez y la compra
    sin id no entra. La tercera vez de T2 trae otro ingreso por productos: las dos sumas no sobran lo mismo."""
    taza, gorra = [("A", "Taza", 10.0)], [("B", "Gorra", 99.0)]
    t = 1606780800000000
    eventos = [
        evento("purchase", "u1", t, taza, tid="T1", ingreso=10.0),
        evento("purchase", "u1", t + 40_000_000, taza, tid="T1", ingreso=10.0),
        evento("purchase", "u2", t + 5 * 86400_000_000, gorra, tid="T1", ingreso=99.0, sesion=2, fecha="20201206"),
        evento("purchase", "u3", t, gorra, tid="T2", ingreso=99.0, sesion=3),
        evento("purchase", "u3", t + 600_000_000, gorra, tid="T2", ingreso=99.0, sesion=3),
        evento("purchase", "u3", t + 660_000_000, [("B", "Gorra", 98.0)], tid="T2", ingreso=99.0, sesion=3),
        evento("purchase", "u4", t, taza, tid="T3", ingreso=10.0, sesion=4),
        evento("purchase", "u4", t, taza, tid=None, ingreso=10.0, sesion=4),
        evento("purchase", "u4", t + 1, taza, tid="(not set)", ingreso=10.0, sesion=4),
    ]
    filas = correr_con(tmp_path / "r", "chequeos/compras_repetidas", eventos)
    assert [tuple(f.values()) for f in filas] == [
        ("misma_compra", 3, 2, 208.0, 207.0, 3, 3, 1, 2, 0), ("otra_compra", 1, 1, 99.0, 99.0, 0, 0, 0, 0, 1)]
    # Las mismas que 04_cuadre llama duplicadas
    cuadre = correr_con(tmp_path / "c", "04_cuadre", eventos)
    duplicadas = next(f for f in cuadre if f["tipo_fila"] == "resumen" and f["categoria"] == "duplicada")
    assert duplicadas["transacciones"] == sum(f["registros"] for f in filas) == 4


def test_chequeo_compras_sin_id(tmp_path):
    """u1 repite una compra sin id (NULL y '(not set)' son lo mismo) y tiene otra igual en otra sesión, que no cuenta. u2
    tiene dos en cero. u3 tiene una sin id igual a una con id. Con id: T1 se repite con su propio id (no cuenta) y T2 y T3
    son iguales con ids distintos."""
    taza, gorra = [("A", "Taza", 10.0)], [("B", "Gorra", 0.0)]
    t = 1606780800000000
    eventos = [
        evento("purchase", "u1", t, taza, tid=None, ingreso=10.0),
        evento("purchase", "u1", t + 30_000_000, taza, tid="(not set)", ingreso=10.0),
        evento("purchase", "u1", t + 60_000_000, taza, tid="", ingreso=11.0),
        evento("purchase", "u1", t + 90_000_000, taza, tid=None, ingreso=10.0, sesion=2),
        evento("purchase", "u2", t, gorra, tid=None, ingreso=0.0),
        evento("purchase", "u2", t + 3600_000_000, gorra, tid=None, ingreso=0.0),
        evento("purchase", "u3", t, taza, tid=None, ingreso=10.0),
        evento("purchase", "u3", t + 1, taza, tid="T1", ingreso=10.0),
        evento("purchase", "u3", t + 2, taza, tid="T1", ingreso=10.0),
        evento("purchase", "u4", t, taza, tid="T2", ingreso=10.0),
        evento("purchase", "u4", t + 120_000_000, taza, tid="T3", ingreso=10.0),
    ]
    filas = {f["grupo"]: tuple(f.values())[1:] for f in correr_con(tmp_path / "s", "chequeos/compras_sin_id", eventos)}
    assert filas == {
        "con_id": (3, 0, 30.0, 30.0, 1, 1, 10.0, 10.0, 0, 1, 0, 0),
        "sin_id_con_ingreso": (5, 0, 51.0, 50.0, 1, 1, 10.0, 10.0, 1, 0, 0, 1),
        "sin_id_en_cero": (2, 0, 0.0, 0.0, 1, 1, 0.0, 0.0, 0, 0, 1, 0),
    }
