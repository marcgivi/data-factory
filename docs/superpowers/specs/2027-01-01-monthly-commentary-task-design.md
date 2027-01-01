# Monthly commentary task in the Claude app — design

TAREA-69 (plan v1 Task 13) and TAREA-68 (plan v1 Task 11, the commentary review). Short design,
agreed with Marc in conversation on 1 Jan 2027. Builds on the decisions recorded in Notion on
TAREA-69 (23 and 30 Dec 2026), spec 2026-12-26 §9 and §11.2-11.3, and spec 2026-12-31 (GitHub
Actions).

## Intent

Marc reviews and approves each monthly commentary in a separate, recurring chat in the Claude app,
«Comentario mensual de la Fábrica», built like his «Weekly de proyectos IA»: one scheduled task,
one run per firing, past runs in the «Ejecuciones» panel. Marc never needs to open GitHub. The first
use is the November 2026 edition: its run is started by hand as soon as the task exists, so the
November review already happens in that chat, not in this one.

## Goals

- Every month the chat shows Marc the pending edition: the commentary with the figures filled in,
  and images of the PDF pages, the one-pager, the phone image and the link image.
- Before Marc sees it, a second Claude that did not write the commentary reads it, with the figures
  in place, against the data and the official sources, and what does not fit is fixed or listed.
- Marc asks for changes in the chat; after his «aprobado», the commentary is saved in GitHub (a
  merged pull request, so there is a record) and the edition is published and followed to the end.

## Non-goals

- No program that checks figures against the data: the markers already make a typed figure
  impossible (spec 2026-12-26 §11.1). Marc chose the second Claude plus the source links (1 Jan).
- No approval in GitHub; no publication without Marc's «aprobado».
- No LinkedIn post text (Marc shares the `/ultima/` link himself).

## Anti-goals

- An edition published with a commentary Marc did not see as it will be published.
- A figure from a press release without a working official link.
- A chat that fires and then stalls silently: every run ends with a clear state.

## Approaches

1. **One scheduled task; the instructions live in the repo (picked).** The task's own prompt is
   short: attach and clone `marcgivi/data-factory`, then follow `docs/comentario-mensual.md`. The
   steps are versioned with the code and change through a pull request, without editing the task.
2. One scheduled task with all the steps in its prompt. Simpler to create, but every change means
   editing the task, and the steps are not versioned with the code they call.
3. Approval in GitHub pull requests. Rejected by Marc on 30 Dec 2026.

Review: second Claude plus official links (picked by Marc) versus also a figure-checking program
(not needed, see Non-goals).

## Design

### The scheduled task

- Name «Comentario mensual de la Fábrica»; days 21 and 28 at 08:43 Madrid time
  (`CRON_TZ=Europe/Madrid 43 8 21,28 * *`), after the data runs of days 20 and 27 (07:17 Madrid);
  push notification to Marc's phone, as the Weekly.
- Prompt: Spanish, short; attach the repo with push access, clone it, `uv sync`, install Chromium
  for Playwright, then follow `docs/comentario-mensual.md` step by step.
- Created after this branch is merged; then one run is started by hand for November 2026.

### One run (`docs/comentario-mensual.md`)

1. **State.** Read `data/runs/pending_edition.json`, `data/runs/last_run.json` and the open issues
   labelled `aviso-fabrica`. Open notices go first in the chat, in plain words. With no pending
   edition: one line («nada pendiente este mes») and the run ends.
2. **Commentary.** If `commentary/AAAAMM.yaml` of the pending edition exists on `main` (November
   2026) or in an open pull request from an earlier run, it is the starting point and is not
   rewritten. Otherwise Claude writes it following `docs/report-style-guide.md` and the structure
   and tone of `202611.yaml`: every figure a `{{dato:…}}` marker, or a `{{fuente:…}}` figure with
   its official link; a revised figure outside what was expected gets the press release that explains
   it, or a clear line saying none was found (decision of 23 Dec). Fixed sentences that stopped being
   true get new wording proposed for Marc.
3. **Preview.** A new command `factory preview --report R --edition AAAAMM` renders the edition
   into `build/preview/<report>/AAAAMM/` (never into `site/`) and adds what the chat needs:
   `comentario.md` (every commentary text with the figures filled in, in page order, and the list of
   `fuente` figures with their links), one PNG per page of the PDF report, and the PNGs of the
   one-pager, the phone image and the link image. The one-pager must fit without its fallback
   (spec §11.3); if not, Claude shortens the text and renders again.
4. **Review.** A fresh subagent (most capable model), with no part in writing the text, reads
   `comentario.md` against the edition's facts file and the data, opens every `fuente` link and
   checks that it says what the figure says, and checks that no text talks about something later
   than what the edition and its sources cover. Prompt: `docs/comentario-revisor.md`. Claude fixes
   what is clearly wrong and lists anything else for Marc.
5. **Show Marc.** One message: notices, the filled text, the `fuente` figures with links, the
   review findings and the data warnings; then the images as files.
6. **Changes.** Marc's changes are applied, the preview and the review of the changed parts run
   again, and Marc sees the result.
7. **«aprobado».** Only Marc's own word in the chat counts.
   - If the commentary changed or is new: branch `comentario/<report>-AAAAMM`, pull request, wait
     for the check «test», merge (REST API, as in this project).
   - Then start `publish.yml` (report, edition) and follow it to the end. If it fails or is cut by
     its time limit: if the edition was not saved to `main`, start `publish.yml` again; if it was,
     start only `deploy.yml` (the notice says which).
   - End with the `/ultima/` link and the home page link.
8. **Rules.** `--sin-comentario` is never used unless Marc asks for it, and then only after a
   double confirmation. Nothing is published without «aprobado». If Marc does not answer, the run
   leaves its state written in the chat (and the pull request open, if any); the next run (day 28,
   or the next month) starts from it.

### Code in this branch

- `factory preview` (CLI + `factory/preview.py`) with tests: files produced, filled text with no
  marker left, one PNG per PDF page, nothing written to `site/`.
- `docs/comentario-mensual.md` (the steps above, in Spanish, as instructions for Claude) and
  `docs/comentario-revisor.md` (the reviewer's prompt).
- README (section «Monthly commentary») and CHANGELOG.

## Left to the builder

How PDF pages become PNGs (Playwright or pdftoppm), the exact layout of `comentario.md`, image
widths, and the wording of the two instruction files within the rules above.
