from pathlib import Path

import factory

ROOT = Path(__file__).resolve().parents[1]
DISCLAIMER = ROOT / "reports" / "_shared" / "disclaimer.md"


def test_version():
    assert factory.__version__ == "0.1.0"


def test_disclaimer_exists():
    assert "no es información oficial" in DISCLAIMER.read_text(encoding="utf-8").lower()


def test_shared_disclaimer_names_no_source():
    """It is shared by every report, so each report must cite its own sources."""
    text = DISCLAIMER.read_text(encoding="utf-8")
    assert not [name for name in ("BCE", "Eurostat") if name in text]
