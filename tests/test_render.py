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
    shutil.copytree(ROOT / "data" / "staging", root / "data" / "staging")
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


APPROVED_TOGETHER = [
    (
        "Por qué la relación es baja",
        "El BCE sube los tipos para frenar la inflación, pero mira a medio plazo y el efecto tarda "
        "en llegar. Eso ayuda a entender que los dos datos se muevan poco a la vez (0,29). Y no es "
        "automático: entre 2001 y 2004 la inflación superó el 2 % en 33 de los 48 meses y el BCE "
        "bajó el tipo de depósito del 3,75 al 1,00 %.",
    ),
    (
        "2022 fue la excepción",
        "En los otros cuatro ciclos, el BCE decidió la primera subida con la inflación entre el 1,2 "
        "y el 3,2 %. En 2022 esperó hasta el <b>8,6 %</b>, tras un año entero por encima del 2 %. En "
        "2026 decidió el 11 de junio, con la inflación de mayo en el 3,2 %: la cifra más alta de "
        "todos los ciclos después de 2022.",
    ),
    (
        "El Euribor va con el BCE",
        "Es la relación más clara (0,93): cuando el BCE mueve los tipos, o se espera que lo haga, el "
        "Euribor suele moverse en la misma dirección. Por eso las decisiones del BCE importan a "
        "quien tiene una hipoteca variable. Que dos datos vayan juntos no demuestra que uno cause el "
        "otro.",
    ),
]


def test_fixed_texts_november(built):
    html = built[1].replace("\u00a0", " ")
    for title, text in APPROVED_TOGETHER:
        assert f"<h4>{title}</h4><p>{text}</p>" in html, title


def test_premise_broken_exits_3(tmp_path, monkeypatch, capsys):
    """Review Focus 3: a reference table that no longer matches the data stops the render."""
    root = copy_curated(tmp_path)
    ref = root / "reports" / REPORT / "reference" / "ecb_hike_cycles.csv"
    lines = ref.read_text(encoding="utf-8").splitlines()
    ref.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
    monkeypatch.chdir(root)
    assert (
        main(["render", "--report", REPORT, "--edition", "202611", "--out", str(tmp_path / "o")])
        == 3
    )
    assert "2026-06" in capsys.readouterr().err


def test_methodology_page(built):
    paths, _ = built
    html = paths["metodologia"].read_text(encoding="utf-8")
    text = visible_text(html)
    for heading in (
        "Definiciones",
        "Cálculos",
        "Objetivo de inflación del BCE",
        "Fuentes",
        "Cifras derivadas de esta edición",
        "Controles de calidad",
    ):
        assert f"<h2>{heading}</h2>" in html, heading
    for threshold in ("0,40", "0,70", "0,90"):
        assert threshold in text
    assert "IPC290750" in text and "IPC292510" in text
    assert "pr991104" in html and "ecb.mp260611" in html  # the five ECB press releases
    assert "Meses seguidos con España por encima de la zona euro: 19" in text
    assert "Países en los que bajó más que en España: Grecia, Luxemburgo" in text
    assert "No es un informe oficial" in text and "© 2027 Marc Gili Vicioso" in text


def test_methodology_quality_summary(built):
    quality = (ROOT / "data" / "runs" / "quality-tipos-inflacion-europa.md").read_text("utf-8")
    counts = re.search(r"🟢 \d+ · 🟡 \d+ · 🔴 \d+", quality).group()
    text = visible_text(built[0]["metodologia"].read_text(encoding="utf-8"))
    assert counts in text


def test_source_name_is_escaped(tmp_path):
    """Final review: a source name cannot inject HTML."""
    root = copy_curated(tmp_path)
    path = root / "reports" / REPORT / "commentary" / "202611.yaml"
    text = path.read_text(encoding="utf-8").replace(
        '- name: "BCE,', '- name: "<img src=x onerror=alert(1)> BCE,'
    )
    path.write_text(text, encoding="utf-8")
    paths = render_report(REPORT, "202611", tmp_path / "out", PUBLISHED, root=root)
    html = paths["dashboard"].read_text(encoding="utf-8")
    assert "<img src=x" not in html and "&lt;img src=x" in html


def test_required_series_must_reach_the_edition(tmp_path):
    """Final review: a euro country missing in the edition month stops the render."""
    root = copy_curated(tmp_path)
    staging = root / "data" / "staging" / REPORT / "observations.csv"
    df = pd.read_csv(staging, dtype={"date": str})
    df = df[~((df.series_id == "estat_hicp_headline_mt") & (df.date == "2026-11"))]
    df.to_csv(staging, index=False)
    with pytest.raises(ValueError, match="estat_hicp_headline_mt"):
        render_report(REPORT, "202611", tmp_path / "out", PUBLISHED, root=root)


def test_old_edition_renders(tmp_path):
    """Final review: the cycle table is cut at the edition month (2026 cycle not yet known)."""
    paths = render_report(REPORT, "202310", tmp_path / "out", PUBLISHED, root=ROOT)
    html = paths["dashboard"].read_text(encoding="utf-8")
    assert "Datos hasta octubre de 2023" in visible_text(html)


# ---- spec §11.4 / §11.5 (27 Dec 2026) -----------------------------------------------------


def test_month_note_sources_are_links(built):
    _, html = built
    note = html[html.index("Fuentes: <a") :][:400]
    assert '<a href="https://www.bde.es/' in note


def test_download_pdf_link(built):
    _, html = built
    assert re.search(r'<a [^>]*href="informe.pdf"[^>]*>Descargar en PDF</a>', html)


def test_avisos_written(built):
    paths, _ = built
    assert json.loads(paths["avisos"].read_text(encoding="utf-8")) == []


def test_spain_not_falling_reads_naturally(tmp_path):
    paths = render_report(REPORT, "202606", tmp_path / "o", PUBLISHED, root=ROOT)
    text = visible_text(paths["metodologia"].read_text(encoding="utf-8"))
    assert "Países en los que bajó más que en España: en España no bajó este mes" in text
    assert "no aplica" not in text


def test_negative_correlation_warns():
    from factory.reports import load_report_module

    report = load_report_module(REPORT, "report", ROOT)
    warnings = report.correlation_warnings({"inf_dfr": -0.12, "inf_eur": 0.3, "eur_dfr": 0.93})
    assert len(warnings) == 1 and "inflación y tipo de depósito" in warnings[0]
    assert report.correlation_warnings({"inf_dfr": 0.29, "inf_eur": 0.31, "eur_dfr": 0.93}) == []


# ---- edition layout (spec 2026-12-30) -------------------------------------------------------

EDITION_FILES = {
    "dashboard-202611.html",
    "metodologia-202611.html",
    "informe-202611.pdf",
    "onepager-202611.pdf",
    "imagen-movil-202611.png",
    "imagen-enlace-202611.png",
    "facts-202611.json",
    "avisos-202611.json",
}


@pytest.fixture(scope="module")
def edition_built(tmp_path_factory):
    out = tmp_path_factory.mktemp("ed") / "ediciones" / "202611"
    paths = render_report(REPORT, "202611", out, PUBLISHED, root=ROOT, suffix=True)
    return out, paths


def test_edition_names(edition_built):
    out, paths = edition_built
    assert {p.name for p in out.iterdir() if p.is_file()} == EDITION_FILES
    assert paths["dashboard"].name == "dashboard-202611.html"
    html = paths["dashboard"].read_text(encoding="utf-8")
    assert 'href="metodologia-202611.html"' in html
    assert 'href="informe-202611.pdf"' in html
    assert 'href="../../"' in html
    assert not list(out.parent.glob(".tmp-render-*"))


def test_assets_href(tmp_path):
    import shutil as sh

    site = tmp_path / "site"
    shared = site / "assets" / "test"
    sh.copytree(ROOT / "reports" / "_shared" / "assets", shared)
    import plotly.offline

    (shared / "plotly.min.js").write_text(plotly.offline.get_plotlyjs(), encoding="utf-8")
    out = site / "r" / "ediciones" / "202611"
    paths = render_report(
        REPORT,
        "202611",
        out,
        PUBLISHED,
        root=ROOT,
        suffix=True,
        assets_href="../../../assets/test",
    )
    assert not (out / "assets").exists()
    html = paths["dashboard"].read_text(encoding="utf-8")
    assert 'src="../../../assets/test/plotly.min.js"' in html
    assert "url(../../../assets/test/barlow" in html
    assert 'src="assets/' not in html and "url(assets/" not in html
    header = paths["imagen_movil"].read_bytes()[:24]
    import struct

    assert struct.unpack(">II", header[16:24]) == (1080, 1350)
