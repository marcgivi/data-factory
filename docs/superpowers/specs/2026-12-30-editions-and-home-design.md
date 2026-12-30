# Editions, archive and home page — design

TAREA-67 (T1.13, plan v1 Task 10) and TAREA-86 (home page). Approved by Marc in conversation on
30 Dec 2026, with the mock-ups `Portada` (home) and `Ediciones` (editions page) of that day.

## Intent

Every monthly edition of a report is kept on the website exactly as it was published, and anyone who
lands on the site understands what the Factory is, how it works, and where each report and its past
editions are. This is the last piece before publishing the November 2026 edition.

## Goals

- Archive each edition in its own folder, with the month in every file name, never rewritten.
- A page per report listing its editions, newest first.
- A home page that explains the project and links to every report.
- A fixed address that always opens the latest edition of a report (to share on LinkedIn).
- One command that prepares an edition from start to end.

## Non-goals

- Uploading the site to GitHub Pages (TAREA-36, plan Task 12).
- Correcting a published edition: if it is ever needed, Marc and Claude decide case by case.
- Search, analytics, cookies, comments.

## Anti-goals

- An old edition that changes after it was published (different data, methodology or code).
- Any figure typed by hand on the home or editions pages.
- Dead links between pages, or links to files on the build machine.

## Approaches considered

1. **Folder per edition with suffixed files, shared versioned assets, redirect for the latest
   edition** (chosen). Old editions never change; the 4.6 MB plotly.js is stored once per version,
   not once per month; the "latest" address costs one tiny page.
2. Copy of the latest edition in a `latest/` folder (the v1 plan's idea): duplicates every file and
   the copy needs other links than the archived one.
3. One `assets/` folder for everything, always the newest: a future plotly or font update would
   silently change how old editions look.

## Site layout (`site/`, committed to the repo)

```
site/
├── index.html                                  home page (portada)
├── assets/<version>/                           fonts + plotly.min.js, one folder per plotly version, never deleted
└── tipos-inflacion-europa/
    ├── index.html                              editions page («Ediciones anteriores»)
    ├── editions.json                           [{edition, label, published}], newest first
    ├── ultima/index.html                       redirect to the latest edition (fixed address)
    └── ediciones/202611/
        ├── dashboard-202611.html
        ├── metodologia-202611.html
        ├── informe-202611.pdf
        ├── onepager-202611.pdf
        ├── imagen-movil-202611.png
        ├── facts-202611.json
        └── avisos-202611.json
```

Folder names are Spanish because they show in the web address (Claude's call). Print-only HTML files
are not archived. `site/*/build/` stays ignored (development renders).

## Rules

- **Immutable editions.** Preparing an edition whose folder already exists stops with an error.
- **Links inside an edition** point to that edition's files: the dashboard's «Metodología» goes to
  `metodologia-AAAAMM.html`, «Descargar en PDF» to `informe-AAAAMM.pdf`, «Ediciones anteriores» to
  the report's editions page. The edition selector opens `../AAAAMM/dashboard-AAAAMM.html`.
- **PDF links** (changes spec T1.12 §11.4): «Metodología» goes to that edition's own methodology,
  `<site>/<report>/ediciones/AAAAMM/metodologia-AAAAMM.html`, so a methodology change never alters
  what an old PDF points to; «Ediciones anteriores» goes to `<site>/<report>/`.
- **Latest edition address:** `<site>/<report>/ultima/` redirects to the latest dashboard. Claude
  reminds Marc to use it when the publication is prepared.
- **Home and editions pages** are rebuilt from `editions.json` and each report's `config.yaml` every
  time an edition is prepared (and by a command that only rebuilds them). Nothing on them is typed by
  hand: the report description comes from `config.yaml` (`description_es`, no digits; the first year
  of the data is filled in from `start`), dates and labels from `editions.json`. The © year is the
  year of the latest publication.

## Pages (as in the approved mock-ups)

- **Home:** title «Fábrica de informes»; subtitle «Análisis mensuales de la economía europea y
  española con datos de fuentes oficiales»; author and link to the code on GitHub; one paragraph on
  what is published; «Cómo se hace» in four steps (datos oficiales — «Se descargan directamente de
  fuentes oficiales (BCE, Eurostat, INE) y se guarda todo el histórico.»; controles de calidad;
  cifras calculadas; comentario revisado — drafted by an AI (Claude), reviewed and approved by the
  author); «Análisis» with one card per report: phone image of the latest edition as thumbnail,
  title, description, «Última edición: <mes de año>», four buttons of equal width aligned with the
  bottom of the thumbnail (Ver el informe, PDF, Metodología, Ediciones anteriores); disclaimer.
  Phone: one column; buttons two by two, same height, centred text.
  The list of sources in step 1 grows when a report uses a new source (BdE when it arrives).
- **Editions page:** link back to the home; report title; «Ediciones publicadas»; one line of text;
  one row per edition, newest first, with a tag «Última» on the newest: thumbnail (desktop only),
  «<Mes> de <año>», «Publicada el <fecha> · datos hasta <mes de año>», four buttons (Ver el informe,
  PDF, Resumen, Metodología); disclaimer.

## Command

`factory edition --report <id> --edition AAAAMM --published YYYY-MM-DD` checks that the edition is
complete (required series up to the month, as the render does), refuses an existing edition, renders
into the edition folder, writes the shared assets if their version is new, updates `editions.json`,
the editions page, the `ultima` redirect and the home page. Exit codes as `render` (0, 1, 3).
`factory pages` rebuilds only the home and editions pages. GitHub Actions runs `factory edition` when
Marc approves the month's commentary (TAREA-36); Claude runs it locally while building and testing.

## Left to the builder

Template and CSS details within the mock-ups; how the shared assets version is named; the redirect
technique (a small HTML page with a refresh and a visible link).
