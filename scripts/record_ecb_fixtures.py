"""Check every ECB key in config.yaml against the live API and record trimmed fixtures.

Usage: uv run python scripts/record_ecb_fixtures.py [config.yaml] [out_dir]
Exits 1 if any key fails or has no data.
"""

import csv
import io
import sys
import time
from pathlib import Path

import requests
import yaml

BASE = "https://data-api.ecb.europa.eu/service/data/"
ROOT = Path(__file__).resolve().parents[1]
ROWS_KEPT = {"M": 24, "D": 70}  # daily: a bit over two months, to test month-end logic


def get(url: str, params: dict) -> requests.Response:
    """The first request for a series can take over a minute; repeats are fast."""
    for attempt in range(3):
        try:
            r = requests.get(url, params=params, timeout=150)
            if r.status_code != 429 and r.status_code < 500:
                return r
        except (requests.Timeout, requests.ConnectionError):
            if attempt == 2:
                raise
        time.sleep(5 * 2**attempt)
    return r


def main(config: Path, out: Path) -> int:
    out.mkdir(parents=True, exist_ok=True)
    cfg = yaml.safe_load(config.read_text(encoding="utf-8"))
    failed = 0
    for s in (s for s in cfg["series"] if s["source"] == "ecb"):
        r = get(BASE + s["key"], {"format": "csvdata", "startPeriod": cfg["start"]})
        rows = list(csv.reader(io.StringIO(r.text))) if r.ok else []
        if len(rows) < 2:
            print(f"FAIL {s['series_id']} {s['key']} HTTP {r.status_code}")
            failed += 1
            continue
        head, body = rows[0], rows[1:]
        t, v = head.index("TIME_PERIOD"), head.index("OBS_VALUE")
        body.sort(key=lambda x: x[t])
        print(
            f"OK   {s['series_id']} rows={len(body)} {body[0][t]}..{body[-1][t]} last={body[-1][v]}"
        )
        with (out / f"{s['series_id']}.csv").open("w", newline="", encoding="utf-8") as f:
            csv.writer(f, lineterminator="\n").writerows([head, *body[-ROWS_KEPT[s["freq"]] :]])
    return 1 if failed else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    sys.exit(
        main(
            Path(a[0]) if a else ROOT / "reports/tipos-inflacion-europa/config.yaml",
            Path(a[1]) if len(a) > 1 else ROOT / "tests/fixtures/ecb",
        )
    )
