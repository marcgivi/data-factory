from pathlib import Path

import pandas as pd
import pytest

from factory.page import PremiseBroken
from factory.reports import load_marts, load_report_module

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"
report = load_report_module(REPORT, "report", ROOT)
an = report.an


@pytest.fixture(scope="module")
def inputs():
    marts = load_marts(ROOT / "data" / "curated" / REPORT, "202611")
    ea_es, tipos = marts["mart_inflacion_ea_es"], marts["mart_tipos"].set_index("date")
    inf = ea_es[ea_es.geo == "EA"].set_index("date")["headline"].dropna()
    dfr, eur = tipos["dfr"].dropna(), tipos["euribor_12m"].dropna()
    ref = pd.read_csv(ROOT / "reports" / REPORT / "reference" / "ecb_hike_cycles.csv", dtype=str)
    cycles = an.cycle_table(dfr, inf, ref)
    corr = {
        "inf_dfr": an.correlation(inf, dfr),
        "inf_eur": an.correlation(inf, eur),
        "eur_dfr": an.correlation(eur, dfr),
    }
    return inf, dfr, cycles, corr


def test_new_record_cycle_breaks_2022_claim(inputs):
    inf, dfr, cycles, corr = inputs
    record = an.Cycle("2027-03-04", "2027-02", 9.5, "https://example.org")
    with pytest.raises(PremiseBroken, match="2022 fue la excepción"):
        report.fixed_texts(inf, dfr, [*cycles, record], corr)


def test_clearest_relation_must_be_euribor_ecb(inputs):
    inf, dfr, cycles, corr = inputs
    with pytest.raises(PremiseBroken, match="relación más clara"):
        report.fixed_texts(inf, dfr, cycles, {**corr, "inf_eur": 0.99})


def test_low_relation_wording(inputs):
    inf, dfr, cycles, corr = inputs
    with pytest.raises(PremiseBroken, match="se muevan poco a la vez"):
        report.fixed_texts(inf, dfr, cycles, {**corr, "inf_dfr": 0.55})


def test_second_highest_clause_dropped_not_falsified(inputs):
    inf, dfr, cycles, corr = inputs
    lower = an.Cycle("2027-03-04", "2027-02", 2.0, "https://example.org")
    text = report.fixed_texts(inf, dfr, [*cycles, lower], corr).columns[1][1]
    assert "la cifra más alta" not in text
    assert "En los otros cinco ciclos" in text
