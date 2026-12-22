"""Genera docs/maqueta_tablero.html: maqueta estática del tablero con los datos FICTICIOS de prueba.

Lee pruebas_sql/esperado/*.csv (los mismos números que prueban el SQL) y arma las 3 páginas
del tablero con el estilo «Libro de cuadre». Es el piloto del estilo para aprobar antes de
armar el tablero real en Data Studio. No es el tablero.

Uso: python scripts/generar_maqueta.py
"""
from __future__ import annotations

import csv
import datetime as dt
import html
import sys
from collections import defaultdict
from pathlib import Path

import recortar_detalle

RAIZ = Path(__file__).resolve().parents[1]
ESPERADO = RAIZ / "pruebas_sql" / "esperado"
SALIDA = RAIZ / "docs" / "maqueta_tablero.html"

PIE = ("Fuente: muestra pública y ofuscada de GA4 (Google Merchandise Store), nov-2020 a ene-2021. "
       "No describe la tienda real.")
ETIQUETA = "MAQUETA · DATOS FICTICIOS DE PRUEBA"
# Pie de la maqueta: el letrero va en cada página, para que un recorte no parezca datos de GA4
PIE_MAQUETA = f"{ETIQUETA}: los números salen de pruebas_sql/esperado/. En el tablero real este pie dirá: «{PIE}»"
INICIO, FIN = dt.date(2020, 11, 1), dt.date(2021, 1, 31)


def leer(nombre: str) -> list[dict]:
    with (ESPERADO / f"{nombre}.csv").open(encoding="utf-8", newline="") as f:
        return [{k: v for k, v in fila.items() if k != "por_que"} for fila in csv.DictReader(f)]


def num(v: str, decimales: int = 2) -> str:
    """Formato español: miles con punto, decimales con coma, siempre los mismos decimales."""
    if v in ("", None):
        return ""
    x = float(v)
    texto = f"{x:,.{decimales}f}"
    return texto.replace(",", "§").replace(".", ",").replace("§", ".")


def fecha(v: str) -> str:
    return f"{v[8:10]}/{v[5:7]}/{v[0:4]}" if v else ""


def e(t) -> str:
    return html.escape(str(t))


def pagina_cuadre() -> str:
    filas = leer("04_cuadre")
    resumen = [f for f in filas if f["tipo_fila"] == "resumen"]
    total = next(f for f in filas if f["tipo_fila"] == "total")
    encabezado = list(filas[0])
    contadas = recortar_detalle.contar(encabezado, [[f[c] for c in encabezado] for f in filas])

    def fila_resumen(f):
        mala = f["categoria"] != "cuadra" and float(f["transacciones"]) > 0
        clase = ' class="no-cuadra"' if mala else ""
        estado = "no cuadra" if mala else ("cuadra" if f["categoria"] == "cuadra" else "")
        return (f"<tr{clase}><td>{e(f['categoria'])}</td><td>{e(estado)}</td>"
                f"<td class=n>{num(f['transacciones'], 0)}</td><td class=n>{num(f['ingreso_compra'])}</td>"
                f"<td class=n>{num(f['ingreso_items'])}</td><td class=n>{num(f['diferencia'])}</td></tr>")

    cuerpo_resumen = "\n".join(fila_resumen(f) for f in resumen)
    cuerpo_detalle = "\n".join(
        f"<tr><td>{e(categoria)}</td><td class=n>{num(dif)}</td><td class=n>{num(compras, 0)}</td>"
        f"<td class=n>{num(mayor, 0)}</td><td class=n>{num(menor, 0)}</td></tr>"
        for categoria, dif, compras, mayor, menor in contadas
    )
    return f"""
<section class="pagina">
  <p class="num-pagina">1 de 3 · Cuadre · {ETIQUETA}</p>
  <h1>¿Por qué no cuadran los dos ingresos?</h1>
  <p class="nota">Ingreso por compra (<code>purchase_revenue</code>) contra ingreso por producto
  (<code>item_revenue_in_usd</code>). Cada compra cae en una sola categoría. Tolerancia: 0,01 USD.</p>
  <div class="rejilla">
    <div class="col-8">
      <h2>Compras por categoría</h2>
      <table>
        <thead><tr><th>Categoría</th><th>Estado</th><th class=n>Compras</th><th class=n>Ingreso por compra</th>
        <th class=n>Ingreso por producto</th><th class=n>Diferencia</th></tr></thead>
        <tbody>{cuerpo_resumen}</tbody>
        <tfoot><tr><td>Total</td><td></td><td class=n>{num(total['transacciones'], 0)}</td>
        <td class=n>{num(total['ingreso_compra'])}</td><td class=n>{num(total['ingreso_items'])}</td>
        <td class=n>{num(total['diferencia'])}</td></tr></tfoot>
      </table>
    </div>
    <div class="col-4">
      <h2>Diferencia total</h2>
      <p class="cifra">{num(total['diferencia'])} <span>USD</span></p>
      <p class="nota">Ingreso por compra menos ingreso por producto, todas las compras del rango.</p>
    </div>
  </div>
  <h2>Compras que no cuadran, por tamaño de la diferencia</h2>
  <table>
    <thead><tr><th>Categoría</th><th class=n>Diferencia (USD, sin signo)</th><th class=n>Compras</th>
    <th class=n>La compra dice más</th><th class=n>La compra dice menos</th></tr></thead>
    <tbody>{cuerpo_detalle}</tbody>
  </table>
  <p class="pie">{e(PIE_MAQUETA)}</p>
</section>"""


def barras(filas: list[dict]) -> str:
    base = max(float(f["sesiones"]) for f in filas) or 1
    salida = []
    for f in filas:
        ancho = 100 * float(f["sesiones"]) / base
        salida.append(
            f"<div class=barra-fila><span class=barra-paso>{f['paso_orden']}. {e(f['paso'])}</span>"
            f"<span class=barra-pista><span class=barra style=\"width:{ancho:.1f}%\"></span></span>"
            f"<span class=n>{num(f['sesiones'], 0)}</span>"
            f"<span class=n>{num(f['pct_del_inicio'])} %</span></div>"
        )
    return "\n".join(salida)


def pagina_embudo() -> str:
    filas = leer("03_embudo")
    total = [f for f in filas if f["corte"] == "total"]
    por_disp = defaultdict(list)
    for f in filas:
        if f["corte"] == "dispositivo":
            por_disp[f["valor"]].append(f)
    paises = defaultdict(dict)
    for f in filas:
        if f["corte"] == "pais":
            paises[f["valor"]][int(f["paso_orden"])] = f

    caidas = "\n".join(
        "<tr><td>" + e(d) + "</td>" + "".join(
            f"<td class=n>{num(p['pct_del_anterior']) if p['pct_del_anterior'] else ''}</td>" for p in sorted(v, key=lambda x: int(x['paso_orden']))[1:]
        ) + "</tr>"
        for d, v in sorted(por_disp.items())
    )
    filas_pais = "\n".join(
        f"<tr><td>{e(p)}</td>" + "".join(f"<td class=n>{num(v[k]['sesiones'], 0)}</td>" for k in range(1, 8))
        + f"<td class=n>{num(v[7]['pct_del_inicio'])}</td></tr>"
        for p, v in sorted(paises.items(), key=lambda x: -float(x[1][1]["sesiones"]))
    )
    pasos_cortos = ["view_item", "Carrito", "Pago inic.", "Envío", "Medio pago", "Compra"]
    return f"""
<section class="pagina">
  <p class="num-pagina">2 de 3 · Embudo · {ETIQUETA}</p>
  <h1>¿En qué paso del embudo se cae la compra?</h1>
  <p class="nota">Embudo ordenado por sesión: un paso cuenta solo si el anterior pasó antes.
  Una sesión que paga sin pasar por el carrito se queda en «view_item».</p>
  <h2>Sesiones por paso, todo el rango</h2>
  <div class="barras">
    <div class="barra-fila encabezado"><span>Paso</span><span></span><span class=n>Sesiones</span><span class=n>% del inicio</span></div>
    {barras(total)}
  </div>
  <div class="rejilla">
    <div class="col-6">
      <h2>Por dispositivo: % que pasa del paso anterior</h2>
      <table>
        <thead><tr><th>Dispositivo</th>{''.join(f'<th class=n>{p}</th>' for p in pasos_cortos)}</tr></thead>
        <tbody>{caidas}</tbody>
      </table>
    </div>
    <div class="col-6">
      <h2>Por país: sesiones en cada paso</h2>
      <table>
        <thead><tr><th>País</th>{''.join(f'<th class=n>{i}</th>' for i in range(1, 8))}<th class=n>% compra</th></tr></thead>
        <tbody>{filas_pais}</tbody>
      </table>
    </div>
  </div>
  <p class="pie">{e(PIE_MAQUETA)}</p>
</section>"""


def serie_svg(diario: list[dict]) -> str:
    # Todos los días del rango, a escala de calendario. Un día sin compras vale 0 (igual que en
    # 02_diario.sql); si no, la línea uniría días lejanos como si hubiera datos en el medio.
    ingreso_dia = defaultdict(float)
    for f in diario:
        ingreso_dia[dt.date.fromisoformat(f["fecha"])] += float(f["ingreso"])
    dias = [INICIO + dt.timedelta(days=k) for k in range((FIN - INICIO).days + 1)]
    serie = [ingreso_dia[d] for d in dias]
    # Media móvil de 7 días con la misma regla del SQL: desde el 07/11/2020
    media = [(k, sum(serie[k - 6:k + 1]) / 7) for k in range(6, len(dias))]
    ancho, alto, izq, abajo = 1120, 220, 56, 28
    maximo = max(serie) or 1
    paso = (ancho - izq - 60) / (FIN - INICIO).days

    def xy(d, v):
        k = (dt.date.fromisoformat(d) - INICIO).days if isinstance(d, str) else d
        return izq + k * paso, alto - abajo - (alto - abajo - 16) * v / maximo

    puntos_ingreso = " ".join(f"{x:.1f},{y:.1f}" for k, v in enumerate(serie) for x, y in [xy(k, v)])
    puntos_media = " ".join(f"{x:.1f},{y:.1f}" for k, v in media for x, y in [xy(k, v)])
    ejes = []
    for k in range(0, 5):
        v = maximo * k / 4
        _, y = xy(0, v)
        ejes.append(f'<line x1="{izq}" x2="{ancho - 20}" y1="{y:.1f}" y2="{y:.1f}" class="rejilla-svg"/>'
                    f'<text x="{izq - 8}" y="{y + 4:.1f}" text-anchor="end">{num(str(v))}</text>')
    meses = ["2020-11-01", "2020-12-01", "2021-01-01", "2021-01-31"]
    etiquetas = "".join(
        f'<line x1="{xy(d, 0)[0]:.1f}" x2="{xy(d, 0)[0]:.1f}" y1="{alto - abajo}" y2="{alto - abajo + 4}" class="rejilla-svg"/>'
        f'<text x="{xy(d, 0)[0]:.1f}" y="{alto - 8}" text-anchor="middle">{fecha(d)}</text>' for d in meses
    )
    return f"""<svg viewBox="0 0 {ancho} {alto}" width="100%" role="img" aria-label="Ingreso diario y media móvil de 7 días">
  {''.join(ejes)}
  <polyline points="{puntos_media}" class="linea-gris"/>
  <polyline points="{puntos_ingreso}" class="linea-principal"/>
  {etiquetas}
</svg>"""


def pagina_productos() -> str:
    productos = leer("05_productos")
    diario = leer("02_diario")
    fuentes = leer("06_fuentes")
    filas_fuentes = "\n".join(
        f"<tr><td>{e(f['fuente_adquisicion'])}</td><td>{e(f['medio_adquisicion'])}</td>"
        f"<td class=n>{num(f['usuarios'], 0)}</td><td class=n>{num(f['sesiones'], 0)}</td>"
        f"<td class=n>{num(f['compras'], 0)}</td><td class=n>{num(f['ingreso'])}</td></tr>"
        for f in fuentes
    )
    filas = "\n".join(
        f"<tr><td>{e(p['item_ids_distintos'])}</td><td>{e(p['item_name'])}</td><td class=n>{num(p['sesiones_en_pantalla'], 0)}</td>"
        f"<td class=n>{num(p['sesiones_carrito'], 0)}</td><td class=n>{num(p['sesiones_compra'], 0)}</td>"
        f"<td class=n>{num(p['pct_pantalla_a_carrito'])}</td><td class=n>{num(p['pct_pantalla_a_compra'])}</td></tr>"
        for p in productos
    )
    return f"""
<section class="pagina">
  <p class="num-pagina">3 de 3 · Productos y día a día · {ETIQUETA}</p>
  <h1>¿Qué productos salen mucho en pantalla y se compran poco?</h1>
  <p class="nota">Sesiones en que cada producto salió en pantalla, se agregó al carrito y se compró.
  Los % son sobre las de pantalla.</p>
  <table>
    <thead><tr><th>Ids juntados</th><th>Producto</th><th class=n>Sesiones en pantalla</th><th class=n>Con carrito</th>
    <th class=n>Con compra</th><th class=n>% de pantalla a carrito</th><th class=n>% de pantalla a compra</th></tr></thead>
    <tbody>{filas}</tbody>
  </table>
  <h2>Ingreso por día y media móvil de 7 días (USD)</h2>
  <p class="leyenda"><span class="muestra principal"></span>Ingreso del día
  <span class="muestra gris"></span>Media móvil de 7 días (desde el 07/11/2020)</p>
  {serie_svg(diario)}
  <h2>Ingreso y sesiones por fuente y medio con que llegó el usuario la primera vez</h2>
  <p class="nota">En el export de GA4, <code>traffic_source</code> es la fuente de la primera visita del usuario,
  no la de cada sesión ni la de cada compra.</p>
  <table>
    <thead><tr><th>Fuente</th><th>Medio</th><th class=n>Usuarios</th><th class=n>Sesiones</th>
    <th class=n>Compras</th><th class=n>Ingreso (USD)</th></tr></thead>
    <tbody>{filas_fuentes}</tbody>
  </table>
  <p class="pie">{e(PIE_MAQUETA)}</p>
</section>"""


ESTILO = """
@font-face { font-family: 'Work Sans'; src: url('../fuentes/WorkSans-SemiBold.woff2') format('woff2'); font-weight: 600; }
@font-face { font-family: 'Roboto'; src: url('../fuentes/Roboto-Regular.woff2') format('woff2'); font-weight: 400; }
@font-face { font-family: 'Roboto'; src: url('../fuentes/Roboto-Medium.woff2') format('woff2'); font-weight: 500; }
:root { --texto: #2b2d31; --borde: #d9dbe0; --acento: #5b3a6e; --gris: #8a8f98; --rojo: #b3261e; }
* { box-sizing: border-box; }
body { margin: 0; background: #ffffff; color: var(--texto); font: 14px/1.45 'Roboto', Arial, sans-serif; }
.etiqueta { border: 1px solid var(--texto); margin: 16px 40px 0; padding: 10px 14px; font: 500 16px 'Roboto', Arial, sans-serif;
  letter-spacing: .04em; }
.pagina { width: 1280px; padding: 32px 40px 24px; border-bottom: 1px solid var(--borde); }
.num-pagina { margin: 0 0 4px; color: var(--gris); font-size: 12px; }
h1 { margin: 0 0 6px; font: 600 26px/1.2 'Work Sans', Arial, sans-serif; color: var(--acento); }
h2 { margin: 24px 0 8px; font: 600 15px 'Work Sans', Arial, sans-serif; }
.nota { margin: 0 0 12px; color: var(--texto); max-width: 760px; }
code { font: 13px 'Roboto Mono', Consolas, monospace; }
.rejilla { display: grid; grid-template-columns: repeat(12, 1fr); column-gap: 24px; }
.col-8 { grid-column: span 8; } .col-4 { grid-column: span 4; } .col-6 { grid-column: span 6; }
table { width: 100%; border-collapse: collapse; font-variant-numeric: tabular-nums; }
th, td { border: 1px solid var(--borde); padding: 6px 10px; text-align: left; vertical-align: top; }
th { font-weight: 500; }
.n { text-align: right; font-variant-numeric: tabular-nums; }
tfoot td { font-weight: 500; }
tr.no-cuadra td { color: var(--rojo); }
.cifra { margin: 4px 0 6px; font: 500 32px 'Roboto', Arial, sans-serif; font-variant-numeric: tabular-nums; }
.cifra span { font-size: 14px; color: var(--gris); }
.barras { border: 1px solid var(--borde); }
.barra-fila { display: grid; grid-template-columns: 220px 1fr 90px 110px; column-gap: 12px; align-items: center;
  padding: 6px 10px; border-top: 1px solid var(--borde); }
.barra-fila.encabezado { border-top: 0; font-weight: 500; }
.barra-pista { height: 16px; }
.barra { display: block; height: 16px; background: var(--acento); }
.leyenda { margin: 0 0 6px; }
.muestra { display: inline-block; width: 18px; height: 3px; vertical-align: middle; margin: 0 6px 0 0; }
.muestra.gris { background: var(--gris); margin-left: 18px; } .muestra.principal { background: var(--acento); }
svg text { font: 11px 'Roboto', Arial, sans-serif; fill: var(--texto); }
.rejilla-svg { stroke: var(--borde); stroke-width: 1; }
.linea-principal { fill: none; stroke: var(--acento); stroke-width: 1.5; }
.linea-gris { fill: none; stroke: var(--gris); stroke-width: 2; }
.pie { margin: 24px 0 0; padding-top: 8px; border-top: 1px solid var(--borde); color: var(--gris); font-size: 12px; }
"""


def main() -> int:
    contenido = f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<title>Maqueta del tablero · datos ficticios</title>
<style>{ESTILO}</style>
</head>
<body>
<p class="etiqueta">{ETIQUETA}. Los números salen de pruebas_sql/esperado/, no de la muestra de GA4.</p>
{pagina_cuadre()}
{pagina_embudo()}
{pagina_productos()}
</body>
</html>
"""
    SALIDA.write_text(contenido, encoding="utf-8", newline="\n")
    print("escrito", SALIDA.relative_to(RAIZ))
    return 0


if __name__ == "__main__":
    sys.exit(main())
