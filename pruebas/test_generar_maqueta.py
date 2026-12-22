"""scripts/generar_maqueta.py arma sus 3 páginas con las columnas actuales de 05_productos (datos de prueba).

No escribe docs/maqueta_tablero.html: llama a las páginas, que es lo que main() junta.
"""
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "scripts"))
import generar_maqueta  # noqa: E402


def test_las_paginas_se_arman_con_las_columnas_de_05_productos():
    for pagina in (generar_maqueta.pagina_cuadre, generar_maqueta.pagina_embudo, generar_maqueta.pagina_productos):
        assert "<table" in pagina() or "<svg" in pagina()
    html = generar_maqueta.pagina_productos()
    assert "Camiseta" in html
