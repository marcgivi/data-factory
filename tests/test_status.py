"""factory status: pending edition (no month skipped) and render check (spec 2026-12-31)."""

import json
import shutil

import pandas as pd
from conftest import REPORT, copy_root

from factory.cli import main
from factory.status import pending_edition


def extend_staging(root, months, drop=()):
    """Copy the 2026-11 rows of every series to later months (as if new data had arrived)."""
    path = root / "data" / "staging" / REPORT / "observations.csv"
    df = pd.read_csv(path, dtype={"date": str})
    last = df[df.date == "2026-11"]
    extra = []
    for month in months:
        rows = last.assign(date=month)
        rows = rows[~rows.series_id.isin(drop)] if month == months[-1] else rows
        extra.append(rows)
    pd.concat([df, *extra]).to_csv(path, index=False)


def copy_site(site_root, tmp_path):
    root = tmp_path / "root"
    shutil.copytree(site_root, root)
    return root


def test_pending_first_edition(tmp_path):
    root = copy_root(tmp_path / "root")
    assert pending_edition(root, REPORT) == "202611"


def test_pending_none_when_up_to_date(site_root):
    assert pending_edition(site_root, REPORT) is None


def test_pending_never_skips_a_month(site_root, tmp_path):
    root = copy_site(site_root, tmp_path)
    extend_staging(root, ["2026-12", "2027-01"])
    assert pending_edition(root, REPORT) == "202612"


def test_pending_waits_for_complete_month(site_root, tmp_path):
    root = copy_site(site_root, tmp_path)
    extend_staging(root, ["2026-12"], drop=["estat_hicp_headline_mt"])
    assert pending_edition(root, REPORT) is None


def test_status_writes_pending_json(tmp_path, monkeypatch, site_root):
    root = copy_root(tmp_path / "root")
    monkeypatch.chdir(root)
    assert main(["status", "--report", REPORT]) == 0
    path = root / "data" / "runs" / "pending_edition.json"
    assert json.loads(path.read_text(encoding="utf-8")) == [
        {"report": REPORT, "edition": "202611", "commentary": True}
    ]
    done = copy_site(site_root, tmp_path / "other")
    monkeypatch.chdir(done)
    assert main(["status", "--report", REPORT]) == 0
    assert json.loads((done / "data" / "runs" / "pending_edition.json").read_text()) == []


def test_status_exit_3_on_broken_premise(tmp_path, monkeypatch, capsys):
    root = copy_root(tmp_path / "root")
    ref = root / "reports" / REPORT / "reference" / "ecb_hike_cycles.csv"
    lines = ref.read_text(encoding="utf-8").splitlines()
    ref.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    monkeypatch.chdir(root)
    import tempfile

    (tmp_path / "tmp").mkdir()
    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path / "tmp"))
    assert main(["status", "--report", REPORT]) == 3
    assert "2026-06" in capsys.readouterr().err
    assert list((tmp_path / "tmp").iterdir()) == []


def test_edition_updates_pending_json(tmp_path, monkeypatch):
    """Review I2: after a publication, pending_edition.json no longer lists the published month."""
    root = copy_root(tmp_path / "root")
    monkeypatch.chdir(root)
    assert main(["status", "--report", REPORT]) == 0
    assert (
        main(["edition", "--report", REPORT, "--edition", "202611", "--published", "2027-01-08"])
        == 0
    )
    path = root / "data" / "runs" / "pending_edition.json"
    assert json.loads(path.read_text(encoding="utf-8")) == []
