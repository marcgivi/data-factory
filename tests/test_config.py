import json
from copy import deepcopy
from pathlib import Path

import pytest
import yaml

from factory.config import SCHEMA_PATH, load_report_config, validate_all_configs
from factory.models import STAGING_COLUMNS

ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / "reports"
TIPOS = REPORTS / "tipos-inflacion-europa" / "config.yaml"

SERIES = {
    "series_id": "ecb_dfr",
    "source": "ecb",
    "key": "FM/D.U2.EUR.4F.KR.DFR.LEV",
    "unit": "pct",
    "freq": "D",
    "label_es": "Facilidad de depósito",
    "min": -1,
    "max": 10,
    "max_monthly_jump": 1.0,
    "required_for_edition": True,
}
CONFIG = {
    "report_id": "demo",
    "title_es": "Informe de prueba",
    "start": "1999-01",
    "series": [SERIES],
    "reconcile": [],
    "tolerance_pp": 0.05,
}


@pytest.fixture
def write(tmp_path):
    def _write(config, report="demo"):
        path = tmp_path / report / "config.yaml"
        path.parent.mkdir(parents=True)
        text = config if isinstance(config, str) else yaml.safe_dump(config, allow_unicode=True)
        path.write_text(text, encoding="utf-8")
        return path

    return _write


def test_staging_columns():
    assert STAGING_COLUMNS == (
        "series_id",
        "date",
        "value",
        "unit",
        "freq",
        "source",
        "extracted_at",
    )


def test_loads_tipos_config():
    cfg = load_report_config(TIPOS)
    assert cfg.report_id == "tipos-inflacion-europa"
    assert cfg.start == "1999-01"
    assert cfg.tolerance_pp == 0.05
    by_id = {s.series_id: s for s in cfg.series}
    # Eurostat specs hold every country and expand to {series_id}_{geo} in the connector.
    assert {
        "ecb_euribor_12m",
        "ecb_dfr",
        "ecb_hicp_ea_headline",
        "estat_hicp_headline",
    } <= by_id.keys()
    assert by_id["ecb_dfr"].key == "FM/D.U2.EUR.4F.KR.DFR.LEV"
    assert by_id["ecb_dfr"].max_monthly_jump == 1.0
    assert ("ecb_hicp_es_headline", "estat_hicp_headline_es") in cfg.reconcile


def test_rejects_unknown_source(write):
    config = deepcopy(CONFIG)
    config["series"][0]["source"] = "bde"
    with pytest.raises(ValueError, match="unknown source 'bde'"):
        load_report_config(write(config))


def test_rejects_duplicate_series_id(write):
    config = deepcopy(CONFIG)
    config["series"].append(deepcopy(SERIES))
    with pytest.raises(ValueError, match="duplicate series_id 'ecb_dfr'"):
        load_report_config(write(config))


@pytest.mark.parametrize("geo", ["EA19", "EA20", "EA21", "EA22"])
def test_rejects_fixed_euro_area_composition(write, geo):
    config = deepcopy(CONFIG)
    config["series"][0] |= {
        "source": "eurostat",
        "key": f"prc_hicp_minr?coicop18=TOTAL&unit=RCH_A&geo=ES&geo={geo}",
    }
    with pytest.raises(ValueError, match=geo):
        load_report_config(write(config))


def test_schema_rejects_missing_required_field(write):
    config = deepcopy(CONFIG)
    del config["series"]
    with pytest.raises(ValueError, match="series"):
        load_report_config(write(config))


def test_invalid_yaml_is_a_value_error(write):
    with pytest.raises(ValueError, match="invalid YAML"):
        load_report_config(write("series: [unclosed"))


def test_all_repo_configs_valid():
    assert validate_all_configs(REPORTS) == []


def test_validate_all_reports_every_broken_config(write, tmp_path):
    write(CONFIG, "good")
    write({**CONFIG, "start": "January 1999"}, "bad-start")
    write("series: [unclosed", "bad-yaml")
    errors = validate_all_configs(tmp_path)
    assert len(errors) == 2
    assert "bad-start" in errors[0]
    assert "bad-yaml" in errors[1]


def test_schema_documents_every_field():
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    fields = schema["properties"] | schema["$defs"]["series"]["properties"]
    assert [name for name, spec in fields.items() if not spec.get("description")] == []


EURO_21 = "AT BE BG CY DE EE EL ES FI FR HR IE IT LT LU LV MT NL PT SI SK".split()


def test_tipos_config_has_components_and_contributions():
    by_id = {s.series_id: s for s in load_report_config(TIPOS).series}
    # Components by country: the 21 euro countries plus the euro area, nothing else.
    for series_id, coicop in (
        ("estat_hicp_energy", "NRG"),
        ("estat_hicp_food", "FOOD"),
        ("estat_hicp_services", "SERV"),
    ):
        spec = by_id[series_id]
        assert spec.key.startswith(f"prc_hicp_minr?coicop18={coicop}&unit=RCH_A&")
        assert spec.key.split("&geo=")[1:] == EURO_21 + ["EA"]
        assert spec.unit == "pct_yoy"
    # Contributions to euro area inflation: four parts that add up to the total.
    for series_id, coicop in (
        ("estat_contrib_energy", "NRG"),
        ("estat_contrib_food", "FOOD"),
        ("estat_contrib_services", "SERV"),
        ("estat_contrib_goods", "IGD_NNRG"),
    ):
        spec = by_id[series_id]
        assert spec.key == f"prc_hicp_ctr?coicop18={coicop}&unit=PC_PNT&geo=EA"
        assert spec.unit == "pp"


def test_tipos_config_has_ine_series():
    by_id = {s.series_id: s for s in load_report_config(TIPOS).series}
    for series_id, key in (("ine_ipc_es", "IPC290750"), ("ine_ipc_core_es", "IPC292510")):
        spec = by_id[series_id]
        assert (spec.source, spec.key, spec.unit) == ("ine", key, "pct_yoy")
        assert spec.required_for_edition is False
