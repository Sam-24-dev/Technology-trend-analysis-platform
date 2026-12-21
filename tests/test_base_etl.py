import pandas as pd
import pytest
import hashlib
import stat
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import base_etl
from base_etl import BaseETL
from exceptions import ETLExtractionError, ETLValidationError


class DummyETL(BaseETL):
    def __init__(self, steps):
        super().__init__("dummy")
        self._steps = steps

    def definir_pasos(self):
        return self._steps


def _configure_write_flags(monkeypatch, *, legacy=True, latest=False, history=False):
    monkeypatch.setattr(base_etl, "WRITE_LEGACY_CSV", legacy)
    monkeypatch.setattr(base_etl, "WRITE_LATEST_CSV", latest)
    monkeypatch.setattr(base_etl, "WRITE_HISTORY_CSV", history)


def test_ejecutar_continues_after_non_critical_extraction_error(monkeypatch):
    called = {"step2": False}

    def step1():
        raise ETLExtractionError("fallo no critico", critical=False)

    def step2():
        called["step2"] = True

    etl = DummyETL([("Paso 1", step1), ("Paso 2", step2)])
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)

    etl.ejecutar()

    assert called["step2"] is True


def test_ejecutar_stops_on_critical_extraction_error(monkeypatch):
    def step1():
        raise ETLExtractionError("fallo critico", critical=True)

    etl = DummyETL([("Paso 1", step1)])
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)

    with pytest.raises(SystemExit) as exc:
        etl.ejecutar()

    assert exc.value.code == 1


def test_ejecutar_continues_after_validation_error(monkeypatch):
    called = {"step2": False}

    def step1():
        raise ETLValidationError("validacion")

    def step2():
        called["step2"] = True

    etl = DummyETL([("Paso 1", step1), ("Paso 2", step2)])
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)

    etl.ejecutar()

    assert called["step2"] is True


@pytest.mark.parametrize("error", [ETLExtractionError("partial"), ETLValidationError("invalid"),
                                  RuntimeError("unexpected")])
def test_strict_recovery_stops_after_any_failed_step(monkeypatch, error):
    called = []
    def fail():
        raise error
    etl = DummyETL([("failed", fail), ("next", lambda: called.append(True))])
    etl.strict_recovery = True
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)
    with pytest.raises(SystemExit) as exc:
        etl.ejecutar()
    assert exc.value.code == 1
    assert not called


def test_strict_source_evidence_binds_actual_writes_and_rejects_mutation(tmp_path, monkeypatch):
    outputs = {
        "so_volumen": ("so_volumen_preguntas", pd.DataFrame({"lenguaje": ["Python"], "preguntas_nuevas_2025": [1]})),
        "so_aceptacion": ("so_tasa_aceptacion", pd.DataFrame({"tecnologia": ["React"], "total_preguntas": [1],
            "respuestas_aceptadas": [1], "tasa_aceptacion_pct": [100.0]})),
        "so_tendencias": ("so_tendencias_mensuales", pd.DataFrame({"mes": ["2026-12"], "python": [1],
            "javascript": [1], "typescript": [1]})),
    }
    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {key: tmp_path / (name + ".csv")
                                                     for key, (name, _) in outputs.items()})
    monkeypatch.setattr(base_etl, "get_latest_output_path", lambda key: tmp_path / (outputs[key][0] + ".csv"))
    monkeypatch.setattr(base_etl, "DATOS_LATEST_DIR", tmp_path)
    _configure_write_flags(monkeypatch, legacy=False, latest=True, history=False)
    etl = DummyETL([])
    etl.nombre = "stackoverflow"
    etl.strict_recovery = True
    etl._steps = [(key, lambda key=key: etl.guardar_csv(outputs[key][1], key)) for key in outputs]
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)
    with pytest.raises(ETLValidationError, match="unavailable"):
        etl.recovery_evidence()
    before = datetime.now(UTC)
    etl.ejecutar()
    after = datetime.now(UTC)
    evidence = etl.recovery_evidence()
    assert len(evidence["summaries"]) == 3
    for summary in evidence["summaries"]:
        name = summary["dataset"]
        at = datetime.fromisoformat(summary["updated_at_utc"])
        assert before <= at <= after
        assert summary["quality_status"] == "pass" and summary["row_count"] == 1
        assert evidence["sha256"]["datos/latest/" + name + ".csv"] == hashlib.sha256(
            (tmp_path / (name + ".csv")).read_bytes()).hexdigest()
    successful_steps = etl._steps
    def logging_failure():
        raise OSError("synthetic logging failure")
    monkeypatch.setattr(etl, "configurar_logging", logging_failure)
    with pytest.raises(OSError, match="logging failure"):
        etl.ejecutar()
    with pytest.raises(ETLValidationError, match="unavailable"):
        etl.recovery_evidence()
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)
    etl.ejecutar()
    def fail():
        raise ETLExtractionError("synthetic failed rerun")
    etl._steps = [("failed", fail)]
    with pytest.raises(SystemExit):
        etl.ejecutar()
    with pytest.raises(ETLValidationError, match="unavailable"):
        etl.recovery_evidence()
    etl._steps = successful_steps
    etl.ejecutar()
    (tmp_path / "so_volumen_preguntas.csv").write_text("tampered", encoding="utf-8")
    with pytest.raises(ETLValidationError, match="changed after observation"):
        etl.recovery_evidence()


def test_strict_source_without_all_expected_writes_fails(monkeypatch):
    etl = DummyETL([("successful but no output", lambda: None)])
    etl.nombre = "stackoverflow"
    etl.strict_recovery = True
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)
    with pytest.raises(SystemExit) as exc:
        etl.ejecutar()
    assert exc.value.code == 1
    with pytest.raises(ETLValidationError, match="unavailable"):
        etl.recovery_evidence()


@pytest.mark.parametrize("linked", [False, True])
def test_strict_write_rejects_duplicate_or_link_before_overwriting(tmp_path, monkeypatch, linked):
    name = "so_volumen_preguntas.csv"
    path = tmp_path / name
    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {"so_volumen": path})
    monkeypatch.setattr(base_etl, "get_latest_output_path", lambda _key: path)
    monkeypatch.setattr(base_etl, "DATOS_LATEST_DIR", tmp_path)
    _configure_write_flags(monkeypatch, legacy=False, latest=True, history=False)
    etl = DummyETL([])
    etl.nombre = "stackoverflow"
    etl.strict_recovery = True
    frame = pd.DataFrame({"lenguaje": ["Python"], "preguntas_nuevas_2025": [1]})
    if linked:
        original_lstat = Path.lstat
        def fake_lstat(candidate, *args, **kwargs):
            if candidate == path:
                return SimpleNamespace(st_mode=stat.S_IFLNK, st_file_attributes=0)
            return original_lstat(candidate, *args, **kwargs)
        monkeypatch.setattr(Path, "lstat", fake_lstat)
        with pytest.raises(ETLValidationError, match="Linked recovery output"):
            etl.guardar_csv(frame, "so_volumen")
        assert not path.exists()
    else:
        etl.guardar_csv(frame, "so_volumen")
        original = path.read_bytes()
        with pytest.raises(ETLValidationError, match="duplicate"):
            etl.guardar_csv(pd.DataFrame({"lenguaje": ["Python"], "preguntas_nuevas_2025": [9]}), "so_volumen")
        assert path.read_bytes() == original


def test_guardar_csv_writes_file_when_route_exists(tmp_path, monkeypatch):
    destino = tmp_path / "out.csv"
    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {"github_lenguajes": destino})
    _configure_write_flags(monkeypatch, legacy=True, latest=False, history=False)

    etl = DummyETL([])
    df = pd.DataFrame(
        {
            "lenguaje": ["Python"],
            "repos_count": [1],
            "porcentaje": [100.0],
        }
    )

    etl.guardar_csv(df, "github_lenguajes")

    assert destino.exists()


def test_guardar_csv_no_route_does_not_raise(monkeypatch):
    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {})

    etl = DummyETL([])
    df = pd.DataFrame({"a": [1]})

    etl.guardar_csv(df, "inexistente")


def test_ejecutar_invoca_validar_configuracion(monkeypatch):
    called = {"config": False}

    class DummyWithConfig(DummyETL):
        def validar_configuracion(self):
            called["config"] = True

    etl = DummyWithConfig([])
    monkeypatch.setattr(etl, "configurar_logging", lambda: None)

    etl.ejecutar()

    assert called["config"] is True


def test_guardar_csv_actualiza_resumen_de_ejecucion(tmp_path, monkeypatch):
    destino = tmp_path / "out.csv"
    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {"github_lenguajes": destino})
    _configure_write_flags(monkeypatch, legacy=True, latest=False, history=False)

    etl = DummyETL([])
    df = pd.DataFrame(
        {
            "lenguaje": ["Python", "Go"],
            "repos_count": [10, 5],
            "porcentaje": [66.6, 33.4],
        }
    )

    etl.guardar_csv(df, "github_lenguajes")

    assert etl._run_summary["rows_written"] == 2
    assert len(etl._run_summary["files_written"]) == 1


def test_guardar_csv_writes_legacy_and_latest_when_enabled(tmp_path, monkeypatch):
    legacy_destino = tmp_path / "legacy" / "out.csv"
    latest_destino = tmp_path / "latest" / "out.csv"

    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {"github_lenguajes": legacy_destino})
    _configure_write_flags(monkeypatch, legacy=True, latest=True, history=False)
    monkeypatch.setattr(base_etl, "get_latest_output_path", lambda _nombre: latest_destino)

    etl = DummyETL([])
    df = pd.DataFrame(
        {
            "lenguaje": ["Python", "Go"],
            "repos_count": [10, 5],
            "porcentaje": [66.6, 33.4],
        }
    )

    etl.guardar_csv(df, "github_lenguajes")

    assert legacy_destino.exists()
    assert latest_destino.exists()
    assert etl._run_summary["rows_written"] == 2
    assert len(etl._run_summary["files_written"]) == 2


def test_guardar_csv_writes_history_only_when_enabled(tmp_path, monkeypatch):
    legacy_destino = tmp_path / "legacy" / "out.csv"
    history_destino = (
        tmp_path
        / "history"
        / "github_lenguajes"
        / "year=2026"
        / "month=03"
        / "day=01"
        / "out.csv"
    )

    monkeypatch.setattr(base_etl, "ARCHIVOS_SALIDA", {"github_lenguajes": legacy_destino})
    _configure_write_flags(monkeypatch, legacy=False, latest=False, history=True)
    monkeypatch.setattr(
        base_etl,
        "get_history_output_path",
        lambda _nombre, fecha=None: history_destino,
    )

    etl = DummyETL([])
    df = pd.DataFrame(
        {
            "lenguaje": ["Python"],
            "repos_count": [1],
            "porcentaje": [100.0],
        }
    )

    etl.guardar_csv(df, "github_lenguajes")

    assert not legacy_destino.exists()
    assert history_destino.exists()
    assert etl._run_summary["rows_written"] == 1
    assert len(etl._run_summary["files_written"]) == 1
