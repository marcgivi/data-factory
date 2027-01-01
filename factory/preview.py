"""An edition shown exactly as it will be published, for Marc's approval (spec 2027-01-01).

`factory preview` renders into build/preview/<report>/<AAAAMM>/ (never site/ or data/) and adds
what the monthly commentary chat shows: comentario.md (the commentary with its figures in place)
and huella.json, the fingerprint of what was shown. «aprobado» approves only that: before
publishing, a new preview is compared with the fingerprint Marc saw.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tempfile
from dataclasses import asdict
from datetime import date
from pathlib import Path

from factory.page import Page
from factory.pdf import pdf_pages, pdf_to_pngs, screenshot_full_page
from factory.render import build, render_report

PREVIEW_DIR = Path("build") / "preview"
SCREENS = {"dashboard-ordenador.png": 1440, "dashboard-movil.png": 390}  # computer, phone


def preview_dir(root: Path, report_id: str, edition: str) -> Path:
    return Path(root).resolve() / PREVIEW_DIR / report_id / edition


def commentary_markdown(page: Page) -> str:
    """Every commentary text with its figures filled in, in page order, then its sources."""
    lines = [f"# {page.title} · {page.edition_label}", ""]
    c = page.commentary
    if c is None:
        return "\n".join([*lines, "Sin comentario todavía.", ""])
    if c.short_text:
        lines += ["## Texto corto", "", c.short_text, ""]
    for headline, blocks in (
        (c.month_headline, c.month_blocks),
        (c.countries_headline, c.country_blocks),
    ):
        lines += [f"## {headline}", ""]
        for block in blocks:
            lines += [f"### {block.title}", "", block.text, ""]
    if c.kpi_notes:
        lines += ["## Notas de las cifras clave", ""]
        lines += [f"- {key}: {note}" for key, note in c.kpi_notes.items()] + [""]
    if c.figures:
        lines += ["## Cifras de fuentes oficiales", ""]
        lines += [f"- {f.text} — {f.url} ({f.key})" for f in c.figures] + [""]
    lines += ["## Fuentes", ""]
    lines += [f"- {s.name} — {s.url}" for s in c.sources] + [""]
    return "\n".join(lines)


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


# Page fields that change with the publication date or the list of editions, not with what the
# edition says: left out of the fingerprint so a check on another day does not report a change.
NOT_FINGERPRINTED = ("published", "editions")


def fingerprint(page: Page, commentary_source: str) -> dict:
    """What Marc is shown.

    commentary: the commentary file as written (so an edit is named as such);
    data: everything the edition shows (KPIs, every text with its figures, notes, charts, the
    filled commentary), except the publication date — so any figure that changes is caught
    (review of 1 Jan 2027: the INE note of the dashboard was not covered by the charts alone).
    """
    visible = {k: v for k, v in asdict(page).items() if k not in NOT_FINGERPRINTED}
    return {
        "report": page.report_id,
        "edition": page.edition,
        "commentary": _sha(commentary_source),
        "data": _sha(json.dumps(visible, ensure_ascii=False, sort_keys=True, default=str)),
    }


def compare(old: dict, new: dict) -> list[str]:
    """What changed between two fingerprints: ["comentario"] when the commentary file was edited
    (what is shown changes with it), ["datos"] when only what the data show changed."""
    if (old.get("report"), old.get("edition")) != (new["report"], new["edition"]):
        return ["comentario", "datos"]
    if old.get("commentary") != new["commentary"]:
        return ["comentario"]
    if old.get("data") != new["data"]:
        return ["datos"]
    return []


def make_preview(root: Path, report_id: str, edition: str, published: date) -> Path:
    """Render the edition into its preview folder and add comentario.md and huella.json.

    Everything is written to a temporary folder first and swapped in at the end, so a failed
    preview leaves the previous one untouched and never a half-written one.
    """
    root = Path(root).resolve()
    out = preview_dir(root, report_id, edition)
    page, _ = build(report_id, edition, published, root)
    yaml_path = root / "reports" / report_id / "commentary" / f"{edition}.yaml"
    source = yaml_path.read_text(encoding="utf-8") if yaml_path.exists() else ""
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out.parent, prefix=f".tmp-{edition}-"))
    try:
        target = tmp / "preview"
        render_report(report_id, edition, target, published, root)
        for name, width in SCREENS.items():
            screenshot_full_page(target / "dashboard.html", target / name, width)
        # Marc, 1 Jan 2027: the one-pager takes one page, always; never shown for approval longer
        pages = pdf_pages(target / "onepager.pdf")
        if pages > 1:
            raise ValueError(
                f"El one-pager ocupa {pages} páginas: acorta el texto corto del comentario "
                "y vuelve a generar la vista previa"
            )
        pdf_to_pngs(target / "informe.pdf", "informe", target)
        (pdf_to_pngs(target / "onepager.pdf", "onepager", target)[0]).rename(
            target / "onepager.png"
        )
        (target / "comentario.md").write_text(commentary_markdown(page), encoding="utf-8")
        (target / "huella.json").write_text(
            json.dumps(fingerprint(page, source), ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        if out.exists():
            shutil.rmtree(out)
        target.rename(out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
