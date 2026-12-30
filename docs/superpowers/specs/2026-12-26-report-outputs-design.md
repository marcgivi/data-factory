# Design: report outputs for "Tipos de interés e inflación en la zona euro" (task T1.12)

Status: **approved by Marc on 26 Dec 2026**, including the phone layout (§7.5). Builder check done.
Parent documents: "Diseño v1 de la Fábrica (aprobado)" and "Plan de implementación v1" (Notion). This
document replaces Task 9 ("Outputs with Quarto") of the v1 plan and adds what the approved mock-up needs.

## 1. Intent and why

Turn the approved mock-up into the real, monthly report of the Factory: an interactive web page
(dashboard), a PDF report and a one-page PDF summary (one-pager), all built from the curated data, with
no hand-typed figures. It is the first report of the Factory, so it also creates the "standard"
template the next reports will reuse.

Why: the Factory is Marc's portfolio piece to show he can build a reliable data process end to end. A
wrong figure in a public report under his name is the worst possible outcome; how it looks comes second
(Marc: "ya haremos ajustes si vemos que no queda estético").

## 2. Reference: the approved mock-up

The mock-up was reviewed through three audits and closed by Marc on 26 Dec 2026. It is the visual and
content specification; the builder reproduces it, it does not redesign it.

- Generator: `/home/claude/mock/build6.py` (runs `build.py` first). Output: `A6.html`; screenshot
  `Propuesta A v2.png` (1200 px wide). These files live outside the repo; copy what is needed.
- Section order: title + subtitle + edition selector (top right) → 4 KPI cards → chart "Los tipos de
  interés y la inflación" (period presets + range sliders, "Añadir al gráfico": Euribor 3 m and the other
  ECB rates, 2 % target line) → month commentary, 3 columns → "¿Van de la mano?" (3 correlation cards,
  bar chart "¿Con qué inflación empezó el BCE a subir los tipos?", fixed text in 3 columns + note) →
  "Inflación por país" (ranking of the 21 euro countries + euro area, 2 columns, 1-11 and 12-21) →
  "Comparar la zona euro con [España] [+ otro país]" (General/Subyacente, period controls) + country
  commentary, 3 columns → sources, "Metodología", "Ediciones anteriores", disclaimer.
- Style: Barlow / Barlow Condensed (self-hosted woff2), euro area #0f5c86, Spain #b31b28, ECB #c07d18,
  Euribor #14171a, cards #f6f7f8. Simple and clear charts.

## 3. Decisions already taken (do not reopen)

| Date | Decision (Marc) |
|---|---|
| 24 Dec | Layout "Propuesta A" with the changes listed in §2. Ranking numbered 1-21; ties in alphabetical order of the Spanish name. |
| 24 Dec | Every figure in the report must be coherent across sections: texts talk only about the 21 euro countries, computed from the same tables. |
| 25 Dec | One correlation per pair, same month, Jan 1999 → latest month. Labels "Baja en el mismo mes" / "Muy alta". |
| 25 Dec | Cycle chart = last euro-area inflation figure **published on the day the ECB decided** the first hike of each cycle. |
| 25 Dec | Spain labelled as harmonised inflation (IPCA), with a note giving the INE CPI (IPC) and its core figure. |
| 25 Dec | Title "Tipos de interés e inflación en la zona euro". Report id and folder stay `tipos-inflacion-europa`. |
| 25 Dec | Eurostat components (energy, food, services) for the 21 euro countries + EA, and contributions to EA inflation (`prc_hicp_ctr`) in `config.yaml` (done, commit 47b64e5). |
| 25 Dec | Mortgage calculator: v2, not now. |
| 26 Dec | Disclaimer in third person (done, commit 6e359c7). © year = year of each edition's publication date; README keeps © 2026. |
| 26 Dec | Texts that describe the month change every month: written by Claude in the monthly commentary pull request, approved by Marc. Texts that change little ("¿Van de la mano?", methodology) are fixed templates with computed figures. |
| 26 Dec | INE connector inside the Factory (it runs in GitHub; this sandbox cannot reach the INE site unless Marc allows `servicios.ine.es`). |
| 26 Dec | Quality checks and calculation definitions go on the Methodology page, not on the report page. |
| 26 Dec | HTML now; Quarto later, when there are more reports. Approach A (below). |
| 26 Dec | November 2026 is published as the first public edition as soon as the site works (early January 2027): © 2027 (publication year) and "Lo que viene" reviewed at publication time. December 2026 follows with the automatic flow (~21-22 Jan). |
| 26 Dec | Marc allowed `servicios.ine.es` for this sandbox: the INE connector is built and tested against the live API. |

## 4. Goals, non-goals, anti-goals

Goals
- The three outputs of the November 2026 edition, identical in content to the closed mock-up.
- A reusable "standard" template: adding the next report is mostly configuration + its own sections.
- Every number on every output is computed from `data/curated/` (or comes from the approved monthly
  commentary, checked by the evaluator) and an automated test proves it.
- Works on a phone (the mock-up is desktop only and gets cut on narrow screens).

Non-goals
- Quarto (later). Mortgage calculator (v2). Countries outside the euro area. Redesigning the mock-up.
- The commentary evaluator, the edition archive, the GitHub workflows and the Claude commentary task are
  their own tasks (plan Tasks 10-13); this task only provides what they consume (§9).

Anti-goals (failure even if it works)
- A published figure that is wrong, stale, or not traceable to curated data or a cited official source.
- A fixed sentence that becomes false in a later month.
- The PDF showing something different from the web page.
- Looking like an official publication or linked to Marc's employer.

## 5. Constraints

- Zero cost; must run on a MacBook Air M1 and in GitHub Actions.
- Code, comments and docs in English; everything the reader sees in Spanish.
- Spanish number format: decimal comma, non-breaking space before `%`, "puntos" for differences.
- Complete months only; each series as far back as it goes; gaps never filled.
- Mandatory minimums on every output: disclaimer, sources, data cut-off date, methodology, edition
  archive, quality checks (the last two through links to the Methodology and Editions pages).
- Each technology change gets an ADR in `docs/adr/` and a `CHANGELOG.md` entry.

## 6. Approaches considered

| | Approach | Trade-off | Decision |
|---|---|---|---|
| A | Python + HTML templates (Jinja2) for the page, like the mock-up; the PDF and the one-pager are print versions of the same templates, turned into PDF by headless Chromium (Playwright) | Same charts and figures in all three outputs, one place to change the design. Cost: Chromium (~150 MB) in CI, cached | **Chosen (Marc, 26 Dec)** |
| B | Same page; PDF with WeasyPrint from static chart images (Kaleido) | Two ways of drawing the same thing; Kaleido needs Chrome anyway; WeasyPrint is awkward to install on a Mac | Rejected |
| C | HTML page + Quarto only for the PDF | Two systems from day one and a tool Marc does not know yet | Rejected; Quarto revisited when there are more reports |

ADR 0002 records A and why it deviates from the approved plan (Quarto).

## 7. What gets built

### 7.1 Data

1. **Load the new series.** Run `factory data` so the components and contributions added on 25 Dec
   reach staging and curated; commit the data.
2. **Fix a latent bug.** `mart_inflacion_paises.sql` parses `^estat_hicp_(headline|core)_(.+)$`; the
   new `estat_hicp_energy_*`, `_food_*`, `_services_*` ids do not match and would create rows with an
   empty geo. Restrict that model to headline/core ids (test first).
3. **New marts** (one `SELECT` per file, dbt-style names):
   - `mart_componentes`: `date, geo, geo_name_es, energy, food, services` for the 21 euro countries + EA.
   - `mart_contribuciones`: `date, energy, food, services, goods` (EA, percentage points). Quality check:
     their sum equals EA headline within 0.1 pp (warn otherwise).
   - `mart_ine`: `date, ipc, ipc_core` (Spain, INE CPI annual rate and INE core).
4. **INE connector** (`factory/connectors/ine.py`, source `ine`): INE Tempus JSON API
   (`https://servicios.ine.es/wstempus/js/ES/DATOS_SERIE/{code}`), same `Connector` protocol, retries,
   raw copy and tests with recorded fixtures. Two series, verified live on 26 Dec 2026 against the INE
   press release for November (4.0 and 2.6): `IPC290750` "Nacional. Índice general. Variación anual"
   (from 1962-01) and `IPC292510` "Nacional. Subyacente: General sin alimentos no elaborados ni productos
   energéticos. Variación anual" (from 2002-01). Do not use the older tables 50902/50913/50934 (old base,
   frozen at Dec 2025). `required_for_edition: false`: if INE data for the month is missing or the API fails, the
   edition goes ahead and the IPC/IPCA note shows only its fixed explanatory sentence. The schema's
   allowed sources become `ecb`, `eurostat`, `ine`.
5. **Reference table of ECB hike cycles**
   (`reports/tipos-inflacion-europa/reference/ecb_hike_cycles.csv`): one row per cycle with
   `decision_date, effective_date, source_url` (official ECB press release), `inflation_month` (the
   latest euro-area HICP month published on the decision day) and `inflation_month_source` (the release
   that proves it; e.g. 1999 → September, released 20 Oct 1999, because there was no flash estimate yet).
   *(Claude's call: a column, not a rule, because the rule breaks for 1999 and for any decision taken
   before that month's flash.)* Needed because the data only
   has effective dates. A test checks every `effective_date` matches the first DFR increase of a cycle in
   the data (cycle = increases with no cut in between; the technical changes of Jan 1999 and Oct 2008 are
   not cycles). If the data shows a new cycle with no row, the render fails with a clear message, so the
   row is added (with its source) in that month's commentary pull request.
6. **Ranking order**: 1-21 consecutive, ties alphabetical by Spanish name, EA inserted at its value
   without a number (after the tied countries). Today SQL uses `rank()` (shared positions); the order the
   page needs is computed in one place and tested.

### 7.2 Rendering (approach A)

- `factory/render.py` + `factory render --report <id> --edition AAAAMM [--published YYYY-MM-DD]`
  returns and writes `dashboard` (HTML), `informe` (PDF), `onepager` (PDF).
- Shared template `reports/_shared/templates/standard/`: `base.html`, `dashboard.html`, `print.html`
  (PDF), `onepager.html`, `style.css`, `report.js`; shared assets (Barlow woff2, `plotly.min.js`) copied
  once to the site, not embedded per page.
- Report-specific part `reports/tipos-inflacion-europa/report.py` (or similar): builds the sections,
  charts and fixed texts from the marts. The template knows nothing about interest rates.
- Interactivity in the browser from data embedded as JSON in the page: period presets ("Desde 1999",
  "Desde 2005", "10 años", "5 años", "24 meses") + from/to sliders on every time chart; "Añadir al
  gráfico" toggles; General/Subyacente; country selector + optional second country (any of the 21).
- **Edition selector**: lists the published editions (`site/{report}/editions.json`, Task 10) and opens
  the archived page of that edition as it was published. Starts with November 2026; one more each month.
- Responsive: see §7.5 (phone layout, approved by Marc).
- **PDF** (A4): the same sections as the page in print layout, charts at the default period (since
  1999), the month commentary, "¿Van de la mano?", ranking, comparison with Spain, then the
  Methodology text and the disclaimer. **One-pager** (one A4 page): title, edition, 4 KPIs, chart 1, the
  month commentary (3 columns) and disclaimer, based on mock-up "C, una pantalla". Marc sees both as
  images before they are closed.
- © line: year of the edition's publication date (`--published`, default today), never the clock of
  the data run.
- Methodology page (`site/{report}/metodologia.html`, linked from every output): definitions
  (IPCA vs IPC, core, month-end rates vs monthly averages, complete months), every calculation
  (correlation, cycles and "last published figure", mortgage example, rounding rule of §7.4), the ECB
  target history, sources with links, and the latest quality report summary.

### 7.3 Texts

| Text | Who writes it | Where |
|---|---|---|
| Titles, KPI labels, chart titles and notes, ranking note, sources | Fixed template | code/template |
| "¿Van de la mano?" 3 columns + cycle note | Fixed template: the approved wording, every figure and count computed (number of cycles, min/max, which cycle is highest…), and every comparative claim backed by a check. If a premise stops being true (e.g. a new cycle beats 2022), the render stops with a clear message, **a GitHub issue notifies Marc the same day** (he gets it by email), and that month's commentary PR proposes new wording for him to approve, so the edition is never left unpublished *(Claude's call; condition set by Marc on 26 Dec)* | `report.py` |
| Month commentary: headline + 3 blocks ("Los precios", "Qué supone para una hipoteca", "Lo que viene") | Claude, monthly PR approved by Marc | `reports/tipos-inflacion-europa/commentary/AAAAMM.yaml` |
| Country commentary: headline + 3 blocks ("Los que más suben", "España", "Los que menos suben") | Claude, same PR | same file |
| IPCA/IPC note | Fixed sentence + INE figures from `mart_ine` when present | template |

- Commentary file (YAML, validated by a JSON schema): `month_headline`, `month_blocks` (3 × `title`,
  `text`), `countries_headline`, `country_blocks` (3 × `title`, `text`), `kpi_notes` (optional short
  note per KPI card for facts after the data cut-off, e.g. "2,75 % desde el 23 de diciembre"),
  `sources` (list of `name`, `url` for facts not in the data, e.g. the ECB press release; the page
  footer lists the fixed sources plus these). `text` allows `**bold**` only. *(Claude's call:
  post-cut-off facts live only in the commentary, never in the fixed template.)*
- **Derived facts file** *(Claude's call)*: many figures in the commentary are worked out from the data
  but are not mart values (mortgage payments and their difference, streaks such as "19 meses seguidos",
  counts such as "bajó en 16 de los 21", "el nivel más alto desde julio de 2024", which countries fell
  more than Spain). Code computes them every month into `site/{report}/facts-AAAAMM.json` (also shown on
  the Methodology page). Claude writes the commentary from it; the evaluator matches commentary numbers
  against the marts, this file, and cited sources. So no commentary figure is invented or hand-computed.
- **Correlation labels** *(Claude's call)*: computed from r with thresholds written on the Methodology
  page: below 0.40 "Baja", 0.40–0.69 "Moderada", 0.70–0.89 "Alta", 0.90 or more "Muy alta"; for the
  two inflation pairs the card adds "en el mismo mes".
- The November 2026 commentary is the text approved in the mock-up, written to `202611.yaml`.
- If the commentary for an edition is missing, the page renders without those blocks and says the
  commentary is pending (needed for previews and for the evaluator's preview build).

### 7.4 Correctness

- **Automated audit test** (the method of the three audits, now permanent): render the edition, extract
  every value plotted in every chart and every figure in the fixed texts and KPI cards, and compare each
  with the marts; every figure in `202611.yaml` is checked against the marts, the facts file or its cited
  sources. Zero differences allowed.
- **Rounding rule**: a difference shown on the page is computed from the unrounded values and then
  rounded; the KPI Euribor uses 3 decimals (as Banco de España publishes it); rates 2 decimals;
  inflation 1 decimal; `es()` formatting tested (decimal comma, `\u00a0%`, minus sign).
- Mandatory-minimums test on the three outputs (disclaimer, sources, "Datos hasta <mes>", links to
  Methodology and editions, © year).
- PDFs: exist, one-pager is exactly one page, text is extractable (not images only).

### 7.5 Phone layout (approved 26 Dec 2026)

Reference: `/home/claude/mock/build7m.py` → `M1.html`; image `Maqueta movil.png` (390 px wide, iPhone
size). Same content and order as the desktop page; below about 600 px wide:
- Title and subtitle on top; the edition selector ("Fecha del informe") under them, full width.
- KPI cards in a 2 × 2 grid; the card notes wrap under the value.
- Line charts: no labels at the line ends (no room). The latest value of each series goes in a row of
  colour chips above the chart ("● Inflación z. euro **3,7 %**  ● Euribor 12 m **3,314 %** …"); the
  end-of-line dots stay. The 2 % line keeps its label ("Objetivo actual: 2 %") at the left, over the line.
  About 5-6 y-axis ticks and one x tick every 5 years.
- Period controls: the five preset buttons fit in one row; the two "Desde"/"Hasta" sliders become one
  range slider with two handles, with the two dates under its ends.
- "Añadir al gráfico" options and the country selectors wrap onto several lines.
- Every 3-column text block stacks into one column; the three correlation cards stack (title on top,
  value and label on one line).
- Cycle chart: short labels ("nov 1999", "1,2 % (sep.)").
- Ranking: one column, 1-21 with the euro area in its place.
- Charts fill the card width; nothing is cut or scrolls sideways.

## 8. Order of work (for the plan)

Data first (7.1), then the template and the dashboard, then the fixed texts and the audit test, then
the PDF and one-pager (images to Marc), then Methodology, ADR 0002, style guide
(`docs/report-style-guide.md`), CHANGELOG. The November 2026 edition is rendered at the end as the
reference build; it is published when the site and edition archive exist (Tasks 10 and 12), with
`--published` set to the real publication date. Plan Tasks 10-13 are updated afterwards to consume §9.

## 9. Interfaces other tasks consume

- Task 10 (editions): `render_report(report_id, edition, out_dir, published) -> dict[str, Path]`;
  editions read from `site/{report}/editions.json` (Task 10 writes it).
- Task 11 (evaluator): the commentary YAML schema; numbers in a block may match curated values or the
  derived facts file, or appear in a block that cites a source in `sources` (the evaluator then reports them for Marc's review instead
  of rejecting them). Text with a month later than the edition fails.
- Task 13 (Claude commentary): writes `commentary/AAAAMM.yaml` following the schema and the style of
  `202611.yaml`; adds a row to `ecb_hike_cycles.csv` when a new cycle starts.

## 10. Left to the builder

Module and template structure, Jinja2 vs plain string templates, how charts are drawn in the browser
(Plotly JSON vs plotly.py), JS organisation, exact responsive breakpoints, Playwright setup and caching
in CI, file names not fixed above.

## 11. Changes agreed on 27 Dec 2026 (after the final review)

Agreed with Marc in conversation on 27 Dec 2026. They extend §7 and win over it where they differ.

### 11.1 Figures in the commentary come from markers, never typed by hand

- Every figure in the monthly commentary YAML is a marker that the renderer fills in:
  - `{{dato:<key>}}`: a value computed from the data of the edition (marts or derived facts).
  - `{{fuente:<key>}}`: a figure that is not in our data (an ECB decision, a projection, a date),
    declared in the YAML under `figures` with its text and the official `url` it comes from.
- A digit anywhere in the commentary text outside a marker is an error when the YAML is loaded
  (the edition cannot be approved with it). Numbers written as words ("cuatro meses") cannot be
  detected this way: they come from a marker with the `palabra` modifier, and the reviewer (§11.2)
  checks the rest.
- Keys (Spanish, stable, listed on the Methodology page with their value for the edition):
  - derived facts (`racha_espana`, `meses_subiendo`, `euribor_maximo_desde`, `cuota_ahora`, …);
  - `<medida>.<geo>` for the edition month, with `medida` in `inflacion`, `subyacente`, `energia`,
    `alimentos`, `servicios` and `geo` an ISO code (`EA`, `ES`, `LT`…);
  - `euribor_12m`, `tipo_deposito`; `contribucion.<energia|alimentos|servicios|bienes>`;
  - `hipoteca.importe`, `hipoteca.años`, `hipoteca.diferencial`; `mes.anterior`, `mes.hace_un_año`.
- Modifiers after `|`: `anterior` (previous month), `hace_un_año` (twelve months before), `abs`,
  `cambio` (change against the previous month, in points, without sign), `numero` (no unit),
  `palabra` (whole number in words). Formatting follows §7.4: decimal comma, rounding half up,
  differences computed before rounding.
- An unknown key or modifier stops the render with an error naming it.
- The approved November 2026 commentary is converted to markers; a test checks that the rendered
  text is word for word the approved text.

### 11.2 The commentary is reviewed with the numbers filled in

When the monthly commentary is written (plan Tasks 11 and 13), a second Claude instance that did
not write it reads the full rendered text, with the figures in place, against the data and facts.
Anything that does not make sense (e.g. "bajó" next to a figure that rose) is flagged in the pull
request for Marc; Claude rewrites the text so it fits the numbers.

### 11.3 The one-pager never blocks the edition

- The commentary gains `short_text`: the headline plus 2-3 sentences (max 330 characters after the
  markers are filled), also with markers. It is used by the phone image (§11.6) and as the one-pager
  fallback.
- At render: the one-pager is printed with the three month blocks. If it takes more than one page,
  the last block is dropped and replaced by "Comentario completo en el informe web"; if it still
  does not fit, `short_text` replaces the blocks. The edition is always produced; a warning is
  recorded (§11.5).
- When Claude writes the commentary, the pull request check renders the one-pager; if it does not
  fit, Claude shortens the text before asking Marc to approve.

### 11.4 Links and labels

- The site address is `https://marcgivi.github.io/data-factory/` (GitHub Pages enabled 27 Dec 2026,
  source GitHub Actions). It lives in `site.yaml` at the repo root; `--site-url` overrides it. The
  PDFs link to `<site>/<report>/metodologia.html` and `<site>/<report>/index.html`.
  *Superseded on 30 Dec 2026* by `2026-12-30-editions-and-home-design.md`: the PDFs link to the
  edition's own methodology (`<site>/<report>/ediciones/AAAAMM/metodologia-AAAAMM.html`) and to
  `<site>/<report>/`.
- Sources of the commentary are always links (their `url` is required and shown).
- The dashboard has a "Descargar en PDF" link to the edition's PDF.
- The first page of the PDF report shows the edition month at the right of the title
  ("Noviembre 2026").
- On the Methodology page, the facts "bajó más / lo mismo que en España" read
  "En España no bajó este mes" when Spain did not fall.

### 11.5 Warnings that do not block

The render writes `avisos.json` next to the outputs (and prints each warning). The workflow (Task 12)
sends them to Marc with the other notices. Warnings so far: one-pager shortened automatically; any of
the three correlations is negative (Marc decides how to show it).

### 11.6 Phone image for LinkedIn

`imagen-movil.png`, 1080 × 1350 (4:5 portrait), produced with every edition. Content, top to bottom:
title and edition month; the four KPI cards (value and change); the commentary headline and
`short_text`; the main chart (inflation, Euribor 12 m, deposit rate, 2 % target, last ten years, value
labels at the end of each line); sources, © and the site address. Sizes: KPI values 86 px, headline
44 px, body text 34 px, KPI labels 30 px; axis labels, chart note and footer 25-26 px (about 9 px on a
390 px phone screen: secondary information only). Layout as in
the mock-up shown to Marc on 27 Dec 2026 (pending his approval).

### 11.7 Data runs

- INE down: the data run loads everything else and warns; the next scheduled run tries INE again.
- A required series missing for the edition month: the render stops; the next scheduled run tries
  again (Task 12 sets the schedule and notifies Marc).
- CI caches Playwright's Chromium between runs.
