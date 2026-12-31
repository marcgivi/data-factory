# Editions, archive and home page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Archive every monthly edition in `site/` exactly as published, with a page of editions per report, a fixed "latest" address and the home page Marc approved on 30 Dec 2026.

**Architecture:** `render_report` learns the edition layout (suffixed file names, shared assets, links between editions). A new `factory/editions.py` prepares an edition (check, render into its folder, shared assets, `editions.json`, redirect) and `factory/site_pages.py` writes the home and editions pages from `editions.json` and each `config.yaml`. Two CLI commands: `factory edition` and `factory pages`.

**Tech Stack:** Python 3.12, Jinja2, Playwright (existing), pytest, ruff.

**Spec:** `docs/superpowers/specs/2026-12-30-editions-and-home-design.md` (Notion: «Diseño T1.13: ediciones, archivo y portada»). Mock-ups: `Portada` and `Ediciones` of 30 Dec 2026.

## Global Constraints

- Site layout exactly as the spec: `site/index.html`, `site/assets/<version>/`, `site/<report>/index.html`, `site/<report>/editions.json`, `site/<report>/ultima/index.html`, `site/<report>/ediciones/AAAAMM/` with `dashboard-AAAAMM.html`, `metodologia-AAAAMM.html`, `informe-AAAAMM.pdf`, `onepager-AAAAMM.pdf`, `imagen-movil-AAAAMM.png`, `facts-AAAAMM.json`, `avisos-AAAAMM.json`. Nothing else in an edition folder.
- An existing edition folder is never rewritten.
- No figure typed by hand on the home or editions pages; `description_es` may not contain digits (the first year comes from `start`).
- PDF links: `<site>/<report>/ediciones/AAAAMM/metodologia-AAAAMM.html` and `<site>/<report>/`.
- Copy on the pages exactly as the spec's «Pages» section and the approved mock-ups (`/home/claude/mock/home/index.html`, `ediciones.html`).
- Spanish on pages, English in code and docs. Commits authored by Marc with `Co-authored-by: Claude` (`bash .superpowers/commit.sh "msg"`).
- `site/` editions are not created on this branch: the November edition is prepared when it is published (TAREA-36). Tests build sites in temporary folders.

## Review Focus

1. Two editions on the site: the selector, «Ediciones anteriores» and the editions page link between them without dead links → Task 3 `test_internal_links_resolve` (two editions, 202610 and 202611).
2. A failure while preparing an edition (no browser, premise broken) leaves no half-written edition folder and an unchanged `editions.json` → Task 2 `test_failed_edition_leaves_nothing`.
3. A report with a `config.yaml` but no editions yet → the home page skips it, no empty card → Task 3 `test_home_skips_report_without_editions`.
4. A later plotly version does not touch old editions: older `site/assets/<version>/` folders are kept → Task 2 `test_assets_versions_are_kept`.
5. Pages on a 360-390 px phone: no sideways scroll, editions page without thumbnail, buttons of equal height → Task 3 `test_pages_fit_phone`.

---

### Task 1: Render in the edition layout

**Files:**
- Modify: `factory/render.py`, `reports/_shared/templates/standard/{base,dashboard,onepager,imagen-movil}.html`, `style.css` (font URLs), `report.js` (selector)
- Test: `tests/test_render.py`, `tests/test_pdf.py`

**Interfaces:**
- Produces: `render_report(report_id, edition, out_dir, published, root=Path("."), site_url=None, *, suffix=False, assets_href=None) -> dict[str, Path]`
  - `suffix=True`: every output name ends in `-AAAAMM` (keys unchanged: `dashboard`, `metodologia`, `informe`, `onepager`, `imagen_movil`, `facts`, `avisos`); print HTML files are not kept.
  - `assets_href=None`: assets copied to `out_dir/assets` and referenced as `assets`; otherwise nothing is copied and pages reference `assets_href` (the caller guarantees the files exist there before rendering).
  - Links: dashboard «Metodología» → `metodologia[-AAAAMM].html`, «Descargar en PDF» → `informe[-AAAAMM].pdf`, «Ediciones anteriores» → `../../` when `suffix`, else `../index.html`. PDF links always `<site>/<report>/ediciones/AAAAMM/metodologia-AAAAMM.html` and `<site>/<report>/`.
  - The temporary render folder is a sibling of `out_dir` (`tempfile.mkdtemp(dir=out_dir.parent, prefix=".tmp-render-")`, files written directly in it) so relative asset paths are the same during rendering as after the move.
  - Edition selector: always `../${id}/dashboard-${id}.html`.

- [ ] **Step 1: Write the failing tests**
  - `test_edition_names` (suffix=True, assets_href=None): the seven files exist with `-202611`; no `informe.html`/`onepager.html`/`imagen-movil.html`; dashboard HTML contains `href="metodologia-202611.html"`, `href="informe-202611.pdf"`, `href="../../"`.
  - `test_assets_href`: suffix=True, `assets_href="../../../assets/test"` with the assets pre-copied to that relative place in a temp tree → no `assets/` in the edition folder; dashboard contains `src="../../../assets/test/plotly.min.js"`; PDFs and PNG still produced (charts drawn: reuse `page_metrics(...)["charts_drawn"]` on a kept copy is not needed — check `imagen-movil-202611.png` is 1080 × 1350).
  - In `tests/test_pdf.py` update `test_pdf_links_are_public` and `test_site_url_from_site_yaml` to expect `.../tipos-inflacion-europa/ediciones/202611/metodologia-202611.html` and `.../tipos-inflacion-europa/`.
- [ ] **Step 2:** `uv run pytest -q tests/test_render.py tests/test_pdf.py` → the new/updated tests FAIL.
- [ ] **Step 3:** Implement (template variable `assets` for every asset URL, CSS font URLs rewritten from `url(assets/` to the given href; `links` gains `pdf`).
- [ ] **Step 4:** Same command → PASS; full suite green.
- [ ] **Step 5:** Commit `feat: render in the edition layout (suffixed names, shared assets, edition links)`.

### Task 2: Prepare an edition

**Files:**
- Create: `factory/editions.py`, `tests/test_editions.py`
- Modify: `factory/fmt.py` (`date_long`)

**Interfaces:**
- Consumes: `render_report(..., suffix=True, assets_href=...)`, `check_required` (Task 1, existing).
- Produces:
  - `@dataclass Edition(edition: str, label: str, published: str)` (`label` like «Noviembre de 2026», `published` ISO date).
  - `assets_version() -> str` → `f"plotly-{plotly.__version__}"`; `ensure_assets(root: Path) -> str` copies fonts, licence and `plotly.min.js` to `site/assets/<version>/` if that folder does not exist, never deletes other versions, returns the version.
  - `read_editions(root: Path, report_id: str) -> list[Edition]` (newest first; `[]` if no file); `write_editions(root, report_id, editions: list[Edition]) -> Path`.
  - `prepare_edition(report_id: str, edition: str, published: date, root: Path, site_url: str | None = None) -> Path` → the edition folder. Order: refuse if `site/<report>/ediciones/<edition>/` exists (`FileExistsError`); `check_required`; `ensure_assets`; add the edition to `editions.json` *after* a successful render; write `site/<report>/ultima/index.html`; call `write_site_pages(root)` (Task 3; until Task 3 exists, a no-op stub in `site_pages.py`). Any failure removes the half-built folder and leaves `editions.json` as it was.
  - `fmt.date_long(d: date) -> str` → «8 de enero de 2027».
- [ ] **Step 1: Write the failing tests** (temp root with copies of `reports`, `schemas`, `data/{curated,staging,runs}`, `site.yaml`; module-scoped fixture that prepares 202611 once):
  - `test_prepare_creates_layout`: edition folder holds exactly the seven files; `site/assets/<assets_version()>/plotly.min.js` exists; `editions.json` == `[{"edition": "202611", "label": "Noviembre de 2026", "published": "2027-01-08"}]`.
  - `test_refuses_existing`: second `prepare_edition` for 202611 → `FileExistsError`, folder mtime unchanged.
  - `test_ultima_redirects_to_latest`: `ultima/index.html` contains `url=../ediciones/202611/dashboard-202611.html` and a visible link to it.
  - `test_failed_edition_leaves_nothing` (Review Focus 2): with `FACTORY_CHROME` pointing to a missing file, preparing 202610 raises, `ediciones/202610/` does not exist, no `.tmp-render-*` left, `editions.json` unchanged.
  - `test_assets_versions_are_kept` (Review Focus 4): create `site/assets/plotly-0.0.0/x.js`, run `ensure_assets` → both folders exist.
  - `test_not_ready_refuses`: staging without `estat_hicp_headline_mt` for 2026-11 → `ValueError` naming it, nothing written.
  - `test_date_long` in `tests/test_fmt.py`: `date(2027, 1, 8)` → «8 de enero de 2027»; `date(2027, 3, 1)` → «1 de marzo de 2027».
- [ ] **Step 2:** `uv run pytest -q tests/test_editions.py tests/test_fmt.py` → FAIL (module missing).
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Same command → PASS; full suite green.
- [ ] **Step 5:** Commit `feat: prepare an edition (archive, editions.json, latest redirect, shared assets)`.

### Task 3: Home and editions pages

**Files:**
- Create: `factory/site_pages.py`, `reports/_shared/templates/site/{home,editions,redirect}.html`, `reports/_shared/templates/site/site.css`, `tests/test_site_pages.py`
- Modify: `factory/models.py` (`ReportConfig.description_es: str | None`), `factory/config.py` (no digits in `description_es`; `{inicio}` allowed), `schemas/report-config.schema.json`, `reports/tipos-inflacion-europa/config.yaml`

**Interfaces:**
- Produces: `write_site_pages(root: Path) -> list[Path]` (home + one editions page per report with editions); `report_description(cfg: ReportConfig) -> str` (fills `{inicio}` with the year of `cfg.start`).
- `config.yaml`: `description_es: "El Euribor, los tipos del BCE y la inflación de la zona euro, de España y de cada país que usa el euro, mes a mes desde {inicio}."`
- Pages use `site/assets/<version of the latest edition>/` fonts; disclaimer from `reports/_shared/disclaimer.md` with © = year of the latest publication.
- [ ] **Step 1: Write the failing tests** (site from Task 2's fixture with editions 202610 and 202611; 202610 has no commentary, which renders as «Comentario pendiente»):
  - `test_home_text`: visible text contains «Fábrica de informes», «Análisis mensuales de la economía europea y española con datos de fuentes oficiales», «Se descargan directamente de fuentes oficiales (BCE, Eurostat, INE) y se guarda todo el histórico.», «lo redacta una IA (Claude)», «mes a mes desde 1999», «Última edición: noviembre de 2026»; not «Habrá más análisis»; not «se actualiza cada mes».
  - `test_home_card_links`: hrefs `tipos-inflacion-europa/ediciones/202611/dashboard-202611.html`, `.../informe-202611.pdf`, `.../metodologia-202611.html`, `tipos-inflacion-europa/`; thumbnail `src` `.../imagen-movil-202611.png`.
  - `test_editions_page`: rows in order 202611, 202610; «Última» only in the first; first row text «Publicada el 8 de enero de 2027 · datos hasta noviembre de 2026»; buttons Ver el informe, PDF, Resumen (`onepager-…pdf`), Metodología; link back `../`.
  - `test_home_skips_report_without_editions` (Review Focus 3): a second report folder with a valid `config.yaml` and no `editions.json` → one card only.
  - `test_description_rejects_digits`: `description_es` with «desde 1999» → `ValueError` naming the field.
  - `test_internal_links_resolve` (Review Focus 1): every relative `href`/`src` in every `.html` under the temp `site/` (pages and editions, `#` and `https://` excluded) points to an existing file or folder with `index.html`.
  - `test_pages_fit_phone` (Review Focus 5, browser): home and editions page at 360 and 390 px → `scroll_width` ≤ width; editions page thumbnail not displayed at 390; all buttons of a card the same height; desktop (1200) home buttons the same width and their bottom equal to the thumbnail's bottom (± 1 px).
- [ ] **Step 2:** `uv run pytest -q tests/test_site_pages.py tests/test_config.py` → FAIL.
- [ ] **Step 3:** Implement from the approved mock-ups (copy their CSS into `site.css`).
- [ ] **Step 4:** Same command → PASS; full suite green.
- [ ] **Step 5:** Commit `feat: home page and editions page`.

### Task 4: Commands

**Files:** Modify `factory/cli.py`, `tests/test_cli.py`

**Interfaces:**
- `factory edition --report <id> --edition AAAAMM --published YYYY-MM-DD [--site-url URL]` → `prepare_edition`; exit 0, 1 (not ready, already exists, other errors, message on stderr), 3 (`PremiseBroken`); prints the edition folder and each warning as `Aviso: …`.
- `factory pages` → `write_site_pages`; exit 0, prints the written paths.
- [ ] **Step 1: Tests:** `test_edition_command_refuses_existing` (exit 1, message contains «ya existe»), `test_edition_command_premise_broken_exit_3` (reference table broken as in `test_fixed_texts`), `test_pages_command` (exit 0, `site/index.html` written).
- [ ] **Step 2:** FAIL. **Step 3:** Implement. **Step 4:** PASS, full suite green.
- [ ] **Step 5:** Commit `feat: factory edition and factory pages commands`.

### Task 5: Docs and check

**Files:** Modify `README.md` (site layout, both commands, who runs them), `CHANGELOG.md`, `docs/superpowers/specs/2026-12-26-report-outputs-design.md` (§11.4 note: PDF links superseded by the 30 Dec spec).

- [ ] **Step 1:** Write the docs.
- [ ] **Step 2:** `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` → all green.
- [ ] **Step 3:** In a temporary folder, prepare 202611 with `--published 2027-01-08`, screenshot the home and editions pages at 1200 and 390 px and send them to Marc with the dashboard opened from the home.
- [ ] **Step 4:** Commit `docs: editions, archive and home page`.
