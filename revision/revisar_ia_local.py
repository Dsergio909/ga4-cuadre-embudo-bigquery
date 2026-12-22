"""Segunda opinión con la IA local (Ollama): revisa el repo por ángulos, uno a la vez.

Solo biblioteca estándar. Habla con Ollama en http://localhost:11434.
Antes de empezar comprueba que la GPU esté libre (ollama ps y nvidia-smi); si no, sale sin hacer nada.
Salida: revision/ia_local/<ángulo>.md (va en .gitignore: lo que dice otra IA es una segunda opinión,
cada hallazgo se comprueba contra los datos antes de aceptarlo).

Uso:
  python revision/revisar_ia_local.py                       # todos los ángulos, modelo por defecto
  python revision/revisar_ia_local.py --modelo otro:latest --angulos sql costo
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "revision" / "ia_local"
OLLAMA = "http://localhost:11434"
MODELO = "qwen38-64k:latest"
MAX_MIB_GPU_OCUPADA = 1500  # con más memoria usada que esto, se considera ocupada

FORMATO = """Responde en español. Para cada hallazgo usa EXACTAMENTE este formato, uno por bloque:
- archivo: <ruta>
- línea: <número o rango>
- qué pasa: <una o dos frases>
- cómo comprobarlo: <consulta, comando o dato que lo confirma o lo descarta>
Si no encuentras nada, escribe solo: SIN HALLAZGOS. No inventes líneas ni cifras."""

ANGULOS = {
    "sql": {
        "archivos": ["sql/*.sql"],
        "pregunta": "Busca errores de lógica y casos borde en este SQL de BigQuery: el orden del embudo "
                    "(un paso solo cuenta si el anterior pasó antes), los transaction_id duplicados, los NULL, "
                    "y las zonas horarias: event_timestamp está en microsegundos UTC y event_date en la zona "
                    "de la propiedad.",
    },
    "costo": {
        "archivos": ["sql/*.sql", "scripts/correr.py", "config.ejemplo.toml"],
        "pregunta": "Busca lo que haría que BigQuery cobre de más: un filtro _TABLE_SUFFIX que no sea constante, "
                    "columnas que se piden y no se usan, SELECT *, o un tope de bytes que no se aplique.",
    },
    "privacidad": {
        "archivos": ["**/*.py", "**/*.md", "**/*.toml", ".env.ejemplo", ".gitignore", "cifras.csv"],
        "pregunta": "Busca claves, tokens, IDs de proyecto de Google Cloud, correos, teléfonos, rutas personales "
                    "o cualquier dato personal que no debería estar en un repo público.",
    },
    "cifras": {
        "archivos": ["README.md", "cifras.csv", "resultados/maquina/*.csv", "resultados_pruebas/pytest_ultimo.txt"],
        "pregunta": "Compara cada cifra del README con cifras.csv y con los CSV de resultados. Señala cualquier "
                    "número del README que no salga de ahí o que no coincida.",
    },
    "redaccion": {
        "archivos": ["README.md"],
        "pregunta": "Revisa la redacción del README. Señala frases que suenen a IA o a plantilla (por ejemplo "
                    "'no solo X sino Y', 'potente', 'robusto', 'sin fisuras', listas de tres adjetivos, guiones "
                    "largos), frases largas que se puedan partir y cualquier cosa que prometa más de lo que hay.",
    },
    "reproducir": {
        "archivos": ["README.md", "docs/FASE_B.md", "requirements.txt", ".github/workflows/pruebas.yml",
                     "scripts/*.py", "pytest.ini"],
        "pregunta": "Imagina que clonas el repo en un PC nuevo con Windows o Linux y sigues el README desde cero. "
                    "¿Qué paso falta, qué comando fallaría o qué archivo no existe?",
    },
}
MAX_CARACTERES_POR_ARCHIVO = 30_000


def gpu_libre() -> tuple[bool, str]:
    if shutil.which("ollama"):
        r = subprocess.run(["ollama", "ps"], capture_output=True, text=True)
        cargados = [l for l in r.stdout.splitlines()[1:] if l.strip()]
        if cargados:
            return False, "Ollama ya tiene un modelo cargado:\n" + "\n".join(cargados)
    else:
        return False, "No encuentro el comando ollama."
    if shutil.which("nvidia-smi"):
        r = subprocess.run(
            ["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"],
            capture_output=True, text=True,
        )
        usada = max((int(x) for x in r.stdout.split() if x.strip().isdigit()), default=0)
        if usada > MAX_MIB_GPU_OCUPADA:
            return False, f"La GPU tiene {usada} MiB ocupados: otra tarea la está usando."
    else:
        return False, "No encuentro nvidia-smi para revisar la GPU."
    return True, "GPU libre"


def juntar(patrones: list[str]) -> str:
    vistos, partes = set(), []
    for patron in patrones:
        for ruta in sorted(RAIZ.glob(patron)):
            partes_ruta = set(ruta.relative_to(RAIZ).parts)
            if ruta in vistos or not ruta.is_file() or partes_ruta & {".venv", ".git", "ia_local", "__pycache__"}:
                continue
            vistos.add(ruta)
            texto = ruta.read_text(encoding="utf-8", errors="replace")[:MAX_CARACTERES_POR_ARCHIVO]
            numeradas = "\n".join(f"{i:4d}| {l}" for i, l in enumerate(texto.splitlines(), 1))
            partes.append(f"=== {ruta.relative_to(RAIZ).as_posix()} ===\n{numeradas}")
    return "\n\n".join(partes)


def preguntar(modelo: str, prompt: str) -> str:
    datos = json.dumps({"model": modelo, "prompt": prompt, "stream": False,
                        "options": {"temperature": 0.2}}).encode("utf-8")
    req = urllib.request.Request(f"{OLLAMA}/api/generate", data=datos, headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1800) as r:
        return json.loads(r.read().decode("utf-8"))["response"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--modelo", default=MODELO)
    p.add_argument("--angulos", nargs="*", choices=list(ANGULOS), default=list(ANGULOS))
    a = p.parse_args(argv)

    libre, motivo = gpu_libre()
    if not libre:
        print(f"No se revisa nada: {motivo}\nVuelve a correrlo cuando la GPU esté libre.")
        return 3
    SALIDA.mkdir(parents=True, exist_ok=True)
    fallidos: list[str] = []
    for nombre in a.angulos:
        angulo = ANGULOS[nombre]
        contexto = juntar(angulo["archivos"])
        if not contexto:
            print(f"{nombre}: no hay archivos que revisar, se salta.")
            continue
        prompt = f"{angulo['pregunta']}\n\n{FORMATO}\n\nArchivos (con número de línea):\n\n{contexto}"
        print(f"{nombre}: preguntando a {a.modelo}...")
        try:
            respuesta = preguntar(a.modelo, prompt)
            if not respuesta.strip():  # respuesta vacía: se reintenta una vez
                print(f"{nombre}: respuesta vacía, se reintenta una vez...")
                respuesta = preguntar(a.modelo, prompt)
        except (urllib.error.URLError, TimeoutError) as e:
            print(f"{nombre}: Ollama no respondió ({e}). Se detiene.")
            return 4
        if not respuesta.strip():
            # Distinto de «SIN HALLAZGOS»: aquí el modelo no dijo nada.
            respuesta = "ERROR: el modelo no respondió"
            fallidos.append(nombre)
            print(f"{nombre}: {respuesta}")
        (SALIDA / f"{nombre}.md").write_text(
            f"# Revisión IA local: {nombre}\n\nModelo: {a.modelo}. Segunda opinión: comprobar cada hallazgo.\n\n"
            f"{respuesta.strip()}\n", encoding="utf-8")
        print(f"{nombre}: listo -> revision/ia_local/{nombre}.md")
    if fallidos:
        print(f"Resumen: {len(fallidos)} ángulo(s) fallido(s) (ERROR: el modelo no respondió): {', '.join(fallidos)}")
    else:
        print("Resumen: todos los ángulos respondieron.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
