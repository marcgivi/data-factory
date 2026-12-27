from pathlib import Path

import pytest
import yaml

from factory.commentary import load_commentary, to_html

ROOT = Path(__file__).resolve().parents[1]
REPORT = ROOT / "reports" / "tipos-inflacion-europa"


def test_loads_november():
    c = load_commentary(REPORT, "202611")
    assert len(c.month_blocks) == 3 and len(c.country_blocks) == 3
    assert c.month_blocks[0].title == "Los precios"
    assert (
        c.kpi_notes["dfr"]
        == "{{fuente:tipo_deposito_nuevo}} desde el {{fuente:dia_efecto}} de diciembre"
    )
    assert {f.key: f.text for f in c.figures}["tipo_deposito_nuevo"] == "2,75 %"
    assert len(c.sources) == 1 and "17 de diciembre de 2026" in c.sources[0].name
    assert c.sources[0].url.startswith("https://")


def test_missing_file_returns_none():
    assert load_commentary(REPORT, "199901") is None


def test_invalid_names_field(tmp_path):
    data = yaml.safe_load((REPORT / "commentary" / "202611.yaml").read_text(encoding="utf-8"))
    data["month_blocks"] = data["month_blocks"][:2]
    (tmp_path / "commentary").mkdir()
    (tmp_path / "commentary" / "202611.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="month_blocks"):
        load_commentary(tmp_path, "202611")


def test_unknown_kpi_note_rejected(tmp_path):
    data = yaml.safe_load((REPORT / "commentary" / "202611.yaml").read_text(encoding="utf-8"))
    data["kpi_notes"] = {"ibex": "x"}
    (tmp_path / "commentary").mkdir()
    (tmp_path / "commentary" / "202611.yaml").write_text(yaml.safe_dump(data), encoding="utf-8")
    with pytest.raises(ValueError, match="kpi_notes"):
        load_commentary(tmp_path, "202611")


def test_to_html_bold_and_escape():
    assert to_html("**a** <b>") == "<b>a</b> &lt;b&gt;"
    assert to_html("del 3,7 %") == "del 3,7\u00a0%"
