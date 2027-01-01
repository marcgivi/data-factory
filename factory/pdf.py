"""Print pages to PDF, and measure them, with a headless Chromium (Playwright)."""

import os
import shutil
from pathlib import Path

A4_PRINTABLE_WIDTH = 718  # px at 96 dpi: 210 mm minus two 10 mm margins
SYSTEM_BROWSERS = (
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/usr/bin/google-chrome",
    "/usr/bin/chromium",
    "/usr/bin/chromium-browser",
)


def find_browser() -> str | None:
    """FACTORY_CHROME, else Playwright's Chromium (""), else a Chrome installed on the system."""
    if os.environ.get("FACTORY_CHROME"):
        return os.environ["FACTORY_CHROME"]
    try:
        from playwright.sync_api import sync_playwright

        with sync_playwright() as p:
            if Path(p.chromium.executable_path).exists():
                return ""
    except Exception:  # noqa: BLE001 - no Playwright browser installed
        pass
    found = next((path for path in SYSTEM_BROWSERS if Path(path).exists()), None)
    return found or shutil.which("google-chrome") or shutil.which("chromium")


def _open(p, width: int):
    executable = find_browser()
    if executable is None:
        raise RuntimeError(
            "No Chromium found: run 'uv run playwright install chromium' or set FACTORY_CHROME"
        )
    if executable and not Path(executable).exists():
        raise RuntimeError(f"No Chromium found at {executable} (FACTORY_CHROME)")
    options = {"args": ["--no-sandbox"]}
    if executable:
        options["executable_path"] = executable
    browser = p.chromium.launch(**options)
    return browser, browser.new_page(viewport={"width": width, "height": 1000})


def _load(page, html_path: Path) -> None:
    page.goto(html_path.resolve().as_uri())
    page.wait_for_load_state("load")
    if page.evaluate("document.getElementById('page-data') !== null"):
        page.wait_for_function("window.reportReady === true")
    page.evaluate("document.fonts.ready")
    page.wait_for_timeout(300)


def pdf_pages(pdf_path: Path) -> int:
    from pypdf import PdfReader

    return len(PdfReader(pdf_path).pages)


def html_to_pdf(html_path: Path, pdf_path: Path, *, page_format: str = "A4") -> Path:
    """Print a page as it is laid out at the printable width of the paper."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, page = _open(p, A4_PRINTABLE_WIDTH)
        try:
            _load(page, html_path)
            page.pdf(
                path=str(pdf_path),
                format=page_format,
                print_background=True,
                margin={"top": "10mm", "bottom": "10mm", "left": "10mm", "right": "10mm"},
            )
        finally:
            browser.close()
    return pdf_path


def html_to_png(html_path: Path, png_path: Path, width: int, height: int) -> Path:
    """Screenshot a page laid out at exactly width x height CSS pixels (the phone image)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, page = _open(p, width)
        try:
            page.set_viewport_size({"width": width, "height": height})
            _load(page, html_path)
            page.screenshot(path=str(png_path))
        finally:
            browser.close()
    return png_path


def screenshot_full_page(html_path: Path, png_path: Path, width: int) -> Path:
    """The whole page, as seen on a screen width CSS pixels wide (after the charts are drawn)."""
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, page = _open(p, width)
        try:
            _load(page, html_path)
            page.screenshot(path=str(png_path), full_page=True)
        finally:
            browser.close()
    return png_path


def pdf_to_pngs(pdf_path: Path, stem: str, out_dir: Path, scale: float = 2.0) -> list[Path]:
    """One PNG per page of a PDF: <stem>-1.png, <stem>-2.png…"""
    import pypdfium2 as pdfium

    paths = []
    pdf = pdfium.PdfDocument(str(pdf_path))
    try:
        for number, page in enumerate(pdf, start=1):
            path = Path(out_dir) / f"{stem}-{number}.png"
            page.render(scale=scale).to_pil().save(path)
            paths.append(path)
    finally:
        pdf.close()
    return paths


def page_metrics(html_path: Path, width: int, script: str | None = None) -> dict:
    """Width of the page at a given viewport, and how many charts were drawn.

    ``script``: an optional JavaScript expression, evaluated after loading, returned as ``extra``.
    """
    from playwright.sync_api import sync_playwright

    with sync_playwright() as p:
        browser, page = _open(p, width)
        try:
            _load(page, html_path)
            metrics = page.evaluate(
                """() => ({
                    scroll_width: document.documentElement.scrollWidth,
                    viewport_width: window.innerWidth,
                    charts: document.querySelectorAll('.chart').length,
                    charts_drawn: [...document.querySelectorAll('.chart')]
                        .filter(c => c.querySelector('svg.main-svg')).length,
                })"""
            )
            if script:
                metrics["extra"] = page.evaluate(script)
            return metrics
        finally:
            browser.close()
