#!/usr/bin/env python3
"""Extract the public RO-Guofu encyclopedia into static WebP/PNG + JSON files.

The source is the game's public static bundle and asset manifest.  No relay,
account or private capture is used.  Re-running refreshes data/wiki from the
public bundle and reuses already-downloaded image files unless --refresh-assets
is passed.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
import re
import shutil
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIKI_DIR = ROOT / "data" / "wiki"
PROFILES_FILE = ROOT / "data" / "profiles.json"
OFFICIAL = "http://45.207.215.237:3002/"
ASSET_BASE = OFFICIAL + "assets/"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131.0 Safari/537.36"


def fetch(url: str, timeout: int = 90) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Referer": OFFICIAL})
    with urllib.request.urlopen(req, timeout=timeout) as res:
        return res.read()


def fetch_json(url: str):
    return json.loads(fetch(url).decode("utf-8"))


def write_json(path: Path, obj, compact: bool = True) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if compact:
        text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    else:
        text = json.dumps(obj, ensure_ascii=False, indent=2)
    path.write_text(text + "\n", encoding="utf-8", newline="\n")


def _matching_brace(source: str, start: int) -> int:
    depth = 0
    quote = None
    escaped = False
    for index in range(start, len(source)):
        char = source[index]
        if quote:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == quote:
                quote = None
        elif char in "\"'`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
    return -1


def extract_official_names(soul_js: str) -> dict[str, str]:
    """Extract the client's built-in English -> Traditional Chinese name table.

    The table is a plain object literal inside the official soul module.  It is
    keyed by English display name (the same names exposed by the asset
    manifest), so it is applied only when a record still carries an English
    name.  A missing or reshaped bundle yields an empty table rather than
    guessed translations.
    """
    anchor = '"Novice":"初學者","Swordsman":"劍士"'
    pos = soul_js.find(anchor)
    if pos < 0:
        print("warning: official Chinese name table anchor not found", flush=True)
        return {}
    start = soul_js.rfind("{", 0, pos + len(anchor))
    if start < 0:
        return {}
    end = _matching_brace(soul_js, start)
    if end < 0:
        print("warning: official Chinese name table is truncated", flush=True)
        return {}
    try:
        table = json.loads(soul_js[start:end])
    except json.JSONDecodeError as exc:
        print(f"warning: official Chinese name table is invalid ({exc})", flush=True)
        return {}
    if not isinstance(table, dict):
        return {}
    cleaned = {
        str(key): str(value)
        for key, value in table.items()
        if isinstance(key, str) and isinstance(value, str)
    }
    if len(cleaned) < 100 or cleaned.get("Novice") != "初學者":
        print(f"warning: official Chinese name table rejected ({len(cleaned)} entries)", flush=True)
        return {}
    return cleaned


def extract_wtype_names(main_js: str, t2s: dict[str, str]) -> dict[str, tuple[str, str | None]]:
    """Read the client's weapon-type display names (Korean key -> zh-Hant)."""
    match = re.search(r"const\s+AH_WT=(\[\[.*?\]\])(?:,|;)", main_js)
    if not match:
        return {}
    try:
        rows = json.loads(match.group(1))
    except json.JSONDecodeError:
        return {}
    names: dict[str, tuple[str, str | None]] = {}
    for row in rows:
        if isinstance(row, list) and len(row) >= 2 and isinstance(row[0], str) and isinstance(row[1], str):
            zh = row[1]
            zh_s = convert_s(zh, t2s)
            names[row[0]] = (zh, zh_s if zh_s != zh else None)
    return names


def load_bundle_tables():
    html = fetch(OFFICIAL).decode("utf-8", "replace")
    main_rel = re.search(r'<script type="module"[^>]+src="\./(build/main-[^"]+)"', html).group(1)
    soul_rel = re.search(r'href="\./(build/soul_linker-[^"]+)"', html).group(1)
    version_match = re.search(r"\?v=([A-Za-z0-9]+)", main_rel)
    version = version_match.group(1) if version_match else ""
    main_url = urllib.parse.urljoin(OFFICIAL, main_rel)
    soul_url = urllib.parse.urljoin(OFFICIAL, soul_rel)
    soul_js = fetch(soul_url).decode("utf-8", "replace")
    official_names = extract_official_names(soul_js)

    cache = os.environ.get("GUOFU_WIKI_RAW_CACHE", "")
    tables = None
    effect_texts = None
    if cache and Path(cache).is_file():
        cached = json.loads(Path(cache).read_text(encoding="utf-8"))
        if isinstance(cached, dict) and isinstance(cached.get("__effect_texts"), dict):
            tables = cached.get("tables")
            effect_texts = cached["__effect_texts"]
            main_js = fetch(main_url).decode("utf-8", "replace")
    if tables is None or effect_texts is None:
        from playwright.sync_api import sync_playwright

        keys = ["c", "J", "i", "cU", "g", "L", "d", "br", "bT", "bj", "ca", "cb", "eW", "cd"]
        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            page = browser.new_page()
            page.set_default_timeout(240000)
            page.goto(OFFICIAL, wait_until="domcontentloaded")
            page.wait_for_timeout(2200)
            raw = page.evaluate(
                """async ({url, keys}) => {
                    const m = await import(url);
                    const out = {};
                    for (const k of keys) out[k] = m[k];
                    const texts = { cards: {}, equipment: {}, equipmentTiers: {} };
                    const textOf = (bonus) => {
                        if (!bonus || typeof bonus.text !== 'function') return null;
                        const value = bonus.text(1);
                        return typeof value === 'string' ? value : null;
                    };
                    const errors = [];
                    const rowsOf = (id, label, bonuses) => {
                        const rows = [];
                        if (!Array.isArray(bonuses)) return rows;
                        bonuses.forEach((bonus, index) => {
                            const row = textOf(bonus);
                            if (row) {
                                rows.push(row);
                                return;
                            }
                            // Zero-rank bonus placeholders in the official bundle
                            // (for example {noLap: 1, bsp: id, bv: 0}) intentionally
                            // produce no text and have nothing to display.
                            if (bonus && bonus.bsp !== undefined) return;
                            errors.push(label + ' ' + id + ' #' + index);
                        });
                        return rows;
                    };
                    for (const [id, card] of Object.entries(m.bT || {})) {
                        if (!card || !Array.isArray(card.bonuses) || !card.bonuses.length) {
                            errors.push('card ' + id + ': no bonuses');
                            continue;
                        }
                        const rows = rowsOf(id, 'card', card.bonuses);
                        if (!rows.length) errors.push('card ' + id + ': no text rows');
                        texts.cards[id] = rows;
                    }
                    for (const [id, eq] of Object.entries(m.br || {})) {
                        const bonuses = (eq && Array.isArray(eq.bonuses)) ? eq.bonuses : [];
                        const rows = rowsOf(id, 'equipment', bonuses);
                        if (rows.length) texts.equipment[id] = rows;
                        const tiers = [];
                        let anyTier = false;
                        for (let tier = 1; tier <= 12; tier++) {
                            let tierRows = [];
                            if (typeof m.bs === 'function') {
                                const value = m.bs(id, tier);
                                if (Array.isArray(value)) tierRows = rowsOf(id, 'equipment tier ' + tier, value);
                            }
                            if (tierRows.length) anyTier = true;
                            tiers.push(tierRows);
                        }
                        if (anyTier) texts.equipmentTiers[id] = tiers;
                    }
                    if (errors.length) throw new Error('official effect text extraction failed: ' + errors.length + ' empty/invalid entries, samples: ' + errors.slice(0, 8).join('; '));
                    return JSON.stringify({ tables: out, texts });
                }""",
                {"url": soul_url, "keys": keys},
            )
            payload = json.loads(raw)
            tables = payload["tables"]
            effect_texts = payload["texts"]
            browser.close()
        main_js = fetch(main_url).decode("utf-8", "replace")

    t2s: dict[str, str] = {}
    try:
        zh = fetch(OFFICIAL + "zhcn.js" + (f"?v={version}" if version else "")).decode("utf-8", "replace")
        marker = "window.__RO_T2S_MAP"
        idx = zh.find(marker)
        if idx >= 0:
            brace = zh.find("{", idx)
            t2s, _ = json.JSONDecoder().raw_decode(zh[brace:])
    except Exception as exc:  # noqa: BLE001 - fallback is self-identifying in meta
        print(f"warning: zhcn.js unavailable ({exc}); simplified conversion disabled", flush=True)

    manifest = fetch_json(ASSET_BASE + "manifest.json")
    source = {
        "version": version,
        "mainUrl": main_url,
        "soulUrl": soul_url,
        "officialNames": len(official_names),
    }
    return tables, main_js, t2s, manifest, source, official_names, effect_texts


def convert_s(text, t2s):
    if not isinstance(text, str) or not t2s:
        return text
    out = "".join(t2s.get(ch, ch) for ch in text)
    return out if out != text else text


def text_pair(text, t2s):
    if not text:
        return None, None
    s = convert_s(text, t2s)
    return text, (s if s != text else None)


def text_list_pair(lines, t2s):
    """Return (official zh-Hant lines, official-mapped zh-Hans lines or None)."""
    if not lines:
        return [], None
    src = list(lines)
    converted = [convert_s(line, t2s) for line in src]
    return src, (converted if converted != src else None)


def flags_for(rec, flag_labels):
    return [label for key, label in flag_labels.items() if rec.get(key)]


NAVI_RE = re.compile(r"<NAVI>(.*?)<INFO>(.*?)</INFO></NAVI>", re.S)


def clean_official_text(value):
    """Turn Ragnarok client NAVI/INFO markup into readable plain text."""
    if not isinstance(value, str):
        return value

    def replace_navi(match):
        name = match.group(1).strip()
        fields = [part.strip() for part in match.group(2).split(",") if part.strip()]
        place = ""
        if len(fields) >= 3:
            place = "%s %s,%s" % (fields[0], fields[1], fields[2])
        elif fields:
            place = " ".join(fields)
        return "%s (%s)" % (name, place) if place else name

    cleaned = NAVI_RE.sub(replace_navi, value)
    cleaned = re.sub(r"</?(?:NAVI|INFO)>", "", cleaned)
    return cleaned


def join_desc(value):
    if isinstance(value, list):
        joined = "\n".join(str(x) for x in value if x is not None)
    elif isinstance(value, str):
        joined = value
    else:
        return None
    return clean_official_text(joined)


def split_top_level(src: str):
    parts, start, depth, quote, esc = [], 0, 0, None, False
    for i, ch in enumerate(src):
        if quote:
            if esc:
                esc = False
            elif ch == "\\":
                esc = True
            elif ch == quote:
                quote = None
            continue
        if ch in "\"'`":
            quote = ch
        elif ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == "," and depth == 0:
            parts.append(src[start:i].strip())
            start = i + 1
    tail = src[start:].strip()
    if tail:
        parts.append(tail)
    return parts


def parse_pets(main_js: str):
    marker = 'ro-survivors.pets.v1'
    idx = main_js.find(marker)
    if idx < 0:
        return []
    start = main_js.find('lt("poring"', idx)
    if start < 0:
        return []
    pets = []
    pos = start
    while main_js.startswith('lt("', pos):
        quote = pos + 4
        endq = main_js.find('"', quote)
        pet_id = main_js[quote:endq]
        open_paren = main_js.find("(", pos)
        i, depth, quote_ch, esc = open_paren, 0, None, False
        while i < len(main_js):
            ch = main_js[i]
            if quote_ch:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == quote_ch:
                    quote_ch = None
            elif ch in "\"'`":
                quote_ch = ch
            elif ch == "(":
                depth += 1
            elif ch == ")":
                depth -= 1
                if depth == 0:
                    break
            i += 1
        inner = main_js[open_paren + 1 : i]
        args = split_top_level(inner)
        if len(args) >= 4:
            egg = args[1].strip()
            acc = args[2].strip()
            bonuses = args[3].strip()
            parent = args[4].strip() if len(args) > 4 else ""
            pets.append(
                {
                    "id": pet_id,
                    "egg": int(egg) if egg.isdigit() else None,
                    "acc": int(acc) if acc.isdigit() else None,
                    "bonusesRaw": bonuses,
                    "from": parent.strip("\"'") if parent and parent != "void 0" else None,
                }
            )
        pos = i + 1
        if main_js.startswith(";", pos):
            pos += 1
    return pets


def asset_safe(name: str) -> str:
    base = re.sub(r"[^A-Za-z0-9_.-]", "_", name)
    digest = hashlib.sha1(name.encode("utf-8")).hexdigest()[:8]
    return f"{base}-{digest}"


def download_assets(manifest, wiki_dir: Path, refresh: bool, max_workers: int = 16):
    assets = wiki_dir / "assets"
    dirs = {k: assets / k for k in ("icons", "items", "cards", "maps")}
    for d in dirs.values():
        d.mkdir(parents=True, exist_ok=True)

    jobs = []
    icon_map, item_map, card_map, map_map = {}, {}, {}, {}

    for key in manifest.get("icons", {}):
        rel = manifest["icons"][key]
        out = dirs["icons"] / (asset_safe(key) + ".png")
        icon_map[key] = "assets/icons/" + out.name
        jobs.append((ASSET_BASE + rel, out, "raw"))

    for item_id, entry in manifest.get("items", {}).items():
        rel = entry.get("icon")
        if not rel:
            continue
        out = dirs["items"] / f"{item_id}.png"
        item_map[str(item_id)] = "assets/items/" + out.name
        jobs.append((ASSET_BASE + rel, out, "raw"))

    for card_id, entry in manifest.get("cards", {}).items():
        rel = entry.get("image")
        if not rel:
            continue
        out = dirs["cards"] / f"{card_id}.webp"
        thumb = dirs["cards"] / f"{card_id}-sm.webp"
        card_map[str(card_id)] = {"image": "assets/cards/" + out.name, "thumb": "assets/cards/" + thumb.name}
        jobs.append((ASSET_BASE + rel, out, "card"))

    for map_id, rel in manifest.get("maps", {}).items():
        if not isinstance(rel, str) or not rel:
            continue
        base = rel.rsplit("/", 1)[0]
        out = dirs["maps"] / f"{asset_safe(map_id)}.png"
        map_map[map_id] = "assets/maps/" + out.name
        jobs.append((ASSET_BASE + base + "/minimap.png", out, "raw"))

    todo = []
    for url, out, kind in jobs:
        if not refresh and out.is_file() and out.stat().st_size > 0:
            continue
        if kind == "card" and not refresh and out.is_file() and out.with_name(out.stem + "-sm.webp").is_file():
            continue
        todo.append((url, out, kind))

    print(f"assets: {len(jobs)} index entries, {len(todo)} to download", flush=True)

    def one(job):
        url, out, kind = job
        data = fetch(url, timeout=60)
        if kind == "card":
            from PIL import Image

            img = Image.open(io.BytesIO(data)).convert("RGBA")
            img.save(out, "WEBP", quality=78, method=4)
            thumb = img.copy()
            thumb.thumbnail((96, 96))
            thumb.save(out.with_name(out.stem + "-sm.webp"), "WEBP", quality=72, method=4)
        else:
            out.write_bytes(data)
        return str(out)

    failures = []
    done = 0
    started = time.time()
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = {pool.submit(one, job): job for job in todo}
        for fut in as_completed(futures):
            try:
                fut.result()
                done += 1
            except Exception as exc:  # noqa: BLE001
                failures.append((futures[fut][0], str(exc)))
            if done and done % 250 == 0:
                print(f"  downloaded {done}/{len(todo)} ({time.time()-started:.1f}s)", flush=True)

    if failures:
        print(f"asset failures: {len(failures)}", flush=True)
        for url, err in failures[:12]:
            print("  ", url, err, flush=True)

    def present(rel: str) -> bool:
        path = wiki_dir / rel
        return path.is_file() and path.stat().st_size > 0

    pruned = 0
    for mapping in (icon_map, item_map):
        for key in list(mapping):
            if not present(mapping[key]):
                del mapping[key]
                pruned += 1
    for key in list(card_map):
        entry = card_map[key]
        if not (present(entry["image"]) and present(entry["thumb"])):
            del card_map[key]
            pruned += 1
    for key in list(map_map):
        if not present(map_map[key]):
            del map_map[key]
            pruned += 1
    if pruned:
        print(f"missing asset references pruned: {pruned}", flush=True)
    print(
        f"assets done: {done}/{len(todo)} in {time.time()-started:.1f}s, failures={len(failures)}",
        flush=True,
    )
    return icon_map, item_map, card_map, map_map, failures


def build_wiki(tables, main_js, t2s, manifest, source_meta, icon_map, item_map, card_map, map_map, official_names=None, effect_texts=None):
    official_names = official_names or {}
    effect_texts = effect_texts or {"cards": {}, "equipment": {}, "equipmentTiers": {}}
    if not t2s:
        raise RuntimeError("official zhcn.js t2s map is empty; effect text sync stopped")
    wtype_names = extract_wtype_names(main_js, t2s)

    def normalize_name_key(text):
        return re.sub(r"[\s\-_'’]+", "", str(text)).lower()

    normalized_sets = {}
    for source, target in official_names.items():
        key = normalize_name_key(source)
        if key:
            normalized_sets.setdefault(key, set()).add(target)
    normalized_names = {key: next(iter(vals)) for key, vals in normalized_sets.items() if len(vals) == 1}
    J = tables["J"]
    I = tables["i"]
    G = tables["g"]
    L = tables["L"]
    D = tables["d"]
    BR = tables["br"]
    BT = tables["bT"]
    BJ = tables["bj"]
    CA = tables["ca"]
    CB = tables["cb"]
    EW = tables["eW"]
    CD = tables["cd"]
    CU = tables["cU"]

    def pair(text):
        return text_pair(text, t2s)

    def localized_pair(text):
        if not isinstance(text, str) or not text:
            return text, None
        if re.search(r"[\u3400-\u9fff]", text):
            return pair(text)
        zh = official_names.get(text) or normalized_names.get(normalize_name_key(text))
        if not zh:
            return text, None
        simplified = convert_s(zh, t2s)
        return zh, (simplified if simplified != zh else None)

    flags_def = {
        "starter": "初始", "retired": "已退役", "rare": "稀有", "secret": "秘密", "xmas": "圣诞",
        "hero": "英雄", "gift": "赠礼", "raid": "团队副本", "c4k": "卡片4K", "ch2": "第2章",
        "ch3": "第3章", "slotCap": "槽位上限", "lantern": "灯笼", "gender": "限定性别", "boss": "首领",
        "ranged": "远程", "undead": "不死", "duo": "双人", "story": "剧情", "storyOnly": "仅剧情",
        "gate": "门槛", "hatch": "孵化", "passive": "被动", "needsShield": "需要盾牌",
    }

    item_entries = manifest.get("items", {})
    card_entries = manifest.get("cards", {})
    map_entries = manifest.get("maps", {})

    # holders -------------------------------------------------------------
    holders: dict[str, dict[str, list[str]]] = {}
    try:
        profiles = json.loads(PROFILES_FILE.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        profiles = {"players": {}}

    def add_holder(cat, rid, name):
        holders.setdefault(cat, {}).setdefault(str(rid), [])
        if name not in holders[cat][str(rid)]:
            holders[cat][str(rid)].append(name)

    for pname, player in profiles.get("players", {}).items():
        look = player.get("look", {}) or {}
        p = player.get("p", {}) or {}
        for job in (look.get("job"), look.get("promotion")):
            if job:
                add_holder("jobs", job, pname)
        if look.get("pet"):
            add_holder("pets", look["pet"], pname)
        for gear in p.get("gear", []) or []:
            gid = gear.get("itemId")
            if gid is not None:
                add_holder("equipment", gid, pname)
                add_holder("items", gid, pname)
            for cid in gear.get("cards", []) or []:
                try:
                    base = int(cid) % 10000
                except (TypeError, ValueError):
                    base = cid
                add_holder("cards", base, pname)
            for aff in gear.get("affixes", []) or []:
                if aff.get("skill"):
                    add_holder("skills", aff["skill"], pname)
        for tid in (p.get("talents") or {}).keys():
            add_holder("talents", tid, pname)

    # records -------------------------------------------------------------
    jobs = []
    for job in CU:
        jid = job["id"]
        branches = []
        for index, br in enumerate(I.get(jid, []) or []):
            name, name_s = localized_pair(br.get("name"))
            desc, desc_s = pair(br.get("desc"))
            icon = br.get("icon")
            branches.append(
                {
                    "index": index, "name": name, "nameS": name_s, "desc": desc, "descS": desc_s,
                    "icon": icon_map.get(icon), "iconKey": icon,
                }
            )
        name, name_s = localized_pair(job.get("name"))
        desc, desc_s = pair(job.get("desc"))
        skill_ids = list(L.get(jid, []) or [])
        talent_ids = [tid for tid, t in D.items() if t.get("job") == jid]
        jobs.append(
            {
                "id": jid,
                "name": name or jid,
                "nameS": name_s,
                "en": jid.replace("_", " ").title(),
                "desc": desc,
                "descS": desc_s,
                "base": job.get("base"),
                "tier": job.get("tier"),
                "rank": job.get("rank"),
                "hp": job.get("hp"),
                "speed": job.get("speed"),
                "armor": job.get("armor"),
                "scaling": job.get("scaling"),
                "start": job.get("start"),
                "mount": job.get("mount"),
                "icon": icon_map.get("job_" + jid) or icon_map.get("job_" + str(job.get("base") or "")),
                "iconKey": "job_" + jid,
                "branches": branches,
                "skillIds": skill_ids,
                "talentIds": talent_ids,
                "holders": holders.get("jobs", {}).get(jid, []),
            }
        )

    skills = []
    skill_jobs: dict[str, list[str]] = {}
    for jid, ids in L.items():
        for sid in ids:
            skill_jobs.setdefault(sid, [])
            if jid not in skill_jobs[sid]:
                skill_jobs[sid].append(jid)
    for sid, sk in G.items():
        name, name_s = localized_pair(sk.get("name"))
        desc, desc_s = pair(sk.get("desc"))
        icon = sk.get("icon")
        skills.append(
            {
                "id": sid,
                "name": name or sid,
                "nameS": name_s,
                "en": sid.replace("_", " ").title(),
                "desc": desc,
                "descS": desc_s,
                "icon": icon_map.get(icon),
                "iconKey": icon,
                "kind": sk.get("kind"),
                "maxLevel": sk.get("maxLevel"),
                "type": sk.get("type"),
                "tags": sk.get("tags", []),
                "weapons": sk.get("weapons", []),
                "needsShield": bool(sk.get("needsShield")),
                "jobIds": skill_jobs.get(sid, []),
                "holders": holders.get("skills", {}).get(sid, []),
            }
        )

    talents = []
    for tid, tal in D.items():
        name, name_s = localized_pair(tal.get("name"))
        desc, desc_s = pair(tal.get("desc"))
        icon = tal.get("icon")
        jid = tal.get("job")
        branch_idx = tal.get("branch")
        branch_name = None
        branch_name_s = None
        if jid in I and isinstance(branch_idx, int) and 0 <= branch_idx < len(I[jid]):
            branch_name, branch_name_s = localized_pair(I[jid][branch_idx].get("name"))
        talents.append(
            {
                "id": tid,
                "name": name or tid,
                "nameS": name_s,
                "en": tid.split(".")[-1].replace("_", " ").title(),
                "desc": desc,
                "descS": desc_s,
                "icon": icon_map.get(icon),
                "iconKey": icon,
                "jobId": jid,
                "branch": branch_idx,
                "branchName": branch_name,
                "branchNameS": branch_name_s,
                "row": tal.get("row"),
                "col": tal.get("col"),
                "maxRank": tal.get("maxRank"),
                "weapons": tal.get("weapons", []),
                "needsShield": bool(tal.get("needsShield")),
                "req": tal.get("req"),
                "req2": tal.get("req2"),
                "mod": tal.get("mod"),
                "gearStat": tal.get("gearStat"),
                "holders": holders.get("talents", {}).get(tid, []),
            }
        )

    equipment = []
    for eid, eq in BR.items():
        eid_s = str(eid)
        item = item_entries.get(eid_s, {})
        desc = join_desc(item.get("description"))
        desc_s = convert_s(desc, t2s) if desc else None
        raw_name = item.get("name") or f"Equipment #{eid}"
        name, name_s = localized_pair(raw_name)
        effects, effects_s = text_list_pair(effect_texts.get("equipment", {}).get(eid_s, []), t2s)
        tier_effects_raw = effect_texts.get("equipmentTiers", {}).get(eid_s) or []
        tier_effects, tier_effects_s = text_list_pair(
            [line for tier in tier_effects_raw for line in (tier or [])], t2s
        )
        tier_count = len(tier_effects)
        tier_effects_nested = []
        tier_effects_s_nested: list[list[str]] = []
        cursor = 0
        for tier in tier_effects_raw:
            count = len(tier or [])
            tier_effects_nested.append(tier_effects[cursor:cursor + count])
            tier_effects_s_nested.append((tier_effects_s or [""] * tier_count)[cursor:cursor + count] if tier_effects_s else [])
            cursor += count
        wt = eq.get("wtype")
        wt_name, wt_name_s = wtype_names.get(wt, (None, None)) if wt else (None, None)
        record = {
            "id": eid_s,
            "name": name,
            "nameS": name_s,
            "en": raw_name,
            "desc": desc,
            "descS": desc_s,
            "icon": item_map.get(eid_s),
            "image": item_map.get(eid_s),
            "slot": eq.get("slot"),
            "cardSlots": eq.get("cardSlots"),
            "wtype": wt,
            "wtypeName": wt_name,
            "wtypeNameS": wt_name_s,
            "base": eq.get("base"),
            "bonuses": eq.get("bonuses", []),
            "effects": effects,
            "effectsS": effects_s,
            "jobs": eq.get("jobs", []),
            "flags": flags_for(eq, flags_def),
            "holders": holders.get("equipment", {}).get(eid_s, []),
        }
        if tier_effects_nested:
            record["tierEffects"] = tier_effects_nested
            record["tierEffectsS"] = tier_effects_s_nested if tier_effects_s is not None else None
        equipment.append(record)

    items = []
    for iid, item in item_entries.items():
        desc = join_desc(item.get("description"))
        desc_s = convert_s(desc, t2s) if desc else None
        raw_name = item.get("name") or f"Item #{iid}"
        name, name_s = localized_pair(raw_name)
        items.append(
            {
                "id": str(iid),
                "name": name,
                "nameS": name_s,
                "en": raw_name,
                "desc": desc,
                "descS": desc_s,
                "icon": item_map.get(str(iid)),
                "image": item_map.get(str(iid)),
                "slots": item.get("slots"),
                "equipmentId": str(iid) if str(iid) in BR else None,
                "holders": holders.get("items", {}).get(str(iid), []),
            }
        )

    cards = []
    for cid, card in BT.items():
        item = card_entries.get(str(cid), {})
        monster = BJ.get(card.get("monster"), {})
        desc = join_desc(item.get("description"))
        desc_s = convert_s(desc, t2s) if desc else None
        raw_name = item.get("name") or (monster.get("name") + " Card" if monster.get("name") else f"Card #{cid}")
        name, name_s = localized_pair(raw_name)
        monster_raw = monster.get("name")
        monster_name, _ = localized_pair(monster_raw) if monster_raw else (None, None)
        if (
            monster_raw
            and monster_name
            and re.search(r"[\u3400-\u9fff]", monster_name)
            and not re.search(r"[\u3400-\u9fff]", name)
            and normalize_name_key(raw_name) == normalize_name_key(monster_raw + " Card")
        ):
            derived = monster_name + "卡片"
            simplified = convert_s(derived, t2s)
            name, name_s = derived, (simplified if simplified != derived else None)
        card_effects, card_effects_s = text_list_pair(effect_texts.get("cards", {}).get(str(cid), []), t2s)
        if not card_effects:
            raise RuntimeError(f"official effect text missing for card {cid}")
        cards.append(
            {
                "id": str(cid),
                "name": name,
                "nameS": name_s,
                "en": raw_name,
                "desc": desc,
                "descS": desc_s,
                "monsterId": card.get("monster"),
                "monsterName": monster_name,
                "compound": card.get("compound"),
                "bonuses": card.get("bonuses", []),
                "effects": card_effects,
                "effectsS": card_effects_s,
                "flags": flags_for(card, flags_def),
                "image": (card_map.get(str(cid)) or {}).get("image"),
                "thumb": (card_map.get(str(cid)) or {}).get("thumb"),
                "holders": holders.get("cards", {}).get(str(cid), []),
            }
        )

    stages_by_monster: dict[str, list[str]] = {}
    stages_by_map: dict[str, list[str]] = {}
    for sid, stage in CA.items():
        stages_by_map.setdefault(stage.get("map"), []).append(sid)
        seen = set()
        for wave in stage.get("waves", []) or []:
            for mid in wave.get("pool", []) or []:
                if mid not in seen:
                    seen.add(mid)
                    stages_by_monster.setdefault(mid, []).append(sid)
        for boss in stage.get("bosses", []) or []:
            mid = boss.get("id")
            if mid and mid not in seen:
                seen.add(mid)
                stages_by_monster.setdefault(mid, []).append(sid)

    monsters = []
    for mid, mon in BJ.items():
        drops = CB.get(mid, []) or []
        raw_name = mon.get("name") or mid
        name, name_s = localized_pair(raw_name)
        monsters.append(
            {
                "id": mid,
                "name": name,
                "nameS": name_s,
                "en": raw_name,
                "level": mon.get("level"),
                "hp": mon.get("hp"),
                "speed": mon.get("speed"),
                "damage": mon.get("damage"),
                "exp": mon.get("exp"),
                "radius": mon.get("radius"),
                "flags": flags_for(mon, flags_def),
                "cardId": str(EW[mid]) if mid in EW else None,
                "dropIds": [str(d.get("id")) for d in drops],
                "drops": drops,
                "stageIds": stages_by_monster.get(mid, []),
            }
        )

    stages = []
    for sid, stage in CA.items():
        monster_ids = []
        for wave in stage.get("waves", []) or []:
            for mid in wave.get("pool", []) or []:
                if mid not in monster_ids:
                    monster_ids.append(mid)
        for boss in stage.get("bosses", []) or []:
            mid = boss.get("id")
            if mid and mid not in monster_ids:
                monster_ids.append(mid)
        stage_en = sid.replace("_", " ").title()
        stage_name, stage_name_s = localized_pair(stage_en)
        if not re.search(r"[\u3400-\u9fff]", stage_name):
            stage_name, stage_name_s = sid, None
        stages.append(
            {
                "id": sid,
                "name": stage_name,
                "nameS": stage_name_s,
                "en": stage_en,
                "map": stage.get("map"),
                "mapName": CD.get(stage.get("map")),
                "chapter": stage.get("chapter"),
                "bgm": stage.get("bgm"),
                "runLength": stage.get("runLength"),
                "jobCap": stage.get("jobCap"),
                "jobExp": stage.get("jobExp"),
                "mobExpBy": stage.get("mobExpBy"),
                "mobHp": stage.get("mobHp"),
                "mobDmg": stage.get("mobDmg"),
                "bossHp": stage.get("bossHp"),
                "flags": flags_for(stage, flags_def),
                "waves": stage.get("waves", []),
                "bosses": stage.get("bosses", []),
                "monsterIds": monster_ids,
                "mapImage": map_map.get(stage.get("map")),
            }
        )

    maps = []
    for map_id in map_entries:
        stages_here = stages_by_map.get(map_id, [])
        raw_name = CD.get(map_id) or map_id
        name, name_s = localized_pair(raw_name)
        maps.append(
            {
                "id": map_id,
                "name": name,
                "nameS": name_s,
                "en": map_id,
                "image": map_map.get(map_id),
                "stageIds": stages_here,
                "mapPath": map_entries.get(map_id),
            }
        )

    pets = []
    for pet in parse_pets(main_js):
        pid = pet["id"]
        mon = BJ.get(pid, {})
        egg = item_entries.get(str(pet.get("egg"))) if pet.get("egg") is not None else None
        raw_name = mon.get("name") or pid.replace("_", " ").title()
        name, name_s = localized_pair(raw_name)
        pets.append(
            {
                "id": pid,
                "name": name,
                "nameS": name_s,
                "en": raw_name,
                "desc": None,
                "descS": None,
                "icon": item_map.get(str(pet.get("egg"))) if pet.get("egg") is not None else None,
                "monsterId": pid if pid in BJ else None,
                "eggId": str(pet.get("egg")) if pet.get("egg") is not None else None,
                "accId": str(pet.get("acc")) if pet.get("acc") is not None else None,
                "from": pet.get("from"),
                "bonusesRaw": pet.get("bonusesRaw"),
                "eggName": egg.get("name") if egg else None,
                "holders": holders.get("pets", {}).get(pid, []),
            }
        )

    return {
        "jobs": jobs, "skills": skills, "talents": talents, "equipment": equipment,
        "items": items, "cards": cards, "monsters": monsters, "stages": stages,
        "maps": maps, "pets": pets,
    }


def build_index(records, t2s):
    index = []
    for cat, rows in records.items():
        for row in rows:
            name = row.get("name") or row.get("id")
            name_s = row.get("nameS")
            en = row.get("en")
            subs = []
            for key in ("slot", "compound", "kind", "type", "jobId", "branchName", "monsterName", "mapName", "chapter"):
                val = row.get(key)
                if isinstance(val, str) and val and val not in subs:
                    subs.append(val)
            if row.get("flags"):
                subs.extend(row["flags"])
            if cat == "stages" and row.get("mapName"):
                subs.append(str(row["mapName"]))
            search_parts = [str(row.get("id", "")), name or "", name_s or "", en or "", " ".join(subs)]
            desc = row.get("desc") or ""
            if desc:
                search_parts.append(desc[:240])
            desc_zh = row.get("descZh") or ""
            if desc_zh:
                search_parts.append(desc_zh[:240])
            desc_zh_s = row.get("descZhS") or ""
            if desc_zh_s:
                search_parts.append(desc_zh_s[:240])
            entry = {
                "cat": cat,
                "id": str(row.get("id")),
                "name": name,
                "nameS": name_s,
                "en": en,
                "icon": row.get("icon"),
                "image": row.get("thumb") or row.get("image"),
                "sub": " · ".join(subs[:4]),
                "search": " ".join(search_parts).lower(),
            }
            if row.get("holders"):
                entry["holders"] = row["holders"]
            index.append(entry)
    return index


REINDEX_CATEGORIES = (
    "jobs", "skills", "talents", "equipment", "items", "cards", "monsters", "stages", "maps", "pets",
)


def reindex_existing() -> int:
    """Rebuild index.json + gear-lookup from existing category files, no network."""
    records = {}
    for cat in REINDEX_CATEGORIES:
        path = WIKI_DIR / f"{cat}.json"
        if not path.exists():
            print(f"reindex: missing {path}", flush=True)
            return 1
        data = json.loads(path.read_text(encoding="utf-8"))
        records[cat] = data.get("items") or []

    from build_desc_zh import apply_source_to_records, load_source as load_desc_source, SourceError
    try:
        source = load_desc_source(WIKI_DIR / "desc-zh-source.json")
        stats = apply_source_to_records(records, source)
        for cat, rows in records.items():
            write_json(
                WIKI_DIR / f"{cat}.json",
                {"schemaVersion": 1, "cat": cat, "count": len(rows), "items": rows},
                compact=True,
            )
        print(
            "desc zh:"
            f" sourceTexts={len(source['texts'])}"
            f" translatedRecords={stats['translatedRecords']}"
            f" missing={len(stats['missing'])}",
            flush=True,
        )
    except SourceError as exc:
        print(f"desc zh: skipped ({exc})", flush=True)

    index = build_index(records, {})
    write_json(WIKI_DIR / "index.json", {"schemaVersion": 1, "count": len(index), "items": index}, compact=True)
    meta_path = WIKI_DIR / "meta.json"
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        meta["counts"] = {cat: len(rows) for cat, rows in records.items()}
        write_json(meta_path, meta, compact=False)
    print(
        f"index: {len(index)} entries; total records: {sum(len(rows) for rows in records.values())}",
        flush=True,
    )

    from build_gear_lookup import write_lookup
    lookup_path, lookup_stats, lookup_size = write_lookup(ROOT)
    print(
        "gear lookup:"
        f" equipment={lookup_stats['equipment']}"
        f" cards={lookup_stats['cards']}"
        f" skills={lookup_stats['skills']}"
        f" bytes={lookup_size}"
        f" out={lookup_path}",
        flush=True,
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh-assets", action="store_true", help="re-download all images even if cached")
    parser.add_argument("--max-workers", type=int, default=16)
    parser.add_argument(
        "--reindex-only",
        action="store_true",
        help="rebuild index.json/meta counts/gear-lookup from local category files without fetching upstream",
    )
    args = parser.parse_args()

    if args.reindex_only:
        return reindex_existing()

    WIKI_DIR.mkdir(parents=True, exist_ok=True)
    tables, main_js, t2s, manifest, source_meta, official_names, effect_texts = load_bundle_tables()
    icon_map, item_map, card_map, map_map, failures = download_assets(
        manifest, WIKI_DIR, args.refresh_assets, args.max_workers
    )
    records = build_wiki(
        tables, main_js, t2s, manifest, source_meta, icon_map, item_map, card_map, map_map,
        official_names=official_names, effect_texts=effect_texts,
    )
    print(f"official name table: {len(official_names)} entries", flush=True)

    # Merge the reviewed non-official Chinese description translations so a
    # wiki refresh never loses descZh / descZhS.  A missing translation is only
    # a statistic here; the site falls back to the official English text.
    from build_desc_zh import apply_source_to_records, load_source as load_desc_source, SourceError
    try:
        desc_source = load_desc_source(WIKI_DIR / "desc-zh-source.json")
        desc_stats = apply_source_to_records(records, desc_source)
        print(
            "desc zh:"
            f" sourceTexts={len(desc_source['texts'])}"
            f" translatedRecords={desc_stats['translatedRecords']}"
            f" missing={len(desc_stats['missing'])}",
            flush=True,
        )
    except SourceError as exc:
        print(f"desc zh: skipped ({exc})", flush=True)
    for cat, rows in records.items():
        missing_names = [
            str(row.get("id"))
            for row in rows
            if not re.search(r"[\u3400-\u9fff]", f"{row.get('name') or ''}{row.get('nameS') or ''}")
        ]
        if missing_names:
            print(
                f"untranslated names: {cat}={len(missing_names)}/{len(rows)} sample={missing_names[:5]}",
                flush=True,
            )

    wiki_readme = {
        "schemaVersion": 1,
        "source": {
            "base": OFFICIAL,
            "assetsBase": ASSET_BASE,
            "version": source_meta.get("version", ""),
            "main": source_meta.get("mainUrl"),
            "soul": source_meta.get("soulUrl"),
            "officialNames": source_meta.get("officialNames", 0),
            "public": True,
        },
        "notes": {
            "zh": "数据由官方公开静态模块与资源清单抽取；名称优先使用客户端内置官方繁体中文名表，未覆盖条目保留原文并标注「官方未译」，不进行机器翻译。",
            "en": "Extracted from official public static modules and the asset manifest. Names prefer the client's built-in official zh-Hant table; uncovered names stay as-is and are marked untranslated, without machine translation.",
        },
        "categories": {
            "jobs": {"zh": "职业", "en": "Jobs"},
            "skills": {"zh": "技能", "en": "Skills"},
            "talents": {"zh": "天赋", "en": "Talents"},
            "equipment": {"zh": "装备", "en": "Equipment"},
            "items": {"zh": "道具", "en": "Items"},
            "cards": {"zh": "卡片", "en": "Cards"},
            "monsters": {"zh": "怪物", "en": "Monsters"},
            "stages": {"zh": "关卡", "en": "Stages"},
            "maps": {"zh": "地图", "en": "Maps"},
            "pets": {"zh": "宠物", "en": "Pets"},
        },
        "counts": {cat: len(rows) for cat, rows in records.items()},
    }

    total = 0
    for cat, rows in records.items():
        write_json(
            WIKI_DIR / f"{cat}.json",
            {"schemaVersion": 1, "cat": cat, "count": len(rows), "items": rows},
            compact=True,
        )
        total += len(rows)
        print(f"{cat}: {len(rows)}", flush=True)

    index = build_index(records, t2s)
    write_json(WIKI_DIR / "index.json", {"schemaVersion": 1, "count": len(index), "items": index}, compact=True)
    write_json(WIKI_DIR / "meta.json", wiki_readme, compact=False)
    print(f"index: {len(index)} entries; total records: {total}", flush=True)

    # The drawer uses a small lookup generated from the published snapshot and
    # the wiki categories above.  Build it after the category files are written
    # so a manual wiki refresh always leaves both datasets in sync.
    from build_gear_lookup import write_lookup
    lookup_path, lookup_stats, lookup_size = write_lookup(ROOT)
    print(
        "gear lookup:"
        f" equipment={lookup_stats['equipment']}"
        f" cards={lookup_stats['cards']}"
        f" skills={lookup_stats['skills']}"
        f" bytes={lookup_size}"
        f" out={lookup_path}",
        flush=True,
    )
    print(f"asset download failures: {len(failures)}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
