"""Monthly editions on the site (spec 2026-12-30-editions-and-home-design.md).

site/<report>/ediciones/AAAAMM/ holds one edition exactly as published: it is never rewritten.
Fonts and plotly.js live once per plotly version in site/assets/<version>/ and are never deleted,
so an old edition keeps the versions it was published with.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import plotly
import plotly.offline

from factory.fmt import month_name
from factory.render import ASSETS, check_required, output_name, render_report
from factory.site_pages import write_site_pages

REDIRECT = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url={target}">
<title>Última edición</title></head>
<body><p><a href="{target}">Ir a la última edición</a></p></body></html>
"""


@dataclass
class Edition:
    edition: str  # AAAAMM
    label: str  # "Noviembre de 2026"
    published: str  # ISO date


def site_dir(root: Path) -> Path:
    return root / "site"


def assets_version() -> str:
    return f"plotly-{plotly.__version__}"


def ensure_assets(root: Path) -> str:
    """Write fonts, their licence and plotly.js to site/assets/<version>/ unless already there."""
    version = assets_version()
    target = site_dir(root) / "assets" / version
    if not target.exists():
        tmp = target.with_name(f".tmp-{version}")
        shutil.rmtree(tmp, ignore_errors=True)
        shutil.copytree(root / ASSETS, tmp)
        (tmp / "plotly.min.js").write_text(plotly.offline.get_plotlyjs(), encoding="utf-8")
        tmp.rename(target)
    return version


def read_editions(root: Path, report_id: str) -> list[Edition]:
    """Published editions of a report, newest first ([] when there are none)."""
    path = site_dir(root) / report_id / "editions.json"
    if not path.exists():
        return []
    return [Edition(**e) for e in json.loads(path.read_text(encoding="utf-8"))]


def write_editions(root: Path, report_id: str, editions: list[Edition]) -> Path:
    path = site_dir(root) / report_id / "editions.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    ordered = sorted(editions, key=lambda e: e.edition, reverse=True)
    path.write_text(
        json.dumps([asdict(e) for e in ordered], ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path


def write_latest_redirect(root: Path, report_id: str, edition: str) -> Path:
    """site/<report>/ultima/ opens the latest edition: the fixed address to share."""
    dashboard = output_name("dashboard", edition, True)
    path = site_dir(root) / report_id / "ultima" / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(REDIRECT.format(target=f"../ediciones/{edition}/{dashboard}"), encoding="utf-8")
    return path


def prepare_edition(
    report_id: str, edition: str, published: date, root: Path, site_url: str | None = None
) -> Path:
    """Render one edition into its archive folder and update the site around it.

    Refuses an edition that already exists (published editions are never rewritten) and one whose
    required series do not reach the month. On any failure nothing of the edition is left behind
    and editions.json is unchanged.
    """
    root = Path(root).resolve()
    folder = site_dir(root) / report_id / "ediciones" / edition
    if folder.exists():
        raise FileExistsError(f"La edición {edition} de {report_id} ya existe: no se reescribe")
    check_required(root, report_id, edition)
    version = ensure_assets(root)
    try:
        render_report(
            report_id,
            edition,
            folder,
            published,
            root=root,
            site_url=site_url,
            suffix=True,
            assets_href=f"../../../assets/{version}",
        )
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        raise
    month = f"{edition[:4]}-{edition[4:]}"
    label = month_name(month)
    others = [e for e in read_editions(root, report_id) if e.edition != edition]
    editions = [Edition(edition, label[:1].upper() + label[1:], published.isoformat()), *others]
    write_editions(root, report_id, editions)
    latest = max(e.edition for e in editions)
    write_latest_redirect(root, report_id, latest)
    write_site_pages(root)
    return folder
