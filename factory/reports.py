"""Shared plumbing for report modules: their data and their own Python files."""

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pandas as pd


def edition_month(edition: str) -> str:
    """'202611' -> '2026-11'."""
    return f"{edition[:4]}-{edition[4:]}"


def load_marts(curated_dir: Path, edition: str) -> dict[str, pd.DataFrame]:
    """Every mart of a report, cut at the edition month: an edition never sees later data."""
    month = edition_month(edition)
    marts = {}
    for path in sorted(curated_dir.glob("mart_*.csv")):
        df = pd.read_csv(
            path, dtype={"date": str, "geo": str}, keep_default_na=False, na_values=[""]
        )
        marts[path.stem] = df[df["date"] <= month].reset_index(drop=True)
    return marts


def load_report_module(report_id: str, name: str, root: Path) -> ModuleType:
    """Import reports/<report_id>/<name>.py (report folders are not Python packages)."""
    path = root / "reports" / report_id / f"{name}.py"
    if not path.exists():
        raise FileNotFoundError(path)
    spec = importlib.util.spec_from_file_location(
        f"report_{report_id.replace('-', '_')}_{name}", path
    )
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module  # dataclasses look their module up here
    spec.loader.exec_module(module)
    return module
