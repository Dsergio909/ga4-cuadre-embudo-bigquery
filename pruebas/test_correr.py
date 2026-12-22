"""5. correr.py con un cliente FALSO: nunca se conecta a Google."""
import ast
import csv
import datetime as dt
import re
import shutil
from pathlib import Path

import pytest

import correr

RAIZ = Path(__file__).resolve().parents[1]
CODIFICACIONES = {"utf-8", "utf-8-sig"}


class Campo:
    def __init__(self, name):
        self.name = name


class Fila:
    def __init__(self, valores):
        self._v = valores

    def values(self):
        return self._v


class Resultado(list):
    schema = [Campo("fecha"), Campo("compras"), Campo("ingreso")]


class Trabajo:
    def __init__(self, bytes_procesados, facturados=0):
        self.total_bytes_processed = bytes_procesados
        self.total_bytes_billed = facturados
        self.job_id = "job_falso_1"

    def result(self):
        return Resultado([Fila([dt.date(2020, 11, 1), 3, 12.5])])


class ClienteFalso:
    def __init__(self, estimacion):
        self.estimacion = estimacion
        self.llamadas = []

    def query(self, sql, job_config):
        self.llamadas.append(job_config)
        if job_config["dry_run"]:
            return Trabajo(self.estimacion)
        return Trabajo(None, facturados=self.estimacion)


def config_falsa(**kwargs):
    base = {"dry_run": False, "use_query_cache": True, "maximum_bytes_billed": None}
    base.update(kwargs)
    return base


@pytest.fixture
def repo(tmp_path):
    (tmp_path / "sql").mkdir()
    shutil.copy(RAIZ / "sql" / "02_diario.sql", tmp_path / "sql" / "02_diario.sql")
    return tmp_path


def bitacora(raiz):
    with (raiz / "resultados" / "bitacora_corridas.csv").open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def test_si_pasa_del_tope_no_corre(repo):
    cliente = ClienteFalso(estimacion=5_000)
    estado = correr.correr_una(cliente, "02_diario", tope=1_000, piso=0, raiz=repo, hacer_config=config_falsa)
    assert estado == "detenida_por_tope"
    assert len(cliente.llamadas) == 1 and cliente.llamadas[0]["dry_run"] is True
    assert not (repo / "resultados" / "maquina").exists()
    assert bitacora(repo)[0]["estado"] == "detenida_por_tope"


def test_dry_run_sin_cache_y_maximum_bytes_billed_siempre(repo):
    cliente = ClienteFalso(estimacion=1_000_000)
    estado = correr.correr_una(cliente, "02_diario", tope=10**9, piso=0, raiz=repo, hacer_config=config_falsa)
    assert estado == "corrida"
    seco, real = cliente.llamadas
    assert seco["dry_run"] is True and seco["use_query_cache"] is False
    assert real["dry_run"] is False
    assert real["maximum_bytes_billed"] == 1_200_000


def test_piso_de_maximum_bytes_billed(repo):
    cliente = ClienteFalso(estimacion=0)
    correr.correr_una(cliente, "02_diario", tope=10**9, piso=10_485_760, raiz=repo, hacer_config=config_falsa)
    assert cliente.llamadas[1]["maximum_bytes_billed"] == 10_485_760


def test_maximum_bytes_billed_nunca_pasa_del_tope(repo):
    """Estimación 9 GiB y tope 10 GiB: +20 % daría 10,8 GiB; el máximo se queda en el tope."""
    gib = 1024**3
    cliente = ClienteFalso(estimacion=9 * gib)
    estado = correr.correr_una(cliente, "02_diario", tope=10 * gib, piso=10_485_760, raiz=repo,
                               hacer_config=config_falsa)
    assert estado == "corrida"
    assert cliente.llamadas[1]["maximum_bytes_billed"] == 10 * gib


def test_piso_mayor_que_el_tope_no_corre_nada(repo):
    cliente = ClienteFalso(estimacion=0)
    with pytest.raises(SystemExit):
        correr.correr_una(cliente, "02_diario", tope=1_000, piso=10_485_760, raiz=repo, hacer_config=config_falsa)
    assert cliente.llamadas == []


def test_escribe_bitacora_csv_y_manifiesto(repo):
    cliente = ClienteFalso(estimacion=2_000)
    correr.correr_una(cliente, "02_diario", tope=10**9, piso=0, raiz=repo, hacer_config=config_falsa)
    fila = bitacora(repo)[0]
    assert fila["consulta"] == "02_diario" and fila["job_id"] == "job_falso_1"
    assert fila["bytes_estimados"] == "2000" and fila["bytes_facturados"] == "2000"
    assert (repo / "entrada_consola" / "02_diario.csv").exists()
    assert (repo / "resultados" / "maquina" / "02_diario.csv").read_text(encoding="utf-8").splitlines()[1] == "2020-11-01,3,12.5"
    assert (repo / "resultados" / "manifiesto.json").exists()


def test_proyecto_sale_del_entorno(monkeypatch, tmp_path):
    monkeypatch.setenv(correr.VARIABLE_PROYECTO, "proyecto-de-prueba")
    assert correr.proyecto_facturacion({}, tmp_path) == "proyecto-de-prueba"
    monkeypatch.delenv(correr.VARIABLE_PROYECTO)
    with pytest.raises(SystemExit):
        correr.proyecto_facturacion({"bigquery": {"proyecto_facturacion": ""}}, tmp_path)


def test_ningun_id_de_proyecto_escrito_en_el_codigo():
    """Ningún texto fijo en scripts/ ni en la config de ejemplo parece un ID de proyecto de Google Cloud."""
    patron = re.compile(r"^[a-z][a-z0-9-]{4,28}[a-z0-9]$")
    for archivo in (RAIZ / "scripts").glob("*.py"):
        arbol = ast.parse(archivo.read_text(encoding="utf-8"))
        for nodo in ast.walk(arbol):
            if isinstance(nodo, ast.keyword) and nodo.arg == "project":
                assert not isinstance(nodo.value, ast.Constant), f"{archivo.name}: project= fijo"
            if isinstance(nodo, ast.Constant) and isinstance(nodo.value, str):
                v = nodo.value
                if patron.match(v) and "-" in v and re.search(r"\d", v) and v not in CODIFICACIONES:
                    pytest.fail(f"{archivo.name}: «{v}» parece un ID de proyecto")
    ejemplo = (RAIZ / "config.ejemplo.toml").read_text(encoding="utf-8")
    assert 'proyecto_facturacion = ""' in ejemplo
    assert re.search(r"^GA4_PROYECTO_FACTURACION=\s*$", (RAIZ / ".env.ejemplo").read_text(encoding="utf-8"), re.M)
