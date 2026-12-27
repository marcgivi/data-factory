import re
from pathlib import Path

import factory

ROOT = Path(__file__).resolve().parents[1]
DISCLAIMER = ROOT / "reports" / "_shared" / "disclaimer.md"


def test_version():
    assert factory.__version__ == "0.1.0"


def test_disclaimer_exists():
    text = DISCLAIMER.read_text(encoding="utf-8")
    assert "No es un informe oficial" in text
    assert "Todos los derechos reservados" in text


def test_shared_disclaimer_names_no_source():
    """It is shared by every report, so each report must cite its own sources."""
    text = DISCLAIMER.read_text(encoding="utf-8")
    assert not [name for name in ("BCE", "Eurostat") if name in text]


def test_disclaimer_speaks_of_the_author_in_third_person():
    """Marc, 26 Dec 2026: the notice is written about 'el autor', never 'mi/me'."""
    text = DISCLAIMER.read_text(encoding="utf-8")
    assert "empresa en la que trabaja el autor" in text
    assert not re.search(r"\b(mi|mis|me|yo)\b", text, flags=re.IGNORECASE)
    readme = (ROOT / "README.md").read_text(encoding="utf-8")
    assert "including the author's" in readme and "my\nemployer" not in readme
