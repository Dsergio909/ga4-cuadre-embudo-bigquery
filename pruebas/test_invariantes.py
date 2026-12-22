"""3. Invariantes: sobre los datos de prueba (FASE A) y sobre resultados/maquina/ (FASE B).

Si resultados/maquina/ está vacío, las pruebas de resultados reales salen OMITIDAS con su motivo.
"""
import datetime as dt
from pathlib import Path

import pytest

import formato
import normalizar

RAIZ = Path(__file__).resolve().parents[1]
MAQUINA = RAIZ / "resultados" / "maquina"
CONSULTAS = ["00_perfil", "01_calidad", "02_diario", "03_embudo", "04_cuadre", "05_productos", "06_fuentes",
             "control_totales"]
INICIO, FIN = dt.date(2020, 11, 1), dt.date(2021, 1, 31)


def como_tablas(columnas, filas):
    return [dict(zip(columnas, [None if v in ("", None) else v for v in f])) for f in filas]


def desde_prueba(resultados_prueba):
    return {k: como_tablas(*v) for k, v in resultados_prueba.items()}


def desde_maquina():
    faltan = [c for c in CONSULTAS if not (MAQUINA / f"{c}.csv").exists()]
    if faltan:
        pytest.skip(f"resultados/maquina/ sin {', '.join(faltan)}: esperan FASE B (correr el SQL en BigQuery)")
    return {c: como_tablas(*formato.leer_csv(MAQUINA / f"{c}.csv")) for c in CONSULTAS}


@pytest.fixture(params=["prueba", "real"])
def datos(request, resultados_prueba):
    if request.param == "prueba":
        return desde_prueba(resultados_prueba)
    return desde_maquina()


def n(v):
    return 0.0 if v is None else float(v)


def fecha(v):
    return v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v))


def test_embudo_nunca_sube(datos):
    grupos = {}
    for f in datos["03_embudo"]:
        grupos.setdefault((f["corte"], f["valor"]), []).append(f)
    for clave, filas in grupos.items():
        filas.sort(key=lambda f: int(n(f["paso_orden"])))
        assert len(filas) == 7, clave
        sesiones = [n(f["sesiones"]) for f in filas]
        assert all(a >= b for a, b in zip(sesiones, sesiones[1:])), (clave, sesiones)


def test_categorias_del_cuadre_suman_el_total(datos):
    cuadre = datos["04_cuadre"]
    resumen = [f for f in cuadre if f["tipo_fila"] == "resumen"]
    total = [f for f in cuadre if f["tipo_fila"] == "total"]
    assert {f["categoria"] for f in resumen} == {"cuadra", "difiere", "duplicada", "sin_items", "sin_id"}
    assert len(total) == 1
    assert sum(n(f["transacciones"]) for f in resumen) == n(total[0]["transacciones"])
    # Cada fila viene redondeada a 2 decimales: medio centavo por categoría y medio del total, como en 02.
    margen = 0.005 * (len(resumen) + 1) + 1e-9
    assert abs(sum(n(f["ingreso_compra"]) for f in resumen) - n(total[0]["ingreso_compra"])) <= margen


def test_la_consulta_da_una_fila_de_detalle_por_compra_que_no_cuadra(resultados_prueba):
    """Solo con los datos de prueba: en resultados/ el detalle no va (scripts/recortar_detalle.py)."""
    cuadre = desde_prueba(resultados_prueba)["04_cuadre"]
    no_cuadran = sum(n(f["transacciones"]) for f in cuadre
                     if f["tipo_fila"] == "resumen" and f["categoria"] != "cuadra")
    assert len([f for f in cuadre if f["tipo_fila"] == "detalle"]) == no_cuadran > 0


def test_el_repo_no_trae_el_detalle_compra_por_compra():
    """En resultados/ solo van resumen y total, sin ningún transaction_id (scripts/recortar_detalle.py)."""
    for carpeta in ("maquina", "excel"):
        ruta = RAIZ / "resultados" / carpeta / "04_cuadre.csv"
        if not ruta.exists():
            pytest.skip("sin resultados/: espera FASE B")
        filas = como_tablas(*formato.leer_csv(ruta))
        assert {f["tipo_fila"] for f in filas} == {"resumen", "total"}, ruta
        assert all(f["transaction_id"] is None for f in filas), ruta


def test_diferencias_contadas_suman_el_resumen():
    """evidencia/cuadre_diferencias.csv reemplaza al detalle: por categoría tiene que dar las mismas compras
    y la misma diferencia que el resumen de 04_cuadre."""
    ruta = RAIZ / "evidencia" / "cuadre_diferencias.csv"
    if not ruta.exists():
        pytest.skip("sin evidencia/cuadre_diferencias.csv: espera FASE B")
    contadas = como_tablas(*formato.leer_csv(ruta))
    resumen = [f for f in desde_maquina()["04_cuadre"] if f["tipo_fila"] == "resumen" and f["categoria"] != "cuadra"]
    for r in resumen:
        filas = [f for f in contadas if f["categoria"] == r["categoria"]]
        assert sum(n(f["compras"]) for f in filas) == n(r["transacciones"]), r
        neta = sum(n(f["diferencia_usd"]) * (n(f["compra_mayor"]) - n(f["compra_menor"])) for f in filas)
        assert abs(neta - n(r["diferencia"])) <= 0.005 * (len(filas) + 1) + 1e-9, r


def test_compras_repetidas_suman_las_duplicadas_del_cuadre():
    """evidencia/compras_repetidas.csv parte en dos la categoría «duplicada» de 04_cuadre: mismas compras y los mismos
    dos ingresos."""
    ruta = RAIZ / "evidencia" / "compras_repetidas.csv"
    filas = {f["tipo"]: f for f in como_tablas(*formato.leer_csv(ruta))}
    assert set(filas) == {"misma_compra", "otra_compra"}, "solo cuentas: ninguna compra suelta"
    resumen = next(f for f in desde_maquina()["04_cuadre"]
                   if f["tipo_fila"] == "resumen" and f["categoria"] == "duplicada")
    assert sum(n(f["registros"]) for f in filas.values()) == n(resumen["transacciones"])
    for ingreso in ("ingreso_compra", "ingreso_items"):
        assert abs(sum(n(f[ingreso]) for f in filas.values()) - n(resumen[ingreso])) <= 0.01 + 1e-9
    for f in filas.values():
        assert n(f["hasta_1_min"]) + n(f["hasta_30_min"]) + n(f["mas_de_30_min"]) == n(f["registros"]), f
        assert 0 < n(f["compras_distintas"]) <= n(f["registros"]), f
    igual = filas["misma_compra"]
    assert n(igual["con_mismo_usuario"]) == n(igual["con_mismo_monto"]) == n(igual["registros"])


def test_compras_sin_id_suman_las_del_cuadre():
    """evidencia/compras_sin_id.csv: los dos grupos sin id son la categoría «sin_id» de 04_cuadre, y las compras con id
    más los registros repetidos son todas las demás."""
    filas = {f["grupo"]: f for f in como_tablas(*formato.leer_csv(RAIZ / "evidencia" / "compras_sin_id.csv"))}
    assert set(filas) == {"con_id", "sin_id_con_ingreso", "sin_id_en_cero"}, "solo cuentas: ninguna compra suelta"
    repetidas = next(f for f in como_tablas(*formato.leer_csv(RAIZ / "evidencia" / "compras_repetidas.csv"))
                     if f["tipo"] == "misma_compra")
    cuadre = desde_maquina()["04_cuadre"]
    sin_id = next(f for f in cuadre if f["tipo_fila"] == "resumen" and f["categoria"] == "sin_id")
    total = next(f for f in cuadre if f["tipo_fila"] == "total")
    grupos = [filas["sin_id_con_ingreso"], filas["sin_id_en_cero"]]
    assert sum(n(f["registros"]) for f in grupos) == n(sin_id["transacciones"])
    assert n(filas["con_id"]["registros"]) + n(repetidas["registros"]) == n(total["transacciones"]) - n(sin_id["transacciones"])
    for ingreso in ("ingreso_compra", "ingreso_items"):
        assert n(filas["sin_id_en_cero"][ingreso]) == 0
        assert abs(sum(n(f[ingreso]) for f in grupos) - n(sin_id[ingreso])) <= 0.02 + 1e-9
        con_id = n(filas["con_id"][ingreso]) + n(repetidas[ingreso])
        assert abs(con_id - (n(total[ingreso]) - n(sin_id[ingreso]))) <= 0.03 + 1e-9
    for f in filas.values():
        assert n(f["hasta_1_min"]) + n(f["hasta_30_min"]) + n(f["mas_de_30_min"]) == n(f["parecen_repetidas"]), f


def test_lista_de_productos_cierra_y_cuadra_con_05():
    """evidencia/lista_de_productos.csv: las partes suman sus eventos, y los pares que cuenta son los de 05_productos."""
    ruta = RAIZ / "evidencia" / "lista_de_productos.csv"
    v = {(f["evento"], f["medida"]): n(f["valor"]) for f in como_tablas(*formato.leer_csv(ruta))}
    for evento in ("view_item", "add_to_cart"):
        e = {medida: valor for (ev, medida), valor in v.items() if ev == evento}
        assert e["sin_productos"] + e["un_producto"] + e["varios_productos"] == e["eventos"]
        assert e["con_marca"] + e["sin_marca"] + e["con_varias_marcas"] == e["eventos"]
        assert e["con_marca_en_lista"] + e["con_marca_un_producto"] == e["con_marca"]
        assert e["productos_promedio"] <= e["productos_maximo"] and e["productos_mediana"] <= e["productos_maximo"]
    productos = desde_maquina()["05_productos"]
    assert sum(n(f["sesiones_en_pantalla"]) for f in productos) == v["view_item", "pares_en_lista"]
    assert sum(n(f["sesiones_carrito"]) for f in productos) == v["add_to_cart", "pares_con_marca"]


def test_diario_suma_lo_de_control(datos):
    control = datos["control_totales"][0]
    diario = datos["02_diario"]
    assert sum(n(f["compras"]) for f in diario) == n(control["compras"])
    # Cada fila de 02 viene redondeada a 2 decimales: sumadas pueden alejarse del total
    # redondeado hasta medio centavo por fila, más medio centavo del total. Nada más.
    margen = 0.005 * (len(diario) + 1) + 1e-9
    assert abs(sum(n(f["ingreso"]) for f in diario) - n(control["ingreso_compras"])) <= margen


def test_transacciones_e_ingreso_iguales_en_02_04_y_control(datos):
    control = datos["control_totales"][0]
    diario = sum(n(f["compras"]) for f in datos["02_diario"])
    total_04 = next(f for f in datos["04_cuadre"] if f["tipo_fila"] == "total")
    assert diario == n(total_04["transacciones"]) == n(control["compras"])
    # 04 y control suman los mismos purchase_revenue y redondean el total una sola vez
    assert abs(n(total_04["ingreso_compra"]) - n(control["ingreso_compras"])) <= 0.01 + 1e-9


def test_fuentes_suman_lo_del_diario_y_control(datos):
    """06_fuentes reparte cada evento en una sola fuente y medio: compras e ingreso sumados por fuente
    tienen que dar lo mismo que 02_diario sumado y que control_totales."""
    fuentes = datos["06_fuentes"]
    claves = [(f["fuente_adquisicion"], f["medio_adquisicion"]) for f in fuentes]
    assert len(claves) == len(set(claves)), "una fila por fuente y medio"
    assert all(None not in c and "" not in c for c in claves), "NULL y '' van como (sin dato)"
    diario = datos["02_diario"]
    control = datos["control_totales"][0]
    compras = sum(n(f["compras"]) for f in fuentes)
    assert compras == sum(n(f["compras"]) for f in diario) == n(control["compras"])
    # Mismo margen de redondeo que en test_diario_suma_lo_de_control: medio centavo por fila
    ingreso = sum(n(f["ingreso"]) for f in fuentes)
    assert abs(ingreso - sum(n(f["ingreso"]) for f in diario)) <= 0.005 * (len(fuentes) + len(diario)) + 1e-9
    assert abs(ingreso - n(control["ingreso_compras"])) <= 0.005 * (len(fuentes) + 1) + 1e-9


def test_fechas_en_el_rango(datos):
    fechas = [fecha(f["fecha"]) for f in datos["02_diario"]]
    fechas += [fecha(f["fecha"]) for f in datos["04_cuadre"] if f["fecha"] is not None]
    c = datos["control_totales"][0]
    fechas += [fecha(c["primera_fecha"]), fecha(c["ultima_fecha"])]
    assert fechas and all(INICIO <= x <= FIN for x in fechas)


def test_ningun_porcentaje_pasa_de_100(datos):
    revisar = {
        "01_calidad": ["pct"],
        "03_embudo": ["pct_del_anterior", "pct_del_inicio"],
        "05_productos": ["pct_pantalla_a_carrito", "pct_pantalla_a_compra"],
    }
    for consulta, columnas in revisar.items():
        for f in datos[consulta]:
            for c in columnas:
                if f[c] is not None:
                    assert 0 <= n(f[c]) <= 100, (consulta, c, f)


def test_dias_con_datos_igual_a_tablas_del_perfil(datos):
    """No se da por sentado que haya 92 tablas: se compara con lo que dice 00_perfil."""
    tablas = n(datos["00_perfil"][0]["tablas_en_rango"])
    dias_diario = len({str(f["fecha"]) for f in datos["02_diario"]})
    assert dias_diario == tablas
    assert n(datos["control_totales"][0]["dias_con_datos"]) == tablas


def test_manifiesto_al_dia():
    if not (RAIZ / "resultados" / "manifiesto.json").exists():
        pytest.skip("sin resultados/manifiesto.json: espera FASE B")
    assert normalizar.verificar(RAIZ) == []


def test_margen_del_cuadre_cubre_el_redondeo_de_cada_fila():
    """5 categorías de 10,00 contra un total de 50,02: cada fila viene redondeada a 2 decimales, así que la
    suma puede alejarse del total hasta medio centavo por fila más medio del total (0,03 aquí). No es un error."""
    resumen = [{"tipo_fila": "resumen", "categoria": c, "transacciones": 1 if c == "cuadra" else 0,
                "ingreso_compra": 10.0} for c in ("cuadra", "difiere", "duplicada", "sin_items", "sin_id")]
    total = [{"tipo_fila": "total", "categoria": "total", "transacciones": 1, "ingreso_compra": 50.02}]
    test_categorias_del_cuadre_suman_el_total({"04_cuadre": resumen + total})
