"""Permanent audit: every figure a reader sees must be traceable to the data.

It repeats, on every run, the method of the three manual audits of the mock-up (Dec 2026).
"""

import json
import re
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest
import yaml

from factory.fmt import es, rnd
from factory.render import render_report
from factory.reports import load_marts

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"
EDITION = "202611"
MONTHS = "enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre"
NUMBER = re.compile(
    r"(?<![\w.,])−?\d{1,3}(?:\.\d{3})+(?:,\d+)?(?![\w])|(?<![\w.,])−?\d+(?:,\d+)?(?![\w,])"
)
# Method constants written in the report's own definitions, not data.
CONSTANTS = {
    "150.000": "mortgage example: capital",
    "25": "mortgage example: years",
    "1": "mortgage example: Euribor + 1 punto; 'cerca de 1' in the correlation note",
    "0": "'cerca de 0' in the correlation note",
    "2": "the ECB inflation target (2%)",
    "12": "'12 meses' in the Euribor name",
}
# Figures of the November 2026 commentary that come from its cited sources, not from the data.
SOURCED = {
    "2,75": "ECB press release of 17 Dec 2026: new deposit facility rate",
    "3,1": "Eurosystem staff projections, Dec 2026: average inflation 2026 and 2027",
}
RECENT_MONTHS = 13


def _value(token: str) -> tuple[float, int]:
    text = token.replace("−", "-").replace(".", "").replace(",", ".")
    decimals = len(text.split(".")[1]) if "." in text else 0
    return float(text), decimals


def _strip_dates(text: str) -> str:
    text = re.sub(rf"\b\d{{1,2}} de (?:{MONTHS})(?: de \d{{4}})?", " ", text)
    text = re.sub(rf"\b(?:{MONTHS}) de \d{{4}}", " ", text)
    text = re.sub(r"\bdía \d{1,2}\b", " ", text)
    text = re.sub(r"© \d{4}", " ", text)
    text = re.sub(r"\b(?:19|20)\d{2}\b", " ", text)  # years, also in ranges such as 1999-2003
    return text


@pytest.fixture(scope="module")
def rendered(tmp_path_factory):
    out = tmp_path_factory.mktemp("audit")
    paths = render_report(REPORT, EDITION, out, date(2027, 1, 8), root=ROOT)
    return paths["dashboard"].read_text(encoding="utf-8"), json.loads(paths["facts"].read_text())


@pytest.fixture(scope="module")
def candidates(rendered):
    """Every value a figure may come from: mart values, monthly changes and derived facts."""
    values = []
    first = f"{int(EDITION[:4]) - 1}-{EDITION[4:]}"  # the edition month and the 12 before it
    for df in load_marts(ROOT / "data" / "curated" / REPORT, EDITION).values():
        keys = [c for c in ("geo",) if c in df]
        ordered = df.sort_values([*keys, "date"])
        groups = ordered.groupby(keys) if keys else [(None, ordered)]
        for _, g in groups:
            numeric = g.select_dtypes("number")
            recent = (g["date"] >= first).to_numpy()
            values += numeric[recent].stack().tolist()
            values += numeric.diff()[recent].abs().stack().tolist()
    for value in rendered[1].values():
        items = value if isinstance(value, list) else [value]
        values += [
            float(v) for v in items if isinstance(v, int | float) and not isinstance(v, bool)
        ]
    return values


def _matches(value: float, decimals: int, candidates: list[float]) -> bool:
    target = Decimal(str(value))
    return any(Decimal(str(rnd(abs(c), decimals))) == abs(target) for c in candidates)


def test_every_figure_is_traceable(rendered, candidates):
    html = rendered[0]
    text = re.sub(
        r"<script.*?</script>|<style.*?</style>|<title>.*?</title>", " ", html, flags=re.S
    )
    text = re.sub(r"<[^>]+>", " ", text).replace("\u00a0", " ")
    text = _strip_dates(re.sub(r"\s+", " ", text))
    commentary = yaml.safe_load(
        (ROOT / "reports" / REPORT / "commentary" / f"{EDITION}.yaml").read_text(encoding="utf-8")
    )
    cited = json.dumps(commentary, ensure_ascii=False) if commentary["sources"] else ""

    checked, unmatched, reported = 0, [], []
    for match in NUMBER.finditer(text):
        token = match.group()
        if token in CONSTANTS:
            continue
        value, decimals = _value(token)
        checked += 1
        if _matches(value, decimals, candidates):
            continue
        context = text[max(0, match.start() - 50) : match.end() + 20]
        (reported if token in SOURCED and token in cited else unmatched).append(
            f"{token}: …{context}…"
        )
    print(f"\n{checked} figures checked; from cited sources: {reported}")
    assert checked >= 60
    assert unmatched == []


def test_chart_bars_are_data(rendered, candidates):
    data = json.loads(
        re.search(r'id="page-data">(.*?)</script>', rendered[0], re.S)
        .group(1)
        .replace("<\\/", "</")
    )
    bars = [b for b in data["blocks"] if b["kind"] == "bar"]
    for block in bars:
        for v in block["values"]:
            assert _matches(v, 1, candidates), (block["id"], v)
    assert sum(len(b["values"]) for b in bars) == 5 + 22


def test_november_commentary_figure_by_figure(rendered):
    """Each figure of the approved 202611 text, tied to the exact value it states."""
    m = load_marts(ROOT / "data" / "curated" / REPORT, EDITION)
    facts = rendered[1]
    ea_es, tipos = m["mart_inflacion_ea_es"], m["mart_tipos"].set_index("date")
    comp = m["mart_componentes"].set_index(["date", "geo"])
    paises = m["mart_inflacion_paises"].set_index(["date", "geo"])
    ctr = m["mart_contribuciones"].set_index("date")

    def ea(month, col="headline"):
        return ea_es[(ea_es.geo == "EA") & (ea_es.date == month)][col].iloc[0]

    def es_(month):
        return ea_es[(ea_es.geo == "ES") & (ea_es.date == month)]["headline"].iloc[0]

    nov, oct_ = "2026-11", "2026-10"
    expected = [
        ("bajó al **{}%**", ea(nov), 1),
        ("desde el {}%", ea(oct_), 1),
        ("hace un año estaba en el {}%", ea("2025-11"), 1),
        ("un {}% más cara que hace un año: aporta", comp.loc[(nov, "EA"), "energy"], 1),
        ("aporta {} de esos", ctr.loc[nov, "energy"], 1),
        ("de esos {} puntos", ea(nov), 1),
        ("alcohol ni tabaco, la inflación (subyacente) es del {}%", ea(nov, "core"), 1),
        ("El Euribor subió al **{}%**", tipos.loc[nov, "euribor_12m"], 3),
        ("la cuota es de {} €", facts["mortgage_payment_now"], 0),
        ("era de {} €", facts["mortgage_payment_year_ago"], 0),
        ("unos {} € más", facts["mortgage_difference_rounded"], 0),
        ("tipo de depósito en el {}%", tipos.loc[nov, "dfr"], 2),
        ("encabezan la zona euro ({}%)", paises.loc[(nov, "BG"), "headline"], 1),
        ("los servicios ({}%", comp.loc[(nov, "BG"), "services"], 1),
        ("también un {}% más cara", comp.loc[(nov, "BG"), "energy"], 1),
        ("la tercera inflación más alta ({}%)", paises.loc[(nov, "IT"), "headline"], 1),
        ("la energía sube un {}%, pero", comp.loc[(nov, "IT"), "energy"], 1),
        ("subyacente es solo del {}%", paises.loc[(nov, "IT"), "core"], 1),
        ("Baja al **{}%**", es_(nov), 1),
        ("**, {} puntos menos", es_(oct_) - es_(nov), 1),
        ("lleva {} meses seguidos", facts["es_above_ea_streak"], 0),
        ("zona euro ({}% frente", comp.loc[(nov, "ES"), "energy"], 1),
        ("frente al {}%), sino", comp.loc[(nov, "EA"), "energy"], 1),
        ("alimentos ({}% frente", comp.loc[(nov, "ES"), "food"], 1),
        ("frente al {}%) y del resto", comp.loc[(nov, "EA"), "food"], 1),
        ("la subyacente es del {}%, frente", paises.loc[(nov, "ES"), "core"], 1),
        ("frente al {}%.", paises.loc[(nov, "EA"), "core"], 1),
        ("inflación más baja ({}%)", paises.loc[(nov, "SK"), "headline"], 1),
        ("cuestan un {}% menos", -comp.loc[(nov, "SK"), "food"], 1),
        ("**Malta** ({}%)", paises.loc[(nov, "MT"), "headline"], 1),
        ("**Alemania** ({}%)", paises.loc[(nov, "DE"), "headline"], 1),
        ("la energía sube un {}%, menos de la mitad", comp.loc[(nov, "DE"), "energy"], 1),
    ]
    # The commentary holds markers (spec §11.1): check the text as it is filled in.
    from factory.commentary import fill, load_commentary
    from factory.reports import load_report_module

    report = load_report_module(REPORT, "report", ROOT)
    commentary = load_commentary(ROOT / "reports" / REPORT, EDITION)
    resolve = report.text_values(m, facts, nov, commentary.figures)
    text = " ".join(
        fill(b.text, resolve) for b in commentary.month_blocks + commentary.country_blocks
    ).replace("\u00a0", " ")
    for pattern, value, decimals in expected:
        piece = pattern.format(es(value, decimals))
        assert piece in text, (pattern, value)
    assert "sube un " + es(comp.loc[(nov, "LT"), "energy"]) + "%" in text
    assert facts["highest_geos"] == ["BG", "LT"] and facts["max_services_geos"] == ["BG"]
    assert facts["countries_fell_more_than_es"] == ["EL", "LU"]
    assert facts["countries_fell_like_es"] == ["CY"]
    assert facts["lowest_geos"] == ["SK"]
    assert comp.loc[(nov, "MT"), "energy"] == 0  # "cuesta lo mismo que hace un año"
    assert comp.loc[(nov, "DE"), "energy"] < comp.loc[(nov, "EA"), "energy"] / 2
    assert comp.loc[(nov, "ES"), "energy"] < comp.loc[(nov, "EA"), "energy"]
    assert facts["inflation_rising_months_before"] == 4  # "tras cuatro meses de subidas"
    assert facts["euribor_highest_since"] == "2024-07"  # "desde julio de 2024"
    assert ctr.loc[nov, "energy"] == max(ctr.loc[nov])  # "Lo que más empuja es la energía"
