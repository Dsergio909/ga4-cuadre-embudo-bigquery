"""Pasa el CSV que baja la consola de BigQuery a las dos copias de resultados/ y anota el manifiesto.

  resultados/maquina/<consulta>.csv : UTF-8, coma, punto decimal, fechas ISO (Sheets y el tablero).
  resultados/excel/<consulta>.csv   : formato español para Excel (punto y coma, coma decimal,
                                      fechas dd/mm/aaaa, UTF-8 con BOM).
  resultados/manifiesto.json        : por consulta, huella sha256 del .sql y de los CSV, filas,
                                      job_id, bytes estimados (dry run), bytes facturados y fecha.

Uso (ruta de la consola):
  1. Justo antes de pegar el .sql en la consola, anota su huella:
       python scripts/normalizar.py --huella 02_diario
  2. Después de correr y bajar el CSV, pásala con --huella-sql (es obligatoria). Si el .sql
     cambió entre los dos pasos, falla y no escribe nada:
       python scripts/normalizar.py 02_diario entrada_consola/02_diario.csv --huella-sql <huella> \\
           --job-id <job_id> --bytes-estimados <n> --bytes-facturados <n>

Comprobar que nada quedó viejo (falla si un .sql cambió después de su corrida):
  python scripts/normalizar.py --verificar
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import formato  # noqa: E402

RAIZ = Path(__file__).resolve().parents[1]


class HuellaDistinta(Exception):
    """El .sql cambió después de la corrida: no se mezclan resultados de un SQL viejo."""


def rutas(raiz: Path, consulta: str) -> dict[str, Path]:
    return {
        "sql": raiz / "sql" / f"{consulta}.sql",
        "maquina": raiz / "resultados" / "maquina" / f"{consulta}.csv",
        "excel": raiz / "resultados" / "excel" / f"{consulta}.csv",
        "manifiesto": raiz / "resultados" / "manifiesto.json",
    }


def leer_manifiesto(ruta: Path) -> dict:
    if ruta.exists():
        return json.loads(ruta.read_text(encoding="utf-8"))
    return {}


def normalizar(
    raiz: Path,
    consulta: str,
    csv_entrada: Path,
    job_id: str = "",
    bytes_estimados: int | None = None,
    bytes_facturados: int | None = None,
    fecha_corrida: str | None = None,
    huella_sql_corrida: str | None = None,
) -> dict:
    r = rutas(raiz, consulta)
    if not r["sql"].exists():
        raise FileNotFoundError(f"No existe {r['sql']}")
    huella_sql = formato.huella(r["sql"])
    if huella_sql_corrida and huella_sql_corrida != huella_sql:
        raise HuellaDistinta(
            f"{consulta}: el .sql actual no es el que se corrió. Vuelve a correr la consulta."
        )
    encabezado, datos = formato.leer_csv(csv_entrada)
    if not encabezado:
        raise ValueError(f"{csv_entrada} está vacío")
    formato.escribir_maquina(r["maquina"], encabezado, datos)
    formato.escribir_excel(r["excel"], encabezado, datos)

    manifiesto = leer_manifiesto(r["manifiesto"])
    manifiesto[consulta] = {
        "sql": f"sql/{consulta}.sql",
        "sha256_sql": huella_sql,
        "csv_maquina": f"resultados/maquina/{consulta}.csv",
        "sha256_csv_maquina": formato.huella(r["maquina"]),
        "csv_excel": f"resultados/excel/{consulta}.csv",
        "sha256_csv_excel": formato.huella(r["excel"]),
        "filas": len(datos),
        "job_id": job_id,
        "bytes_estimados": bytes_estimados,
        "bytes_facturados": bytes_facturados,
        "fecha_corrida": fecha_corrida or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    }
    r["manifiesto"].parent.mkdir(parents=True, exist_ok=True)
    r["manifiesto"].write_text(
        json.dumps(manifiesto, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return manifiesto[consulta]


def verificar(raiz: Path) -> list[str]:
    """Devuelve la lista de problemas. Vacía = todo al día."""
    ruta = raiz / "resultados" / "manifiesto.json"
    if not ruta.exists():
        return ["no existe resultados/manifiesto.json: todavía no se ha normalizado ninguna corrida"]
    manifiesto = leer_manifiesto(ruta)
    problemas = []
    for consulta, m in sorted(manifiesto.items()):
        sql = raiz / m["sql"]
        if not sql.exists():
            problemas.append(f"{consulta}: falta {m['sql']}")
        elif formato.huella(sql) != m["sha256_sql"]:
            problemas.append(f"{consulta}: el .sql cambió después de la corrida")
        for clave in ("csv_maquina", "csv_excel"):
            ruta = raiz / m[clave]
            if not ruta.exists():
                problemas.append(f"{consulta}: falta {m[clave]}")
            elif formato.huella(ruta) != m[f"sha256_{clave}"]:
                problemas.append(f"{consulta}: {m[clave]} cambió después de la corrida")
    return problemas


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("consulta", nargs="?", help="nombre del .sql sin extensión, p. ej. 02_diario")
    p.add_argument("csv", nargs="?", type=Path, help="CSV bajado de la consola")
    p.add_argument("--job-id", default="")
    p.add_argument("--bytes-estimados", type=int)
    p.add_argument("--bytes-facturados", type=int)
    p.add_argument("--fecha-corrida")
    p.add_argument("--huella-sql", help="sha256 del SQL que se corrió (obligatoria; correr.py la pasa sola)")
    p.add_argument("--huella", metavar="CONSULTA", help="solo imprime la huella actual de sql/CONSULTA.sql")
    p.add_argument("--verificar", action="store_true", help="solo revisa las huellas del manifiesto")
    a = p.parse_args(argv)

    if a.huella:
        print(formato.huella(rutas(RAIZ, a.huella)["sql"]))
        return 0

    if a.verificar:
        problemas = verificar(RAIZ)
        for x in problemas:
            print("PROBLEMA:", x)
        print("Manifiesto al día." if not problemas else f"{len(problemas)} problema(s).")
        return 1 if problemas else 0
    if not a.consulta or not a.csv:
        p.error("faltan la consulta y el CSV (o usa --verificar)")
    if not a.huella_sql:
        p.error("falta --huella-sql: la huella del .sql que pegaste en la consola (sale de --huella)")
    try:
        m = normalizar(RAIZ, a.consulta, a.csv, a.job_id, a.bytes_estimados, a.bytes_facturados,
                       a.fecha_corrida, a.huella_sql)
    except HuellaDistinta as e:
        print("ERROR:", e)
        return 1
    print(f"{a.consulta}: {m['filas']} filas -> {m['csv_maquina']} y {m['csv_excel']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
