"""Render a report edition: dashboard (HTML), PDF report, one-pager and Methodology page.

The report module (reports/<id>/report.py) builds a Page; the shared "standard" templates draw it.
"""

import json
import shutil
from dataclasses import asdict, is_dataclass
from datetime import date
from pathlib import Path

import plotly.offline
from jinja2 import Environment, FileSystemLoader, select_autoescape

from factory.commentary import load_commentary
from factory.page import BarChart, Cards, CountryCompare, LineChart, Page, TextColumns
from factory.reports import load_marts, load_report_module

STANDARD = Path("reports") / "_shared" / "templates" / "standard"
ASSETS = Path("reports") / "_shared" / "assets"


def _editions(root: Path, report_id: str, edition: str, label: str) -> list[tuple[str, str]]:
    """Published editions, newest first (Task 10 writes editions.json); always the current one."""
    path = root / "site" / report_id / "editions.json"
    known = []
    if path.exists():
        known = [(e["edition"], e["label"]) for e in json.loads(path.read_text(encoding="utf-8"))]
    if edition not in {e for e, _ in known}:
        known.append((edition, label))
    return sorted(known, reverse=True)


def _block_kind(block) -> str:
    kinds = {
        LineChart: "line",
        BarChart: "bar",
        Cards: "cards",
        TextColumns: "text",
        CountryCompare: "compare",
    }
    return kinds[type(block)]


def page_data(page: Page) -> dict:
    """What the browser needs to draw the charts: every chart block, as plain JSON."""
    blocks = []
    for section in page.sections:
        for block in section.blocks:
            if isinstance(block, LineChart | BarChart | CountryCompare):
                blocks.append({"kind": _block_kind(block), **asdict(block)})
    return {"edition": page.edition, "blocks": blocks}


def _environment(root: Path) -> Environment:
    env = Environment(
        loader=FileSystemLoader(root / STANDARD),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    env.globals["kind"] = _block_kind
    env.filters["is_dataclass"] = is_dataclass
    return env


def _copy_assets(root: Path, out_dir: Path) -> None:
    assets = out_dir / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    for path in (root / ASSETS).iterdir():
        shutil.copy(path, assets / path.name)
    plotly_js = assets / "plotly.min.js"
    if not plotly_js.exists():
        plotly_js.write_text(plotly.offline.get_plotlyjs(), encoding="utf-8")


def build(report_id: str, edition: str, published: date, root: Path) -> tuple[Page, dict]:
    report_dir = root / "reports" / report_id
    marts = load_marts(root / "data" / "curated" / report_id, edition)
    commentary = load_commentary(report_dir, edition)
    module = load_report_module(report_id, "report", root)
    label = f"{edition[:4]}-{edition[4:]}"
    editions = _editions(root, report_id, edition, label)
    page, facts = module.build_page(
        marts, edition, commentary, report_dir / "reference", published, editions
    )
    page.editions = [(e, page.edition_label if e == edition else lab) for e, lab in editions]
    return page, facts


def render_report(
    report_id: str, edition: str, out_dir: Path, published: date, root: Path = Path(".")
) -> dict[str, Path]:
    """Write every output of one edition into out_dir and return their paths."""
    root = root.resolve()
    page, facts = build(report_id, edition, published, root)
    out_dir.mkdir(parents=True, exist_ok=True)
    _copy_assets(root, out_dir)
    env = _environment(root)
    context = {
        "page": page,
        "data_json": json.dumps(page_data(page), ensure_ascii=False).replace("</", "<\\/"),
        "css": (root / STANDARD / "style.css").read_text(encoding="utf-8"),
        "js": (root / STANDARD / "report.js").read_text(encoding="utf-8"),
        "disclaimer": _disclaimer_html(page.disclaimer_html, published),
    }
    paths = {
        "dashboard": out_dir / "dashboard.html",
        "facts": out_dir / "facts.json",
    }
    paths["dashboard"].write_text(
        env.get_template("dashboard.html").render(**context), encoding="utf-8"
    )
    paths["facts"].write_text(
        json.dumps({"edition": edition, **facts}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return paths


def _disclaimer_html(markdown: str, published: date) -> str:
    """The shared notice (Markdown with **bold**) with the © year of the publication date."""
    import re

    from markupsafe import escape

    text = str(escape(markdown.strip()))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"© \d{4}", f"© {published.year}", text)
    return "<br><br>".join(p.replace("\n", " ") for p in text.split("\n\n"))
