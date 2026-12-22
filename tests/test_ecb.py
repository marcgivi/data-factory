from pathlib import Path

import pytest
import requests
import responses

from factory.connectors import get_connector
from factory.connectors.ecb import EcbConnector
from factory.http import SourceUnavailable, get_with_retry
from factory.models import STAGING_COLUMNS, SeriesSpec

FIXTURES = Path(__file__).parent / "fixtures" / "ecb"
URL = "https://data-api.ecb.europa.eu/service/data/FM/D.U2.EUR.4F.KR.DFR.LEV"


@pytest.fixture(autouse=True)
def no_waiting(monkeypatch):
    monkeypatch.setattr(get_with_retry.retry, "sleep", lambda seconds: None)


def spec(series_id="ecb_dfr", freq="D", unit="pct"):
    return SeriesSpec(
        series_id=series_id,
        source="ecb",
        key="FM/D.U2.EUR.4F.KR.DFR.LEV",
        unit=unit,
        freq=freq,
        label_es="Serie de prueba",
        min=None,
        max=None,
        max_monthly_jump=None,
        required_for_edition=True,
    )


def staging(fixture, extracted_at="2026-12-22", **kwargs):
    payload = (FIXTURES / fixture).read_bytes()
    return EcbConnector().to_staging(spec(**kwargs), payload, extracted_at)


def test_to_staging_monthly():
    df = staging("ecb_euribor_12m.csv", series_id="ecb_euribor_12m", freq="M")
    assert tuple(df.columns) == STAGING_COLUMNS
    assert len(df) == 24
    last = df.iloc[-1].to_dict()
    assert last == {
        "series_id": "ecb_euribor_12m",
        "date": "2026-11",
        "value": pytest.approx(3.3139048),
        "unit": "pct",
        "freq": "M",
        "source": "ecb",
        "extracted_at": "2026-12-22",
    }
    assert df["value"].dtype == float


def test_daily_rate_to_month_end():
    """The rate went from 2.25 to 2.50 on 16 September 2026."""
    df = staging("ecb_dfr_change_mid_month.csv")
    assert dict(zip(df["date"], df["value"], strict=True)) == {
        "2026-08": 2.25,
        "2026-09": 2.5,
        "2026-10": 2.5,
    }


def test_month_end_does_not_depend_on_row_order():
    head, *rows = (FIXTURES / "ecb_dfr_change_mid_month.csv").read_text().splitlines()
    payload = "\n".join([head, *reversed(rows)]).encode()
    df = EcbConnector().to_staging(spec(), payload, "2026-12-22")
    assert list(df["value"]) == [2.25, 2.5, 2.5]


def cut_at(day):
    """The September 2026 fixture as if the response had stopped at ``day``."""
    head, *rows = (FIXTURES / "ecb_dfr_change_mid_month.csv").read_text().splitlines()
    return "\n".join([head, *(row for row in rows if row.split(",")[8] <= day)]).encode()


def test_daily_month_without_its_last_day_is_dropped():
    """Cut on the 15th, September would be stored as 2.25, the rate before the change."""
    df = EcbConnector().to_staging(spec(), cut_at("2026-09-15"), "2026-12-22")
    assert list(df["date"]) == ["2026-08"]


def test_business_day_month_may_end_a_few_days_early():
    df = EcbConnector().to_staging(spec(freq="B"), cut_at("2026-09-28"), "2026-12-22")
    assert list(df["date"]) == ["2026-08", "2026-09"]
    df = EcbConnector().to_staging(spec(freq="B"), cut_at("2026-09-15"), "2026-12-22")
    assert list(df["date"]) == ["2026-08"]


def test_rejects_a_key_that_returns_several_series():
    one = (FIXTURES / "ecb_euribor_12m.csv").read_text()
    other = (FIXTURES / "ecb_euribor_3m.csv").read_text().partition("\n")[2]
    with pytest.raises(ValueError, match="several series"):
        EcbConnector().to_staging(spec(freq="M"), (one + other).encode(), "2026-12-22")


def test_current_month_dropped():
    df = staging("ecb_dfr.csv", extracted_at="2026-12-22")
    assert list(df["date"]) == ["2026-10", "2026-11"]


def test_empty_values_dropped():
    df = staging("ecb_hicp_es_core_missing_values.csv", freq="M")
    assert list(df["date"]) == ["2001-12", "2002-01", "2002-02"]


@responses.activate
def test_fetch_requests_csv_from_start():
    responses.get(
        URL,
        body=b"payload",
        match=[
            responses.matchers.query_param_matcher({"format": "csvdata", "startPeriod": "1999-01"}),
            responses.matchers.request_kwargs_matcher({"timeout": 150}),
        ],
    )
    assert get_connector("ecb").fetch(spec(), "1999-01") == b"payload"


@responses.activate
def test_retry_then_fail():
    responses.get(URL, status=503)
    with pytest.raises(SourceUnavailable):
        get_with_retry(URL)
    assert len(responses.calls) == 6


@responses.activate
@pytest.mark.parametrize(
    "error",
    [
        requests.Timeout,
        requests.ConnectionError,
        requests.exceptions.ChunkedEncodingError,  # connection dropped halfway
        requests.exceptions.ContentDecodingError,
    ],
)
def test_retry_on_network_error(error):
    responses.get(URL, body=error())
    with pytest.raises(SourceUnavailable):
        get_with_retry(URL)
    assert len(responses.calls) == 6


@responses.activate
def test_any_other_request_error_is_source_unavailable():
    responses.get(URL, body=requests.TooManyRedirects())
    with pytest.raises(SourceUnavailable):
        get_with_retry(URL)
    assert len(responses.calls) == 1


@responses.activate
def test_retry_succeeds_after_429():
    responses.get(URL, status=429)
    responses.get(URL, body="ok")
    assert get_with_retry(URL).text == "ok"
    assert len(responses.calls) == 2


@responses.activate
def test_wrong_key_fails_without_retrying():
    responses.get(URL, status=404)
    with pytest.raises(SourceUnavailable, match="404"):
        get_with_retry(URL)
    assert len(responses.calls) == 1
