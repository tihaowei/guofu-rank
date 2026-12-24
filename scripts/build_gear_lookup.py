#!/usr/bin/env python3
"""Build the compact equipment lookup used by the player drawer.

The published wiki is intentionally complete, but the player drawer only needs
the equipment, cards and skills referenced by the current published snapshot.
Keeping this lookup small matters on static hosting: the drawer should not have
to download multi-megabyte category files just to show one player's gear.

The lookup is generated from ``data/wiki/{equipment,cards,skills}.json`` and
``data/profiles.json``.  Every item/card/skill referenced by a player must map
to a wiki record; missing mappings are a hard failure rather than a guessed
translation.  Unknown ids arriving in a future snapshot are handled by the UI
with a raw fallback and an explicit "官方未收录" label.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = ROOT / "data" / "wiki"
PROFILES_FILE = ROOT / "data" / "profiles.json"
OUTPUT_FILE = WIKI_DIR / "gear-lookup.json"

EQUIPMENT_KEYS = (
    "id", "name", "nameS", "en", "desc", "descS", "icon", "slot", "cardSlots",
    "wtype", "base", "bonuses", "jobs", "flags",
)
CARD_KEYS = (
    "id", "name", "nameS", "en", "desc", "descS", "monsterId", "monsterName",
    "compound", "bonuses", "flags", "image", "thumb",
)
SKILL_KEYS = ("id", "name", "nameS", "en")


def _load(path: Path) -> dict:
    try:
        with path.open("r", encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError as exc:
        raise SystemExit(f"GEAR_LOOKUP FAILED: missing {path}") from exc
    except json.JSONDecodeError as exc:
        raise SystemExit(f"GEAR_LOOKUP FAILED: invalid JSON in {path}: {exc}") from exc
    if not isinstance(data, dict):
        raise SystemExit(f"GEAR_LOOKUP FAILED: {path} is not an object")
    return data


def _pick(record: dict, keys: tuple[str, ...]) -> dict:
    out = {}
    for key in keys:
        if key in record and record[key] is not None:
            out[key] = record[key]
    return out


def _card_base(value) -> int | None:
    if value is None or value == "" or isinstance(value, bool):
        return None
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return None
    if number <= 0:
        return None
    base = number % 10000
    return base or None


def collect_references(profiles: dict) -> tuple[set[str], set[str], set[str]]:
    players = profiles.get("players")
    if not isinstance(players, dict):
        raise SystemExit("GEAR_LOOKUP FAILED: data/profiles.json has no players object")
    item_ids: set[str] = set()
    card_ids: set[str] = set()
    skill_ids: set[str] = set()
    for player in players.values():
        if not isinstance(player, dict):
            continue
        p = player.get("p")
        if not isinstance(p, dict):
            continue
        gear = p.get("gear")
        if not isinstance(gear, list):
            continue
        for entry in gear:
            if not isinstance(entry, dict):
                continue
            item_id = entry.get("itemId")
            if item_id is not None and str(item_id).strip() != "":
                item_ids.add(str(item_id).strip())
            cards = entry.get("cards")
            if isinstance(cards, list):
                for card in cards:
                    base = _card_base(card)
                    if base is not None:
                        card_ids.add(str(base))
            affixes = entry.get("affixes")
            if isinstance(affixes, list):
                for affix in affixes:
                    if isinstance(affix, dict):
                        skill = affix.get("skill")
                        if skill is not None and str(skill).strip() != "":
                            skill_ids.add(str(skill).strip())
    return item_ids, card_ids, skill_ids


def build_lookup(root: Path = ROOT) -> tuple[dict, dict]:
    wiki_dir = root / "data" / "wiki"
    profiles = _load(root / "data" / "profiles.json")
    meta = _load(wiki_dir / "meta.json")
    equipment_doc = _load(wiki_dir / "equipment.json")
    cards_doc = _load(wiki_dir / "cards.json")
    skills_doc = _load(wiki_dir / "skills.json")

    equipment_items = equipment_doc.get("items")
    card_items = cards_doc.get("items")
    skill_items = skills_doc.get("items")
    if not all(isinstance(items, list) for items in (equipment_items, card_items, skill_items)):
        raise SystemExit("GEAR_LOOKUP FAILED: wiki category items are missing")

    item_ids, card_ids, skill_ids = collect_references(profiles)
    equipment_by_id = {str(record.get("id")): record for record in equipment_items if isinstance(record, dict)}
    cards_by_id = {str(record.get("id")): record for record in card_items if isinstance(record, dict)}
    skills_by_id = {str(record.get("id")): record for record in skill_items if isinstance(record, dict)}

    missing_items = sorted(item_ids - equipment_by_id.keys())
    missing_cards = sorted(card_ids - cards_by_id.keys())
    missing_skills = sorted(skill_ids - skills_by_id.keys())
    if missing_items or missing_cards or missing_skills:
        parts = []
        if missing_items:
            parts.append(f"equipment={missing_items}")
        if missing_cards:
            parts.append(f"cards={missing_cards}")
        if missing_skills:
            parts.append(f"skills={missing_skills}")
        raise SystemExit("GEAR_LOOKUP FAILED: unmapped profile references: " + "; ".join(parts))

    equipment = {
        item_id: _pick(equipment_by_id[item_id], EQUIPMENT_KEYS)
        for item_id in sorted(equipment_by_id.keys() & item_ids, key=lambda value: int(value) if value.isdigit() else value)
    }
    cards = {
        card_id: _pick(cards_by_id[card_id], CARD_KEYS)
        for card_id in sorted(cards_by_id.keys() & card_ids, key=lambda value: int(value) if value.isdigit() else value)
    }
    skills = {
        skill_id: _pick(skills_by_id[skill_id], SKILL_KEYS)
        for skill_id in sorted(skills_by_id.keys() & skill_ids)
    }
    source = meta.get("source") if isinstance(meta.get("source"), dict) else {}
    payload = {
        "schemaVersion": 1,
        "sourceVersion": source.get("version"),
        "equipment": equipment,
        "cards": cards,
        "skills": skills,
    }
    stats = {
        "equipment": len(equipment),
        "cards": len(cards),
        "skills": len(skills),
    }
    return payload, stats


def write_lookup(root: Path = ROOT) -> tuple[Path, dict, int]:
    payload, stats = build_lookup(root)
    output = root / "data" / "wiki" / "gear-lookup.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(payload, ensure_ascii=False, separators=(",", ":")) + "\n"
    output.write_text(text, encoding="utf-8")
    return output, stats, len(text.encode("utf-8"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="repository root")
    args = parser.parse_args()
    output, stats, size = write_lookup(args.root)
    digest = hashlib.sha256(output.read_bytes()).hexdigest()
    print(
        "GEAR_LOOKUP"
        f" equipment={stats['equipment']}"
        f" cards={stats['cards']}"
        f" skills={stats['skills']}"
        f" bytes={size}"
        f" sha256={digest}"
        f" out={output}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
