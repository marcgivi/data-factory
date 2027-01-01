"""Which edition is next, and can it be rendered? (spec 2026-12-31-github-actions-design.md)

Used by the data workflow after each data run: the pending edition goes to
data/runs/pending_edition.json for the monthly commentary task, and the render check warns the same
day when a fixed sentence no longer matches the data.
"""

from __future__ import annotations

import json
import tempfile
from datetime import date
from pathlib import Path

import pandas as pd

from factory.commentary import load_commentary
from factory.config import load_report_config
from factory.editions import read_editions
from factory.render import render_report

PENDING = Path("data") / "runs" / "pending_edition.json"


def complete_months(root: Path, report_id: str) -> list[str]:
    """Months (YYYY-MM, ascending) in which every required series has a value."""
    cfg = load_report_config(root / "reports" / report_id / "config.yaml")
    required = {
        sid for spec in cfg.series if spec.required_for_edition for sid in spec.expanded_ids
    }
    staging = root / "data" / "staging" / report_id / "observations.csv"
    df = pd.read_csv(staging, usecols=["series_id", "date"], dtype=str)
    df = df[df["series_id"].isin(required)]
    counts = df.drop_duplicates().groupby("date")["series_id"].nunique()
    return sorted(counts[counts == len(required)].index)


def _next_month(edition: str) -> str:
    year, month = int(edition[:4]), int(edition[4:])
    return f"{year + month // 12}{month % 12 + 1:02d}"


def pending_edition(root: Path, report_id: str) -> str | None:
    """The next edition to publish (AAAAMM), or None.

    With published editions: the month right after the latest published one, once complete, so no
    month is ever skipped. With none published: the latest complete month.
    """
    root = Path(root)
    complete = {m.replace("-", "") for m in complete_months(root, report_id)}
    published = read_editions(root, report_id)
    if published:
        candidate = _next_month(published[0].edition)
        return candidate if candidate in complete else None
    return max(complete) if complete else None


def render_check(root: Path, report_id: str, edition: str) -> None:
    """Render the edition into a temporary folder that is always removed; raises on failure."""
    with tempfile.TemporaryDirectory(prefix="factory-check-") as tmp:
        render_report(report_id, edition, Path(tmp) / "check", date.today(), root=Path(root))


def write_pending(root: Path, report_id: str, edition: str | None) -> Path:
    """Update this report's entry in data/runs/pending_edition.json (removed when None)."""
    path = Path(root) / PENDING
    entries = json.loads(path.read_text(encoding="utf-8")) if path.exists() else []
    entries = [e for e in entries if e["report"] != report_id]
    if edition:
        commentary = load_commentary(Path(root) / "reports" / report_id, edition) is not None
        entries.append({"report": report_id, "edition": edition, "commentary": commentary})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(sorted(entries, key=lambda e: e["report"]), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return path
