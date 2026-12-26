import json
import re
import shutil
from datetime import date
from pathlib import Path

import pandas as pd
import pytest

from factory.cli import main
from factory.render import render_report
from factory.reports import load_marts

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"
CURATED = ROOT / "data" / "curated" / REPORT
PUBLISHED = date(2027, 1, 8)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("site")
    paths = render_report(REPORT, "202611", out, PUBLISHED, root=ROOT)
    return paths, paths["dashboard"].read_text(encoding="utf-8")


def page_data(html):
    raw = re.search(r'<script type="application/json" id="page-data">(.*?)</script>', html, re.S)
    return json.loads(raw.group(1))


def visible_text(html):
    html = re.sub(r"<script.*?</script>|<style.*?</style>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html)).replace("\u00a0", " ")


def test_outputs_written(built):
    paths, _ = built
    assert paths["dashboard"].name == "dashboard.html" and paths["dashboard"].exists()
    assert json.loads(paths["facts"].read_text(encoding="utf-8"))["es_above_ea_streak"] == 19
    assert (paths["dashboard"].parent / "assets" / "plotly.min.js").exists()


def test_dashboard_sections_in_order(built):
    text = visible_text(built[1])
    titles = [
        "Tipos de interés e inflación en la zona euro",
        "Los tipos de interés y la inflación",
        "Noviembre de 2026: la inflación afloja, el Euribor no",
        "¿Van de la mano?",
        "¿Con qué inflación empezó el BCE a subir los tipos?",
        "El Euribor y el BCE van de la mano; la inflación, a su ritmo",
        "Inflación por país",
        "Comparar la zona euro con",
        "Noviembre de 2026: la energía sube en casi toda la zona euro, pero no igual",
        "Fuentes: BCE: tipos oficiales",
        "Aviso.",
    ]
    positions = [text.find(t) for t in titles]
    assert -1 not in positions, [t for t, p in zip(titles, positions, strict=True) if p < 0]
    assert positions == sorted(positions)


def test_embedded_data_matches_marts(built):
    data = page_data(built[1])
    marts = load_marts(CURATED, "202611")
    tipos = marts["mart_tipos"].set_index("date")
    ea_es = marts["mart_inflacion_ea_es"]
    paises = marts["mart_inflacion_paises"]
    expected = {
        "Inflación zona euro": ea_es[ea_es.geo == "EA"].set_index("date")["headline"],
        "Euribor 12 meses": tipos["euribor_12m"],
        "Tipo de depósito del BCE": tipos["dfr"],
    }
    checked = 0
    chart = next(b for b in data["blocks"] if b["id"] == "rates")
    for series in chart["series"]:
        if series["name"] in expected:
            want = expected[series["name"]]
            for d, v in zip(series["dates"], series["values"], strict=True):
                assert v == pytest.approx(want[d]), (series["name"], d)
                checked += 1
    compare = next(b for b in data["blocks"] if b["id"] == "compare")
    for geo, series in compare["headline"].items():
        source = ea_es[ea_es.geo == geo] if geo in ("EA", "ES") else paises[paises.geo == geo]
        want = source.set_index("date")["headline"]
        for d, v in zip(series["dates"], series["values"], strict=True):
            assert v == pytest.approx(want[d]), (geo, d)
            checked += 1
    assert set(compare["headline"]) == set(compare["countries"]) and len(compare["countries"]) == 22
    assert checked > 3 * 335


def test_kpis(built):
    text = visible_text(built[1])
    for piece in (
        "3,314 %",
        "▲ 0,075 puntos frente a octubre",
        "2,50 %",
        "sin cambios frente a octubre",
        "3,7 %",
        "▼ 0,3 puntos frente a octubre",
        "4,1 %",
        "▼ 0,8 puntos frente a octubre",
        "2,75 % desde el 23 de diciembre",
    ):
        assert piece in text, piece


def test_mandatory_minimums(built):
    html = built[1]
    text = visible_text(html)
    assert "No es un informe oficial" in text
    assert "Datos hasta noviembre de 2026" in text
    assert "© 2027 Marc Gili Vicioso" in text
    assert 'href="metodologia.html"' in html
    assert "Ediciones anteriores" in text
    assert "Fuentes:" in text and "proyecciones del Eurosistema" in text


def test_ranking_block(built):
    ranking = next(b for b in page_data(built[1])["blocks"] if b["id"] == "ranking")
    assert ranking["labels"][:2] == ["1. Bulgaria", "2. Lituania"]
    assert "Zona euro" in ranking["labels"] and ranking["labels"][-1] == "21. Eslovaquia"


def copy_curated(tmp_path, drop_ine=False):
    root = tmp_path / "root"
    shutil.copytree(ROOT / "reports", root / "reports")
    shutil.copytree(ROOT / "schemas", root / "schemas")
    curated = root / "data" / "curated" / REPORT
    shutil.copytree(CURATED, curated)
    shutil.copytree(ROOT / "data" / "runs", root / "data" / "runs")
    if drop_ine:
        ine = pd.read_csv(curated / "mart_ine.csv", dtype={"date": str})
        ine[ine.date < "2026-11"].to_csv(curated / "mart_ine.csv", index=False)
    return root


def test_ine_missing(tmp_path):
    """Review Focus 1: INE late or down -> fixed sentence only, no INE figures."""
    root = copy_curated(tmp_path, drop_ine=True)
    paths = render_report(REPORT, "202611", tmp_path / "out", PUBLISHED, root=root)
    text = visible_text(paths["dashboard"].read_text(encoding="utf-8"))
    assert "Para comparar países se usa el índice armonizado (IPCA)" in text
    assert "El IPC del INE" not in text


def test_ine_present(built):
    text = visible_text(built[1])
    assert "El IPC del INE, con otra metodología, fue en España del 4,0 % en noviembre" in text


def test_commentary_missing(tmp_path):
    """Review Focus 4: no commentary yet -> the page still renders and says so."""
    root = copy_curated(tmp_path)
    (root / "reports" / REPORT / "commentary" / "202611.yaml").unlink()
    paths = render_report(REPORT, "202611", tmp_path / "out", PUBLISHED, root=root)
    text = visible_text(paths["dashboard"].read_text(encoding="utf-8"))
    assert "Comentario pendiente" in text
    assert "2,75 % desde el 23 de diciembre" not in text


def test_cli_render(tmp_path, monkeypatch):
    monkeypatch.chdir(ROOT)
    out = tmp_path / "cli"
    args = ["render", "--report", REPORT, "--edition", "202611", "--published", "2027-01-08"]
    assert main([*args, "--out", str(out)]) == 0
    assert (out / "dashboard.html").exists()
