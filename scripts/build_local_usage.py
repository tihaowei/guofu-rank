#!/usr/bin/env python3
"""Build the offline "本地快照使用情况" aggregate for the wiki.

Reads data/profiles.json (the same public snapshot used by the player drawer)
and writes data/wiki/local-usage.json. No network requests are involved.
The aggregate is intentionally separate from the official wiki records: the
wiki labels it as coming from the local snapshot, never as official data.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROFILES_FILE = ROOT / "data" / "profiles.json"
OUT_FILE = ROOT / "data" / "wiki" / "local-usage.json"


def base_card_id(value):
    try:
        return str(int(value) % 10000)
    except (TypeError, ValueError):
        return str(value)


def main() -> int:
    profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    players = profiles.get("players", {}) or {}
    if not isinstance(players, dict) or not players:
        raise SystemExit("LOCAL_USAGE FAILED: data/profiles.json has no players object")

    cats: dict[str, dict[str, dict]] = {
        "jobs": {},
        "pets": {},
        "equipment": {},
        "items": {},
        "cards": {},
        "skills": {},
        "talents": {},
    }

    def add(cat: str, key: str, name: str, amount: int = 1, variant: str | None = None):
        if key is None or str(key) == "":
            return
        key = str(key)
        bucket = cats[cat].setdefault(key, {"players": [], "occurrences": 0})
        if name not in bucket["players"]:
            bucket["players"].append(name)
        bucket["occurrences"] += amount
        if variant is not None:
            variants = bucket.setdefault("variants", {})
            sub = variants.setdefault(str(variant), {"players": [], "occurrences": 0})
            if name not in sub["players"]:
                sub["players"].append(name)
            sub["occurrences"] += amount

    for name, player in players.items():
        look = player.get("look", {}) or {}
        p = player.get("p", {}) or {}

        for job in (look.get("job"), look.get("promotion")):
            if job:
                add("jobs", job, name)
        if look.get("pet"):
            add("pets", look["pet"], name)

        for gear in p.get("gear", []) or []:
            if not isinstance(gear, dict):
                continue
            gid = gear.get("itemId")
            if gid not in (None, ""):
                add("equipment", gid, name)
                add("items", gid, name)
            for card in gear.get("cards", []) or []:
                try:
                    raw = str(int(card))
                except (TypeError, ValueError):
                    raw = str(card)
                if raw in ("", "0"):
                    continue
                add("cards", base_card_id(raw), name, variant=raw)
            for affix in gear.get("affixes", []) or []:
                if isinstance(affix, dict) and affix.get("skill") not in (None, ""):
                    add("skills", affix["skill"], name)

        talents = p.get("talents") or {}
        if isinstance(talents, dict):
            for tid, rank in talents.items():
                try:
                    amount = max(1, int(rank))
                except (TypeError, ValueError):
                    amount = 1
                add("talents", tid, name, amount=amount)

    for bucket in cats.values():
        for entry in bucket.values():
            entry["players"].sort()
            entry["occurrences"] = int(entry["occurrences"])
            if "variants" in entry:
                for sub in entry["variants"].values():
                    sub["players"].sort()

    payload = {
        "schemaVersion": 1,
        "generatedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "source": "本地玩家快照（data/profiles.json）",
        "playerCount": len(players),
        "categories": cats,
    }
    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    OUT_FILE.write_text(json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8", newline="\n")
    print(f"LOCAL_USAGE OK players={len(players)} " + " ".join(f"{k}={len(v)}" for k, v in cats.items()))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
