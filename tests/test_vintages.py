import pandas as pd

from factory.models import STAGING_COLUMNS
from factory.store import upsert_staging
from factory.vintages import append_vintages, detect_revisions


def rows(value, extracted_at):
    return pd.DataFrame(
        [
            ("hicp_es", "2026-09", value, "pct_yoy", "M", "eurostat", extracted_at),
            ("hicp_es", "2026-10", 3.5, "pct_yoy", "M", "eurostat", extracted_at),
        ],
        columns=list(STAGING_COLUMNS),
    )


REVISION = {
    "series_id": "hicp_es",
    "date": "2026-09",
    "old_value": 3.0,
    "new_value": 3.1,
    "detected_at": "2026-12-20",
}


def test_revision_logged(tmp_path):
    staging, vintages = tmp_path / "staging.csv", tmp_path / "vintages" / "demo.csv"
    upsert_staging(rows(3.0, "2026-11-20"), staging)
    append_vintages(upsert_staging(rows(3.1, "2026-12-20"), staging).revised, vintages)
    assert pd.read_csv(vintages).to_dict("records") == [REVISION]
    assert pd.read_csv(staging)["value"].tolist() == [3.1, 3.5]


def test_new_and_missing_rows_are_not_revisions():
    old = rows(3.0, "2026-11-20")
    assert detect_revisions(old.iloc[:1], old.iloc[1:]).empty


def test_difference_within_eps_is_not_a_revision():
    assert detect_revisions(rows(3.0, "2026-11-20"), rows(3.0 + 1e-12, "2026-12-20")).empty


def test_vintages_accumulate(tmp_path):
    path = tmp_path / "demo.csv"
    a = detect_revisions(rows(3.0, "2026-11-20"), rows(3.1, "2026-12-20"))
    b = detect_revisions(rows(3.1, "2026-12-20"), rows(3.2, "2027-01-20"))
    append_vintages(a, path)
    append_vintages(b, path)
    assert pd.read_csv(path)["new_value"].tolist() == [3.1, 3.2]


def test_no_revisions_write_nothing(tmp_path):
    same = rows(3.0, "2026-11-20")
    append_vintages(detect_revisions(same, same), tmp_path / "demo.csv")
    assert not (tmp_path / "demo.csv").exists()
