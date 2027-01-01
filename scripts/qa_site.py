#!/usr/bin/env python3
"""Static contract QA for the RO-Guofu Pages site and relay."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent

CATS = [
    "power", "kafra", "level", "job", "stage",
    "kills", "tower", "onlineD", "onlineW", "online",
]
JOBS = [
    "all", "swordsman", "archer", "thief", "mage", "acolyte",
    "ninja", "gunslinger", "taekwon", "merchant", "super_novice",
]
REQUIRED_IDS = [
    "skipLink", "brandLink", "brandName", "brandSub", "langGroup", "langHans",
    "langHansFull", "langHansShort", "langHant", "langHantFull", "langHantShort",
    "themeLabel", "themeSelect", "heroTitle", "heroEyebrow", "heroLede", "statusDot",
    "metaTimeLabel", "dataTime", "freshnessText", "totalText", "refreshBtn", "refreshLabel",
    "boardHeading", "catTabs", "jobLabel", "jobSelect", "catDesc", "rankPanel", "notice",
    "rankTable", "tableCaption", "thRank", "thPlayer", "thJob", "thValue", "thExtra",
    "rankBody", "statePanel", "capNote", "shownNote", "liveRegion", "footerSource",
    "buildVersion", "main", "drawerLayer", "drawerBackdrop", "playerDrawer",
    "drawerTitle", "drawerSubtitle", "drawerMonogram", "drawerClose", "drawerUpdated",
    "drawerTabsWrap", "drawerTabs", "drawerRefresh", "drawerRefreshLabel", "drawerBody", "drawerLive",
]
SECRET_PATTERNS = [
    re.compile(r"\bghp_[A-Za-z0-9]{20,}"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/\-]{20,}"),
    re.compile(r"(?i)\b(?:api[_-]?token|secret[_-]?key|password)\s*[:=]\s*['\"][^'\"]{8,}"),
]


def extract_lang_keys(i18n_text: str, lang: str, next_lang: str | None) -> set[str]:
    start = i18n_text.find(f"'{lang}': {{")
    if start < 0:
        return set()
    body = i18n_text[start:]
    if next_lang:
        boundary = body.find(f"'{next_lang}': {{")
        if boundary >= 0:
            body = body[:boundary]
    else:
        boundary = body.find("\n  },\n};")
        if boundary >= 0:
            body = body[:boundary]
    keys = set(re.findall(r"^\s*'([^']+)':\s", body, flags=re.MULTILINE))
    keys.discard("zh-Hans")
    keys.discard("zh-Hant")
    return keys


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dist", default=str(ROOT / "dist"))
    parser.add_argument(
        "--allow-local",
        action="store_true",
        help="accept a dev build whose relayBase is http://127.0.0.1:8787 or localhost",
    )
    args = parser.parse_args()
    dist = Path(args.dist)
    if not dist.is_absolute():
        dist = ROOT / dist

    checks = 0
    failures: list[str] = []

    def check(name: str, condition: bool, detail: str = "") -> None:
        nonlocal checks
        checks += 1
        if condition:
            print(f"[ok] {name}")
        else:
            print(f"[FAIL] {name}: {detail}")
            failures.append(name)

    def read(name: str) -> str:
        return (dist / name).read_text(encoding="utf-8")

    required = [
        "index.html", "styles.css", "app.js", "i18n.js", "config.js",
        "favicon.svg", "wiki.html", "wiki.css", "wiki.js",
        "build.json", "data/profiles.json", "data/wiki/meta.json", "data/wiki/index.json",
    ]
    missing = [name for name in required if not (dist / name).is_file()]
    check("dist.required_files", not missing, f"missing={missing}")
    if missing:
        print(f"QA_SITE CHECKS={checks} FAILS={len(failures)}")
        return 1

    index_text = read("index.html")
    css_text = read("styles.css")
    app_text = read("app.js")
    i18n_text = read("i18n.js")
    config_text = read("config.js")
    favicon = read("favicon.svg")
    wiki_html = read("wiki.html")
    wiki_css = read("wiki.css")
    wiki_js = read("wiki.js")
    try:
        manifest = json.loads(read("build.json"))
    except json.JSONDecodeError as exc:
        check("build.json.parse", False, str(exc))
        manifest = {}

    version = manifest.get("version", "")
    relay_base = manifest.get("relayBase", "")
    dev = bool(manifest.get("dev"))
    check("build.version_format", bool(re.fullmatch(r"[0-9a-f]{10}", version)), f"version={version!r}")
    check("build.relay_base_present", bool(relay_base), "relayBase is empty")

    manifest_files = {item.get("path"): item for item in manifest.get("files", [])}
    check(
        "build.file_list",
        set(manifest_files) == {
            "index.html", "styles.css", "app.js", "i18n.js", "wiki.html",
            "wiki.css", "wiki.js", "config.js", "favicon.svg", "data/profiles.json",
        },
        f"files={sorted(manifest_files)}",
    )
    hash_ok = True
    hash_detail = []
    for name, item in manifest_files.items():
        data = (dist / name).read_bytes()
        if item.get("bytes") != len(data) or item.get("sha256") != hashlib.sha256(data).hexdigest():
            hash_ok = False
            hash_detail.append(name)
    check("build.file_hashes", hash_ok, f"mismatch={hash_detail}")

    placeholders = ("__BUILD_VERSION__", "REPLACE_WITH", "YOUR_WORKER", "YOUR_DOMAIN", "<account>")
    found_placeholders = [
        name for name, text in {
            "index.html": index_text, "styles.css": css_text, "app.js": app_text,
            "i18n.js": i18n_text, "config.js": config_text, "favicon.svg": favicon,
            "wiki.html": wiki_html, "wiki.css": wiki_css, "wiki.js": wiki_js,
            "build.json": read("build.json"),
        }.items()
        if any(marker in text for marker in placeholders)
    ]
    check("build.no_placeholders", not found_placeholders, f"files={found_placeholders}")

    snapshot_text = read("data/profiles.json")
    try:
        snapshot = json.loads(snapshot_text)
    except json.JSONDecodeError as exc:
        check("snapshot.json_parse", False, str(exc))
        snapshot = {}
    players = snapshot.get("players") if isinstance(snapshot, dict) else None
    check(
        "snapshot.schema",
        isinstance(players, dict)
        and bool(players)
        and snapshot.get("schemaVersion") == 1
        and isinstance(snapshot.get("generatedAt"), str),
        f"players={len(players) if isinstance(players, dict) else 'invalid'}",
    )
    snapshot_bad = []
    if isinstance(players, dict):
        for key, entry in players.items():
            if (
                not isinstance(entry, dict)
                or set(entry) != {"name", "look", "p", "capturedAt"}
                or entry.get("name") != key
                or not isinstance(entry.get("look"), dict)
                or not isinstance(entry.get("p"), dict)
                or "cid" in entry.get("look", {})
                or not isinstance(entry.get("capturedAt"), str)
                or not re.match(r"^\d{4}-\d{2}-\d{2}T", entry.get("capturedAt", ""))
            ):
                snapshot_bad.append(str(key))
    check("snapshot.public_fields_only", not snapshot_bad, f"bad={snapshot_bad[:5]}")
    check(
        "snapshot.stable_public_shape",
        all(
            set(entry["look"]) <= {
                "job", "promotion", "gender", "hair", "hairColor", "cloth",
                "equip", "pet", "jl",
            }
            for entry in (players or {}).values()
            if isinstance(entry, dict) and isinstance(entry.get("look"), dict)
        ),
        "unexpected look field in snapshot",
    )

    wiki_cats = ["jobs", "skills", "talents", "equipment", "items", "cards", "monsters", "stages", "maps", "pets"]
    expected_wiki_counts = {
        "jobs": 40, "skills": 297, "talents": 3013, "equipment": 961, "items": 1220,
        "cards": 5472, "monsters": 473, "stages": 110, "maps": 45, "pets": 56,
    }
    try:
        wiki_meta = json.loads(read("data/wiki/meta.json"))
        wiki_index = json.loads(read("data/wiki/index.json"))
    except json.JSONDecodeError as exc:
        check("wiki.json_parse", False, str(exc))
        wiki_meta, wiki_index = {}, {}
    wiki_index_items = wiki_index.get("items", []) if isinstance(wiki_index, dict) else []
    wiki_index_keys = [(str(entry.get("cat")), str(entry.get("id"))) for entry in wiki_index_items]
    check(
        "wiki.meta_contract",
        isinstance(wiki_meta, dict)
        and wiki_meta.get("schemaVersion") == 1
        and wiki_meta.get("counts") == expected_wiki_counts
        and isinstance(wiki_meta.get("source"), dict)
        and bool(wiki_meta.get("source", {}).get("version")),
        f"counts={wiki_meta.get('counts')} source={wiki_meta.get('source')}",
    )
    check(
        "wiki.index_contract",
        isinstance(wiki_index, dict)
        and wiki_index.get("count") == len(wiki_index_items) == 11687
        and len(wiki_index_keys) == len(set(wiki_index_keys))
        and all(
            isinstance(entry, dict)
            and entry.get("cat") in wiki_cats
            and isinstance(entry.get("id"), str) and entry.get("id")
            and isinstance(entry.get("name"), str) and entry.get("name")
            and isinstance(entry.get("search"), str)
            for entry in wiki_index_items
        ),
        f"count={len(wiki_index_items)} unique={len(set(wiki_index_keys))}",
    )
    wiki_cat_bad: list[str] = []
    wiki_ref_bad: list[str] = []
    wiki_actual_counts: dict[str, int] = {}
    wiki_cat_items: dict[str, list[dict]] = {}
    wiki_present = 0
    for cat in wiki_cats:
        path = dist / "data" / "wiki" / f"{cat}.json"
        if not path.is_file():
            wiki_cat_bad.append(f"{cat}:missing")
            continue
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            wiki_cat_bad.append(f"{cat}:parse")
            continue
        items = payload.get("items", []) if isinstance(payload, dict) else []
        wiki_cat_items[cat] = [item for item in items if isinstance(item, dict)]
        ids = [str(item.get("id")) for item in items if isinstance(item, dict)]
        wiki_actual_counts[cat] = len(items)
        if payload.get("cat") != cat or payload.get("count") != len(items):
            wiki_cat_bad.append(f"{cat}:count-meta")
        if len(ids) != len(set(ids)) or any(not value for value in ids):
            wiki_cat_bad.append(f"{cat}:ids")
        for item in items:
            if not isinstance(item, dict):
                wiki_cat_bad.append(f"{cat}:item-shape")
                continue
            for key in ("icon", "image", "thumb"):
                ref = item.get(key)
                if isinstance(ref, str) and ref:
                    target = dist / "data" / "wiki" / ref
                    if ref.startswith(("http://", "https://", "//", "../")) or not target.is_file() or target.stat().st_size <= 0:
                        wiki_ref_bad.append(f"{cat}:{item.get('id')}:{key}:{ref}")
                    else:
                        wiki_present += 1
            for branch in item.get("branches", []) or []:
                ref = branch.get("icon") if isinstance(branch, dict) else None
                if isinstance(ref, str) and ref:
                    target = dist / "data" / "wiki" / ref
                    if not target.is_file() or target.stat().st_size <= 0:
                        wiki_ref_bad.append(f"{cat}:{item.get('id')}:branch-icon:{ref}")
    for entry in wiki_index_items:
        for key in ("icon", "image"):
            ref = entry.get(key) if isinstance(entry, dict) else None
            if isinstance(ref, str) and ref:
                target = dist / "data" / "wiki" / ref
                if ref.startswith(("http://", "https://", "//", "../")) or not target.is_file():
                    wiki_ref_bad.append(f"index:{entry.get('cat')}:{entry.get('id')}:{key}:{ref}")
    check("wiki.category_files", not wiki_cat_bad, f"bad={wiki_cat_bad[:8]}")
    check("wiki.category_counts", wiki_actual_counts == expected_wiki_counts, f"counts={wiki_actual_counts}")
    check("wiki.asset_references_exist", not wiki_ref_bad, f"missing={len(wiki_ref_bad)} sample={wiki_ref_bad[:5]}")
    cards_items = wiki_cat_items.get("cards", [])
    equipment_items = wiki_cat_items.get("equipment", [])
    cards_official_bad = [
        str(item.get("id"))
        for item in cards_items
        if not isinstance(item.get("effects"), list)
        or not item.get("effects")
        or any(not isinstance(line, str) or not line.strip() for line in item.get("effects") or [])
    ]
    cards_localized_bad = [
        str(item.get("id"))
        for item in cards_items
        if item.get("effectsS") is not None
        and (
            not isinstance(item.get("effectsS"), list)
            or len(item.get("effectsS") or []) != len(item.get("effects") or [])
        )
    ]
    check(
        "wiki.cards_official_effects",
        len(cards_items) == 5472 and not cards_official_bad and not cards_localized_bad,
        f"cards={len(cards_items)} missing={cards_official_bad[:5]} localizedBad={cards_localized_bad[:5]}",
    )
    equipment_official = {
        "effects": sum(
            1 for item in equipment_items
            if isinstance(item.get("effects"), list) and item.get("effects")
        ),
        "tierEffects": sum(
            1 for item in equipment_items
            if isinstance(item.get("tierEffects"), list) and item.get("tierEffects")
        ),
        "wtypeName": sum(
            1 for item in equipment_items
            if isinstance(item.get("wtypeName"), str) and item.get("wtypeName")
        ),
        "wtypeNameS": sum(
            1 for item in equipment_items
            if isinstance(item.get("wtypeNameS"), str) and item.get("wtypeNameS")
        ),
    }
    equipment_tier_bad = [
        str(item.get("id"))
        for item in equipment_items
        if item.get("tierEffects") is not None
        and (
            not isinstance(item.get("tierEffects"), list)
            or len(item.get("tierEffects") or []) != 12
            or any(
                not isinstance(row, list) or not row
                or any(not isinstance(line, str) or not line.strip() for line in row)
                for row in (item.get("tierEffects") or [])
            )
        )
    ]
    equipment_wtype_bad = [
        str(item.get("id"))
        for item in equipment_items
        if item.get("wtype") and not (
            isinstance(item.get("wtypeName"), str) and item.get("wtypeName")
        )
    ]
    check(
        "wiki.equipment_official_fields",
        equipment_official == {
            "effects": 58,
            "tierEffects": 798,
            "wtypeName": 502,
            "wtypeNameS": 344,
        }
        and len(equipment_items) == 961
        and not equipment_tier_bad
        and not equipment_wtype_bad,
        f"counts={equipment_official} total={len(equipment_items)} "
        f"tierBad={equipment_tier_bad[:5]} wtypeBad={equipment_wtype_bad[:5]}",
    )
    by_card_id = {str(item.get("id")): item for item in cards_items}
    by_equipment_id = {str(item.get("id")): item for item in equipment_items}
    card_variant = by_card_id.get("5004372", {})
    card_base = by_card_id.get("4372", {})
    equipment_5022 = by_equipment_id.get("5022", {})
    equipment_13002 = by_equipment_id.get("13002", {})
    check(
        "wiki.official_samples",
        any("+175% 肉類回復量" in line for line in (card_variant.get("effects") or []))
        and any("+50% 肉類回復量" in line for line in (card_base.get("effects") or []))
        and bool(by_card_id.get("30004980", {}).get("effects"))
        and len(equipment_5022.get("tierEffects") or []) == 12
        and (equipment_5022.get("tierEffects") or [[]])[0] == ["★ +1 STR"]
        and (equipment_5022.get("tierEffects") or [[]])[-1] == ["★ +12 STR"]
        and equipment_13002.get("wtypeName") == "短劍"
        and equipment_13002.get("wtypeNameS") == "短剑"
        and len((equipment_13002.get("tierEffects") or [None] * 12)[9] or []) == 2,
        "card variants, card effects, 12-tier equipment or localized wtype samples drifted",
    )
    wiki_dir = dist / "data" / "wiki"
    wiki_asset_files = [path for path in wiki_dir.rglob("*") if path.is_file()]
    wiki_manifest = manifest.get("wiki", {}) if isinstance(manifest, dict) else {}
    wiki_source = wiki_meta.get("source", {}) if isinstance(wiki_meta, dict) else {}
    check(
        "wiki.build_manifest",
        wiki_manifest.get("counts") == expected_wiki_counts
        and wiki_manifest.get("indexCount") == 11687
        and wiki_manifest.get("files") == len(wiki_asset_files)
        and wiki_manifest.get("official") == {
            "cardsWithEffects": 5472,
            "equipmentWithEffects": 58,
            "equipmentWithTierEffects": 798,
            "equipmentWithWtypeName": 502,
        }
        and isinstance(wiki_manifest.get("sha256"), str)
        and len(wiki_manifest.get("sha256", "")) == 64,
        f"files={len(wiki_asset_files)} manifest={wiki_manifest.get('files')} "
        f"official={wiki_manifest.get('official')}",
    )
    check(
        "wiki.source_version",
        bool(wiki_source.get("version"))
        and bool(wiki_source.get("assetsBase") or wiki_source.get("base")),
        f"source={wiki_source}",
    )
    gear_lookup = {}
    try:
        gear_lookup = json.loads(read("data/wiki/gear-lookup.json"))
    except (OSError, json.JSONDecodeError) as exc:
        check("gear.lookup_contract", False, str(exc))
    if gear_lookup:
        gear_sections = [gear_lookup.get(key) for key in ("equipment", "cards", "skills")]
        gear_section_counts = {
            key: len(value) if isinstance(value, dict) else -1
            for key, value in zip(("equipment", "cards", "skills"), gear_sections)
        }
        gear_expected_counts = {}
        profile_item_ids, profile_card_ids, profile_skill_ids = set(), set(), set()
        for entry in (players or {}).values():
            gear = ((entry.get("p") or {}).get("gear") or []) if isinstance(entry, dict) else []
            for item in gear if isinstance(gear, list) else []:
                if not isinstance(item, dict):
                    continue
                if item.get("itemId") is not None:
                    profile_item_ids.add(str(item["itemId"]))
                for card in item.get("cards") or []:
                    if card is None or isinstance(card, bool):
                        continue
                    try:
                        raw = int(str(card))
                    except (TypeError, ValueError):
                        continue
                    if raw > 0:
                        profile_card_ids.add(str(raw))
                        profile_card_ids.add(str(raw % 10000))
                for affix in item.get("affixes") or []:
                    if isinstance(affix, dict) and affix.get("skill"):
                        profile_skill_ids.add(str(affix["skill"]))
        for key, wanted in (("equipment", profile_item_ids), ("cards", profile_card_ids), ("skills", profile_skill_ids)):
            section = gear_lookup.get(key)
            gear_expected_counts[key] = len(wanted)
            if not isinstance(section, dict):
                continue
            for ref in wanted:
                record = section.get(ref)
                if not isinstance(record, dict) or not str(record.get("name") or record.get("en") or "").strip():
                    gear_expected_counts[key] = -1
                    break
        check(
            "gear.lookup_contract",
            isinstance(gear_lookup, dict)
            and gear_lookup.get("schemaVersion") == 3
            and gear_lookup.get("sourceVersion") == wiki_source.get("version")
            and all(isinstance(section, dict) and section for section in gear_sections)
            and not any('"cid"' in json.dumps(section, ensure_ascii=False) for section in gear_sections),
            f"keys={list(gear_lookup)[:8]} sourceVersion={gear_lookup.get('sourceVersion')} "
            f"schemaVersion={gear_lookup.get('schemaVersion')}",
        )
        gear_card_records = gear_lookup.get("cards", {}) if isinstance(gear_lookup.get("cards"), dict) else {}
        gear_equipment_records = (
            gear_lookup.get("equipment", {}) if isinstance(gear_lookup.get("equipment"), dict) else {}
        )
        gear_official_bad = [
            key for key, record in gear_card_records.items()
            if not isinstance(record, dict)
            or not isinstance(record.get("effects"), list)
            or not record.get("effects")
            or any(not isinstance(line, str) or not line.strip() for line in record.get("effects") or [])
        ]
        for key, record in gear_equipment_records.items():
            if not isinstance(record, dict):
                gear_official_bad.append(str(key))
                continue
            tiers = record.get("tierEffects")
            if tiers is not None and (
                not isinstance(tiers, list) or len(tiers) != 12
                or any(not isinstance(row, list) or not row for row in tiers)
            ):
                gear_official_bad.append(str(key))
            if record.get("wtypeName") is not None and not (
                isinstance(record.get("wtypeName"), str) and record.get("wtypeName")
            ):
                gear_official_bad.append(str(key))
        check(
            "gear.lookup_official_fields",
            gear_section_counts == {"equipment": 95, "cards": 327, "skills": 66}
            and not gear_official_bad
            and any("+175% 肉類回復量" in line for line in gear_card_records.get("5004372", {}).get("effects") or [])
            and any("+50% 肉類回復量" in line for line in gear_card_records.get("4372", {}).get("effects") or [])
            and len(gear_card_records.get("30004980", {}).get("effects") or []) > 0
            and len(gear_equipment_records.get("5022", {}).get("tierEffects") or []) == 12
            and gear_equipment_records.get("13002", {}).get("wtypeName") == "短劍"
            and gear_equipment_records.get("13002", {}).get("wtypeNameS") == "短剑",
            f"counts={gear_section_counts} bad={gear_official_bad[:8]}",
        )
        check(
            "gear.lookup_coverage",
            all(gear_expected_counts[key] == gear_section_counts[key] for key in gear_section_counts)
            and bool(profile_item_ids and profile_card_ids and profile_skill_ids),
            f"expected={gear_expected_counts} actual={gear_section_counts}",
        )
        localized_counts = {}
        placeholder_cards = []
        for key, section in (("equipment", gear_sections[0]), ("cards", gear_sections[1]), ("skills", gear_sections[2])):
            records = section.items() if isinstance(section, dict) else []
            displayable = 0
            for record_id, record in records:
                if not isinstance(record, dict):
                    continue
                name = str(record.get("name") or "")
                if re.search(r"[\u3400-\u9fff]", name):
                    displayable += 1
                elif (
                    key == "cards"
                    and name == f"Card #{record_id}"
                    and isinstance(record.get("effects"), list)
                    and record.get("effects")
                ):
                    displayable += 1
                    placeholder_cards.append(str(record_id))
            localized_counts[key] = displayable
        localized_ok = all(
            localized_counts.get(key) == gear_section_counts.get(key)
            for key in ("equipment", "cards", "skills")
        )
        display_ok = True
        for key, section in (("equipment", gear_sections[0]), ("cards", gear_sections[1]), ("skills", gear_sections[2])):
            for ref in {"equipment": profile_item_ids, "cards": profile_card_ids, "skills": profile_skill_ids}[key]:
                record = section.get(ref) if isinstance(section, dict) else None
                if not isinstance(record, dict):
                    display_ok = False
                    break
                name = str(record.get("name") or "")
                if re.search(r"[\u3400-\u9fff]", name):
                    continue
                if (
                    key == "cards"
                    and name == f"Card #{ref}"
                    and isinstance(record.get("effects"), list)
                    and record.get("effects")
                ):
                    continue
                display_ok = False
                break
        check(
            "gear.lookup_localized_names",
            localized_ok
            and display_ok
            and len(placeholder_cards) == 8
            and "30004980" in placeholder_cards
            and gear_lookup.get("equipment", {}).get("5022", {}).get("name") == "太陽神頭盔"
            and gear_lookup.get("equipment", {}).get("5022", {}).get("nameS") == "太阳神头盔"
            and gear_lookup.get("cards", {}).get("4372", {}).get("name") == "白素貞卡片"
            and gear_lookup.get("cards", {}).get("4372", {}).get("nameS") == "白素贞卡片"
            and gear_lookup.get("cards", {}).get("5004372", {}).get("name") == "白素貞卡片"
            and gear_lookup.get("skills", {}).get("abracadabra", {}).get("name") == "隨機技能",
            f"localized={localized_counts} placeholders={placeholder_cards} totals={gear_section_counts}",
        )
        check(
            "gear.lookup_manifest",
            isinstance(wiki_manifest, dict)
            and wiki_manifest.get("gearLookup") == gear_section_counts,
            f"manifest={wiki_manifest.get('gearLookup') if isinstance(wiki_manifest, dict) else None} actual={gear_section_counts}",
        )
        profile_talent_ids, profile_pet_ids, profile_job_ids = set(), set(), set()
        for entry in (players or {}).values():
            if not isinstance(entry, dict):
                continue
            p = entry.get("p") if isinstance(entry.get("p"), dict) else {}
            look = entry.get("look") if isinstance(entry.get("look"), dict) else {}
            profile_talent_ids.update(str(talent_id) for talent_id in (p.get("talents") or {}))
            for key in ("job", "promotion"):
                if look.get(key) not in (None, ""):
                    profile_job_ids.add(str(look[key]))
            if look.get("pet") not in (None, ""):
                profile_pet_ids.add(str(look["pet"]))
        try:
            official_pets = json.loads(read("data/wiki/pets.json")).get("items") or []
            official_pet_ids = {
                str(pet.get("id")) for pet in official_pets
                if isinstance(pet, dict) and pet.get("id") not in (None, "")
            }
        except (OSError, json.JSONDecodeError, AttributeError):
            official_pet_ids = set()
        profile_sections = {
            key: gear_lookup.get(key) if isinstance(gear_lookup.get(key), dict) else {}
            for key in ("talents", "pets", "jobs")
        }
        profile_section_counts = {key: len(section) for key, section in profile_sections.items()}
        profile_coverage = {
            "talents": profile_talent_ids <= set(profile_sections["talents"]),
            # The public export omits a few pets (for example picky_acc); only
            # pets present in the official pack are expected in the lookup.
            "pets": (profile_pet_ids & official_pet_ids) <= set(profile_sections["pets"]),
            "jobs": profile_job_ids <= set(profile_sections["jobs"]),
        }
        check(
            "gear.lookup_profile_sections",
            all(profile_coverage.values())
            and profile_section_counts["talents"] == 3013
            and profile_section_counts["pets"] == 56
            and profile_section_counts["jobs"] == 40
            and profile_sections["talents"].get("thief.1.dagger", {}).get("name")
            and profile_sections["pets"].get("poporing", {}).get("name") == "波波利"
            and profile_sections["jobs"].get("thief", {}).get("name") == "盜賊"
            and not any('"cid"' in json.dumps(section, ensure_ascii=False) for section in profile_sections.values()),
            f"counts={profile_section_counts} covered={profile_coverage} "
            f"missingTalents={sorted(profile_talent_ids - set(profile_sections['talents']))[:5]} "
            f"missingJobs={sorted(profile_job_ids - set(profile_sections['jobs']))[:5]}",
        )
    check(
        "html.wiki_contract",
        "<title>RO-Guofu" in wiki_html
        and 'id="wikiView"' in wiki_html
        and 'aria-live="polite"' in wiki_html
        and 'type="module"' in wiki_html
        and 'role="group"' in wiki_html
        and 'class="skip-link"' in wiki_html,
        "wiki shell, main view or module script missing",
    )
    check(
        "html.wiki_asset_versioning",
        all(f'./{name}?v={version}' in wiki_html for name in ("styles.css", "wiki.css", "favicon.svg", "config.js", "wiki.js"))
        and all(src.startswith("./") for src in re.findall(r'<script[^>]*\bsrc="([^"]+)"', wiki_html))
        and all(href.startswith("./") for href in re.findall(r'<link[^>]*\bhref="([^"]+)"', wiki_html))
        and not re.search(r"https?://|\son[a-z]+\s*=", wiki_html),
        "wiki assets not versioned/local or inline handler found",
    )
    wiki_required_markers = [
        "const CATS =", "function parseHash", "function renderDetail", "function renderCategory",
        "function renderHome", "function detailBody", "data/wiki/index.json", "data/wiki/${cat}.json",
        "function imgBlock", "data/wiki/${src}", "wiki-card", "wiki-detail", "wiki-results",
        "window.addEventListener('hashchange'", "build.json", "effectList", "tierEffectsList",
        "compoundLabel", "localizedLines", "wiki.equipCalcNote", "wiki.f.effects",
        "wiki.f.tierEffects", "equipment: ['slot', 'wtypeName', 'base', 'jobs']",
    ]
    check(
        "wiki.js_contract",
        all(marker in wiki_js for marker in wiki_required_markers),
        f"missing={[m for m in wiki_required_markers if m not in wiki_js][:8]}",
    )
    check(
        "wiki.css_contract",
        '[data-theme="dark"]' in wiki_css
        and "prefers-color-scheme: dark" in wiki_css
        and "prefers-reduced-motion: reduce" in wiki_css
        and "max-width: 820px" in wiki_css
        and ":focus-visible" in wiki_css
        and "http://" not in wiki_css
        and "https://" not in wiki_css,
        "wiki theme, responsive or no-external-URL contract missing",
    )
    wiki_forbidden = ["innerHTML", "outerHTML", "insertAdjacentHTML", "eval(", "new Function", "http://", "https://", "RORank", "/api/auction", "ahBuy"]
    wiki_found = [marker for marker in wiki_forbidden if marker in wiki_js or marker in wiki_html]
    check("wiki.no_forbidden_or_external", not wiki_found, f"found={wiki_found}")
    check(
        "html.wiki_nav",
        "wiki.html" in index_text and "nav.wiki" in app_text and "wikiLink" in index_text,
        "wiki navigation link missing",
    )

    check("html.lang_and_theme", 'lang="zh-Hans"' in index_text and 'data-theme="auto"' in index_text)
    ids = re.findall(r'\bid="([^"]+)"', index_text)
    check("html.unique_ids", len(ids) == len(set(ids)), "duplicate id")
    check("html.required_ids", all(item in ids for item in REQUIRED_IDS),
          f"missing={[item for item in REQUIRED_IDS if item not in ids]}")
    check("html.title_brand", "<title>RO-Guofu" in index_text and 'meta name="viewport"' in index_text)
    check(
        "html.script_contract",
        'config.js?v=' + version in index_text
        and 'app.js?v=' + version in index_text
        and 'type="module"' in index_text,
    )
    check(
        "html.asset_versioning",
        all(f'./{name}?v={version}' in index_text for name in ("styles.css", "favicon.svg")),
        "CSS/favicon not versioned with build version",
    )
    script_srcs = re.findall(r'<script[^>]*\bsrc="([^"]+)"', index_text)
    link_hrefs = re.findall(r'<link[^>]*\bhref="([^"]+)"', index_text)
    check(
        "html.local_only_assets",
        all(src.startswith("./") for src in script_srcs)
        and all(href.startswith("./") for href in link_hrefs)
        and not re.search(r"https?://", index_text)
        and not re.search(r"\son[a-z]+\s*=", index_text),
        "external asset or inline handler found",
    )
    check(
        "html.a11y",
        'role="tablist"' in index_text
        and 'role="tabpanel"' in index_text
        and 'aria-live="polite"' in index_text
        and 'aria-atomic="true"' in index_text
        and 'class="skip-link"' in index_text,
    )
    check(
        "html.drawer_dialog_contract",
        'id="drawerLayer" hidden' in index_text
        and 'id="playerDrawer"' in index_text
        and 'role="dialog"' in index_text
        and 'aria-modal="true"' in index_text
        and 'aria-labelledby="drawerTitle"' in index_text
        and 'aria-describedby="drawerSubtitle"' in index_text
        and 'id="drawerClose"' in index_text
        and 'id="drawerRefresh"' in index_text
        and 'id="drawerLive" role="status" aria-live="polite"' in index_text
        and "官方详情" in index_text,
        "drawer dialog semantics, close/refresh controls, or meta text missing",
    )
    check(
        "html.single_leaderboard_only",
        not re.search(r"(?i)資料庫|圖鑑|计算器|計算器|auction|拍卖|拍賣", index_text),
        "out-of-scope feature text found",
    )

    check(
        "css.design_tokens",
        all(token in css_text for token in ("--bg: #f5f5f7", "--accent: #0071e3", "--accent-fill: #0071e3", "--surface: #ffffff")),
    )
    check(
        "css.themes_and_a11y",
        "prefers-color-scheme: dark" in css_text
        and '[data-theme="dark"]' in css_text
        and "prefers-reduced-motion: reduce" in css_text
        and ":focus-visible" in css_text,
    )
    check(
        "css.responsive",
        all(token in css_text for token in ("max-width: 720px", "max-width: 520px", "max-width: 380px")),
    )
    check(
        "css.no_heavy_effects",
        "backdrop-filter" not in css_text
        and "linear-gradient" not in css_text
        and "radial-gradient" not in css_text
        and "http://" not in css_text
        and "https://" not in css_text,
        "gradient/backdrop-filter/external URL in CSS",
    )

    hans_start = i18n_text.find("'zh-Hans': {")
    hant_start = i18n_text.find("'zh-Hant': {")
    check("i18n.two_locales", 0 <= hans_start < hant_start, "missing locale blocks")
    hans_keys = extract_lang_keys(i18n_text, "zh-Hans", "zh-Hant")
    hant_keys = extract_lang_keys(i18n_text, "zh-Hant", None)
    check("i18n.key_parity", len(hans_keys) >= 110 and hans_keys == hant_keys,
          f"hans={len(hans_keys)} hant={len(hant_keys)} missing={sorted(hans_keys ^ hant_keys)[:8]}")
    required_i18n = {"brand.name", "brand.sub", "brand.region", "hero.eyebrow", "a11y.skip", "nav.board", "nav.wiki"}
    required_i18n |= {f"cat.{cat}" for cat in CATS}
    required_i18n |= {f"job.{job}" for job in JOBS}
    required_i18n |= {
        "drawer.kicker", "drawer.subtitle", "drawer.close", "drawer.refresh",
        "drawer.refreshing", "drawer.retry", "drawer.updated",
        "drawer.tab.overview", "drawer.tab.gear", "drawer.tab.stats",
        "drawer.tab.talents", "drawer.tab.pet", "drawer.tab.appearance",
        "drawer.refreshFailed", "drawer.refreshFailedSnapshot", "drawer.refreshHintSnapshot",
        "drawer.state.okOnly.title",
        "drawer.state.notFound.title", "drawer.state.rateLimited.title",
        "drawer.state.timeout.title", "drawer.state.invalid.title",
        "drawer.state.upstream.title", "drawer.state.network.title",
        "field.missing", "field.empty", "field.unknown", "field.stage", "field.mvps",
        "wiki.title", "wiki.lede", "wiki.category.jobs", "wiki.category.items",
        "wiki.searchLabel", "wiki.notFound", "wiki.loadError", "wiki.sourceNote",
        "gear.wtype", "gear.officialBase", "gear.officialBaseHint", "gear.effectsTitle",
        "gear.tierEffectsTitle", "gear.tierEffectsAt", "gear.noEffects", "gear.noTierEffects",
        "gear.compound", "gear.affix.area", "gear.affix.skillNamed",
        "compound.weapon", "compound.headgear",
        "wiki.f.effects", "wiki.f.tierEffects", "wiki.f.wtypeName",
        "wiki.equipCalcNote", "wiki.tierN",
    }
    check("i18n.required_keys", required_i18n <= hans_keys,
          f"missing={sorted(required_i18n - hans_keys)[:8]}")
    check(
        "i18n.brand_and_lang_exports",
        "RO-Guofu" in i18n_text
        and "RO幸存者" in i18n_text
        and "RO倖存者" in i18n_text
        and "export const SUPPORTED_LANGS" in i18n_text
        and "export function normalizeLang" in i18n_text
        and "export function normalizeTheme" in i18n_text
        and "export const CATS" in i18n_text
        and "export const JOB_FILTERS" in i18n_text,
    )
    check(
        "i18n.no_scope_leak",
        not re.search(r"(?i)RORank|ro-rank|/api/auction|ahList|ahBuy", i18n_text),
    )

    app_required = [
        "requestRank", "formatRowValue", "formatTimestamp", "toMillis", "export {",
        "mode: 'cors'", "credentials: 'omit'", "cache: 'no-store'", "AbortController",
        "Asia/Shanghai", "/api/rank", "limit: '100'", "MAX_ROWS = 30",
        "history.replaceState", "localStorage", "aria-selected", "ArrowLeft",
        "ArrowRight", "Retry-After", "state.timeout", "textContent",
        "window.__ROGUOFU_CONFIG__", "/api/inspect", "requestInspect",
        "inspectPayloadKind", "isValidPlayerName", "PLAYER_NAME_MAX = 128",
        "INSPECT_CACHE_MS = 15000", "openDrawer", "closeDrawer", "loadInspect",
        "syncDrawerAfterRank", "onDocumentKeydown", "handlePopState", "inert",
        "inspectCache", "drawerLayer", "field.missing", "textContent",
        "data/profiles.json", "snapshotForPlayer", "requestSnapshot", "loadSnapshot",
        "drawer.refreshHintSnapshot", "drawer.refreshFailedSnapshot", "Promise.allSettled",
        "finishDrawerLoad", "schemaVersion !== 3", "gearOfficialBase", "resolveGearCard",
        "gearEffects", "gearTierEffects", "gearAffixText", "cardRawId", "gearWtypeName",
        "gearCompoundLabel", "gearDescription",
    ]
    missing_app = [marker for marker in app_required if marker not in app_text]
    check("app.contract_markers", not missing_app, f"missing={missing_app}")
    check(
        "app.snapshot_contract",
        "new URL('data/profiles.json', document.baseURI)" in app_text
        and "cache: 'no-store'" in app_text
        and "source: 'snapshot'" in app_text
        and "wasSnapshot && (!snapOk || !relayOk)" in app_text,
        "snapshot lookup, cache-busting or keep-snapshot-on-failure logic missing",
    )
    check(
        "app.inspect_read_only_get",
        "fetch(`${RELAY_BASE}/api/inspect?" in app_text
        and "method: 'GET'" in app_text
        and "credentials: 'omit'" in app_text
        and "cache: 'no-store'" in app_text
        and "new AbortController()" in app_text
        and "expiresAt: now + INSPECT_CACHE_MS" in app_text,
        "inspect fetch must be a read-only GET with abort and 15s cache",
    )
    check(
        "app.drawer_keyboard_and_focus",
        "event.key === 'Escape'" in app_text
        and "event.key !== 'Tab'" in app_text
        and "setBackgroundInert(true)" in app_text
        and "setBackgroundInert(false)" in app_text
        and "focus({ preventScroll: true })" in app_text
        and "aria-modal" in index_text,
        "drawer Esc/Tab trap, inert background or focus restore missing",
    )
    check(
        "app.request_timeout_and_abort",
        "requestTimeoutMs" in app_text
        and "controller.abort()" in app_text
        and "state.seq" in app_text
        and "60000" in app_text,
    )
    forbidden_app = [
        "setInterval", "innerHTML", "outerHTML", "insertAdjacentHTML",
        "document.write", "eval(", "new Function", "http://", "https://",
        "RORank", "ro-rank", "/api/auction", "ahList", "ahBuy",
    ]
    found_forbidden = [marker for marker in forbidden_app if marker in app_text]
    check("app.no_forbidden_or_scope_leak", not found_forbidden, f"found={found_forbidden}")
    check("app.versioned_i18n_import", f"./i18n.js?v={version}" in app_text, "missing versioned i18n import")

    relay_match = re.search(r"relayBase\s*:\s*['\"]([^'\"]*)['\"]", config_text)
    config_relay = relay_match.group(1) if relay_match else ""
    check("config.relay_matches_build", config_relay == relay_base and bool(relay_base),
          f"config={config_relay!r} build={relay_base!r}")
    parts = urlsplit(relay_base)
    local_host = (parts.hostname or "").lower() in {"localhost", "127.0.0.1", "::1"}
    check("config.relay_transport", (dev and local_host and args.allow_local) or
          (not dev and parts.scheme == "https" and not local_host),
          f"dev={dev} allow_local={args.allow_local} relayBase={relay_base!r}")
    check(
        "config.defaults_and_history_flag",
        "defaultLang: 'zh-Hans'" in config_text
        and "defaultTheme: 'auto'" in config_text
        and "requestTimeoutMs: 8000" in config_text
        and re.search(r"features\s*:\s*\{\s*history\s*:\s*false\s*\}", config_text) is not None,
        "config defaults or history flag drifted",
    )
    check(
        "favicon.svg_valid",
        favicon.lstrip().startswith("<svg") and "viewBox=\"0 0 64 64\"" in favicon,
    )

    worker_path = ROOT / "worker" / "src" / "index.js"
    worker_text = worker_path.read_text(encoding="utf-8") if worker_path.is_file() else ""
    worker_required = [
        "/api/rank", "GET, OPTIONS", "Access-Control-Allow-Origin", "Vary",
        "Cache-Control", "no-store", "caches.default", "cache.put", "AbortController",
        "rate_limited", "429", "Retry-After", "upstream_unreachable", "upstream_error",
        "upstream_invalid_shape", "CF-Connecting-IP", "ALLOWED_ORIGINS",
        "UPSTREAM_BASE", "CACHE_TTL", "FETCH_TIMEOUT_MS", "RATE_LIMIT_MAX",
        "/api/inspect", "invalid_player_name", "player_not_found",
        "upstream_invalid_json", "isValidInspectPayload", "__relay_cache/inspect",
    ]
    worker_missing = [marker for marker in worker_required if marker not in worker_text]
    check("worker.contract_markers", bool(worker_text) and not worker_missing, f"missing={worker_missing}")
    worker_forbidden = ["/api/auction", "ahList", "ahBuy", "Authorization", "Cookie", "POST", "RORank"]
    worker_found = [marker for marker in worker_forbidden if marker in worker_text]
    check("worker.read_only_scope", not worker_found, f"found={worker_found}")
    check(
        "worker.inspect_validation_and_cache",
        "name.length > INSPECT_NAME_MAX" in worker_text
        and "isValidInspectPayload" in worker_text
        and "method: 'GET'" in worker_text
        and "encodeURIComponent(name)" in worker_text
        and "clampNumber(env.CACHE_TTL, 10, 15, 15)" in worker_text,
        "inspect name validation, GET forwarding or cache key contract missing",
    )
    check(
        "worker.whitelist_sets",
        all(f"'{cat}'" in worker_text for cat in CATS)
        and all(f"'{job}'" in worker_text for job in JOBS),
    )
    wrangler_path = ROOT / "worker" / "wrangler.toml"
    wrangler_text = wrangler_path.read_text(encoding="utf-8") if wrangler_path.is_file() else ""
    check(
        "worker.wrangler_contract",
        'main = "src/index.js"' in wrangler_text
        and "compatibility_date" in wrangler_text
        and 'UPSTREAM_BASE = "http://45.207.215.237.sslip.io:3002"' in wrangler_text
        and "ALLOWED_ORIGINS =" in wrangler_text
        and "https://tihaowei.github.io" in wrangler_text
        and "CACHE_TTL =" in wrangler_text
        and "RATE_LIMIT_MAX =" in wrangler_text
        and "REPLACE_WITH" not in wrangler_text,
    )

    docs_required = {
        "docs/API.md": ["/api/rank", "/api/inspect", "data/profiles.json", "data/wiki/", "CORS", "429", "X-Relay-Cache", "官方未返回"],
        "docs/WIKI.md": ["data/wiki/index.json", "data/wiki/meta.json", "update_wiki.py", "官方"],
        "docs/history-model.md": ["Snapshot", "HistoryStore", "rank_entries", "features.history"],
        "README.md": ["guofu-rank", "build_pages.py", "qa_site.py", "玩家详情", "/api/inspect", "data/profiles.json", "update_profile_snapshot.py", "wiki.html", "update_wiki.py"],
        "PRODUCT.md": ["玩家详情", "/api/inspect", "官方未返回", "data/profiles.json", "图鉴"],
        "DESIGN.md": ["抽屉", "drawer", "player", "wiki"],
    }
    docs_missing = []
    for rel, markers in docs_required.items():
        path = ROOT / rel
        if not path.is_file() or any(marker not in path.read_text(encoding="utf-8") for marker in markers):
            docs_missing.append(rel)
    check("docs.required_contracts", not docs_missing, f"missing_or_incomplete={docs_missing}")

    secret_hits = []
    scanned = list(dist.glob("*")) + list((ROOT / "src").glob("*")) + [
        ROOT / "worker" / "src" / "index.js",
        ROOT / "worker" / "wrangler.toml",
        ROOT / "scripts" / "dev_relay.mjs",
        ROOT / "scripts" / "build_pages.py",
        ROOT / "scripts" / "qa_site.py",
        ROOT / "scripts" / "update_wiki.py",
    ]
    for path in scanned:
        if not path.is_file() or path.suffix.lower() in {".png", ".ico", ".webp"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if any(pattern.search(text) for pattern in SECRET_PATTERNS):
            secret_hits.append(str(path.relative_to(ROOT)))
    check("security.no_secret_literals", not secret_hits, f"hits={secret_hits}")

    print(f"QA_SITE CHECKS={checks} FAILS={len(failures)}")
    if failures:
        print("FAILED: " + ", ".join(failures))
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
