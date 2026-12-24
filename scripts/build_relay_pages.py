#!/usr/bin/env python3
"""Build the Cloudflare Pages Functions fallback for the read-only relay.

Pages Functions on *.pages.dev are reachable in networks where *.workers.dev is
not. The function is the same module as worker/src/index.js; deploy-time env
vars are set on the Pages project (UPSTREAM_BASE, ALLOWED_ORIGINS, CACHE_TTL,
FETCH_TIMEOUT_MS, RATE_LIMIT_MAX).
"""
from __future__ import annotations

import hashlib
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "worker" / "src" / "index.js"
OUT = ROOT / "relay_pages_dist"


def main() -> int:
    if not SRC.is_file():
        print(f"RELAY_BUILD FAILED: missing {SRC}")
        return 1
    OUT.mkdir(exist_ok=True)
    target = OUT / "_worker.js"
    shutil.copyfile(SRC, target)
    data = target.read_bytes()
    required = [
        b"ALLOWED_ORIGINS", b"UPSTREAM_BASE", b"CACHE_TTL",
        b"FETCH_TIMEOUT_MS", b"RATE_LIMIT_MAX", b"export default",
        b"caches.default", b"Access-Control-Allow-Origin",
    ]
    missing = [token.decode() for token in required if token not in data]
    if missing:
        print(f"RELAY_BUILD FAILED: missing tokens {missing}")
        return 1
    digest = hashlib.sha256(data).hexdigest()
    print(f"RELAY_BUILD OK _worker.js bytes={len(data)} sha256={digest[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
