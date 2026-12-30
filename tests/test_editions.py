"""Preparing an edition: archive folder, editions.json, latest redirect, shared assets."""

import json
from datetime import date

import pandas as pd
import pytest
from conftest import REPORT, copy_root

from factory.editions import assets_version, ensure_assets, prepare_edition, read_editions

FILES = {
    "dashboard-202611.html",
    "metodologia-202611.html",
    "informe-202611.pdf",
    "onepager-202611.pdf",
    "imagen-movil-202611.png",
    "facts-202611.json",
    "avisos-202611.json",
}


def test_prepare_creates_layout(site_root):
    folder = site_root / "site" / REPORT / "ediciones" / "202611"
    assert {p.name for p in folder.iterdir()} == FILES
    assert (site_root / "site" / "assets" / assets_version() / "plotly.min.js").exists()
    data = json.loads((site_root / "site" / REPORT / "editions.json").read_text(encoding="utf-8"))
    assert data[0] == {"edition": "202611", "label": "Noviembre de 2026", "published": "2027-01-08"}
    assert [e["edition"] for e in data] == ["202611", "202610"]
    html = (folder / "dashboard-202611.html").read_text(encoding="utf-8")
    assert f'src="../../../assets/{assets_version()}/plotly.min.js"' in html
    assert '<option value="202610"' in html


def test_refuses_existing(site_root):
    folder = site_root / "site" / REPORT / "ediciones" / "202611"
    before = folder.stat().st_mtime_ns
    with pytest.raises(FileExistsError, match="202611"):
        prepare_edition(REPORT, "202611", date(2027, 1, 9), site_root)
    assert folder.stat().st_mtime_ns == before
    assert read_editions(site_root, REPORT)[0].published == "2027-01-08"


def test_ultima_redirects_to_latest(site_root):
    html = (site_root / "site" / REPORT / "ultima" / "index.html").read_text(encoding="utf-8")
    assert "url=../ediciones/202611/dashboard-202611.html" in html
    assert 'href="../ediciones/202611/dashboard-202611.html"' in html


def test_failed_edition_leaves_nothing(tmp_path, monkeypatch):
    root = copy_root(tmp_path / "root")
    monkeypatch.setenv("FACTORY_CHROME", str(tmp_path / "no-chrome"))
    with pytest.raises(RuntimeError):
        prepare_edition(REPORT, "202610", date(2026, 12, 8), root)
    ediciones = root / "site" / REPORT / "ediciones"
    assert not (ediciones / "202610").exists()
    assert not list(ediciones.glob(".tmp-render-*")) if ediciones.exists() else True
    assert read_editions(root, REPORT) == []


def test_assets_versions_are_kept(tmp_path):
    root = copy_root(tmp_path / "root")
    old = root / "site" / "assets" / "plotly-0.0.0"
    old.mkdir(parents=True)
    (old / "x.js").write_text("old", encoding="utf-8")
    version = ensure_assets(root)
    assert (old / "x.js").read_text(encoding="utf-8") == "old"
    assert (root / "site" / "assets" / version / "barlow-latin-400-normal.woff2").exists()


def test_not_ready_refuses(tmp_path):
    root = copy_root(tmp_path / "root")
    staging = root / "data" / "staging" / REPORT / "observations.csv"
    df = pd.read_csv(staging, dtype={"date": str})
    df = df[~((df.series_id == "estat_hicp_headline_mt") & (df.date == "2026-11"))]
    df.to_csv(staging, index=False)
    with pytest.raises(ValueError, match="estat_hicp_headline_mt"):
        prepare_edition(REPORT, "202611", date(2027, 1, 8), root)
    assert not (root / "site" / REPORT / "ediciones" / "202611").exists()
