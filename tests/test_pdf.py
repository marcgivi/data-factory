import os
import re
from datetime import date
from pathlib import Path

import pytest
from pypdf import PdfReader

from factory.pdf import find_browser, page_metrics
from factory.render import render_report

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"

browser = pytest.mark.skipif(
    find_browser() is None and not os.environ.get("CI"),
    reason="no Chromium or Chrome here (CI always has one)",
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdf")
    return render_report(REPORT, "202611", out, date(2027, 1, 8), root=ROOT)


def text_of(path):
    text = " ".join(page.extract_text() for page in PdfReader(path).pages)
    return re.sub(r"\s+", " ", text.replace("\u00a0", " "))


@browser
def test_pdfs_exist_and_have_text(built):
    for name in ("informe", "onepager"):
        path = built[name]
        assert path.suffix == ".pdf" and path.stat().st_size > 10_000
        text = text_of(path)
        assert "Datos hasta noviembre de 2026" in text
        assert "© 2027 Marc Gili Vicioso" in text
        assert "No es un informe oficial" in text


@browser
def test_onepager_is_one_page(built):
    assert len(PdfReader(built["onepager"]).pages) == 1


@browser
def test_informe_has_every_section_and_methodology(built):
    text = text_of(built["informe"])
    for piece in (
        "Los tipos de interés y la inflación",
        "¿Van de la mano?",
        "Inflación por país",
        "Comparar la zona euro con España",
        "Metodología",
        "Cifras derivadas de esta edición",
    ):
        assert piece in text, piece
    assert "Fecha del informe" not in text  # no controls on paper


@browser
def test_informe_draws_every_chart(built):
    metrics = page_metrics(built["dashboard"].parent / "informe.html", 718)
    assert metrics["charts_drawn"] == metrics["charts"] >= 4


@browser
def test_phone_no_horizontal_scroll(built):
    """Review Focus 5: nothing scrolls sideways on a 390 px phone."""
    metrics = page_metrics(built["dashboard"], 390)
    assert metrics["scroll_width"] <= 390
    assert metrics["charts_drawn"] == metrics["charts"]
