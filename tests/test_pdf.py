import json
import os
import re
from datetime import date
from pathlib import Path

import pytest
import yaml
from pypdf import PdfReader

from factory.pdf import A4_PRINTABLE_WIDTH, find_browser, page_metrics
from factory.render import render_report

ROOT = Path(__file__).resolve().parents[1]
REPORT = "tipos-inflacion-europa"

browser = pytest.mark.skipif(
    find_browser() is None and not os.environ.get("CI"),
    reason="no Chromium or Chrome here (CI always has one)",
)


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    out = tmp_path_factory.mktemp("pdf")
    return render_report(
        REPORT, "202611", out, date(2027, 1, 8), root=ROOT, site_url="https://example.org/fabrica"
    )


def text_of(path):
    text = " ".join(page.extract_text() for page in PdfReader(path).pages)
    return re.sub(r"\s+", " ", text.replace("\u00a0", " "))


@browser
def test_pdfs_exist_and_have_text(built):
    for name in ("informe", "onepager"):
        path = built[name]
        assert path.suffix == ".pdf" and path.stat().st_size > 10_000
        text = text_of(path)
        assert "Datos hasta noviembre de 2026" in text
        assert "© 2027 Marc Gili Vicioso" in text
        assert "No es un informe oficial" in text


@browser
def test_onepager_is_one_page(built):
    assert len(PdfReader(built["onepager"]).pages) == 1


@browser
def test_informe_has_every_section_and_methodology(built):
    text = text_of(built["informe"])
    for piece in (
        "Los tipos de interés y la inflación",
        "¿Van de la mano?",
        "Inflación por país",
        "Comparar la zona euro con España",
        "Metodología",
        "Cifras derivadas de esta edición",
    ):
        assert piece in text, piece
    assert "Fecha del informe" not in text  # no controls on paper


@browser
def test_informe_draws_every_chart(built):
    metrics = page_metrics(built["dashboard"].parent / "informe.html", 718)
    assert metrics["charts_drawn"] == metrics["charts"] >= 4


@browser
def test_phone_no_horizontal_scroll(built):
    """Review Focus 5: nothing scrolls sideways on a 390 px phone."""
    metrics = page_metrics(built["dashboard"], 390)
    assert metrics["scroll_width"] <= 390
    assert metrics["charts_drawn"] == metrics["charts"]


def link_uris(path):
    return [
        a.get_object()["/A"]["/URI"]
        for page in PdfReader(path).pages
        for a in (page.get("/Annots") or [])
        if "/A" in a.get_object() and "/URI" in a.get_object()["/A"]
    ]


@browser
def test_pdf_links_are_public(built):
    """Final review: links in the PDFs point to the public site, not to the build machine."""
    for name in ("informe", "onepager"):
        uris = link_uris(built[name])
        assert uris and all(u.startswith("https://") for u in uris), uris
        base = "https://example.org/fabrica/tipos-inflacion-europa"
        assert f"{base}/ediciones/202611/metodologia-202611.html" in uris
        assert f"{base}/" in uris


@browser
def test_pdf_without_site_url_has_no_local_links(tmp_path):
    import shutil

    root = tmp_path / "root"
    for d in ("reports", "schemas"):
        shutil.copytree(ROOT / d, root / d)
    for d in ("curated", "staging"):
        shutil.copytree(ROOT / "data" / d, root / "data" / d)
    paths = render_report(REPORT, "202611", tmp_path / "o", date(2027, 1, 8), root=root)
    for name in ("informe", "onepager"):
        assert not [u for u in link_uris(paths[name]) if u.startswith("file:")]


@browser
def test_cycles_table_in_pdf(built):
    assert "Primera subida de cada ciclo" in text_of(built["informe"])


@browser
def test_negative_bars_are_drawn(tmp_path):
    """Final review: in October 2023 two euro countries had negative inflation."""
    paths = render_report(REPORT, "202310", tmp_path / "o", date(2027, 1, 8), root=ROOT)
    metrics = page_metrics(paths["dashboard"], 1200, script=RANKING_RANGE)
    assert metrics["extra"] < 0


@browser
def test_narrow_android_and_methodology_fit(built):
    assert page_metrics(built["dashboard"], 360)["scroll_width"] <= 360
    assert page_metrics(built["metodologia"], 390)["scroll_width"] <= 390


@browser
def test_js_rounds_half_up(built):
    metrics = page_metrics(built["dashboard"], 1200, script="window.reportFmt(4.3645, 3)")
    assert metrics["extra"] == "4,365"


def test_render_without_browser_leaves_nothing(tmp_path, monkeypatch):
    monkeypatch.setenv("FACTORY_CHROME", str(tmp_path / "no-chrome"))
    out = tmp_path / "out"
    with pytest.raises(RuntimeError, match="Chrom"):
        render_report(REPORT, "202611", out, date(2027, 1, 8), root=ROOT)
    assert not out.exists()


def root_with_long_commentary(tmp_path, repeat=60):
    import shutil

    root = tmp_path / "root"
    for d in ("reports", "schemas"):
        shutil.copytree(ROOT / d, root / d)
    for d in ("curated", "staging", "runs"):
        shutil.copytree(ROOT / "data" / d, root / "data" / d)
    path = root / "reports" / REPORT / "commentary" / "202611.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["month_blocks"][0]["text"] += " La inflación sigue su curso en la zona euro." * repeat
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    return root


@browser
def test_onepager_too_long_is_shortened(tmp_path):
    """Spec §11.3: a long commentary never blocks the edition; the one-pager shortens itself."""
    root = root_with_long_commentary(tmp_path)
    paths = render_report(REPORT, "202611", tmp_path / "o", date(2027, 1, 8), root=root)
    assert len(PdfReader(paths["onepager"]).pages) == 1
    assert "Comentario completo en el informe web" in text_of(paths["onepager"])
    warnings = json.loads(paths["avisos"].read_text(encoding="utf-8"))
    assert any("one-pager" in w for w in warnings)


def test_onepager_falls_back_to_short_text():
    from factory.render import fit_onepager

    pages = {"full": 2, "two": 2, "short": 1}
    mode, warning = fit_onepager(lambda m: m, lambda m: pages[m])
    assert mode == "short" and "one-pager" in warning
    assert fit_onepager(lambda m: m, lambda m: 1) == ("full", None)
    mode, warning = fit_onepager(lambda m: m, lambda m: 3)  # never blocks
    assert mode == "short" and warning


RANKING_RANGE = (
    "document.querySelector('#chart-ranking .js-plotly-plot')._fullLayout.xaxis.range[0]"
)


@browser
def test_site_url_from_site_yaml(tmp_path):
    """Spec §11.4: without --site-url the address comes from site.yaml."""
    paths = render_report(REPORT, "202611", tmp_path / "o", date(2027, 1, 8), root=ROOT)
    uris = link_uris(paths["informe"])
    base = "https://marcgivi.github.io/data-factory/tipos-inflacion-europa"
    assert f"{base}/ediciones/202611/metodologia-202611.html" in uris


@browser
def test_pdf_first_page_has_edition(built):
    first = re.sub(r"\s+", " ", PdfReader(built["informe"]).pages[0].extract_text())
    assert "Noviembre 2026" in first


@browser
def test_onepager_has_edition_next_to_title(built):
    first_line = text_of(built["onepager"])[:120]
    assert "Tipos de interés e inflación en la zona euro Noviembre 2026" in first_line


@browser
def test_phone_image_size(built):
    import struct

    header = built["imagen_movil"].read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", header[16:24]) == (1080, 1350)


@browser
def test_phone_image_fits(built):
    """Spec §11.6: nothing overlaps the footer, the chart is drawn, the texts are there."""
    html = built["imagen_movil"].with_suffix(".html")
    script = """[document.querySelector('#c').getBoundingClientRect().bottom,
        document.querySelector('.f').getBoundingClientRect().top,
        document.querySelector('.t').getBoundingClientRect().bottom,
        !!document.querySelector('#c svg.main-svg'),
        document.body.innerText]"""
    chart_bottom, footer_top, text_bottom, drawn, text = page_metrics(html, 1080, script=script)[
        "extra"
    ]
    assert drawn and chart_bottom <= footer_top and text_bottom <= footer_top
    text = text.replace("\u00a0", " ")
    assert "Nov. 2026" in text and "3,314 %" in text
    assert "respecto a noviembre de 2025" in text
    assert "example.org/fabrica" in text and "© 2027" in text
    assert "▲ 0,075 puntos vs Oct. 26" in text and "sin cambios vs Oct. 26" in text
    legend = page_metrics(html, 1080, script="document.querySelector('.lg').innerText")["extra"]
    for name in ("Inflación zona euro", "Euribor 12 meses", "Tipo de depósito del BCE"):
        assert name in legend
    assert "Objetivo del BCE: 2 %" in legend.replace("\u00a0", " ")
    assert "- - -" not in text


@browser
def test_phone_image_legend_above_footer(built):
    html = built["imagen_movil"].with_suffix(".html")
    script = "[document.querySelector('.lg').getBoundingClientRect().bottom, document.querySelector('.f').getBoundingClientRect().top]"
    legend_bottom, footer_top = page_metrics(html, 1080, script=script)["extra"]
    assert legend_bottom + 8 <= footer_top


@browser
def test_edition_label_at_the_right_edge(built):
    """Marc, 27 Dec: on paper the edition goes at the right edge of the page, not after the title."""
    script = """(() => { const pe = document.querySelector('.pe').getBoundingClientRect();
        const top = document.querySelector('.top').getBoundingClientRect();
        return [Math.round(top.right - pe.right), pe.top < top.top + 60]; })()"""
    for name in ("onepager", "informe"):
        gap, on_title_line = page_metrics(
            built[name].with_suffix(".html"), A4_PRINTABLE_WIDTH, script=script
        )["extra"]
        assert gap <= 2 and on_title_line, (name, gap)


@browser
def test_onepager_web_link_is_the_edition(tmp_path):
    """Review M1 (re-graded): an old one-pager points to its own edition, not to the list."""
    import shutil

    root = tmp_path / "root"
    for d in ("reports", "schemas"):
        shutil.copytree(ROOT / d, root / d)
    for d in ("curated", "staging", "runs"):
        shutil.copytree(ROOT / "data" / d, root / "data" / d)
    path = root / "reports" / REPORT / "commentary" / "202611.yaml"
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    data["month_blocks"][0]["text"] += " La inflación sigue su curso en la zona euro." * 60
    path.write_text(yaml.safe_dump(data, allow_unicode=True), encoding="utf-8")
    paths = render_report(
        REPORT,
        "202611",
        tmp_path / "o",
        date(2027, 1, 8),
        root=root,
        site_url="https://example.org/fabrica",
    )
    base = "https://example.org/fabrica/tipos-inflacion-europa"
    assert f"{base}/ediciones/202611/dashboard-202611.html" in link_uris(paths["onepager"])
