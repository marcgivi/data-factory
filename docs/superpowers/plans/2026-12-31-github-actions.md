# GitHub Actions Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** The Factory runs by itself on GitHub: data runs on days 20 and 27 with checks and notices, publication of an edition on request after Marc's approval, deployment to GitHub Pages, and link previews for every edition.

**Architecture:** Three workflows (`data.yml`, `publish.yml`, `deploy.yml`) call the existing CLI plus a new `factory status` (pending edition + render check) and a small notices module that opens or comments GitHub issues. Editions gain a 1200 × 627 link image and Open Graph tags.

**Tech Stack:** GitHub Actions (`actions/checkout@v7`, `astral-sh/setup-uv@v10.4.2`, `actions/cache@v6`, `actions/upload-pages-artifact@v5`, `actions/deploy-pages@v5`), `gh` CLI on the runner, Python 3.12, Jinja2, Playwright, pytest; `actionlint-py` (dev) to lint the workflows.

**Spec:** `docs/superpowers/specs/2026-12-31-github-actions-design.md` (Notion: «Diseño T1.15: GitHub Actions»).

## Global Constraints

- Data cron exactly `"17 6 20,27 * *"`; publication only through `workflow_dispatch` (inputs `report`, `edition`).
- `--published` = today's date in `Europe/Madrid` at run time.
- Concurrency groups: `data` (data runs) and `site` (publish and deploy), `cancel-in-progress: false`.
- Workflow commits signed `Fábrica (GitHub Actions) <41898282+github-actions[bot]@users.noreply.github.com>`.
- Issues: label `aviso-fabrica`; one open issue per kind and report (later events comment on it).
- Nothing is committed to `main` when a publication fails; `data/runs/last_run.json` is committed after every data run.
- Link image `imagen-enlace-AAAAMM.png`, 1200 × 627; its design is approved by Marc with a mock-up before Task 3 builds it.
- Commits on this branch authored by Marc with `Co-authored-by: Claude` (`bash .superpowers/commit.sh`).

## Review Focus

1. A month is never skipped: with 202611 published and data complete for 202612 and 202701, the pending edition is 202612 → Task 1 `test_pending_never_skips_a_month`.
2. `main` moved during a run (Marc merged something): the workflow's push rebases and retries instead of failing or losing the data commit → Task 2 `test_push_retries_with_rebase` (the shared push script).
3. A failure that repeats on day 20 and day 27 does not open two issues → Task 2 `test_notice_comments_on_open_issue`.
4. A publication requested for an edition that cannot be published (already published, no commentary, data incomplete) leaves `main` and Pages untouched and opens an issue → Task 2 `test_publish_commits_only_after_success`.
5. A run with no new data still leaves its trace (`last_run.json` committed) and does not fail on an empty commit → Task 2 `test_data_commit_never_fails_when_empty`.

---

### Task 1: `factory status` — pending edition and render check

**Files:** Create `factory/status.py`, `tests/test_status.py`; modify `factory/cli.py`.

**Interfaces:**
- Consumes: `check_required(root, report_id, edition)`, `read_editions(root, report_id)`, `render_report(...)`, `load_commentary(report_dir, edition)`.
- Produces:
  - `pending_edition(root: Path, report_id: str) -> str | None` — with published editions: the month right after the latest published one, if its required series are complete (so no month is skipped); with none published: the latest month whose required series are complete; else `None`.
  - `render_check(root: Path, report_id: str, edition: str) -> None` — renders into a temporary folder that is always removed; raises what `render_report` raises (`PremiseBroken`, `ValueError`, …).
  - `write_pending(root: Path, entries: list[dict]) -> Path` → `data/runs/pending_edition.json`, entries `{"report", "edition", "commentary": bool}`.
  - CLI `factory status --report <id>`: writes/updates that report's entry (removes it when nothing is pending), runs the render check; exit 0 ok or nothing pending, 3 `PremiseBroken`, 1 other errors (message on stderr).
- [ ] **Step 1: Tests** (temp roots from `tests/conftest.py::copy_root`; staging trimmed or extended with copied rows of the last month relabelled as later months):
  - `test_pending_first_edition` (nothing published, data to 2026-11) → `"202611"`.
  - `test_pending_none_when_up_to_date` (`site_root` fixture: 202611 published, data to 2026-11) → `None`.
  - `test_pending_never_skips_a_month` (202611 published; staging extended to 2026-12 and 2027-01) → `"202612"`.
  - `test_pending_waits_for_complete_month` (202611 published; 2026-12 present except `estat_hicp_headline_mt`) → `None`.
  - `test_status_writes_pending_json` (CLI, nothing published) → file `[{"report": "tipos-inflacion-europa", "edition": "202611", "commentary": true}]`, exit 0; with `site_root` → `[]`.
  - `test_status_exit_3_on_broken_premise` (reference table without its last row, as in `tests/test_cli_site.py`) → exit 3, no folder left in the temp dir used by the check.
- [ ] **Step 2:** `uv run pytest -q tests/test_status.py` → FAIL. **Step 3:** implement. **Step 4:** PASS, full suite green.
- [ ] **Step 5:** Commit `feat: factory status (pending edition and render check)`.

### Task 2: Workflows, notices and push helper

**Files:** Create `.github/workflows/data.yml`, `publish.yml`, `deploy.yml`, `factory/notices.py`, `scripts/push.sh`, `tests/test_workflows.py`, `tests/test_notices.py`; modify `pyproject.toml` (dev `actionlint-py`).

**Interfaces:**
- `factory/notices.py`:
  - `notice_title(kind: str, report: str) -> str` → `"[Fábrica] <kind> · <report>"` with kinds `datos-bloqueados`, `fuente-no-disponible`, `texto-fijo`, `render-fallido`, `publicacion-fallida`.
  - `decide(existing: list[dict], title: str) -> tuple[str, int | None]` → `("comment", number)` if an open issue has that title, else `("create", None)`.
  - `main(argv)`: `python -m factory.notices --kind K --report R --log FILE --run-url URL` → reads open issues with label `aviso-fabrica` via `gh issue list --json number,title`, then `gh issue create --label aviso-fabrica` or `gh issue comment`; body = run link + last 60 lines of the log in a code block.
- `scripts/push.sh <message> <paths…>`: sets the bot identity, `git add` the paths, commits only if something is staged, then up to 5 times `git pull --rebase origin main && git push origin HEAD:main`; exits non-zero after 5 failures.
- `data.yml`: permissions `contents: write`, `issues: write`; steps: checkout, uv, Playwright cache + install, for each `reports/*/config.yaml`: `factory data` (on exit 1/2 → notice), `factory status` (on exit 3/1 → notice); then `scripts/push.sh "data: run <date>" data/` with `if: always()`.
- `publish.yml`: inputs `report`, `edition`; permissions `contents: write`, `issues: write`, `pages: write`, `id-token: write`; environment `github-pages`; steps: `factory edition --report … --edition … --published "$(TZ=Europe/Madrid date +%F)"`, then (only on success) `scripts/push.sh "site: publish <report> <edition>" site/ data/runs/`, `actions/upload-pages-artifact@v5` (`path: site`), `actions/deploy-pages@v5`; on failure → notice `publicacion-fallida`.
- `deploy.yml`: on push to `main` with `paths: ["site/**"]` and `workflow_dispatch`; upload + deploy.
- [ ] **Step 1: Tests:**
  - `test_workflows_lint`: `actionlint` on the three files → exit 0.
  - `test_data_schedule_and_concurrency`: cron `17 6 20,27 * *`, `workflow_dispatch` present, concurrency group `data`, not cancelled.
  - `test_publish_is_manual_and_serialised`: only `workflow_dispatch` (inputs `report`, `edition`), concurrency `site` not cancelled, `TZ=Europe/Madrid date +%F` in the edition step.
  - `test_publish_commits_only_after_success` (Review Focus 4): the push, upload and deploy steps have no `if: always()`/`failure()`; the notice step has `if: failure()`.
  - `test_deploy_on_site_changes`: push paths `site/**`, concurrency `site`.
  - `test_notice_title` and `test_notice_comments_on_open_issue` (Review Focus 3): `decide([{"number": 7, "title": notice_title("texto-fijo", "r")}], notice_title("texto-fijo", "r")) == ("comment", 7)`; another kind → `("create", None)`.
  - `test_push_retries_with_rebase` (Review Focus 2): in a temp bare remote + two clones, clone B pushes a commit first; `scripts/push.sh` in clone A succeeds and both commits are on the remote `main`.
  - `test_data_commit_never_fails_when_empty` (Review Focus 5): `scripts/push.sh` with nothing changed → exit 0, no new commit.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS, full suite green.
- [ ] **Step 5:** Commit `ci: data, publish and deploy workflows with notices`.

### Task 3: Link image and Open Graph tags

**Files:** Create `reports/_shared/templates/standard/imagen-enlace.html`; modify `factory/render.py` (`OUTPUTS["imagen_enlace"] = "imagen-enlace.png"`, `LINK_SIZE = (1200, 627)`), `dashboard.html` (head tags), `factory/editions.py` (`REDIRECT` with tags), `factory/site_pages.py` + `templates/site/{home,editions}.html` (head tags), tests.

**Interfaces:**
- `og_tags(title: str, description: str, image_url: str, page_url: str) -> str` in `factory/render.py` (escaped `<meta>` lines: `og:title`, `og:description`, `og:image`, `og:image:width` 1200, `og:image:height` 627, `og:image:alt`, `og:url`, `og:type` `article`, `twitter:card` `summary_large_image`); `""` when there is no site address.
- Edition dashboard: title «<title> · <Mes año>», description = short text without HTML (else the report description), image `<site>/<report>/ediciones/AAAAMM/imagen-enlace-AAAAMM.png`, url = the dashboard's absolute URL. `ultima/index.html`: same for the latest edition, url `<site>/<report>/ultima/`. Editions page and home: their own title and URL, the latest edition's link image.
- [ ] **Step 0:** Mock-up of the link image (real November data) sent to Marc; build only after his approval, with his changes.
- [ ] **Step 1: Tests:** `test_link_image_size` (PNG header 1200 × 627, in the edition files: now eight); `test_og_tags_on_edition` (dashboard has the five tags with the absolute URLs above); `test_og_tags_on_latest_and_pages` (`ultima/index.html`, home, editions page); `test_no_og_tags_without_site` (no `og:` when `site.yaml` is absent and no `--site-url`); update `EDITION_FILES`/`FILES` sets in `tests/test_render.py` and `tests/test_editions.py`.
- [ ] **Step 2:** FAIL. **Step 3:** implement. **Step 4:** PASS, full suite green; `test_internal_links_resolve` still green.
- [ ] **Step 5:** Commit `feat: link image and Open Graph tags for every edition`.

### Task 4: Docs and first real run

**Files:** Modify `README.md` (how the Factory runs on GitHub, notices, publication by Claude after approval), `CHANGELOG.md`.

- [ ] **Step 1:** Docs. **Step 2:** `uv run ruff check . && uv run ruff format --check . && uv run pytest -q` → green.
- [ ] **Step 3:** Commit `docs: running on GitHub Actions`.
- [ ] **Step 4 (after merge, with Marc's go-ahead):** start `data.yml` once by hand; check it commits `data/runs/last_run.json` and `pending_edition.json` with 202611, and opens no issue. The first `publish.yml` run is the November publication, after Marc's «aprobado».
