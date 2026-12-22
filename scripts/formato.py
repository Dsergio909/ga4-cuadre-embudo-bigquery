"""Lectura y escritura de CSV en los dos formatos del repo.

- máquina: UTF-8 sin BOM, coma, punto decimal, fechas ISO (aaaa-mm-dd).
- excel (español): UTF-8 con BOM, punto y coma, coma decimal, fechas dd/mm/aaaa.

leer_csv() acepta cualquiera de los dos: si alguien abre un resultado en Excel y lo guarda
en formato español, se puede volver a leer sin perder los decimales ni las fechas. También
acepta el «CSV (delimitado por comas)» que Excel guarda en Windows en español, que no es
UTF-8 sino ANSI (cp1252).
Cómo decide el formato: por el separador del encabezado (punto y coma = español), no por el
BOM. Si el archivo tiene una sola columna no hay separador que mirar: es español si trae BOM
o si algún valor es un número con coma decimal.
"""
from __future__ import annotations

import csv
import hashlib
import io
import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

BOM = "\ufeff"
NUMERO = re.compile(r"^-?\d+(\.\d+)?([eE][-+]?\d+)?$")
NUMERO_ES = re.compile(r"^-?\d+(,\d+)?$")
NUMERO_ES_MILES = re.compile(r"^-?\d{1,3}(\.\d{3})+(,\d+)?$")
FECHA_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")
FECHA_ES = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")


def huella(ruta: Path) -> str:
    """sha256 del archivo con los saltos de línea normalizados a \\n (git en Windows puede cambiarlos)."""
    datos = ruta.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(datos).hexdigest()


def _sin_exponente(valor: str) -> str:
    if "e" in valor.lower():
        try:
            return format(Decimal(valor), "f")
        except InvalidOperation:
            return valor
    return valor


def leer_csv(ruta: Path) -> tuple[list[str], list[list[str]]]:
    """Lee un CSV en formato máquina o español y lo devuelve en formato máquina."""
    crudo = ruta.read_bytes()
    try:
        texto = crudo.decode("utf-8")
    except UnicodeDecodeError:
        texto = crudo.decode("cp1252")
    con_bom = texto.startswith(BOM)
    # lstrip y no removeprefix: un BOM repetido al inicio (un programa que agrega el suyo a un
    # texto que ya lo traía) tampoco es dato, y si quedara pegado al primer encabezado ese nombre
    # de columna dejaría de coincidir. Solo quita los del inicio: un U+FEFF más adentro se respeta.
    texto = texto.lstrip(BOM)
    primera = texto.splitlines()[0] if texto else ""
    una_columna = ";" not in primera and "," not in primera
    if una_columna:
        separador = ";"  # así una coma decimal no parte el valor en dos
    else:
        separador = ";" if primera.count(";") > primera.count(",") else ","
    filas = [f for f in csv.reader(io.StringIO(texto), delimiter=separador)]
    if not filas:
        return [], []
    encabezado, datos = filas[0], [f for f in filas[1:] if f]
    if una_columna:
        espanol = con_bom or any("," in v and NUMERO_ES.match(v.strip()) for f in datos for v in f)
    else:
        espanol = separador == ";"
    if espanol:
        datos = [[desde_espanol(v) for v in f] for f in datos]
    return encabezado, datos


def desde_espanol(valor: str) -> str:
    v = valor.strip()
    if NUMERO_ES_MILES.match(v):
        return v.replace(".", "").replace(",", ".")
    if NUMERO_ES.match(v):
        return v.replace(",", ".")
    m = FECHA_ES.match(v)
    if m:
        return f"{m.group(3)}-{m.group(2)}-{m.group(1)}"
    return valor


def columnas_numericas(encabezado: list[str], datos: list[list[str]]) -> set[int]:
    """Una columna es numérica si todos sus valores llenos son números. Se decide por columna,
    no por celda, para no tocar un texto que por casualidad parezca número."""
    numericas = set()
    for i in range(len(encabezado)):
        llenos = [f[i] for f in datos if i < len(f) and f[i] != ""]
        if llenos and all(NUMERO.match(v) for v in llenos):
            numericas.add(i)
    return numericas


def a_espanol(encabezado: list[str], datos: list[list[str]]) -> list[list[str]]:
    numericas = columnas_numericas(encabezado, datos)
    salida = []
    for f in datos:
        nueva = []
        for i, v in enumerate(f):
            if i in numericas and v != "":
                nueva.append(_sin_exponente(v).replace(".", ","))
            else:
                m = FECHA_ISO.match(v)
                nueva.append(f"{m.group(3)}/{m.group(2)}/{m.group(1)}" if m else v)
        salida.append(nueva)
    return salida


def escribir_maquina(ruta: Path, encabezado: list[str], datos: list[list[str]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, delimiter=",", lineterminator="\n")
        w.writerow(encabezado)
        w.writerows(datos)


def escribir_excel(ruta: Path, encabezado: list[str], datos: list[list[str]]) -> None:
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with ruta.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f, delimiter=";", lineterminator="\n")
        w.writerow(encabezado)
        w.writerows(a_espanol(encabezado, datos))
