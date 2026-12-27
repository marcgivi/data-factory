import json
from dataclasses import replace
from pathlib import Path

import responses

from factory.connectors import get_connector
from factory.connectors.ine import BASE_URL, IneConnector
from factory.models import STAGING_COLUMNS, SeriesSpec

FIXTURES = Path(__file__).parent / "fixtures" / "ine"
SPEC = SeriesSpec(
    series_id="ine_ipc_es",
    source="ine",
    key="IPC290750",
    unit="pct_yoy",
    freq="M",
    label_es="Serie de prueba",
    min=None,
    max=None,
    max_monthly_jump=None,
    required_for_edition=False,
)


def staging(payload=None, extracted_at="2026-12-26", spec=SPEC):
    payload = payload or (FIXTURES / "ipc_general.json").read_bytes()
    return IneConnector().to_staging(spec, payload, extracted_at)


def test_to_staging_monthly():
    df = staging()
    assert tuple(df.columns) == STAGING_COLUMNS
    last = df[df["date"] == "2026-11"].iloc[0]
    assert tuple(last) == ("ine_ipc_es", "2026-11", 4.0, "pct_yoy", "M", "ine", "2026-12-26")
    assert df["date"].str.fullmatch(r"\d{4}-\d{2}").all()
    assert "2025-01" in set(df["date"])


def test_core_series():
    core = replace(SPEC, series_id="ine_ipc_core_es", key="IPC292510")
    df = staging((FIXTURES / "ipc_core.json").read_bytes(), spec=core)
    assert df.set_index("date").loc["2026-11", "value"] == 2.6


def test_current_month_dropped():
    assert "2026-11" not in set(staging(extracted_at="2026-11-20")["date"])


def test_missing_values_dropped():
    data = json.loads((FIXTURES / "ipc_general.json").read_text(encoding="utf-8"))
    data["Data"][-1]["Valor"] = None
    df = staging(json.dumps(data).encode())
    assert "2026-11" not in set(df["date"])
    assert len(df) == len(data["Data"]) - 1


@responses.activate
def test_fetch_uses_date_range():
    responses.get(BASE_URL + "IPC290750", body=(FIXTURES / "ipc_general.json").read_bytes())
    IneConnector().fetch(SPEC, "1999-01")
    url = responses.calls[0].request.url
    assert "DATOS_SERIE/IPC290750" in url
    assert "date=19990101%3A" in url or "date=19990101:" in url


def test_registered():
    assert isinstance(get_connector("ine"), IneConnector)
