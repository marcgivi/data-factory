"""INE (Spain's statistics office) Tempus API: one series per request, JSON."""

import json
from datetime import date

import pandas as pd

from factory.http import get_with_retry
from factory.models import STAGING_COLUMNS, SeriesSpec

BASE_URL = "https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/"


class IneConnector:
    source = "ine"

    def fetch(self, spec: SeriesSpec, start: str) -> bytes:
        """``spec.key`` is the INE series code, e.g. IPC290750."""
        first = start.replace("-", "") + "01"
        params = {"date": f"{first}:{date.today().year}1231"}
        return get_with_retry(BASE_URL + spec.key, params).content

    def to_staging(self, spec: SeriesSpec, payload: bytes, extracted_at: str) -> pd.DataFrame:
        rows = []
        for item in json.loads(payload)["Data"]:
            month = f"{item['Anyo']}-{int(item['FK_Periodo']):02d}"
            if item["Valor"] is None or month >= extracted_at[:7]:
                continue
            rows.append(
                {
                    "series_id": spec.series_id,
                    "date": month,
                    "value": float(item["Valor"]),
                    "unit": spec.unit,
                    "freq": "M",
                    "source": self.source,
                    "extracted_at": extracted_at,
                }
            )
        return pd.DataFrame(rows, columns=list(STAGING_COLUMNS))
