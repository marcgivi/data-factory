"""The monthly commentary of a report: reports/<report_id>/commentary/AAAAMM.yaml."""

import html
import json
import re
from dataclasses import dataclass, field
from pathlib import Path

import jsonschema
import yaml

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "commentary.schema.json"


@dataclass
class Block:
    title: str
    text: str


@dataclass
class Source:
    name: str
    url: str


@dataclass
class Commentary:
    month_headline: str
    month_blocks: list[Block]
    countries_headline: str
    country_blocks: list[Block]
    kpi_notes: dict[str, str] = field(default_factory=dict)
    sources: list[Source] = field(default_factory=list)
    short_text: str = ""


def load_commentary(report_dir: Path, edition: str) -> Commentary | None:
    """None when the month has no commentary yet; ValueError naming the field when it is wrong."""
    path = report_dir / "commentary" / f"{edition}.yaml"
    if not path.exists():
        return None
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    try:
        jsonschema.validate(data, schema)
    except jsonschema.ValidationError as exc:
        where = ".".join(str(p) for p in exc.absolute_path) or "(root)"
        raise ValueError(f"{path.name}: {where}: {exc.message}") from exc
    return Commentary(
        month_headline=data["month_headline"],
        month_blocks=[Block(**b) for b in data["month_blocks"]],
        countries_headline=data["countries_headline"],
        country_blocks=[Block(**b) for b in data["country_blocks"]],
        kpi_notes=data.get("kpi_notes", {}),
        sources=[Source(**s) for s in data["sources"]],
        short_text=data.get("short_text", ""),
    )


def to_html(text: str) -> str:
    """Escape, turn **x** into bold and keep a number and its % on the same line."""
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    return re.sub(r"(\d) %", "\\1\u00a0%", escaped)
