"""
GitHub ETL - Technology Trend Analysis Platform

Extrae datos de repositorios desde la GitHub API 
para analizar tendencias tecnológicas: lenguajes más utilizados, 
actividad de frameworks y correlación entre stars y 
contributors.
Author: Samir Caizapasto
"""
from datetime import datetime, timezone

import requests
import pandas as pd
import time
import re
from urllib.parse import parse_qs, urlsplit

from config.settings import (
    GITHUB_API_BASE, GITHUB_HEADERS, MAX_REPOS, PER_PAGE,
    GITHUB_MIN_CLASSIFIABLE_REPOS, GITHUB_FALLBACK_CLASSIFIABLE_REPOS,
    FRAMEWORK_REPOS,
    FECHA_INICIO_STR, FECHA_FIN_STR, FECHA_INICIO_ISO, FECHA_FIN_ISO,
    DATOS_HISTORY_DIR,
    REQUEST_TIMEOUT_SECONDS, HTTP_MAX_RETRIES, HTTP_RETRY_BACKOFF_SECONDS,
    REQUEST_PAGE_DELAY_SECONDS, REQUEST_MEDIUM_DELAY_SECONDS, REQUEST_SHORT_DELAY_SECONDS
)
from exceptions import ETLExtractionError, ETLValidationError
from base_etl import BaseETL, strict_recovery_requested

# A collection needing more pages than the workflow token's hourly quota (1,000)
# cannot be read in one run, so this only stops a chain that never ends.
MAX_COLLECTION_PAGES = 1000
MAX_RATE_LIMIT_WAIT_SECONDS = 300
# The REST release list stops at 1,000 results; GraphQL cursors reach all of them.
RELEASES_QUERY = """
query($owner: String!, $name: String!, $cursor: String) {
  repository(owner: $owner, name: $name) {
    releases(first: 100, after: $cursor, orderBy: {field: CREATED_AT, direction: DESC}) {
      totalCount
      pageInfo { hasNextPage endCursor }
      nodes { id publishedAt }
    }
  }
}
"""


class GitHubETL(BaseETL):
    """Extractor ETL para datos de repositorios de GitHub."""

    ETIQUETAS_NO_LENGUAJE = {
        "sin especificar",
        "llms/ai",
        "ai/ml",
        "ai",
        "llm",
        "genai",
        "artificial intelligence",
    }

    KEYWORDS_AI = [
        "llm", "ai", "ai/ml", "machine learning", "deep learning",
        "gpt", "chatgpt", "gemini", "claude", "deepseek", "openai",
        "anthropic", "prompt", "rag", "vector db",
    ]

    def __init__(self, *, strict_recovery=False):
        super().__init__("github", strict_recovery=strict_recovery)
        self.df_repos = None

    def definir_pasos(self):
        """Define los pasos del ETL de GitHub."""
        return [
            ("Verificar conexion", self.verificar_conexion),
            ("Extraccion de repos", self.extraer_repos),
            ("Analisis de lenguajes", self.analizar_lenguajes),
            ("Insights repos IA", self.generar_insights_repos_ai),
            ("Analisis de commits", self.analizar_commits_frameworks),
            ("Correlacion stars-contributors", self.analizar_correlacion),
        ]

    def validar_configuracion(self):
        """Advierte cuando se ejecuta sin GitHub token (modo degradado de cuota)."""
        if not GITHUB_HEADERS.get("Authorization"):
            self.logger.warning(
                "GITHUB_TOKEN no configurado. Se ejecutara en modo degradado "
                "(limite de 60 requests/h)."
            )

    def _normalizar_lenguaje(self, valor):
        """Normaliza valores de lenguaje provenientes de la GitHub API."""
        if valor is None:
            return "Sin especificar"
        texto = str(valor).strip()
        return texto if texto else "Sin especificar"

    def _es_lenguaje_clasificable(self, lenguaje):
        """Retorna True cuando el valor representa un lenguaje de programación real."""
        if lenguaje is None:
            return False
        return str(lenguaje).strip().lower() not in self.ETIQUETAS_NO_LENGUAJE

    def _es_repo_ai(self, repo_name, description, language):
        """Detecta si un repositorio está relacionado con AI/LLMs."""
        nombre = str(repo_name or "").lower()
        desc = str(description or "").lower()
        lenguaje = str(language or "").strip().lower()

        if lenguaje in {"llms/ai", "ai/ml", "ai", "llm", "genai", "artificial intelligence"}:
            return True

        texto = f"{nombre} {desc}"
        return any(kw in texto for kw in self.KEYWORDS_AI)

    @staticmethod
    def _classify_correlation_trend_bucket(outlier_score):
        """Clasifica un repo respecto a la línea de tendencia del snapshot actual."""
        if outlier_score >= 1.0:
            return "above_trend"
        if outlier_score <= -1.0:
            return "below_trend"
        return "near_trend"

    def _build_correlation_dataframe(self, correlacion_data):
        """Enriquece el dataset de correlación con métricas derivadas del snapshot."""
        df_correlacion = pd.DataFrame(correlacion_data)
        if df_correlacion.empty:
            return df_correlacion, 0.0

        working = df_correlacion.copy()
        working["repo_name"] = working["repo_name"].astype(str).str.strip()
        working["language"] = working["language"].astype(str).str.strip()
        working["stars"] = pd.to_numeric(working["stars"], errors="coerce").fillna(0).astype(int)
        working["contributors"] = pd.to_numeric(working["contributors"], errors="coerce").fillna(0).astype(int)

        correlation = float(working["stars"].corr(working["contributors"])) if len(working) > 1 else 0.0
        if pd.isna(correlation):
            correlation = 0.0

        x = working["stars"].astype(float)
        y = working["contributors"].astype(float)
        mean_x = float(x.mean()) if len(working) > 0 else 0.0
        mean_y = float(y.mean()) if len(working) > 0 else 0.0
        variance_x = float(((x - mean_x) ** 2).mean()) if len(working) > 0 else 0.0

        if variance_x > 0:
            covariance_xy = float(((x - mean_x) * (y - mean_y)).mean())
            slope = covariance_xy / variance_x
            intercept = mean_y - (slope * mean_x)
            expected = (slope * x) + intercept
        else:
            expected = pd.Series([mean_y] * len(working), index=working.index, dtype="float64")

        expected = expected.clip(lower=0.0)
        residuals = y - expected
        residual_std = float(residuals.std(ddof=0))
        if pd.isna(residual_std):
            residual_std = 0.0

        if residual_std > 0:
            outlier_scores = residuals / residual_std
        else:
            outlier_scores = pd.Series([0.0] * len(working), index=working.index, dtype="float64")

        snapshot_date_utc = datetime.now(timezone.utc).strftime("%Y-%m-%d")

        working["engagement_ratio"] = working.apply(
            lambda row: round((row["contributors"] / row["stars"]) if row["stars"] > 0 else 0.0, 6),
            axis=1,
        )
        working["contributors_per_1k_stars"] = working["engagement_ratio"].mul(1000).round(3)
        working["expected_contributors"] = expected.round(3)
        working["contributors_delta_vs_trend"] = residuals.round(3)
        working["outlier_score"] = outlier_scores.round(6)
        working["trend_bucket"] = working["outlier_score"].apply(self._classify_correlation_trend_bucket)
        working["snapshot_date_utc"] = snapshot_date_utc

        return working, correlation

    def verificar_conexion(self):
        """Verifica conexión con la GitHub API y revisa el rate limit."""
        self.logger.info("Verificando conexion con GitHub API...")

        try:
            response = requests.get(
                f"{GITHUB_API_BASE}/rate_limit",
                headers=GITHUB_HEADERS,
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.exceptions.RequestException as e:
            raise ETLExtractionError(f"Error de red: {e}", critical=True) from e

        if response.status_code == 200:
            data = response.json()
            core = data.get('resources', {}).get('core', {})
            remaining = core.get('remaining', 'N/A')
            limit = core.get('limit', 'N/A')
            search = data.get('resources', {}).get('search', {})
            self.logger.info(f"Rate Limit Core: {remaining}/{limit} requests disponibles")
            self.logger.info(f"Rate Limit Search: {search.get('remaining', '?')}/{search.get('limit', '?')}")
            if GITHUB_HEADERS.get('Authorization'):
                self.logger.info("Autenticado con token personal")
            else:
                self.logger.warning("Sin token — rate limit reducido (60 req/h)")
        else:
            raise ETLExtractionError(f"Error de conexion: {response.status_code}", critical=True)

    def esperar_rate_limit(self, response):
        """Gestiona el rate limiting de GitHub API esperando hasta el reset."""
        if response.status_code == 403:
            reset_time = int(response.headers.get('X-RateLimit-Reset', 0))
            if reset_time:
                wait_seconds = reset_time - int(time.time()) + 5
                if wait_seconds > 0 and wait_seconds < 300:
                    self.logger.warning(f"Rate limit alcanzado. Esperando {wait_seconds} segundos...")
                    time.sleep(wait_seconds)
                    return True
        return False

    def _build_created_date_partitions(self):
        """Divide la busqueda anual en particiones mensuales."""
        start = pd.to_datetime(FECHA_INICIO_STR, errors="coerce")
        end = pd.to_datetime(FECHA_FIN_STR, errors="coerce")
        if pd.isna(start) or pd.isna(end) or start > end:
            return [(FECHA_INICIO_STR, FECHA_FIN_STR)]

        partitions = []
        for month in pd.period_range(start=start, end=end, freq="M"):
            month_start = max(month.start_time.normalize(), start.normalize())
            month_end = min(month.end_time.normalize(), end.normalize())
            partitions.append(
                (
                    month_start.strftime("%Y-%m-%d"),
                    month_end.strftime("%Y-%m-%d"),
                )
            )
        return partitions or [(FECHA_INICIO_STR, FECHA_FIN_STR)]

    def _build_repo_search_queries(self, max_repos):
        """Crea queries particionadas para evitar el techo de una sola busqueda."""
        partitions = self._build_created_date_partitions()
        per_partition_goal = min(
            1000,
            max(
                PER_PAGE,
                ((max_repos + len(partitions) - 1) // len(partitions)) * 2,
            ),
        )
        return [
            {
                "q": f"created:{start_date}..{end_date}",
                "pages": max(1, (per_partition_goal + PER_PAGE - 1) // PER_PAGE),
                "label": f"{start_date}..{end_date}",
            }
            for start_date, end_date in partitions
        ]

    def _validate_repo_coverage(self, max_repos):
        if self.df_repos is None or self.df_repos.empty:
            return

        classifiable_count = int(
            self.df_repos["language"].apply(self._es_lenguaje_clasificable).sum()
        )
        min_expected = min(GITHUB_MIN_CLASSIFIABLE_REPOS, max_repos)
        min_fallback = min(GITHUB_FALLBACK_CLASSIFIABLE_REPOS, max_repos)

        if classifiable_count < min_fallback:
            raise ETLExtractionError(
                "GitHub coverage below fallback threshold: "
                f"{classifiable_count}/{min_fallback} classifiable repos",
                critical=True,
            )

        if classifiable_count < min_expected:
            self.logger.warning(
                "GitHub coverage below target: %s/%s classifiable repos "
                "(fallback threshold: %s)",
                classifiable_count,
                min_expected,
                min_fallback,
            )
        else:
            self.logger.info(
                "GitHub coverage target met: %s/%s classifiable repos",
                classifiable_count,
                min_expected,
            )

    def extraer_repos(self, max_repos=MAX_REPOS):
        """Extrae repositorios recientes usando busquedas mensuales particionadas.

        Raises:
            ETLExtractionError: Si no se pudo extraer ningun repositorio o la
            cobertura queda por debajo del minimo de respaldo.
        """
        self.logger.info(f"Extrayendo top {max_repos} repos ({FECHA_INICIO_STR} a {FECHA_FIN_STR})...")

        repos_by_name = {}
        queries = self._build_repo_search_queries(max_repos)
        max_retries = HTTP_MAX_RETRIES
        max_fallos_consecutivos = 5
        fallos_consecutivos = 0

        for query_index, query in enumerate(queries, start=1):
            for page in range(1, query["pages"] + 1):
                self.logger.info(
                    "  Particion %s/%s %s - pagina %s/%s...",
                    query_index,
                    len(queries),
                    query["label"],
                    page,
                    query["pages"],
                )

                params = {
                    "q": query["q"],
                    "sort": "stars",
                    "order": "desc",
                    "per_page": PER_PAGE,
                    "page": page,
                }

                response = None
                for retry in range(max_retries):
                    try:
                        response = requests.get(
                            f"{GITHUB_API_BASE}/search/repositories",
                            headers=GITHUB_HEADERS,
                            params=params,
                            timeout=REQUEST_TIMEOUT_SECONDS,
                        )
                    except requests.exceptions.RequestException as e:
                        self.logger.error(f"Error de red en pagina {page}: {e}")
                        break

                    if response.status_code == 200:
                        break
                    if response.status_code == 403:
                        if self.esperar_rate_limit(response):
                            continue
                        self.logger.warning(f"  Error 403, reintentando ({retry+1}/{max_retries})...")
                        time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (retry + 1))
                    else:
                        self.logger.error(f"Error en pagina {page}: {response.status_code}")
                        break

                if response is None or response.status_code != 200:
                    if self.strict_recovery:
                        raise ETLExtractionError("GitHub repository search failed")
                    fallos_consecutivos += 1
                    if fallos_consecutivos >= max_fallos_consecutivos:
                        self.logger.error(
                            "Demasiados fallos consecutivos (%s), deteniendo extraccion",
                            fallos_consecutivos,
                        )
                        break
                    continue

                fallos_consecutivos = 0
                payload = response.json()
                if self.strict_recovery and (not isinstance(payload, dict)
                        or payload.get("incomplete_results") is not False
                        or type(payload.get("total_count")) is not int
                        or payload["total_count"] < 0 or not isinstance(payload.get("items"), list)):
                    raise ETLExtractionError("GitHub repository search is incomplete")
                items = payload.get("items", [])
                if self.strict_recovery and len(items) != min(
                        PER_PAGE, max(0, payload["total_count"] - (page - 1) * PER_PAGE)):
                    raise ETLExtractionError("GitHub repository search page is incomplete")
                if not items:
                    break

                for repo in items:
                    repo_name = repo["full_name"]
                    if repo_name in repos_by_name:
                        continue
                    language = self._normalizar_lenguaje(repo.get("language"))
                    repos_by_name[repo_name] = {
                        "repo_name": repo_name,
                        "language": language,
                        "stars": repo["stargazers_count"],
                        "forks": repo["forks_count"],
                        "created_at": repo["created_at"],
                        "description": repo.get("description", "").strip()[:100].strip() if repo.get("description") else "",
                    }

                if len(items) < PER_PAGE:
                    break
                time.sleep(REQUEST_PAGE_DELAY_SECONDS)

            if fallos_consecutivos >= max_fallos_consecutivos:
                break

        repos_data = sorted(
            repos_by_name.values(),
            key=lambda repo: (int(repo["stars"]), str(repo["repo_name"])),
            reverse=True,
        )[:max_repos]

        if not repos_data:
            raise ETLExtractionError("No se pudo extraer ningun repositorio de GitHub", critical=True)

        self.logger.info(f"Extraidos {len(repos_data)} repos unicos")

        self.df_repos = pd.DataFrame(repos_data)
        self._validate_repo_coverage(max_repos)
        self.guardar_csv(self.df_repos, "github_repos")

    def analizar_lenguajes(self):
        """Analiza los lenguajes de programación más usados en repos recientes."""
        self.logger.info("PREGUNTA 1: Analizando lenguajes...")

        if self.df_repos is None or self.df_repos.empty:
            raise ETLValidationError("DataFrame de repos vacio, no se puede analizar lenguajes")

        df_clasificables = self.df_repos.copy()
        df_clasificables["language"] = df_clasificables["language"].apply(self._normalizar_lenguaje)
        df_clasificables = df_clasificables[
            df_clasificables["language"].apply(self._es_lenguaje_clasificable)
        ]

        if df_clasificables.empty:
            raise ETLValidationError("No hay lenguajes clasificables para analizar")

        total_repos = len(df_clasificables)
        total_excluidos = len(self.df_repos) - total_repos
        lenguajes = df_clasificables["language"].value_counts()
        top_10 = lenguajes.head(10)

        df_lenguajes = pd.DataFrame({
            "lenguaje": top_10.index,
            "repos_count": top_10.values
        })
        df_lenguajes["porcentaje"] = (df_lenguajes["repos_count"] / total_repos * 100).round(2)

        self.logger.info(f"Top 10 Lenguajes (de {total_repos} repos clasificables):")
        self.logger.info("Repos excluidos por no clasificables: %s", total_excluidos)
        for i, row in df_lenguajes.iterrows():
            self.logger.info(f"  {i+1}. {row['lenguaje']}: {row['repos_count']} repos ({row['porcentaje']}%)")

        suma_top10 = df_lenguajes["repos_count"].sum()
        self.logger.info(f"Suma Top 10: {suma_top10} repos ({suma_top10/total_repos*100:.1f}% del total)")

        self.guardar_csv(df_lenguajes, "github_lenguajes")

    def generar_insights_repos_ai(self):
        """Construye un CSV de insights dedicado para repositorios AI/LLM."""
        self.logger.info("PREGUNTA 1b: Generando insights de repos IA/LLMs...")

        if self.df_repos is None or self.df_repos.empty:
            raise ETLValidationError("DataFrame de repos vacio, no se pueden generar insights IA")

        df = self.df_repos.copy()
        df["language"] = df["language"].apply(self._normalizar_lenguaje)
        df["description"] = df["description"].fillna("")

        mask_ai = df.apply(
            lambda row: self._es_repo_ai(row["repo_name"], row["description"], row["language"]),
            axis=1,
        )
        ai_df = df[mask_ai].copy()

        total_repos = len(df)
        total_ai = len(ai_df)
        porcentaje_ai = round((total_ai / total_repos) * 100, 2) if total_repos else 0.0

        mes_pico = "N/A"
        repos_mes_pico = 0
        if not ai_df.empty:
            fechas = pd.to_datetime(ai_df["created_at"], errors="coerce")
            meses = fechas.dt.strftime("%Y-%m").dropna()
            if not meses.empty:
                conteo_meses = meses.value_counts()
                mes_pico = str(conteo_meses.index[0])
                repos_mes_pico = int(conteo_meses.iloc[0])

        texto_ai = " ".join((ai_df["repo_name"].fillna("") + " " + ai_df["description"].fillna("")) if not ai_df.empty else [])
        texto_ai = texto_ai.lower()
        conteo_keywords = {
            kw: texto_ai.count(kw) for kw in self.KEYWORDS_AI if texto_ai.count(kw) > 0
        }
        top_keywords = sorted(conteo_keywords.items(), key=lambda item: item[1], reverse=True)[:5]
        top_keywords_str = " | ".join([f"{kw}:{cnt}" for kw, cnt in top_keywords]) if top_keywords else "N/A"

        top_repos = []
        if not ai_df.empty:
            top_repos = ai_df.sort_values("stars", ascending=False).head(5)["repo_name"].tolist()
        top_repos_str = " | ".join(top_repos) if top_repos else "N/A"

        df_insights = pd.DataFrame([
            {
                "total_repos_analizados": total_repos,
                "repos_ai_detectados": total_ai,
                "porcentaje_ai": porcentaje_ai,
                "mes_pico_ai": mes_pico,
                "repos_mes_pico_ai": repos_mes_pico,
                "top_keywords_ai": top_keywords_str,
                "top_repos_ai": top_repos_str,
            }
        ])

        self.logger.info(
            "Repos IA detectados: %s/%s (%.2f%%)", total_ai, total_repos, porcentaje_ai
        )
        self.guardar_csv(df_insights, "github_ai_insights")

    @staticmethod
    def _extract_partition_date(parts):
        if len(parts) < 3:
            return None
        year_part, month_part, day_part = parts[0], parts[1], parts[2]
        if not (
            year_part.startswith("year=")
            and month_part.startswith("month=")
            and day_part.startswith("day=")
        ):
            return None
        year = year_part.split("=", maxsplit=1)[1]
        month = month_part.split("=", maxsplit=1)[1]
        day = day_part.split("=", maxsplit=1)[1]
        return f"{year}-{month}-{day}"

    def _resolve_previous_commits_snapshot(self):
        history_root = DATOS_HISTORY_DIR / "github_commits"
        if not history_root.exists():
            return None, None

        snapshots = []
        for csv_path in history_root.rglob("github_commits_frameworks.csv"):
            rel_parts = csv_path.relative_to(history_root).parts
            date_label = self._extract_partition_date(rel_parts)
            if date_label is None:
                continue
            snapshots.append((date_label, csv_path))

        if not snapshots:
            return None, None

        snapshots.sort(key=lambda item: (item[0], str(item[1])))
        return snapshots[-1]

    def _load_previous_commits_map(self):
        snapshot_date, snapshot_path = self._resolve_previous_commits_snapshot()
        if snapshot_path is None:
            return {}, None

        try:
            previous_df = pd.read_csv(snapshot_path)
        except Exception as exc:  # pylint: disable=broad-exception-caught
            self.logger.warning(
                "No se pudo leer snapshot historico previo de commits (%s): %s",
                snapshot_path,
                exc,
            )
            return {}, None

        if "framework" not in previous_df.columns or "commits_2025" not in previous_df.columns:
            return {}, None

        commits_prev = {}
        for _, row in previous_df.iterrows():
            framework = str(row.get("framework", "")).strip()
            if not framework:
                continue
            prev_value = pd.to_numeric(row.get("commits_2025"), errors="coerce")
            if pd.isna(prev_value):
                prev_value = 0
            commits_prev[framework] = int(prev_value)
        return commits_prev, snapshot_date

    @staticmethod
    def _commit_moment(value):
        """UTC instant of a commit timestamp; None when missing, unreadable or without a zone."""
        try:
            moment = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        except ValueError:
            return None
        return moment.astimezone(timezone.utc) if moment.tzinfo else None

    @staticmethod
    def _compute_growth(current_value, previous_value):
        if previous_value is None or previous_value <= 0:
            return None
        return round(((current_value - previous_value) / previous_value) * 100, 2)

    @staticmethod
    def _compute_trend_direction(delta_value):
        if delta_value is None:
            return None
        if delta_value > 0:
            return "creciendo"
        if delta_value < 0:
            return "cayendo"
        return "estable"

    @staticmethod
    def _matches_search(item, query):
        """True when one result satisfies the repo, type, state and date terms of the query."""
        if not isinstance(item, dict):
            return False
        terms = query.split()
        pull = item.get("pull_request")
        if ("is:issue" in terms and pull is not None) or ("is:pr" in terms and not isinstance(pull, dict)):
            return False
        for term in terms:
            key, _, value = term.partition(":")
            if key == "repo":
                if not str(item.get("repository_url", "")).lower().endswith(f"/repos/{value}".lower()):
                    return False
            elif key in ("closed", "merged") and value:
                start, _, end = value.partition("..")
                happened = (pull or {}).get("merged_at") if key == "merged" else item.get("closed_at")
                if item.get("state") != "closed" or not start <= str(happened or "")[:10] <= end:
                    return False
        return True

    def _check_search_count(self, payload, query):
        """Fail closed unless the total and its first page of results agree with the query.

        The page is a sample: it cannot prove that every counted item matches.
        """
        if (not isinstance(payload, dict) or payload.get("incomplete_results") is not False
                or type(payload.get("total_count")) is not int or payload["total_count"] < 0):
            raise ETLExtractionError("GitHub search count is incomplete")
        total, items = payload["total_count"], payload.get("items")
        if not isinstance(items, list) or len(items) > total or (total and not items):
            raise ETLExtractionError(f"GitHub search count contradicts its results: {query}")
        if not all(self._matches_search(item, query) for item in items):
            raise ETLExtractionError(f"GitHub search returned results outside the query: {query}")

    def _count_search_items(self, query):
        for retry in range(HTTP_MAX_RETRIES):
            try:
                response = requests.get(
                    f"{GITHUB_API_BASE}/search/issues",
                    headers=GITHUB_HEADERS,
                    params={"q": query, "per_page": PER_PAGE if self.strict_recovery else 1},
                    timeout=REQUEST_TIMEOUT_SECONDS,
                )
            except requests.exceptions.RequestException as exc:
                self.logger.warning("Error de red en query search '%s': %s", query, exc)
                time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (retry + 1))
                continue

            if response.status_code == 200:
                payload = response.json()
                if self.strict_recovery:
                    self._check_search_count(payload, query)
                return int(payload.get("total_count", 0))

            if response.status_code == 403 and self.esperar_rate_limit(response):
                continue

            self.logger.warning(
                "Query search fallo (status=%s) para '%s'",
                response.status_code,
                query,
            )
            time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (retry + 1))
        if self.strict_recovery:
            raise ETLExtractionError("GitHub search count failed")
        return 0

    @staticmethod
    def _retry_delay(response, attempt):
        """Seconds to wait before retrying, or None when retrying cannot help."""
        status, headers = response.status_code, response.headers
        retry_after = headers.get("Retry-After")
        exhausted = headers.get("X-RateLimit-Remaining") == "0"
        limited = retry_after or exhausted or status == 429 or "rate limit" in str(response.text).lower()
        # A 200 only gets here with GraphQL errors, which include transient server failures.
        if status >= 500 or (status == 200 and not limited):
            return HTTP_RETRY_BACKOFF_SECONDS * (attempt + 1)
        if status not in (200, 403, 429) or not limited:
            return None
        if retry_after and str(retry_after).isdigit():
            delay = int(retry_after)
        elif exhausted:
            delay = int(headers.get("X-RateLimit-Reset", 0)) - int(time.time()) + 5
        else:
            delay = 60 * 2 ** attempt
        return max(delay, 1) if delay <= MAX_RATE_LIMIT_WAIT_SECONDS else None

    def _request_with_retries(self, send, resource):
        """Run one read-only request with a bounded number of attempts."""
        for attempt in range(HTTP_MAX_RETRIES):
            try:
                response = send()
                status = response.status_code
                body = response.json() if status == 200 else None
            except (requests.exceptions.RequestException, ValueError):
                status, delay = "unreadable response", HTTP_RETRY_BACKOFF_SECONDS * (attempt + 1)
            else:
                # GraphQL reports errors, including rate limits, with status 200.
                if status == 200 and not (isinstance(body, dict) and body.get("errors")):
                    return response
                delay = self._retry_delay(response, attempt)
            if delay is None or attempt + 1 == HTTP_MAX_RETRIES:
                break
            self.logger.warning("Reintentando %s en %s s (status=%s)", resource, delay, status)
            time.sleep(delay)
        raise ETLExtractionError(f"GitHub {resource} request failed (status={status})")

    def _iter_rest_pages(self, repo_path, resource, params):
        """Yield every page of a repository collection by following rel="next"."""
        url = f"{GITHUB_API_BASE}/repos/{repo_path}/{resource}"
        query, visited = params, set()
        allowed_path = rf"/(repos/{re.escape(repo_path)}|repositories/\d+)/{resource}"
        while url:
            if len(visited) >= MAX_COLLECTION_PAGES:
                raise ETLExtractionError(f"GitHub {resource} pagination limit reached")
            response = self._request_with_retries(lambda: requests.get(
                url, headers=GITHUB_HEADERS, params=query, timeout=REQUEST_TIMEOUT_SECONDS), resource)
            items = response.json()
            if not isinstance(items, list):
                raise ETLExtractionError(f"Invalid GitHub {resource} response")
            header = response.headers.get("Link", "")
            links = {link.get("rel"): link.get("url") for link in requests.utils.parse_header_links(header)}
            following = links.get("next")
            # A later page always links back, so a missing header means it was lost.
            if (following and len(items) < params["per_page"]) or (visited and not header):
                raise ETLExtractionError(f"GitHub {resource} pagination is incomplete")
            visited.add(url)
            if following:
                target = urlsplit(following)
                filters = parse_qs(target.query)
                # The token only travels to the API origin, on the same collection and filters.
                if (target.scheme != "https" or target.netloc != urlsplit(GITHUB_API_BASE).netloc
                        or not re.fullmatch(allowed_path, target.path)
                        or any(filters.get(key) != [str(value)] for key, value in params.items())):
                    raise ETLExtractionError(f"GitHub {resource} pagination link is not trusted")
                if following in visited:
                    raise ETLExtractionError(f"GitHub {resource} pagination did not advance")
            yield items
            url, query = following, None
            if url:
                time.sleep(REQUEST_MEDIUM_DELAY_SECONDS)

    def _pages_or_partial(self, repo_path, resource, params):
        """Strict recovery propagates a failed read; legacy runs keep the pages already read."""
        try:
            yield from self._iter_rest_pages(repo_path, resource, params)
        except ETLExtractionError as exc:
            if self.strict_recovery:
                raise
            self.logger.warning("Conteo de %s incompleto para %s: %s", resource, repo_path, exc)

    @staticmethod
    def _is_published_since(published, since_ref, *, strict):
        """Drafts have no publication date; an unreadable one invalidates a strict count."""
        if published is None:
            return False
        published_at = pd.to_datetime(published, errors="coerce", utc=True)
        if pd.isna(published_at):
            if strict:
                raise ETLExtractionError("Invalid GitHub releases response")
            return False
        return published_at >= since_ref

    def _read_release_connection(self, repo_path, since_ref):
        """Read all release pages once; None when the list changed while reading."""
        owner, name = repo_path.split("/", 1)
        seen, totals, cursors, cursor, count = set(), set(), set(), None, 0
        while True:
            variables = {"owner": owner, "name": name, "cursor": cursor}
            response = self._request_with_retries(lambda: requests.post(
                f"{GITHUB_API_BASE}/graphql", headers=GITHUB_HEADERS, timeout=REQUEST_TIMEOUT_SECONDS,
                json={"query": RELEASES_QUERY, "variables": variables}), "releases")
            try:
                connection = response.json()["data"]["repository"]["releases"]
                nodes, page = connection["nodes"], connection["pageInfo"]
                totals.add(connection["totalCount"])
                for node in nodes:
                    if node["id"] not in seen:
                        seen.add(node["id"])
                        count += self._is_published_since(node["publishedAt"], since_ref, strict=True)
                has_next = page["hasNextPage"]
                cursor = page["endCursor"] if has_next else None
            except (KeyError, TypeError) as exc:
                raise ETLExtractionError("Invalid GitHub releases response") from exc
            if not has_next:
                return count if totals == {len(seen)} else None
            if not nodes or not cursor:
                raise ETLExtractionError("GitHub releases pagination is incomplete")
            if cursor in cursors:
                raise ETLExtractionError("GitHub releases pagination did not advance")
            cursors.add(cursor)
            if len(cursors) >= MAX_COLLECTION_PAGES:
                raise ETLExtractionError("GitHub releases pagination limit reached")
            time.sleep(REQUEST_SHORT_DELAY_SECONDS)

    def _count_releases_since(self, repo_path):
        since_ref = pd.to_datetime(FECHA_INICIO_ISO, errors="coerce", utc=True)
        if pd.isna(since_ref):
            if self.strict_recovery:
                raise ETLExtractionError("Invalid release observation window")
            return 0

        if self.strict_recovery:
            # Completeness is proven by matching totalCount, never by assuming an order.
            for _ in range(2):
                count = self._read_release_connection(repo_path, since_ref)
                if count is not None:
                    return count
            raise ETLExtractionError("GitHub releases pagination is incomplete")

        # Legacy runs may be anonymous, which GraphQL rejects: keep REST and say when it is partial.
        return sum(self._is_published_since(release.get("published_at"), since_ref, strict=False)
                   for releases in self._pages_or_partial(repo_path, "releases", {"per_page": PER_PAGE})
                   for release in releases)

    def _collect_framework_metrics(self, framework, repo_path):
        total_commits = 0
        monthly_counts = {}
        unique_contributors = set()
        seen_commits = set()

        # GitHub selects by committer date, both limits included; months must use that same date.
        params = {"since": FECHA_INICIO_ISO, "until": FECHA_FIN_ISO, "per_page": PER_PAGE}
        since, until = self._commit_moment(FECHA_INICIO_ISO), self._commit_moment(FECHA_FIN_ISO)
        # Listing from one fixed commit keeps pages stable while new commits arrive.
        head = next(self._pages_or_partial(repo_path, "commits", {"per_page": 1}), [])
        if head:
            pinned = head[0].get("sha") if isinstance(head[0], dict) else None
            if pinned:
                params["sha"] = pinned
            elif self.strict_recovery:
                raise ETLExtractionError("GitHub commit identity is invalid or duplicated")

        for commits in self._pages_or_partial(repo_path, "commits", params):
            for commit in commits:
                sha = commit.get("sha") if isinstance(commit, dict) else None
                if self.strict_recovery and (not isinstance(sha, str)
                        or not re.fullmatch(r"[0-9a-f]{40}", sha) or sha in seen_commits):
                    raise ETLExtractionError("GitHub commit identity is invalid or duplicated")
                if sha is not None and sha in seen_commits:
                    continue
                seen_commits.add(sha)
                commit_author = commit.get("commit", {}).get("author", {}) or {}
                commit_committer = commit.get("commit", {}).get("committer", {}) or {}
                committed = self._commit_moment(commit_committer.get("date"))
                if self.strict_recovery and committed is None:
                    raise ETLExtractionError("GitHub commit has no valid committer date")
                if committed is not None and not since <= committed <= until:
                    if self.strict_recovery:
                        raise ETLExtractionError("GitHub commit is outside the observation window")
                    continue
                total_commits += 1
                # Only legacy runs reach the author date: strict recovery already required the other.
                dated = committed or self._commit_moment(commit_author.get("date"))
                if dated:
                    month_label = dated.strftime("%Y-%m")
                    monthly_counts[month_label] = monthly_counts.get(month_label, 0) + 1

                author = commit.get("author") or {}
                login = str(author.get("login", "")).strip().lower()
                if login:
                    unique_contributors.add(f"login:{login}")
                else:
                    email = str(commit_author.get("email", "")).strip().lower()
                    name = str(commit_author.get("name", "")).strip().lower()
                    if email or name:
                        unique_contributors.add(f"anon:{email}|{name}")

        merged_prs = self._count_search_items(
            f"repo:{repo_path} is:pr is:merged merged:{FECHA_INICIO_STR}..{FECHA_FIN_STR}"
        )
        closed_issues = self._count_search_items(
            f"repo:{repo_path} is:issue closed:{FECHA_INICIO_STR}..{FECHA_FIN_STR}"
        )
        releases_count = self._count_releases_since(repo_path)

        return {
            "framework": framework,
            "repo": repo_path,
            "commits_2025": total_commits,
            "active_contributors": len(unique_contributors),
            "merged_prs": merged_prs,
            "closed_issues": closed_issues,
            "releases_count": releases_count,
            "monthly_commits": monthly_counts,
        }

    def _build_monthly_framework_rows(self, framework, repo_path, monthly_counts):
        month_range = (
            pd.period_range(
                start=FECHA_INICIO_STR[:7],
                end=FECHA_FIN_STR[:7],
                freq="M",
            )
            .astype(str)
            .tolist()
        )
        return [
            {
                "framework": framework,
                "repo": repo_path,
                "month": month_label,
                "commits": int(monthly_counts.get(month_label, 0)),
            }
            for month_label in month_range
        ]

    def analizar_commits_frameworks(self):
        """Analiza la actividad de commits de frameworks frontend."""
        self.logger.info("PREGUNTA 2: Analizando commits de frameworks...")

        commits_prev_map, previous_snapshot_date = self._load_previous_commits_map()
        if previous_snapshot_date:
            self.logger.info(
                "Comparando contra snapshot historico anterior: %s",
                previous_snapshot_date,
            )

        commits_data = []
        monthly_rows = []

        for framework, repo_path in FRAMEWORK_REPOS.items():
            self.logger.info(f"  Analizando {framework} ({repo_path})...")
            metrics = self._collect_framework_metrics(framework, repo_path)
            previous_commits = commits_prev_map.get(framework)
            delta_commits = (
                metrics["commits_2025"] - previous_commits
                if previous_commits is not None
                else None
            )
            growth_pct = self._compute_growth(
                metrics["commits_2025"],
                previous_commits,
            )
            trend_direction = self._compute_trend_direction(delta_commits)
            commits_data.append({
                "framework": framework,
                "repo": repo_path,
                "commits_2025": metrics["commits_2025"],
                "active_contributors": metrics["active_contributors"],
                "merged_prs": metrics["merged_prs"],
                "closed_issues": metrics["closed_issues"],
                "releases_count": metrics["releases_count"],
                "commits_prev": previous_commits,
                "delta_commits": delta_commits,
                "growth_pct": growth_pct,
                "trend_direction": trend_direction,
            })
            monthly_rows.extend(
                self._build_monthly_framework_rows(
                    framework=framework,
                    repo_path=repo_path,
                    monthly_counts=metrics["monthly_commits"],
                )
            )
            self.logger.info(
                "  %s: commits=%s contributors=%s prs=%s issues=%s releases=%s",
                framework,
                metrics["commits_2025"],
                metrics["active_contributors"],
                metrics["merged_prs"],
                metrics["closed_issues"],
                metrics["releases_count"],
            )

        if not commits_data:
            raise ETLExtractionError("No se pudo extraer datos de commits de ningun framework")

        df_commits = pd.DataFrame(commits_data)
        df_commits = df_commits.sort_values("commits_2025", ascending=False).reset_index(drop=True)
        df_commits["ranking"] = range(1, len(df_commits) + 1)
        df_commits = df_commits[
            [
                "framework",
                "repo",
                "commits_2025",
                "active_contributors",
                "merged_prs",
                "closed_issues",
                "releases_count",
                "commits_prev",
                "delta_commits",
                "growth_pct",
                "trend_direction",
                "ranking",
            ]
        ]

        self.logger.info("Ranking de Frameworks Frontend por Commits:")
        for _, row in df_commits.iterrows():
            self.logger.info(
                "  #%s %s: %s commits (delta=%s)",
                row["ranking"],
                row["framework"],
                row["commits_2025"],
                row["delta_commits"] if not pd.isna(row["delta_commits"]) else "N/A",
            )

        self.guardar_csv(df_commits, "github_commits")

        df_monthly = pd.DataFrame(monthly_rows)
        if not df_monthly.empty:
            df_monthly = df_monthly.sort_values(
                ["framework", "month"],
                ascending=[True, True],
            ).reset_index(drop=True)
            self.guardar_csv(df_monthly, "github_commits_monthly")

    def analizar_correlacion(self):
        """Analiza la correlación entre Stars y Contributors."""
        self.logger.info("PREGUNTA 3: Analizando correlacion Stars vs Contributors...")

        if self.df_repos is None or self.df_repos.empty:
            raise ETLValidationError("DataFrame de repos vacio, no se puede analizar correlacion")

        correlacion_data = []
        total = min(100, len(self.df_repos))

        count = 0
        for _, row in self.df_repos.head(total).iterrows():
            count += 1
            repo_name = row["repo_name"]
            self.logger.info(f"  [{count}/{total}] {repo_name}...")

            max_retries = HTTP_MAX_RETRIES
            success = False
            response = None

            for attempt in range(max_retries):
                try:
                    response = requests.get(
                        f"{GITHUB_API_BASE}/repos/{repo_name}/contributors",
                        headers=GITHUB_HEADERS,
                        params={"per_page": 1, "anon": "true"},
                        timeout=REQUEST_TIMEOUT_SECONDS
                    )

                    if response.status_code == 200:
                        success = True
                        break
                    elif response.status_code == 403:
                        if self.esperar_rate_limit(response):
                            continue
                        else:
                            self.logger.warning(" Rate limit, esperando backoff...")
                            time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (attempt + 1))
                    else:
                        self.logger.error(f" Error: {response.status_code}")
                        break
                except requests.exceptions.RequestException as e:
                    self.logger.warning(f" Error de red, reintento {attempt + 1}/{max_retries}: {e}")
                    time.sleep(HTTP_RETRY_BACKOFF_SECONDS * (attempt + 1))

            if success and response:
                contributor_items = response.json()
                if self.strict_recovery and not isinstance(contributor_items, list):
                    raise ETLExtractionError("Invalid GitHub contributors response")
                contributors = len(contributor_items)

                link_header = response.headers.get("Link", "")
                if "last" in link_header:
                    match = re.search(r'page=(\d+)>; rel="last"', link_header)
                    if match:
                        contributors = int(match.group(1))
                    elif self.strict_recovery:
                        raise ETLExtractionError("Invalid GitHub contributors pagination")
                elif self.strict_recovery and 'rel="next"' in link_header:
                    raise ETLExtractionError("Incomplete GitHub contributors pagination")

                correlacion_data.append({
                    "repo_name": repo_name,
                    "stars": row["stars"],
                    "contributors": contributors,
                    "language": row["language"]
                })
                self.logger.info(f"    {contributors} contributors")
            else:
                if self.strict_recovery:
                    raise ETLExtractionError("GitHub contributors request failed")
                self.logger.warning("    No se pudo obtener contributors")
                correlacion_data.append({
                    "repo_name": repo_name,
                    "stars": row["stars"],
                    "contributors": 0,
                    "language": row["language"]
                })

            time.sleep(REQUEST_SHORT_DELAY_SECONDS)

        df_correlacion, correlacion = self._build_correlation_dataframe(correlacion_data)

        if len(df_correlacion) > 0:
            self.logger.info(f"Coeficiente de correlacion: {correlacion:.4f}")

            if correlacion > 0.7:
                self.logger.info("  Correlacion FUERTE positiva")
            elif correlacion > 0.4:
                self.logger.info("  Correlacion MODERADA positiva")
            elif correlacion > 0:
                self.logger.info("  Correlacion DEBIL positiva")
            else:
                self.logger.info("  Correlacion negativa o nula")

        self.guardar_csv(df_correlacion, "github_correlacion")


def main():
    """Punto de entrada para el pipeline ETL de GitHub."""
    etl = GitHubETL(strict_recovery=strict_recovery_requested())
    etl.ejecutar()


if __name__ == "__main__":
    main()
