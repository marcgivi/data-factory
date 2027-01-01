"""Render a report edition: dashboard (HTML), PDF report, one-pager and Methodology page.

The report module (reports/<id>/report.py) builds a Page; the shared "standard" templates draw it.
"""

import html
import json
import re
import shutil
import tempfile
from dataclasses import asdict, is_dataclass
from datetime import date
from pathlib import Path

import pandas as pd
import plotly.offline
import yaml
from jinja2 import Environment, FileSystemLoader, select_autoescape
from markupsafe import escape

from factory.commentary import load_commentary
from factory.config import load_report_config
from factory.fmt import month_abbr, month_name, pct
from factory.models import ReportConfig
from factory.page import BarChart, Cards, CountryCompare, LineChart, Page, TextColumns
from factory.pdf import html_to_pdf, html_to_png, pdf_pages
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


ONEPAGER_MODES = ("full", "two", "short")


def fit_onepager(render, count_pages) -> tuple[str, str | None]:
    """Spec §11.3: print the one-pager with the whole month commentary; if it takes more than one
    page, with two blocks and a pointer to the web report; then with the short text. Never fails:
    the last mode is kept even if it still overflows. Returns (mode, warning or None)."""
    for mode in ONEPAGER_MODES:
        pages = count_pages(render(mode))
        if pages == 1:
            break
    if mode == "full":
        return mode, None
    shown = {"two": "dos bloques", "short": "el texto corto"}[mode]
    return mode, f"El comentario no cabía en el one-pager: se ha impreso con {shown} ({pages} pág.)"


PHONE_SIZE = (1080, 1350)  # LinkedIn portrait 4:5 (spec §11.6)
PHONE_MONTHS = 120  # the chart of the phone image shows the last ten years
SHORT_TEXT_MAX = 330


def phone_context(page: Page, published: date, site_url: str | None) -> dict:
    """What the phone image shows: KPIs, the month headline and short text, the main chart."""
    chart = next(b for s in page.sections for b in s.blocks if isinstance(b, LineChart))
    lines = []
    for series in chart.series:
        if not series.visible:
            continue
        points = [(d, v) for d, v in zip(series.dates, series.values, strict=True) if v is not None]
        points = points[-PHONE_MONTHS:]
        lines.append(
            {
                "x": [d for d, _ in points],
                "y": [v for _, v in points],
                "color": series.color,
                "shape": series.shape,
                "decimals": series.decimals,
                "name": series.name,
            }
        )
    first = min(line["x"][0] for line in lines)
    last = max(line["x"][-1] for line in lines)
    year = int(first[:4]) + 1
    month_text = next(
        (b for s in page.sections for b in s.blocks if isinstance(b, TextColumns) and b.columns),
        None,
    )
    headline = ""
    if month_text:
        # "Noviembre de 2026: la inflación afloja…" -> "La inflación afloja…" (date is in the badge)
        headline = re.sub(r"^\w+ de \d{4}: ", "", month_text.title)
        headline = headline[:1].upper() + headline[1:]
    data = {
        "lines": lines,
        "from": first,
        "to": last,
        "tick0": f"{year + year % 2}-01-01",
        "target": chart.target,
    }
    edition = f"{page.edition[:4]}-{page.edition[4:]}"
    year_before, month_before = divmod(int(page.edition[:4]) * 12 + int(page.edition[4:]) - 2, 12)
    previous = f"{year_before}-{month_before + 1:02d}"
    before = f"{month_abbr(previous).capitalize()} {previous[2:4]}"
    return {
        "badge": f"{month_abbr(edition).capitalize()} {page.edition[:4]}",
        "headline": headline,
        "target_label": f"Objetivo del BCE: {pct(chart.target, 0)}"
        if chart.target is not None
        else "",
        # "▲ 0,075 puntos frente a octubre" -> "▲ 0,075 puntos vs Oct. 26" (short, as Marc asked)
        "deltas": [re.sub(r" frente a \w+$", "", k.delta) + f" vs {before}" for k in page.kpis],
        "legend": [(line["name"], line["color"]) for line in lines],
        "lines_json": json.dumps(data, ensure_ascii=False).replace("</", "<\\/"),
        "sources": page.sources_short,
        "year": published.year,
        "author": "Marc Gili Vicioso",
        "site_host": site_url.split("//", 1)[-1].rstrip("/") if site_url else "",
    }


def check_required(root: Path, report_id: str, edition: str) -> None:
    """Every series marked required_for_edition must reach the edition month, or nothing renders
    (a country late at Eurostat would otherwise drop out of the page without notice)."""
    cfg = load_report_config(root / "reports" / report_id / "config.yaml")
    staging = root / "data" / "staging" / report_id / "observations.csv"
    df = pd.read_csv(staging, usecols=["series_id", "date"], dtype=str)
    month = f"{edition[:4]}-{edition[4:]}"
    have = set(df.loc[df["date"] == month, "series_id"])
    late = [
        sid
        for spec in cfg.series
        if spec.required_for_edition
        for sid in spec.expanded_ids
        if sid not in have
    ]
    if late:
        raise ValueError(f"Faltan datos de {month} en series obligatorias: {', '.join(late)}")


def build(report_id: str, edition: str, published: date, root: Path) -> tuple[Page, dict]:
    report_dir = root / "reports" / report_id
    check_required(root, report_id, edition)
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


# Where an edition lives on the site, relative to site/<report>/ (spec 2026-12-30).
EDITIONS_DIR = "ediciones"


def edition_dir(edition: str) -> str:
    """'ediciones/202611': the edition's folder relative to site/<report>/."""
    return f"{EDITIONS_DIR}/{edition}"


OUTPUTS = {
    "dashboard": "dashboard.html",
    "metodologia": "metodologia.html",
    "informe": "informe.pdf",
    "onepager": "onepager.pdf",
    "facts": "facts.json",
    "avisos": "avisos.json",
    "imagen_movil": "imagen-movil.png",
    "imagen_enlace": "imagen-enlace.png",
}


def output_name(key: str, edition: str, suffix: bool) -> str:
    """dashboard.html, or dashboard-202611.html in the edition layout."""
    name = OUTPUTS[key]
    if not suffix:
        return name
    stem, dot, ext = name.rpartition(".")
    return f"{stem}-{edition}{dot}{ext}"


LINK_SIZE = (1200, 627)  # link preview image, 1.91:1 (spec 2026-12-31)


def report_description(cfg: ReportConfig) -> str:
    """The home-page sentence of a report, with {inicio} filled from the first month of data."""
    return (cfg.description_es or "").replace("{inicio}", cfg.start[:4])


def resolve_site_url(root: Path, site_url: str | None = None) -> str | None:
    """The public address of the site: the one given, else site.yaml's, else None."""
    if site_url is None and (Path(root) / "site.yaml").exists():
        site_url = yaml.safe_load((Path(root) / "site.yaml").read_text(encoding="utf-8")).get("url")
    return site_url.rstrip("/") if site_url else None


def og_tags(title: str, description: str, image_url: str, page_url: str) -> str:
    """Open Graph and Twitter tags for link previews (LinkedIn, WhatsApp…); "" without a site."""
    if not page_url or not image_url:
        return ""
    tags = [
        ("property", "og:title", title),
        ("property", "og:description", description),
        ("property", "og:image", image_url),
        ("property", "og:image:width", str(LINK_SIZE[0])),
        ("property", "og:image:height", str(LINK_SIZE[1])),
        ("property", "og:image:alt", f"{title}: las cifras clave del mes"),
        ("property", "og:url", page_url),
        ("property", "og:type", "article"),
        ("name", "twitter:card", "summary_large_image"),
    ]
    return "".join(
        f'<meta {attr}="{key}" content="{html.escape(value, quote=True)}">\n'
        for attr, key, value in tags
    )


def plain_text(text: str) -> str:
    """Commentary HTML as plain text (for link previews)."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", "", text)).split())


def link_context(page: Page, site_url: str | None) -> dict:
    """What the link image shows: the four KPIs with their change, sources and site address."""
    edition = f"{page.edition[:4]}-{page.edition[4:]}"
    year_before, month_before = divmod(int(page.edition[:4]) * 12 + int(page.edition[4:]) - 2, 12)
    previous = f"{year_before}-{month_before + 1:02d}"
    names = [s.strip() for s in page.sources_short.split(",") if s.strip()]
    sources = " y ".join([", ".join(names[:-1]), names[-1]]) if len(names) > 1 else "".join(names)
    return {
        "badge": f"{month_abbr(edition).capitalize()} {page.edition[:4]}",
        # "▲ 0,075 puntos frente a octubre" -> "▲ 0,075 puntos" (approved mock-up, 31 Dec 2026)
        "deltas": [re.sub(r" frente a \w+$", "", k.delta) for k in page.kpis],
        "note": f"Variación respecto a {month_name(previous)}",
        "sources": sources,
        "site_host": site_url.split("//", 1)[-1].rstrip("/") if site_url else "",
    }


def render_report(
    report_id: str,
    edition: str,
    out_dir: Path,
    published: date,
    root: Path = Path("."),
    site_url: str | None = None,
    *,
    suffix: bool = False,
    assets_href: str | None = None,
) -> dict[str, Path]:
    """Write every output of one edition into out_dir and return their paths.

    Everything is written to a temporary folder next to out_dir first (same depth, so relative
    asset paths work while rendering) and moved into out_dir only when every output exists, so a
    failed render never leaves a half-written folder.
    site_url: public address of the site; the PDFs link to it (without it they carry no links).
    suffix: edition layout (spec 2026-12-30): every output name ends in -AAAAMM and the print-only
        HTML files are not kept.
    assets_href: where the pages find fonts and plotly.js; None copies them to out_dir/assets.
    """
    root = root.resolve()
    out_dir = Path(out_dir).resolve()
    page, facts = build(report_id, edition, published, root)
    module = load_report_module(report_id, "report", root)
    report_dir = root / "reports" / report_id
    env = _environment(root)
    assets = assets_href or "assets"
    names = {key: output_name(key, edition, suffix) for key in OUTPUTS}
    css = (root / STANDARD / "style.css").read_text(encoding="utf-8")
    common = {
        "page": page,
        "assets": assets,
        "data_json": json.dumps(page_data(page), ensure_ascii=False).replace("</", "<\\/"),
        "css": css.replace("url(assets/", f"url({assets}/"),
        "js": (root / STANDARD / "report.js").read_text(encoding="utf-8"),
        "disclaimer": _disclaimer_html(page.disclaimer_html, published),
        "methodology": markdown_to_html(
            (report_dir / "methodology.md").read_text(encoding="utf-8")
        ),
        "cycles": module.methodology_cycles(report_dir / "reference", facts),
        "facts": module.fact_lines(facts),
        "quality": _quality(root, report_id),
    }
    site_url = resolve_site_url(root, site_url)
    web_links = {
        "methodology": names["metodologia"],
        "editions": "../../" if suffix else "../index.html",
        "pdf": names["informe"],
        "dashboard": names["dashboard"],
    }
    pdf_links = None
    web_report = None
    og = ""
    if site_url:
        # Where the edition lives once published: the PDFs always point there (spec 2026-12-30).
        base = f"{site_url.rstrip('/')}/{report_id}"
        methodology = output_name("metodologia", edition, True)
        pdf_links = {
            "methodology": f"{base}/{edition_dir(edition)}/{methodology}",
            "editions": f"{base}/",
        }
        # The one-pager points to its own edition, which never changes (review, 30 Dec 2026).
        dashboard = output_name("dashboard", edition, True)
        web_report = f"{base}/{edition_dir(edition)}/{dashboard}"
        image = output_name("imagen_enlace", edition, True)
        cfg = load_report_config(report_dir / "config.yaml")
        og = og_tags(
            f"{page.title} · {page.edition_label}",
            plain_text(page.short_text) or report_description(cfg),
            f"{base}/{edition_dir(edition)}/{image}",
            web_report,
        )

    out_dir.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out_dir.parent, prefix=".tmp-render-"))
    try:
        if assets_href is None:
            _copy_assets(root, tmp)
        for key, template in (("dashboard", "dashboard.html"), ("metodologia", "metodologia.html")):
            (tmp / names[key]).write_text(
                env.get_template(template).render(**common, links=web_links, og=og),
                encoding="utf-8",
            )
        informe = tmp / "informe.html"
        informe.write_text(
            env.get_template("print.html").render(**common, links=pdf_links), encoding="utf-8"
        )
        html_to_pdf(informe, tmp / names["informe"])

        def print_onepager(mode: str) -> Path:
            html_path = tmp / "onepager.html"
            html_path.write_text(
                env.get_template("onepager.html").render(
                    **common, links=pdf_links, mode=mode, web_report=web_report
                ),
                encoding="utf-8",
            )
            return html_to_pdf(html_path, tmp / names["onepager"])

        _, warning = fit_onepager(print_onepager, pdf_pages)
        if warning:
            page.warnings.append(warning)

        short = re.sub(r"<[^>]+>", "", page.short_text)
        if len(short) > SHORT_TEXT_MAX:
            page.warnings.append(
                f"El texto corto tiene {len(short)} caracteres (máximo {SHORT_TEXT_MAX}): "
                "puede no caber en la imagen para el móvil"
            )
        phone = tmp / "imagen-movil.html"
        phone.write_text(
            env.get_template("imagen-movil.html").render(
                page=page, assets=assets, **phone_context(page, published, site_url)
            ),
            encoding="utf-8",
        )
        html_to_png(phone, tmp / names["imagen_movil"], *PHONE_SIZE)
        link = tmp / "imagen-enlace.html"
        link.write_text(
            env.get_template("imagen-enlace.html").render(
                page=page, assets=assets, **link_context(page, site_url)
            ),
            encoding="utf-8",
        )
        html_to_png(link, tmp / names["imagen_enlace"], *LINK_SIZE)
        (tmp / names["avisos"]).write_text(
            json.dumps(page.warnings, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (tmp / names["facts"]).write_text(
            json.dumps({"edition": edition, **facts}, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if suffix:
            for print_only in (
                "informe.html",
                "onepager.html",
                "imagen-movil.html",
                "imagen-enlace.html",
            ):
                (tmp / print_only).unlink()
        out_dir.mkdir(parents=True, exist_ok=True)
        for item in tmp.iterdir():
            target = out_dir / item.name
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
            shutil.move(str(item), target)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return {key: out_dir / name for key, name in names.items()}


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
        return re.sub(r"(\d)[ \u00a0]%", r"\1%", line)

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
