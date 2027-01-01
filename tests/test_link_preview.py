"""Link image and Open Graph tags (spec 2026-12-31-github-actions-design.md, Task 3)."""

import re
import struct

from conftest import REPORT, copy_root

from factory.editions import prepare_edition
from factory.render import og_tags

SITE = "https://marcgivi.github.io/data-factory"
EDITION = f"{SITE}/{REPORT}/ediciones/202611"


def meta(html: str) -> dict[str, str]:
    return dict(re.findall(r'<meta (?:property|name)="([^"]+)" content="([^"]*)">', html))


def test_link_image_size(site_root):
    png = site_root / "site" / REPORT / "ediciones" / "202611" / "imagen-enlace-202611.png"
    header = png.read_bytes()[:24]
    assert header[:8] == b"\x89PNG\r\n\x1a\n"
    assert struct.unpack(">II", header[16:24]) == (1200, 627)


def test_og_tags_escape_and_empty():
    tags = og_tags('A & "B"', "<b>x</b>", f"{SITE}/i.png", f"{SITE}/")
    assert "A &amp; &quot;B&quot;" in tags and "&lt;b&gt;" in tags
    assert meta(tags)["og:image:width"] == "1200" and meta(tags)["og:image:height"] == "627"
    assert meta(tags)["twitter:card"] == "summary_large_image"
    assert og_tags("t", "d", "", "") == ""


def test_og_tags_on_edition(site_root):
    html = site_root / "site" / REPORT / "ediciones" / "202611" / "dashboard-202611.html"
    tags = meta(html.read_text(encoding="utf-8"))
    assert tags["og:title"] == "Tipos de interés e inflación en la zona euro · Noviembre de 2026"
    assert tags["og:image"] == f"{EDITION}/imagen-enlace-202611.png"
    assert tags["og:url"] == f"{EDITION}/dashboard-202611.html"
    assert tags["og:type"] == "article"
    assert tags["og:description"].startswith("La inflación de la zona euro bajó al 3,7")
    assert "<" not in tags["og:description"]
    assert tags["og:image:alt"]


def test_og_tags_without_commentary_use_report_description(site_root):
    html = site_root / "site" / REPORT / "ediciones" / "202610" / "dashboard-202610.html"
    tags = meta(html.read_text(encoding="utf-8"))
    assert tags["og:description"].startswith("El Euribor, los tipos del BCE")


def test_og_tags_on_latest_and_pages(site_root):
    site = site_root / "site"
    latest = meta((site / REPORT / "ultima" / "index.html").read_text(encoding="utf-8"))
    assert latest["og:url"] == f"{SITE}/{REPORT}/ultima/"
    assert latest["og:image"] == f"{EDITION}/imagen-enlace-202611.png"
    assert latest["og:title"].endswith("Noviembre de 2026")
    editions = meta((site / REPORT / "index.html").read_text(encoding="utf-8"))
    assert editions["og:url"] == f"{SITE}/{REPORT}/"
    assert editions["og:image"] == f"{EDITION}/imagen-enlace-202611.png"
    assert editions["og:title"] == "Tipos de interés e inflación en la zona euro · ediciones"
    home = meta((site / "index.html").read_text(encoding="utf-8"))
    assert home["og:url"] == f"{SITE}/"
    assert home["og:image"] == f"{EDITION}/imagen-enlace-202611.png"
    assert home["og:title"] == "Fábrica de informes · Marc Gili Vicioso"
    assert home["og:description"] == (
        "Análisis mensuales de la economía europea y española con datos de fuentes oficiales"
    )


def test_no_og_tags_without_site(tmp_path):
    from datetime import date

    root = copy_root(tmp_path / "root")
    (root / "site.yaml").unlink()
    prepare_edition(REPORT, "202611", date(2027, 1, 8), root)
    site = root / "site"
    for page in (
        site / REPORT / "ediciones" / "202611" / "dashboard-202611.html",
        site / REPORT / "ultima" / "index.html",
        site / REPORT / "index.html",
        site / "index.html",
    ):
        assert "og:" not in page.read_text(encoding="utf-8"), page
