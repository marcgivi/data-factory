# Report style guide

Rules for every report of the Factory. The "standard" template
(`reports/_shared/templates/standard/`) applies them; a report may leave the template when its
content needs it (for example a long narrative analysis), but never the mandatory minimums.

## Mandatory minimums (every output)

- The shared disclaimer, `reports/_shared/disclaimer.md`, in the third person, with the © year of
  the edition's publication date.
- Sources of every figure, including the sources cited by the monthly commentary.
- The data cut-off: "Datos hasta <mes> de <año>".
- A Methodology page: definitions, every calculation, rounding rules, derived figures of the edition
  and the latest quality-check summary.
- Access to past editions.
- No hand-typed figures: every number comes from the curated data, the derived facts computed in
  code, or the approved monthly commentary (checked by the evaluator, with a source for anything
  outside the data).

## Look

- Fonts: Barlow (text) and Barlow Condensed (titles and big numbers), self-hosted, SIL Open Font
  Licence.
- Colours: euro area `#0f5c86`, Spain `#b31b28`, ECB rates `#c07d18`, Euribor `#14171a`, other
  countries `#a9c3d2`, a second compared country `#2f7d4f`; text `#14171a`, secondary text
  `#5f656b`, cards `#f6f7f8`, lines `#e1e4e7`. A colour always means the same series.
- Simple and clear charts: few series per chart, one y axis, labelled units, no decoration. On
  desktop, each line ends in a label with its latest value; on phones those values move to chips
  above the chart.
- Highlight only what the text talks about (Spain in red, the euro area in blue, the largest value
  in a bar chart).

## Numbers and words

- Spanish formats: decimal comma, dot for thousands, no space before `%` (3,7%, not 3,7 %: Marc's decision of 1 Jan 2027; also on chart axes, line-end labels and bar values), the minus sign
  `−`, "puntos" for differences between rates.
- Inflation with 1 decimal, ECB rates with 2, Euribor with 3. Differences are computed from
  unrounded values and rounded at the end; halves round up.
- Dates in words ("noviembre de 2026"). Countries by their Spanish name.
- A fixed sentence must stay true in every future month: its figures are computed and its claims
  are checked in code; when a claim stops holding, the edition stops and Marc is notified.
- Name the index used (IPCA) and explain any difference with what readers see elsewhere (e.g. the
  INE's CPI).

## Phones (≤ 600 px)

- One column; KPI cards in a 2 × 2 grid; text columns stacked.
- Period presets in one row and a single range slider with two handles.
- Line values in chips above the chart; short labels in bar charts.
- Nothing may scroll sideways (tested at 390 px).

## Paper (PDF report and one-pager)

- Same templates, no controls, laid out at the A4 printable width (10 mm margins).
- Charts and text blocks are never split across pages; the methodology starts on a new page.
- The one-pager fits on one A4 page: title, edition, KPIs, the main chart and the month commentary.
