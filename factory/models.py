"""Data structures shared by every stage of the pipeline."""

from dataclasses import dataclass
from typing import Literal

STAGING_COLUMNS: tuple[str, ...] = (
    "series_id",
    "date",
    "value",
    "unit",
    "freq",
    "source",
    "extracted_at",
)


@dataclass
class SeriesSpec:
    """One entry of a report's ``series`` list. Fields: schemas/report-config.schema.json."""

    series_id: str
    source: str
    key: str
    unit: str
    freq: str
    label_es: str
    min: float | None
    max: float | None
    max_monthly_jump: float | None
    required_for_edition: bool


@dataclass
class ReportConfig:
    """A report definition, loaded from ``reports/<report_id>/config.yaml``."""

    report_id: str
    title_es: str
    start: str
    series: list[SeriesSpec]
    reconcile: list[tuple[str, str]]
    tolerance_pp: float


@dataclass
class CheckResult:
    """Outcome of one quality check. ``series_id`` is None when it covers the whole table."""

    level: int
    name: str
    series_id: str | None
    status: Literal["pass", "warn", "fail"]
    detail: str
