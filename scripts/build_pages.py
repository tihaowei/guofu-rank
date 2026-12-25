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
WIKI_DIR = ROOT / "data" / "wiki"
WIKI_CATEGORIES = (
    "jobs",
    "skills",
    "talents",
    "equipment",
    "items",
    "cards",
    "monsters",
    "stages",
    "maps",
    "pets",
)
SNAPSHOT_ENTRY_KEYS = {"name", "look", "p", "capturedAt"}
SOURCE_FILES = (
    "index.html",
    "styles.css",
    "app.js",
    "i18n.js",
    "wiki.html",
    "wiki.css",
    "wiki.js",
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


def validate_text_list(value: object, label: str, *, allow_empty: bool = False) -> list[str]:
    if not isinstance(value, list):
        fail(f"{label} must be a list of strings")
    if not allow_empty and not value:
        fail(f"{label} must not be empty")
    if any(not isinstance(line, str) or not line.strip() for line in value):
        fail(f"{label} must contain non-empty strings")
    return value


def validate_tier_rows(value: object, label: str) -> list[list[str]]:
    if not isinstance(value, list) or len(value) != 12:
        fail(f"{label} must contain exactly 12 tiers")
    for index, row in enumerate(value, start=1):
        validate_text_list(row, f"{label}[{index}]")
    return value


def validate_optional_paired_text(
    record: dict, base_key: str, label: str, *, allow_empty: bool = True
) -> None:
    if base_key not in record:
        return
    primary = record.get(base_key)
    secondary = record.get(base_key + "S")
    if primary is not None:
        lines = validate_text_list(primary, f"{label}.{base_key}", allow_empty=allow_empty)
        if secondary is not None:
            localized = validate_text_list(
                secondary, f"{label}.{base_key}S", allow_empty=allow_empty
            )
            if len(localized) != len(lines):
                fail(f"{label}.{base_key}S length does not match {base_key}")
    elif secondary is not None:
        fail(f"{label}.{base_key}S is present without {base_key}")


def validate_optional_desc_zh(record: dict, label: str) -> None:
    """descZh (traditional) and descZhS (simplified) are non-official translations."""
    trad = record.get("descZh")
    simp = record.get("descZhS")
    if trad is None and simp is None:
        return
    if trad is None or simp is None:
        fail(f"{label} descZh/descZhS must be present together")
    if not isinstance(trad, str) or not trad.strip() or not isinstance(simp, str) or not simp.strip():
        fail(f"{label} descZh/descZhS must be non-empty strings")
    official = record.get("desc")
    if not isinstance(official, str) or not official.strip():
        fail(f"{label} descZh/descZhS present without an official desc")
    if (
        len(trad.split("\n")) != len(simp.split("\n"))
        or len(official.split("\n")) != len(simp.split("\n"))
    ):
        fail(f"{label} descZh/descZhS line count does not match the official desc")


def validate_optional_tier_effects(record: dict, label: str) -> None:
    primary = record.get("tierEffects")
    secondary = record.get("tierEffectsS")
    if primary is not None:
        rows = validate_tier_rows(primary, f"{label}.tierEffects")
        if secondary is not None:
            localized = validate_tier_rows(secondary, f"{label}.tierEffectsS")
            if len(localized) != len(rows):
                fail(f"{label}.tierEffectsS length does not match tierEffects")
            for index, (trad_row, simp_row) in enumerate(zip(rows, localized), start=1):
                if len(trad_row) != len(simp_row):
                    fail(f"{label}.tierEffectsS[{index}] length does not match tierEffects")
    elif secondary is not None:
        fail(f"{label}.tierEffectsS is present without tierEffects")


def validate_optional_wtype_names(record: dict, label: str) -> None:
    wtype = record.get("wtype")
    trad = record.get("wtypeName")
    simp = record.get("wtypeNameS")
    if wtype is not None:
        if not isinstance(trad, str) or not trad.strip():
            fail(f"{label}.wtypeName must be a non-empty string when wtype is present")
    elif trad is not None:
        fail(f"{label}.wtypeName is present without wtype")
    for key, value in (("wtypeName", trad), ("wtypeNameS", simp)):
        if value is not None and (not isinstance(value, str) or not value.strip()):
            fail(f"{label}.{key} must be a non-empty string or null")
    if simp is not None and trad is None:
        fail(f"{label}.wtypeNameS is present without wtypeName")


def load_wiki_files() -> tuple[dict[str, bytes], dict]:
    if not WIKI_DIR.is_dir():
        fail(f"missing wiki data directory: {WIKI_DIR}")
    meta_path = WIKI_DIR / "meta.json"
    index_path = WIKI_DIR / "index.json"
    if not meta_path.is_file() or not index_path.is_file():
        fail("data/wiki requires meta.json and index.json")
    try:
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        index = json.loads(index_path.read_text(encoding="utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"data/wiki meta/index is not valid UTF-8 JSON: {exc}")
    if meta.get("schemaVersion") != 1 or index.get("schemaVersion") != 1:
        fail("data/wiki meta.json and index.json must have schemaVersion 1")
    categories = meta.get("categories")
    if not isinstance(categories, dict) or set(categories) != set(WIKI_CATEGORIES):
        fail(f"data/wiki categories must be exactly {sorted(WIKI_CATEGORIES)}")
    index_items = index.get("items")
    if not isinstance(index_items, list) or not index_items:
        fail("data/wiki/index.json must contain a non-empty items list")
    if index.get("count") != len(index_items):
        fail("data/wiki/index.json count does not match its items length")

    wiki_files: dict[str, bytes] = {}
    for path in sorted(WIKI_DIR.rglob("*")):
        if path.is_file():
            rel = path.relative_to(WIKI_DIR).as_posix()
            wiki_files[rel] = path.read_bytes()

    total = 0
    category_items: dict[str, list[dict]] = {}
    for cat in WIKI_CATEGORIES:
        rel = f"{cat}.json"
        if rel not in wiki_files:
            fail(f"missing wiki category file: data/wiki/{rel}")
        try:
            data = json.loads(wiki_files[rel].decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            fail(f"data/wiki/{rel} is not valid UTF-8 JSON: {exc}")
        if data.get("schemaVersion") != 1 or data.get("cat") != cat:
            fail(f"data/wiki/{rel} has an invalid schemaVersion/cat")
        items = data.get("items")
        if not isinstance(items, list) or data.get("count") != len(items):
            fail(f"data/wiki/{rel} count does not match its items length")
        if meta.get("counts", {}).get(cat) != len(items):
            fail(f"data/wiki/meta.json count for {cat} does not match {rel}")
        seen_ids: set[str] = set()
        for entry in items:
            if not isinstance(entry, dict) or not entry.get("id") or not entry.get("name"):
                fail(f"data/wiki/{rel} has an entry without id/name")
            record_id = str(entry["id"])
            if record_id in seen_ids:
                fail(f"data/wiki/{rel} has a duplicate id: {record_id}")
            seen_ids.add(record_id)
            if cat == "cards":
                validate_text_list(entry.get("effects"), f"data/wiki/cards.json#{record_id}.effects")
                validate_optional_paired_text(
                    entry, "effects", f"data/wiki/cards.json#{record_id}", allow_empty=False
                )
            elif cat == "equipment":
                validate_optional_paired_text(
                    entry, "effects", f"data/wiki/equipment.json#{record_id}", allow_empty=True
                )
                validate_optional_tier_effects(entry, f"data/wiki/equipment.json#{record_id}")
                validate_optional_wtype_names(entry, f"data/wiki/equipment.json#{record_id}")
            if cat in ("equipment", "items", "cards"):
                validate_optional_desc_zh(entry, f"data/wiki/{rel}#{record_id}")
        category_items[cat] = items
        total += len(items)

    if len(index_items) != total:
        fail(f"data/wiki/index.json count {len(index_items)} != category total {total}")
    asset_paths = set()
    for entry in index_items:
        if not isinstance(entry, dict) or entry.get("cat") not in WIKI_CATEGORIES:
            fail("data/wiki/index.json has an entry with an invalid cat")
        if not entry.get("id") or not entry.get("name") or "search" not in entry:
            fail("data/wiki/index.json has an entry without id/name/search")
        for key in ("icon", "image"):
            ref = entry.get(key)
            if ref:
                if not isinstance(ref, str) or not ref.startswith("assets/") or ".." in ref:
                    fail(f"data/wiki/index.json has an invalid asset reference: {ref!r}")
                asset_paths.add(ref)
    for ref in sorted(asset_paths):
        if ref not in wiki_files:
            fail(f"data/wiki asset referenced by index is missing: {ref}")
    if any(not rel.endswith((".json", ".png", ".webp", ".svg")) for rel in wiki_files):
        fail("data/wiki contains an unexpected file type")
    if any('"cid"' in data.decode("utf-8", "ignore") for data in wiki_files.values() if data[:1] == b"{"):
        fail("data/wiki leaks a private cid field")

    lookup_rel = "gear-lookup.json"
    if lookup_rel not in wiki_files:
        fail("missing data/wiki/gear-lookup.json (run scripts/build_gear_lookup.py)")
    try:
        lookup = json.loads(wiki_files[lookup_rel].decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        fail(f"data/wiki/{lookup_rel} is not valid UTF-8 JSON: {exc}")
    if not isinstance(lookup, dict) or lookup.get("schemaVersion") != 3:
        fail("data/wiki/gear-lookup.json must have schemaVersion 3")
    if lookup.get("sourceVersion") != meta.get("source", {}).get("version"):
        fail("data/wiki/gear-lookup.json sourceVersion does not match meta.json")
    known_ids = {
        cat: {str(entry["id"]) for entry in category_items.get(cat, [])}
        for cat in ("equipment", "cards", "skills", "talents", "pets", "jobs")
    }
    lookup_sections = {}
    for key in ("equipment", "cards", "skills"):
        section = lookup.get(key)
        if not isinstance(section, dict):
            fail(f"data/wiki/gear-lookup.json section {key} must be an object")
        for record_id, record in section.items():
            label = f"data/wiki/gear-lookup.json {key}#{record_id}"
            if not isinstance(record, dict) or not str(record.get("id", record_id)) == str(record_id):
                fail(f"data/wiki/gear-lookup.json has an invalid {key} record: {record_id}")
            if not isinstance(record.get("name"), str) and not isinstance(record.get("en"), str):
                fail(f"data/wiki/gear-lookup.json {key} record has no name/en: {record_id}")
            if str(record_id) not in known_ids[key]:
                fail(f"data/wiki/gear-lookup.json {key} record is not in data/wiki/{key}.json: {record_id}")
            if key == "cards":
                validate_text_list(record.get("effects"), f"{label}.effects")
                validate_optional_paired_text(record, "effects", label, allow_empty=False)
            elif key == "equipment":
                validate_optional_paired_text(record, "effects", label, allow_empty=True)
                validate_optional_tier_effects(record, label)
                validate_optional_wtype_names(record, label)
        lookup_sections[key] = len(section)
    for key in ("talents", "pets", "jobs"):
        section = lookup.get(key)
        if not isinstance(section, dict):
            fail(f"data/wiki/gear-lookup.json section {key} must be an object")
        for record_id, record in section.items():
            if not isinstance(record, dict) or not str(record.get("id", record_id)) == str(record_id):
                fail(f"data/wiki/gear-lookup.json has an invalid {key} record: {record_id}")
            if not isinstance(record.get("name"), str) and not isinstance(record.get("en"), str):
                fail(f"data/wiki/gear-lookup.json {key} record has no name/en: {record_id}")
            if str(record_id) not in known_ids[key]:
                fail(f"data/wiki/gear-lookup.json {key} record is not in data/wiki/{key}.json: {record_id}")
    official_summary = {
        "cardsWithEffects": sum(
            1 for item in category_items["cards"] if isinstance(item.get("effects"), list) and item["effects"]
        ),
        "equipmentWithEffects": sum(
            1
            for item in category_items["equipment"]
            if isinstance(item.get("effects"), list) and item["effects"]
        ),
        "equipmentWithTierEffects": sum(
            1
            for item in category_items["equipment"]
            if isinstance(item.get("tierEffects"), list) and item["tierEffects"]
        ),
        "equipmentWithWtypeName": sum(
            1 for item in category_items["equipment"] if isinstance(item.get("wtypeName"), str) and item["wtypeName"]
        ),
    }
    snapshot = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    for player in snapshot.get("players", {}).values():
        look = player.get("look") if isinstance(player.get("look"), dict) else {}
        for key in ("job", "promotion"):
            value = look.get(key)
            if value is not None and str(value).strip() != "" and str(value) not in lookup["jobs"]:
                fail(f"data/wiki/gear-lookup.json misses job {value} used by the snapshot")
        pet = look.get("pet")
        # Pets absent from the exported wiki pack (for example picky_acc) are
        # intentionally omitted from gear-lookup; the drawer falls back to the
        # raw official value instead of inventing a name.
        if pet is not None and str(pet).strip() != "" and str(pet) not in lookup["pets"]:
            print(f"note: snapshot pet {pet} is not in the exported wiki pack; using raw id")
        for talent_id in ((player.get("p") or {}).get("talents") or {}):
            if str(talent_id) not in lookup["talents"]:
                fail(f"data/wiki/gear-lookup.json misses talent {talent_id} used by the snapshot")
        for entry in (player.get("p") or {}).get("gear") or []:
            if not isinstance(entry, dict):
                continue
            item_id = str(entry.get("itemId"))
            if item_id not in lookup["equipment"]:
                fail(f"data/wiki/gear-lookup.json misses equipment {item_id} used by the snapshot")
            for card in entry.get("cards") or []:
                if card is None or isinstance(card, bool):
                    continue
                try:
                    raw = int(str(card))
                except (TypeError, ValueError):
                    fail(f"data/wiki/gear-lookup.json cannot parse card instance {card!r}")
                if raw <= 0:
                    fail(f"data/wiki/gear-lookup.json has a non-positive card instance {card!r}")
                base = raw % 10000
                if str(raw) not in lookup["cards"] and (not base or str(base) not in lookup["cards"]):
                    fail(
                        f"data/wiki/gear-lookup.json misses card {raw} "
                        f"(base {base}) used by the snapshot"
                    )
            for affix in entry.get("affixes") or []:
                if isinstance(affix, dict) and affix.get("skill"):
                    skill = str(affix["skill"])
                    if skill not in lookup["skills"]:
                        fail(f"data/wiki/gear-lookup.json misses skill {skill} used by the snapshot")

    wiki_hash = hashlib.sha256()
    for rel, data in wiki_files.items():
        wiki_hash.update(rel.encode("utf-8"))
        wiki_hash.update(b"\0")
        wiki_hash.update(data)
        wiki_hash.update(b"\0")
    summary = {
        "counts": {cat: meta["counts"][cat] for cat in WIKI_CATEGORIES},
        "indexCount": len(index_items),
        "gearLookup": lookup_sections,
        "official": official_summary,
        "files": len(wiki_files),
        "bytes": sum(len(data) for data in wiki_files.values()),
        "sha256": wiki_hash.hexdigest(),
    }
    return wiki_files, summary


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
    wiki_files, wiki_summary = load_wiki_files()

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
    for name in (
        "index.html",
        "styles.css",
        "app.js",
        "i18n.js",
        "wiki.html",
        "wiki.css",
        "wiki.js",
        "favicon.svg",
    ):
        version_hash.update(name.encode("utf-8"))
        version_hash.update(b"\0")
        version_hash.update(sources[name])
        version_hash.update(b"\0")
    version_hash.update(config_out.encode("utf-8"))
    version_hash.update(b"data/profiles.json\0")
    version_hash.update(snapshot_bytes)
    version_hash.update(b"data/wiki\0")
    version_hash.update(wiki_summary["sha256"].encode("ascii"))
    version = version_hash.hexdigest()[:10]

    index_out = texts["index.html"].replace("__BUILD_VERSION__", version)
    if "__BUILD_VERSION__" in index_out:
        fail("unreplaced __BUILD_VERSION__ remains in index.html")
    wiki_out = texts["wiki.html"].replace("__BUILD_VERSION__", version)
    if "__BUILD_VERSION__" in wiki_out:
        fail("unreplaced __BUILD_VERSION__ remains in wiki.html")

    app_out, import_count = re.subn(
        r"(from\s+['\"]\./i18n\.js)(['\"])",
        rf"\1?v={version}\2",
        texts["app.js"],
        count=1,
    )
    if import_count != 1:
        fail("could not find the ./i18n.js import in src/app.js")
    wiki_out_js, wiki_import_count = re.subn(
        r"(from\s+['\"]\./i18n\.js)(['\"])",
        rf"\1?v={version}\2",
        texts["wiki.js"],
        count=1,
    )
    if wiki_import_count != 1:
        fail("could not find the ./i18n.js import in src/wiki.js")

    outputs: dict[str, bytes] = {
        "index.html": index_out.encode("utf-8"),
        "styles.css": sources["styles.css"],
        "app.js": app_out.encode("utf-8"),
        "i18n.js": sources["i18n.js"],
        "wiki.html": wiki_out.encode("utf-8"),
        "wiki.css": sources["wiki.css"],
        "wiki.js": wiki_out_js.encode("utf-8"),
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
        "wiki.css": f"./wiki.css?v={version}",
        "wiki.js": f"./wiki.js?v={version}",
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
    for key in ("styles.css", "wiki.css", "config.js", "wiki.js", "favicon.svg"):
        if expected_refs[key] not in wiki_out:
            fail(f"dist/wiki.html lacks versioned {key} reference")
    if expected_refs["i18n.js"] not in wiki_out_js:
        fail("dist/wiki.js lacks versioned i18n.js import")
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
    for rel, data in wiki_files.items():
        destination = dist / "data" / "wiki" / rel
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(data)
        if not destination.is_file() or destination.stat().st_size != len(data):
            fail(f"failed to write {destination}")

    manifest = {
        "version": version,
        "builtAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "relayBase": relay_base,
        "dev": bool(args.dev),
        "wiki": wiki_summary,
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
        f"out={dist} files={len(outputs) + 1} wikiFiles={wiki_summary['files']} "
        f"wikiBytes={wiki_summary['bytes']}"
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
