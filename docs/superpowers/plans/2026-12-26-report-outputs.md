# Report Outputs (T1.12) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the approved mock-up into the real monthly outputs of the report "Tipos de interés e inflación en la zona euro" (dashboard HTML, PDF, one-pager PDF, Methodology page), every figure computed from curated data or from the approved monthly commentary.

**Architecture:** New data first (INE connector, component and contribution marts). Then a report module (`reports/tipos-inflacion-europa/report.py`) turns the marts, the monthly commentary YAML and a small reference table into a `Page` object. A shared "standard" Jinja2 template renders the `Page` to HTML; charts are drawn in the browser with plotly.js from data embedded as JSON. The PDF and the one-pager are print versions of the same templates, printed by headless Chromium through Playwright.

**Tech Stack:** Python 3.12, uv, pandas, DuckDB 2.0.x, Jinja2, plotly.js (from the `plotly` package), Playwright (Chromium), JSON Schema, pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-26-report-outputs-design.md` (approved by Marc on 26 Dec 2026, including the phone layout, §7.5). Visual reference outside the repo: `/home/claude/mock/build6.py` → `A6.html` (desktop), `/home/claude/mock/build7m.py` → `M1.html` (phone).

## Global Constraints

- Every figure on every output comes from `data/curated/`, the derived facts computed in code, or the approved commentary file (checked against those, or against a source it cites). No hand-typed figures in code or templates.
- Data cut at the edition month: rendering edition `AAAAMM` uses only rows with `date <= YYYY-MM`.
- Spanish number format: decimal comma, non-breaking space before `%` (`3,7\u00a0%`), minus sign `−` (U+2212), "puntos" for differences. Inflation 1 decimal, rates 2 decimals, Euribor in the KPI 3 decimals. Differences are computed from unrounded values, then rounded.
- Ranking: 21 euro countries numbered 1-21; ties in alphabetical order of the Spanish name; the euro area (`EA`, "Zona euro") inserted without a number after the countries with an equal or higher value.
- © line: `© {year} Marc Gili Vicioso`, year = year of the `published` date passed to render (never the data run date). README keeps © 2026.
- Every output contains: the disclaimer from `reports/_shared/disclaimer.md`, the sources line, `Datos hasta <mes> de <año>`, links to the Methodology page and to past editions.
- Visible text in Spanish; code, comments, docs and commits in English. Commits through `bash .superpowers/commit.sh "<message>"` (author Marc, co-author Claude).
- Test command: `uv run pytest -q`; lint: `uv run ruff check . && uv run ruff format --check .`. CI must stay green.
- Never commit to `main`; work on branch `feat/factory-v1-outputs`.

## Review Focus

1. **A non-required series lacks the edition month** (INE late or down) → the page renders; the IPC/IPCA note shows only its fixed sentence, no INE figures, no crash. Test in Task 6.
2. **Rendering an older edition when newer data exists** (render `202611` after the December load) → every KPI, chart, ranking and text uses data up to November only. Test in Task 4.
3. **The data shows a new ECB hike cycle with no row in the reference table, or a fixed-text premise stops holding** → render stops with exit code 3 and a message naming the premise; never publishes a false sentence. Test in Task 7.
4. **Commentary file missing or invalid** → missing: the page renders with "Comentario pendiente"; invalid: render fails naming the YAML field. Test in Task 5.
5. **Phone width** → at 390 px nothing scrolls sideways (`document.documentElement.scrollWidth <= 390`). Test in Task 9.

---

### Task 1: INE connector and Spanish CPI mart

**Files:**
- Create: `factory/connectors/ine.py`, `tests/test_ine.py`, `tests/fixtures/ine/ipc_general.json`, `tests/fixtures/ine/ipc_core.json`, `reports/tipos-inflacion-europa/sql/mart_ine.sql`
- Modify: `factory/connectors/__init__.py`, `factory/config.py` (`ALLOWED_SOURCES`), `schemas/report-config.schema.json` (source description), `reports/tipos-inflacion-europa/config.yaml`, `tests/test_config.py`, `tests/test_transform.py`

**Interfaces:**
- Consumes: `Connector` protocol, `get_with_retry`, `SeriesSpec`, `STAGING_COLUMNS`.
- Produces: `IneConnector` (`source = "ine"`), registered in `get_connector`; config series `ine_ipc_es` (key `IPC290750`) and `ine_ipc_core_es` (key `IPC292510`), unit `pct_yoy`, `required_for_edition: false`; mart `mart_ine`: columns `date, ipc, ipc_core`.

- [ ] **Step 1: Record fixtures from the live API** (allowed in this sandbox since 26 Dec): `GET https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/IPC290750?date=20250101:20261231` and the same for `IPC292510`; keep them small (2025-01 → 2026-11). Expected: last item `{"Anyo": 2026, "FK_Periodo": 11, "Valor": 4.0}` and `2.6`.
- [ ] **Step 2: Write failing tests** in `tests/test_ine.py`:
  - `test_to_staging_monthly`: columns == `STAGING_COLUMNS`; row `("ine_ipc_es", "2026-11", 4.0, "pct_yoy", "M", "ine", "2026-12-26")` present; dates formatted `YYYY-MM` with zero-padded month.
  - `test_current_month_dropped`: with `extracted_at="2026-11-20"` there is no `2026-11` row.
  - `test_missing_values_dropped`: an item with `"Valor": null` emits no row.
  - `test_fetch_uses_date_range` (with `responses`): request URL contains `DATOS_SERIE/IPC290750` and a `date` parameter starting `19990101:`.
  - In `tests/test_config.py`, `test_tipos_config_has_ine_series`: both ids present, `source == "ine"`, `required_for_edition is False`.
- [ ] **Step 3:** Run `uv run pytest -q tests/test_ine.py tests/test_config.py` → FAIL (module missing).
- [ ] **Step 4: Implement `IneConnector.fetch(spec, start) -> bytes` and `.to_staging(spec, payload, extracted_at) -> pd.DataFrame`.** URL `https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/{spec.key}` with `date={YYYYMM}01:{extracted year}1231`; `date = f"{Anyo}-{FK_Periodo:02d}"`; `series_id = spec.series_id` (one series per request). Add `"ine"` to `ALLOWED_SOURCES` and to the schema description; add both series to `config.yaml` (bounds `min -5, max 30, max_monthly_jump 3.0`, labels "IPC de España (INE), variación anual" and "IPC subyacente de España (INE), variación anual").
- [ ] **Step 5: Add `mart_ine.sql`** (pivot of `source = 'ine'` rows) and in `tests/test_transform.py` `test_mart_ine_columns` (exact columns `date, ipc, ipc_core`, using a staging fixture with two INE rows).
- [ ] **Step 6:** Run `uv run pytest -q` → PASS (all).
- [ ] **Step 7: Commit** `feat: INE connector for the Spanish CPI`.

### Task 2: Component and contribution marts, and the country-mart bug

**Files:**
- Create: `reports/tipos-inflacion-europa/sql/mart_componentes.sql`, `reports/tipos-inflacion-europa/sql/mart_contribuciones.sql`
- Modify: `reports/tipos-inflacion-europa/sql/mart_inflacion_paises.sql`, `factory/quality.py`, `factory/cli.py`, `tests/test_transform.py`, `tests/test_quality.py`, `tests/fixtures/staging_small.csv`

**Interfaces:**
- Consumes: staging ids `estat_hicp_{energy|food|services}_{geo}`, `estat_contrib_{energy|food|services|goods}_ea`.
- Produces:
  - `mart_componentes`: `date, geo, geo_name_es, energy, food, services` (the 21 euro countries that use the euro in that month + `EA`).
  - `mart_contribuciones`: `date, energy, food, services, goods` (percentage points, EA).
  - `check_contributions(df: pd.DataFrame) -> list[CheckResult]` in `factory/quality.py`: level 2, name `contributions_sum`, `warn` when `|sum − ea headline (estat_hicp_headline_ea)| > 0.1` for a month, `pass` otherwise; called in `_pipeline` with the other level-2 checks.

- [ ] **Step 1: Write failing tests:**
  - `test_country_mart_ignores_other_measures`: staging fixture with `estat_hicp_energy_es` rows → `mart_inflacion_paises` has no row with an empty or null `geo`, and its row count equals the one without the energy rows.
  - `test_mart_componentes_columns_and_geos`: exact columns; geos ⊆ the 21 euro countries + `EA`; a country before its `euro_since` month is excluded.
  - `test_mart_contribuciones_columns`.
  - `test_contributions_sum_warns`: sum 3.4 vs headline 3.7 → one `warn`; 3.65 vs 3.7 → `pass`.
- [ ] **Step 2:** Run → FAIL (the first one fails today: the bug in the spec §7.1.2).
- [ ] **Step 3: Implement.** In `mart_inflacion_paises.sql` keep only ids matching `^estat_hicp_(headline|core)_`. New marts: one `SELECT` each, joined with `int_countries` for names and `euro_since`.
- [ ] **Step 4:** Run `uv run pytest -q` → PASS.
- [ ] **Step 5: Real data load:** `uv run factory data --report tipos-inflacion-europa` (the ECB is slow; allow 20 min). Expected: exit 0; `data/curated/tipos-inflacion-europa/` has the three new marts; `mart_componentes` for `2026-11`: `EA` energy 17.9, `ES` energy 16.6; `mart_contribuciones` `2026-11`: 1.63, 0.30, 1.44, 0.28; `mart_ine` `2026-11`: 4.0, 2.6; quality report with 0 failures.
- [ ] **Step 6: Commit** `feat: component and contribution marts` (code) and then `data: components, contributions and INE CPI` (data).

### Task 3: Formatting and the page model

**Files:**
- Create: `factory/fmt.py`, `factory/page.py`, `tests/test_fmt.py`

**Interfaces:**
- Produces:
  - `es(value: float, decimals: int = 1) -> str` (`3.7 → "3,7"`, `-1.9 → "−1,9"`, `0.0 → "0,0"`, `1234.5, 0 → "1.235"` with `.` thousands); `pct(value, decimals=1) -> str` (`"3,7\u00a0%"`); `points(delta: float, decimals: int) -> str` (`"▼ 0,3 puntos"`, `"sin cambios"` when the rounded delta is 0); `month_name(ym: str) -> str` (`"2026-11" → "noviembre de 2026"`); `month_short(ym) -> str` (`"nov 2026"`); `month_abbr(ym) -> str` (`"sep."`).
  - `factory/page.py` dataclasses (JSON-serialisable with `dataclasses.asdict`): `Kpi(label, value, delta, note, color)`, `Series(name, color, dates: list[str], values: list[float | None], shape="linear", visible=True)`, `LineChart(id, title, subtitle, series: list[Series], toggles: list[str], target: float | None, target_label: str | None)`, `BarChart(id, title, subtitle, labels: list[str], values: list[float], texts: list[str], colors: list[str])`, `Cards(items: list[tuple[str, str, str]])`, `TextColumns(title, columns: list[tuple[str, str]], note: str)`, `CountryCompare(id, title, subtitle, countries: dict[str, str], headline: dict[str, Series], core: dict[str, Series], default: list[str])`, `Section(title, subtitle, blocks: list)`, `Page(report_id, title, subtitle, edition: str, edition_label, editions: list[tuple[str, str]], kpis: list[Kpi], sections: list[Section], sources: str, cutoff_label: str, published: date, disclaimer_html: str)`; and `class PremiseBroken(Exception)` (a fixed sentence or reference no longer matches the data; the render catches it and exits 3).

- [ ] **Step 1: Write failing tests** in `tests/test_fmt.py`: one assertion per example above, plus `points(0.075, 3) == "▲ 0,075 puntos"` and `points(-0.0004, 3) == "sin cambios"`.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: Spanish number formatting and page model`.

### Task 4: Report analysis (pure functions)

**Files:**
- Create: `reports/tipos-inflacion-europa/analysis.py`, `reports/tipos-inflacion-europa/reference/ecb_hike_cycles.csv`, `factory/reports.py`, `tests/test_analysis.py`

**Interfaces:**
- Consumes: the marts (as `dict[str, pd.DataFrame]` keyed by mart name), `factory.fmt`.
- Produces:
  - `factory.reports.load_marts(curated_dir: Path, edition: str) -> dict[str, pd.DataFrame]` (every `mart_*.csv`, rows with `date <= edition month`; `edition` is `AAAAMM`) and `load_report_module(report_id: str, name: str, root: Path) -> ModuleType` (importlib from `reports/{report_id}/{name}.py`).
  - In `analysis.py`:
    - `ranking(paises: pd.DataFrame, month: str) -> list[RankRow]` with `RankRow(position: int | None, geo, name, value)`; `position` None for `EA`.
    - `correlation(a: pd.Series, b: pd.Series) -> float` (Pearson, same month, rows where both exist) and `correlation_label(r: float) -> str` (`< 0.40` "Baja", `0.40–0.69` "Moderada", `0.70–0.89` "Alta", `>= 0.90` "Muy alta").
    - `hike_cycles(dfr: pd.Series) -> list[str]` (months of the first DFR increase after a cut or since the start; monthly month-end values) and `cycle_table(dfr, inflation, reference: pd.DataFrame) -> list[Cycle]` with `Cycle(decision_date, inflation_month, value, source_url)`; raises `factory.page.PremiseBroken` when a detected cycle has no reference row or a reference `effective_date` matches no detected cycle.
    - `derive_facts(marts, month: str) -> dict[str, object]` with exactly these keys: `inflation_rising_months_before` (consecutive monthly rises of EA headline that ended the month before), `euribor_highest_since` (latest month before with Euribor 12 m ≥ this month's, `YYYY-MM`), `mortgage_payment_now`, `mortgage_payment_year_ago`, `mortgage_difference_rounded` (150 000 €, 300 payments, rate = Euribor rounded to 3 decimals + 1; nearest 10 €), `es_above_ea_streak` (months in a row with ES headline > EA headline, strict), `countries_fell/rose/unchanged` (counts among the 21), `countries_fell_more_than_es`, `countries_fell_like_es` (lists of geo codes), `max_services_geo`, `max_energy_geo`, `lowest_geo`, `highest_geos`.
  - `ecb_hike_cycles.csv` columns `decision_date,effective_date,inflation_month,source_url,inflation_month_source` with the five rows: 1999-11-04/1999-11-05/1999-09, 2005-12-01/2005-12-06/2005-11, 2011-04-07/2011-04-13/2011-03, 2022-07-21/2022-07-27/2022-06, 2026-06-11/2026-06-17/2026-05; each `source_url` is the ECB press release (verify each URL resolves), `inflation_month_source` the Eurostat release of that month (1999: release of 20 Oct 1999).

- [ ] **Step 1: Write failing tests** (on the real curated data, edition `202611`):
  - `test_ranking_order`: positions 1-21 consecutive; first two `BG`, `LT` (both 6.0, alphabetical); `ES` is 8; `EA` sits right after `LU` (12) with `position is None`; last `SK`.
  - `test_correlations`: inflation–DFR `0.29`, inflation–Euribor `0.31`, Euribor–DFR `0.93` (rounded to 2); labels "Baja", "Baja", "Muy alta".
  - `test_hike_cycles`: `["1999-11", "2005-12", "2011-04", "2022-07", "2026-06"]`; `cycle_table` values `[1.2, 2.3, 2.7, 8.6, 3.2]`.
  - `test_unknown_cycle_raises`: reference without the 2026 row → `PremiseBroken` whose message names `2026-06`.
  - `test_derive_facts_november`: `inflation_rising_months_before == 4`, `euribor_highest_since == "2024-07"`, payments `818`/`728` (rounded), difference `90`, `es_above_ea_streak == 19`, counts `16/4/1`, `countries_fell_more_than_es == ["EL", "LU"]`, `countries_fell_like_es == ["CY"]`, `max_services_geo == "BG"`, `lowest_geo == "SK"`, `highest_geos == ["BG", "LT"]`.
  - `test_edition_cut` (Review Focus 2): append a fake `2026-12` row to copies of the marts → `load_marts(..., "202611")` returns no `2026-12` rows and `derive_facts` gives the same result.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: report analysis and ECB hike-cycle reference`.

### Task 5: Commentary file

**Files:**
- Create: `schemas/commentary.schema.json`, `factory/commentary.py`, `reports/tipos-inflacion-europa/commentary/202611.yaml`, `tests/test_commentary.py`

**Interfaces:**
- Produces: `Commentary(month_headline, month_blocks: list[Block], countries_headline, country_blocks: list[Block], kpi_notes: dict[str, str], sources: list[Source])`, `Block(title, text)`, `Source(name, url)`; `load_commentary(report_dir: Path, edition: str) -> Commentary | None` (None if the file does not exist; `ValueError` naming the field if the schema fails); `to_html(text: str) -> str` (escapes HTML, turns `**x**` into `<b>x</b>`, inserts `\u00a0` before `%`). Allowed `kpi_notes` keys: `euribor_12m`, `dfr`, `ea_headline`, `es_headline`.

- [ ] **Step 1: Write failing tests:** `test_loads_november` (3 + 3 blocks; `kpi_notes["dfr"] == "2,75 % desde el 23 de diciembre"`; one source with the ECB press release of 17 Dec 2026); `test_missing_file_returns_none`; `test_invalid_names_field` (2 month blocks → `ValueError` mentioning `month_blocks`); `test_to_html_bold_and_escape` (`"**a** <b>"` → `"<b>a</b> &lt;b&gt;"`).
- [ ] **Step 2:** Run → FAIL.
- [ ] **Step 3: Implement**, and write `202611.yaml` with the exact texts of the approved mock-up (headlines "Noviembre de 2026: la inflación afloja, el Euribor no" and "Noviembre de 2026: la energía sube en casi toda la zona euro, pero no igual", the six blocks as rendered in `A6.html`, with figures written as numbers).
- [ ] **Step 4:** Run → PASS. **Step 5: Commit** `feat: monthly commentary file and the November 2026 text`.

### Task 6: Standard template and the dashboard

**Files:**
- Create: `reports/_shared/templates/standard/{base.html,dashboard.html,style.css,report.js}`, `reports/_shared/assets/` (the five Barlow woff2 files from `/home/claude/mock/` and their OFL licence), `reports/tipos-inflacion-europa/report.py`, `factory/render.py`, `tests/test_render.py`
- Modify: `pyproject.toml` (add `jinja2`), `factory/cli.py` (command `render`)

**Interfaces:**
- Consumes: Tasks 3-5.
- Produces:
  - `report.py`: `build_page(marts, edition: str, commentary: Commentary | None, reference_dir: Path, published: date, editions: list[tuple[str, str]]) -> tuple[Page, dict]` (page and derived facts).
  - `factory.render.render_report(report_id: str, edition: str, out_dir: Path, published: date, root: Path = Path(".")) -> dict[str, Path]`, keys `dashboard`, `informe`, `onepager`, `metodologia`, `facts` (this task writes `dashboard` and `facts`; Tasks 8 and 9 add the rest). Writes `out_dir/assets/` once (fonts, `plotly.min.js` from `plotly.offline.get_plotlyjs()`).
  - CLI: `factory render --report <id> --edition AAAAMM [--published YYYY-MM-DD] [--out DIR]` (default out `site/<id>/build/`); exit 0 ok, 3 `PremiseBroken`, 1 other error.
  - Editions list: read from `site/<id>/editions.json` if present, else just the rendered edition.

Content and order exactly as spec §2 and `A6.html`; the phone layout of spec §7.5 through CSS media queries (≤ 600 px) and `report.js` (chips instead of end labels, single two-handle range slider). Page data (series, country options) is embedded once as `<script type="application/json" id="page-data">`. The IPC/IPCA note uses `mart_ine` when the edition month exists there; otherwise only the fixed sentence. The footer sources line = the fixed sources + the commentary `sources` (spec §7.3).

- [ ] **Step 1: Write failing tests** (`tests/test_render.py`, rendering `202611` with `published=date(2027, 1, 8)` into `tmp_path`):
  - `test_dashboard_sections_in_order`: the section titles appear in the order of spec §2.
  - `test_embedded_data_matches_marts`: every point of every `Series` in `page-data` equals the mart value for that date (chart 1 EA headline, DFR, Euribor 12 m; comparison EA and ES headline and core; all 21 countries).
  - `test_kpis`: texts `3,314 %`, `▲ 0,075 puntos frente a octubre`, `2,50 %`, `sin cambios frente a octubre`, `3,7 %`, `▼ 0,3`, `4,1 %`, `▼ 0,8`; the DFR card shows the commentary note.
  - `test_mandatory_minimums`: disclaimer sentence, `Datos hasta noviembre de 2026`, links `metodologia.html` and editions, `© 2027 Marc Gili Vicioso`.
  - `test_ine_missing` (Review Focus 1): marts without `mart_ine` `2026-11` → page renders, note contains the fixed sentence and no `4,0`.
  - `test_commentary_missing` (Review Focus 4): no YAML → page contains `Comentario pendiente` and renders.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Visual check:** render and screenshot at 1200 px and 390 px with headless Chrome (`google-chrome --headless --screenshot`), compare side by side with `A6.html` and `M1.html`; fix differences.
- [ ] **Step 6: Commit** `feat: standard template and dashboard`.

### Task 7: Fixed texts with guards, and the audit test

**Files:**
- Create: `tests/test_audit.py`
- Modify: `reports/tipos-inflacion-europa/report.py`, `factory/render.py`

**Interfaces:**
- Produces: `fixed_texts(marts, cycles: list[Cycle], correlations: dict) -> TextColumns` in `report.py`, raising `PremiseBroken(message)` when a claim no longer holds. Claims and their checks: "2022 fue la excepción" (2022 has the highest value of all cycles); "En los otros N ciclos … entre el X y el Y %" (N, X, Y computed); "la cifra más alta de todos los ciclos después de 2022" (only while the last cycle is the second highest; otherwise that clause is dropped, not falsified); "entre 2001 y 2004 la inflación superó el 2 % en K de los 48 meses y el BCE bajó el tipo de depósito del A al B %" (K, A, B computed; check B < A); "Es la relación más clara" (Euribor–DFR is the largest of the three r).

- [ ] **Step 1: Write failing tests:**
  - `test_fixed_texts_november`: the three columns equal the approved text of `A6.html` (strings compared after normalising spaces).
  - `test_premise_broken_exits_3` (Review Focus 3): marts with a fake 2027 cycle at 9.5 % and its reference row → `factory render` exits 3 and the message names "2022 fue la excepción".
  - `tests/test_audit.py::test_every_figure_is_traceable`: render `202611`; extract every number from the visible text of `dashboard.html` (Spanish format, `%`, `puntos`, `€`, years excluded when they are part of a date); each must equal (after rounding to its shown decimals) a value of the marts for months ≤ edition, a value of `facts.json`, a difference of two consecutive mart values, or a figure inside a commentary block whose `sources` is not empty (reported, not failed). Zero unmatched.
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: fixed texts with checks and the audit test`.

### Task 8: Methodology page and facts file

**Files:**
- Create: `reports/_shared/templates/standard/metodologia.html`, `reports/tipos-inflacion-europa/methodology.md`
- Modify: `factory/render.py`, `reports/tipos-inflacion-europa/report.py`, `tests/test_render.py`

**Interfaces:**
- Produces: `out_dir/metodologia.html` and `out_dir/facts.json` (keys of `derive_facts` + `edition`).

Methodology content (spec §7.2): definitions (IPCA vs IPC with the INE codes, core, month-end rates vs monthly averages, complete months only), each calculation (correlation and label thresholds, hike cycles and "last published figure" with the reference table, mortgage example formula, rounding rule), ECB target history (1999-2003 "inferior al 2 %", 2003-2021 "inferior, pero próxima, al 2 %", since July 2021 "2 % a medio plazo"), sources with links, the facts of the edition, and the quality summary read from `data/runs/quality-<id>.md`.

- [ ] **Step 1: Write failing tests:** `test_methodology_sections` (contains the five headings and the thresholds `0,40`, `0,70`, `0,90`); `test_methodology_quality_summary` (counts of the latest quality report appear); `test_facts_json` (`es_above_ea_streak == 19`, `edition == "202611"`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Commit** `feat: methodology page and facts file`.

### Task 9: PDF and one-pager with Playwright

**Files:**
- Create: `reports/_shared/templates/standard/{print.html,onepager.html}`, `factory/pdf.py`, `tests/test_pdf.py`
- Modify: `pyproject.toml` (add `playwright`, dev: `pypdf`), `factory/render.py`, `.github/workflows/ci.yml` (step `uv run playwright install --with-deps chromium` before tests)

**Interfaces:**
- Produces: `html_to_pdf(html_path: Path, pdf_path: Path, *, page_format: str = "A4") -> Path` and `page_metrics(html_path: Path, width: int) -> dict` (`scroll_width`, `viewport_width`); browser = Playwright Chromium, or the executable in env `FACTORY_CHROME` when set (this sandbox: `/usr/bin/google-chrome`). Waits until every chart has drawn before printing.
- `render_report` now also returns `informe` (A4, all sections at the default period "Desde 1999", then the Methodology text and the disclaimer) and `onepager` (one A4 page: title, edition, 4 KPIs, chart 1, the month commentary in 3 columns, disclaimer).

Browser tests are marked `@pytest.mark.browser`: skipped when no browser is found, except in CI (`CI` env set), where they must run.

- [ ] **Step 1: Write failing tests:** `test_pdfs_exist_and_have_text` (both > 10 KB; `pypdf` text contains `Datos hasta noviembre de 2026` and `© 2027`); `test_onepager_is_one_page`; `test_informe_has_charts` (one `<svg class="main-svg">` per chart in the printed DOM before printing); `test_phone_no_horizontal_scroll` (Review Focus 5: `page_metrics(dashboard, 390)["scroll_width"] <= 390`).
- [ ] **Step 2:** Run → FAIL. **Step 3:** Implement. **Step 4:** Run → PASS.
- [ ] **Step 5: Send Marc images** of the PDF pages and the one-pager (PNG at 150 dpi). The task is complete only when he approves them; apply his changes first.
- [ ] **Step 6: Commit** `feat: PDF report and one-pager`.

### Task 10: Documentation and final check

**Files:**
- Create: `docs/adr/0002-html-templates-instead-of-quarto.md`, `docs/report-style-guide.md`
- Modify: `CHANGELOG.md`, `README.md` (how to render a report; Playwright install), Notion: v1 plan (Task 9 → replaced by this plan; Tasks 10, 11, 13 consume spec §9) and the T1.12 task

- [ ] **Step 1:** ADR 0002: context (approved plan said Quarto), decision (Jinja2 + plotly.js + Playwright, one template for web and print), consequences (Chromium in CI; revisit Quarto when there are more reports). Style guide: colours and fonts of spec §2, chart rules (simple, labelled, one axis, end labels on desktop / chips on phones), Spanish number rules, mandatory minimums, phone rules of spec §7.5, when a report may leave the template. CHANGELOG entry.
- [ ] **Step 2: Final check:** `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` → all pass; `uv run factory render --report tipos-inflacion-europa --edition 202611 --published 2027-01-08` → exit 0; screenshots of the dashboard at 1200 and 390 px compared with the mock-ups; send them to Marc.
- [ ] **Step 3: Commit** `docs: ADR 0002, report style guide and changelog`.
- [ ] **Step 4:** Update Notion: v1 plan (Task 9 replaced; Tasks 10, 11, 13 with the interfaces of spec §9, Task 12 with the render check after each data run that opens an issue for Marc on exit 3), and T1.12 → "Hecha" once Marc has approved the PDF images.

---

## Addendum (27 Dec 2026): spec §11

Executed inline after the final review, same branch. Tasks 11-15 implement spec §11.

### Task 11: Small changes (links, labels, warnings, CI cache)

**Files:** `site.yaml`, `factory/render.py`, `factory/cli.py`, templates (`dashboard.html`, `print.html`, `base.html`), `reports/tipos-inflacion-europa/report.py`, `.github/workflows/ci.yml`, tests.

**Interfaces:** `render_report(..., site_url=None)` reads `site.yaml` (`url:`) when `site_url` is None; returns also `avisos` (path to `avisos.json`, a JSON list of Spanish strings). `build_page` returns `(page, facts, warnings)`.

- [ ] Tests: `test_site_url_from_site_yaml` (PDF links start with `https://marcgivi.github.io/data-factory/`), `test_month_note_sources_are_links` (`<a href="https://www.bde.es/` in the month note), `test_download_pdf_link` (dashboard has `href="informe.pdf"` with text "Descargar en PDF"), `test_pdf_first_page_has_edition` (page-1 text contains "Noviembre 2026"), `test_spain_not_falling_reads_naturally` (fact line "En España no bajó este mes" for 202606), `test_negative_correlation_warns` (unit: a negative r gives a warning string naming the pair), `test_avisos_written` (202611: `avisos.json` is `[]`).
- [ ] CI: cache `~/.cache/ms-playwright` keyed on `uv.lock`.
- [ ] Commit `feat: site links, PDF download, edition label, warnings`.

### Task 12: One-pager that never blocks

- [ ] Tests: `test_onepager_too_long_is_shortened` (long commentary → render succeeds, one page, "Comentario completo en el informe web" in the one-pager text, a warning in `avisos.json`); `test_onepager_falls_back_to_short_text` (unit of the chooser: when two blocks still overflow, `short_text` is used). Replace `test_onepager_too_long_fails`.
- [ ] Commit `feat: one-pager shortens itself instead of failing`.

### Task 13: Markers in the commentary

**Interfaces:** `factory/commentary.py`: `MARKER = re.compile(r"\{\{(dato|fuente):([^}|]+)((?:\|[a-zñ_]+)*)\}\}")`; `check_no_free_digits(text) -> None` (ValueError naming the field); `fill(text, values: Callable[[kind, key, mods], str]) -> str`. Commentary gains `short_text: str`, `figures: list[Figure(key, text, url)]`. Report module: `text_values(marts, facts, month, figures) -> Callable` resolving keys and modifiers of spec §11.1; unknown key/modifier → `ValueError`.

- [ ] Tests: `test_digit_outside_marker_is_rejected`; `test_unknown_key_names_it`; `test_modifiers` (`inflacion.ES|cambio` → "0,8 puntos", `meses_subiendo|palabra` → "cuatro", `alimentos.SK|abs` → "1,9 %", `contribucion.energia` → "1,6", `inflacion.EA|numero` → "3,7", `mes.hace_un_año` → "noviembre de 2025"); `test_november_text_word_for_word` (rendered blocks equal the approved 202611 text); figure source links shown.
- [ ] Convert `commentary/202611.yaml`; methodology lists the keys and their values.
- [ ] Commit `feat: commentary figures come from markers`.

### Task 14: Phone image

- [ ] Template `imagen-movil.html` (spec §11.6), rendered to `imagen-movil.png` 1080 × 1350 with Playwright. Tests: `test_phone_image_size` (PNG 1080 × 1350), `test_phone_image_fits` (nothing below the footer line; chart drawn).
- [ ] Only after Marc approves the mock-up. Commit `feat: phone image for LinkedIn`.

### Task 15: Check and report

- [ ] ruff + pytest green; render 202611; send Marc the PDF, one-pager and phone image; update Notion (T1.12, plan v1 Tasks 11 and 13 with §11.1-11.3).
