"""Comprueba que cada cifra del README salga de resultados/ y de las pruebas, no de la mano.

Dos reglas:
  1. Cifras de los datos: todo número escrito entre <!-- cifras --> y <!-- /cifras --> en el README
     tiene que estar en cifras.csv (columna texto_readme), y el valor de cifras.csv tiene que ser
     el de la celda de resultados/ que dice esa fila (archivo, filtro y columna).
     Solo se revisa ese bloque: fuera de él el README tiene números que no salen de los datos
     (Python 3.12, 8 consultas, 60 días). Por eso toda cifra de la muestra va dentro del bloque.
     Una fecha dd/mm/aaaa dentro del bloque es UNA cifra y se compara como fecha.
     El redondeo es el del README y el de BigQuery: la mitad hacia arriba (5,25 -> 5,3).
  2. Cifras de las pruebas: la línea «PRUEBAS: ...» del README tiene que ser igual a la última
     línea de resultados_pruebas/pytest_ultimo.txt.

cifras.csv (UTF-8, coma):
  id            nombre corto de la cifra
  texto_readme  como aparece en el README, en formato español (p. ej. 6,8 o 1.234)
  archivo       ruta dentro del repo (p. ej. resultados/maquina/04_cuadre.csv)
  filtro        columna=valor;columna=valor para elegir UNA fila
  columna       columna de esa fila
  valor         el valor de la celda, en formato máquina (punto decimal)
  decimales     con cuántos decimales se escribe en el README

Uso: python scripts/verificar_cifras.py   (sale con 1 si algo no cuadra)
"""
from __future__ import annotations

import csv
import re
import sys
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formato  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
BLOQUE = re.compile(r"<!--\s*cifras\s*-->(.*?)<!--\s*/cifras\s*-->", re.S)
# El signo menos cuenta (-12,50 no es 12,50), pero no el guion pegado a una palabra o a otro número
# (nov-2020, pasos 1-5): ahí la cifra es la que sigue al guion, sin signo.
NUMERO = re.compile(r"(?<![\w/])-?\d+(?:[.,/]\d+)*")
LINEA_PRUEBAS = re.compile(r"^PRUEBAS:.*$", re.M)


def a_numero_es(texto: str) -> Decimal:
    """'1.234,5' -> 1234.5 ; '6,8' -> 6.8 ; '1.234' -> 1234 (punto = miles en español)."""
    return Decimal(texto.replace(".", "").replace(",", "."))


def redondear(valor, decimales: int) -> Decimal:
    """Redondeo de la mitad hacia arriba, como el README y el ROUND de BigQuery.
    round() de Python redondea al par (round(5.25, 1) da 5.2) y daría errores falsos."""
    return Decimal(str(valor)).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)


def leer_cifras(ruta: Path) -> list[dict]:
    if not ruta.exists():
        return []
    with ruta.open(encoding="utf-8", newline="") as f:
        return [dict(fila) for fila in csv.DictReader(f)]


def celda(raiz: Path, fila: dict) -> str:
    encabezado, datos = formato.leer_csv(raiz / fila["archivo"])
    condiciones = [c.split("=", 1) for c in fila["filtro"].split(";") if c.strip()]
    elegidas = [
        d for d in datos
        if all(d[encabezado.index(col)] == val for col, val in condiciones)
    ]
    if len(elegidas) != 1:
        raise ValueError(f"{fila['id']}: el filtro «{fila['filtro']}» elige {len(elegidas)} filas, no 1")
    return elegidas[0][encabezado.index(fila["columna"])]


def revisar(raiz: Path, readme: Path, cifras_csv: Path, pytest_txt: Path) -> list[str]:
    problemas = []
    texto = readme.read_text(encoding="utf-8")
    cifras = leer_cifras(cifras_csv)
    permitidos = {c["texto_readme"] for c in cifras}

    # 1a. Cada número de los bloques de cifras está en cifras.csv
    for bloque in BLOQUE.findall(texto):
        for n in NUMERO.findall(bloque):
            if n not in permitidos:
                problemas.append(f"README: la cifra «{n}» no está en cifras.csv")

    # 1b. Cada fila de cifras.csv coincide con resultados/
    for c in cifras:
        try:
            real = celda(raiz, c)
        except (ValueError, FileNotFoundError, IndexError) as e:
            problemas.append(f"cifras.csv: {c.get('id')}: {e}")
            continue
        if formato.FECHA_ES.match(c["texto_readme"]):
            if c["valor"] != real:
                problemas.append(f"cifras.csv: {c['id']}: dice {c['valor']} y resultados/ dice {real}")
            if formato.desde_espanol(c["texto_readme"]) != real:
                problemas.append(f"cifras.csv: {c['id']}: el README dice {c['texto_readme']} y el dato es {real}")
            continue
        decimales = int(c.get("decimales") or 0)
        if redondear(real, decimales) != redondear(c["valor"], decimales):
            problemas.append(f"cifras.csv: {c['id']}: dice {c['valor']} y resultados/ dice {real}")
        if redondear(a_numero_es(c["texto_readme"]), decimales) != redondear(real, decimales):
            problemas.append(f"cifras.csv: {c['id']}: el README dice {c['texto_readme']} y el dato es {real}")

    # 2. La línea PRUEBAS del README es la del último pytest
    lineas_readme = LINEA_PRUEBAS.findall(texto)
    if lineas_readme:
        if not pytest_txt.exists():
            problemas.append(f"README cita PRUEBAS pero no existe {pytest_txt.name}")
        else:
            ultima = [l for l in pytest_txt.read_text(encoding="utf-8").splitlines() if l.startswith("PRUEBAS:")]
            if not ultima:
                problemas.append(f"{pytest_txt.name} no tiene línea PRUEBAS")
            elif any(l.strip() != ultima[-1].strip() for l in lineas_readme):
                problemas.append(f"README: la línea PRUEBAS no es la de {pytest_txt.name} ({ultima[-1]})")
    return problemas


def main() -> int:
    problemas = revisar(RAIZ, RAIZ / "README.md", RAIZ / "cifras.csv",
                        RAIZ / "resultados_pruebas" / "pytest_ultimo.txt")
    for p in problemas:
        print("PROBLEMA:", p)
    print("Cifras del README al día." if not problemas else f"{len(problemas)} problema(s).")
    return 1 if problemas else 0


if __name__ == "__main__":
    sys.exit(main())
