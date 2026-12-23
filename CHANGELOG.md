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
