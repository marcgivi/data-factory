"""Quality checks on the staging data, and the report that summarises them.

Levels: 1 technical, 2 plausibility, 3 revisions, 4 reconciliation. A "fail" blocks publication; a
"warn" does not. Details are in Spanish because they are shown in the reports.
"""

from html import escape
from pathlib import Path

import pandas as pd
import pointblank as pb
import yaml

from factory.models import STAGING_COLUMNS, CheckResult, ReportConfig
from factory.vintages import KEY

GOLDEN_PATH = Path(__file__).resolve().parents[1] / "tests" / "golden_values.yaml"
PLAUSIBILITY_MONTHS = 12  # old extremes, already known, would warn on every run
MONTH = r"^\d{4}-(?:0[1-9]|1[0-2])$"
ROUNDING = 1e-9  # 2.05 - 2.00 is slightly more than 0.05 in floating point
ICONS = {"pass": "🟢", "warn": "🟡", "fail": "🔴"}
LEVELS = {1: "Técnico", 2: "Plausibilidad", 3: "Revisiones", 4: "Conciliación"}


def check_technical(df: pd.DataFrame) -> list[CheckResult]:
    """Level 1. Stops at the first problem that would make the remaining checks meaningless."""

    def result(name: str, problems: dict[str | None, str], ok: str) -> list[CheckResult]:
        if not problems:
            return [CheckResult(1, name, None, "pass", ok)]
        return [CheckResult(1, name, sid, "fail", text) for sid, text in problems.items()]

    missing = [c for c in STAGING_COLUMNS if c not in df.columns]
    text = {None: f"Faltan columnas: {', '.join(missing)}"} if missing else {}
    results = result("columns", text, "Están todas las columnas")
    if missing:
        return results
    if df.empty:
        return [*results, CheckResult(1, "rows", None, "fail", "No hay datos")]

    numeric = pd.api.types.is_float_dtype(df["value"])
    text = {} if numeric else {None: f"La columna value no es numérica ({df['value'].dtype})"}
    results += result("types", text, "Los valores son numéricos")
    dated = df["date"].astype(str).str.match(MONTH)
    text = {} if dated.all() else {None: f"Fechas no válidas: {_some(df.loc[~dated, 'date'])}"}
    results += result("dates", text, "Las fechas son meses válidos")
    if not numeric or not dated.all():
        return results

    empty = df[df["value"].isna()].groupby("series_id")["date"]
    text = {sid: f"Valores vacíos: {_some(dates)}" for sid, dates in empty}
    results += result("empty_values", text, "No hay valores vacíos")
    repeated = df[df.duplicated(KEY)].groupby("series_id")["date"]
    text = {sid: f"Meses repetidos: {_some(dates)}" for sid, dates in repeated}
    results += result("duplicates", text, "No hay meses repetidos")
    text = {}
    for sid, dates in df.groupby("series_id")["date"]:
        expected = pd.period_range(dates.min(), dates.max(), freq="M").astype(str)
        if gaps := sorted(set(expected) - set(dates)):
            text[sid] = f"Faltan meses: {_some(gaps)}"
    return results + result("gaps", text, "No faltan meses intermedios")


def check_completeness(df: pd.DataFrame, cfg: ReportConfig, month: str) -> list[CheckResult]:
    """Level 1. Every series of the config must have data, and should reach ``month``.

    A series without data is an error in the config or at the source, so it blocks. A late month is
    normal at some sources, so it only warns; the edition waits for it.
    """
    last = df.groupby("series_id")["date"].max()
    results = []
    for spec in cfg.series:
        absent = [sid for sid in spec.expanded_ids if sid not in last.index]
        late = [sid for sid in spec.expanded_ids if sid in last.index and last[sid] < month]
        if absent:
            text = f"Sin ningún dato: {_some(absent)}"
            results.append(CheckResult(1, "completeness", spec.series_id, "fail", text))
        if late:
            text = f"Falta {month} en {len(late)} de {len(spec.expanded_ids)}: {_some(late)}"
            results.append(CheckResult(1, "completeness", spec.series_id, "warn", text))
    text = f"Todas las series llegan a {month}"
    return results or [CheckResult(1, "completeness", None, "pass", text)]


def check_plausibility(df: pd.DataFrame, cfg: ReportConfig) -> list[CheckResult]:
    """Level 2. Values and monthly changes outside the limits of the config, last 12 months."""
    last = pd.Period(df["date"].max(), freq="M")
    first = str(last - PLAUSIBILITY_MONTHS + 1)
    results = []
    for spec in cfg.series:
        warnings = []
        for sid, group in df[df["series_id"].isin(spec.expanded_ids)].groupby("series_id"):
            values = group.sort_values("date").set_index("date")["value"]
            jumps = values.diff()
            recent = values.index >= first
            low = -float("inf") if spec.min is None else spec.min
            high = float("inf") if spec.max is None else spec.max
            for date, value in values[recent & ((values < low) | (values > high))].items():
                text = f"{date}: {_es(value)}, fuera del rango previsto"
                warnings.append(CheckResult(2, "bounds", sid, "warn", text))
            if spec.max_monthly_jump is None:
                continue
            for date, jump in jumps[recent & (jumps.abs() > spec.max_monthly_jump)].items():
                text = f"{date}: cambio de {_es(jump)} puntos en un mes"
                warnings.append(CheckResult(2, "jump", sid, "warn", text))
        text = "Valores y cambios mensuales dentro de lo previsto"
        results += warnings or [CheckResult(2, "plausibility", spec.series_id, "pass", text)]
    return results


CONTRIBUTION_IDS = tuple(
    f"estat_contrib_{part}_ea" for part in ("energy", "food", "services", "goods")
)
CONTRIBUTION_TOLERANCE = 0.1


def check_contributions(df: pd.DataFrame) -> list[CheckResult]:
    """Level 2. The four contributions must add up to euro-area headline inflation (± 0.1)."""
    wide = df[df["series_id"].isin((*CONTRIBUTION_IDS, "estat_hicp_headline_ea"))].pivot_table(
        index="date", columns="series_id", values="value"
    )
    if not set(CONTRIBUTION_IDS) <= set(wide.columns) or "estat_hicp_headline_ea" not in wide:
        return [CheckResult(2, "contributions_sum", None, "pass", "Sin contribuciones que sumar")]
    complete = wide.dropna()
    gap = complete[list(CONTRIBUTION_IDS)].sum(axis=1) - complete["estat_hicp_headline_ea"]
    off = gap[gap.abs() > CONTRIBUTION_TOLERANCE + 1e-9]
    if off.empty:
        text = "Las contribuciones suman la inflación de la zona euro"
        return [CheckResult(2, "contributions_sum", None, "pass", text)]
    months = _some([f"{date} ({_es(value)})" for date, value in off.items()])
    text = f"Las contribuciones no suman la inflación: {months}"
    return [CheckResult(2, "contributions_sum", None, "warn", text)]


def check_revisions(revised: pd.DataFrame) -> list[CheckResult]:
    """Level 3. One warning per past value that a source has changed this month."""
    if revised.empty:
        return [CheckResult(3, "revisions", None, "pass", "Las fuentes no han revisado datos")]
    return [
        CheckResult(
            3,
            "revisions",
            row.series_id,
            "warn",
            f"{row.date}: revisado de {_es(row.old_value)} a {_es(row.new_value)}",
        )
        for row in revised.itertuples()
    ]


def check_reconciliation(df: pd.DataFrame, cfg: ReportConfig) -> list[CheckResult]:
    """Level 4. The same figure must match between sources and with what was published."""
    values = df.set_index(KEY)["value"]
    known = set(df["series_id"])
    results = []
    for a, b in cfg.reconcile:
        name = f"{a} / {b}"
        if not {a, b} <= known:
            text = f"No hay datos de {', '.join(sorted({a, b} - known))}"
            results.append(CheckResult(4, "reconciliation", name, "fail", text))
            continue
        gap = (values[a] - values[b]).abs().dropna()
        over = gap[gap > cfg.tolerance_pp + ROUNDING]
        if gap.empty:
            status, text = "fail", "No hay ningún mes en común"
        elif len(over):
            status, text = "fail", f"No coinciden en {len(over)} meses: {_some(over.index)}"
        else:
            status, text = "pass", f"Coinciden en los {len(gap)} meses comunes"
        results.append(CheckResult(4, "reconciliation", name, status, text))

    configured = {sid for spec in cfg.series for sid in spec.expanded_ids}
    for golden in yaml.safe_load(GOLDEN_PATH.read_text(encoding="utf-8")):
        sid, date, expected = golden["series_id"], golden["date"], golden["value"]
        if sid not in configured:
            continue
        actual = values.get((sid, date))
        ok = actual is not None and abs(actual - expected) <= ROUNDING
        text = f"{date}: publicado {_es(expected)}, obtenido {_es(actual)}"
        results.append(CheckResult(4, "golden", sid, "pass" if ok else "fail", text))
    return results


def is_blocking(results: list[CheckResult]) -> bool:
    return any(r.status == "fail" for r in results)


def write_quality_report(
    results: list[CheckResult], df: pd.DataFrame, out_html: Path, out_md: Path
) -> None:
    """Write a Markdown summary and an HTML page with the same summary plus Pointblank's table."""
    counts = " · ".join(
        f"{icon} {sum(r.status == status for r in results)}" for status, icon in ICONS.items()
    )
    ordered = sorted(results, key=lambda r: (["fail", "warn", "pass"].index(r.status), r.level))
    header = ("", "Nivel", "Control", "Serie", "Detalle")
    rows = [
        (ICONS[r.status], f"{r.level}. {LEVELS[r.level]}", r.name, r.series_id or "Todas", r.detail)
        for r in ordered
    ]

    lines = ["# Informe de calidad", "", counts, "", _md_row(header), _md_row(["---"] * 5)]
    out_md.parent.mkdir(parents=True, exist_ok=True)
    out_md.write_text("\n".join([*lines, *map(_md_row, rows)]) + "\n", encoding="utf-8")

    head = "".join(f"<th>{escape(cell)}</th>" for cell in header)
    body = "\n".join(
        "<tr>" + "".join(f"<td>{escape(cell)}</td>" for cell in row) + "</tr>" for row in rows
    )
    out_html.parent.mkdir(parents=True, exist_ok=True)
    out_html.write_text(
        f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Informe de calidad</title>
<style>
body {{ font-family: system-ui, sans-serif; max-width: 1100px; margin: 2rem auto; padding: 0 1rem }}
table {{ border-collapse: collapse }}
th, td {{ text-align: left; padding: .35rem .75rem; border-bottom: 1px solid #ddd }}
</style>
</head>
<body>
<h1>Informe de calidad</h1>
<p>{counts}</p>
<table>
<thead><tr>{head}</tr></thead>
<tbody>
{body}
</tbody>
</table>
<h2>Validación de la tabla con Pointblank</h2>
{_pointblank_table(df)}
</body>
</html>
""",
        encoding="utf-8",
    )


def _pointblank_table(df: pd.DataFrame) -> str:
    validation = (
        pb.Validate(df, tbl_name="staging", label="Datos descargados", lang="es")
        .col_exists(list(STAGING_COLUMNS))
        .col_vals_regex("date", MONTH)
        .col_vals_not_null("value")
        .rows_distinct(KEY)
        .interrogate()
    )
    return validation.get_tabular_report().as_raw_html()


def _es(value: float | None) -> str:
    return "sin dato" if value is None else f"{value:.4g}".replace(".", ",")


def _some(items, limit: int = 5) -> str:
    items = [str(item) for item in items]
    extra = f" y {len(items) - limit} más" if len(items) > limit else ""
    return ", ".join(items[:limit]) + extra


def _md_row(cells) -> str:
    return "| " + " | ".join(cells) + " |"
