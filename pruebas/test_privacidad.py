"""Nada personal ni secreto en los archivos del repo."""
import csv
import io
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
# .env y config.toml: locales, fuera de git, y pueden tener datos reales; lo que se busca es lo que va al repo.
IGNORAR = {".venv", ".git", "__pycache__", ".pytest_cache", "entrada_consola", "_privado", "ia_local",
           ".env", "config.toml"}
PATRONES = [
    (r"[A-Za-z0-9._%+-]+@gmail\.com", "correo de Gmail"),
    (r"AIza[0-9A-Za-z_-]{35}", "clave de API de Google"),
    (r"-----BEGIN [A-Z ]*PRIVATE KEY-----", "llave privada"),
    (r'"type":\s*"service_account"', "cuenta de servicio"),
    (r"[A-Za-z]:\\Users\\", "ruta de usuario de Windows"),
    (r"G:\\", "ruta de Google Drive"),
    (r"\b(?:\+?57\s?)?3\d{2}\s?\d{3}\s?\d{4}\b", "teléfono celular"),
]
# Columnas numéricas conocidas que el patrón de celular confunde: el tamaño en bytes de la muestra
# (10 dígitos que empiezan por 3). Se saltan por NOMBRE de columna y solo en ese archivo de resultados/;
# el mismo número en cualquier otra columna o archivo sí se revisa.
COLUMNAS_NUMERICAS_CONOCIDAS = {"00_perfil.csv": {"bytes_en_rango", "bytes_dataset"}}


def archivos():
    for p in RAIZ.rglob("*"):
        if p.is_file() and not (set(p.relative_to(RAIZ).parts) & IGNORAR) and p.suffix.lower() not in {".png", ".woff2", ".pdf"}:
            yield p


def texto_a_revisar(ruta: Path, texto: str) -> str:
    """El texto del archivo, con las celdas de las columnas numéricas conocidas vacías.
    Solo cambia algo en resultados/**/00_perfil.csv (coma o punto y coma)."""
    columnas = COLUMNAS_NUMERICAS_CONOCIDAS.get(ruta.name)
    if not columnas or "resultados" not in ruta.parts:
        return texto
    separador = ";" if texto.split("\n", 1)[0].count(";") > texto.split("\n", 1)[0].count(",") else ","
    filas = list(csv.reader(io.StringIO(texto), delimiter=separador))
    if not filas:
        return texto
    saltar = {i for i, c in enumerate(filas[0]) if c.strip().lstrip("\ufeff") in columnas}
    salida = io.StringIO()
    escritor = csv.writer(salida, delimiter=separador, lineterminator="\n")
    escritor.writerow(filas[0])
    for fila in filas[1:]:
        escritor.writerow(["" if i in saltar else v for i, v in enumerate(fila)])
    return salida.getvalue()


def hallazgos_en(ruta: Path, texto: str) -> list[str]:
    revisar = texto_a_revisar(ruta, texto)
    return [que for patron, que in PATRONES if re.search(patron, revisar)]


def test_sin_datos_personales_ni_claves():
    hallazgos = []
    for p in archivos():
        if p.name == "test_privacidad.py":
            continue
        texto = p.read_text(encoding="utf-8", errors="ignore")
        hallazgos += [f"{p.relative_to(RAIZ)}: {que}" for que in hallazgos_en(p, texto)]
    assert hallazgos == []


def test_el_celular_salta_pero_no_los_bytes_del_perfil():
    """Los bytes de 00_perfil no son un celular; un celular (ficticio) en cualquier otra columna sí salta,
    también dentro del mismo archivo, y el mismo número de bytes fuera de sus dos columnas también."""
    perfil = Path("resultados") / "maquina" / "00_perfil.csv"
    encabezado = "tablas_dataset,filas_en_rango,bytes_en_rango,bytes_dataset\n"
    assert hallazgos_en(perfil, encabezado + "92,4295584,3583657854,3583657854\n") == []
    # El de formato Excel, con punto y coma
    assert hallazgos_en(Path("resultados") / "excel" / "00_perfil.csv",
                        encabezado.replace(",", ";") + "92;4295584;3583657854;3583657854\n") == []
    # Un celular ficticio en otra columna del mismo archivo
    assert "teléfono celular" in hallazgos_en(perfil, encabezado + "92,300 000 0000,3583657854,3583657854\n")
    # El mismo número de bytes en una columna que no es de bytes
    assert "teléfono celular" in hallazgos_en(perfil, encabezado + "92,3583657854,1,1\n")
    # Las mismas columnas en otro archivo no se saltan
    assert "teléfono celular" in hallazgos_en(Path("resultados") / "maquina" / "06_fuentes.csv",
                                              encabezado + "92,1,3583657854,1\n")
    assert "teléfono celular" in hallazgos_en(Path("docs") / "notas.md", "Llamar al 300 000 0000")


def test_no_abre_los_archivos_locales_con_claves():
    """.env y config.toml no van a git (.gitignore) y pueden tener datos reales: la búsqueda no los abre."""
    assert not [p for p in archivos() if p.name in {".env", "config.toml"}]
