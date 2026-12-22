"""Ruta automática (opcional): corre las consultas de sql/ en BigQuery con un tope de costo.

Por cada consulta:
  1. dry run (no cobra) para leer cuántos bytes va a procesar;
  2. si pasa del tope de config.toml, se detiene sin correr;
  3. si no, corre con maximum_bytes_billed = estimación + 20 %, nunca menos del piso de config.toml
     y nunca más que el tope (el tope manda: con estimación 9 GiB y tope 10 GiB, el máximo es 10 GiB,
     no 10,8). Si el piso es mayor que el tope, la config se contradice y no corre nada;
     guarda el CSV en entrada_consola/ y llama a normalizar.py;
  4. anota la corrida en resultados/bitacora_corridas.csv.

Necesita las credenciales por defecto de Google (ADC): gcloud auth application-default login.
El proyecto de facturación sale de la variable GA4_PROYECTO_FACTURACION (o de .env) o de config.toml.
No hay ningún ID de proyecto escrito en el código.

Uso:
  python scripts/correr.py                 # todas, en orden (00_perfil primero)
  python scripts/correr.py 02_diario 04_cuadre
  python scripts/correr.py --solo-estimar  # solo dry run, no corre nada
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import decimal
import math
import os
import sys
import tomllib
from pathlib import Path
from typing import Callable

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formato  # noqa: E402
import normalizar  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]
ORDEN = ["00_perfil", "01_calidad", "02_diario", "03_embudo", "04_cuadre", "05_productos", "06_fuentes", "control_totales"]
VARIABLE_PROYECTO = "GA4_PROYECTO_FACTURACION"
CAMPOS_BITACORA = ["consulta", "estado", "bytes_estimados", "bytes_facturados", "maximum_bytes_billed", "job_id", "fecha"]


def leer_config(raiz: Path) -> dict:
    """config.toml (local, no va a git) y, si no existe, config.ejemplo.toml."""
    for nombre in ("config.toml", "config.ejemplo.toml"):
        ruta = raiz / nombre
        if ruta.exists():
            with ruta.open("rb") as f:
                return tomllib.load(f)
    raise FileNotFoundError("No hay config.toml ni config.ejemplo.toml")


def leer_env(raiz: Path) -> dict[str, str]:
    """Lee .env (KEY=valor por línea) si existe. No pisa lo que ya esté en el entorno."""
    ruta = raiz / ".env"
    valores = {}
    if ruta.exists():
        for linea in ruta.read_text(encoding="utf-8").splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                valores[k.strip()] = v.strip()
    return valores


def proyecto_facturacion(config: dict, raiz: Path = RAIZ) -> str:
    proyecto = (os.environ.get(VARIABLE_PROYECTO, "") or leer_env(raiz).get(VARIABLE_PROYECTO, "")).strip() or str(
        config.get("bigquery", {}).get("proyecto_facturacion", "")
    ).strip()
    if not proyecto:
        raise SystemExit(
            f"Falta el proyecto de facturación: pon la variable {VARIABLE_PROYECTO} "
            "o [bigquery] proyecto_facturacion en config.toml (ese archivo no va a git)."
        )
    return proyecto


def cliente_real(proyecto: str):
    from google.cloud import bigquery  # solo se importa si de verdad se va a usar

    return bigquery.Client(project=proyecto)


def config_trabajo(**kwargs):
    from google.cloud import bigquery

    return bigquery.QueryJobConfig(**kwargs)


def anotar(raiz: Path, fila: dict) -> None:
    ruta = raiz / "resultados" / "bitacora_corridas.csv"
    ruta.parent.mkdir(parents=True, exist_ok=True)
    nueva = not ruta.exists()
    with ruta.open("a", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=CAMPOS_BITACORA, lineterminator="\n")
        if nueva:
            w.writeheader()
        w.writerow({k: fila.get(k, "") for k in CAMPOS_BITACORA})


def a_texto(v) -> str:
    if v is None:
        return ""
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, float):
        return repr(v)
    if isinstance(v, decimal.Decimal):
        return format(v, "f")
    return str(v)


def validar_piso(tope: int, piso: int) -> None:
    """El piso no puede pasar del tope: si pasa, la config se contradice (el piso pediría facturar más
    de lo que el tope permite). En vez de elegir uno en silencio, se detiene antes del dry run."""
    if piso > tope:
        raise SystemExit(
            f"config.toml se contradice: piso_maximum_bytes_billed ({piso:,}) es mayor que "
            f"tope_bytes_por_consulta ({tope:,}). Baja el piso o sube el tope; no se corrió nada."
        )


def correr_una(
    cliente,
    consulta: str,
    tope: int,
    piso: int,
    raiz: Path = RAIZ,
    solo_estimar: bool = False,
    hacer_config: Callable = config_trabajo,
) -> str:
    """Devuelve el estado: 'estimada', 'corrida' o 'detenida_por_tope'."""
    validar_piso(tope, piso)
    ruta_sql = raiz / "sql" / f"{consulta}.sql"
    sql = ruta_sql.read_text(encoding="utf-8")
    huella = formato.huella(ruta_sql)
    ahora = dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")

    seco = cliente.query(sql, job_config=hacer_config(dry_run=True, use_query_cache=False))
    estimados = int(seco.total_bytes_processed or 0)
    print(f"{consulta}: dry run estima {estimados:,} bytes (tope {tope:,})")

    if estimados > tope:
        anotar(raiz, {"consulta": consulta, "estado": "detenida_por_tope", "bytes_estimados": estimados, "fecha": ahora})
        print(f"{consulta}: DETENIDA. La estimación pasa del tope; no se corrió nada.")
        return "detenida_por_tope"
    if solo_estimar:
        anotar(raiz, {"consulta": consulta, "estado": "estimada", "bytes_estimados": estimados, "fecha": ahora})
        return "estimada"

    maximo = min(max(math.ceil(estimados * 1.2), piso), tope)
    trabajo = cliente.query(sql, job_config=hacer_config(maximum_bytes_billed=maximo, use_query_cache=False))
    resultado = trabajo.result()
    encabezado = [c.name for c in resultado.schema]
    datos = [[a_texto(v) for v in fila.values()] for fila in resultado]

    crudo = raiz / "entrada_consola" / f"{consulta}.csv"
    formato.escribir_maquina(crudo, encabezado, datos)
    facturados = int(trabajo.total_bytes_billed or 0)
    normalizar.normalizar(
        raiz, consulta, crudo,
        job_id=trabajo.job_id, bytes_estimados=estimados, bytes_facturados=facturados,
        fecha_corrida=ahora, huella_sql_corrida=huella,
    )
    anotar(raiz, {
        "consulta": consulta, "estado": "corrida", "bytes_estimados": estimados,
        "bytes_facturados": facturados, "maximum_bytes_billed": maximo,
        "job_id": trabajo.job_id, "fecha": ahora,
    })
    print(f"{consulta}: corrida. {len(datos)} filas, {facturados:,} bytes facturados, job {trabajo.job_id}")
    return "corrida"


def main(argv: list[str] | None = None, crear_cliente: Callable = cliente_real, raiz: Path = RAIZ) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("consultas", nargs="*", help="por defecto, todas en orden")
    p.add_argument("--solo-estimar", action="store_true")
    a = p.parse_args(argv)

    config = leer_config(raiz)
    costo = config.get("costo", {})
    tope = int(costo["tope_bytes_por_consulta"])
    piso = int(costo.get("piso_maximum_bytes_billed", 0))
    cliente = crear_cliente(proyecto_facturacion(config, raiz))

    for consulta in a.consultas or ORDEN:
        estado = correr_una(cliente, consulta, tope, piso, raiz, a.solo_estimar)
        if estado == "detenida_por_tope":
            print("Se detiene todo: revisa el tope en config.toml antes de seguir.")
            return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
