# Changelog

Notable changes to this project. Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Project scaffold: Python package, locked environment, tests, linting and CI.
- Architecture decision record 0001.
- Shared disclaimer for every report.
- Series definition and recorded API samples for the first report, "Tipos de interés e inflación en Europa".
- Report configuration format: documented JSON Schema, loader and validation of every report in CI.
- ECB and Eurostat connectors, with up to 6 attempts per request.
- Compressed raw copies of every download, staging history and log of revised values.
- SQL models: interest rates, euro area and Spain inflation, and inflation by country with a ranking of the euro countries.
- Quality checks on four levels, reference values from official press releases and a quality report.
- `factory data` command: download, history, checks and curated tables in one run.
- Completeness check: every configured series must have data and should reach the last month.
- INE connector (Spanish CPI and its core), and Eurostat components and contributions for the euro countries.
- Report outputs: dashboard (desktop and phone), PDF report, one-pager and Methodology page, from one standard template (`factory render`).
- Monthly commentary file with a JSON Schema, derived facts for the commentary, and the November 2026 text.
- Fixed texts whose claims are checked against the data, and a permanent audit test of every figure on the page.
- Architecture decision record 0002 (HTML templates and headless Chromium instead of Quarto) and the report style guide.
- Monthly editions archived on the site exactly as published (`factory edition`), with a page of editions per report, a fixed address for the latest edition and the home page of the Factory (`factory pages`).

### Changed

- First report renamed "Tipos de interés e inflación en la zona euro" (folder `tipos-inflacion-europa` unchanged).
- Disclaimer written in the third person.
