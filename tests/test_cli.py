import json
from datetime import UTC, datetime

import pytest
import yaml

import factory.cli as cli
from factory.http import SourceUnavailable
from factory.models import STAGING_COLUMNS

NOW = datetime(2026, 12, 20, 6, 17, tzinfo=UTC)
LATER = datetime(2026, 12, 27, 6, 17, tzinfo=UTC)
GOOD = {"ecb_a": {"2026-10": 2.0, "2026-11": 2.1}, "ecb_b": {"2026-10": 2.0, "2026-11": 2.1}}


class FakeConnector:
    """Stands in for the network: serves the values it is given, or fails."""

    source = "ecb"

    def __init__(self, data):
        self.data = data

    def fetch(self, spec, start):
        values = self.data[spec.series_id]
        if isinstance(values, Exception):
            raise values
        return json.dumps(values).encode()

    def to_staging(self, spec, payload, extracted_at):
        import pandas as pd

        rows = [
            (spec.series_id, date, value, spec.unit, "M", "ecb", extracted_at)
            for date, value in dict(json.loads(payload)).items()
        ]
        return pd.DataFrame(rows, columns=list(STAGING_COLUMNS))


@pytest.fixture
def run(tmp_path, monkeypatch):
    folder = tmp_path / "reports" / "demo"
    (folder / "sql").mkdir(parents=True)
    series = [
        {
            "series_id": sid,
            "source": "ecb",
            "key": sid,
            "unit": "pct",
            "freq": "M",
            "label_es": sid,
            "min": -1,
            "max": 10,
            "max_monthly_jump": 1.0,
            "required_for_edition": True,
        }
        for sid in ("ecb_a", "ecb_b")
    ]
    config = {
        "report_id": "demo",
        "title_es": "Demo",
        "start": "1999-01",
        "series": series,
        "reconcile": [["ecb_a", "ecb_b"]],
        "tolerance_pp": 0.05,
    }
    (folder / "config.yaml").write_text(yaml.safe_dump(config), encoding="utf-8")
    (folder / "sql" / "mart_demo.sql").write_text(
        "SELECT date, value FROM staging WHERE series_id = 'ecb_a' ORDER BY date"
    )

    def _run(data, now=NOW):
        monkeypatch.setattr(cli, "get_connector", lambda source: FakeConnector(data))
        return cli.run_data("demo", tmp_path, now)

    return _run


def snapshot(folder):
    return {p.relative_to(folder): p.read_bytes() for p in folder.rglob("*") if p.is_file()}


def last_run(tmp_path):
    return json.loads((tmp_path / "data" / "runs" / "last_run.json").read_text(encoding="utf-8"))


def curated(tmp_path):
    return tmp_path / "data" / "curated" / "demo" / "mart_demo.csv"


def test_happy_path_writes_curated(run, tmp_path):
    assert run(GOOD) == 0
    assert curated(tmp_path).read_text() == "date,value\n2026-10,2.0\n2026-11,2.1\n"
    assert (tmp_path / "data" / "raw" / "ecb" / "2026-12-20" / "ecb_a.json.gz").exists()
    assert "🔴 0" in (tmp_path / "data" / "runs" / "quality-demo.md").read_text(encoding="utf-8")
    assert last_run(tmp_path) == {
        "run_at": "2026-12-20T06:17:00+00:00",
        "status": "ok",
        "new_rows": 4,
        "revisions": 0,
        "warnings": [],
        "failures": [],
    }


def test_second_run_without_news_changes_no_data(run, tmp_path):
    run(GOOD)
    before = {d: snapshot(tmp_path / "data" / d) for d in ("staging", "curated")}
    assert run(GOOD, LATER) == 0
    assert {d: snapshot(tmp_path / "data" / d) for d in ("staging", "curated")} == before
    assert last_run(tmp_path)["new_rows"] == 0
    assert last_run(tmp_path)["run_at"].startswith("2026-12-27")


def test_blocking_check_keeps_previous_curated(run, tmp_path):
    run(GOOD)
    before = curated(tmp_path).read_bytes()
    assert run({**GOOD, "ecb_a": {"2026-10": 2.0, "2026-11": 2.5}}, LATER) == 1
    assert curated(tmp_path).read_bytes() == before
    result = last_run(tmp_path)
    assert result["status"] == "blocked"
    assert "ecb_a / ecb_b" in result["failures"][0]


def test_source_down_exit_2_no_partial_staging(run, tmp_path):
    run(GOOD)
    before = snapshot(tmp_path / "data")
    down = {"ecb_a": {"2026-11": 9.9}, "ecb_b": SourceUnavailable("HTTP 503")}
    assert run(down, LATER) == 2
    after = snapshot(tmp_path / "data")
    changed = {str(path) for path in after if after[path] != before.get(path)}
    assert changed == {"runs/last_run.json"}
    result = last_run(tmp_path)
    assert result["status"] == "source_unavailable"
    assert "503" in result["failures"][0]


def test_revision_is_logged_and_warned(run, tmp_path):
    run(GOOD)
    revised = {sid: {"2026-10": 2.2, "2026-11": 2.1} for sid in GOOD}
    assert run(revised, LATER) == 0
    result = last_run(tmp_path)
    assert result["status"] == "warnings"
    assert result["revisions"] == 2
    assert len(result["warnings"]) == 2
    log = (tmp_path / "data" / "vintages" / "demo.csv").read_text().splitlines()
    assert log[1] == "ecb_a,2026-10,2.0,2.2,2026-12-27"


def test_revision_stays_in_the_report_for_the_rest_of_the_month(run, tmp_path):
    """The day-27 report must still show what the day-20 run found."""
    old = {sid: {"2026-10": 1.9, "2026-11": 2.1} for sid in GOOD}
    run(old, datetime(2026, 11, 20, tzinfo=UTC))
    run(GOOD)
    run(GOOD, LATER)
    result = last_run(tmp_path)
    assert result["revisions"] == 0
    assert len([w for w in result["warnings"] if w.startswith("revisions")]) == 2
    run(GOOD, datetime(2027, 1, 20, tzinfo=UTC))
    assert not [w for w in last_run(tmp_path)["warnings"] if w.startswith("revisions")]


def test_new_month_missing_for_one_series_warns(run, tmp_path):
    october = {sid: {"2026-10": 2.0} for sid in GOOD}
    run(october, datetime(2026, 11, 20, tzinfo=UTC))
    assert run({**GOOD, "ecb_b": {"2026-10": 2.0}}) == 0
    result = last_run(tmp_path)
    assert result["status"] == "warnings"
    assert ["ecb_b" in w and "2026-11" in w for w in result["warnings"]] == [True]


def test_empty_series_on_first_load_blocks(run, tmp_path):
    assert run({**GOOD, "ecb_a": {}}) == 1
    assert not curated(tmp_path).exists()
    assert "ecb_a" in last_run(tmp_path)["failures"][0]


def test_missing_latest_month_keeps_the_row_and_warns(run, tmp_path):
    run(GOOD)
    before = curated(tmp_path).read_bytes()
    assert run({**GOOD, "ecb_a": {"2026-10": 2.0}}, LATER) == 0
    assert curated(tmp_path).read_bytes() == before
    assert "ecb_a" in last_run(tmp_path)["warnings"][0]


def test_unreadable_response_is_blocked(run, tmp_path):
    run(GOOD)
    before = snapshot(tmp_path / "data" / "staging")
    assert run({**GOOD, "ecb_a": "not a table"}, LATER) == 1
    assert snapshot(tmp_path / "data" / "staging") == before
    assert last_run(tmp_path)["status"] == "blocked"


def test_last_run_written_always(run, tmp_path):
    """Even when the code itself breaks, the error is raised and the run leaves a trace."""
    with pytest.raises(RuntimeError):
        run({**GOOD, "ecb_a": RuntimeError("bug")})
    result = last_run(tmp_path)
    assert result["status"] == "error"
    assert "bug" in result["failures"][0]


def test_command_line(run, tmp_path, monkeypatch):
    run(GOOD)
    monkeypatch.chdir(tmp_path)
    assert cli.main(["data", "--report", "demo"]) == 0


def test_unknown_report(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert cli.main(["data", "--report", "nope"]) == 1
    assert "nope" in capsys.readouterr().err


def test_optional_source_down_does_not_block(run, tmp_path):
    """Final review: an INE outage (required_for_edition: false) must not stop the data run."""
    path = tmp_path / "reports" / "demo" / "config.yaml"
    config = yaml.safe_load(path.read_text(encoding="utf-8"))
    optional = {**config["series"][0], "series_id": "ecb_c", "key": "ecb_c"}
    optional["required_for_edition"] = False
    config["series"].append(optional)
    path.write_text(yaml.safe_dump(config), encoding="utf-8")
    assert run({**GOOD, "ecb_c": {"2026-10": 1.0, "2026-11": 1.1}}) == 0
    down = {**GOOD, "ecb_c": SourceUnavailable("HTTP 503")}
    assert run(down, LATER) == 0
    result = last_run(tmp_path)
    assert any("ecb_c" in w and "503" in w for w in result["warnings"])
    staging = (tmp_path / "data" / "staging" / "demo" / "observations.csv").read_text()
    assert "ecb_c,2026-11,1.1" in staging
