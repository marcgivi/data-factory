"""Notices as GitHub issues: one open issue per kind and report (spec 2026-12-31).

Used by the workflows: ``python -m factory.notices --kind K --report R --log FILE --run-url URL``.
A repeated failure comments on the open issue instead of opening a new one.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

LABEL = "aviso-fabrica"
KINDS = (
    "datos-bloqueados",
    "fuente-no-disponible",
    "texto-fijo",
    "render-fallido",
    "publicacion-fallida",
)
LOG_LINES = 60


def notice_title(kind: str, report: str) -> str:
    if kind not in KINDS:
        raise ValueError(f"unknown notice kind: {kind}")
    return f"[Fábrica] {kind} · {report}"


def decide(existing: list[dict], title: str) -> tuple[str, int | None]:
    """("comment", number) when an open issue already has this title, else ("create", None)."""
    for issue in existing:
        if issue["title"] == title:
            return "comment", issue["number"]
    return "create", None


def body(kind: str, log: str, run_url: str, note: str = "") -> str:
    tail = "\n".join(log.rstrip("\n").splitlines()[-LOG_LINES:])
    lead = f"Aviso `{kind}` de la ejecución {run_url}\n\n" + (f"**{note}**\n\n" if note else "")
    return f"{lead}Final de la salida:\n\n```\n{tail}\n```\n"


def _gh(*args: str) -> str:
    return subprocess.run(["gh", *args], check=True, capture_output=True, text=True).stdout


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m factory.notices")
    parser.add_argument("--kind", required=True, choices=KINDS)
    parser.add_argument("--report", required=True)
    parser.add_argument("--log", required=True, help="file with the command output")
    parser.add_argument("--run-url", required=True)
    parser.add_argument("--note", default="", help="one line shown above the output")
    args = parser.parse_args(argv)
    title = notice_title(args.kind, args.report)
    log = (
        Path(args.log).read_text(encoding="utf-8", errors="replace")
        if Path(args.log).exists()
        else ""
    )
    text = body(args.kind, log, args.run_url, args.note)
    # the label must exist before an issue can carry it (--force: no error when it already exists)
    _gh(
        "label",
        "create",
        LABEL,
        "--color",
        "D93F0B",
        "--force",
        "--description",
        "Aviso automático de la Fábrica de informes",
    )
    existing = json.loads(
        _gh(
            "issue",
            "list",
            "--state",
            "open",
            "--label",
            LABEL,
            "--json",
            "number,title",
            "--limit",
            "100",
        )
    )
    action, number = decide(existing, title)
    if action == "comment":
        _gh("issue", "comment", str(number), "--body", text)
    else:
        _gh("issue", "create", "--title", title, "--label", LABEL, "--body", text)
    print(f"Aviso {action}: {title}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
