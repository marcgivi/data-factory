"""Eurostat Statistics API (JSON-stat 2.0)."""

import json
from itertools import product
from urllib.parse import parse_qs

import pandas as pd

from factory.http import get_with_retry
from factory.models import STAGING_COLUMNS, SeriesSpec

BASE_URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"


class EurostatConnector:
    source = "eurostat"

    def fetch(self, spec: SeriesSpec, start: str) -> bytes:
        dataset, _, query = spec.key.partition("?")
        params = parse_qs(query) | {"sinceTimePeriod": start}
        return get_with_retry(BASE_URL + dataset, params).content

    def to_staging(self, spec: SeriesSpec, payload: bytes, extracted_at: str) -> pd.DataFrame:
        """One response holds every country; each becomes the series {series_id}_{geo}."""
        data = json.loads(payload)
        for name, size in zip(data["id"], data["size"], strict=True):
            if name not in ("geo", "time") and size != 1:
                raise ValueError(f"{spec.series_id}: {name} has {size} items, expected 1")

        # JSON-stat numbers the cells in row-major order over the dimensions listed in "id".
        # Every other dimension has a single item, so only geo and time matter.
        order = [name for name in data["id"] if name in ("geo", "time")]
        codes = [_codes(data["dimension"][name]) for name in order]
        rows = []
        for position, cell in enumerate(product(*codes)):
            value = data["value"].get(str(position))
            item = dict(zip(order, cell, strict=True))
            if value is None or item["time"] >= extracted_at[:7]:
                continue
            rows.append(
                {
                    "series_id": f"{spec.series_id}_{item['geo']}".lower(),
                    "date": item["time"],
                    "value": float(value),
                    "unit": spec.unit,
                    "freq": "M",
                    "source": self.source,
                    "extracted_at": extracted_at,
                }
            )
        return pd.DataFrame(rows, columns=list(STAGING_COLUMNS))


def _codes(dimension: dict) -> list[str]:
    index = dimension["category"]["index"]
    return sorted(index, key=index.get)
