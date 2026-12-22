# Data Factory

[![CI](https://github.com/marcgivi/data-factory/actions/workflows/ci.yml/badge.svg)](https://github.com/marcgivi/data-factory/actions/workflows/ci.yml)

An automated pipeline that turns official public data into validated, regularly updated reports.

The engine is built once and shared. Each report is mostly configuration, and each data source is a
reusable connector.

> **Status:** early development. The project structure, tests and first series definitions are in
> place. The pipeline itself is being built.

## How it will work

| Layer | What it holds | Rule |
| --- | --- | --- |
| Raw | API responses, exactly as received | Never modified |
| Staging | All series in one long format | Format changes only, never values |
| Curated | Validated series and calculations | Written only if the quality checks pass |
| Outputs | Dashboard, PDF and one-pager | Every figure comes from curated data |

See [ADR 0001](docs/adr/0001-architecture.md) for the reasoning behind this design.

## Reports

| Report | Sources | Status |
| --- | --- | --- |
| Tipos de interés e inflación en Europa (interest rates, Euribor and inflation) | ECB, Eurostat | In development |

More reports and connectors will follow. Reports are written in Spanish; code and documentation are
in English.

## Run it locally

You need [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check .
```

## License and disclaimer

The code is released under the [MIT License](LICENSE). Published reports are © Marc Gili Vicioso.

This is a personal project based on public data from official sources. It is not official information
or financial advice, and it is not related to the author's employer.
