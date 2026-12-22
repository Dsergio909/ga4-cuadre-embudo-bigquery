"""FASE B: compara lo que muestra el tablero de Data Studio con resultados/maquina/.

Entrada:
  evidencia/tablero_export/<grafico>.csv   datos exportados de cada gráfico («Exportar» > CSV)
  docs/cotejo_mapa.csv                     qué resultado le toca a cada gráfico:
      grafico, archivo_resultado, filtro (columna=valor;... para quedarse con parte del resultado),
      llaves (columna;... que son llave aunque todos sus valores sean números, p. ej. transaction_id)
Salida:
  evidencia/cotejo_tablero.csv   una fila por cifra: gráfico, llave, columna, valor en el repo,
                                 valor en el tablero y si coincide.

Cómo empareja: las columnas con el mismo nombre en el gráfico y en el resultado. Las de texto o
fecha, y las de la columna «llaves» del mapa, son la llave de la fila; las demás numéricas son las
cifras que se comparan. Solo las llaves que en el repo son fechas se leen como fecha del tablero.
Por eso en el tablero los campos conservan el nombre que traen de la hoja (ver docs/tablero.md).
Una celda vacía en el repo coincide con una vacía, «-» o «null» en el tablero. El campo calculado
«estado» (docs/tablero.md) se comprueba contra la categoría: «cuadra» o «no cuadra».
No deja pasar nada en silencio:
  - una columna del export que no existe en el resultado (p. ej. renombrada) -> «columna_desconocida»;
  - una fila del resultado que el gráfico no muestra (filtro, top N) -> «falta_en_tablero»;
  - un gráfico del que no sale ninguna cifra para comparar -> «sin_cifras»;
  - una cifra que se lee de dos formas («1.234» o «1,234») y coincide solo por una -> «ambiguo».
    Se resuelve diciendo cómo escribe los números el tablero: --regional es o --regional en.
Data Studio dejó exportar los 9 gráficos (22-dic-2026). Con el informe en español, la pantalla muestra
«1.234,5», pero el CSV trae los números crudos («1234.5») y las fechas como «1 nov 2020»: por eso
el cotejo se corre con --regional en.

Uso: python scripts/cotejo_tablero.py --regional en   (sale con 1 si alguna cifra no es «si»)
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formato  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
TOLERANCIA = 0.005  # el tablero muestra 2 decimales
# Cómo puede mostrar el tablero una celda sin dato.
VACIAS = {"", "-", "null"}
# Campos calculados en Data Studio (docs/tablero.md): columna del resultado de la que salen y su regla.
DERIVADAS = {
    "estado": ("categoria", lambda categoria: "cuadra" if categoria == "cuadra" else "no cuadra"),
}


# Así exporta Data Studio una fecha con el informe en español: «1 nov 2020».
MESES_ES = {m: f"{i:02d}" for i, m in enumerate(
    ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"), start=1)}
FECHA_CORTA_ES = re.compile(r"^(\d{1,2}) ([a-z]{3}) (\d{4})$")
REGIONALES = ("es", "en")
# es: punto de miles y coma decimal (1.234,5). en: coma de miles y punto decimal (1,234.5).
# Los grupos de miles empiezan por 1-9: «0,500» no es 500 en inglés.
FORMA = {
    "es": re.compile(r"^-?(?:[1-9]\d{0,2}(?:\.\d{3})+|\d+)(?:,\d+)?$"),
    "en": re.compile(r"^-?(?:[1-9]\d{0,2}(?:,\d{3})+|\d+)(?:\.\d+)?$"),
}


def lecturas_tablero(texto: str, regional: str | None = None) -> list[float]:
    """Todas las formas válidas de leer una cifra del tablero (1.234,5 · 1,234.5 · 12,3 % ·
    US$1,234.50), sin repetir.

    «1.234» es 1234 en un tablero en español y 1,234 en uno en inglés; «1,234», al revés. Mirando
    solo el texto no hay forma segura de saberlo, y adivinar (como se hacía antes con la coma) puede
    dar por buena una cifra 1000 veces distinta. Por eso:
      - con regional="es" o "en" (la configuración regional del informe de Data Studio) hay a lo
        sumo una lectura, y lo que no tenga esa forma (p. ej. «1,234.5» en español) no se lee;
      - sin regional se prueban las dos y se devuelven las válidas: una si el texto no es ambiguo
        («1.234,5», «12.3%», «0.5») y dos si lo es («1.234», «1,234»).
    """
    if regional is not None and regional not in REGIONALES:
        raise ValueError(f"regional debe ser uno de {REGIONALES}, no {regional!r}")
    t = texto.strip().replace("\xa0", "").replace(" ", "")
    # La moneda puede ir antes o después, y el signo antes o después de la moneda: -$5 · $-5 · -5 US$.
    t = re.sub(r"^(-?)(US\$|\$|USD)", r"\1", t)
    t = re.sub(r"(US\$|\$|USD)$", "", t).rstrip("%")
    lecturas: list[float] = []
    for r in ([regional] if regional else REGIONALES):
        if FORMA[r].match(t):
            miles, decimal = (".", ",") if r == "es" else (",", ".")
            valor = float(t.replace(miles, "").replace(decimal, "."))
            if valor not in lecturas:
                lecturas.append(valor)
    return lecturas


def numero_tablero(texto: str, regional: str | None = None) -> float | None:
    """La cifra, si tiene una sola lectura (ver lecturas_tablero). None si no es número o si es
    ambigua: en ese caso hay que decir la configuración regional del tablero."""
    lecturas = lecturas_tablero(texto, regional)
    return lecturas[0] if len(lecturas) == 1 else None


def fecha_tablero(texto: str) -> str:
    t = texto.strip()
    if re.match(r"^\d{8}$", t):
        return f"{t[:4]}-{t[4:6]}-{t[6:]}"
    m = FECHA_CORTA_ES.match(t)
    if m and m.group(2) in MESES_ES:
        return f"{m.group(3)}-{MESES_ES[m.group(2)]}-{int(m.group(1)):02d}"
    return formato.desde_espanol(t)


def llave_decimal(texto: str, regional: str | None = None) -> str:
    """Una llave que en el repo es un número con decimales («1.0»): el tablero la escribe «1».
    Se comparan las dos como número. Si el texto no tiene una sola lectura, se deja como viene."""
    valor = numero_tablero(texto, regional)
    return texto if valor is None else repr(valor)


def cotejar(raiz: Path, mapa: Path, carpeta_export: Path, regional: str | None = None) -> list[dict]:
    filas_salida = []
    with mapa.open(encoding="utf-8", newline="") as f:
        entradas = list(csv.DictReader(f))
    for e in entradas:
        export = carpeta_export / f"{e['grafico']}.csv"
        if not export.exists():
            filas_salida.append({"grafico": e["grafico"], "llave": "", "columna": "", "valor_repo": "",
                                 "valor_tablero": "", "coincide": "falta_export"})
            continue
        enc_r, datos_r = formato.leer_csv(raiz / e["archivo_resultado"])
        condiciones = [c.split("=", 1) for c in (e.get("filtro") or "").split(";") if c.strip()]
        datos_r = [d for d in datos_r if all(d[enc_r.index(c)] == v for c, v in condiciones)]
        # Columnas que el mapa declara llave aunque todos sus valores sean números (transaction_id, item_name).
        forzadas = {c.strip() for c in (e.get("llaves") or "").split(";") if c.strip()}
        numericas_r = {i for i in formato.columnas_numericas(enc_r, datos_r) if enc_r[i] not in forzadas}

        with export.open(encoding="utf-8-sig", newline="") as f:
            lector = list(csv.reader(f))
        enc_t, datos_t = lector[0], [x for x in lector[1:] if x]
        comunes = [c for c in enc_t if c in enc_r]
        llaves = [c for c in comunes if enc_r.index(c) not in numericas_r]
        cifras = [c for c in comunes if enc_r.index(c) in numericas_r]
        # Solo las llaves que en el repo son fechas (aaaa-mm-dd) se leen como fecha en el tablero.
        fechas = {c for c in llaves
                  if any(d[enc_r.index(c)] for d in datos_r)
                  and all(formato.FECHA_ISO.match(d[enc_r.index(c)]) for d in datos_r if d[enc_r.index(c)])}
        # Llaves con decimales («1.0»). Las que son números enteros (un id) se comparan como texto.
        con_decimales = {c for c in llaves if c not in fechas
                         and enc_r.index(c) in formato.columnas_numericas(enc_r, datos_r)
                         and any("." in d[enc_r.index(c)] for d in datos_r)}
        derivadas = [c for c in enc_t if c not in enc_r and c in DERIVADAS and DERIVADAS[c][0] in enc_r]
        for c in enc_t:
            if c not in enc_r and c not in derivadas:
                filas_salida.append({"grafico": e["grafico"], "llave": "", "columna": c, "valor_repo": "",
                                     "valor_tablero": "", "coincide": "columna_desconocida"})
        if not cifras or not datos_t:
            filas_salida.append({"grafico": e["grafico"], "llave": "", "columna": "", "valor_repo": "",
                                 "valor_tablero": "", "coincide": "sin_cifras"})
            continue

        # Si el gráfico agrupa más que el resultado (p. ej. la serie diaria suma los dispositivos),
        # se suman las cifras del resultado por la llave del gráfico. Las sumas sirven para conteos,
        # ingresos y la media móvil (es lineal); los porcentajes solo se cotejan con la llave completa.
        indice_repo: dict[tuple, list[str]] = {}
        for d in datos_r:
            k = tuple(llave_decimal(d[enc_r.index(c)], "en") if c in con_decimales else d[enc_r.index(c)]
                      for c in llaves)
            if k not in indice_repo:
                indice_repo[k] = list(d)
            else:
                acumulada = indice_repo[k]
                for c in cifras:
                    i = enc_r.index(c)
                    if d[i] != "":
                        acumulada[i] = str(float(acumulada[i] or 0) + float(d[i]))
        vistas = set()
        for t in datos_t:
            llave = tuple(fecha_tablero(t[enc_t.index(c)]) if c in fechas
                          else llave_decimal(t[enc_t.index(c)].strip(), regional) if c in con_decimales
                          else t[enc_t.index(c)].strip()
                          for c in llaves)
            vistas.add(llave)
            repo = indice_repo.get(llave)
            for c in cifras:
                texto_t = t[enc_t.index(c)]
                lecturas = lecturas_tablero(texto_t, regional)
                valor_r = repo[enc_r.index(c)] if repo else ""
                coincide = "no"
                if repo is not None and valor_r == "" and texto_t.strip().lower() in VACIAS:
                    coincide = "si"  # p. ej. la media móvil de los 6 primeros días: no existe en ningún lado
                elif repo is not None and valor_r != "" and any(
                    abs(float(valor_r) - v) <= TOLERANCIA for v in lecturas
                ):
                    # Si el texto admite dos lecturas, que una coincida no basta: se marca aparte.
                    coincide = "si" if len(lecturas) == 1 else "ambiguo"
                filas_salida.append({
                    "grafico": e["grafico"], "llave": " | ".join(llave), "columna": c,
                    "valor_repo": valor_r, "valor_tablero": texto_t,
                    "coincide": coincide,
                })
            for c in derivadas:
                base, regla = DERIVADAS[c]
                esperado = regla(repo[enc_r.index(base)]) if repo else ""
                texto_t = t[enc_t.index(c)].strip()
                filas_salida.append({
                    "grafico": e["grafico"], "llave": " | ".join(llave), "columna": c,
                    "valor_repo": esperado, "valor_tablero": texto_t,
                    "coincide": "si" if repo is not None and texto_t == esperado else "no",
                })
        for llave in indice_repo:
            if llave not in vistas:
                filas_salida.append({"grafico": e["grafico"], "llave": " | ".join(llave), "columna": "",
                                     "valor_repo": "", "valor_tablero": "", "coincide": "falta_en_tablero"})
    return filas_salida


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--regional", choices=REGIONALES,
                   help="cómo escribe los números el tablero: es (1.234,5) o en (1,234.5)")
    a = p.parse_args(argv)
    filas = cotejar(RAIZ, RAIZ / "docs" / "cotejo_mapa.csv", RAIZ / "evidencia" / "tablero_export", a.regional)
    salida = RAIZ / "evidencia" / "cotejo_tablero.csv"
    salida.parent.mkdir(parents=True, exist_ok=True)
    with salida.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["grafico", "llave", "columna", "valor_repo", "valor_tablero", "coincide"],
                           lineterminator="\n")
        w.writeheader()
        w.writerows(filas)
    malas = [x for x in filas if x["coincide"] != "si"]
    print(f"{len(filas)} cifras cotejadas, {len(malas)} sin coincidir -> {salida.relative_to(RAIZ)}")
    if any(x["coincide"] == "ambiguo" for x in filas):
        print("Hay cifras ambiguas (1.234 o 1,234): vuelve a correr con --regional es o --regional en.")
    return 1 if malas or not filas else 0


if __name__ == "__main__":
    sys.exit(main())
