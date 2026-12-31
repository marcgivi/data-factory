"""Data structures shared by every stage of the pipeline."""

from dataclasses import dataclass
from typing import Literal
from urllib.parse import parse_qs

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

    def for_geo(self, geo: str) -> str:
        """Id of one country in a source that returns several per request (Eurostat)."""
        return f"{self.series_id}_{geo}".lower()

    @property
    def expanded_ids(self) -> list[str]:
        """Every series id that this entry must produce."""
        if self.source != "eurostat":
            return [self.series_id]
        geos = parse_qs(self.key.partition("?")[2]).get("geo", [])
        return [self.for_geo(geo) for geo in geos]


@dataclass
class ReportConfig:
    """A report definition, loaded from ``reports/<report_id>/config.yaml``."""

    report_id: str
    title_es: str
    start: str
    series: list[SeriesSpec]
    reconcile: list[tuple[str, str]]
    tolerance_pp: float
    # One sentence for the home page; {inicio} is filled with the first year of the data.
    description_es: str | None = None


@dataclass
class CheckResult:
    """Outcome of one quality check. ``series_id`` is None when it covers the whole table."""

    level: int
    name: str
    series_id: str | None
    status: Literal["pass", "warn", "fail"]
    detail: str
