import json
from pathlib import Path

import pytest
import responses

from factory.connectors import get_connector
from factory.connectors.eurostat import EurostatConnector
from factory.models import STAGING_COLUMNS, SeriesSpec

FIXTURES = Path(__file__).parent / "fixtures" / "eurostat"
SPEC = SeriesSpec(
    series_id="estat_hicp_headline",
    source="eurostat",
    key="prc_hicp_minr?coicop18=TOTAL&unit=RCH_A&geo=ES&geo=EA",
    unit="pct_yoy",
    freq="M",
    label_es="Serie de prueba",
    min=None,
    max=None,
    max_monthly_jump=None,
    required_for_edition=True,
)


def staging(fixture, extracted_at="2026-12-22"):
    return EurostatConnector().to_staging(SPEC, (FIXTURES / fixture).read_bytes(), extracted_at)


def test_jsonstat_to_long():
    df = staging("hicp_headline.json")
    assert tuple(df.columns) == STAGING_COLUMNS
    assert set(df["series_id"]) == {
        "estat_hicp_headline_de",
        "estat_hicp_headline_es",
        "estat_hicp_headline_fr",
        "estat_hicp_headline_ea",
        "estat_hicp_headline_eu27_2020",
    }
    assert len(df) == 5 * 24
    assert df["value"].dtype == float
    assert set(df["source"]) == {"eurostat"}
    assert set(df["unit"]) == {"pct_yoy"}
    november = df[df["date"] == "2026-11"].set_index("series_id")["value"]
    assert november["estat_hicp_headline_ea"] == 3.7
    assert november["estat_hicp_headline_es"] == 4.1


def test_missing_values_dropped():
    """Spain has no core inflation before December 2001; Germany does."""
    df = staging("hicp_core_missing_values.json")
    dates = df.groupby("series_id")["date"].apply(list)
    assert dates["estat_hicp_headline_es"] == ["2001-12", "2002-01", "2002-02", "2002-03"]
    assert len(dates["estat_hicp_headline_de"]) == 6


def test_current_month_dropped():
    df = staging("hicp_headline.json", extracted_at="2026-11-30")
    assert df["date"].max() == "2026-10"


def test_rejects_a_response_with_an_unfiltered_dimension():
    """Several items in one dimension would be mixed up under the same series_id."""
    payload = json.loads((FIXTURES / "hicp_headline.json").read_text(encoding="utf-8"))
    payload["size"][payload["id"].index("coicop18")] = 2
    with pytest.raises(ValueError, match="coicop18"):
        EurostatConnector().to_staging(SPEC, json.dumps(payload).encode(), "2026-12-22")


@responses.activate
def test_fetch_sends_every_filter():
    responses.get(
        "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/prc_hicp_minr",
        body=b"payload",
        match=[
            responses.matchers.query_param_matcher(
                {
                    "coicop18": "TOTAL",
                    "unit": "RCH_A",
                    "geo": ["ES", "EA"],
                    "sinceTimePeriod": "1999-01",
                }
            )
        ],
    )
    assert get_connector("eurostat").fetch(SPEC, "1999-01") == b"payload"
