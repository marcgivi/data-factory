# GitHub Actions: data, checks, publication — design

TAREA-36 (plan v1 Task 12). Approved by Marc in conversation on 31 Dec 2026. Builds on the spec of
30 Dec (`2026-12-30-editions-and-home-design.md`) and on the decisions recorded in Notion on
TAREA-36 and TAREA-69.

## Intent

The Factory runs by itself on GitHub: it downloads the data every month, tells Marc at once when
something needs him, and publishes an edition on the website only after Marc approves its
commentary. The first real use is the publication of the November 2026 edition, in the first half
of January 2027, before the December data arrive (around 20 January).

## Goals

- Data runs on days 20 and 27 of every month, with a trace of every run, even when nothing changed.
- After each data run, a check that the next edition can be rendered (fixed sentences still true),
  and a note of which edition is ready for its commentary.
- Notices that reach Marc the same day: a GitHub issue (GitHub emails him), and a summary at the top
  of the monthly commentary chat in the Claude app (that part is built in TAREA-69).
- Publication of an edition on request, after Marc's approval, with the Madrid date of that day, and
  upload of `site/` to GitHub Pages.
- Link previews on LinkedIn and other sites (Open Graph tags) for every edition, the latest-edition
  address, the editions page and the home page.

## Non-goals

- Writing the commentary and the approval chat (TAREA-69) and the reviewer of the filled-in text
  (TAREA-68).
- Docker (TAREA-70).
- Re-publishing or correcting a published edition.

## Anti-goals

- Anything published without Marc's approval in the Claude app chat.
- A failure nobody hears about.
- A half-written commit of `data/` or `site/` on `main`.

## Decisions from Marc (31 Dec 2026)

- **Notices:** option A — a GitHub issue (email) right away, plus a summary in the monthly commentary
  chat — on condition that the commentary is approved from a chat in the Claude app (recorded in
  TAREA-69).
- **Link previews:** yes, before November is published (published editions never change).

## Approaches considered

1. **GitHub Actions workflows; publication started by Claude after Marc's approval** (chosen). The
   data and the site live in GitHub, so the work runs there; Claude only starts the publication
   (a `workflow_dispatch` through the GitHub API) once Marc writes «aprobado» in the chat.
2. Publication triggered by merging the commentary into `main`: an edit of a commentary on `main`
   for any other reason would publish; and November has no commentary pull request to merge.
3. Everything from Claude scheduled tasks, nothing in GitHub: the data runs would depend on chat
   sessions, with no trace in the repository when they fail.

## Workflows (`.github/workflows/`)

- **`data.yml`** — `schedule: "17 6 20,27 * *"` (06:17 UTC) and `workflow_dispatch`. One run at a
  time (`concurrency: data`). For every report: `factory data`, then `factory status` (below).
  Commits `data/` (always, at least `data/runs/last_run.json`) and pushes to `main`. Opens or
  updates an issue for: data run blocked (exit 1), source unavailable (exit 2), fixed sentence no
  longer true (exit 3 of the render check), render check failed (exit 1).
- **`publish.yml`** — `workflow_dispatch` with inputs `report` and `edition`. One publication at a
  time (`concurrency: site`, never cancelled). Runs
  `factory edition --published <today in Europe/Madrid>`, commits `site/`, pushes, uploads `site/`
  as the Pages artifact and deploys it. On failure: an issue; nothing is committed.
- **`deploy.yml`** — on `push` to `main` touching `site/**` (and `workflow_dispatch`): uploads and
  deploys `site/` (for changes made by hand, e.g. `factory pages` after a template change). Commits
  made by the workflows themselves do not trigger it (GitHub's rule), so a publication deploys once.
- Commits by the workflows are signed «Fábrica (GitHub Actions)», so automatic changes are told
  apart from Marc's.
- Issues carry the label `aviso-fabrica`; an open issue of the same kind and report gets a comment
  instead of a duplicate. The body has the end of the command output and the link to the run.

## New command: `factory status --report <id>`

- Finds the **pending edition**: with published editions, the month right after the latest
  published one, once its required series are complete (no month is ever skipped); with none
  published, the latest complete month. Writes `data/runs/pending_edition.json`
  (`[{"report", "edition", "commentary": true|false}]`, one entry per report with a pending
  edition; `[]` when none).
- Renders that edition into a temporary folder as a check (nothing is kept): exit 3 when a fixed
  sentence no longer matches the data, 1 on any other render error, 0 otherwise.

## Link previews (Open Graph)

- New image per edition, `imagen-enlace-AAAAMM.png`, 1200 × 627 (LinkedIn's link-preview format):
  title, edition month and the four KPI cards. Design to be approved by Marc with a mock-up before it
  is built (it is frozen into every edition).
- Tags `og:title`, `og:description`, `og:image` (+ width, height, alt), `og:url`, `og:type`,
  `twitter:card` in: each edition's dashboard (its own image), `ultima/index.html` (the latest
  edition's image, url `/ultima/`), the editions page and the home page (the latest image).
  `og:description` is the edition's short text (plain), or the report description.
- Absolute URLs from `site.yaml`; without a site address no tags are written.

## Left to the builder

Script layout of the workflows, the issue helper (a small script or `gh` commands), how the push
retries if `main` moved, the exact KPI layout within the approved mock-up.
