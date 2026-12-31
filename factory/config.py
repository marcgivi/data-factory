"""Load and validate report definitions."""

import json
import re
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

from factory.models import ReportConfig, SeriesSpec

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schemas" / "report-config.schema.json"
ALLOWED_SOURCES = ("ecb", "eurostat", "ine")
# Fixed compositions go stale when a country joins the euro: use EA (Eurostat) or U2 (ECB).
FIXED_EURO_AREA = re.compile(r"EA\d+")


def load_report_config(path: Path) -> ReportConfig:
    """Read a config.yaml. Raises ValueError listing every problem found."""
    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise ValueError(f"invalid YAML: {exc}") from exc

    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    problems = [
        f"{error.json_path}: {error.message}"
        for error in Draft202012Validator(schema).iter_errors(raw)
    ]
    if problems:
        raise ValueError("; ".join(problems))

    series = [SeriesSpec(**item) for item in raw["series"]]
    problems = _check_series(series)
    if re.search(r"\d", raw.get("description_es", "").replace("{inicio}", "")):
        problems.append(
            "description_es: no figures typed by hand; use {inicio} for the first year of the data"
        )
    if problems:
        raise ValueError("; ".join(problems))

    return ReportConfig(
        report_id=raw["report_id"],
        title_es=raw["title_es"],
        start=raw["start"],
        series=series,
        reconcile=[(a, b) for a, b in raw["reconcile"]],
        tolerance_pp=raw["tolerance_pp"],
        description_es=raw.get("description_es"),
    )


def validate_all_configs(reports_dir: Path) -> list[str]:
    """Return one error per invalid ``<reports_dir>/*/config.yaml``; empty if all are valid."""
    errors = []
    for path in sorted(reports_dir.glob("*/config.yaml")):
        try:
            load_report_config(path)
        except ValueError as exc:
            errors.append(f"{path}: {exc}")
    return errors


def _check_series(series: list[SeriesSpec]) -> list[str]:
    """Rules that the JSON Schema cannot express."""
    problems = []
    seen = set()
    for spec in series:
        if spec.source not in ALLOWED_SOURCES:
            problems.append(f"{spec.series_id}: unknown source '{spec.source}'")
        if spec.series_id in seen:
            problems.append(f"duplicate series_id '{spec.series_id}'")
        seen.add(spec.series_id)
        for geo in FIXED_EURO_AREA.findall(spec.key):
            problems.append(f"{spec.series_id}: fixed euro-area composition {geo} in key")
    return problems
