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
    "drawerKicker", "drawerTitle", "drawerSubtitle", "drawerClose", "drawerUpdated",
    "drawerRefresh", "drawerRefreshLabel", "drawerBody", "drawerLive",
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
        "favicon.svg", "build.json", "data/profiles.json",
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
            "index.html", "styles.css", "app.js", "i18n.js", "config.js",
            "favicon.svg", "data/profiles.json",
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
    required_i18n = {"brand.name", "brand.sub", "brand.region", "hero.eyebrow", "a11y.skip"}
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
        "finishDrawerLoad",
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
        "docs/API.md": ["/api/rank", "/api/inspect", "data/profiles.json", "CORS", "429", "X-Relay-Cache", "官方未返回"],
        "docs/history-model.md": ["Snapshot", "HistoryStore", "rank_entries", "features.history"],
        "README.md": ["guofu-rank", "build_pages.py", "qa_site.py", "玩家详情", "/api/inspect", "data/profiles.json", "update_profile_snapshot.py"],
        "PRODUCT.md": ["玩家详情", "/api/inspect", "官方未返回", "data/profiles.json"],
        "DESIGN.md": ["抽屉", "drawer", "player"],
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
