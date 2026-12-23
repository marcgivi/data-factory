"""What every connector must offer."""

from typing import Protocol

import pandas as pd

from factory.models import SeriesSpec


class Connector(Protocol):
    source: str

    def fetch(self, spec: SeriesSpec, start: str) -> bytes:
        """Download a series from ``start`` (YYYY-MM) and return the response untouched."""
        ...

    def to_staging(self, spec: SeriesSpec, payload: bytes, extracted_at: str) -> pd.DataFrame:
        """Turn a response into rows with STAGING_COLUMNS, one per series and complete month.

        ``extracted_at`` is an ISO date. Its month is still open, so it is always dropped.
        """
        ...
