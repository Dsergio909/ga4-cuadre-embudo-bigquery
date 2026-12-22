"""revision/revisar_ia_local.py: queda lista, sin correrla (no toca Ollama ni la GPU)."""
import importlib.util
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("revisar_ia_local", RAIZ / "revision" / "revisar_ia_local.py")
rev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rev)


def test_seis_angulos_y_modelo_por_defecto():
    assert list(rev.ANGULOS) == ["sql", "costo", "privacidad", "cifras", "redaccion", "reproducir"]
    assert rev.MODELO == "qwen38-64k:latest"


def test_sin_ollama_no_hace_nada(monkeypatch, capsys):
    monkeypatch.setattr(rev.shutil, "which", lambda _: None)
    assert rev.main([]) == 3
    assert "No se revisa nada" in capsys.readouterr().out
