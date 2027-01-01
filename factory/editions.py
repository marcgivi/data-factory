"""Monthly editions on the site (spec 2026-12-30-editions-and-home-design.md).

site/<report>/ediciones/AAAAMM/ holds one edition exactly as published: it is never rewritten.
Fonts and plotly.js live once per plotly version in site/assets/<version>/ and are never deleted,
so an old edition keeps the versions it was published with.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
from dataclasses import asdict, dataclass
from datetime import date
from pathlib import Path

import plotly
import plotly.offline

from factory.commentary import load_commentary
from factory.fmt import month_name
from factory.render import (
    ASSETS,
    check_required,
    edition_dir,
    output_name,
    render_report,
    resolve_site_url,
)
from factory.site_pages import site_configs, write_site_pages

REDIRECT = """<!DOCTYPE html>
<html lang="es"><head><meta charset="utf-8">
<meta http-equiv="refresh" content="0; url={target}">
<title>Última edición</title>
{og}</head>
<body><p><a href="{target}">Ir a la última edición</a></p></body></html>
"""


@dataclass
class Edition:
    edition: str  # AAAAMM
    label: str  # "Noviembre de 2026"
    published: str  # ISO date


def site_dir(root: Path) -> Path:
    return root / "site"


def assets_version(root: Path) -> str:
    """plotly-<version>-<8 hex of the shared asset files>: any change to fonts or plotly gives a new
    folder, so the files an old edition uses never change."""
    digest = hashlib.sha256()
    for path in sorted((Path(root) / ASSETS).iterdir()):
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return f"plotly-{plotly.__version__}-{digest.hexdigest()[:8]}"


def ensure_assets(root: Path) -> str:
    """Write fonts, their licence and plotly.js to site/assets/<version>/ unless already there."""
    version = assets_version(root)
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


def write_latest_redirect(
    root: Path, report_id: str, edition: str, site_url: str | None = None
) -> Path:
    """site/<report>/ultima/ opens the latest edition: the fixed address to share.

    It carries the edition's link-preview tags, with its own address (spec 2026-12-31).
    """
    dashboard = output_name("dashboard", edition, True)
    report_site = site_dir(root) / report_id
    path = report_site / "ultima" / "index.html"
    path.parent.mkdir(parents=True, exist_ok=True)
    og = ""
    site_url = resolve_site_url(root, site_url)
    source = report_site / edition_dir(edition) / dashboard
    if site_url and source.exists():
        tags = re.findall(
            r'<meta (?:property="og:|name="twitter:)[^>]*>\n', source.read_text("utf-8")
        )
        og = "".join(
            f'<meta property="og:url" content="{site_url}/{report_id}/ultima/">\n'
            if 'property="og:url"' in tag
            else tag
            for tag in tags
        )
    path.write_text(
        REDIRECT.format(target=f"../{edition_dir(edition)}/{dashboard}", og=og), encoding="utf-8"
    )
    return path


def _first_day_after(edition: str) -> date:
    year, month = int(edition[:4]), int(edition[4:])
    return date(year + month // 12, month % 12 + 1, 1)


def prepare_edition(
    report_id: str,
    edition: str,
    published: date,
    root: Path,
    site_url: str | None = None,
    *,
    without_commentary: bool = False,
) -> Path:
    """Render one edition into its archive folder and update the site around it.

    Refuses, before writing anything: an edition that already exists (published editions are never
    rewritten), one whose required series do not reach the month, one without an approved
    commentary (unless without_commentary), a publication date inside or before the edition month,
    and a site whose report configs do not load. If updating the site fails after the render, the
    edition folder is removed and editions.json, the latest redirect and the pages are restored.
    """
    root = Path(root).resolve()
    folder = site_dir(root) / report_id / edition_dir(edition)
    if folder.exists():
        raise FileExistsError(f"La edición {edition} de {report_id} ya existe: no se reescribe")
    if published < _first_day_after(edition):
        raise ValueError(
            f"La fecha de publicación {published.isoformat()} no puede ser anterior al final del "
            f"mes de la edición {edition}"
        )
    check_required(root, report_id, edition)
    if not without_commentary and load_commentary(root / "reports" / report_id, edition) is None:
        raise ValueError(
            f"Falta el comentario aprobado de {edition} (reports/{report_id}/commentary/"
            f"{edition}.yaml): no se publica una edición con el comentario pendiente"
        )
    site_configs(root)  # every report config must load, or the pages could not be rebuilt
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
    report_site = site_dir(root) / report_id
    touched = [
        report_site / "editions.json",
        report_site / "ultima" / "index.html",
        report_site / "index.html",
        site_dir(root) / "index.html",
    ]
    before = {path: path.read_bytes() if path.exists() else None for path in touched}
    try:
        write_editions(root, report_id, editions)
        write_latest_redirect(root, report_id, max(e.edition for e in editions), site_url)
        write_site_pages(root, site_url)
    except BaseException:
        shutil.rmtree(folder, ignore_errors=True)
        for path, content in before.items():
            if content is None:
                path.unlink(missing_ok=True)
            else:
                path.write_bytes(content)
        raise
    return folder
