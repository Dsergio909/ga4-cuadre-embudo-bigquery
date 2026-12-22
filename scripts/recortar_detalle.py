"""Saca de resultados/ el detalle compra por compra de 04_cuadre y deja en su lugar un conteo.

La consulta sql/04_cuadre.sql devuelve tres tipos de fila: resumen (una por categoría), total y detalle (una por
cada compra que no cuadra, con su transaction_id). En el repo van solo resumen y total. El detalle se cuenta aquí
y queda en evidencia/cuadre_diferencias.csv: cuántas compras hay por categoría y por tamaño de la diferencia.
Quien quiera el detalle lo saca corriendo la consulta en BigQuery, que es gratis en el sandbox.

Columnas de evidencia/cuadre_diferencias.csv:
  categoria        difiere, duplicada, sin_items o sin_id
  diferencia_usd   tamaño de la diferencia en dólares, sin signo
  compras          cuántas compras hay en esa fila
  compra_mayor     en cuántas la compra dice más que sus productos
  compra_menor     en cuántas la compra dice menos

Uso: python scripts/recortar_detalle.py   (después de normalizar 04_cuadre; si ya está recortado no cambia nada)
"""
from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

import formato

RAIZ = Path(__file__).resolve().parents[1]
CONSULTA = "04_cuadre"
CATEGORIAS = ["difiere", "duplicada", "sin_items", "sin_id"]


def contar(encabezado: list[str], filas: list[list]) -> list[tuple]:
    col = {c: i for i, c in enumerate(encabezado)}
    cuentas = defaultdict(lambda: [0, 0, 0])
    for f in filas:
        if f[col["tipo_fila"]] != "detalle":
            continue
        dif = float(f[col["diferencia"]])
        c = cuentas[(f[col["categoria"]], abs(dif))]
        c[0] += 1
        c[1] += dif > 0
        c[2] += dif < 0
    return [(cat, dif, *cuentas[(cat, dif)])
            for cat, dif in sorted(cuentas, key=lambda k: (CATEGORIAS.index(k[0]), k[1]))]


def recortar(raiz: Path) -> int:
    """Devuelve cuántas filas de detalle salieron (0 si ya estaba recortado)."""
    maquina = raiz / "resultados" / "maquina" / f"{CONSULTA}.csv"
    excel = raiz / "resultados" / "excel" / f"{CONSULTA}.csv"
    ruta_manifiesto = raiz / "resultados" / "manifiesto.json"
    encabezado, filas = formato.leer_csv(maquina)
    tipo = encabezado.index("tipo_fila")
    quedan = [f for f in filas if f[tipo] != "detalle"]
    salen = len(filas) - len(quedan)
    if not salen:
        return 0
    lineas = ["categoria,diferencia_usd,compras,compra_mayor,compra_menor"]
    lineas += [",".join(str(v) for v in fila) for fila in contar(encabezado, filas)]
    (raiz / "evidencia").mkdir(exist_ok=True)
    (raiz / "evidencia" / "cuadre_diferencias.csv").write_text("\n".join(lineas) + "\n", encoding="utf-8", newline="\n")

    formato.escribir_maquina(maquina, encabezado, quedan)
    formato.escribir_excel(excel, encabezado, quedan)
    manifiesto = json.loads(ruta_manifiesto.read_text(encoding="utf-8"))
    m = manifiesto[CONSULTA]
    m["filas_que_devolvio_la_consulta"] = m["filas"]
    m["filas"] = len(quedan)
    m["recorte"] = "sin las filas de detalle (una por compra); contadas en evidencia/cuadre_diferencias.csv"
    m["sha256_csv_maquina"] = formato.huella(maquina)
    m["sha256_csv_excel"] = formato.huella(excel)
    ruta_manifiesto.write_text(json.dumps(manifiesto, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                               encoding="utf-8")
    return salen


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    n = recortar(RAIZ)
    print(f"Salieron {n} filas de detalle." if n else "04_cuadre ya estaba sin detalle.")
