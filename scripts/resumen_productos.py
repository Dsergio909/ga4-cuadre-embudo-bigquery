"""Cuenta, sobre resultados/maquina/05_productos.csv, lo que no es una celda del resultado y escribe
evidencia/productos_resumen.csv (id,valor) para que cifras.csv lo pueda citar.

Cuentas:
  nombres              filas del resultado (un nombre limpio por fila)
  nombres_varios_ids   nombres con item_ids_distintos > 1
  nombres_vista_compra nombres con sesiones_vista > 0 y sesiones_compra > 0
  nombres_solo_vista   nombres con sesiones_vista > 0 y sesiones_compra = 0
  nombres_solo_compra  nombres con sesiones_vista = 0 y sesiones_compra > 0

Uso: python scripts/resumen_productos.py          (escribe el archivo)
     python scripts/resumen_productos.py --verificar   (sale con 1 si el archivo no es el de hoy)
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
ENTRADA = RAIZ / "resultados" / "maquina" / "05_productos.csv"
SALIDA = RAIZ / "evidencia" / "productos_resumen.csv"


def contar(ruta: Path = ENTRADA) -> list[tuple[str, int]]:
    with ruta.open(encoding="utf-8", newline="") as f:
        filas = list(csv.DictReader(f))
    vistas = lambda x: int(x["sesiones_vista"])  # noqa: E731
    compras = lambda x: int(x["sesiones_compra"])  # noqa: E731
    return [
        ("nombres", len(filas)),
        ("nombres_varios_ids", sum(1 for x in filas if int(x["item_ids_distintos"]) > 1)),
        ("nombres_vista_compra", sum(1 for x in filas if vistas(x) > 0 and compras(x) > 0)),
        ("nombres_solo_vista", sum(1 for x in filas if vistas(x) > 0 and compras(x) == 0)),
        ("nombres_solo_compra", sum(1 for x in filas if vistas(x) == 0 and compras(x) > 0)),
    ]


def texto(cuentas: list[tuple[str, int]]) -> str:
    return "id,valor\n" + "".join(f"{i},{v}\n" for i, v in cuentas)


def main() -> int:
    nuevo = texto(contar())
    if "--verificar" in sys.argv:
        actual = SALIDA.read_text(encoding="utf-8") if SALIDA.exists() else ""
        ok = actual.replace("\r\n", "\n") == nuevo
        print("productos_resumen.csv al día." if ok else "productos_resumen.csv no es el de resultados/.")
        return 0 if ok else 1
    SALIDA.write_text(nuevo, encoding="utf-8", newline="\n")
    print(nuevo, end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
