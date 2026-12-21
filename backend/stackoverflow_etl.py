"""
StackOverflow ETL - Technology Trend Analysis Platform

Extrae datos de preguntas desde la API de StackOverflow para analizar
tendencias tecnológicas: volumen de preguntas, tasas de respuestas
aceptadas y tendencias mensuales por lenguaje.

Autor: Andres
"""
import json
import requests
import pandas as pd
import time
from datetime import UTC, datetime, timezone
import calendar

from config.settings import (
    SO_API_URL, SO_API_KEY,
    SO_TOP_LANGUAGES,
    SO_TRENDS_METADATA_PATH,
    FECHA_INICIO, FECHA_INICIO_TIMESTAMP,
    REQUEST_TIMEOUT_SECONDS, HTTP_MAX_RETRIES, HTTP_RETRY_BACKOFF_SECONDS,
    REQUEST_MEDIUM_DELAY_SECONDS, REQUEST_SHORT_DELAY_SECONDS
)
from exceptions import ETLExtractionError
from base_etl import BaseETL, strict_recovery_requested


class StackOverflowETL(BaseETL):
    """Extractor ETL para datos de preguntas de StackOverflow."""

    LEGACY_TREND_LANGUAGES = ("python", "javascript", "typescript")
    TRENDS_BRIDGE_TOP_N = 5

    def __init__(self, *, strict_recovery=False):
        super().__init__("stackoverflow", strict_recovery=strict_recovery)

    def definir_pasos(self):
        """Define los pasos del ETL de StackOverflow."""
        return [
            ("Volumen de preguntas", self.extraer_volumen_preguntas),
            ("Tasa de aceptacion", self.calcular_tasa_aceptacion),
            ("Tendencias mensuales", self.generar_tendencias_mensuales),
        ]

    def validar_configuracion(self):
        """Advierte cuando falta la key de StackOverflow (modo de cuota reducida)."""
        if not SO_API_KEY:
            self.logger.warning(
                "STACKOVERFLOW_KEY no configurado. Se ejecutara en modo degradado "
                "con cuota anonima y posible rate-limit."
            )

    def get_total_count(self, params):
        """Consulta la API devolviendo solo el conteo total de resultados.

        Raises:
            ETLExtractionError: Si falla la llamada a la API.
        """
        request_params = dict(params)
        request_params['filter'] = 'total'
        if SO_API_KEY:
            request_params['key'] = SO_API_KEY

        for intento in range(HTTP_MAX_RETRIES):
            try:
                response = requests.get(
                    SO_API_URL,
                    params=request_params,
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
                if response.status_code == 200:
                    payload = response.json()
                    if self.strict_recovery and (not isinstance(payload, dict)
                            or type(payload.get('total')) is not int or payload['total'] < 0):
                        raise ETLExtractionError("StackOverflow API returned an invalid total")
                    return payload.get('total', 0)

                self.logger.error(f"Error API {response.status_code}: {response.text}")
            except requests.exceptions.RequestException:
                self.logger.error("Error de conexion al consultar la API de StackOverflow")

            if intento < HTTP_MAX_RETRIES - 1:
                time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (intento + 1))

        raise ETLExtractionError("StackOverflow API no disponible tras reintentos")

    def extraer_volumen_preguntas(self):
        """Extrae el volumen anual de preguntas por lenguaje desde StackOverflow."""
        self.logger.info("[1/3] Obteniendo volumen TOTAL de preguntas...")
        languages = SO_TOP_LANGUAGES or ['python', 'javascript', 'typescript', 'java', 'go']
        data_volumen = []
        errores = 0

        for lang in languages:
            self.logger.info(f"   Consultando StackOverflow para: [{lang}]...")
            params = {
                'site': 'stackoverflow',
                'tagged': lang,
                'fromdate': FECHA_INICIO_TIMESTAMP
            }

            try:
                total = self.get_total_count(params)
            except ETLExtractionError as e:
                if self.strict_recovery:
                    raise
                self.logger.warning(f"   No se pudo obtener datos para {lang}: {e}")
                total = 0
                errores += 1

            data_volumen.append({
                'lenguaje': lang,
                'preguntas_nuevas_2025': total
            })
            time.sleep(REQUEST_MEDIUM_DELAY_SECONDS)

        if errores == len(languages):
            raise ETLExtractionError("No se pudo consultar ningun lenguaje en StackOverflow")

        df_volumen = pd.DataFrame(data_volumen)
        self.guardar_csv(df_volumen, "so_volumen")

    def calcular_tasa_aceptacion(self):
        """Calcula tasas de respuestas aceptadas por framework como métrica de madurez."""
        self.logger.info("[2/3] Calculando metricas de madurez...")
        frameworks = ['reactjs', 'vue.js', 'angular', 'next.js', 'svelte']
        data_madurez = []
        errores = 0

        for fw in frameworks:
            self.logger.info(f"   Analizando [{fw}]...")

            try:
                params_total = {
                    'site': 'stackoverflow',
                    'tagged': fw,
                    'fromdate': FECHA_INICIO_TIMESTAMP
                }
                total_questions = self.get_total_count(params_total)
                time.sleep(REQUEST_SHORT_DELAY_SECONDS)

                params_accepted = {
                    'site': 'stackoverflow',
                    'tagged': fw,
                    'fromdate': FECHA_INICIO_TIMESTAMP,
                    'accepted': True
                }
                accepted_questions = self.get_total_count(params_accepted)
                time.sleep(REQUEST_SHORT_DELAY_SECONDS)
            except ETLExtractionError as e:
                if self.strict_recovery:
                    raise
                self.logger.warning(f"   No se pudo obtener datos para {fw}: {e}")
                total_questions = 0
                accepted_questions = 0
                errores += 1

            rate = 0
            if total_questions > 0:
                rate = round((accepted_questions / total_questions) * 100, 2)

            data_madurez.append({
                'tecnologia': fw,
                'total_preguntas': total_questions,
                'respuestas_aceptadas': accepted_questions,
                'tasa_aceptacion_pct': rate
            })

        if errores == len(frameworks):
            raise ETLExtractionError("No se pudo consultar ningun framework en StackOverflow")

        df_madurez = pd.DataFrame(data_madurez)
        self.guardar_csv(df_madurez, "so_aceptacion")

    def generar_tendencias_mensuales(self):
        """Genera tendencias mensuales de preguntas para los lenguajes principales."""
        self.logger.info("[3/3] Generando historico mensual...")
        target_langs = self._trend_collection_languages()
        data_trends = []
        trends_by_language = {lang: [] for lang in target_langs}

        inicio_year = FECHA_INICIO.year
        inicio_month = FECHA_INICIO.month

        for i in range(12):
            mes_idx = (inicio_month + i - 1) % 12 + 1
            year = inicio_year + (inicio_month + i - 1) // 12
            nombre_mes = calendar.month_abbr[mes_idx]
            mes_label = f"{year}-{mes_idx:02d}"

            observation_zone = UTC if self.strict_recovery else None
            start_date = datetime(year, mes_idx, 1, tzinfo=observation_zone)
            last_day = calendar.monthrange(year, mes_idx)[1]
            end_date = datetime(year, mes_idx, last_day, 23, 59, 59, tzinfo=observation_zone)

            ts_start = int(start_date.timestamp())
            ts_end = int(end_date.timestamp())

            if start_date > datetime.now(observation_zone):
                self.logger.info(f"   Saltando {nombre_mes} {year} (futuro)...")
                row = {'mes': mes_label}
                for legacy_lang in self.LEGACY_TREND_LANGUAGES:
                    row[legacy_lang] = 0
                for lang in target_langs:
                    trends_by_language.setdefault(lang, []).append(0)
                data_trends.append(row)
                continue

            self.logger.info(f"   Consultando {nombre_mes} {year}...")
            row = {'mes': mes_label}
            monthly_counts = {}

            for lang in target_langs:
                params = {
                    'site': 'stackoverflow',
                    'tagged': lang,
                    'fromdate': ts_start,
                    'todate': ts_end
                }
                try:
                    count = self.get_total_count(params)
                except ETLExtractionError as e:
                    if self.strict_recovery:
                        raise
                    self.logger.warning(f"   Error en {nombre_mes}/{lang}: {e}")
                    count = 0
                monthly_counts[lang] = count
                trends_by_language.setdefault(lang, []).append(count)
                time.sleep(REQUEST_SHORT_DELAY_SECONDS)

            for legacy_lang in self.LEGACY_TREND_LANGUAGES:
                row[legacy_lang] = monthly_counts.get(legacy_lang, 0)
            data_trends.append(row)

        df_trends = pd.DataFrame(data_trends)
        self.guardar_csv(df_trends, "so_tendencias")
        self._write_trends_metadata(
            months=df_trends["mes"].astype(str).tolist(),
            trends_by_language=trends_by_language,
        )

    def _trend_collection_languages(self):
        """Builds the language list collected for monthly trends."""
        configured = SO_TOP_LANGUAGES or list(self.LEGACY_TREND_LANGUAGES)
        ordered = []
        seen = set()
        for lang in [*self.LEGACY_TREND_LANGUAGES, *configured]:
            normalized = str(lang).strip().lower()
            if not normalized or normalized in seen:
                continue
            ordered.append(normalized)
            seen.add(normalized)
        return ordered

    def _write_trends_metadata(self, months, trends_by_language):
        """Writes richer monthly trends metadata for the frontend bridge."""
        metadata_path = SO_TRENDS_METADATA_PATH.resolve()
        metadata_path.parent.mkdir(parents=True, exist_ok=True)

        ranked_languages = sorted(
            trends_by_language.items(),
            key=lambda item: (
                -sum(int(value) for value in item[1]),
                item[0],
            ),
        )
        selected = ranked_languages[: self.TRENDS_BRIDGE_TOP_N]
        payload = {
            "generated_at_utc": datetime.now(timezone.utc)
            .replace(microsecond=0)
            .isoformat()
            .replace("+00:00", "Z"),
            "selection_mode": "top_n_by_cumulative_volume",
            "selection_basis": "last_12_complete_months",
            "top_n": self.TRENDS_BRIDGE_TOP_N,
            "months": [str(month) for month in months],
            "series": [
                {
                    "tecnologia": language,
                    "points": [int(value) for value in points],
                }
                for language, points in selected
            ],
        }
        metadata_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        self._run_summary["files_written"].append(str(metadata_path))
        self.logger.info(
            "[WRITE] archivo=%s destino=metadata series=%d",
            metadata_path,
            len(payload["series"]),
        )


def main():
    """Punto de entrada para el pipeline ETL de StackOverflow."""
    etl = StackOverflowETL(strict_recovery=strict_recovery_requested())
    etl.ejecutar()


if __name__ == "__main__":
    main()
