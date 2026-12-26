"""Render a report edition: dashboard (HTML), PDF report, one-pager and Methodology page.

The report module (reports/<id>/report.py) builds a Page; the shared "standard" templates draw it.
"""

import json
import re
import shutil
from dataclasses import asdict, is_dataclass
from datetime import date
from pathlib import Path

import plotly.offline
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import escape

from factory.commentary import load_commentary
from factory.page import BarChart, Cards, CountryCompare, LineChart, Page, TextColumns
from factory.pdf import html_to_pdf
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
    paths["metodologia"] = out_dir / "metodologia.html"
    module = load_report_module(report_id, "report", root)
    paths["metodologia"].write_text(
        env.get_template("metodologia.html").render(
            **context,
            methodology=markdown_to_html(
                (root / "reports" / report_id / "methodology.md").read_text(encoding="utf-8")
            ),
            cycles=module.methodology_cycles(root / "reports" / report_id / "reference", facts),
            facts=module.fact_lines(facts),
            quality=_quality(root, report_id),
        ),
        encoding="utf-8",
    )
    for name, template in (("informe", "print.html"), ("onepager", "onepager.html")):
        html_path = out_dir / f"{name}.html"
        html_path.write_text(
            env.get_template(template).render(
                **context,
                methodology=markdown_to_html(
                    (root / "reports" / report_id / "methodology.md").read_text(encoding="utf-8")
                ),
                facts=module.fact_lines(facts),
                quality=_quality(root, report_id),
            ),
            encoding="utf-8",
        )
        paths[name] = html_to_pdf(html_path, out_dir / f"{name}.pdf")
    paths["facts"].write_text(
        json.dumps({"edition": edition, **facts}, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return paths


def _quality(root: Path, report_id: str) -> dict:
    """Summary of the latest data run (factory data writes these files)."""
    runs = root / "data" / "runs"
    summary, issues, run_at = "Sin informe de calidad todavía", [], ""
    md = runs / f"quality-{report_id}.md"
    if md.exists():
        text = md.read_text(encoding="utf-8")
        found = re.search(r"🟢 \d+ · 🟡 \d+ · 🔴 \d+", text)
        summary = (
            f"Controles superados, avisos y errores del último control: {found.group()}"
            if found
            else summary
        )
        for line in text.splitlines():
            cells = [c.strip() for c in line.strip("|").split("|")]
            if cells and cells[0] in ("🟡", "🔴"):
                issues.append(" · ".join(cells[1:]))
    last = runs / "last_run.json"
    if last.exists():
        run_at = json.loads(last.read_text(encoding="utf-8")).get("run_at", "")[:10]
    return {"summary": summary, "issues": issues, "run_at": run_at}


def markdown_to_html(text: str) -> str:
    """The small Markdown subset of methodology files: ## headings, - lists, **bold**, links."""

    def inline(line: str) -> str:
        line = str(escape(line))
        line = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", line)
        line = re.sub(r"\[([^\]]+)\]\((https://[^)\s]+)\)", r'<a href="\2">\1</a>', line)
        return re.sub(r"(\d) %", "\\1\u00a0%", line)

    html, in_list = [], False
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("- "):
            if not in_list:
                html.append("<ul>")
                in_list = True
            html.append(f"<li>{inline(line[2:])}</li>")
            continue
        if in_list:
            html.append("</ul>")
            in_list = False
        if line.startswith("## "):
            html.append(f"<h2>{inline(line[3:])}</h2>")
        elif line:
            html.append(f"<p>{inline(line)}</p>")
    if in_list:
        html.append("</ul>")
    return "\n".join(html)


def _disclaimer_html(markdown: str, published: date) -> str:
    """The shared notice (Markdown with **bold**) with the © year of the publication date."""
    text = str(escape(markdown.strip()))
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"© \d{4}", f"© {published.year}", text)
    return "<br><br>".join(p.replace("\n", " ") for p in text.split("\n\n"))
