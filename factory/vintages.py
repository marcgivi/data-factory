"""Log of the values that a source changes after publishing them."""

from pathlib import Path

import pandas as pd

KEY = ["series_id", "date"]
VINTAGE_COLUMNS = ["series_id", "date", "old_value", "new_value", "detected_at"]


def detect_revisions(old: pd.DataFrame, new: pd.DataFrame, eps: float = 1e-9) -> pd.DataFrame:
    """Rows present in both tables whose value differs by more than ``eps``."""
    both = old[[*KEY, "value"]].merge(
        new[[*KEY, "value", "extracted_at"]],
        on=KEY,
        suffixes=("_old", "_new"),
        validate="one_to_one",
    )
    changed = both[(both["value_old"] - both["value_new"]).abs() > eps]
    return changed.rename(
        columns={
            "value_old": "old_value",
            "value_new": "new_value",
            "extracted_at": "detected_at",
        }
    )[VINTAGE_COLUMNS].reset_index(drop=True)


def revisions_of_month(path: Path, month: str) -> pd.DataFrame:
    """Revisions detected during ``month``, by any run, not only the current one."""
    if not path.exists():
        return pd.DataFrame(columns=VINTAGE_COLUMNS)
    log = pd.read_csv(path)
    return log[log["detected_at"].str.startswith(month)].reset_index(drop=True)


def append_vintages(revisions: pd.DataFrame, path: Path) -> None:
    if revisions.empty:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    revisions.to_csv(path, mode="a", header=not path.exists(), index=False, lineterminator="\n")
