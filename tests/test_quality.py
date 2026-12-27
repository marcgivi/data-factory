import pandas as pd
import pytest

from factory.models import STAGING_COLUMNS, ReportConfig, SeriesSpec
from factory.quality import (
    check_completeness,
    check_contributions,
    check_plausibility,
    check_reconciliation,
    check_revisions,
    check_technical,
    is_blocking,
    write_quality_report,
)
from factory.vintages import VINTAGE_COLUMNS

GEOS = "dataset?unit=X&geo=ES&geo=EU27_2020"


def frame(**series):
    """frame(ecb_a={"2026-10": 2.0}) -> staging rows."""
    rows = [
        (sid, date, value, "pct", "M", sid.partition("_")[0], "2026-12-20")
        for sid, values in series.items()
        for date, value in values.items()
    ]
    return pd.DataFrame(rows, columns=list(STAGING_COLUMNS))


def config(*specs, reconcile=()):
    return ReportConfig("demo", "Demo", "1999-01", list(specs), list(reconcile), 0.05)


def spec(series_id="ecb_a", source="ecb", low=-5, high=30, jump=3.0, key="KEY"):
    return SeriesSpec(series_id, source, key, "pct", "M", "Serie", low, high, jump, True)


def found(results, status):
    return [(r.name, r.series_id) for r in results if r.status == status]


def months(start, count, value=2.0):
    return {str(p): value for p in pd.period_range(start, periods=count, freq="M")}


# Level 1: technical


def test_technical_pass():
    results = check_technical(frame(ecb_a=months("2026-01", 11)))
    assert {r.status for r in results} == {"pass"}
    assert {r.level for r in results} == {1}


def test_missing_column_fails():
    results = check_technical(frame(ecb_a=months("2026-01", 2)).drop(columns="unit"))
    assert found(results, "fail") == [("columns", None)]


def test_text_values_fail():
    df = frame(ecb_a={"2026-10": "2.0"})
    assert found(check_technical(df), "fail") == [("types", None)]


def test_empty_value_fails():
    df = frame(ecb_a={"2026-10": 2.0, "2026-11": None})
    assert found(check_technical(df), "fail") == [("empty_values", "ecb_a")]


def test_bad_date_fails():
    df = frame(ecb_a={"2026-13": 2.0})
    assert found(check_technical(df), "fail") == [("dates", None)]


def test_duplicate_fails():
    df = frame(ecb_a=months("2026-10", 2))
    assert found(check_technical(pd.concat([df, df.iloc[:1]])), "fail") == [("duplicates", "ecb_a")]


def test_gap_detected():
    df = frame(ecb_a={"2026-08": 2.0, "2026-10": 2.0}, ecb_b=months("2026-08", 3))
    results = check_technical(df)
    assert found(results, "fail") == [("gaps", "ecb_a")]
    assert "2026-09" in next(r.detail for r in results if r.status == "fail")


def test_no_data_fails():
    assert is_blocking(check_technical(frame()))


def test_complete_data_pass():
    df = frame(ecb_a=months("2026-10", 2), estat_h_es=months("2026-10", 2))
    cfg = config(spec(), spec("estat_h", "eurostat", key="dataset?geo=ES"))
    results = check_completeness(df, cfg, "2026-11")
    assert {(r.level, r.status) for r in results} == {(1, "pass")}


def test_country_without_the_expected_month_warns():
    df = frame(estat_h_es=months("2026-10", 2), estat_h_eu27_2020=months("2026-10", 1))
    [result] = check_completeness(df, config(spec("estat_h", "eurostat", key=GEOS)), "2026-11")
    assert (result.series_id, result.status) == ("estat_h", "warn")
    assert "eu27_2020" in result.detail and "estat_h_es" not in result.detail


def test_every_series_late_warns():
    """Nothing newer than October, although the November data is due."""
    df = frame(ecb_a=months("2026-09", 2))
    assert found(check_completeness(df, config(spec()), "2026-11"), "warn") == [
        ("completeness", "ecb_a")
    ]


def test_configured_series_without_any_data_fails():
    df = frame(estat_h_es=months("2026-10", 2))
    [result] = check_completeness(df, config(spec("estat_h", "eurostat", key=GEOS)), "2026-11")
    assert (result.series_id, result.status) == ("estat_h", "fail")
    assert "eu27_2020" in result.detail


# Level 2: plausibility


def test_plausibility_pass():
    results = check_plausibility(frame(ecb_a=months("2026-01", 11)), config(spec()))
    assert {(r.level, r.status) for r in results} == {(2, "pass")}


def test_jump_warns_not_blocks():
    df = frame(ecb_a={"2026-10": 2.0, "2026-11": 5.1})
    results = check_plausibility(df, config(spec()))
    assert found(results, "warn") == [("jump", "ecb_a")]
    assert not is_blocking(results)


def test_sudden_fall_warns():
    df = frame(ecb_a={"2026-10": 5.1, "2026-11": 2.0})
    assert found(check_plausibility(df, config(spec())), "warn") == [("jump", "ecb_a")]


def test_out_of_bounds_warns():
    df = frame(ecb_a={"2026-11": 31.0}, ecb_b={"2026-11": -6.0})
    results = check_plausibility(df, config(spec("ecb_a"), spec("ecb_b")))
    assert found(results, "warn") == [("bounds", "ecb_a"), ("bounds", "ecb_b")]


def test_only_the_last_12_months_are_checked():
    values = months("2025-10", 14)  # up to 2026-11: the window starts in 2025-12
    outside, inside = {**values, "2025-11": 31.0}, {**values, "2025-12": 31.0}
    checked = check_plausibility(frame(ecb_a=outside), config(spec(jump=None)))
    assert found(checked, "warn") == []
    checked = check_plausibility(frame(ecb_a=inside), config(spec(jump=None)))
    assert found(checked, "warn") == [("bounds", "ecb_a")]


def test_eurostat_limits_apply_to_every_country():
    df = frame(estat_hicp_es={"2026-11": 31.0}, estat_hicp_eu27_2020={"2026-11": 32.0})
    results = check_plausibility(df, config(spec("estat_hicp", "eurostat", key=GEOS)))
    assert found(results, "warn") == [
        ("bounds", "estat_hicp_es"),
        ("bounds", "estat_hicp_eu27_2020"),
    ]


def test_limits_do_not_leak_to_series_with_a_longer_name():
    df = frame(estat_hicp_core_es={"2026-11": 31.0})
    results = check_plausibility(df, config(spec("estat_hicp", "eurostat", key=GEOS)))
    assert found(results, "warn") == []


def test_null_limits_disable_the_check():
    df = frame(ecb_a={"2026-10": 0.0, "2026-11": 999.0})
    results = check_plausibility(df, config(spec(low=None, high=None, jump=None)))
    assert found(results, "warn") == []


# Level 3: revisions


def test_revisions_warn():
    revised = pd.DataFrame([("ecb_a", "2026-08", 2.0, 2.1, "2026-12-20")], columns=VINTAGE_COLUMNS)
    [result] = check_revisions(revised)
    assert (result.level, result.status, result.series_id) == (3, "warn", "ecb_a")
    assert "2026-08" in result.detail and "2,1" in result.detail


def test_no_revisions_pass():
    [result] = check_revisions(pd.DataFrame(columns=VINTAGE_COLUMNS))
    assert (result.level, result.status) == (3, "pass")


# Level 4: reconciliation and golden values


@pytest.mark.parametrize(("other", "status"), [(2.05, "pass"), (2.06, "fail"), (1.94, "fail")])
def test_reconciliation_fails_outside_tolerance(other, status):
    df = frame(ecb_a={"2026-11": 2.0}, estat_a={"2026-11": other})
    [result] = check_reconciliation(df, config(spec(), reconcile=[("ecb_a", "estat_a")]))
    assert (result.level, result.status) == (4, status)


def test_reconciliation_ignores_floating_point_noise():
    """2.10 - 2.05 is 0.0500000000000003 in floating point."""
    df = frame(ecb_a={"2026-11": 2.1}, estat_a={"2026-11": 2.05})
    [result] = check_reconciliation(df, config(spec(), reconcile=[("ecb_a", "estat_a")]))
    assert result.status == "pass"


def test_reconciliation_compares_only_common_months():
    df = frame(ecb_a=months("2000-01", 24), estat_a=months("2001-01", 12))
    [result] = check_reconciliation(df, config(spec(), reconcile=[("ecb_a", "estat_a")]))
    assert result.status == "pass"
    assert "12" in result.detail


def test_reconciliation_without_common_months_fails():
    df = frame(ecb_a=months("2025-01", 2), estat_a=months("2026-01", 2))
    [result] = check_reconciliation(df, config(spec(), reconcile=[("ecb_a", "estat_a")]))
    assert result.status == "fail"


def test_reconciliation_with_an_unknown_series_fails():
    """A typo in the config must not switch the check off silently."""
    df = frame(ecb_a=months("2026-10", 2))
    [result] = check_reconciliation(df, config(spec(), reconcile=[("ecb_a", "estat_typo")]))
    assert result.status == "fail"


@pytest.mark.parametrize(
    ("values", "status"),
    [({"2023-09": 4.0}, "pass"), ({"2023-09": 3.75}, "fail"), ({"2023-10": 4.0}, "fail")],
)
def test_golden_value(values, status):
    [result] = check_reconciliation(frame(ecb_dfr=values), config(spec("ecb_dfr")))
    assert (result.name, result.status) == ("golden", status)


def test_golden_values_of_other_reports_are_ignored():
    assert check_reconciliation(frame(ecb_a={"2026-11": 2.0}), config(spec())) == []


# Report


def test_write_quality_report(tmp_path):
    df = frame(ecb_a={"2026-10": 2.0, "2026-11": 5.1}, estat_a={"2026-11": 9.0})
    cfg = config(spec(), reconcile=[("ecb_a", "estat_a")])
    results = [
        *check_technical(df),
        *check_plausibility(df, cfg),
        *check_reconciliation(df, cfg),
    ]
    html, md = tmp_path / "q" / "quality.html", tmp_path / "q" / "quality.md"
    write_quality_report(results, df, html, md)
    summary = md.read_text(encoding="utf-8")
    passed = sum(r.status == "pass" for r in results)
    assert f"🟢 {passed} · 🟡 1 · 🔴 1" in summary
    assert "ecb_a" in summary
    page = html.read_text(encoding="utf-8")
    assert "Pointblank" in page
    assert f"🟢 {passed} · 🟡 1 · 🔴 1" in page


def contributions(total, parts):
    names = ("energy", "food", "services", "goods")
    series = {f"estat_contrib_{n}_ea": {"2026-11": v} for n, v in zip(names, parts, strict=True)}
    return frame(estat_hicp_headline_ea={"2026-11": total}, **series)


def test_contributions_sum_warns():
    [result] = check_contributions(contributions(3.7, (1.6, 0.3, 1.2, 0.3)))
    assert (result.level, result.name, result.status) == (2, "contributions_sum", "warn")
    assert "2026-11" in result.detail


def test_contributions_sum_passes():
    [result] = check_contributions(contributions(3.7, (1.63, 0.3, 1.44, 0.28)))
    assert (result.name, result.status) == ("contributions_sum", "pass")


def test_contributions_absent_passes():
    [result] = check_contributions(frame(estat_hicp_headline_ea={"2026-11": 3.7}))
    assert result.status == "pass"
