#!/usr/bin/env python3
"""
Sync live 30-Year Fixed Mortgage Rate history (Freddie Mac PMMS via FRED CSV)
to /home/lokesh/Casa-poki/real-estate/public/market_data.json.

Zero-cost, zero API key, stdlib-only. Safe to run on a daily/weekly timer.
"""

from __future__ import annotations

import csv
import io
import json
import os
import sys
import tempfile
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

FRED_CSV_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=MORTGAGE30US"
OUTPUT_PATH = Path("/home/lokesh/Casa-poki/real-estate/public/market_data.json")
WEEKS_TO_KEEP = 52


def fetch_fred_series(url: str = FRED_CSV_URL, timeout: int = 20) -> list[dict]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "Casa-poki-MarketDataSync/1.0 (+https://lokeshchanana.com)"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        raw = resp.read().decode("utf-8", errors="replace")

    reader = csv.reader(io.StringIO(raw))
    header = next(reader, None)
    if not header or len(header) < 2:
        raise ValueError("Unexpected CSV format from FRED")

    points: list[dict] = []
    for row in reader:
        if len(row) < 2:
            continue
        dt_str, val_str = row[0].strip(), row[1].strip()
        if not dt_str or not val_str or val_str == ".":
            continue
        try:
            rate = round(float(val_str), 2)
        except ValueError:
            continue
        if 1.0 <= rate <= 20.0:
            points.append({"date": dt_str, "rate": rate})

    if len(points) < 26:
        raise ValueError(f"Too few valid rate observations returned: {len(points)}")

    return points[-WEEKS_TO_KEEP:]


def build_payload(history: list[dict]) -> dict:
    latest = history[-1]
    prev = history[-2] if len(history) >= 2 else latest
    year_ago = history[0]
    rates = [p["rate"] for p in history]

    return {
        "source": "Freddie Mac PMMS (FRED MORTGAGE30US)",
        "product": "30-Year Fixed Mortgage Rate",
        "asOfDate": latest["date"],
        "currentRate": latest["rate"],
        "prevWeekRate": prev["rate"],
        "weekChange": round(latest["rate"] - prev["rate"], 2),
        "yearAgoDate": year_ago["date"],
        "yearAgoRate": year_ago["rate"],
        "yearChange": round(latest["rate"] - year_ago["rate"], 2),
        "low52w": min(rates),
        "high52w": max(rates),
        "avg52w": round(sum(rates) / len(rates), 2),
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "history": history,
    }


def write_atomic(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".market_data_", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.chmod(tmp_name, 0o644)
        os.replace(tmp_name, path)
    except Exception:
        if os.path.exists(tmp_name):
            os.unlink(tmp_name)
        raise


def main() -> int:
    history = fetch_fred_series()
    payload = build_payload(history)
    write_atomic(OUTPUT_PATH, payload)
    print(
        f"Updated {OUTPUT_PATH}: current={payload['currentRate']}% "
        f"(as of {payload['asOfDate']}), 52w range {payload['low52w']}%-{payload['high52w']}%, "
        f"points={len(history)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
