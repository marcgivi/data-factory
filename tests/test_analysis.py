import shutil
from pathlib import Path

import pandas as pd
import pytest

from factory.page import PremiseBroken
from factory.reports import load_marts, load_report_module

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"
CURATED = ROOT / "data" / "curated" / REPORT
REFERENCE = ROOT / "reports" / REPORT / "reference" / "ecb_hike_cycles.csv"
an = load_report_module(REPORT, "analysis", ROOT)


@pytest.fixture(scope="module")
def marts():
    return load_marts(CURATED, "202611")


def monthly(df, column, geo=None):
    if geo is not None:
        df = df[df["geo"] == geo]
    return df.set_index("date")[column].dropna()


def test_ranking_order(marts):
    rows = an.ranking(marts["mart_inflacion_paises"], "2026-11")
    numbered = [r for r in rows if r.position is not None]
    assert [r.position for r in numbered] == list(range(1, 22))
    assert [r.geo for r in rows[:2]] == ["BG", "LT"]
    assert next(r.position for r in rows if r.geo == "ES") == 8
    geos = [r.geo for r in rows]
    assert geos[geos.index("LU") + 1] == "EA"
    assert rows[geos.index("EA")].position is None
    assert rows[-1].geo == "SK"


def test_correlations(marts):
    inf = monthly(marts["mart_inflacion_ea_es"], "headline", "EA")
    dfr, eur = monthly(marts["mart_tipos"], "dfr"), monthly(marts["mart_tipos"], "euribor_12m")
    rs = [an.correlation(inf, dfr), an.correlation(inf, eur), an.correlation(eur, dfr)]
    assert [round(r, 2) for r in rs] == [0.29, 0.31, 0.93]
    assert [an.correlation_label(r) for r in rs] == ["Baja", "Baja", "Muy alta"]
    assert [an.correlation_label(r) for r in (0.399, 0.4, 0.69, 0.7, 0.899, 0.9)] == [
        "Baja",
        "Moderada",
        "Moderada",
        "Alta",
        "Alta",
        "Muy alta",
    ]


def test_hike_cycles(marts):
    dfr = monthly(marts["mart_tipos"], "dfr")
    inf = monthly(marts["mart_inflacion_ea_es"], "headline", "EA")
    assert an.hike_cycles(dfr) == ["1999-11", "2005-12", "2011-04", "2022-07", "2026-06"]
    cycles = an.cycle_table(dfr, inf, pd.read_csv(REFERENCE))
    assert [c.value for c in cycles] == [1.2, 2.3, 2.7, 8.6, 3.2]
    assert [c.inflation_month for c in cycles][0] == "1999-09"
    assert cycles[-1].decision_date == "2026-06-11"


def test_unknown_cycle_raises(marts):
    dfr = monthly(marts["mart_tipos"], "dfr")
    inf = monthly(marts["mart_inflacion_ea_es"], "headline", "EA")
    reference = pd.read_csv(REFERENCE).iloc[:-1]
    with pytest.raises(PremiseBroken, match="2026-06"):
        an.cycle_table(dfr, inf, reference)


def test_derive_facts_november(marts):
    facts = an.derive_facts(marts, "2026-11")
    assert facts["inflation_rising_months_before"] == 4
    assert facts["euribor_highest_since"] == "2024-07"
    assert round(facts["mortgage_payment_now"]) == 818
    assert round(facts["mortgage_payment_year_ago"]) == 728
    assert facts["mortgage_difference_rounded"] == 90
    assert facts["es_above_ea_streak"] == 19
    assert (facts["countries_fell"], facts["countries_rose"], facts["countries_unchanged"]) == (
        16,
        4,
        1,
    )
    assert facts["countries_fell_more_than_es"] == ["EL", "LU"]
    assert facts["countries_fell_like_es"] == ["CY"]
    assert facts["max_services_geos"] == ["BG"]
    assert facts["max_energy_geos"] == ["BE"]
    assert facts["lowest_geos"] == ["SK"]
    assert facts["highest_geos"] == ["BG", "LT"]


def test_edition_cut(tmp_path, marts):
    """Review Focus 2: an older edition ignores newer months."""
    for path in CURATED.glob("mart_*.csv"):
        df = pd.read_csv(path, dtype={"date": str})
        later = df[df["date"] == "2026-11"].assign(date="2026-12")
        pd.concat([df, later]).to_csv(tmp_path / path.name, index=False)
    cut = load_marts(tmp_path, "202611")
    assert all((df["date"] <= "2026-11").all() for df in cut.values())
    assert an.derive_facts(cut, "2026-11") == an.derive_facts(marts, "2026-11")


def test_load_report_module_missing(tmp_path):
    shutil.copytree(ROOT / "reports" / REPORT, tmp_path / "reports" / REPORT)
    with pytest.raises(FileNotFoundError):
        load_report_module(REPORT, "nope", tmp_path)


def test_spain_comparison_only_when_spain_fell(marts):
    """Final review: in 2026-06 Spain did not fall, so 'bajó más / lo mismo' does not apply."""
    june = load_marts(CURATED, "202606")
    facts = an.derive_facts(june, "2026-06")
    assert facts["countries_fell_more_than_es"] is None
    assert facts["countries_fell_like_es"] is None


def test_ties_are_lists(marts):
    june = an.derive_facts(load_marts(CURATED, "202606"), "2026-06")
    november = an.derive_facts(marts, "2026-11")
    assert len(june["lowest_geos"]) >= 2  # tied in June 2026
    assert november["lowest_geos"] == ["SK"]
    assert november["max_services_geos"] == ["BG"] and november["max_energy_geos"] == ["BE"]


def test_reference_cut_at_edition(marts):
    """Final review: an edition before the 2026 cycle must still render."""
    old = load_marts(CURATED, "202310")
    tipos = old["mart_tipos"].set_index("date")
    ea_es = old["mart_inflacion_ea_es"]
    inf = ea_es[ea_es.geo == "EA"].set_index("date")["headline"].dropna()
    cycles = an.cycle_table(tipos["dfr"].dropna(), inf, pd.read_csv(REFERENCE, dtype=str))
    assert [c.decision_date[:4] for c in cycles] == ["1999", "2005", "2011", "2022"]
