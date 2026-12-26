"""Build an isolated recovery core bundle from independently pinned bytes.

The caller must obtain the expected digests and summaries from a trusted
current-run source; this module does not authenticate that source.
"""

import hashlib
import io
import json
import math
import re
from datetime import datetime
from pathlib import Path

import export_history_json as bridges
import pandas as pd
from config.csv_contract import CSV_SCHEMA_CONTRACT
from config.run_manifest_public_contract import GITHUB_NON_CLASSIFIABLE_LANGUAGE_TAGS
from exceptions import ETLValidationError
from generate_run_manifest import generate_manifest_from_final_bridges
from quality.community_recovery import _read, _snapshot, build_recovery_manifest
from quality.source_freshness import (
    REQUIRED_SOURCE_DATASETS,
    parse_recovery_utc,
    recovery_execution_time,
)
from validador import validar_dataframe

CORE_PATHS = tuple(
    f"datos/latest/{dataset}.csv"
    for source in ("github", "stackoverflow")
    for dataset in REQUIRED_SOURCE_DATASETS[source]
)

PUBLIC_DATASETS = (
    "github_lenguajes", "github_commits_frameworks", "github_correlacion",
    "so_volumen_preguntas", "so_tasa_aceptacion", "so_tendencias_mensuales",
)
BRIDGE_BUILDERS = {
    "github_frameworks_history.json": ("github_commits_frameworks", bridges.build_github_frameworks_history),
    "github_correlacion_history.json": ("github_correlacion", bridges.build_github_correlation_history),
    "so_volumen_history.json": ("so_volumen_preguntas", bridges.build_so_volume_history),
    "so_aceptacion_history.json": ("so_tasa_aceptacion", bridges.build_so_acceptance_history),
    "so_tendencias_history.json": ("so_tendencias_mensuales", bridges.build_so_trends_history),
}
REQUIRED_COLUMNS = {
    "github_lenguajes": {"lenguaje", "repos_count", "porcentaje"},
    "github_commits_frameworks": {"framework", "commits_2025"},
    "github_commits_frameworks_monthly": {"framework", "month", "commits"},
    "github_correlacion": {"repo_name", "stars", "contributors"},
    "so_volumen_preguntas": {"lenguaje", "preguntas_nuevas_2025"},
    "so_tasa_aceptacion": {"tecnologia", "total_preguntas", "respuestas_aceptadas", "tasa_aceptacion_pct"},
    "so_tendencias_mensuales": {"mes"},
}
NUMERIC_COLUMNS = {
    "github_lenguajes": ("repos_count", "porcentaje"),
    "github_commits_frameworks": ("commits_2025",),
    "github_commits_frameworks_monthly": ("commits",),
    "github_correlacion": ("stars", "contributors"),
    "so_volumen_preguntas": ("preguntas_nuevas_2025",),
    "so_tasa_aceptacion": ("total_preguntas", "respuestas_aceptadas", "tasa_aceptacion_pct"),
}
IDENTITY_COLUMNS = {
    "github_lenguajes": ("lenguaje",), "github_commits_frameworks": ("framework",),
    "github_commits_frameworks_monthly": ("framework", "month"),
    "github_correlacion": ("repo_name",), "so_volumen_preguntas": ("lenguaje",),
    "so_tasa_aceptacion": ("tecnologia",), "so_tendencias_mensuales": ("mes",),
}
UI_JSON = set(BRIDGE_BUILDERS) | {"github_lenguajes_public.json", "history_index.json", "home_highlights.json"}


def _public_so_trends_csv(data, updated_at):
    """Remove future zero placeholders from public recovery data only."""
    frame = pd.read_csv(io.BytesIO(data))
    month = parse_recovery_utc(updated_at).strftime("%Y-%m")
    observed = frame[frame["mes"].astype(str) <= month]
    if len(observed) == len(frame):
        return data
    return observed.to_csv(index=False, lineterminator="\n").encode("utf-8")


def _check_monthly_commits(destination):
    """Each framework total and its monthly series describe the same commits, or nothing is built."""
    totals, monthly = (pd.read_csv(destination / f"datos/latest/{name}.csv")
                       for name in ("github_commits_frameworks", "github_commits_frameworks_monthly"))
    declared = totals.set_index(totals["framework"].astype(str).str.strip())["commits_2025"]
    summed = monthly.groupby(monthly["framework"].astype(str).str.strip())["commits"].sum()
    if not declared.index.is_unique or declared.to_dict() != summed.to_dict():
        raise ValueError("GitHub monthly commits differ from the framework totals")


def export_recovery_assets(destination, summaries, generated_at):
    """Export current-only core assets inside the caller's exclusive directory."""
    destination = Path(destination)
    timestamps = {s["dataset"]: s["updated_at_utc"] for s in summaries}
    index = {"datasets": [], "recovery_timestamps": timestamps}
    output = destination / "frontend/assets/data"
    canonical = {}
    for dataset, key in (("github_repos_2025", "github_repos"), ("github_ai_repos_insights", "github_ai_insights")):
        frame = pd.read_csv(destination / f"datos/latest/{dataset}.csv")
        if frame.empty or not set(CSV_SCHEMA_CONTRACT[key]["required_columns"]).issubset(frame.columns):
            raise ValueError("Invalid canonical dataset schema: " + dataset)
        checked = frame.copy()
        if key == "github_repos":
            # Empty language is a supported unclassifiable repository in the manifest contract.
            checked["language"] = checked["language"].fillna("")
        try:
            validar_dataframe(checked, key, strict=True, validate_types=True)
        except ETLValidationError as exc:
            raise ValueError("Invalid canonical dataset: " + dataset) from exc
        canonical[dataset] = frame
    ai = canonical["github_ai_repos_insights"]
    if len(ai) != 1 or int(ai.iloc[0]["total_repos_analizados"]) != len(canonical["github_repos_2025"]):
        raise ValueError("GitHub analyzed repository count mismatch")
    total = int(ai.iloc[0]["total_repos_analizados"])
    detected = int(ai.iloc[0]["repos_ai_detectados"])
    percent = float(ai.iloc[0]["porcentaje_ai"])
    if detected < 0 or detected > total or not math.isfinite(percent) or abs(percent - round(detected / total * 100, 2)) > 0.01:
        raise ValueError("Contradictory GitHub AI counts")
    for dataset, required in REQUIRED_COLUMNS.items():
        frame = pd.read_csv(destination / f"datos/latest/{dataset}.csv")
        if frame.empty or not required.issubset(frame.columns):
            raise ValueError("Invalid recovery bridge columns: " + dataset)
        if dataset == "so_tendencias_mensuales" and not bridges._is_valid_so_trends_df(frame):
            raise ValueError("Invalid recovery bridge columns: " + dataset)
        if dataset == "so_tendencias_mensuales":
            months = frame["mes"].astype(str)
            if months.duplicated().any() or not months.str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
                raise ValueError("Invalid Stack Overflow months")
        if dataset in ("github_commits_frameworks_monthly", "so_tendencias_mensuales"):
            column = "month" if dataset.startswith("github") else "mes"
            months = frame[column].astype(str)
            if not months.str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
                raise ValueError("Invalid monthly period")
            try:
                for month in months:
                    datetime.strptime(month, "%Y-%m")
            except ValueError as exc:
                raise ValueError("Invalid monthly period") from exc
            if dataset.startswith("github"):
                keys = pd.DataFrame({"framework": frame["framework"].astype(str).str.strip(), "month": months})
                if keys.duplicated().any():
                    raise ValueError("Duplicate GitHub framework month")
        for column in IDENTITY_COLUMNS[dataset]:
            if frame[column].isna().any() or frame[column].astype(str).str.strip().eq("").any():
                raise ValueError("Invalid recovery bridge identity: " + dataset)
        numeric = NUMERIC_COLUMNS.get(dataset, ())
        if dataset == "so_tendencias_mensuales":
            numeric = tuple(column for column in frame.columns if column != "mes")
        for column in numeric:
            values = pd.to_numeric(frame[column], errors="raise")
            if values.isna().any() or (values < 0).any() or not values.map(math.isfinite).all():
                raise ValueError("Invalid recovery bridge values: " + dataset)
            if column not in ("porcentaje", "tasa_aceptacion_pct") and (values % 1 != 0).any():
                raise ValueError("Fractional recovery count: " + dataset)
        if dataset in ("github_commits_frameworks_monthly", "so_tendencias_mensuales"):
            observed_month = parse_recovery_utc(timestamps[dataset]).strftime("%Y-%m")
            future = frame["month" if dataset.startswith("github") else "mes"].astype(str) > observed_month
            if future.any() and any((pd.to_numeric(frame.loc[future, column]) > 0).any() for column in numeric):
                raise ValueError("Future monthly data: " + dataset)
        if dataset == "github_lenguajes" and (pd.to_numeric(frame["porcentaje"]) > 100).any():
            raise ValueError("Invalid GitHub language percentages")
        if dataset == "github_lenguajes" and pd.to_numeric(frame["repos_count"]).sum() > len(canonical["github_repos_2025"]):
            raise ValueError("GitHub language count exceeds repository count")
        if dataset == "github_lenguajes":
            languages = canonical["github_repos_2025"]["language"].fillna("").astype(str).str.strip()
            languages = languages[~languages.str.lower().isin(GITHUB_NON_CLASSIFIABLE_LANGUAGE_TAGS) & languages.ne("")]
            counts = languages.value_counts()
            if not len(languages) or frame["lenguaje"].duplicated().any():
                raise ValueError("Invalid GitHub language coverage")
            for row in frame.itertuples(index=False):
                label = str(row.lenguaje).strip()
                count = int(row.repos_count)
                if count != int(counts.get(label, 0)) or abs(float(row.porcentaje) - round(count / len(languages) * 100, 2)) > 0.01:
                    raise ValueError("Contradictory GitHub language metrics")
        if dataset == "so_tasa_aceptacion":
            total = pd.to_numeric(frame["total_preguntas"])
            accepted = pd.to_numeric(frame["respuestas_aceptadas"])
            reported = pd.to_numeric(frame["tasa_aceptacion_pct"])
            expected = (accepted.div(total.where(total != 0)).fillna(0) * 100).round(2)
            if (accepted > total).any() or (reported > 100).any() or ((reported - expected).abs() > 0.01).any():
                raise ValueError("Contradictory Stack Overflow acceptance values")
    _check_monthly_commits(destination)
    for dataset in PUBLIC_DATASETS:
        data = (destination / f"datos/latest/{dataset}.csv").read_bytes()
        if dataset == "so_tendencias_mensuales":
            data = _public_so_trends_csv(data, timestamps[dataset])
        (output / f"{dataset}.csv").write_bytes(data)
    languages = bridges.build_github_languages_public(
        destination, recovery_source_updated_at_utc=timestamps["github_lenguajes"],
    )
    if not languages["languages"]:
        raise ValueError("Invalid recovery GitHub languages")
    payloads = {"github_lenguajes_public.json": languages}
    for name, (dataset, builder) in BRIDGE_BUILDERS.items():
        payload = builder(destination, index)
        if payload.get("source_mode") != "latest":
            raise ValueError("Invalid recovery bridge: " + dataset)
        if dataset == "so_tendencias_mensuales":
            observed = pd.read_csv(output / f"{dataset}.csv")
            payload.update(bridges._build_so_trends_history_payload(observed))
        payloads[name] = payload
    history = bridges.build_history_index(destination)
    history["generated_at_utc"] = generated_at
    payloads["history_index.json"] = history
    payloads["home_highlights.json"] = bridges.build_home_highlights_payload(
        github_languages_payload=languages,
        github_frameworks_payload=payloads["github_frameworks_history.json"],
        github_correlation_payload=payloads["github_correlacion_history.json"],
        reddit_sentiment_payload={}, reddit_topics_payload={}, reddit_intersection_payload={},
        so_volume_payload=payloads["so_volumen_history.json"],
        so_acceptance_payload=payloads["so_aceptacion_history.json"],
        so_trends_payload=payloads["so_tendencias_history.json"],
    )
    encoded = {}
    for name, payload in payloads.items():
        payload["generated_at_utc"] = generated_at
        encoded[name] = (json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False) + "\n").encode("utf-8")
        (output / name).write_bytes(encoded[name])
    return encoded


def build_core_recovery_bundle(source, destination, *, summaries, expected_sha256, clock=None,
                               include_ui=False, historical_root=None, historical_archive=None):
    """Create a new bundle; the explicit digest map is an external trust input.

    clock is for deterministic fixtures only. A production caller must use the
    default real clock, authenticate inputs independently, and exclusively control
    the destination. Admission must recheck the bytes before publication.
    """
    source = Path(source).resolve(strict=True)
    destination = Path(destination).resolve(strict=False)
    if destination == source or source in destination.parents or destination in source.parents:
        raise ValueError("Bundle must be isolated from the source")
    if not isinstance(expected_sha256, dict) or set(expected_sha256) != set(CORE_PATHS):
        raise ValueError("Independent core digest map required")
    if (historical_root is None) != (historical_archive is None):
        raise ValueError("Historical source and independent archive evidence must be supplied together")
    community_state = "historical" if historical_archive is not None else "unavailable"
    historical = {}
    if historical_archive is not None:
        archive_root = Path(historical_root).resolve(strict=True)
        frozen = _snapshot(archive_root, historical_archive)
        historical = {path.relative_to(archive_root).as_posix(): data for path, data in frozen.items()}
    snapshot = {}
    for name in CORE_PATHS:
        digest = expected_sha256[name]
        if not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest):
            raise ValueError("Invalid core digest")
        data = _read(source, name)
        if hashlib.sha256(data).hexdigest() != digest:
            raise ValueError("Core identity mismatch: " + name)
        snapshot[name] = data
    destination.mkdir(exist_ok=False)
    for name, data in snapshot.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    for name, data in historical.items():
        path = destination / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    def verify_destination():
        for name, digest in expected_sha256.items():
            if hashlib.sha256(_read(destination, name)).hexdigest() != digest:
                raise ValueError("Bundle core identity mismatch: " + name)
        for name, data in historical.items():
            if _read(destination, name) != data:
                raise ValueError("Historical evidence identity mismatch: " + name)

    verify_destination()
    output = destination / "frontend/assets/data"
    output.mkdir(parents=True, exist_ok=True)
    try:
        now = recovery_execution_time(clock)
        expected_manifest = build_recovery_manifest(
            destination, community_state=community_state, canonical_summaries=summaries,
            archive=historical_archive, clock=lambda: now,
        )
        dataset = "github_commits_frameworks_monthly"
        monthly = pd.read_csv(io.BytesIO(snapshot[f"datos/latest/{dataset}.csv"]))
        if "month" not in monthly:
            raise ValueError("Missing GitHub monthly period")
        months = monthly["month"].astype(str)
        if not months.str.fullmatch(r"\d{4}-(0[1-9]|1[0-2])").all():
            raise ValueError("Invalid GitHub monthly period")
        try:
            for month in months:
                datetime.strptime(month, "%Y-%m")
        except ValueError as exc:
            raise ValueError("Invalid GitHub monthly period") from exc
        timestamp = next(s["updated_at_utc"] for s in expected_manifest["dataset_summaries"] if s["dataset"] == dataset)
        if (months > parse_recovery_utc(timestamp).strftime("%Y-%m")).any():
            raise ValueError("Future monthly data: " + dataset)
        result = generate_manifest_from_final_bridges(
            destination, output_dirs=[output], require_metadata=True,
            recovery={"community_state": community_state, "canonical_summaries": summaries,
                      "archive": historical_archive, "clock": lambda: now},
        )
        if result["valid"] is not True:
            raise ValueError("Invalid recovery manifest")
        manifest = json.loads((output / "run_manifest.json").read_bytes())
        if manifest != expected_manifest:
            raise ValueError("Recovery manifest does not match trusted inputs")
        if include_ui:
            manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
            (output / "run_manifest.json").write_bytes(manifest_bytes)
            generated = export_recovery_assets(destination, summaries, manifest["generated_at_utc"])
            generated["run_manifest.json"] = manifest_bytes
        verify_destination()
        expected = set(CORE_PATHS) | set(historical) | {"frontend/assets/data/run_manifest.json"}
        if include_ui:
            expected.update("frontend/assets/data/" + name for name in UI_JSON)
            expected.update("frontend/assets/data/" + dataset + ".csv" for dataset in PUBLIC_DATASETS)
            for dataset in PUBLIC_DATASETS:
                canonical = snapshot[f"datos/latest/{dataset}.csv"]
                if dataset == "so_tendencias_mensuales":
                    timestamp = next(s["updated_at_utc"] for s in summaries if s["dataset"] == dataset)
                    canonical = _public_so_trends_csv(canonical, timestamp)
                if _read(destination, f"frontend/assets/data/{dataset}.csv") != canonical:
                    raise ValueError("Public CSV identity mismatch: " + dataset)
            for name, data in generated.items():
                if _read(destination, f"frontend/assets/data/{name}") != data:
                    raise ValueError("Recovery JSON identity mismatch: " + name)
        actual = {p.relative_to(destination).as_posix() for p in destination.rglob("*") if p.is_file()}
        if actual != expected:
            raise ValueError("Unexpected recovery bundle paths")
    except Exception:
        (output / "run_manifest.json").unlink(missing_ok=True)
        raise
    return destination
