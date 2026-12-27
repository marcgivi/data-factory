"""The monthly commentary of a report: reports/<report_id>/commentary/AAAAMM.yaml."""

import html
import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path

import jsonschema
import yaml

SCHEMA = Path(__file__).resolve().parents[1] / "schemas" / "commentary.schema.json"

# {{dato:inflacion.ES|cambio}} or {{fuente:tipo_deposito_nuevo}} (spec §11.1).
MARKER = re.compile(r"\{\{(dato|fuente):([^}|]+)((?:\|[a-zñ_]+)*)\}\}")


@dataclass
class Block:
    title: str
    text: str


@dataclass
class Source:
    name: str
    url: str


@dataclass
class Figure:
    """A figure that is not in our data, declared with its official source."""

    key: str
    text: str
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
    figures: list[Figure] = field(default_factory=list)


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
    for where, text in _texts(data):
        check_no_free_digits(text, f"{path.name}: {where}")
    return Commentary(
        month_headline=data["month_headline"],
        month_blocks=[Block(**b) for b in data["month_blocks"]],
        countries_headline=data["countries_headline"],
        country_blocks=[Block(**b) for b in data["country_blocks"]],
        kpi_notes=data.get("kpi_notes", {}),
        sources=[Source(**s) for s in data["sources"]],
        short_text=data.get("short_text", ""),
        figures=[Figure(k, f["text"], f["url"]) for k, f in data.get("figures", {}).items()],
    )


def to_html(text: str) -> str:
    """Escape, turn **x** into bold and keep a number and its % on the same line."""
    escaped = html.escape(text, quote=False)
    escaped = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", escaped)
    return re.sub(r"(\d) %", "\\1\u00a0%", escaped)


def _texts(data: dict):
    """Every field of the commentary that is read as text (sources and figures are citations)."""
    for key in ("month_headline", "countries_headline", "short_text"):
        if key in data:
            yield key, data[key]
    for group in ("month_blocks", "country_blocks"):
        for i, block in enumerate(data[group]):
            yield f"{group}.{i}.title", block["title"]
            yield f"{group}.{i}.text", block["text"]
    for key, note in data.get("kpi_notes", {}).items():
        yield f"kpi_notes.{key}", note


def check_no_free_digits(text: str, where: str) -> None:
    """Spec §11.1: a digit outside a marker is a figure typed by hand."""
    found = re.search(r"\d+(?:[.,]\d+)*", MARKER.sub("", text))
    if found:
        raise ValueError(
            f"{where}: cifra escrita a mano '{found.group()}': usa un marcador {{{{dato:…}}}} "
            "o {{fuente:…}}"
        )


def fill(text: str, resolve) -> str:
    """Replace every marker with its value; resolve(kind, key, modifiers) raises on unknown keys."""
    return MARKER.sub(
        lambda m: resolve(m.group(1), m.group(2).strip(), [x for x in m.group(3).split("|") if x]),
        text,
    )


def filled(commentary: Commentary, resolve) -> Commentary:
    """The commentary with every marker replaced by its value (spec §11.1)."""

    def f(text: str) -> str:
        return fill(text, resolve)

    return replace(
        commentary,
        month_headline=f(commentary.month_headline),
        countries_headline=f(commentary.countries_headline),
        short_text=f(commentary.short_text),
        month_blocks=[Block(f(b.title), f(b.text)) for b in commentary.month_blocks],
        country_blocks=[Block(f(b.title), f(b.text)) for b in commentary.country_blocks],
        kpi_notes={k: f(v) for k, v in commentary.kpi_notes.items()},
    )
