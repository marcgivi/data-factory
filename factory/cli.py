"""Command line.

``factory data --report <id>`` downloads and checks the data of a report;
``factory render --report <id> --edition AAAAMM`` builds the outputs of one edition.
"""

import argparse
import json
import os
import re
import shutil
import sys
import tempfile
from datetime import UTC, date, datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd

from factory.config import load_report_config
from factory.connectors import get_connector
from factory.editions import prepare_edition
from factory.http import SourceUnavailable
from factory.models import CheckResult, ReportConfig
from factory.page import PremiseBroken
from factory.preview import compare, make_preview
from factory.quality import (
    check_completeness,
    check_contributions,
    check_plausibility,
    check_reconciliation,
    check_revisions,
    check_technical,
    is_blocking,
    write_quality_report,
)
from factory.render import render_report
from factory.site_pages import write_site_pages
from factory.status import pending_edition, render_check, write_pending
from factory.store import StagingUpdate, save_raw, upsert_staging
from factory.transform import run_sql_models
from factory.vintages import append_vintages, revisions_of_month

EXIT_OK, EXIT_BLOCKED, EXIT_SOURCE_UNAVAILABLE, EXIT_PREMISE_BROKEN = 0, 1, 2, 3
EXIT_CHANGED = 4  # factory preview --compare: what Marc was shown is no longer what would publish


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="factory")
    commands = parser.add_subparsers(dest="command", required=True)
    data = commands.add_parser("data", help="download, check and publish the data of a report")
    data.add_argument("--report", required=True, help="folder name under reports/")
    render = commands.add_parser("render", help="build the outputs of one edition of a report")
    render.add_argument("--report", required=True, help="folder name under reports/")
    render.add_argument("--edition", required=True, help="AAAAMM, e.g. 202611")
    render.add_argument("--published", help="publication date YYYY-MM-DD (default: today)")
    render.add_argument("--out", help="output folder (default: site/<report>/build)")
    render.add_argument(
        "--site-url",
        default=os.environ.get("FACTORY_SITE_URL"),
        help="public address of the site, for the links in the PDFs (default: $FACTORY_SITE_URL)",
    )
    edition = commands.add_parser(
        "edition", help="prepare one edition on the site: render, archive, editions page, home"
    )
    edition.add_argument("--report", required=True, help="folder name under reports/")
    edition.add_argument("--edition", required=True, help="AAAAMM, e.g. 202611")
    edition.add_argument("--published", required=True, help="publication date YYYY-MM-DD")
    edition.add_argument(
        "--site-url",
        default=os.environ.get("FACTORY_SITE_URL"),
        help="public address of the site (default: $FACTORY_SITE_URL, then site.yaml)",
    )
    edition.add_argument(
        "--sin-comentario",
        action="store_true",
        help="publish even if the month's commentary is not approved (it shows as pending)",
    )
    commands.add_parser("pages", help="rebuild the home page and the editions pages only")
    preview = commands.add_parser(
        "preview", help="show an edition as it will be published (build/preview/), for approval"
    )
    preview.add_argument("--report", required=True, help="folder name under reports/")
    preview.add_argument("--edition", required=True, help="AAAAMM")
    preview.add_argument(
        "--compare", help="huella.json of what was shown: exit 4 when it has changed since"
    )
    status = commands.add_parser(
        "status", help="note the next edition to publish and check that it renders"
    )
    status.add_argument("--report", required=True, help="folder name under reports/")
    args = parser.parse_args(argv)

    root = Path.cwd()
    if args.command == "pages":
        for path in write_site_pages(root):
            print(path.relative_to(root))
        return EXIT_OK
    if not (root / "reports" / args.report / "config.yaml").exists():
        print(f"Unknown report: {args.report}", file=sys.stderr)
        return EXIT_BLOCKED
    if args.command == "render":
        return run_render(args.report, args.edition, args.published, args.out, root, args.site_url)
    if args.command == "preview":
        return run_preview(args.report, args.edition, root, args.compare)
    if args.command == "status":
        return run_status(args.report, root)
    if args.command == "edition":
        return run_edition(
            args.report,
            args.edition,
            args.published,
            root,
            args.site_url,
            without_commentary=args.sin_comentario,
        )
    return run_data(args.report, root, datetime.now(UTC))


def run_render(
    report_id: str,
    edition: str,
    published: str | None,
    out: str | None,
    root: Path,
    site_url: str | None = None,
) -> int:
    """Exit 0 when written, 3 when a fixed sentence no longer matches the data, 1 otherwise."""
    if not re.fullmatch(r"\d{4}(0[1-9]|1[0-2])", edition):
        print(f"Edition must be AAAAMM, got {edition!r}", file=sys.stderr)
        return EXIT_BLOCKED
    when = date.fromisoformat(published) if published else datetime.now(UTC).date()
    out_dir = Path(out) if out else root / "site" / report_id / "build"
    try:
        paths = render_report(report_id, edition, out_dir, when, root=root, site_url=site_url)
    except PremiseBroken as exc:
        print(f"Texto fijo a revisar: {exc}", file=sys.stderr)
        return EXIT_PREMISE_BROKEN
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    for name, path in paths.items():
        print(f"{name}: {path}")
    for warning in json.loads(paths["avisos"].read_text(encoding="utf-8")):
        print(f"Aviso: {warning}", file=sys.stderr)
    return EXIT_OK


def run_preview(report_id: str, edition: str, root: Path, compare_file: str | None) -> int:
    """Exit 0 when the preview is ready (and, with --compare, nothing changed), 4 when what was
    shown has changed, 3 when a fixed sentence no longer matches the data, 1 otherwise."""
    if not re.fullmatch(r"\d{4}(0[1-9]|1[0-2])", edition):
        print(f"Edition must be AAAAMM, got {edition!r}", file=sys.stderr)
        return EXIT_BLOCKED
    try:
        # read before rendering: the file may be the huella.json the new preview replaces
        shown = json.loads(Path(compare_file).read_text(encoding="utf-8")) if compare_file else None
        today = datetime.now(ZoneInfo("Europe/Madrid")).date()
        out = make_preview(root, report_id, edition, today)
    except PremiseBroken as exc:
        print(f"Texto fijo a revisar: {exc}", file=sys.stderr)
        return EXIT_PREMISE_BROKEN
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    print(out.relative_to(root.resolve()))
    for warning in json.loads((out / "avisos.json").read_text(encoding="utf-8")):
        print(f"Aviso: {warning}")
    if shown is not None:
        changed = compare(shown, json.loads((out / "huella.json").read_text(encoding="utf-8")))
        if changed:
            print(f"Ha cambiado: {', '.join(changed)}", file=sys.stderr)
            return EXIT_CHANGED
        print("Sin cambios respecto a lo que se enseñó")
    return EXIT_OK


def run_status(report_id: str, root: Path) -> int:
    """Exit 0 when nothing is pending or the pending edition renders, 3 when a fixed sentence no
    longer matches the data, 1 on any other error."""
    try:
        edition = pending_edition(root, report_id)
        write_pending(root, report_id, edition)
        if edition is None:
            print("Sin edición pendiente")
            return EXIT_OK
        print(f"Edición pendiente: {edition}")
        render_check(root, report_id, edition)
    except PremiseBroken as exc:
        print(f"Texto fijo a revisar: {exc}", file=sys.stderr)
        return EXIT_PREMISE_BROKEN
    except (ValueError, KeyError, FileNotFoundError, RuntimeError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    return EXIT_OK


def run_edition(
    report_id: str,
    edition: str,
    published: str,
    root: Path,
    site_url: str | None = None,
    *,
    without_commentary: bool = False,
) -> int:
    """Exit 0 when the edition is on the site, 3 when a fixed sentence no longer matches the data,
    1 otherwise (not ready, already published, bad arguments, render errors)."""
    if not re.fullmatch(r"\d{4}(0[1-9]|1[0-2])", edition):
        print(f"Edition must be AAAAMM, got {edition!r}", file=sys.stderr)
        return EXIT_BLOCKED
    try:
        when = date.fromisoformat(published)
        folder = prepare_edition(
            report_id, edition, when, root, site_url, without_commentary=without_commentary
        )
    except PremiseBroken as exc:
        print(f"Texto fijo a revisar: {exc}", file=sys.stderr)
        return EXIT_PREMISE_BROKEN
    except (ValueError, KeyError, FileNotFoundError, FileExistsError, RuntimeError) as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return EXIT_BLOCKED
    print(folder.relative_to(root.resolve()))
    # the published month is no longer pending (review, 1 Jan 2027); publish.yml saves data/runs/
    write_pending(root, report_id, pending_edition(root, report_id))
    avisos = folder / f"avisos-{edition}.json"
    for warning in json.loads(avisos.read_text(encoding="utf-8")):
        print(f"Aviso: {warning}", file=sys.stderr)
    return EXIT_OK


def run_data(report_id: str, root: Path, now: datetime) -> int:
    """Run the pipeline for one report and always leave a trace in data/runs/last_run.json."""
    run = {
        "run_at": now.isoformat(timespec="seconds"),
        "status": "error",
        "new_rows": 0,
        "revisions": 0,
        "warnings": [],
        "failures": [],
    }
    try:
        results, update = _pipeline(report_id, root, now)
        run["new_rows"] = update.new_rows
        run["revisions"] = len(update.revised)
        run["warnings"] = [_describe(r) for r in results if r.status == "warn"]
        run["failures"] = [_describe(r) for r in results if r.status == "fail"]
        blocked = is_blocking(results)
        run["status"] = "blocked" if blocked else "warnings" if run["warnings"] else "ok"
        return EXIT_BLOCKED if blocked else EXIT_OK
    except SourceUnavailable as exc:
        run["status"] = "source_unavailable"
        run["failures"] = [str(exc)]
        return EXIT_SOURCE_UNAVAILABLE
    except (ValueError, KeyError) as exc:  # wrong config, or a response with another format
        run["status"] = "blocked"
        run["failures"] = [f"{type(exc).__name__}: {exc}"]
        return EXIT_BLOCKED
    except Exception as exc:
        run["failures"] = [f"{type(exc).__name__}: {exc}"]
        raise
    finally:
        path = root / "data" / "runs" / "last_run.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(run, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        print(json.dumps(run, indent=2, ensure_ascii=False))


def _pipeline(report_id: str, root: Path, now: datetime) -> tuple[list[CheckResult], StagingUpdate]:
    data, report = root / "data", root / "reports" / report_id
    cfg = load_report_config(report / "config.yaml")
    # One folder per report: the SQL models read every CSV in it.
    staging = data / "staging" / report_id / "observations.csv"

    # Nothing is written until every series has been downloaded and read.
    new, payloads, skipped = _download(cfg, now.date().isoformat())
    for (source, series_id), payload in payloads.items():
        save_raw(source, series_id, payload, now.date().isoformat(), data)
    update = upsert_staging(new, staging)
    vintages = data / "vintages" / f"{report_id}.csv"
    append_vintages(update.revised, vintages)

    df = pd.read_csv(staging)
    results = check_technical(df)
    if not is_blocking(results):
        last_month = str(pd.Period(now.strftime("%Y-%m"), freq="M") - 1)
        results += check_completeness(df, cfg, last_month)
        results += check_plausibility(df, cfg)
        results += check_contributions(df)
        results += check_revisions(revisions_of_month(vintages, now.strftime("%Y-%m")))
        results += check_reconciliation(df, cfg)
    results += [
        CheckResult(1, "missing_latest", sid, "warn", "La fuente ya no envía su último mes")
        for sid in update.missing_latest
        if sid not in skipped
    ]
    results += [
        CheckResult(
            1,
            "source_unavailable",
            sid,
            "warn",
            f"Fuente no disponible ({error}); se usa el histórico ya descargado",
        )
        for sid, error in skipped.items()
    ]
    runs = data / "runs"
    write_quality_report(
        results, df, runs / f"quality-{report_id}.html", runs / f"quality-{report_id}.md"
    )
    if not is_blocking(results):
        _publish(staging.parent, report / "sql", data / "curated" / report_id)
    return results, update


def _download(
    cfg: ReportConfig, extracted_at: str
) -> tuple[pd.DataFrame, dict[tuple[str, str], bytes], dict[str, str]]:
    """Download every series. An optional series (required_for_edition: false) whose source
    is down is skipped and returned in ``skipped``; a required one stops the run."""
    frames, payloads, skipped = [], {}, {}
    for spec in cfg.series:
        print(f"Downloading {spec.series_id}", flush=True)
        connector = get_connector(spec.source)
        try:
            payload = connector.fetch(spec, cfg.start)
        except SourceUnavailable as error:
            if spec.required_for_edition:
                raise
            skipped[spec.series_id] = str(error)
            continue
        payloads[spec.source, spec.series_id] = payload
        frames.append(connector.to_staging(spec, payload, extracted_at))
    return pd.concat(frames, ignore_index=True), payloads, skipped


def _publish(staging_dir: Path, sql_dir: Path, curated_dir: Path) -> None:
    """Replace the curated tables only once every model has run."""
    with tempfile.TemporaryDirectory() as tmp:
        run_sql_models(staging_dir, sql_dir, Path(tmp))
        curated_dir.mkdir(parents=True, exist_ok=True)
        for path in Path(tmp).glob("*.csv"):
            shutil.copy(path, curated_dir / path.name)


def _describe(result: CheckResult) -> str:
    return f"{result.name} · {result.series_id or 'Todas'} · {result.detail}"


if __name__ == "__main__":
    sys.exit(main())
