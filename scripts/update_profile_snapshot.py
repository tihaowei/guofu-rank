#!/usr/bin/env python3
"""Merge GUOFU lobby profile captures into the public cumulative snapshot.

The public snapshot (data/profiles.json) only keeps name / look / p / capturedAt
for each player. Raw WS capture files may contain nicknames, character ids and
transport fields; keep those raw files out of the repository.

Usage:
  python scripts/update_profile_snapshot.py CAPTURE.json [CAPTURE.json ...]
      [--out data/profiles.json]

Existing entries in --out are retained. A captured player with the exact same
name replaces the older entry and gets the newer capturedAt; names are matched
as exact strings (CANGKU and cangku are distinct players).
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT = ROOT / "data" / "profiles.json"
SCHEMA_VERSION = 1


def fail(message: str) -> None:
    print(f"SNAPSHOT MERGE FAILED: {message}", file=sys.stderr)
    raise SystemExit(1)


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def normalize_captured_at(value: object) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError("capturedAt must be a non-empty string")
    raw = value.strip()
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"capturedAt is not ISO-8601: {raw!r}") from exc
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def sanitize_entry(raw: object) -> dict:
    if not isinstance(raw, dict):
        raise ValueError("player entry must be an object")
    name = raw.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ValueError("player entry is missing a valid name")
    look = raw.get("look")
    if not isinstance(look, dict):
        raise ValueError(f"{name}: look must be an object")
    p = raw.get("p")
    if not isinstance(p, dict):
        raise ValueError(f"{name}: p must be an object")
    # Only public display fields are allowed in the snapshot. Character cid is
    # stripped from look, and transport fields (t/id) are never copied.
    clean_look = copy.deepcopy({key: value for key, value in look.items() if key != "cid"})
    return {
        "name": name,
        "look": clean_look,
        "p": copy.deepcopy(p),
        "capturedAt": normalize_captured_at(raw.get("capturedAt")),
    }


def load_snapshot(path: Path) -> dict[str, dict]:
    if not path.is_file():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read existing snapshot {path}: {exc}")
    if not isinstance(data, dict) or not isinstance(data.get("players"), dict):
        fail(f"existing snapshot {path} has an invalid shape")
    players: dict[str, dict] = {}
    for key, entry in data["players"].items():
        try:
            clean = sanitize_entry(entry)
        except ValueError as exc:
            fail(f"existing snapshot entry {key!r}: {exc}")
        if clean["name"] != key:
            fail(f"existing snapshot key {key!r} does not match entry name {clean['name']!r}")
        players[key] = clean
    return players


def capture_file_path(raw: str) -> Path:
    path = Path(raw)
    if path.is_dir():
        path = path / "capture.json"
    if not path.is_file():
        fail(f"capture file not found: {raw}")
    return path


def load_capture(path: Path) -> list[dict]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        fail(f"cannot read capture file {path}: {exc}")
    captures = data.get("captures") if isinstance(data, dict) else None
    if not isinstance(captures, list):
        fail(f"capture file {path} lacks a captures array")
    out: list[dict] = []
    for index, item in enumerate(captures):
        if not isinstance(item, dict):
            fail(f"{path} capture #{index + 1} is not an object")
        profile = item.get("profile")
        if not isinstance(profile, dict):
            fail(f"{path} capture #{index + 1} lacks profile object")
        merged = {
            "name": profile.get("name", item.get("name")),
            "look": profile.get("look"),
            "p": profile.get("p"),
            "capturedAt": item.get("capturedAt") or profile.get("capturedAt") or data.get("capturedAt"),
        }
        try:
            out.append(sanitize_entry(merged))
        except ValueError as exc:
            fail(f"{path} capture #{index + 1}: {exc}")
    return out


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("captures", nargs="+", help="capture.json files or capture directories")
    parser.add_argument("--out", default=str(DEFAULT_OUT), help="public snapshot output path")
    args = parser.parse_args()

    out_path = Path(args.out)
    if not out_path.is_absolute():
        out_path = ROOT / out_path

    existing = load_snapshot(out_path)
    players = dict(existing)
    before = set(players)
    processed = 0
    for raw_path in args.captures:
        entries = load_capture(capture_file_path(raw_path))
        for entry in entries:
            players[entry["name"]] = entry
            processed += 1

    if not players:
        fail("no players available to publish")

    snapshot = {
        "schemaVersion": SCHEMA_VERSION,
        "generatedAt": utc_now(),
        "players": {name: players[name] for name in sorted(players)},
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(
        json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
        newline="\n",
    )

    added = len(set(players) - before)
    print(
        f"SNAPSHOT MERGED players={len(players)} added={added} "
        f"retained={len(before)} processed={processed} out={out_path}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
