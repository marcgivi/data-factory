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

# Publish-ready edition on the site: archive folder, editions page, latest-edition address, home page
uv run factory edition --report tipos-inflacion-europa --edition 202611 --published 2027-01-08

# Rebuild only the home page and the editions pages
uv run factory pages

# Next edition to publish (data/runs/pending_edition.json) and a check that it renders
uv run factory status --report tipos-inflacion-europa
```

`factory edition` is what GitHub Actions runs when Marc approves the month's commentary; run it by
hand only to try things in a copy. A published edition is never rewritten: the command refuses an
edition that already exists, and one whose commentary is not approved. `--sin-comentario` publishes
it anyway, with the commentary shown as pending: Marc does not expect to use it, so Claude asks him to
confirm twice before running it. The site lives in `site/` and is committed:

```
site/
├── index.html                       home page
├── assets/<version>/                fonts and plotly.js, once per plotly version
└── <report>/
    ├── index.html                   editions page
    ├── editions.json                published editions, newest first
    ├── ultima/                      always opens the latest edition (address to share)
    └── ediciones/AAAAMM/            one edition: dashboard, methodology, PDFs, phone and link
                                     images, facts
```

Every edition carries link-preview tags (Open Graph), so a link shared on LinkedIn or WhatsApp shows
its 1200 × 627 link image, the title and the month's short text.

The PDFs are printed with a headless Chromium: `uv run playwright install chromium` once, or set
`FACTORY_CHROME` to the path of an installed Chrome (one in the usual place is found on its own).
How reports look and what every report must include: [docs/report-style-guide.md](docs/report-style-guide.md).

## Monthly commentary

Marc reviews and approves each edition's commentary in a recurring chat in the Claude app,
«Comentario mensual de la Fábrica» (a scheduled task on days 21 and 28). Each run follows
[`docs/comentario-mensual.md`](docs/comentario-mensual.md): it writes or updates the commentary of
the pending edition, has a second Claude review it ([`docs/comentario-revisor.md`](docs/comentario-revisor.md)),
shows Marc the edition exactly as it will be published and, after his «aprobado», merges the
commentary and starts `publish.yml`.

```bash
# The edition as it will be published, in build/preview/<report>/AAAAMM/: comentario.md (figures
# filled in), the web report on a computer and on a phone, every PDF page, the one-pager, the phone
# and link images, and huella.json (fingerprint of what is shown)
uv run factory preview --report tipos-inflacion-europa --edition 202611

# Before publishing: has anything changed since Marc saw it? Exit 0 no, exit 4 yes (commentary
# and/or data): «aprobado» approves only what was shown
uv run factory preview --report tipos-inflacion-europa --edition 202611 --compare shown.json
```

## Running on GitHub

The Factory runs by itself with three GitHub Actions workflows (`.github/workflows/`):

| Workflow | When | What it does |
| --- | --- | --- |
| `data.yml` | Days 20 and 27 of every month, 06:17 UTC, or by hand | For every report: `factory data`, then `factory status`. Saves `data/` to `main` (at least `data/runs/last_run.json`) |
| `publish.yml` | By hand only (inputs: report and edition) | `factory edition` with today's date in Madrid, saves `site/` to `main` and deploys the website. If the edition fails, nothing is saved; if only the deployment fails, the edition is already on `main` and the notice says to run `deploy.yml` by hand |
| `deploy.yml` | A change to `site/` pushed to `main`, or by hand | Deploys `site/` to GitHub Pages (for changes made by hand, e.g. `factory pages`) |

- **Notices.** A data run that is blocked, a source that does not answer, a fixed sentence that is no
  longer true or an edition that does not render opens a GitHub issue with the label
  `aviso-fabrica` (GitHub emails it). The same notice again adds a comment to the open issue instead
  of opening another. A failed publication opens one too.
- **Publication.** The monthly commentary is approved by Marc in the Claude app; after his
  «aprobado», Claude merges the commentary, starts `publish.yml` for that edition and follows the
  run to the end. The website deployment is tried twice. If the run fails or is cut by its time
  limit, a notice says whether the edition was already saved to `main`: if not, Claude starts
  `publish.yml` again; if it was, only `deploy.yml`.
- **Notices that cannot be sent** (a GitHub error) are written to the run log and the run goes on
  with the other reports.
- **Next edition.** `factory status` writes `data/runs/pending_edition.json`: the month after the
  latest published edition once its data are complete (a month is never skipped), or the latest
  complete month before the first publication.
- Commits made by the workflows are signed «Fábrica (GitHub Actions)»; they retry with a rebase when
  `main` moved during the run.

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
