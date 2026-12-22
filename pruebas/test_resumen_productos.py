"""evidencia/productos_resumen.csv es lo que cuenta scripts/resumen_productos.py sobre los resultados."""
from __future__ import annotations

import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import resumen_productos  # noqa: E402


def test_el_resumen_es_el_de_los_resultados():
    esperado = resumen_productos.texto(resumen_productos.contar())
    actual = resumen_productos.SALIDA.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert actual == esperado


def test_las_cuentas_cierran_con_el_total():
    c = dict(resumen_productos.contar())
    partes = ("nombres_pantalla_compra", "nombres_solo_pantalla", "nombres_solo_compra", "nombres_solo_carrito")
    assert sum(c[p] for p in partes) == c["nombres_producto"] == c["nombres"] - c["nombres_sin_dato"]
