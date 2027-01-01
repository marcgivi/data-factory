# Monthly commentary task Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Give the monthly commentary chat in the Claude app what it needs: a `factory preview` command that shows an edition exactly as it will be published (filled text, screenshots, images) with a fingerprint to check an approval, plus the run's instructions and the reviewer's prompt.

**Architecture:** `factory/preview.py` renders an edition with the existing `render_report` into `build/preview/<report>/<AAAAMM>/` and adds `comentario.md`, PNGs and `huella.json`; `--compare` tells whether what Marc saw is still what would be published (exit 4 when not). The run itself is written as instructions in `docs/comentario-mensual.md` and `docs/comentario-revisor.md`; the scheduled task that follows them is created after the merge.

**Tech Stack:** Python 3.12, uv, Playwright (headless Chromium), pypdfium2 + Pillow (PDF pages to PNG), pytest, ruff (line length 100).

**Spec:** `docs/superpowers/specs/2027-01-01-monthly-commentary-task-design.md` (approved by Marc on 1 Jan 2027).

## Global Constraints

- The preview never writes into `site/` or `data/`; only into `build/preview/<report>/<AAAAMM>/` (git-ignored by `build/`).
- Dashboard screenshots: full page, 1440 px wide (computer) and 390 px wide (phone), device scale 1.
- «aprobado» approves only what was shown: the fingerprint covers the filled commentary text and the edition's chart data.
- CLI exit codes: 0 ok, 1 error, 2 source unavailable, 3 fixed sentence no longer true; new: 4 = «what was shown has changed».
- `--sin-comentario` only after Marc asks and confirms twice (README rule of 30 Dec 2026).
- Instructions for Claude and the reviewer are in Spanish; code, tests and README in English.
- Commits authored by Marc with `Co-authored-by: Claude <noreply@anthropic.com>`.

## Review Focus

1. Data revised between the preview and «aprobado» (a data run on day 27) → `--compare` exits 4 and names «datos» → Task 1 `test_compare_detects_data_change`.
2. Commentary edited in another run's chat → `--compare` exits 4 and names «comentario» → Task 1 `test_compare_detects_commentary_change`.
3. Preview run twice, the second time with fewer PDF pages or other files → nothing stale is left from the first → Task 2 `test_preview_clears_old_files`.
4. An edition with no commentary yet → the preview still works and `comentario.md` says it is pending → Task 1 `test_preview_without_commentary`.
5. An edition whose required data are incomplete → clear error, exit 1, nothing half-written → Task 1 `test_preview_incomplete_month`.

---

### Task 1: `factory preview` — filled text, fingerprint, compare

**Files:**
- Modify: `factory/page.py` (Page gets `commentary`), `reports/tipos-inflacion-europa/report.py` (sets it), `factory/cli.py`
- Create: `factory/preview.py`
- Test: `tests/test_preview.py`

**Interfaces:**
- Consumes: `render_report(report_id, edition, out_dir, published, root)` and `build(...)`, `page_data(page)` from `factory/render.py`; `Commentary` from `factory/commentary.py`.
- Produces:
  - `Page.commentary: Commentary | None = None` — the commentary with every marker filled (set by each report's `build_page`).
  - `PREVIEW_DIR = Path("build") / "preview"`
  - `preview_dir(root: Path, report_id: str, edition: str) -> Path`
  - `commentary_markdown(page: Page) -> str`
  - `fingerprint(page: Page) -> dict` → `{"report", "edition", "commentary": <sha256 hex of commentary_markdown>, "data": <sha256 hex of page_data(page) as JSON with sort_keys>}`
  - `compare(old: dict, new: dict) -> list[str]` → the names that changed, among `"comentario"` and `"datos"` (empty when equal).
  - `make_preview(root: Path, report_id: str, edition: str, published: date) -> Path` → the preview folder (images are added in Task 2).
  - CLI `factory preview --report R --edition AAAAMM [--compare FILE]`; `EXIT_CHANGED = 4`.

- [ ] **Step 1: Write the failing tests** in `tests/test_preview.py` (use `copy_root` from `conftest.py`, `REPORT`, edition `202611`, published `date(2027, 1, 8)`):
  - `test_preview_writes_commentary_and_fingerprint`: folder is `build/preview/tipos-inflacion-europa/202611/`; `comentario.md` has no `{{`, contains `La inflación de la zona euro bajó al **3,7`, the section titles `Los precios`, `Lo que viene`, `España`, a section listing each `fuente` figure with its URL (`17 de diciembre` and `https://www.bde.es/`), and the sources; `huella.json` has keys `report, edition, commentary, data` (64-hex strings).
  - `test_preview_never_touches_site_or_data`: snapshot of every path and mtime under `site/` and `data/` is identical before and after.
  - `test_compare_detects_commentary_change`: preview, copy `huella.json` aside, change one word of `month_blocks[0].text` in `commentary/202611.yaml`, run `main(["preview", ..., "--compare", <copy>])` → exit 4, stderr contains `comentario`; same command with the file unchanged → exit 0.
  - `test_compare_detects_data_change`: as above but change the November value of one series in `data/curated/<report>/` (the mart that feeds a chart) → exit 4, stderr contains `datos`.
  - `test_compare_reads_before_overwriting`: `--compare` given the `huella.json` inside the preview folder itself still compares against its old content (exit 4 after a change).
  - `test_preview_without_commentary`: delete `commentary/202611.yaml` → exit 0, `comentario.md` contains `Sin comentario todavía`.
  - `test_preview_incomplete_month`: edition `202612` (data incomplete) → exit 1, stderr names the missing series, no `build/preview/.../202612` folder.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/test_preview.py`
Expected: FAIL (ImportError / unknown command `preview`).

- [ ] **Step 3: Implement**
  - `Page.commentary` field; `report.py` `build_page` sets `page.commentary = commentary` after `filled(...)` (None when there is none).
  - `commentary_markdown`: `# <title> · <edition_label>`, then `## Texto corto`, `## <month_headline>` with `### <title>` + text per month block, `## <countries_headline>` likewise, `## Notas de las cifras clave` (kpi_notes), `## Cifras de fuentes oficiales` (`- <text> — <url> (<key>)` per figure), `## Fuentes` (`- <name> — <url>`). Markdown bold kept as written. Without commentary: the title line and `Sin comentario todavía.`
  - `make_preview`: render into a sibling temp folder, then replace the preview folder (so a failed render leaves the old preview intact and no half-written one); write `comentario.md` and `huella.json` (UTF-8, indent 2).
  - CLI `run_preview(report, edition, root, compare_file)`: published = today (Europe/Madrid); read the compare file **before** rendering; print the folder, the contents of `avisos.json` (one line each, prefixed `Aviso:`) and, with `--compare`, either `Sin cambios respecto a lo que se enseñó` (exit 0) or `Ha cambiado: <names>` on stderr (exit 4). Errors as in `run_edition` (exit 1, 3 for PremiseBroken).

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q tests/test_preview.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat: factory preview (filled commentary and fingerprint)`

### Task 2: Preview images

**Files:**
- Modify: `factory/pdf.py`, `factory/preview.py`, `pyproject.toml` / `uv.lock` (add `pypdfium2`, `pillow`)
- Test: `tests/test_preview.py`

**Interfaces:**
- Consumes: `make_preview` (Task 1), `_open`/`_load` in `factory/pdf.py`.
- Produces:
  - `screenshot_full_page(html_path: Path, png_path: Path, width: int) -> Path` in `factory/pdf.py`.
  - `pdf_to_pngs(pdf_path: Path, stem: str, out_dir: Path, scale: float = 2.0) -> list[Path]` in `factory/pdf.py` → `<stem>-1.png`, `<stem>-2.png`, …
  - Preview folder also holds `dashboard-ordenador.png` (1440), `dashboard-movil.png` (390), `informe-<n>.png` (one per PDF page), `onepager.png` (its first page), `imagen-movil.png`, `imagen-enlace.png` (from the render).

- [ ] **Step 1: Write the failing tests**
  - `test_preview_images`: the files above exist; PNG widths read from the header: `dashboard-ordenador.png` 1440, `dashboard-movil.png` 390, `imagen-movil.png` 1080, `imagen-enlace.png` 1200; `dashboard-ordenador.png` is taller than 1000 px (full page); number of `informe-*.png` equals `pdf_pages(informe.pdf)`.
  - `test_preview_clears_old_files`: put `informe-9.png` and `viejo.txt` in the preview folder, run the preview again → both gone.

- [ ] **Step 2: Run them to verify they fail**

Run: `uv run pytest -q tests/test_preview.py -k "images or clears"`
Expected: FAIL (files missing / old files still there).

- [ ] **Step 3: Implement** — `uv add pypdfium2 pillow`; `screenshot_full_page` sets the viewport width, loads with `_load` (waits for the charts) and takes `full_page=True`; `pdf_to_pngs` renders each page with pypdfium2 at `scale` and saves with Pillow; `make_preview` calls them inside its temp folder before the swap.

- [ ] **Step 4: Run the tests to verify they pass**

Run: `uv run pytest -q tests/test_preview.py`
Expected: PASS

- [ ] **Step 5: Commit** — `feat: preview images (dashboard on computer and phone, PDF pages, one-pager)`

### Task 3: Instructions for the run and the reviewer, docs

**Files:**
- Create: `docs/comentario-mensual.md`, `docs/comentario-revisor.md`
- Modify: `README.md` (section «Monthly commentary»), `CHANGELOG.md`
- Test: `tests/test_commentary_docs.py`

**Interfaces:**
- Consumes: CLI `factory preview` and its exit codes (Task 1), `data/runs/pending_edition.json`, label `aviso-fabrica`, workflows `publish.yml` / `deploy.yml`.
- Produces: the two instruction files the scheduled task follows (its prompt is written after the merge, see "After the merge").

- [ ] **Step 1: Write the failing test** `test_commentary_docs_cover_the_rules`: `docs/comentario-mensual.md` contains `pending_edition.json`, `aviso-fabrica`, `nada pendiente este mes`, `factory preview`, `--compare`, `comentario-revisor.md`, `«aprobado»`, `comentario/`, `publish.yml`, `deploy.yml`, `/ultima/`, `--sin-comentario`, `report-style-guide.md`; `docs/comentario-revisor.md` contains `comentario.md`, `facts`, `fuente` and `enlace`.

- [ ] **Step 2: Run it to verify it fails**

Run: `uv run pytest -q tests/test_commentary_docs.py`
Expected: FAIL (files missing).

- [ ] **Step 3: Write the two files** (Spanish, instructions to Claude), following spec §«One run» steps 1-8 and §«If Marc does not answer» exactly:
  - `comentario-mensual.md`: setup (repo attached with push access, `uv sync --frozen`, Chromium), the 8 steps, where to find an earlier run's open pull request (`comentario/<report>-AAAAMM`), how to show Marc (one message with notices, filled text, `fuente` figures with links, review findings, data warnings; then the images as files, computer screenshot first), the «aprobado» check (`factory preview --compare <huella shown>`; exit 4 → show again, never publish), the merge procedure (PR via REST, wait for check «test», merge), dispatch and follow `publish.yml`, recovery (`publish.yml` again if nothing was saved, else `deploy.yml`), final links, and the rules (only Marc's own «aprobado»; `--sin-comentario` only after his request and a double confirmation; every run ends with its state written).
  - `comentario-revisor.md`: the reviewer reads `comentario.md` with the figures in place against `facts.json`, the charts' data and the report's methodology; opens every `fuente` link and checks it says what the figure says; flags wording that does not match a figure (e.g. «bajó» next to a rise), anything later than what the edition and its sources cover, and fixed sentences no longer true; answers with a list: «Corregir» (clear errors, with the fix) and «Para Marc» (judgement calls).
  - README «Monthly commentary» section (what the chat does, `factory preview`, exit 4) and CHANGELOG line.

- [ ] **Step 4: Run it to verify it passes**

Run: `uv run pytest -q tests/test_commentary_docs.py`
Expected: PASS

- [ ] **Step 5: Commit** — `docs: monthly commentary run and reviewer instructions`

## Final checks

Run: `uv run ruff check . && uv run ruff format --check . && uv run pytest -q`
Expected: all pass.

Run: `uv run factory preview --report tipos-inflacion-europa --edition 202611`
Expected: exit 0; folder `build/preview/tipos-inflacion-europa/202611/` with `comentario.md`, `huella.json` and the PNGs; look at `dashboard-ordenador.png` and `dashboard-movil.png` (commentary blocks visible).

## After the merge (with Marc's go-ahead already given on 1 Jan 2027)

1. Create the scheduled task «Comentario mensual de la Fábrica»: `CRON_TZ=Europe/Madrid 43 8 21,28 * *`, push notification, prompt in Spanish: attach `marcgivi/data-factory` with push access, clone it, `uv sync --frozen`, install Chromium, then follow `docs/comentario-mensual.md` step by step.
2. Start one run by hand for the November 2026 edition.
3. Update TAREA-68 and TAREA-69 in Notion (read «Notas» first and keep them).
