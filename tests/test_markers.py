"""Spec §11.1: figures in the commentary come from markers, never typed by hand."""

import re
from datetime import date
from pathlib import Path

import pytest
import yaml

from factory.commentary import check_no_free_digits, fill, load_commentary
from factory.reports import load_marts, load_report_module

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"
REPORT_DIR = ROOT / "reports" / REPORT
APPROVED = yaml.safe_load(
    (ROOT / "tests" / "fixtures" / "commentary_202611_approved.yaml").read_text(encoding="utf-8")
)


@pytest.fixture(scope="module")
def resolve():
    report = load_report_module(REPORT, "report", ROOT)
    analysis = load_report_module(REPORT, "analysis", ROOT)
    marts = load_marts(ROOT / "data" / "curated" / REPORT, "202611")
    facts = analysis.derive_facts(marts, "2026-11")
    commentary = load_commentary(REPORT_DIR, "202611")
    return report.text_values(marts, facts, "2026-11", commentary.figures)


def plain(text):
    return re.sub(r"\s+", " ", text.replace("\u00a0", " ")).strip()


def test_digit_outside_marker_is_rejected():
    check_no_free_digits("La inflación bajó al {{dato:inflacion.EA}}.", "month_blocks.0.text")
    with pytest.raises(ValueError, match="month_blocks.0.text"):
        check_no_free_digits("La inflación bajó al 3,7 %.", "month_blocks.0.text")


def test_loading_rejects_typed_figures(tmp_path):
    folder = tmp_path / "commentary"
    folder.mkdir()
    data = yaml.safe_load((REPORT_DIR / "commentary" / "202611.yaml").read_text(encoding="utf-8"))
    data["country_blocks"][1]["text"] += " Lleva 19 meses."
    (folder / "202611.yaml").write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match=r"country_blocks\.1\.text"):
        load_commentary(tmp_path, "202611")


def test_unknown_key_names_it(resolve):
    with pytest.raises(ValueError, match="inflacion.XX"):
        fill("{{dato:inflacion.XX}}", resolve)
    with pytest.raises(ValueError, match="redondo"):
        fill("{{dato:inflacion.ES|redondo}}", resolve)
    with pytest.raises(ValueError, match="no_declarada"):
        fill("{{fuente:no_declarada}}", resolve)


@pytest.mark.parametrize(
    ("marker", "expected"),
    [
        ("{{dato:inflacion.EA}}", "3,7 %"),
        ("{{dato:inflacion.EA|anterior}}", "4,0 %"),
        ("{{dato:inflacion.EA|hace_un_año}}", "2,1 %"),
        ("{{dato:inflacion.EA|numero}}", "3,7"),
        ("{{dato:inflacion.ES|cambio}}", "0,8 puntos"),
        ("{{dato:meses_subiendo|palabra}}", "cuatro"),
        ("{{dato:alimentos.SK|abs}}", "1,9 %"),
        ("{{dato:contribucion.energia}}", "1,6"),
        ("{{dato:euribor_12m}}", "3,314 %"),
        ("{{dato:tipo_deposito}}", "2,50 %"),
        ("{{dato:mes.hace_un_año}}", "noviembre de 2025"),
        ("{{dato:mes.edicion|mayuscula}}", "Noviembre de 2026"),
        ("{{dato:euribor_maximo_desde}}", "julio de 2024"),
        ("{{dato:cuota_ahora}}", "818 €"),
        ("{{dato:hipoteca.importe}}", "150.000 €"),
        ("{{dato:racha_espana}}", "19"),
        ("{{fuente:tipo_deposito_nuevo}}", "2,75 %"),
    ],
)
def test_markers(resolve, marker, expected):
    assert plain(fill(marker, resolve)) == expected


def test_november_text_word_for_word(resolve):
    """The converted 202611 commentary renders to exactly the text Marc approved."""
    converted = yaml.safe_load(
        (REPORT_DIR / "commentary" / "202611.yaml").read_text(encoding="utf-8")
    )
    for field in ("month_headline", "countries_headline"):
        assert plain(fill(converted[field], resolve)) == plain(APPROVED[field])
    for group in ("month_blocks", "country_blocks"):
        for new, old in zip(converted[group], APPROVED[group], strict=True):
            assert new["title"] == old["title"]
            assert plain(fill(new["text"], resolve)) == plain(old["text"])
    for key, note in APPROVED["kpi_notes"].items():
        assert plain(fill(converted["kpi_notes"][key], resolve)) == plain(note)


def test_figure_sources_are_linked_on_the_page(tmp_path):
    from factory.render import render_report

    paths = render_report(REPORT, "202611", tmp_path / "o", date(2027, 1, 8), root=ROOT)
    html = paths["metodologia"].read_text(encoding="utf-8")
    assert "Cifras de fuentes externas" in html
    assert 'href="https://www.bde.es/f/webbe/GAP/' in html
