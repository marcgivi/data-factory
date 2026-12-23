"""Raw copies of each download and the staging history."""

import gzip
from dataclasses import dataclass
from itertools import count
from pathlib import Path

import pandas as pd

from factory.models import STAGING_COLUMNS
from factory.vintages import KEY, detect_revisions


@dataclass
class StagingUpdate:
    new_rows: int
    revised: pd.DataFrame
    missing_latest: list[str]  # series whose last known month is not in the new data


def save_raw(source: str, series_id: str, payload: bytes, extracted_at: str, root: Path) -> Path:
    """Save a response as ``<root>/raw/<source>/<day>/<series_id>.<ext>.gz``.

    ``root`` is ``data/``. Compressed because the ECB files take 11 MB per run, 0.2 MB in gzip.
    Existing files are never overwritten: a different response on the same day gets a suffix.
    """
    folder = root / "raw" / source / extracted_at[:10]
    folder.mkdir(parents=True, exist_ok=True)
    ext = "json" if payload.lstrip().startswith(b"{") else "csv"
    path = folder / f"{series_id}.{ext}.gz"
    for n in count(2):
        if not path.exists():
            path.write_bytes(gzip.compress(payload, mtime=0))
            return path
        if gzip.decompress(path.read_bytes()) == payload:
            return path
        path = folder / f"{series_id}-{n}.{ext}.gz"


def upsert_staging(new: pd.DataFrame, path: Path) -> StagingUpdate:
    """Add new and revised rows to the staging CSV.

    Rows that the source no longer sends are kept. Rows whose value has not changed keep their
    original ``extracted_at``, so a run without news leaves the file as it was.
    """
    if path.exists():
        old = pd.read_csv(path)
    else:
        old = pd.DataFrame(columns=list(STAGING_COLUMNS))
    if new.duplicated(KEY).any():
        raise ValueError("duplicate (series_id, date) rows in the new data")

    revised = detect_revisions(old, new)
    old_keys, new_keys = _keys(old), _keys(new)
    added = ~new_keys.isin(old_keys)
    changed = _keys(revised)
    parts = [old[~old_keys.isin(changed)], new[added | new_keys.isin(changed)]]
    merged = pd.concat([part for part in parts if not part.empty] or [new])
    path.parent.mkdir(parents=True, exist_ok=True)
    merged.sort_values(KEY)[list(STAGING_COLUMNS)].to_csv(path, index=False, lineterminator="\n")

    last = old.groupby("series_id", as_index=False)["date"].max()
    missing = last[~_keys(last).isin(new_keys)]
    return StagingUpdate(int(added.sum()), revised, sorted(missing["series_id"]))


def _keys(df: pd.DataFrame) -> pd.MultiIndex:
    return pd.MultiIndex.from_frame(df[KEY])
