"""Corre pytest y deja la salida en resultados_pruebas/pytest_ultimo.txt con una línea final:
PRUEBAS: N aprobadas · M omitidas (esperan FASE B) · K fallidas

Uso: python scripts/correr_pruebas.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "resultados_pruebas" / "pytest_ultimo.txt"


def contar(resumen: str, palabra: str) -> int:
    m = re.search(rf"(\d+) {palabra}", resumen)
    return int(m.group(1)) if m else 0


def limpiar(texto: str) -> str:
    """Quita rutas de la máquina (carpeta del repo y carpeta del usuario) antes de guardar,
    y el tiempo que tardó pytest («in 2.03s»): si no, el archivo cambia en cada corrida aunque
    nada haya cambiado."""
    texto = texto.replace(str(RAIZ), ".")
    texto = re.sub(r" in \d+(?:\.\d+)?s(?: \(\d+:\d\d:\d\d\))?", "", texto)
    return re.sub(r"[A-Za-z]:\\Users\\[^\\\s]+", "~", texto)


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    proc = subprocess.run([sys.executable, "-m", "pytest", "-rs", "-p", "no:cacheprovider"],
                          cwd=RAIZ, capture_output=True, text=True, encoding="utf-8", errors="replace")
    salida = limpiar(proc.stdout.rstrip())
    resumenes = [l for l in salida.splitlines() if re.search(r"\d+ (passed|failed|skipped|error)", l)]
    ultima = resumenes[-1] if resumenes else ""
    aprobadas = contar(ultima, "passed")
    omitidas = contar(ultima, "skipped")
    fallidas = contar(ultima, "failed") + contar(ultima, "error")
    linea = f"PRUEBAS: {aprobadas} aprobadas · {omitidas} omitidas (esperan FASE B) · {fallidas} fallidas"
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(salida + "\n\n" + linea + "\n", encoding="utf-8", newline="\n")
    print(salida)
    print(linea)
    return proc.returncode


if __name__ == "__main__":
    sys.exit(main())
