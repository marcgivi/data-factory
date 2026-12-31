"""Home page and editions pages (spec 2026-12-30, mock-ups approved by Marc on 30 Dec 2026)."""

import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest
import yaml
from conftest import REPORT, ROOT

from factory.config import load_report_config
from factory.pdf import find_browser, page_metrics
from factory.site_pages import write_site_pages

browser = pytest.mark.skipif(
    find_browser() is None and not __import__("os").environ.get("CI"), reason="no browser"
)


def text(path: Path) -> str:
    html = path.read_text(encoding="utf-8")
    html = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html).replace("\u00a0", " ")).strip()


def test_home_text(site_root):
    t = text(site_root / "site" / "index.html")
    for expected in (
        "Fábrica de informes",
        "Análisis mensuales de la economía europea y española con datos de fuentes oficiales",
        "Se descargan directamente de fuentes oficiales (BCE, Eurostat, INE) y se guarda todo el "
        "histórico.",
        "lo redacta una IA (Claude)",
        "mes a mes desde 1999",
        "Última edición: noviembre de 2026",
        "© 2027 Marc Gili Vicioso",
    ):
        assert expected in t
    assert "Habrá más análisis" not in t and "se actualiza cada mes" not in t


def test_home_card_links(site_root):
    html = (site_root / "site" / "index.html").read_text(encoding="utf-8")
    base = f"{REPORT}/ediciones/202611/"
    for href in (
        f"{base}dashboard-202611.html",
        f"{base}informe-202611.pdf",
        f"{base}metodologia-202611.html",
        f"{REPORT}/",
    ):
        assert f'href="{href}"' in html
    assert f'src="{base}imagen-movil-202611.png"' in html
    assert 'href="https://github.com/marcgivi/data-factory"' in html


def test_editions_page(site_root):
    path = site_root / "site" / REPORT / "index.html"
    t = text(path)
    assert t.index("Noviembre de 2026") < t.index("Octubre de 2026")
    assert t.count("Última") == 1 and t.index("Última") < t.index("Octubre de 2026")
    assert "Publicada el 8 de enero de 2027 · datos hasta noviembre de 2026" in t
    assert "Publicada el 8 de diciembre de 2026 · datos hasta octubre de 2026" in t
    html = path.read_text(encoding="utf-8")
    for href in (
        "ediciones/202611/dashboard-202611.html",
        "ediciones/202611/informe-202611.pdf",
        "ediciones/202611/onepager-202611.pdf",
        "ediciones/202611/metodologia-202611.html",
        "../",
    ):
        assert f'href="{href}"' in html
    for label in ("Ver el informe", "PDF", "Resumen", "Metodología"):
        assert label in t


def test_home_skips_report_without_editions(site_root, tmp_path):
    root = tmp_path / "root"
    shutil.copytree(site_root, root)
    other = root / "reports" / "otro-informe"
    other.mkdir()
    cfg = yaml.safe_load((root / "reports" / REPORT / "config.yaml").read_text(encoding="utf-8"))
    cfg["report_id"] = "otro-informe"
    cfg["title_es"] = "Otro informe"
    (other / "config.yaml").write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    write_site_pages(root)
    html = (root / "site" / "index.html").read_text(encoding="utf-8")
    assert "Otro informe" not in html and html.count('class="rep"') == 1


def test_description_rejects_digits(tmp_path):
    path = tmp_path / "config.yaml"
    cfg = yaml.safe_load((ROOT / "reports" / REPORT / "config.yaml").read_text(encoding="utf-8"))
    cfg["description_es"] = "La inflación mes a mes desde 1999."
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    with pytest.raises(ValueError, match="description_es"):
        load_report_config(path)


class _Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        for name, value in attrs:
            if name in ("href", "src") and value:
                self.found.append(value)
            if tag == "option" and name == "value" and value and value.isdigit():
                self.found.append(f"../{value}/dashboard-{value}.html")
            if tag == "meta" and name == "content" and value and "url=" in value:
                self.found.append(value.split("url=", 1)[1])

    def handle_data(self, data):
        # CSS url(...) in <style> blocks (fonts), as the reviewer's checker did
        self.found += re.findall(r"url\(([^)'\"]+)\)", data)


def test_internal_links_resolve(site_root):
    """Every relative href/src on the site points to something that exists (Review Focus 1)."""
    site = site_root / "site"
    broken = []
    for page in site.rglob("*.html"):
        parser = _Links()
        parser.feed(page.read_text(encoding="utf-8"))
        for link in parser.found:
            if link.startswith(("#", "https://", "http://", "mailto:", "data:")):
                continue
            target = (page.parent / link.split("#")[0].split("?")[0]).resolve()
            if target.is_dir():
                target = target / "index.html"
            if not target.exists():
                broken.append(f"{page.relative_to(site)} -> {link}")
    assert broken == []


@browser
def test_pages_fit_phone(site_root):
    home = site_root / "site" / "index.html"
    editions = site_root / "site" / REPORT / "index.html"
    sizes = """[...document.querySelectorAll('.bt')].map(b => [...b.querySelectorAll('a')].map(a =>
        [Math.round(a.getBoundingClientRect().height), Math.round(a.getBoundingClientRect().width),
         a.scrollWidth <= a.clientWidth]))"""
    for width in (360, 390):
        for page in (home, editions):
            metrics = page_metrics(page, width, script=sizes)
            assert metrics["scroll_width"] <= width, (page.name, width)
            for row in metrics["extra"]:
                assert len({h for h, _, _ in row}) == 1, (page.name, width, row)
                assert max(w for _, w, _ in row) - min(w for _, w, _ in row) <= 1, (
                    page.name,
                    width,
                )
                assert all(fits for _, _, fits in row), (page.name, width, row)
    shown = "[...document.querySelectorAll('.row img')].map(i => getComputedStyle(i).display)"
    assert set(page_metrics(editions, 390, script=shown)["extra"]) == {"none"}
    desktop = """(() => { const a = [...document.querySelectorAll('.rep .bt a')];
        const img = document.querySelector('.rep img').getBoundingClientRect();
        return [a.map(x => Math.round(x.getBoundingClientRect().width)),
                Math.round(a[0].getBoundingClientRect().bottom - img.bottom)]; })()"""
    widths, gap = page_metrics(home, 1200, script=desktop)["extra"]
    assert len(set(widths)) == 1 and abs(gap) <= 1


def test_pages_command_is_idempotent(site_root, tmp_path):
    root = tmp_path / "root"
    shutil.copytree(site_root, root)
    before = (root / "site" / "index.html").read_text(encoding="utf-8")
    write_site_pages(root)
    assert (root / "site" / "index.html").read_text(encoding="utf-8") == before


def test_gitignore_covers_temporary_folders():
    """Review M3 (re-graded): a render killed half-way must never be committed with site/."""
    import subprocess

    probe = "site/tipos-inflacion-europa/ediciones/.tmp-render-abc/x.html"
    assert subprocess.run(["git", "check-ignore", "-q", probe], cwd=ROOT).returncode == 0
    assert (
        subprocess.run(["git", "check-ignore", "-q", "site/index.html"], cwd=ROOT).returncode == 1
    )


@browser
def test_old_edition_selector_lists_newer_editions(site_root):
    """Review T2-2: served over http, an old edition's selector also offers newer editions."""
    import functools
    import http.server
    import threading

    from playwright.sync_api import sync_playwright

    handler = functools.partial(
        http.server.SimpleHTTPRequestHandler, directory=str(site_root / "site")
    )
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        url = (
            f"http://127.0.0.1:{server.server_port}/{REPORT}/ediciones/202610/dashboard-202610.html"
        )
        with sync_playwright() as p:
            options = {"args": ["--no-sandbox"]}
            if find_browser():
                options["executable_path"] = find_browser()
            browser_ = p.chromium.launch(**options)
            page = browser_.new_page()
            page.goto(url)
            page.wait_for_function("document.querySelectorAll('#edition option').length === 2")
            values = page.eval_on_selector_all("#edition option", "o => o.map(x => x.value)")
            browser_.close()
        assert values == ["202611", "202610"]
    finally:
        server.shutdown()


def test_every_source_has_a_name():
    """Step 1 of the home names the sources: a new connector needs its reader-facing name."""
    from factory.site_pages import SOURCE_NAMES, site_configs

    used = {spec.source for cfg in site_configs(ROOT) for spec in cfg.series}
    assert used <= set(SOURCE_NAMES), used - set(SOURCE_NAMES)
