#!/usr/bin/env python3
"""
Zero-Spend Guarded R2 Sync for lokeshchanana.com
------------------------------------------------
Syncs /tank/re_reels -> R2 prefix `reels/`
plus public/instagram_reels.json and public/rezen_track_record.json -> R2 root.

HARD ZERO-SPEND CAPS (never exceed Cloudflare Free Tier):
  - Max total storage: 8.0 GB   (Free Tier: 10 GB)
  - Max Class A writes/month: 500,000 (Free Tier: 1,000,000)
  - Max single object size: 50 MB
  - SHA-256 delta cache: skips unchanged files so repeat runs cost 0 Class A writes.

Credentials read from /tank/agents/.env (never logged).
"""

import hashlib
import json
import mimetypes
import os
import sqlite3
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ENV_PATH = Path("/tank/agents/.env")
BUCKET = "lokeshchanana-media"
REELS_DIR = Path("/tank/re_reels")
PUBLIC_DIR = Path("/home/lokesh/Casa-poki/real-estate/public")
LEDGER_DB = Path("/home/lokesh/Casa-poki/real-estate/scripts/.cf_r2_ledger.db")

MAX_TOTAL_BYTES = int(8.0 * 1024 * 1024 * 1024)  # 8.0 GB hard cap (Free Tier: 10 GB)
MAX_SINGLE_BYTES = 50 * 1024 * 1024              # 50 MB per object
MAX_MONTHLY_PUTS = 500_000                       # 50% of 1,000,000 Free Tier Class A ops

EXTRA_MIME = {
    ".mp4": "video/mp4",
    ".webm": "video/webm",
    ".mov": "video/quicktime",
    ".webp": "image/webp",
    ".avif": "image/avif",
    ".json": "application/json; charset=utf-8",
}


def load_env(path: Path) -> dict:
    env = {}
    with path.open() as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            env[k.strip()] = v.strip().strip('"').strip("'")
    return env


def init_db() -> sqlite3.Connection:
    LEDGER_DB.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(LEDGER_DB)
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS objects (
            r2_key TEXT PRIMARY KEY,
            sha256 TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            uploaded_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS monthly_ops (
            month TEXT PRIMARY KEY,
            class_a_ops INTEGER NOT NULL DEFAULT 0
        );
        """
    )
    conn.commit()
    return conn


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def guess_mime(path: Path) -> str:
    ext = path.suffix.lower()
    if ext in EXTRA_MIME:
        return EXTRA_MIME[ext]
    mt, _ = mimetypes.guess_type(str(path))
    return mt or "application/octet-stream"


def collect_targets() -> list[tuple[str, Path]]:
    targets: list[tuple[str, Path]] = []
    for name in ("instagram_reels.json", "rezen_track_record.json", "market_data.json"):
        p = PUBLIC_DIR / name
        if p.is_file():
            targets.append((name, p))
    if REELS_DIR.is_dir():
        for p in sorted(REELS_DIR.rglob("*")):
            if p.is_file() and not p.name.startswith("."):
                rel = p.relative_to(REELS_DIR).as_posix()
                targets.append((f"reels/{rel}", p))
    return targets


def upload_object(acct: str, token: str, key: str, path: Path) -> None:
    enc_key = urllib.parse.quote(key, safe="/")
    url = f"https://api.cloudflare.com/client/v4/accounts/{acct}/r2/buckets/{BUCKET}/objects/{enc_key}"
    data = path.read_bytes()
    cache_ctrl = (
        "public, max-age=300"
        if key.endswith(".json")
        else "public, max-age=604800, immutable"
    )
    req = urllib.request.Request(
        url,
        data=data,
        method="PUT",
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": guess_mime(path),
            "Cache-Control": cache_ctrl,
        },
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        if resp.status not in (200, 201):
            raise RuntimeError(f"Unexpected status {resp.status} uploading {key}")


def main() -> int:
    dry_run = "--dry-run" in sys.argv
    env = load_env(ENV_PATH)
    token = env.get("CLOUDFLARE_API_TOKEN", "")
    acct = env.get("CLOUDFLARE_ACCOUNT_ID", "")
    if not token or not acct:
        print("ERROR: Missing CLOUDFLARE_API_TOKEN or CLOUDFLARE_ACCOUNT_ID in /tank/agents/.env")
        return 1

    targets = collect_targets()
    total_bytes = sum(p.stat().st_size for _, p in targets)
    print(f"Found {len(targets)} target files ({total_bytes / (1024*1024):.2f} MB total)")

    # Hard zero-spend storage cap
    if total_bytes > MAX_TOTAL_BYTES:
        print(f"ABORT: Total size {total_bytes} exceeds 8.0 GB hard zero-spend cap ({MAX_TOTAL_BYTES}).")
        return 2

    for key, p in targets:
        sz = p.stat().st_size
        if sz > MAX_SINGLE_BYTES:
            print(f"ABORT: {key} ({sz / (1024*1024):.2f} MB) exceeds 50 MB single-object cap.")
            return 2

    conn = init_db()
    month = datetime.now(timezone.utc).strftime("%Y-%m")
    row = conn.execute("SELECT class_a_ops FROM monthly_ops WHERE month = ?", (month,)).fetchone()
    monthly_puts = row[0] if row else 0

    uploaded = 0
    skipped = 0
    now_iso = datetime.now(timezone.utc).isoformat()

    for key, p in targets:
        digest = sha256_file(p)
        sz = p.stat().st_size
        prev = conn.execute("SELECT sha256, size_bytes FROM objects WHERE r2_key = ?", (key,)).fetchone()
        if prev and prev[0] == digest and prev[1] == sz:
            skipped += 1
            continue

        if monthly_puts + 1 > MAX_MONTHLY_PUTS:
            print(f"ABORT: Monthly Class A cap ({MAX_MONTHLY_PUTS}) reached for {month}.")
            return 3

        if dry_run:
            print(f"[DRY-RUN] WOULD UPLOAD {key} ({sz} bytes, {guess_mime(p)})")
            uploaded += 1
            continue

        try:
            upload_object(acct, token, key, p)
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:300]
            print(f"ERROR uploading {key}: HTTP {e.code} {body}")
            return 4

        monthly_puts += 1
        uploaded += 1
        conn.execute(
            "INSERT OR REPLACE INTO objects (r2_key, sha256, size_bytes, uploaded_at) VALUES (?, ?, ?, ?)",
            (key, digest, sz, now_iso),
        )
        conn.execute(
            "INSERT INTO monthly_ops (month, class_a_ops) VALUES (?, 1) "
            "ON CONFLICT(month) DO UPDATE SET class_a_ops = class_a_ops + 1",
            (month,),
        )
        conn.commit()
        print(f"UPLOADED {key} ({sz} bytes)")

    conn.close()
    print(f"Done: uploaded={uploaded}, skipped={skipped}, month={month}, class_a_ops={monthly_puts}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
