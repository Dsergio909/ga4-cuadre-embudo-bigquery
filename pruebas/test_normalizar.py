"""4. normalizar.py: formato español de ida y vuelta, BOM y huellas del manifiesto."""
import json
import shutil
from pathlib import Path

import pytest

import formato
import normalizar

RAIZ = Path(__file__).resolve().parents[1]

CSV_CONSOLA = (
    "fecha,dispositivo,nombre,ingreso,compras\n"
    "2020-11-01,desktop,\"Camiseta; talla M, azul\",1234.5,3\n"
    "2021-01-31,(sin dato),Café con tilde ñandú,0.25,0\n"
    "2020-12-15,tablet,,1.2E3,\n"
)


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "sql").mkdir()
    shutil.copy(RAIZ / "sql" / "02_diario.sql", tmp_path / "sql" / "02_diario.sql")
    entrada = tmp_path / "entrada_consola" / "02_diario.csv"
    entrada.parent.mkdir()
    entrada.write_text(CSV_CONSOLA, encoding="utf-8")
    return tmp_path, entrada


def test_escribe_las_dos_copias(repo):
    raiz, entrada = repo
    m = normalizar.normalizar(raiz, "02_diario", entrada, job_id="job_prueba", bytes_estimados=100, bytes_facturados=120)
    maquina = (raiz / "resultados" / "maquina" / "02_diario.csv").read_bytes()
    excel = (raiz / "resultados" / "excel" / "02_diario.csv").read_bytes()
    assert not maquina.startswith(b"\xef\xbb\xbf")
    assert excel.startswith(b"\xef\xbb\xbf"), "la copia de Excel lleva BOM"
    texto_excel = excel.decode("utf-8-sig")
    assert texto_excel.splitlines()[0] == "fecha;dispositivo;nombre;ingreso;compras"
    assert "01/11/2020;desktop;\"Camiseta; talla M, azul\";1234,5;3" in texto_excel
    assert "31/01/2021;(sin dato);Café con tilde ñandú;0,25;0" in texto_excel
    assert "15/12/2020;tablet;;1200;" in texto_excel
    assert m["filas"] == 3 and m["job_id"] == "job_prueba"


def test_ida_y_vuelta(repo):
    raiz, entrada = repo
    normalizar.normalizar(raiz, "02_diario", entrada)
    enc_m, datos_m = formato.leer_csv(raiz / "resultados" / "maquina" / "02_diario.csv")
    enc_e, datos_e = formato.leer_csv(raiz / "resultados" / "excel" / "02_diario.csv")
    assert enc_m == enc_e
    # 1.2E3 se escribe sin exponente en Excel; se compara como número
    for fm, fe in zip(datos_m, datos_e):
        for a, b in zip(fm, fe):
            try:
                assert float(a) == float(b)
            except ValueError:
                assert a == b


def test_acepta_csv_guardado_por_excel_en_espanol(tmp_path):
    ruta = tmp_path / "x.csv"
    ruta.write_text("\ufefffecha;valor;texto\n01/11/2020;1.234,56;\"a; b\"\n", encoding="utf-8")
    enc, datos = formato.leer_csv(ruta)
    assert enc == ["fecha", "valor", "texto"]
    assert datos == [["2020-11-01", "1234.56", "a; b"]]


def test_acepta_csv_ansi_de_excel_en_windows(tmp_path):
    """«CSV (delimitado por comas)» de Excel en español: punto y coma y ANSI (cp1252), sin BOM."""
    ruta = tmp_path / "x.csv"
    ruta.write_bytes("orden;detalle;pct\n3;device.category vacío;3,85\n".encode("cp1252"))
    enc, datos = formato.leer_csv(ruta)
    assert enc == ["orden", "detalle", "pct"]
    assert datos == [["3", "device.category vacío", "3.85"]]


def test_una_sola_columna_en_espanol_no_se_parte(tmp_path):
    ruta = tmp_path / "x.csv"
    ruta.write_text("ingreso\n1,5\n2,25\n", encoding="utf-8")
    assert formato.leer_csv(ruta) == (["ingreso"], [["1.5"], ["2.25"]])


def test_formato_maquina_con_bom_no_se_toma_por_espanol(tmp_path):
    ruta = tmp_path / "x.csv"
    ruta.write_text("\ufeffid,valor\nA,1.250\n", encoding="utf-8")
    assert formato.leer_csv(ruta) == (["id", "valor"], [["A", "1.250"]])


def test_manifiesto_tiene_huellas(repo):
    raiz, entrada = repo
    normalizar.normalizar(raiz, "02_diario", entrada, job_id="j1", bytes_estimados=10, bytes_facturados=12,
                          fecha_corrida="2026-12-12T00:00:00+00:00")
    m = json.loads((raiz / "resultados" / "manifiesto.json").read_text(encoding="utf-8"))["02_diario"]
    assert m["sha256_sql"] == formato.huella(raiz / "sql" / "02_diario.sql")
    assert m["sha256_csv_maquina"] == formato.huella(raiz / "resultados" / "maquina" / "02_diario.csv")
    assert m["sha256_csv_excel"] == formato.huella(raiz / "resultados" / "excel" / "02_diario.csv")
    for clave in ("filas", "job_id", "bytes_estimados", "bytes_facturados", "fecha_corrida"):
        assert clave in m
    assert normalizar.verificar(raiz) == []


def test_falla_si_el_sql_cambio_despues_de_la_corrida(repo):
    raiz, entrada = repo
    normalizar.normalizar(raiz, "02_diario", entrada)
    sql = raiz / "sql" / "02_diario.sql"
    sql.write_text(sql.read_text(encoding="utf-8") + "\n-- cambio\n", encoding="utf-8")
    problemas = normalizar.verificar(raiz)
    assert any("cambió después de la corrida" in p for p in problemas)


def test_falla_si_se_normaliza_con_huella_vieja(repo):
    raiz, entrada = repo
    with pytest.raises(normalizar.HuellaDistinta):
        normalizar.normalizar(raiz, "02_diario", entrada, huella_sql_corrida="0" * 64)


def test_verificar_detecta_un_csv_cambiado(repo):
    raiz, entrada = repo
    normalizar.normalizar(raiz, "02_diario", entrada)
    maquina = raiz / "resultados" / "maquina" / "02_diario.csv"
    maquina.write_text(maquina.read_text(encoding="utf-8").replace("1234.5", "1234.6"), encoding="utf-8")
    assert any("02_diario.csv cambió después de la corrida" in p for p in normalizar.verificar(raiz))


def test_por_consola_la_huella_es_obligatoria_y_detecta_un_sql_editado(repo, monkeypatch, capsys):
    """Ruta de la consola: se anota la huella antes de pegar; si el .sql se edita después, falla."""
    raiz, entrada = repo
    monkeypatch.setattr(normalizar, "RAIZ", raiz)
    with pytest.raises(SystemExit):
        normalizar.main(["02_diario", str(entrada), "--job-id", "x"])
    assert normalizar.main(["--huella", "02_diario"]) == 0
    huella = capsys.readouterr().out.strip()
    sql = raiz / "sql" / "02_diario.sql"
    sql.write_text(sql.read_text(encoding="utf-8") + "\n-- editado después de pegarlo\n", encoding="utf-8")
    assert normalizar.main(["02_diario", str(entrada), "--huella-sql", huella, "--job-id", "x"]) == 1
    assert not (raiz / "resultados" / "manifiesto.json").exists()


def test_huella_no_cambia_con_saltos_de_windows(tmp_path):
    a, b = tmp_path / "a.sql", tmp_path / "b.sql"
    a.write_bytes(b"SELECT 1\nFROM x\n")
    b.write_bytes(b"SELECT 1\r\nFROM x\r\n")
    assert formato.huella(a) == formato.huella(b)


def test_bom_repetido_al_inicio_no_se_pega_al_encabezado(tmp_path):
    """Dos BOM al inicio se quitan los dos; un U+FEFF dentro de un valor se deja."""
    ruta = tmp_path / "doble.csv"
    ruta.write_bytes(("\ufeff\ufefffecha;nombre\n01/11/2020;a\ufeffb\n").encode("utf-8"))
    encabezado, datos = formato.leer_csv(ruta)
    assert encabezado == ["fecha", "nombre"]
    assert datos == [["2020-11-01", "a\ufeffb"]]


def test_sin_caracteres_invisibles_en_el_codigo():
    """Un BOM o un espacio duro escrito tal cual en el código no se ve (y se lee como «»):
    van escritos como \\ufeff o \\xa0."""
    invisibles = {"\ufeff", "\xa0", "\u200b", "\u202f"}
    for carpeta in ("scripts", "pruebas", "revision"):
        for archivo in (RAIZ / carpeta).glob("*.py"):
            for n, linea in enumerate(archivo.read_text(encoding="utf-8").splitlines(), 1):
                assert not invisibles & set(linea), f"{archivo.name}:{n} tiene un carácter invisible"


def test_verificar_sin_manifiesto_no_dice_al_dia(tmp_path):
    """Sin resultados/manifiesto.json no se ha corrido nada: --verificar no puede decir «Manifiesto al día»."""
    assert normalizar.verificar(tmp_path)
    assert normalizar.main(["--verificar"]) == 1 or (RAIZ / "resultados" / "manifiesto.json").exists()
