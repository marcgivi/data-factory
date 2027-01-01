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
from datetime import date
from pathlib import Path

from factory.page import Page
from factory.pdf import pdf_to_pngs, screenshot_full_page
from factory.render import build, page_data, render_report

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


def fingerprint(page: Page) -> dict:
    """What Marc is shown: the filled commentary and the data the charts draw."""
    data = json.dumps(page_data(page), ensure_ascii=False, sort_keys=True, default=str)
    return {
        "report": page.report_id,
        "edition": page.edition,
        "commentary": _sha(commentary_markdown(page)),
        "data": _sha(data),
    }


def compare(old: dict, new: dict) -> list[str]:
    """What changed between two fingerprints: "comentario" and/or "datos"."""
    changed = []
    if (old.get("report"), old.get("edition")) != (new["report"], new["edition"]):
        return ["comentario", "datos"]
    if old.get("commentary") != new["commentary"]:
        changed.append("comentario")
    if old.get("data") != new["data"]:
        changed.append("datos")
    return changed


def make_preview(root: Path, report_id: str, edition: str, published: date) -> Path:
    """Render the edition into its preview folder and add comentario.md and huella.json.

    Everything is written to a temporary folder first and swapped in at the end, so a failed
    preview leaves the previous one untouched and never a half-written one.
    """
    root = Path(root).resolve()
    out = preview_dir(root, report_id, edition)
    page, _ = build(report_id, edition, published, root)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=out.parent, prefix=f".tmp-{edition}-"))
    try:
        target = tmp / "preview"
        render_report(report_id, edition, target, published, root)
        for name, width in SCREENS.items():
            screenshot_full_page(target / "dashboard.html", target / name, width)
        pdf_to_pngs(target / "informe.pdf", "informe", target)
        (pdf_to_pngs(target / "onepager.pdf", "onepager", target)[0]).rename(
            target / "onepager.png"
        )
        (target / "comentario.md").write_text(commentary_markdown(page), encoding="utf-8")
        (target / "huella.json").write_text(
            json.dumps(fingerprint(page), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        if out.exists():
            shutil.rmtree(out)
        target.rename(out)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return out
