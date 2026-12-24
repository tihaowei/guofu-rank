#!/usr/bin/env python3
"""Build the static RO-Guofu Pages site with a versioned, validated config."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "src"
DEFAULT_DIST = ROOT / "dist"
DATA_FILE = ROOT / "data" / "profiles.json"
SNAPSHOT_ENTRY_KEYS = {"name", "look", "p", "capturedAt"}
SOURCE_FILES = (
    "index.html",
    "styles.css",
    "app.js",
    "i18n.js",
    "config.js",
    "favicon.svg",
)
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
PLACEHOLDER_MARKERS = (
    "__BUILD_VERSION__",
    "REPLACE_WITH",
    "YOUR_WORKER",
    "YOUR-WORKER",
    "YOUR_DOMAIN",
    "<account>",
)


def fail(message: str) -> None:
    print(f"BUILD FAILED: {message}", file=sys.stderr)
    raise SystemExit(1)


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def normalize_relay_base(value: str, allow_local: bool) -> str:
    value = value.strip().rstrip("/")
    if not value:
        fail("relayBase is empty")
    parts = urlsplit(value)
    if parts.scheme not in ("http", "https") or not parts.hostname:
        fail(f"relayBase must be an absolute http(s) origin: {value!r}")
    if parts.username or parts.password:
        fail("relayBase must not contain credentials")
    if parts.path not in ("", "/") or parts.query or parts.fragment:
        fail("relayBase must be an origin only (no path, query, or fragment)")
    host = parts.hostname.lower()
    is_local = host in LOCAL_HOSTS or host.endswith(".localhost")
    lowered = value.lower()
    if any(marker.lower() in lowered for marker in PLACEHOLDER_MARKERS):
        fail(f"relayBase still contains a placeholder: {value!r}")
    if "example.com" in lowered or "workers.dev" in lowered and "your-" in lowered:
        fail("relayBase looks like a placeholder origin")
    if is_local:
        if not allow_local:
            fail("local relayBase requires --dev; pass a deployed HTTPS Worker origin for release")
    elif parts.scheme != "https":
        fail("production relayBase must use https")
    return value


def replace_relay_base(config_source: str, relay_base: str, dev: bool) -> str:
    pattern = re.compile(r"(relayBase\s*:\s*)(['\"])(?:\\.|[^'\"\\])*?\2")
    matches = pattern.findall(config_source)
    if len(matches) != 1:
        fail(f"expected exactly one relayBase literal in src/config.js, found {len(matches)}")
    config_out = pattern.sub(
        lambda match: f"{match.group(1)}{json.dumps(relay_base, ensure_ascii=False)}",
        config_source,
        count=1,
    )
    if not dev:
        config_out = re.sub(
            r"^//\s*LOCAL DEVELOPMENT ONLY[^\n]*\n", "", config_out, flags=re.MULTILINE
        )
    if "window.__ROGUOFU_CONFIG__" not in config_out:
        fail("dist/config.js would not define window.__ROGUOFU_CONFIG__")
    return config_out


def validate_profile_snapshot(raw: bytes) -> dict:
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"data/profiles.json is not valid UTF-8 JSON: {exc}")
    if not isinstance(data, dict) or data.get("schemaVersion") != 1:
        fail("data/profiles.json must have schemaVersion 1")
    players = data.get("players")
    if not isinstance(players, dict) or not players:
        fail("data/profiles.json must contain a non-empty players map")
    for key, entry in players.items():
        if not isinstance(entry, dict) or set(entry) != SNAPSHOT_ENTRY_KEYS:
            fail(f"profile snapshot entry {key!r} must have exactly {sorted(SNAPSHOT_ENTRY_KEYS)}")
        if entry["name"] != key or not isinstance(entry["look"], dict) or not isinstance(entry["p"], dict):
            fail(f"profile snapshot entry {key!r} has an invalid name/look/p")
        if "cid" in entry["look"]:
            fail(f"profile snapshot entry {key!r} leaks look.cid")
        captured = entry.get("capturedAt")
        if not isinstance(captured, str) or not captured:
            fail(f"profile snapshot entry {key!r} is missing capturedAt")
        try:
            datetime.fromisoformat(captured.replace("Z", "+00:00"))
        except ValueError:
            fail(f"profile snapshot entry {key!r} has an invalid capturedAt")
    return data


def build(args: argparse.Namespace) -> int:
    dist: Path = Path(args.out) if args.out else DEFAULT_DIST
    if not dist.is_absolute():
        dist = ROOT / dist

    missing = [name for name in SOURCE_FILES if not (SRC / name).is_file()]
    if missing:
        fail("missing source files: " + ", ".join(missing))
    if not DATA_FILE.is_file():
        fail(f"missing profile snapshot: {DATA_FILE}")
    snapshot_bytes = DATA_FILE.read_bytes()
    validate_profile_snapshot(snapshot_bytes)

    sources = {name: (SRC / name).read_bytes() for name in SOURCE_FILES}
    texts = {
        name: sources[name].decode("utf-8")
        for name in SOURCE_FILES
        if name != "favicon.svg"
    }

    override = args.relay_base or os.environ.get("ROGUOFU_RELAY_BASE") or ""
    if override:
        relay_base = normalize_relay_base(override, allow_local=bool(args.dev))
    else:
        match = re.search(r"relayBase\s*:\s*(['\"])([^'\"]*)\1", texts["config.js"])
        if not match:
            fail("could not read relayBase from src/config.js")
        relay_base = normalize_relay_base(match.group(2), allow_local=bool(args.dev))

    config_out = replace_relay_base(texts["config.js"], relay_base, bool(args.dev))

    version_hash = hashlib.sha256()
    for name in ("index.html", "styles.css", "app.js", "i18n.js", "favicon.svg"):
        version_hash.update(name.encode("utf-8"))
        version_hash.update(b"\0")
        version_hash.update(sources[name])
        version_hash.update(b"\0")
    version_hash.update(config_out.encode("utf-8"))
    version_hash.update(b"data/profiles.json\0")
    version_hash.update(snapshot_bytes)
    version = version_hash.hexdigest()[:10]

    index_out = texts["index.html"].replace("__BUILD_VERSION__", version)
    if "__BUILD_VERSION__" in index_out:
        fail("unreplaced __BUILD_VERSION__ remains in index.html")

    app_out, import_count = re.subn(
        r"(from\s+['\"]\./i18n\.js)(['\"])",
        rf"\1?v={version}\2",
        texts["app.js"],
        count=1,
    )
    if import_count != 1:
        fail("could not find the ./i18n.js import in src/app.js")

    outputs: dict[str, bytes] = {
        "index.html": index_out.encode("utf-8"),
        "styles.css": sources["styles.css"],
        "app.js": app_out.encode("utf-8"),
        "i18n.js": sources["i18n.js"],
        "config.js": config_out.encode("utf-8"),
        "favicon.svg": sources["favicon.svg"],
        "data/profiles.json": snapshot_bytes,
    }

    for name, data in outputs.items():
        if name == "data/profiles.json":
            continue
        text = data.decode("utf-8", errors="ignore")
        for marker in PLACEHOLDER_MARKERS:
            if marker in text:
                fail(f"{name} still contains placeholder marker {marker!r}")
        if "RORank" in text or "ro-rank" in text:
            fail(f"{name} references RORank")

    expected_refs = {
        "styles.css": f"./styles.css?v={version}",
        "config.js": f"./config.js?v={version}",
        "app.js": f"./app.js?v={version}",
        "favicon.svg": f"./favicon.svg?v={version}",
        "i18n.js": f"./i18n.js?v={version}",
    }
    if expected_refs["styles.css"] not in index_out:
        fail("index.html lacks versioned styles.css reference")
    if expected_refs["config.js"] not in index_out:
        fail("index.html lacks versioned config.js reference")
    if expected_refs["app.js"] not in index_out:
        fail("index.html lacks versioned app.js reference")
    if expected_refs["favicon.svg"] not in index_out:
        fail("index.html lacks versioned favicon reference")
    if expected_refs["i18n.js"] not in app_out:
        fail("dist/app.js lacks versioned i18n.js import")
    if relay_base not in config_out:
        fail("dist/config.js does not contain the resolved relayBase")

    if dist.exists():
        shutil.rmtree(dist)
    dist.mkdir(parents=True, exist_ok=True)
    for name, data in outputs.items():
        destination = dist / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        if not destination.is_file() or destination.stat().st_size != len(data):
            fail(f"failed to write {destination}")

    manifest = {
        "version": version,
        "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "relayBase": relay_base,
        "dev": bool(args.dev),
        "files": [
            {
                "path": name,
                "bytes": len(data),
                "sha256": sha256_bytes(data),
            }
            for name, data in outputs.items()
        ],
    }
    (dist / "build.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n"
    )

    print(
        f"BUILD OK version={version} relayBase={relay_base} dev={bool(args.dev)} "
        f"out={dist} files={len(outputs) + 1}"
    )
    for name, data in outputs.items():
        print(f"  {name} {len(data)} B")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--relay-base",
        default="",
        help="deployed HTTPS relay origin; defaults to ROGUOFU_RELAY_BASE env or src/config.js",
    )
    parser.add_argument(
        "--dev",
        action="store_true",
        help="allow a localhost relayBase and mark dist/build.json as a development build",
    )
    parser.add_argument("--out", default="", help="output directory (default: <repo>/dist)")
    args = parser.parse_args()
    return build(args)


if __name__ == "__main__":
    raise SystemExit(main())
