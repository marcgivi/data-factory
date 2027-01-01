"""Home page and editions pages of the site (spec 2026-12-30-editions-and-home-design.md).

Both are rebuilt from site/<report>/editions.json and each report's config.yaml: nothing on them is
typed by hand. Reports without published editions are left out of the home page.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, select_autoescape

from factory.config import load_report_config
from factory.fmt import date_long, month_name
from factory.models import ReportConfig
from factory.render import (
    _disclaimer_html,
    edition_dir,
    og_tags,
    output_name,
    report_description,
    resolve_site_url,
)

TEMPLATES = Path("reports") / "_shared" / "templates" / "site"
DISCLAIMER = Path("reports") / "_shared" / "disclaimer.md"
# Source codes of config.yaml, as readers know them, in the order the home page lists them.
SOURCE_NAMES = {"ecb": "BCE", "eurostat": "Eurostat", "ine": "INE", "bde": "BdE"}


@dataclass
class _Row:
    """What a card or an editions-page row shows for one edition."""

    report_id: str
    folder: str  # relative to the page, ends in "/"
    label: str  # "Noviembre de 2026"
    month: str  # "noviembre de 2026"
    published: str  # "8 de enero de 2027"
    dashboard: str
    pdf: str
    onepager: str
    methodology: str
    image: str


HOME_TITLE = "Fábrica de informes · Marc Gili Vicioso"
HOME_SUBTITLE = (
    "Análisis mensuales de la economía europea y española con datos de fuentes oficiales"
)


def _row(report_id: str, edition, prefix: str) -> _Row:
    e = edition.edition
    return _Row(
        report_id=report_id,
        folder=f"{prefix}{edition_dir(e)}/",
        label=edition.label,
        month=month_name(f"{e[:4]}-{e[4:]}"),
        published=date_long(date.fromisoformat(edition.published)),
        dashboard=output_name("dashboard", e, True),
        pdf=output_name("informe", e, True),
        onepager=output_name("onepager", e, True),
        methodology=output_name("metodologia", e, True),
        image=output_name("imagen_movil", e, True),
    )


def site_configs(root: Path) -> list[ReportConfig]:
    """Every report's config, by title; raises ValueError if one does not load."""
    return sorted(
        (load_report_config(path) for path in (root / "reports").glob("*/config.yaml")),
        key=lambda cfg: cfg.title_es,
    )


def _link_image(site_url: str, report_id: str, edition: str) -> str:
    image = output_name("imagen_enlace", edition, True)
    return f"{site_url}/{report_id}/{edition_dir(edition)}/{image}"


def write_site_pages(root: Path, site_url: str | None = None) -> list[Path]:
    """Write site/index.html and site/<report>/index.html for every report with editions."""
    from factory.editions import ensure_assets, read_editions  # editions imports this module

    root = Path(root).resolve()
    site_url = resolve_site_url(root, site_url)
    site = root / "site"
    published = {cfg.report_id: read_editions(root, cfg.report_id) for cfg in site_configs(root)}
    reports = [cfg for cfg in site_configs(root) if published[cfg.report_id]]
    if not reports:
        return []
    version = ensure_assets(root)
    env = Environment(
        loader=FileSystemLoader(root / TEMPLATES),
        autoescape=select_autoescape(["html"]),
        trim_blocks=True,
        lstrip_blocks=True,
    )
    css = (root / TEMPLATES / "site.css").read_text(encoding="utf-8")
    latest = max(date.fromisoformat(e.published) for es in published.values() for e in es)
    disclaimer = _disclaimer_html((root / DISCLAIMER).read_text(encoding="utf-8"), latest)
    used = {spec.source for cfg in reports for spec in cfg.series}
    sources = ", ".join(name for code, name in SOURCE_NAMES.items() if code in used)

    written = []
    cards = []
    for cfg in reports:
        editions = published[cfg.report_id]
        card = _row(cfg.report_id, editions[0], f"{cfg.report_id}/")
        cards.append(
            {**card.__dict__, "title": cfg.title_es, "description": report_description(cfg)}
        )
        page = site / cfg.report_id / "index.html"
        page.write_text(
            env.get_template("editions.html").render(
                title=cfg.title_es,
                editions=[_row(cfg.report_id, e, "") for e in editions],
                css=css.replace("ASSETS/", f"../assets/{version}/"),
                disclaimer=disclaimer,
                og=og_tags(
                    f"{cfg.title_es} · ediciones",
                    report_description(cfg),
                    _link_image(site_url, cfg.report_id, editions[0].edition),
                    f"{site_url}/{cfg.report_id}/",
                )
                if site_url
                else "",
            ),
            encoding="utf-8",
        )
        written.append(page)
    # the home page shows the link image of the most recently published edition
    newest_id, newest = max(
        ((cfg.report_id, published[cfg.report_id][0]) for cfg in reports),
        key=lambda item: (item[1].published, item[1].edition),
    )
    home = site / "index.html"
    home.write_text(
        env.get_template("home.html").render(
            title=HOME_TITLE,
            subtitle=HOME_SUBTITLE,
            og=og_tags(
                HOME_TITLE,
                HOME_SUBTITLE,
                _link_image(site_url, newest_id, newest.edition),
                f"{site_url}/",
            )
            if site_url
            else "",
            reports=cards,
            sources=sources,
            css=css.replace("ASSETS/", f"assets/{version}/"),
            disclaimer=disclaimer,
        ),
        encoding="utf-8",
    )
    return [home, *written]
