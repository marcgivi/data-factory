from dataclasses import asdict
from datetime import date

import pytest

from factory.fmt import es, month_abbr, month_name, month_short, month_word, pct, points
from factory.page import Kpi, Page, PremiseBroken, Series


@pytest.mark.parametrize(
    ("value", "decimals", "text"),
    [
        (3.7, 1, "3,7"),
        (-1.9, 1, "−1,9"),
        (0.0, 1, "0,0"),
        (-0.04, 1, "0,0"),
        (1234.5, 0, "1.235"),
        (150000, 0, "150.000"),
        (3.314, 3, "3,314"),
        (2.5, 2, "2,50"),
    ],
)
def test_es(value, decimals, text):
    assert es(value, decimals) == text


def test_pct():
    assert pct(3.7) == "3,7\u00a0%"
    assert pct(2.5, 2) == "2,50\u00a0%"


@pytest.mark.parametrize(
    ("delta", "decimals", "text"),
    [
        (-0.3, 1, "▼ 0,3 puntos"),
        (0.075, 3, "▲ 0,075 puntos"),
        (-0.0004, 3, "sin cambios"),
        (0.0, 2, "sin cambios"),
    ],
)
def test_points(delta, decimals, text):
    assert points(delta, decimals) == text


def test_months():
    assert month_name("2026-11") == "noviembre de 2026"
    assert month_short("2026-11") == "nov 2026"
    assert month_abbr("1999-09") == "sep."
    assert month_abbr("2026-05") == "may."
    assert month_word("2026-06-11") == "junio"


def test_page_is_serialisable():
    page = Page(
        report_id="r",
        title="T",
        subtitle="S",
        edition="202611",
        edition_label="Noviembre de 2026",
        editions=[("202611", "Noviembre de 2026")],
        kpis=[Kpi("Euribor", "3,314 %", "▲ 0,075 puntos", "media", "#14171a")],
        sections=[],
        sources="BCE",
        cutoff_label="Datos hasta noviembre de 2026",
        published=date(2027, 1, 8),
        disclaimer_html="<b>Aviso.</b>",
    )
    assert asdict(page)["kpis"][0]["value"] == "3,314 %"
    assert Series("a", "#000", ["2026-11"], [None]).visible is True
    assert issubclass(PremiseBroken, Exception)


def test_date_long():
    from datetime import date

    from factory.fmt import date_long

    assert date_long(date(2027, 1, 8)) == "8 de enero de 2027"
    assert date_long(date(2027, 3, 1)) == "1 de marzo de 2027"
