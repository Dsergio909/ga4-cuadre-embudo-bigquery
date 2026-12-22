"""scripts/recortar_detalle.py saca el detalle, lo cuenta bien y deja el manifiesto al día."""
import json

import formato
import normalizar
import recortar_detalle

COLUMNAS = "tipo_fila,orden,categoria,fecha,transaction_id,transacciones,ingreso_compra,ingreso_items,diferencia\n"
COMPLETO = COLUMNAS + (
    "resumen,1,cuadra,,,1,10.0,10.0,0.0\n"
    "resumen,2,difiere,,,3,30.0,30.0,0.0\n"
    "resumen,5,sin_id,,,1,5.0,5.0,0.0\n"
    "total,6,total,,,5,45.0,45.0,0.0\n"
    "detalle,2,difiere,2020-11-01,111,1,11.0,10.0,1.0\n"
    "detalle,2,difiere,2020-11-01,222,1,9.0,10.0,-1.0\n"
    "detalle,2,difiere,2020-11-02,333,1,10.0,8.0,2.0\n"
    "detalle,5,sin_id,2020-11-02,(not set),1,5.0,5.0,0.0\n"
)


def preparar(raiz):
    (raiz / "sql").mkdir()
    (raiz / "sql" / "04_cuadre.sql").write_text("SELECT 1\n", encoding="utf-8")
    entrada = raiz / "bajado.csv"
    entrada.write_text(COMPLETO, encoding="utf-8")
    normalizar.normalizar(raiz, "04_cuadre", entrada, "job_x", 1, 1, "2026-12-14")


def test_saca_el_detalle_y_lo_cuenta(tmp_path):
    preparar(tmp_path)
    assert recortar_detalle.recortar(tmp_path) == 4
    for carpeta in ("maquina", "excel"):
        texto = (tmp_path / "resultados" / carpeta / "04_cuadre.csv").read_text(encoding="utf-8-sig")
        assert "detalle" not in texto and "111" not in texto and "total" in texto
    assert (tmp_path / "evidencia" / "cuadre_diferencias.csv").read_text(encoding="utf-8").splitlines() == [
        "categoria,diferencia_usd,compras,compra_mayor,compra_menor",
        "difiere,1.0,2,1,1", "difiere,2.0,1,1,0", "sin_id,0.0,1,0,0"]


def test_el_manifiesto_queda_al_dia_y_dice_el_recorte(tmp_path):
    preparar(tmp_path)
    recortar_detalle.recortar(tmp_path)
    assert normalizar.verificar(tmp_path) == []
    m = json.loads((tmp_path / "resultados" / "manifiesto.json").read_text(encoding="utf-8"))["04_cuadre"]
    assert (m["filas"], m["filas_que_devolvio_la_consulta"]) == (4, 8)
    assert "detalle" in m["recorte"]


def test_correrlo_dos_veces_no_borra_el_conteo(tmp_path):
    preparar(tmp_path)
    recortar_detalle.recortar(tmp_path)
    conteo = tmp_path / "evidencia" / "cuadre_diferencias.csv"
    antes = formato.huella(conteo)
    assert recortar_detalle.recortar(tmp_path) == 0
    assert formato.huella(conteo) == antes
