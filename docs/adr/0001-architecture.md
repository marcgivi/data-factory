# 0001. Layered pipeline with CSV in Git and DuckDB in memory

- **Status:** accepted
- **Date:** 2026-12-22

## Context

The Data Factory downloads official public data, validates it, keeps its history and publishes
recurring reports. One person maintains it, on a laptop and on free services, so it has to be
simple, auditable and cheap to run. More reports and more sources will be added over time.

## Decision

1. **Four layers.** Raw (untouched API responses) → staging (one common long format) → curated
   (validated data) → outputs. Each layer depends only on the one before it.
2. **CSV files in Git are the source of truth.** Every change in the data is a readable diff.
   Values revised by a source are logged separately.
3. **DuckDB 2.0 LTS runs the SQL transforms in memory.** `.duckdb` files are never committed: they
   are binary, and they can be rebuilt from the CSVs.
4. **One connector per source, one `config.yaml` per report.** Sources are extensible: a new one
   needs a connector and nothing else in the engine changes. The first version ships with two, the
   ECB and Eurostat, because the first report needs them.
5. **GitHub Actions schedules the runs and GitHub Pages hosts the outputs.** There are no servers.

## Alternatives considered

- **dbt or SQLMesh:** automatic lineage and tests, but too much setup for a handful of models. The
  SQL follows dbt naming (`stg_`, `int_`, `mart_`, one `SELECT` per file) to keep migration easy.
- **Parquet:** smaller and faster, but not readable in a diff. Monthly series are small.
- **Low-code tools (Power Query, Power Automate):** Windows only and hard to reproduce.

## Consequences

- Anyone can clone the repository and rebuild every figure.
- Lineage is documented by hand until a modelling tool is adopted.
- Revisit this decision with more than 20-30 SQL models, files over 50 MB, or a repository over
  500 MB.
