"""Shared helpers: a throwaway copy of the repo inputs, and a site with two prepared editions."""

import shutil
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"


def copy_root(dest: Path) -> Path:
    """Copy what a render needs (reports, schemas, data, site.yaml) into dest; return dest."""
    for folder in ("reports", "schemas"):
        shutil.copytree(ROOT / folder, dest / folder)
    for folder in ("curated", "staging", "runs"):
        shutil.copytree(ROOT / "data" / folder, dest / "data" / folder)
    shutil.copy(ROOT / "site.yaml", dest / "site.yaml")
    return dest


@pytest.fixture(scope="session")
def site_root(tmp_path_factory):
    """A root whose site/ holds editions 202610 (no commentary) and 202611."""
    from factory.editions import prepare_edition

    root = copy_root(tmp_path_factory.mktemp("siteroot"))
    prepare_edition(REPORT, "202610", date(2026, 12, 8), root, without_commentary=True)
    prepare_edition(REPORT, "202611", date(2027, 1, 8), root)
    return root
