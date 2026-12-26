# 0002. HTML templates and headless Chromium for the report outputs, instead of Quarto

- **Status:** accepted
- **Date:** 2026-12-26

## Context

The approved v1 plan rendered every output (interactive dashboard, PDF report and one-pager) with
Quarto. Before building them, the first report was designed as a mock-up and reviewed through three
independent audits. The approved design is a hand-made HTML page: custom layout, Spanish number
formats, interactive controls (period presets, date sliders, extra series, country selector) and a
dedicated phone layout. The PDF must show exactly the same charts and figures as the web page.

## Decision

1. **One template system for every output.** Jinja2 templates under
   `reports/_shared/templates/standard/` render a `Page` object built by each report's own module
   (`reports/<id>/report.py`). The template knows nothing about any particular report.
2. **Charts are drawn in the browser** with plotly.js from data embedded as JSON in the page. The
   same data feeds the web page, the PDF and the one-pager.
3. **The PDF and the one-pager are print versions of the same templates** (no controls, laid out
   at the printable width of A4), printed by headless Chromium through Playwright.
4. **Quarto is revisited when there are more reports**, for example long narrative reports where
   writing in a notebook would help.

## Alternatives considered

- **Quarto, as planned:** recreating the approved custom layout and its interactivity inside Quarto
  would take longer, and Marc does not use it yet.
- **WeasyPrint for the PDF, from static chart images (Kaleido):** two ways of drawing the same chart;
  Kaleido needs Chrome anyway, and WeasyPrint's system libraries are awkward to install on a Mac.
- **Quarto only for the PDF:** two template systems from day one.

## Consequences

- CI installs Chromium (`playwright install --with-deps chromium`, about 150 MB). Locally, an
  installed Chrome or `FACTORY_CHROME` is enough.
- Every figure on the page can be checked automatically (`tests/test_audit.py`), because the page is
  plain HTML plus JSON.
- The page is a single file with inline CSS and JS plus a shared `assets/` folder (fonts and
  plotly.js), so an archived edition keeps working on its own.
