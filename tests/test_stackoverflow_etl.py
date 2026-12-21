"""
Tests para stackoverflow_etl.py - módulo ETL de StackOverflow.

Los tests cubren:
- Cálculo de tasa de aceptación
- Formato y columnas del CSV de salida
- Mocking de API
"""
import io
import json
import logging
import pytest
import pandas as pd
from unittest.mock import patch, MagicMock
import requests
from datetime import UTC, datetime
import stackoverflow_etl
from stackoverflow_etl import StackOverflowETL
from config.settings import SO_TOP_LANGUAGES
from exceptions import ETLExtractionError


@pytest.fixture
def etl():
    """Crea una instancia de StackOverflowETL con logging configurado."""
    instance = StackOverflowETL()
    instance.configurar_logging()
    return instance


@pytest.mark.parametrize("payload", [{}, {"total": None}, {"total": True}, {"total": -1}])
def test_strict_recovery_rejects_invalid_api_totals(monkeypatch, payload):
    extractor = StackOverflowETL(strict_recovery=True)
    response = MagicMock(status_code=200)
    response.json.return_value = payload
    monkeypatch.setattr("stackoverflow_etl.requests.get", lambda *args, **kwargs: response)
    with pytest.raises(ETLExtractionError, match="invalid total"):
        extractor.get_total_count({"site": "stackoverflow"})


def test_strict_recovery_accepts_a_measured_zero(monkeypatch):
    extractor = StackOverflowETL(strict_recovery=True)
    response = MagicMock(status_code=200)
    response.json.return_value = {"total": 0}
    monkeypatch.setattr("stackoverflow_etl.requests.get", lambda *args, **kwargs: response)
    assert extractor.get_total_count({"site": "stackoverflow"}) == 0


@pytest.mark.parametrize("method", ["extraer_volumen_preguntas", "calcular_tasa_aceptacion",
                                   "generar_tendencias_mensuales"])
def test_strict_recovery_rejects_partial_query_failures(monkeypatch, method):
    extractor = StackOverflowETL(strict_recovery=True)
    answers = iter([12, ETLExtractionError("synthetic query failure")])
    def next_answer(params):
        answer = next(answers)
        if isinstance(answer, Exception):
            raise answer
        return answer
    monkeypatch.setattr(extractor, "get_total_count", next_answer)
    monkeypatch.setattr("stackoverflow_etl.time.sleep", lambda delay: None)
    written = []
    monkeypatch.setattr(extractor, "guardar_csv", lambda *args: written.append(args))
    with pytest.raises(ETLExtractionError, match="synthetic query failure"):
        getattr(extractor, method)()
    assert not written


def test_strict_monthly_query_uses_utc_boundaries(monkeypatch):
    extractor = StackOverflowETL(strict_recovery=True)
    calls = []
    def capture(params):
        calls.append(params)
        raise ETLExtractionError("stop after captured query")
    monkeypatch.setattr(extractor, "get_total_count", capture)
    with pytest.raises(ETLExtractionError, match="captured query"):
        extractor.generar_tendencias_mensuales()
    start = stackoverflow_etl.FECHA_INICIO
    expected = datetime(start.year, start.month, 1, tzinfo=UTC)
    assert calls[0]["fromdate"] == int(expected.timestamp())


class TestDefinirPasos:
    """Tests para definir_pasos."""

    def test_returns_three_steps(self, etl):
        pasos = etl.definir_pasos()
        assert len(pasos) == 3

    def test_step_names(self, etl):
        pasos = etl.definir_pasos()
        nombres = [n for n, _ in pasos]
        assert "Volumen de preguntas" in nombres
        assert "Tasa de aceptacion" in nombres
        assert "Tendencias mensuales" in nombres


class TestGetTotalCount:
    """Tests para el helper get_total_count."""

    def test_returns_total_on_success(self, etl):
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"total": 4200}

        with patch("stackoverflow_etl.requests.get", return_value=mock_response):
            result = etl.get_total_count({"site": "stackoverflow", "tagged": "python"})

        assert result == 4200

    def test_raises_on_error(self, etl):
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"

        with patch("stackoverflow_etl.requests.get", return_value=mock_response):
            with pytest.raises(Exception):
                etl.get_total_count({"site": "stackoverflow", "tagged": "python"})

    def test_does_not_mutate_input_params(self, etl):
        """Verifica que get_total_count no muta los params del caller."""
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"total": 10}

        params = {"site": "stackoverflow", "tagged": "python"}
        original = dict(params)

        with patch("stackoverflow_etl.requests.get", return_value=mock_response):
            etl.get_total_count(params)

        assert params == original

    def test_request_exception_does_not_log_key_to_console_or_file(self, tmp_path):
        from exceptions import ETLExtractionError

        sentinel = "SEC004_SENTINEL_KEY"
        etl = StackOverflowETL()
        console = io.StringIO()
        file_path = tmp_path / "stackoverflow.log"
        console_handler = logging.StreamHandler(console)
        file_handler = logging.FileHandler(file_path, encoding="utf-8")
        original_handlers = etl.logger.handlers
        original_propagate = etl.logger.propagate
        etl.logger.handlers = [console_handler, file_handler]
        etl.logger.propagate = False

        try:
            with patch("stackoverflow_etl.HTTP_MAX_RETRIES", 1):
                with patch(
                    "stackoverflow_etl.requests.get",
                    side_effect=requests.exceptions.ConnectionError(
                        f"https://api.stackexchange.com?key={sentinel}"
                    ),
                ):
                    with pytest.raises(ETLExtractionError):
                        etl.get_total_count({"site": "stackoverflow", "tagged": "python"})
        finally:
            for handler in etl.logger.handlers:
                handler.close()
            etl.logger.handlers = original_handlers
            etl.logger.propagate = original_propagate

        console_output = console.getvalue()
        file_output = file_path.read_text(encoding="utf-8")
        assert sentinel not in console_output
        assert sentinel not in file_output
        assert "Error de conexion al consultar la API de StackOverflow" in console_output
        assert "Error de conexion al consultar la API de StackOverflow" in file_output


class TestTasaAceptacion:
    """Tests para calcular_tasa_aceptacion."""

    def test_correct_rate_calculation(self, etl, tmp_path):
        """Verifica que la tasa de aceptación se calcule correctamente."""
        call_count = [0]
        totals = [100, 75, 200, 150, 300, 200, 50, 30, 80, 40]

        def mock_get_total(*_args, **_kwargs):
            idx = call_count[0]
            call_count[0] += 1
            return totals[idx] if idx < len(totals) else 0

        with patch.object(etl, "get_total_count", side_effect=mock_get_total):
            with patch("base_etl.ARCHIVOS_SALIDA", {"so_aceptacion": tmp_path / "test.csv"}):
                etl.calcular_tasa_aceptacion()

        df = pd.read_csv(tmp_path / "test.csv")
        assert "tasa_aceptacion_pct" in df.columns
        assert "tecnologia" in df.columns
        assert len(df) == 5

        # Primer framework: 100 total, 75 aceptadas = 75%
        assert df.iloc[0]["tasa_aceptacion_pct"] == 75.0

    def test_output_format(self, etl, tmp_path):
        """Verifica que el CSV tenga todas las columnas requeridas."""
        with patch.object(etl, "get_total_count", return_value=100):
            with patch("base_etl.ARCHIVOS_SALIDA", {"so_aceptacion": tmp_path / "test.csv"}):
                etl.calcular_tasa_aceptacion()

        df = pd.read_csv(tmp_path / "test.csv")
        expected_cols = ["tecnologia", "total_preguntas", "respuestas_aceptadas", "tasa_aceptacion_pct"]
        for col in expected_cols:
            assert col in df.columns


class TestVolumenPreguntas:
    """Tests para extraer_volumen_preguntas."""

    def test_correct_output_columns(self, etl, tmp_path):
        """Verifica que la salida tenga columnas correctas."""
        with patch.object(etl, "get_total_count", return_value=500):
            with patch("base_etl.ARCHIVOS_SALIDA", {"so_volumen": tmp_path / "test.csv"}):
                etl.extraer_volumen_preguntas()

        df = pd.read_csv(tmp_path / "test.csv")
        assert "lenguaje" in df.columns
        assert "preguntas_nuevas_2025" in df.columns
        expected_count = len(SO_TOP_LANGUAGES) if SO_TOP_LANGUAGES else 5
        assert len(df) == expected_count

    def test_uses_configurable_language_list(self, etl, tmp_path):
        """Verifica que la salida respete N lenguajes configurados en runtime."""
        configured = ["python", "rust", "kotlin"]
        with patch("stackoverflow_etl.SO_TOP_LANGUAGES", configured):
            with patch.object(etl, "get_total_count", return_value=123):
                with patch(
                    "base_etl.ARCHIVOS_SALIDA",
                    {"so_volumen": tmp_path / "test_configurable.csv"},
                ):
                    etl.extraer_volumen_preguntas()

        df = pd.read_csv(tmp_path / "test_configurable.csv")
        assert len(df) == len(configured)
        assert df["lenguaje"].tolist() == configured

    def test_raises_when_all_fail(self, etl):
        """Verifica que lance excepción cuando todas las llamadas a API fallan."""
        from exceptions import ETLExtractionError

        with patch.object(etl, "get_total_count", side_effect=ETLExtractionError("fail")):
            with pytest.raises(ETLExtractionError):
                etl.extraer_volumen_preguntas()


class TestTendenciasMensuales:
    """Tests para generar_tendencias_mensuales."""

    def test_writes_legacy_csv_and_richer_metadata(self, etl, tmp_path):
        configured = [
            "python",
            "javascript",
            "typescript",
            "java",
            "go",
            "php",
        ]
        monthly_totals = {
            "python": 120,
            "javascript": 110,
            "typescript": 90,
            "java": 80,
            "go": 70,
            "php": 60,
        }

        def mock_get_total(params):
            return monthly_totals[params["tagged"]]

        metadata_path = tmp_path / "so_tendencias_series.json"
        with patch("stackoverflow_etl.SO_TOP_LANGUAGES", configured):
            with patch.object(etl, "get_total_count", side_effect=mock_get_total):
                with patch(
                    "base_etl.ARCHIVOS_SALIDA",
                    {"so_tendencias": tmp_path / "so_tendencias_mensuales.csv"},
                ):
                    with patch("stackoverflow_etl.SO_TRENDS_METADATA_PATH", metadata_path):
                        etl.generar_tendencias_mensuales()

        df = pd.read_csv(tmp_path / "so_tendencias_mensuales.csv")
        assert list(df.columns) == ["mes", "python", "javascript", "typescript"]
        assert len(df) == 12
        assert (df["python"] == 120).all()
        assert (df["javascript"] == 110).all()
        assert (df["typescript"] == 90).all()

        payload = json.loads(metadata_path.read_text(encoding="utf-8"))
        assert payload["selection_mode"] == "top_n_by_cumulative_volume"
        assert payload["selection_basis"] == "last_12_complete_months"
        assert payload["top_n"] == 5
        assert payload["months"] == df["mes"].astype(str).tolist()
        assert [item["tecnologia"] for item in payload["series"]] == [
            "python",
            "javascript",
            "typescript",
            "java",
            "go",
        ]
