import csv
import shutil
from pathlib import Path
from urllib.parse import parse_qs

import duckdb
import pytest

from factory.config import load_report_config
from factory.transform import run_sql_models

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "tipos-inflacion-europa"
COLUMNS = {
    "mart_tipos": ["date", "euribor_12m", "euribor_3m", "dfr", "mro", "mlf"],
    "mart_inflacion_ea_es": ["date", "geo", "headline", "core"],
    "mart_inflacion_paises": [
        "date",
        "geo",
        "geo_name_es",
        "headline",
        "core",
        "rank_headline_latest",
        "in_euro",
    ],
    "mart_ine": ["date", "ipc", "ipc_core"],
    "mart_componentes": ["date", "geo", "geo_name_es", "energy", "food", "services"],
    "mart_contribuciones": ["date", "energy", "food", "services", "goods"],
}


@pytest.fixture
def staging_dir(tmp_path):
    folder = tmp_path / "staging"
    folder.mkdir()
    shutil.copy(ROOT / "tests" / "fixtures" / "staging_small.csv", folder)
    return folder


@pytest.fixture
def marts(staging_dir, tmp_path):
    """The marts as written to disk, which is what the reports read."""
    out = tmp_path / "curated"
    result = run_sql_models(staging_dir, REPORT / "sql", out)
    assert set(result) == set(COLUMNS)
    tables = {}
    for path in out.glob("*.csv"):
        with path.open(encoding="utf-8", newline="") as f:
            tables[path.stem] = list(csv.DictReader(f))
    return tables


def test_marts_written(marts):
    assert {name: list(rows[0]) for name, rows in marts.items()} == COLUMNS


def test_rates_mart_has_one_row_per_month(marts):
    october, november = marts["mart_tipos"]
    assert october == {
        "date": "2026-10",
        "euribor_12m": "",
        "euribor_3m": "",
        "dfr": "2.5",
        "mro": "",
        "mlf": "",
    }
    assert list(november.values()) == ["2026-11", "3.3", "2.8", "2.5", "2.65", "2.9"]


def test_euro_area_and_spain_come_from_the_ecb(marts):
    assert [list(row.values()) for row in marts["mart_inflacion_ea_es"]] == [
        ["2026-11", "EA", "3.7", "2.4"],
        ["2026-11", "ES", "4.1", ""],
    ]


def test_ranking_latest_month(marts):
    """Euro countries only: Romania and both aggregates have higher values but are not ranked."""
    ranks = {
        (row["date"], row["geo"]): row["rank_headline_latest"]
        for row in marts["mart_inflacion_paises"]
        if row["rank_headline_latest"]
    }
    assert ranks == {("2026-11", "ES"): "1", ("2026-11", "BG"): "2", ("2026-11", "DE"): "3"}


def test_ranking_ignores_a_month_that_only_an_aggregate_has(staging_dir, tmp_path):
    with (staging_dir / "staging_small.csv").open("a", encoding="utf-8") as f:
        f.write("estat_hicp_headline_ea,2026-12,3.0,pct_yoy,M,eurostat,2027-01-07\n")
    df = run_sql_models(staging_dir, REPORT / "sql", tmp_path / "out")["mart_inflacion_paises"]
    ranked = df[df["rank_headline_latest"].notna()]
    assert set(ranked["date"]) == {"2026-11"}
    assert len(ranked) == 3


def test_countries_outside_the_euro_stay_in_the_table(marts):
    romania = [row for row in marts["mart_inflacion_paises"] if row["geo"] == "RO"]
    assert [(row["geo_name_es"], row["headline"]) for row in romania] == [("Rumanía", "9.0")]


def test_every_configured_country_has_a_name():
    sql = (REPORT / "sql" / "int_countries.sql").read_text(encoding="utf-8")
    known = {row[0] for row in duckdb.sql(sql).select("geo").fetchall()}
    for spec in load_report_config(REPORT / "config.yaml").series:
        if spec.source == "eurostat":
            assert set(parse_qs(spec.key.partition("?")[2])["geo"]) <= known


def test_models_run_in_order(staging_dir, tmp_path):
    """stg_ -> int_ -> mart_, which is not the alphabetical order."""
    sql_dir = tmp_path / "sql"
    sql_dir.mkdir()
    (sql_dir / "mart_a.sql").write_text("SELECT n + 1 AS n FROM int_a")
    (sql_dir / "int_a.sql").write_text("SELECT n + 1 AS n FROM stg_a;\n")
    (sql_dir / "stg_a.sql").write_text("SELECT count(*) AS n FROM staging")
    result = run_sql_models(staging_dir, sql_dir, tmp_path / "out")
    assert list(result) == ["mart_a"]
    rows = len((staging_dir / "staging_small.csv").read_text(encoding="utf-8").splitlines()) - 1
    assert result["mart_a"]["n"].tolist() == [rows + 2]


def test_unknown_prefix_is_rejected(staging_dir, tmp_path):
    sql_dir = tmp_path / "sql"
    sql_dir.mkdir()
    (sql_dir / "tipos.sql").write_text("SELECT 1")
    with pytest.raises(ValueError, match="tipos.sql"):
        run_sql_models(staging_dir, sql_dir, tmp_path / "out")


def test_mart_ine_columns(marts):
    assert marts["mart_ine"] == [{"date": "2026-11", "ipc": "4.0", "ipc_core": "2.6"}]


def test_country_mart_ignores_other_measures(marts):
    """Component ids (estat_hicp_energy_es...) must not leak into the headline/core table."""
    rows = marts["mart_inflacion_paises"]
    assert all(row["geo"] for row in rows)
    assert {(row["date"], row["geo"]) for row in rows if row["geo"] == "ES"} == {
        ("2026-10", "ES"),
        ("2026-11", "ES"),
    }


def test_mart_componentes_euro_countries_only(marts):
    rows = {(row["date"], row["geo"]): row for row in marts["mart_componentes"]}
    assert set(rows) == {("2026-11", "ES"), ("2026-11", "EA")}  # not RO, not BG before 2026
    assert rows["2026-11", "ES"] == {
        "date": "2026-11",
        "geo": "ES",
        "geo_name_es": "España",
        "energy": "16.6",
        "food": "2.3",
        "services": "3.7",
    }


def test_mart_contribuciones(marts):
    assert marts["mart_contribuciones"] == [
        {"date": "2026-11", "energy": "1.63", "food": "0.3", "services": "1.44", "goods": "0.28"}
    ]


def test_country_mart_flags_euro_membership(marts):
    flags = {(row["date"], row["geo"]): row["in_euro"] for row in marts["mart_inflacion_paises"]}
    assert flags["2026-11", "ES"] == "true"
    assert flags["2026-11", "RO"] == "false"
    assert flags["2026-11", "EA"] == "false"
