# Data Factory

[![CI](https://github.com/marcgivi/data-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/marcgivi/data-factory/actions/workflows/ci.yml)

An automated pipeline that turns official public data into validated, regularly updated reports.

The engine is built once and shared. Each report is mostly configuration, and each data source is a
reusable connector.

> **Status:** in development. The data engine works: it downloads, checks and stores the data of the
> first report. The dashboard, the PDF and the monthly automation come next.

## How it works

| Layer | What it holds | Rule |
| --- | --- | --- |
| Raw | API responses, exactly as received (compressed) | Never modified |
| Staging | All series in one long format, monthly | Values revised by a source are updated, and every change is logged |
| Curated | Validated series and calculations | Written only if the quality checks pass |
| Outputs (next) | Dashboard, PDF and one-pager | Every figure comes from curated data |

Quality checks run on four levels: technical, plausibility, revisions, and reconciliation between
sources. An error stops the update and keeps the previous curated data.

See [ADR 0001](docs/adr/0001-architecture.md) for the reasoning behind this design.

## Reports

| Report | Sources | Status |
| --- | --- | --- |
| Tipos de interés e inflación en la zona euro (interest rates, Euribor and inflation) | ECB, Eurostat, INE | In development |

More reports and connectors will follow. Reports are written in Spanish; code and documentation are
in English.

## Run it locally

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check .

# Download, check and update the data of a report (the ECB can take several minutes)
uv run factory data --report tipos-inflacion-europa

# Build one edition: dashboard, PDF report, one-pager and Methodology page in site/<report>/build/
uv run factory render --report tipos-inflacion-europa --edition 202611
```

The PDFs are printed with a headless Chromium: `uv run playwright install chromium` once, or set
`FACTORY_CHROME` to the path of an installed Chrome (one in the usual place is found on its own).
How reports look and what every report must include: [docs/report-style-guide.md](docs/report-style-guide.md).

## License

The source code is released under the [MIT License](LICENSE). The published reports, including their
texts and charts, are not covered by it: see the notice below.

## Disclaimer

This is a personal, independent analysis based on public data from official sources. It is not an
official report, it does not represent the views of any company or institution, including the author's
employer, and it does not constitute financial or investment advice. It has been carefully reviewed but
may contain errors, and the author accepts no liability for any use made of this information.

© 2026 Marc Gili Vicioso. All rights reserved. No report, nor its texts or charts, may be
reproduced, distributed or used, in whole or in part, without the author's express written
permission. Brief quotations are allowed if they credit the source and link to this page. The
underlying data are public and belong to their respective sources.
