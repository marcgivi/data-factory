"""ECB Data Portal (SDMX REST API, CSV format)."""

import io

import pandas as pd

from factory.http import get_with_retry
from factory.models import STAGING_COLUMNS, SeriesSpec

BASE_URL = "https://data-api.ecb.europa.eu/service/data/"


class EcbConnector:
    source = "ecb"

    def fetch(self, spec: SeriesSpec, start: str) -> bytes:
        params = {"format": "csvdata", "startPeriod": start}
        return get_with_retry(BASE_URL + spec.key, params).content

    def to_staging(self, spec: SeriesSpec, payload: bytes, extracted_at: str) -> pd.DataFrame:
        raw = pd.read_csv(io.BytesIO(payload), usecols=["TIME_PERIOD", "OBS_VALUE"], dtype=str)
        # The ECB sends rows without a value, e.g. Spain core inflation before December 2001.
        raw = raw.dropna(subset=["OBS_VALUE"]).sort_values("TIME_PERIOD")
        # Rates are published daily: the last observation is the one in force at month end.
        monthly = raw.assign(date=raw["TIME_PERIOD"].str[:7]).drop_duplicates("date", keep="last")
        monthly = monthly[monthly["date"] < extracted_at[:7]].reset_index(drop=True)
        return pd.DataFrame(
            {
                "series_id": spec.series_id,
                "date": monthly["date"],
                "value": monthly["OBS_VALUE"].astype(float),
                "unit": spec.unit,
                "freq": "M",
                "source": self.source,
                "extracted_at": extracted_at,
            },
            columns=list(STAGING_COLUMNS),
        )
