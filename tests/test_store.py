import gzip

import pandas as pd
import pytest

from factory.models import STAGING_COLUMNS
from factory.store import save_raw, upsert_staging


def rows(*items, extracted_at="2026-11-20"):
    return pd.DataFrame(
        [
            (sid, date, value, "pct_yoy", "M", "eurostat", extracted_at)
            for sid, date, value in items
        ],
        columns=list(STAGING_COLUMNS),
    )


FIRST = rows(("hicp_es", "2026-09", 3.0), ("hicp_es", "2026-10", 3.5), ("hicp_ea", "2026-10", 2.5))


@pytest.fixture
def path(tmp_path):
    return tmp_path / "staging" / "demo.csv"


def values(path):
    df = pd.read_csv(path)
    return {(r.series_id, r.date): r.value for r in df.itertuples()}


def test_first_load_writes_sorted_rows(path):
    update = upsert_staging(FIRST, path)
    assert update.new_rows == 3
    assert update.revised.empty
    assert update.missing_latest == []
    df = pd.read_csv(path)
    assert tuple(df.columns) == STAGING_COLUMNS
    assert list(zip(df["series_id"], df["date"], strict=True)) == [
        ("hicp_ea", "2026-10"),
        ("hicp_es", "2026-09"),
        ("hicp_es", "2026-10"),
    ]


def test_upsert_idempotent(path):
    upsert_staging(FIRST, path)
    before = path.read_bytes()
    assert upsert_staging(FIRST, path).new_rows == 0
    assert path.read_bytes() == before


def test_same_values_on_a_later_day_change_nothing(path):
    """Otherwise every run would rewrite every line of the CSV."""
    upsert_staging(FIRST, path)
    before = path.read_bytes()
    upsert_staging(FIRST.assign(extracted_at="2026-11-27"), path)
    assert path.read_bytes() == before


def test_shorter_response_keeps_rows(path):
    upsert_staging(FIRST, path)
    update = upsert_staging(rows(("hicp_es", "2026-09", 3.0), ("hicp_ea", "2026-10", 2.5)), path)
    assert update.missing_latest == ["hicp_es"]
    assert values(path)[("hicp_es", "2026-10")] == 3.5


def test_series_absent_from_the_response_is_missing(path):
    upsert_staging(FIRST, path)
    update = upsert_staging(FIRST[FIRST["series_id"] == "hicp_es"], path)
    assert update.missing_latest == ["hicp_ea"]
    assert len(values(path)) == 3


def test_new_month_is_added(path):
    upsert_staging(FIRST, path)
    new = pd.concat([FIRST, rows(("hicp_es", "2026-11", 4.1))])
    update = upsert_staging(new, path)
    assert update.new_rows == 1
    assert update.missing_latest == []
    assert values(path)[("hicp_es", "2026-11")] == 4.1


def test_revised_value_replaces_the_old_one(path):
    upsert_staging(FIRST, path)
    new = FIRST.assign(extracted_at="2026-12-20")
    new.loc[new["date"] == "2026-09", "value"] = 3.1
    update = upsert_staging(new, path)
    assert update.new_rows == 0
    assert len(update.revised) == 1
    assert values(path)[("hicp_es", "2026-09")] == 3.1


def test_duplicate_rows_are_rejected(path):
    with pytest.raises(ValueError):
        upsert_staging(pd.concat([FIRST, FIRST]), path)
    assert not path.exists()


def test_raw_path_and_content(tmp_path):
    csv = save_raw("ecb", "ecb_dfr", b"KEY,FREQ\r\n", "2026-12-20", tmp_path)
    json = save_raw("eurostat", "estat_hicp", b'{"id": []}', "2026-12-20", tmp_path)
    assert csv == tmp_path / "raw" / "ecb" / "2026-12-20" / "ecb_dfr.csv.gz"
    assert json == tmp_path / "raw" / "eurostat" / "2026-12-20" / "estat_hicp.json.gz"
    assert gzip.decompress(csv.read_bytes()) == b"KEY,FREQ\r\n"


def test_raw_never_overwritten(tmp_path):
    first = save_raw("ecb", "ecb_dfr", b"one", "2026-12-20", tmp_path)
    same = save_raw("ecb", "ecb_dfr", b"one", "2026-12-20", tmp_path)
    other = save_raw("ecb", "ecb_dfr", b"two", "2026-12-20", tmp_path)
    assert same == first
    assert other.name == "ecb_dfr-2.csv.gz"
    assert gzip.decompress(first.read_bytes()) == b"one"
    assert gzip.decompress(other.read_bytes()) == b"two"
