"""Run a report's SQL models with DuckDB, in memory."""

from pathlib import Path

import duckdb
import pandas as pd

LAYERS = ("stg", "int", "mart")
STAGING_TYPES = {
    "series_id": "VARCHAR",
    "date": "VARCHAR",
    "value": "DOUBLE",
    "unit": "VARCHAR",
    "freq": "VARCHAR",
    "source": "VARCHAR",
    "extracted_at": "VARCHAR",
}


def run_sql_models(staging_dir: Path, sql_dir: Path, out_dir: Path) -> dict[str, pd.DataFrame]:
    """Create one view per ``.sql`` file and write every ``mart_*`` to ``out_dir`` as CSV.

    The staging CSVs are available to the models as the table ``staging``. Files run layer by
    layer (stg_, int_, mart_) and by name within each layer. Each one holds a single SELECT.
    """
    out_dir.mkdir(parents=True, exist_ok=True)
    marts = {}
    with duckdb.connect() as con:
        con.read_csv(str(staging_dir / "*.csv"), columns=STAGING_TYPES).create("staging")
        for path in sorted(sql_dir.glob("*.sql"), key=_order):
            query = path.read_text(encoding="utf-8").strip().rstrip(";")
            con.execute(f'CREATE VIEW "{path.stem}" AS {query}')
            if path.stem.startswith("mart_"):
                model = con.table(path.stem)
                model.write_csv(str(out_dir / f"{path.stem}.csv"), header=True)
                marts[path.stem] = model.df()
    return marts


def _order(path: Path) -> tuple[int, str]:
    layer = path.stem.partition("_")[0]
    if layer not in LAYERS:
        raise ValueError(f"{path.name}: model names must start with stg_, int_ or mart_")
    return LAYERS.index(layer), path.stem
