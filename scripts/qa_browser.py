#!/usr/bin/env python3
"""Browser QA for RO-Guofu (Playwright, Chromium).

Prerequisites:
  - Node 24+ (used to spawn a fresh low-limit relay for the 429 CORS check)
  - `python scripts/build_pages.py --dev` has produced dist/ with relayBase
    http://127.0.0.1:8787
  - a static server serves dist/ at --page-url
  - the local relay is running at http://127.0.0.1:8787 (or configure dist)

The script exercises the real upstream through the relay for the happy path,
then uses Playwright route fixtures for deterministic loading/error/empty/
rate-limit/timeout cases. It never sends credentials or writes upstream data.
"""
from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
CATS = ["power", "kafra", "level", "job", "stage", "kills", "tower", "onlineD", "onlineW", "online"]
JOBS = ["swordsman", "archer", "thief", "mage", "acolyte", "merchant", "super_novice", "ninja", "gunslinger", "taekwon"]
ALL_JOBS = ["all"] + JOBS
XSS_NAME = '<img src=x onerror="window.__xss=1">'
LONG_NAME = "超长玩家名" + "很长的名字" * 20 + "ABCDEFGHIJKLMNOPQRST"
LONG_GEAR_TEXT = "极长的装备名称与词条文本" * 8 + "EndOfLongGearName"
LONG_STAT_KEY = "veryLongOfficialStatKey_" + "X" * 80

FORMATTED_VALUES = {
    "power": ("3,725", ""),
    "kafra": ("3,725 点", ""),
    "level": ("等级 3,725", "转生 3"),
    "job": ("职业等级 3,725", ""),
    "stage": ("3,725 / 57", "MVP 3"),
    "kills": ("3,725 只", ""),
    "tower": ("3,725 分", "3 层"),
    "onlineD": ("1 小时 2 分", ""),
    "onlineW": ("1 小时 2 分", ""),
    "online": ("1 小时 2 分", ""),
}

CHECKS = 0
FAILS = 0


def check(name: str, condition: bool, detail: str = "") -> None:
    global CHECKS, FAILS
    CHECKS += 1
    if condition:
        print(f"[ok] {name}")
    else:
        FAILS += 1
        print(f"[FAIL] {name}" + (f": {detail}" if detail else ""))


def query_of(url: str) -> dict[str, list[str]]:
    return parse_qs(urlparse(url).query)


def with_query(base: str, query: str) -> str:
    return f"{base}{'&' if '?' in base else '?'}{query}"


def payload_for(cat: str, job: str, *, empty: bool = False) -> dict:
    now = int(time.time() * 1000)
    if empty:
        rows = []
        total = 0
    else:
        rows = [
            {
                "rank": i + 1,
                "name": f"测试玩家{i + 1}",
                "job": JOBS[i % len(JOBS)],
                "promotion": "knight" if i == 0 else None,
                "v": 12345 - i * 17,
                "sub": 3 if i % 3 == 0 else 0,
                "g": "m",
            }
            for i in range(30)
        ]
        total = 106
    return {
        "cat": cat,
        "job": job,
        "at": now - 500,
        "now": now,
        "total": total,
        "stages": 57,
        "jobs": JOBS,
        "rows": rows,
    }


def inspect_fixture(name: str, *, long: bool = False, xss: bool = False) -> dict:
    """Full-shaped /api/inspect fixture. Extra keys exercise read-only fallback."""
    poison = XSS_NAME if xss else "官方附加字段"
    affix = LONG_GEAR_TEXT if long else "暴击 +12"
    gear_extra = LONG_GEAR_TEXT if long else "未映射的装备字段"
    stats = {
        "str": 99, "agi": 88, "vit": 77, "int": 66, "dex": 55, "luk": 44,
        "hp": 12345, "sp": 678, "atk": 4321, "def": 876,
        "officialExtraStat": 7,
    }
    if long:
        stats[LONG_STAT_KEY] = "long-stat-value"
    return {
        "ok": True,
        "name": name,
        "look": {
            "gender": "m", "hair": 5, "hairColor": 2, "cloth": 3,
            "job": "swordsman", "promotion": "knight",
            "extraLook": poison,
        },
        "p": {
            "level": 99,
            "jobLevel": 70,
            "gs": 12345,
            "reb": 3,
            "job": "swordsman",
            "promotion": "knight",
            "createdAt": "2026-01-02T03:04:05.000Z",
            "exp": 987654321,
            "jobExp": 123456789,
            "spec": "rune",
            "specs": {"rune": 3, "holy": 1},
            "jobLvOf": {"rune": 70, "holy": 40},
            "talents": {"1001": 3, "1002": 1},
            "stats": stats,
            "gear": [
                {
                    "slot": "weapon", "itemId": 1501, "cards": [4001, 4002],
                    "refine": 7, "quality": 3, "star": 2, "affixes": [affix, "命中 +5"],
                    "ilvl": 100, "tier": 1, "displayName": gear_extra,
                },
                {
                    "slot": "armor", "itemId": 1502, "cards": [], "refine": 5,
                    "quality": 2, "star": 1, "affixes": "未映射的词条形状",
                    "ilvl": 95, "tier": 2,
                    **({"displayName": gear_extra} if long else {}),
                },
            ],
            "record": {
                "bestLevel": 10, "bestTime": 300, "bestKills": 50,
                "totalKills": 500, "runs": 9, "wins": 4, "mvpsDefeated": 3,
                "extraRecord": poison,
            },
            "pet": {"id": 1001, "acc": 2, "extraPet": poison},
            "cos": {"head_top": 2001, "head_mid": 0, "head_low": 0, "extraCos": poison},
            "extraP": poison,
        },
        "extraRoot": poison,
    }


def snapshot_fixture(name: str, captured_at: str = "2026-11-02T03:04:05.000Z") -> dict:
    """Published-snapshot fixture with values distinct from the relay fixture."""
    data = inspect_fixture(name)
    data["look"]["promotion"] = "rune_knight"
    data["p"]["level"] = 88
    data["p"]["jobLevel"] = 66
    data["p"]["gs"] = 54321
    data["p"]["record"]["stage"] = 7
    data["p"]["record"]["mvps"] = 4
    return {
        "schemaVersion": 1,
        "generatedAt": "2026-12-24T11:20:00.000Z",
        "players": {
            name: {
                "name": name,
                "look": data["look"],
                "p": data["p"],
                "capturedAt": captured_at,
            }
        },
    }


class MockRelay:
    def __init__(self) -> None:
        self.mode = "ok"
        self.delay = 0.0
        self.delays: dict[str, float] = {}
        self.calls: list[tuple[str, str]] = []
        self.inspect_mode = "full"
        self.inspect_delay = 0.0
        self.inspect_calls: list[str] = []
        self.snapshot_data = None
        self.snapshot_mode = "ok"
        self.snapshot_delay = 0.0
        self.snapshot_calls: list[str] = []

    async def handle(self, route) -> None:
        q = parse_qs(urlparse(route.request.url).query)
        cat = (q.get("cat") or ["power"])[0]
        job = (q.get("job") or ["all"])[0]
        self.calls.append((cat, job))
        mode = self.mode
        delay = self.delay + (self.delays.get(cat, 0.0) if self.delays else 0.0)
        if mode == "timeout":
            delay = max(delay, 9.2)
        if delay:
            await asyncio.sleep(delay)
        headers = {
            "content-type": "application/json; charset=utf-8",
            "access-control-allow-origin": "*",
            "access-control-expose-headers": "Retry-After, X-Relay-Cache, X-Relay-Fetched-At",
            "cache-control": "no-store",
        }
        try:
            if mode == "fail":
                await route.fulfill(status=502, headers=headers, body=json.dumps({"error": "upstream_unreachable"}))
            elif mode == "429":
                headers["retry-after"] = "7"
                await route.fulfill(status=429, headers=headers, body=json.dumps({"error": "rate_limited"}))
            elif mode == "xss":
                body = payload_for(cat, job)
                body["rows"][0]["name"] = XSS_NAME
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
            elif mode == "long":
                body = payload_for(cat, job)
                body["rows"][0]["name"] = LONG_NAME
                body["rows"][1]["name"] = "第二名非常接近上限的玩家名" + "名" * 90
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
            elif mode == "formatted":
                body = payload_for(cat, job)
                body["rows"][0].update({"v": 3725, "sub": 3, "job": "swordsman", "promotion": "knight", "g": "m"})
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
            else:
                body = payload_for(cat, job, empty=(mode == "empty"))
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
        except Exception:
            # The page may have aborted a timed-out route or closed while the
            # fixture was sleeping; that is expected for the timeout test.
            pass

    async def handle_inspect(self, route) -> None:
        q = parse_qs(urlparse(route.request.url).query)
        name = (q.get("name") or [""])[0]
        self.inspect_calls.append(name)
        mode = self.inspect_mode
        delay = self.inspect_delay
        if mode == "timeout":
            delay = max(delay, 9.2)
        if delay:
            await asyncio.sleep(delay)
        headers = {
            "content-type": "application/json; charset=utf-8",
            "access-control-allow-origin": "*",
            "access-control-expose-headers": "Retry-After, X-Relay-Cache, X-Relay-Fetched-At",
            "cache-control": "no-store",
        }
        try:
            if mode == "network":
                await route.abort("failed")
            elif mode == "404":
                await route.fulfill(status=404, headers=headers, body=json.dumps({"error": "player_not_found"}))
            elif mode == "429":
                headers["retry-after"] = "7"
                await route.fulfill(status=429, headers=headers, body=json.dumps({"error": "rate_limited"}))
            elif mode == "502":
                await route.fulfill(status=502, headers=headers, body=json.dumps({"error": "upstream_error", "upstreamStatus": 502}))
            elif mode == "invalid_json":
                await route.fulfill(status=200, headers=headers, body="not json at all")
            elif mode == "invalid_shape":
                await route.fulfill(status=200, headers=headers, body=json.dumps({"ok": True, "name": name}))
            elif mode == "empty":
                await route.fulfill(status=200, headers=headers, body=json.dumps({"ok": True}))
            elif mode == "xss":
                body = inspect_fixture(name, xss=True)
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
            elif mode == "partial":
                body = {"ok": True, "name": name, "look": {"gender": "m"}, "p": {"level": 99, "stats": {"str": 99}, "gear": []}}
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
            else:
                body = inspect_fixture(name, long=(name == LONG_NAME or name == "第二名非常接近上限的玩家名" + "名" * 90))
                await route.fulfill(status=200, headers=headers, body=json.dumps(body, ensure_ascii=False))
        except Exception:
            # The page may abort a timed-out/closed dialog request while this
            # fixture is still sleeping; expected for the timeout/abort cases.
            pass

    async def handle_snapshot(self, route) -> None:
        self.snapshot_calls.append(route.request.url)
        if self.snapshot_data is None:
            await route.continue_()
            return
        if self.snapshot_delay:
            await asyncio.sleep(self.snapshot_delay)
        headers = {
            "content-type": "application/json; charset=utf-8",
            "access-control-allow-origin": "*",
            "cache-control": "no-store",
        }
        try:
            if self.snapshot_mode == "fail":
                await route.fulfill(status=500, headers=headers, body="snapshot unavailable")
            elif self.snapshot_mode == "invalid":
                await route.fulfill(status=200, headers=headers, body="not json at all")
            else:
                await route.fulfill(
                    status=200,
                    headers=headers,
                    body=json.dumps(self.snapshot_data, ensure_ascii=False),
                )
        except Exception:
            # Closing the dialog/context aborts a delayed snapshot request.
            pass


async def new_page(browser, *, mock: MockRelay | None = None, viewport=(1440, 900), color_scheme: str | None = None):
    context_kwargs = {"viewport": {"width": viewport[0], "height": viewport[1]}, "locale": "zh-CN"}
    if color_scheme:
        context_kwargs["color_scheme"] = color_scheme
    context = await browser.new_context(**context_kwargs)
    page = await context.new_page()
    page_errors: list[str] = []
    console_errors: list[str] = []
    page.on("pageerror", lambda err: page_errors.append(str(err)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    if mock is not None:
        await page.route("**/api/rank*", mock.handle)
        await page.route("**/api/inspect*", mock.handle_inspect)
        await page.route("**/data/profiles.json*", mock.handle_snapshot)
    return context, page, page_errors, console_errors


async def wait_success(page, count: int | None = None, timeout: int = 20000) -> None:
    await page.wait_for_function(
        "() => { const d = document.querySelector('#statusDot'); const b = document.querySelector('#refreshBtn');"
        " return d && d.classList.contains('is-fresh') && b && !b.disabled; }",
        timeout=timeout,
    )
    if count is not None:
        await page.wait_for_function(
            "(n) => document.querySelectorAll('#rankBody tr.data-row').length === n",
            arg=count,
            timeout=timeout,
        )


async def text(page, selector: str, first: bool = False) -> str:
    loc = page.locator(selector)
    if first:
        loc = loc.first
    return (await loc.inner_text()).strip()


async def overflow_info(page) -> dict:
    return await page.evaluate(
        """() => ({
          doc: document.documentElement.scrollWidth,
          body: document.body.scrollWidth,
          win: window.innerWidth,
          controls: [...document.querySelectorAll('.header-inner, .header-controls, .controls-row, .board-foot, .meta-bar')]
            .map(el => { const r = el.getBoundingClientRect(); return {c: el.className, l: r.left, r: r.right}; })
            .filter(x => x.l < -1 || x.r > window.innerWidth + 1)
        })"""
    )


async def contrast_audit(page) -> list[dict]:
    return await page.evaluate(
        """() => {
          const parse = (s) => {
            const m = String(s).match(/rgba?\\(([^)]+)\\)/);
            if (!m) return null;
            const p = m[1].split(',').map(x => parseFloat(x.trim()));
            return {r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1};
          };
          const blend = (fg, bg) => ({
            r: fg.r * fg.a + bg.r * (1 - fg.a),
            g: fg.g * fg.a + bg.g * (1 - fg.a),
            b: fg.b * fg.a + bg.b * (1 - fg.a),
            a: 1,
          });
          const bgOf = (el) => {
            const layers = [];
            let cur = el;
            while (cur) {
              const c = parse(getComputedStyle(cur).backgroundColor);
              if (c && c.a > 0) layers.push(c);
              cur = cur.parentElement;
            }
            let out = {r: 255, g: 255, b: 255, a: 1};
            for (let i = layers.length - 1; i >= 0; i -= 1) out = blend(layers[i], out);
            return out;
          };
          const lum = (c) => {
            const f = (v) => { v /= 255; return v <= 0.04045 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
            return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
          };
          const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
          const sels = ['#heroTitle', '#heroLede', '.meta-label', '.cat-desc', '.cat-tab[aria-selected="true"]', '.player-name', '.v-main', '#refreshBtn',
            '#drawerTitle', '#drawerSubtitle', '.row-label', '.section-label', '.row-label', '.row-value', '.missing-tag', '.drawer-state-body'];
          return sels.map(sel => {
            const el = document.querySelector(sel);
            if (!el) return {sel, found: false};
            const cs = getComputedStyle(el);
            const fg = parse(cs.color);
            const bg = bgOf(el);
            const fga = fg ? blend(fg, bg) : null;
            return {sel, found: true, ratio: fga ? Number(ratio(fga, bg).toFixed(2)) : 0, color: cs.color, bg: getComputedStyle(el).backgroundColor, fontSize: cs.fontSize};
          });
        }"""
    )


async def test_live(browser, args, page_url: str) -> None:
    context, page, page_errors, console_errors = await new_page(browser)
    requests: list[str] = []
    page.on("request", lambda req: requests.append(req.url))
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        first_title = await page.title()
        check("live.initial_title_and_brand", first_title == "RO-Guofu · 实时榜单"
              and await text(page, "#brandName") == "RO-Guofu"
              and await text(page, "#heroTitle") == "实时榜单",
              f"title={first_title!r} brand={await text(page, '#brandName')!r}")
        check("live.initial_rows", await page.locator("#rankBody tr.data-row").count() == 30
              and await text(page, "#rankBody tr.data-row .rank-num", True) == "1",
              f"rows={await page.locator('#rankBody tr.data-row').count()}")
        check("live.initial_meta",
              re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}", await text(page, "#dataTime")) is not None
              and await page.locator("#dataTime").get_attribute("datetime") is not None
              and re.search(r"共 [\d,]+ 名玩家", await text(page, "#totalText")) is not None
              and re.search(r"前 30 名", await text(page, "#capNote")) is not None
              and "30" in await text(page, "#shownNote")
              and await text(page, "#freshnessText") == "刚刚更新",
              f"time={await text(page, '#dataTime')!r} total={await text(page, '#totalText')!r} cap={await text(page, '#capNote')!r}")
        first_name = await text(page, "#rankBody tr.data-row .player-name", True)
        check("live.initial_row_fields", bool(first_name)
              and await page.locator("#rankBody tr.data-row").first.locator(".c-job").count() == 1
              and await text(page, "#liveRegion") != "", f"first={first_name!r}")
        check("live.relay_only_no_direct_upstream",
              any("/api/rank" in u for u in requests) and not any("45.207.215.237" in u for u in requests),
              f"requests={requests[:8]}")
        check("live.no_page_or_console_errors", not page_errors and not console_errors,
              f"page={page_errors} console={console_errors}")

        # Skip link + keyboard tablist roving focus.
        await page.keyboard.press("Tab")
        check("keyboard.skip_link_first", await page.evaluate("document.activeElement && document.activeElement.id") == "skipLink")
        await page.keyboard.press("Enter")
        await page.wait_for_timeout(50)
        check("keyboard.skip_link_target", page.url.endswith("#rankPanel"), f"url={page.url}")

        async with page.expect_response(lambda r: "/api/rank" in r.url and "cat=kafra" in r.url, timeout=15000) as info:
            await page.click("#tab-kafra")
        await wait_success(page, 30)
        resp = await info.value
        check("live.category_switch", resp.status == 200
              and await page.get_attribute("#tab-kafra", "aria-selected") == "true"
              and await page.get_attribute("#tab-power", "aria-selected") == "false"
              and (query_of(page.url).get("cat") or [""])[0] == "kafra"
              and await page.get_attribute("#rankPanel", "aria-labelledby") == "tab-kafra",
              f"url={page.url} resp={resp.status}")

        await page.focus("#tab-kafra")
        async with page.expect_response(lambda r: "/api/rank" in r.url and "cat=level" in r.url, timeout=15000):
            await page.keyboard.press("ArrowRight")
        await wait_success(page, 30)
        check("keyboard.arrow_moves_tab_and_focus", await page.evaluate("document.activeElement && document.activeElement.id") == "tab-level"
              and (query_of(page.url).get("cat") or [""])[0] == "level",
              f"focus={await page.evaluate('document.activeElement && document.activeElement.id')} url={page.url}")

        async with page.expect_response(lambda r: "/api/rank" in r.url and "job=swordsman" in r.url, timeout=15000):
            await page.select_option("#jobSelect", "swordsman")
        await page.wait_for_function(
            "() => { const d = document.querySelector('#statusDot'); const b = document.querySelector('#refreshBtn');"
            " return d && d.classList.contains('is-fresh') && b && !b.disabled; }",
            timeout=15000,
        )
        live_job_rows = await page.locator("#rankBody tr.data-row").count()
        check("live.job_filter", live_job_rows >= 1 and live_job_rows <= 30
              and await page.input_value("#jobSelect") == "swordsman"
              and (query_of(page.url).get("job") or [""])[0] == "swordsman",
              f"rows={live_job_rows} url={page.url}")

        async with page.expect_response(lambda r: "/api/rank" in r.url and "cat=level" in r.url and "job=swordsman" in r.url, timeout=15000):
            await page.click("#refreshBtn")
        await page.wait_for_function(
            "() => { const d = document.querySelector('#statusDot'); const b = document.querySelector('#refreshBtn');"
            " return d && d.classList.contains('is-fresh') && b && !b.disabled; }",
            timeout=15000,
        )
        check("live.manual_refresh", await page.locator("#rankBody tr.data-row").count() == live_job_rows
              and "榜单已更新" in await text(page, "#liveRegion")
              and await text(page, "#freshnessText") == "刚刚更新",
              f"rows={await page.locator('#rankBody tr.data-row').count()} live={await text(page, '#liveRegion')!r}")

        # Contrast audit on the real rendered page, light and dark.
        light_contrast = await contrast_audit(page)
        light_bad = [x for x in light_contrast if x.get("found") and x["ratio"] < (3.0 if x["sel"] == "#heroTitle" else 4.5)]
        check("a11y.light_contrast", not light_bad, f"bad={light_bad} all={light_contrast}")
        await page.select_option("#themeSelect", "dark")
        check("theme.dark_switch", await page.evaluate("document.documentElement.dataset.theme") == "dark")
        await page.wait_for_timeout(280)
        dark_contrast = await contrast_audit(page)
        dark_bad = [x for x in dark_contrast if x.get("found") and x["ratio"] < (3.0 if x["sel"] == "#heroTitle" else 4.5)]
        check("a11y.dark_contrast", not dark_bad, f"bad={dark_bad} all={dark_contrast}")

        # Traditional Chinese switch + persistence after reload.
        await page.click("#langHant")
        check("lang.traditional", await page.evaluate("document.documentElement.lang") == "zh-Hant"
              and await text(page, "#heroTitle") == "即時榜單"
              and await text(page, "#brandSub") == "RO倖存者 · 即時榜單"
              and await page.title() == "RO-Guofu · 即時榜單"
              and await page.get_attribute("#langHant", "aria-pressed") == "true",
              f"lang={await page.evaluate('document.documentElement.lang')} title={await page.title()}")
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_selector("#rankBody tr.data-row", timeout=20000)
        await wait_success(page)
        check("persistence.theme_lang_after_reload", await page.evaluate("document.documentElement.dataset.theme") == "dark"
              and await page.evaluate("document.documentElement.lang") == "zh-Hant"
              and await page.locator("#rankBody tr.data-row").count() == live_job_rows
              and await page.input_value("#themeSelect") == "dark",
              f"theme={await page.evaluate('document.documentElement.dataset.theme')} lang={await page.evaluate('document.documentElement.lang')}")

        # Responsive: no document overflow and header/controls stay inside viewport.
        for width, height in ((1440, 900), (768, 1024), (390, 844), (360, 740)):
            await page.set_viewport_size({"width": width, "height": height})
            await page.wait_for_timeout(80)
            ov = await overflow_info(page)
            check(f"layout.no_overflow_{width}x{height}", ov["doc"] <= ov["win"] and ov["body"] <= ov["win"] and not ov["controls"], f"{ov}")
            if width <= 390:
                check(f"layout.mobile_hides_secondary_columns_{width}", await page.evaluate(
                    "getComputedStyle(document.querySelector('#thJob')).display === 'none'"
                    " && getComputedStyle(document.querySelector('#thExtra')).display === 'none'"
                    " && getComputedStyle(document.querySelector('.player-job-mobile')).display !== 'none'"
                ))
        check("live.no_page_errors_after_all", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_mock_loading_and_failures(browser, page_url: str) -> None:
    # Loading skeleton, then refresh failure preserves old data, retry recovers.
    mock = MockRelay()
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        check("mock.initial_success", await page.locator("#rankBody tr.data-row").count() == 30
              and mock.calls[0] == ("power", "all"), f"calls={mock.calls}")

        mock.delay = 0.8
        await page.click("#tab-job")
        await page.wait_for_selector("#rankBody tr.skeleton-row", timeout=3000)
        check("loading.skeleton_and_disabled_controls",
              await page.locator("#rankBody tr.skeleton-row").count() == 8
              and await page.locator("#refreshBtn").is_disabled()
              and await text(page, "#refreshLabel") == "刷新中…"
              and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-loading')"),
              f"skel={await page.locator('#rankBody tr.skeleton-row').count()}")
        await wait_success(page, 30)
        mock.delay = 0.0
        check("loading.cleared_after_success", await page.locator("#rankBody tr.skeleton-row").count() == 0
              and not await page.locator("#refreshBtn").is_disabled()
              and await text(page, "#refreshLabel") == "刷新"
              and (query_of(page.url).get("cat") or [""])[0] == "job",
              f"url={page.url}")

        old_name = await text(page, "#rankBody tr.data-row .player-name", True)
        mock.mode = "fail"
        await page.click("#refreshBtn")
        await page.wait_for_selector("#notice:not([hidden])", timeout=6000)
        await page.wait_for_function("() => !document.querySelector('#refreshBtn').disabled", timeout=3000)
        check("refresh.failure_preserves_rows",
              await page.locator("#rankBody tr.data-row").count() == 30
              and await text(page, "#rankBody tr.data-row .player-name", True) == old_name
              and "刷新失败，显示的是上次数据" in await text(page, "#notice .notice-text")
              and await text(page, "#notice .notice-btn") == "重试"
              and await page.evaluate("document.querySelector('#statePanel').hidden")
              and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-stale')")
              and await text(page, "#freshnessText") == "数据可能已过期",
              f"notice={await text(page, '#notice .notice-text')!r} rows={await page.locator('#rankBody tr.data-row').count()}")

        mock.mode = "ok"
        await page.click("#notice .notice-btn")
        await page.wait_for_function("() => document.querySelector('#notice').hidden", timeout=6000)
        await wait_success(page, 30)
        check("refresh.retry_recovers", await text(page, "#freshnessText") == "刚刚更新"
              and "榜单已更新" in await text(page, "#liveRegion")
              and await page.locator("#notice .notice-btn").count() == 0,
              f"live={await text(page, '#liveRegion')!r}")

        mock.mode = "429"
        await page.click("#refreshBtn")
        await page.wait_for_selector("#notice:not([hidden])", timeout=6000)
        notice_429 = await text(page, "#notice .notice-text")
        check("refresh.429_preserves_with_wait", "请 7 秒后重试" in notice_429
              and "刷新失败，显示的是上次数据" in notice_429
              and await page.locator("#rankBody tr.data-row").count() == 30,
              f"notice={notice_429!r}")
        check("mock.no_page_errors_refresh", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    # First-load error -> retry.
    mock2 = MockRelay()
    mock2.mode = "fail"
    context, page, page_errors, _console = await new_page(browser, mock=mock2)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await page.wait_for_selector("#statePanel:not([hidden]) .retry-btn", timeout=6000)
        check("first_error.panel",
              await text(page, "#statePanel .state-text") == "读取榜单失败，请稍后重试"
              and await page.locator("#rankBody tr.data-row").count() == 0
              and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-error')")
              and await text(page, "#freshnessText") == ""
              and await text(page, "#totalText") == ""
              and await text(page, "#capNote") == "",
              f"state={await text(page, '#statePanel .state-text')!r}")
        mock2.mode = "ok"
        await page.click("#statePanel .retry-btn")
        await wait_success(page, 30)
        check("first_error.retry_recovers", await page.evaluate("document.querySelector('#statePanel').hidden")
              and await page.locator("#rankBody tr.data-row").count() == 30
              and (query_of(page.url).get("cat") or [""])[0] == "power"
              and "榜单已更新" in await text(page, "#liveRegion"),
              f"url={page.url} live={await text(page, '#liveRegion')!r}")
        check("mock.no_page_errors_first_error", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    # First-load 429 (with Retry-After exposed by the fixture).
    mock3 = MockRelay()
    mock3.mode = "429"
    context, page, page_errors, _console = await new_page(browser, mock=mock3)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await page.wait_for_selector("#statePanel:not([hidden]) .retry-btn", timeout=6000)
        check("first_429.retry_after_copy",
              "请求过于频繁，请 7 秒后重试" in await text(page, "#statePanel .state-text")
              and await text(page, "#statePanel .retry-btn") == "重试",
              f"state={await text(page, '#statePanel .state-text')!r}")
        mock3.mode = "ok"
        await page.click("#statePanel .retry-btn")
        await wait_success(page, 30)
        check("first_429.retry_recovers", await page.locator("#rankBody tr.data-row").count() == 30)
    finally:
        await context.close()

    # Empty result.
    mock4 = MockRelay()
    mock4.mode = "empty"
    context, page, page_errors, _console = await new_page(browser, mock=mock4)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await page.wait_for_selector("#statePanel:not([hidden]) .state-text", timeout=6000)
        check("empty.state_and_counts",
              await text(page, "#statePanel .state-text") == "暂无榜单数据"
              and await page.locator("#rankBody tr.data-row").count() == 0
              and await text(page, "#totalText") == "共 0 名玩家"
              and await text(page, "#capNote") == ""
              and await text(page, "#shownNote") == "显示 0 人"
              and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-fresh')"),
              f"state={await text(page, '#statePanel .state-text')!r} total={await text(page, '#totalText')!r}")
        check("mock.no_page_errors_empty", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    # Invalid URL params fall back; valid deep link is honored.
    mock5 = MockRelay()
    context, page, page_errors, _console = await new_page(browser, mock=mock5)
    try:
        await page.goto(with_query(page_url, "cat=bad&job=dragon"), wait_until="domcontentloaded")
        await wait_success(page, 30)
        q = query_of(page.url)
        check("url.invalid_params_fallback",
              (q.get("cat") or [""])[0] == "power" and (q.get("job") or [""])[0] == "all"
              and mock5.calls[0] == ("power", "all")
              and await page.get_attribute("#tab-power", "aria-selected") == "true",
              f"url={page.url} calls={mock5.calls[:2]}")
        await page.goto(with_query(page_url, "cat=onlineD&job=mage"), wait_until="domcontentloaded")
        await wait_success(page, 30)
        q = query_of(page.url)
        check("url.valid_deep_link",
              (q.get("cat") or [""])[0] == "onlineD" and (q.get("job") or [""])[0] == "mage"
              and mock5.calls[-1] == ("onlineD", "mage")
              and await page.get_attribute("#tab-onlineD", "aria-selected") == "true"
              and await page.input_value("#jobSelect") == "mage",
              f"url={page.url} calls={mock5.calls[-2:]}")
        check("mock.no_page_errors_url", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    # Timeout: delay the fixture beyond the 8s client timeout.
    mock6 = MockRelay()
    mock6.mode = "timeout"
    context, page, page_errors, _console = await new_page(browser, mock=mock6)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await page.wait_for_selector("#statePanel:not([hidden]) .retry-btn", timeout=12000)
        check("timeout.first_load_copy",
              await text(page, "#statePanel .state-text") == "请求超时，请重试"
              and await page.locator("#rankBody tr.data-row").count() == 0
              and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-error')"),
              f"state={await text(page, '#statePanel .state-text')!r}")
        await asyncio.sleep(1.8)
        check("mock.no_page_errors_timeout", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_theme_auto(browser, page_url: str) -> None:
    # Auto follows prefers-color-scheme, manual override persists.
    mock_light = MockRelay()
    light_ctx, light_page, _e1, _c1 = await new_page(browser, mock=mock_light, color_scheme="light")
    mock_dark = MockRelay()
    dark_ctx, dark_page, _e2, _c2 = await new_page(browser, mock=mock_dark, color_scheme="dark")
    try:
        await light_page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(light_page, 30)
        await dark_page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(dark_page, 30)
        light_bg = await light_page.evaluate("getComputedStyle(document.body).backgroundColor")
        dark_bg = await dark_page.evaluate("getComputedStyle(document.body).backgroundColor")
        check("theme.auto_follows_system",
              await light_page.evaluate("document.documentElement.dataset.theme") == "auto"
              and await dark_page.evaluate("document.documentElement.dataset.theme") == "auto"
              and light_bg != dark_bg,
              f"light={light_bg} dark={dark_bg}")
        await dark_page.select_option("#themeSelect", "light")
        await dark_page.wait_for_timeout(30)
        check("theme.manual_override", await dark_page.evaluate("getComputedStyle(document.body).backgroundColor") == light_bg)
        await dark_page.select_option("#themeSelect", "dark")
        await dark_page.wait_for_timeout(30)
        check("theme.manual_dark", await dark_page.evaluate("document.documentElement.dataset.theme") == "dark"
              and await dark_page.evaluate("getComputedStyle(document.body).backgroundColor") == dark_bg)
    finally:
        await light_ctx.close()
        await dark_ctx.close()


def duration_seconds(raw: str) -> float:
    values: list[float] = []
    for token in str(raw).split(","):
        token = token.strip()
        if not token:
            continue
        if token.endswith("ms"):
            values.append(float(token[:-2]) / 1000.0)
        elif token.endswith("s"):
            values.append(float(token[:-1]))
    return max(values) if values else 0.0


async def test_categories_and_jobs(browser, page_url: str) -> None:
    mock = MockRelay()
    mock.mode = "formatted"
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)

        for cat in CATS:
            if cat != "power":
                async with page.expect_response(
                    lambda r, c=cat: "/api/rank" in r.url and f"cat={c}" in r.url, timeout=5000
                ) as info:
                    await page.click(f"#tab-{cat}")
                resp = await info.value
                await wait_success(page, 30)
                if resp.status != 200:
                    check(f"category.values.{cat}", False, f"status={resp.status}")
                    continue
            main = await text(page, "#rankBody tr.data-row .v-main", True)
            extra_loc = page.locator("#rankBody tr.data-row .extra-value")
            extra = (await extra_loc.first.inner_text()).strip() if await extra_loc.count() else ""
            exp_main, exp_extra = FORMATTED_VALUES[cat]
            check(
                f"category.values.{cat}",
                main == exp_main
                and extra == exp_extra
                and await page.get_attribute(f"#tab-{cat}", "aria-selected") == "true"
                and (query_of(page.url).get("cat") or [""])[0] == cat
                and await page.get_attribute("#rankPanel", "aria-labelledby") == f"tab-{cat}",
                f"main={main!r} extra={extra!r} expected=({exp_main!r},{exp_extra!r}) url={page.url}",
            )

        check(
            "category.all_ten_requested",
            {c for c, _j in mock.calls} == set(CATS)
            and sum(1 for c, _j in mock.calls if c in CATS) == 10,
            f"calls={mock.calls}",
        )
        check("category.all_ten_clean", not page_errors, f"{page_errors}")

        current_cat = "online"
        await page.select_option("#jobSelect", "all")
        check(
            "job.all_initial",
            await page.input_value("#jobSelect") == "all"
            and (query_of(page.url).get("job") or [""])[0] == "all",
            f"url={page.url}",
        )
        for job in JOBS:
            async with page.expect_response(
                lambda r, j=job: "/api/rank" in r.url
                and f"cat={current_cat}" in r.url
                and f"job={j}" in r.url,
                timeout=5000,
            ) as info:
                await page.select_option("#jobSelect", job)
            resp = await info.value
            await wait_success(page, 30)
            check(
                f"job.filter.{job}",
                resp.status == 200
                and await page.input_value("#jobSelect") == job
                and (query_of(page.url).get("job") or [""])[0] == job
                and mock.calls[-1] == (current_cat, job)
                and await page.locator("#rankBody tr.data-row").count() == 30
                and await page.get_attribute("#tab-online", "aria-selected") == "true",
                f"calls={mock.calls[-2:]} url={page.url}",
            )
        check("job.all_eleven_clean", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_race_and_no_polling(browser, page_url: str, wait_30s: bool = True) -> None:
    mock = MockRelay()
    mock.delays = {"kafra": 0.8}
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)

        await page.click("#tab-kafra")
        await page.wait_for_selector("#rankBody tr.skeleton-row", timeout=2000)
        async with page.expect_response(
            lambda r: "/api/rank" in r.url and "cat=level" in r.url, timeout=5000
        ):
            await page.click("#tab-level")
        await wait_success(page, 30)
        await page.wait_for_timeout(1300)

        check(
            "race.latest_filter_wins",
            await page.get_attribute("#tab-level", "aria-selected") == "true"
            and await page.get_attribute("#tab-kafra", "aria-selected") == "false"
            and await page.get_attribute("#tab-power", "aria-selected") == "false"
            and (query_of(page.url).get("cat") or [""])[0] == "level"
            and await page.locator("#rankBody tr.data-row").count() == 30
            and await page.evaluate("document.querySelector('#notice').hidden")
            and mock.calls[:3] == [("power", "all"), ("kafra", "all"), ("level", "all")],
            f"url={page.url} calls={mock.calls[:4]}",
        )
        check("race.no_page_errors", not page_errors, f"{page_errors}")

        if wait_30s:
            before = len(mock.calls)
            await page.wait_for_timeout(30000)
            check(
                "polling.no_auto_refresh_30s",
                len(mock.calls) == before and before == 3
                and await page.get_attribute("#tab-level", "aria-selected") == "true",
                f"before={before} after={len(mock.calls)} calls={mock.calls}",
            )
    finally:
        await context.close()


async def test_xss_and_empty_filter(browser, page_url: str) -> None:
    mock = MockRelay()
    mock.mode = "xss"
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        first_name = await text(page, "#rankBody tr.data-row .player-name", True)
        title_attr = await page.get_attribute("#rankBody tr.data-row .player-name", "title")
        injected_nodes = await page.evaluate("document.querySelectorAll('#rankBody img, #rankBody script').length")
        xss_flag = await page.evaluate("typeof window.__xss")
        check(
            "xss.name_rendered_as_text",
            first_name == XSS_NAME
            and title_attr == XSS_NAME
            and injected_nodes == 0
            and xss_flag == "undefined"
            and await page.locator("#rankBody tr.data-row").count() == 30,
            f"first={first_name!r} nodes={injected_nodes} flag={xss_flag}",
        )
        check("xss.no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    mock_empty = MockRelay()
    mock_empty.mode = "empty"
    context, page, page_errors, _console = await new_page(browser, mock=mock_empty)
    try:
        await page.goto(with_query(page_url, "cat=power&job=mage"), wait_until="domcontentloaded")
        await page.wait_for_selector("#statePanel:not([hidden]) .state-text", timeout=6000)
        q = query_of(page.url)
        check(
            "empty.job_filter_retained",
            await text(page, "#statePanel .state-text") == "暂无榜单数据"
            and await page.input_value("#jobSelect") == "mage"
            and (q.get("job") or [""])[0] == "mage"
            and mock_empty.calls[0] == ("power", "mage")
            and not await page.locator("#refreshBtn").is_disabled()
            and await page.evaluate("document.querySelector('#statusDot').classList.contains('is-fresh')"),
            f"url={page.url} calls={mock_empty.calls} job={await page.input_value('#jobSelect')}",
        )
        check("empty.job_filter_no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_motion_and_touch(browser, page_url: str) -> None:
    mock = MockRelay()
    context, page, page_errors, _console = await new_page(browser, mock=mock, viewport=(390, 844))
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)

        targets = await page.evaluate(
            """() => ['mobileFiltersBtn', 'mobileMoreBtn', 'refreshBtn', 'jobSelect', 'tab-power']
              .map(id => { const el = document.getElementById(id); if (!el) return {id, h: 0};
                const r = el.getBoundingClientRect(); return {id, h: Math.round(r.height * 10) / 10}; })"""
        )
        check(
            "a11y.touch_targets_44px_390",
            len(targets) == 5 and all(t["h"] >= 44 for t in targets),
            f"targets={targets}",
        )

        nav = await page.evaluate(
            """() => [...document.querySelectorAll('.header-nav .header-link')].map(a => {
                const r = a.getBoundingClientRect();
                const cs = getComputedStyle(a);
                return {href: a.getAttribute('href'), text: (a.textContent || '').trim(),
                        display: cs.display, l: r.left, r: r.right, h: r.height, vw: innerWidth};
            })"""
        )
        check(
            "mobile.header.nav_links_visible",
            len(nav) == 2
            and [n["href"] for n in nav] == ["./", "./wiki.html"]
            and all(n["display"] != "none" and n["l"] >= -1 and n["r"] <= n["vw"] + 1 and n["h"] >= 44 for n in nav),
            str(nav),
        )
        await page.click("#mobileMoreBtn")
        await page.wait_for_selector("#mobileMorePanel:not([hidden])", timeout=5000)
        theme_options = await page.evaluate(
            "() => [...document.querySelectorAll('#mobileThemeSelect option')].map(o => o.value)"
        )
        check(
            "mobile.more.theme_options",
            theme_options == ["auto", "light", "dark"],
            str(theme_options),
        )
        await page.select_option("#mobileThemeSelect", "dark")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'", timeout=5000)
        check(
            "mobile.more.theme_switch_sync",
            await page.input_value("#themeSelect") == "dark"
            and await page.input_value("#mobileThemeSelect") == "dark",
        )
        await page.select_option("#mobileThemeSelect", "auto")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'auto'", timeout=5000)
        await page.keyboard.press("Escape")
        await page.wait_for_function("() => document.getElementById('mobileMorePanel').hidden", timeout=5000)

        await page.emulate_media(reduced_motion="reduce")
        await page.wait_for_timeout(30)
        check(
            "a11y.reduced_motion_media",
            await page.evaluate("matchMedia('(prefers-reduced-motion: reduce)').matches"),
        )
        mock.delay = 0.5
        await page.click("#tab-job")
        await page.wait_for_selector("#rankBody tr.skeleton-row", timeout=2000)
        durations = await page.evaluate(
            """() => ['.sk', '.refresh-icon', '.cat-tab', '.refresh-btn'].map(sel => {
                 const el = document.querySelector(sel); if (!el) return {sel, anim: '', trans: ''};
                 const cs = getComputedStyle(el);
                 return {sel, anim: cs.animationDuration, trans: cs.transitionDuration};
               })"""
        )
        check(
            "a11y.reduced_motion_durations",
            all(duration_seconds(d["anim"]) <= 0.001 and duration_seconds(d["trans"]) <= 0.001 for d in durations),
            f"durations={durations}",
        )
        await wait_success(page, 30)
        check("a11y.motion_touch_no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


async def test_real_429_cors(browser, page_url: str, node_bin: str) -> None:
    """Browser-level check that a real 429 exposes Retry-After via CORS."""
    port = free_port()
    env = os.environ.copy()
    env.update({"PORT": str(port), "RATE_LIMIT_MAX": "2"})
    proc = subprocess.Popen(
        [node_bin, str(ROOT / "scripts" / "dev_relay.mjs")],
        cwd=str(ROOT),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    context = await browser.new_context(viewport={"width": 800, "height": 600})
    page = await context.new_page()
    try:
        ready = False
        for _ in range(50):
            try:
                with socket.create_connection(("127.0.0.1", port), timeout=0.15):
                    ready = True
                    break
            except OSError:
                await asyncio.sleep(0.1)
        if not ready:
            check("real429.relay_started", False, f"could not start relay on {port}")
            return
        await page.goto(page_url, wait_until="domcontentloaded")
        out = await page.evaluate(
            """async (base) => {
              const out = [];
              for (let i = 0; i < 3; i += 1) {
                try {
                  const r = await fetch(base + '/api/rank?cat=power&job=all&limit=100', {
                    method: 'GET', mode: 'cors', credentials: 'omit', cache: 'no-store'
                  });
                  let body = null;
                  try { body = await r.json(); } catch (_) {}
                  out.push({
                    status: r.status, type: r.type,
                    retryAfter: r.headers.get('Retry-After'),
                    error: body && body.error
                  });
                } catch (e) {
                  out.push({status: 0, error: String(e)});
                }
              }
              return out;
            }""",
            f"http://127.0.0.1:{port}",
        )
        check("real429.browser_statuses", [x["status"] for x in out] == [200, 200, 429], f"out={out}")
        third = out[-1] if out else {}
        check("real429.retry_after_cors_exposed",
              str(third.get("retryAfter") or "").isdigit()
              and int(third.get("retryAfter") or 0) >= 1
              and third.get("type") == "cors"
              and third.get("error") == "rate_limited",
              f"third={third}")
    finally:
        await context.close()
        proc.terminate()
        try:
            proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait(timeout=3)


DRAWER_AUDIT_SELECTORS = {
    "#drawerTitle", "#drawerSubtitle", ".row-label", ".section-label",
    ".row-value", ".missing-tag", ".drawer-state-body",
}


async def wait_drawer_ready(page, timeout: int = 12000) -> None:
    await page.wait_for_function(
        "() => { const l = document.querySelector('#drawerLayer'); const d = document.querySelector('#playerDrawer');"
        " const b = document.querySelector('#drawerRefresh');"
        " return l && !l.hidden && d && b && !b.disabled && !document.querySelector('#drawerBody .drawer-spinner'); }",
        timeout=timeout,
    )


async def wait_drawer_closed(page, timeout: int = 5000) -> None:
    await page.wait_for_function(
        "() => document.querySelector('#drawerLayer').hidden && !document.querySelector('#main').hasAttribute('inert')",
        timeout=timeout,
    )


async def drawer_all_text(page, open_details: bool = True) -> str:
    """Return rendered text of all six pages (the active tab is display:block)."""
    return await page.evaluate(
        """(openDetails) => {
          const body = document.querySelector('#drawerBody');
          if (!body) return '';
          const pages = Array.from(body.querySelectorAll('.drawer-page'));
          const saved = pages.map((page) => page.style.display);
          if (openDetails) for (const details of body.querySelectorAll('details')) details.open = true;
          for (const page of pages) page.style.display = 'block';
          const out = body.innerText;
          pages.forEach((page, index) => {
            if (saved[index]) page.style.display = saved[index];
            else page.style.removeProperty('display');
          });
          return out;
        }""",
        open_details,
    )


async def drawer_layout(page) -> dict:
    await page.wait_for_function(
        "() => { const d = document.querySelector('#playerDrawer');"
        " return !d || d.getAnimations().every(a => a.playState !== 'running'); }",
        timeout=2000,
    )
    return await page.evaluate(
        """() => {
          const layer = document.querySelector('#drawerLayer');
          const drawer = document.querySelector('#playerDrawer');
          const body = document.querySelector('#drawerBody');
          const r = drawer.getBoundingClientRect();
          const br = body.getBoundingClientRect();
          const bad = [...body.querySelectorAll('*')].filter(el => {
            const s = getComputedStyle(el);
            if (s.display === 'none' || s.visibility === 'hidden') return false;
            const x = el.getBoundingClientRect();
            return x.width > 0 && (x.right > br.right + 1 || x.left < br.left - 1);
          }).slice(0, 6).map(el => (el.className && String(el.className)) || el.tagName);
          return {
            hidden: layer.hidden,
            vw: window.innerWidth, vh: window.innerHeight,
            doc: document.documentElement.scrollWidth,
            rect: {left: r.left, right: r.right, top: r.top, bottom: r.bottom, width: r.width, height: r.height},
            drawer_client: drawer.clientWidth, drawer_scroll: drawer.scrollWidth,
            body_client: body.clientWidth, body_scroll: body.scrollWidth,
            bad,
          };
        }"""
    )


async def test_live_drawer(browser, page_url: str) -> None:
    context, page, page_errors, _console = await new_page(browser)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        name = await page.locator("#rankBody button.player-open .player-name").first.inner_text()
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page, timeout=20000)
        q = query_of(page.url)
        body = await text(page, "#drawerBody")
        sections = await page.locator("#drawerBody .drawer-page").count()
        terminal = sections == 6 or "官方未返回玩家详情" in body or await page.locator("#drawerBody .drawer-retry").count() == 1
        check("live.drawer_terminal_state",
              terminal and (q.get("player") or [""])[0] == name
              and await page.evaluate("document.querySelector('#main').hasAttribute('inert')"),
              f"state={body[:120]!r} q={q} sections={sections}")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        check("live.drawer_close_restores", (query_of(page.url).get("player") or [""])[0] == ""
              and await page.evaluate("Boolean(document.activeElement && document.activeElement.closest('#rankBody'))"))
        check("live.no_page_errors_after_drawer", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_player_drawer_core(browser, page_url: str) -> None:
    mock = MockRelay()
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        check("drawer.triggers_present",
              await page.locator("#rankBody button.player-open").count() == 30
              and await page.locator("#rankBody button.player-open").first.get_attribute("aria-haspopup") == "dialog")

        first = page.locator("#rankBody button.player-open").first
        await first.focus()
        await page.keyboard.press("Enter")
        await wait_drawer_ready(page)
        q = query_of(page.url)
        check("drawer.keyboard_opens_with_url",
              (q.get("cat") or [""])[0] == "power" and (q.get("job") or [""])[0] == "all"
              and (q.get("player") or [""])[0] == "测试玩家1"
              and mock.inspect_calls == ["测试玩家1"]
              and await page.evaluate("document.activeElement && document.activeElement.id") == "drawerClose",
              f"url={page.url} calls={mock.inspect_calls}")
        check("drawer.dialog_semantics",
              await page.get_attribute("#playerDrawer", "role") == "dialog"
              and await page.get_attribute("#playerDrawer", "aria-modal") == "true"
              and await page.get_attribute("#playerDrawer", "aria-labelledby") == "drawerTitle"
              and await page.evaluate("document.querySelector('#main').hasAttribute('inert')")
              and not await page.evaluate("document.querySelector('#drawerLayer').hidden"))
        titles = await page.locator("#drawerTabs [role='tab']").all_inner_texts()
        check("drawer.six_sections",
              titles == ["总览", "装备", "素质", "天赋与技能", "宠物与战绩", "外观"]
              and await page.locator("#drawerBody .drawer-page").count() == 6
              and await text(page, "#drawerTitle") == "测试玩家1",
              f"titles={titles}")
        await page.click("#drawer-tab-gear")
        check("drawer.tab_navigation",
              await page.locator("#drawerBody .drawer-page.is-active").get_attribute("data-page") == "gear"
              and await page.locator("#drawerBody .drawer-page:visible").count() == 1
              and await page.get_attribute("#drawer-tab-gear", "aria-selected") == "true"
              and await page.get_attribute("#drawer-tab-overview", "aria-selected") == "false",
              f"active={await page.locator('#drawerBody .drawer-page.is-active').get_attribute('data-page')!r}")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=15000)
        if await page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']").count():
            await page.click("#drawerBody .gear-slot[data-gear-slot='weapon']")
        body = await drawer_all_text(page)
        check("drawer.known_fields_render",
              "Gearscore" in body and "12,345" in body and "99" in body
              and "暴击 +12" in body and "#4001" in body and "未映射的装备字段" in body
              and "官方附加字段" in body and "extraP" in body and "extraRoot" in body
              and await page.locator("#drawerBody .drawer-gear-grid").count() == 1
              and await page.locator("#drawerBody .row-label, #drawerBody .affix-label, #drawerBody .base-label").count() >= 12,
              f"body={body[:300]!r}")

        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        q = query_of(page.url)
        active = await page.evaluate(
            "() => { const a = document.activeElement; return {cls: a && a.className, player: a && a.dataset ? a.dataset.player : null}; }"
        )
        check("drawer.escape_restores_focus_url",
              (q.get("player") or [""])[0] == "" and (q.get("cat") or [""])[0] == "power"
              and (q.get("job") or [""])[0] == "all"
              and active["cls"] == "player-open" and active["player"] == "测试玩家1",
              f"q={q} active={active}")

        await page.keyboard.press("Enter")
        await wait_drawer_ready(page)
        check("drawer.cache_reuses_within_15s", len(mock.inspect_calls) == 1, f"calls={mock.inspect_calls}")

        updated_before = await text(page, "#drawerUpdated")
        mock.inspect_mode = "502"
        await page.click("#drawerRefresh")
        await page.wait_for_selector("#drawerBody .drawer-notice", timeout=6000)
        await wait_drawer_ready(page)
        notice_text = await text(page, "#drawerBody .drawer-notice")
        check("drawer.refresh_failure_preserves_content",
              await page.locator("#drawerBody .drawer-page").count() == 6
              and "刷新失败，正在显示上次详情" in notice_text and "官方暂时无法提供详情" in notice_text
              and await text(page, "#drawerUpdated") == updated_before
              and len(mock.inspect_calls) == 2,
              f"notice={notice_text!r} calls={mock.inspect_calls}")
        mock.inspect_mode = "full"
        await page.click("#drawerBody .drawer-notice .drawer-retry")
        await page.wait_for_selector("#drawerBody .drawer-notice", state="detached", timeout=6000)
        await wait_drawer_ready(page)
        check("drawer.refresh_retry_recovers",
              await page.locator("#drawerBody .drawer-page").count() == 6 and len(mock.inspect_calls) == 3,
              f"calls={mock.inspect_calls}")

        trapped = True
        for _ in range(14):
            await page.keyboard.press("Tab")
            inside = await page.evaluate("document.querySelector('#playerDrawer').contains(document.activeElement)")
            if not inside:
                trapped = False
                break
        check("drawer.focus_trapped_inside_dialog", trapped)

        await page.locator("#drawerBackdrop").click(position={"x": 10, "y": 10})
        await wait_drawer_closed(page)
        check("drawer.backdrop_closes_and_restores",
              (query_of(page.url).get("player") or [""])[0] == ""
              and await page.evaluate("Boolean(document.activeElement && document.activeElement.classList.contains('player-open'))"),
              f"url={page.url}")

        await page.goto(with_query(page_url, "cat=onlineD&job=mage&player=测试玩家1"), wait_until="domcontentloaded")
        await wait_success(page, 30)
        await wait_drawer_ready(page)
        q = query_of(page.url)
        check("drawer.deeplink_opens_preserving_filters",
              (q.get("cat") or [""])[0] == "onlineD" and (q.get("job") or [""])[0] == "mage"
              and (q.get("player") or [""])[0] == "测试玩家1"
              and await page.locator("#drawerBody .drawer-page").count() == 6
              and await page.get_attribute("#tab-onlineD", "aria-selected") == "true"
              and await page.input_value("#jobSelect") == "mage",
              f"url={page.url}")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)

        await page.goto(
            with_query(page_url, "cat=onlineD&job=mage&player=测试玩家1&tab=gear&slot=armor"),
            wait_until="domcontentloaded",
        )
        await wait_success(page, 30)
        await wait_drawer_ready(page)
        await page.wait_for_timeout(200)
        check("drawer.deeplink_honors_tab_and_slot",
              await page.get_attribute("#drawer-tab-gear", "aria-selected") == "true"
              and await page.locator("#drawer-page-gear.is-active").count() == 1
              and await page.locator("#drawerBody .gear-slot[data-gear-slot='armor'].is-selected").count() == 1
              and await page.locator("#drawerBody .gear-slot.is-selected").count() == 1,
              f"url={page.url}")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)

        calls_before = len(mock.inspect_calls)
        await page.goto(with_query(page_url, "cat=power&job=all&player=不存在的玩家"), wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.wait_for_timeout(120)
        check("drawer.unknown_deeplink_not_opened",
              await page.evaluate("document.querySelector('#drawerLayer').hidden")
              and len(mock.inspect_calls) == calls_before,
              f"calls={mock.inspect_calls}")

        mock.inspect_delay = 0.9
        await page.locator("#rankBody button.player-open").nth(1).click()
        await page.wait_for_selector("#drawerBody .drawer-spinner", timeout=3000)
        loading_text = await text(page, "#drawerBody")
        check("drawer.loading_state",
              await page.locator("#drawerRefresh").is_disabled()
              and await page.get_attribute("#drawerBody", "aria-busy") == "true"
              and "正在读取玩家详情" in loading_text
              and await page.locator("#drawerClose").is_enabled(),
              f"loading={loading_text!r}")
        await wait_drawer_ready(page)
        check("drawer.second_player_loaded", await text(page, "#drawerTitle") == "测试玩家2"
              and (query_of(page.url).get("player") or [""])[0] == "测试玩家2")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        mock.inspect_delay = 0.0

        mock.inspect_delay = 1.5
        await page.locator("#rankBody button.player-open").nth(2).click()
        await page.wait_for_selector("#drawerBody .drawer-spinner", timeout=3000)
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        await asyncio.sleep(1.7)
        check("drawer.close_aborts_inflight",
              await page.evaluate("document.querySelector('#drawerLayer').hidden")
              and not page_errors,
              f"errors={page_errors}")
        check("drawer.no_page_errors_core", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_drawer_v2_views(browser, page_url: str) -> None:
    mock = MockRelay()
    snap = snapshot_fixture("测试玩家1")
    p = snap["players"]["测试玩家1"]["p"]
    for key in ("reb", "createdAt", "exp", "jobExp"):
        p.pop(key, None)
    p["talents"] = {
        "thief.1.dagger": 5, "thief.1.quick_hands": 3,
        "thief.2.hiding_cd": 2, "thief.2.improve_dodge": 1,
        "assassin.2.s1": 4, "assassin.2.p0": 2,
        "guillotine_cross.0.s1": 7, "guillotine_cross.0.p0": 3,
    }
    p["pet"] = "poporing"
    mock.snapshot_data = snap
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)

        tabs = await page.locator("#drawerTabs [role='tab']").all_inner_texts()
        overview = await text(page, "#drawer-page-overview")
        folds = await page.locator("#drawer-page-overview details").evaluate_all("els => els.map(e => e.open)")
        check("v2.overview_default",
              tabs == ["总览", "装备", "素质", "天赋与技能", "宠物与战绩", "外观"]
              and await page.locator("#drawerBody .drawer-page.is-active").get_attribute("data-page") == "overview"
              and await page.locator("#drawerBody .drawer-page:visible").count() == 1
              and await page.locator("#drawer-page-overview .metric").count() == 3
              and "54,321" in overview and "剑士" in overview
              and "官方未返回 4 项" in overview and folds == [False, False],
              f"tabs={tabs} overview={overview[:200]!r} folds={folds}")
        await page.locator("#drawer-page-overview .missing-fold summary").click()
        missing = await text(page, "#drawer-page-overview .missing-fold")
        check("v2.missing_fold",
              "转生" in missing and "创建时间" in missing and "经验" in missing
              and await page.locator("#drawer-page-overview .missing-fold .missing-tag").count() == 4,
              f"missing={missing[:200]!r}")

        await page.focus("#drawer-tab-overview")
        await page.keyboard.press("ArrowRight")
        await page.wait_for_timeout(50)
        check("v2.tabs_keyboard",
              await page.locator("#drawerBody .drawer-page.is-active").get_attribute("data-page") == "gear"
              and await page.evaluate("document.activeElement && document.activeElement.id") == "drawer-tab-gear",
              f"active={await page.locator('#drawerBody .drawer-page.is-active').get_attribute('data-page')!r}")
        await page.keyboard.press("Home")
        await page.wait_for_timeout(50)

        await page.click("#drawer-tab-talents")
        await page.wait_for_selector("#drawer-page-talents .talent-group", timeout=10000)
        groups = await page.locator("#drawer-page-talents .talent-group").count()
        group_open = await page.locator("#drawer-page-talents .talent-group").evaluate_all("els => els.map(e => e.open)")
        group_titles = await page.locator("#drawer-page-talents .talent-group .tg-title").all_inner_texts()
        first_group = await text(page, "#drawer-page-talents .talent-group", True)
        check("v2.talent_groups",
              groups == 4 and group_open == [True, False, False, False]
              and all(word in group_titles[0] for word in ("盗贼", "战斗"))
              and all(word in group_titles[1] for word in ("盗贼", "暗影"))
              and all(word in group_titles[2] for word in ("刺客", "暗影"))
              and all(word in group_titles[3] for word in ("十字斩首者", "回旋刃舞"))
              and "刀刃修练" in first_group and "等级 5" in first_group
              and "thief.1.dagger" not in first_group,
              f"groups={groups} open={group_open} titles={group_titles} first={first_group[:160]!r}")
        await page.locator("#drawer-page-talents .talent-group summary").nth(1).click()
        check("v2.talent_group_toggle",
              await page.locator("#drawer-page-talents .talent-group[open]").count() == 2)

        await page.click("#drawer-tab-stats")
        check("v2.stats_grid",
              await page.locator("#drawer-page-stats .stat-cell").count() == 11
              and "力量" in await text(page, "#drawer-page-stats .stat-cell", True)
              and "99" in await text(page, "#drawer-page-stats .stat-cell", True)
              and await page.locator("#drawer-page-stats details").evaluate_all("els => els.map(e => e.open)") == [False])

        await page.click("#drawer-tab-pet")
        pet_img = await page.locator("#drawer-page-pet .pet-card img").get_attribute("src")
        check("v2.pet_and_record",
              await text(page, "#drawer-page-pet .pet-name") == "波波利"
              and await text(page, "#drawer-page-pet .pet-en") == "Poporing"
              and bool(pet_img) and "assets/items/9003.png" in pet_img
              and await page.locator("#drawer-page-pet .rows-item").count() == 10,
              f"pet={await text(page, '#drawer-page-pet .pet-name')!r} img={pet_img}")

        await page.click("#drawer-tab-appearance")
        check("v2.appearance_clean",
              await page.locator("#drawer-page-appearance .rows-item").count() == 8
              and "外观头饰" in await text(page, "#drawer-page-appearance")
              and "extraCos" in await text(page, "#drawer-page-appearance")
              and "look" in await page.locator("#drawer-page-appearance").text_content()
              and "equip" not in await text(page, "#drawer-page-appearance"),
              f"appearance={(await text(page, '#drawer-page-appearance'))[:200]!r}")

        await page.click("#drawer-tab-gear")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=10000)
        check("v2.gear_slots_and_selection",
              await page.locator("#drawer-page-gear .gear-slot").count() == 10
              and await page.locator("#drawer-page-gear .gear-slot:not(.is-empty)").count() == 2
              and await page.locator("#drawer-page-gear .gear-slot.is-selected").count() == 1
              and await text(page, "#gearDetail .detail-name") == "#1502",
              f"name={await text(page, '#gearDetail .detail-name')!r}")
        await page.click("#drawer-page-gear .gear-slot[data-gear-slot='weapon']")
        check("v2.gear_slot_switch",
              await text(page, "#gearDetail .detail-name") == "#1501"
              and await page.locator("#gearDetail .detail-name").count() == 1
              and await page.locator("#drawer-page-gear .gear-slot.is-selected").count() == 1
              and "暴击 +12" in await text(page, "#gearDetail"),
              f"name={await text(page, '#gearDetail .detail-name')!r}")
        check("v2.no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()


async def test_player_drawer_snapshot(browser, page_url: str) -> None:
    mock = MockRelay()
    mock.snapshot_data = snapshot_fixture("测试玩家1")
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        body = await drawer_all_text(page)
        updated = await text(page, "#drawerUpdated")
        subtitle = await text(page, "#drawerSubtitle")
        refresh_aria = await page.get_attribute("#drawerRefresh", "aria-label") or ""
        refresh_title = await page.get_attribute("#drawerRefresh", "title") or ""
        check("drawer.snapshot_preferred_over_relay",
              mock.inspect_calls == [] and len(mock.snapshot_calls) == 1
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot"
              and await page.locator("#drawerBody .drawer-page").count() == 6
              and "Gearscore\n54,321" in body and "Gearscore\n12,345" not in body
              and "关卡进度" in body and "MVP 次数" in body,
              f"inspect={mock.inspect_calls} snap={mock.snapshot_calls} body={body[:220]!r}")
        check("drawer.snapshot_time_hint_and_subtitle",
              "2026-11-02 11:04:05" in updated
              and "来自 GUOFU 官方详情接口" in subtitle
              and "重新读取已发布快照，不会触发服务器抓取" in refresh_aria
              and "重新读取已发布快照，不会触发服务器抓取" in refresh_title
              and await text(page, "#drawerTitle") == "测试玩家1",
              f"updated={updated!r} subtitle={subtitle!r} aria={refresh_aria!r} title={refresh_title!r}")

        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        check("drawer.snapshot_reopen_uses_15s_cache",
              len(mock.snapshot_calls) == 1 and mock.inspect_calls == []
              and await text(page, "#drawerUpdated") == updated
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot",
              f"snap={mock.snapshot_calls} inspect={mock.inspect_calls}")

        refreshed = snapshot_fixture("测试玩家1", "2026-11-03T06:07:08.000Z")
        refreshed["players"]["测试玩家1"]["p"]["gs"] = 65432
        mock.snapshot_data = refreshed
        await page.click("#drawerRefresh")
        await page.wait_for_function(
            "() => { const el = document.querySelector('#drawerUpdated'); return el && el.textContent.includes('2026-11-03 14:07:08'); }",
            timeout=6000,
        )
        await wait_drawer_ready(page)
        body = await drawer_all_text(page)
        check("drawer.snapshot_refresh_reads_latest_and_relay",
              len(mock.snapshot_calls) == 2 and mock.snapshot_calls[1] != mock.snapshot_calls[0]
              and mock.inspect_calls == ["测试玩家1"]
              and "2026-11-03 14:07:08" in await text(page, "#drawerUpdated")
              and "Gearscore\n65,432" in body and "Gearscore\n54,321" not in body
              and "Gearscore\n12,345" not in body
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot",
              f"snap={mock.snapshot_calls} inspect={mock.inspect_calls} body={body[:180]!r}")

        mock.inspect_mode = "502"
        updated_before = await text(page, "#drawerUpdated")
        await page.click("#drawerRefresh")
        await page.wait_for_selector("#drawerBody .drawer-notice", timeout=6000)
        await wait_drawer_ready(page)
        notice = await text(page, "#drawerBody .drawer-notice")
        body = await drawer_all_text(page)
        check("drawer.snapshot_refresh_failure_preserves_snapshot",
              await page.locator("#drawerBody .drawer-page").count() == 6
              and "刷新失败，仍显示已缓存/已发布的资料" in notice
              and "65,432" in body
              and await text(page, "#drawerUpdated") == updated_before
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot",
              f"notice={notice!r} updated={updated_before!r} body={body[:160]!r}")

        mock.inspect_mode = "full"
        await page.click("#drawerBody .drawer-notice .drawer-retry")
        await page.wait_for_selector("#drawerBody .drawer-notice", state="detached", timeout=6000)
        await wait_drawer_ready(page)
        check("drawer.snapshot_retry_recovers",
              await page.locator("#drawerBody .drawer-page").count() == 6
              and await page.locator("#drawerBody .drawer-notice").count() == 0
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot"
              and mock.inspect_calls == ["测试玩家1", "测试玩家1", "测试玩家1"],
              f"inspect={mock.inspect_calls}")

        mock.snapshot_mode = "fail"
        updated_before = await text(page, "#drawerUpdated")
        await page.click("#drawerRefresh")
        await page.wait_for_selector("#drawerBody .drawer-notice", timeout=6000)
        await wait_drawer_ready(page)
        notice = await text(page, "#drawerBody .drawer-notice")
        check("drawer.snapshot_fetch_failure_preserves_snapshot",
              await page.locator("#drawerBody .drawer-page").count() == 6
              and "刷新失败，仍显示已缓存/已发布的资料" in notice
              and await text(page, "#drawerUpdated") == updated_before
              and await page.get_attribute("#playerDrawer", "data-source") == "snapshot",
              f"notice={notice!r}")
        mock.snapshot_mode = "ok"

        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        await page.locator("#rankBody button.player-open").nth(1).click()
        await wait_drawer_ready(page)
        body = await drawer_all_text(page)
        check("drawer.snapshot_miss_falls_back_to_relay",
              await page.get_attribute("#playerDrawer", "data-source") == "relay"
              and await text(page, "#drawerTitle") == "测试玩家2"
              and await page.locator("#drawerBody .drawer-page").count() == 6
              and "12,345" in body and mock.inspect_calls[-1] == "测试玩家2"
              and "刷新失败，仍显示已缓存/已发布的资料" not in body,
              f"inspect={mock.inspect_calls} body={body[:180]!r}")
        check("drawer.snapshot_no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    mock_bad = MockRelay()
    mock_bad.snapshot_data = {}
    mock_bad.snapshot_mode = "invalid"
    context, page, page_errors, _console = await new_page(browser, mock=mock_bad)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        check("drawer.snapshot_invalid_falls_back_to_relay",
              await page.get_attribute("#playerDrawer", "data-source") == "relay"
              and await page.locator("#drawerBody .drawer-page").count() == 6
              and mock_bad.inspect_calls == ["测试玩家1"]
              and len(mock_bad.snapshot_calls) == 1
              and not page_errors,
              f"inspect={mock_bad.inspect_calls} snap={mock_bad.snapshot_calls} errors={page_errors}")
    finally:
        await context.close()


async def test_gear_viewer(browser, page_url: str) -> None:
    lookup = json.loads((ROOT / "data" / "wiki" / "gear-lookup.json").read_text(encoding="utf-8"))
    lookup_skills = lookup.get("skills") or {}
    skill_id = "abracadabra" if "abracadabra" in lookup_skills else sorted(lookup_skills)[0]
    skill_name = lookup_skills[skill_id].get("nameS") or lookup_skills[skill_id]["name"]
    mock = MockRelay()
    snap = snapshot_fixture("测试玩家1")
    snap["players"]["测试玩家1"]["p"]["gear"] = [
        {
            "slot": "head_top", "itemId": 5022, "cards": [5004372], "refine": 4,
            "quality": 4, "star": 10, "ilvl": 99, "tier": 10,
            "affixes": [
                {"stat": "cd", "value": 0.10},
                {"stat": "area", "value": 0.10},
                {"stat": "skill", "skill": skill_id, "value": 0.17},
                {"stat": "str", "value": 10},
            ],
        },
        {
            "slot": "weapon", "itemId": 13002, "cards": [4372], "refine": 10,
            "quality": 4, "star": 10, "ilvl": 99, "tier": 12, "affixes": [],
        },
        {
            "slot": "armor", "itemId": 999999, "cards": [4001], "refine": 0,
            "quality": 0, "star": 0, "ilvl": 1, "tier": 1, "affixes": [],
        },
    ]
    snap["players"] = {"测试玩家1": snap["players"]["测试玩家1"]}
    mock.snapshot_data = snap
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        await page.click("#drawer-tab-gear")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=15000)
        detail = await text(page, "#gearDetail")
        wiki_href = await page.locator("#gearDetail .wiki-link").get_attribute("href")
        card_href = await page.locator("#gearDetail .card-link").first.get_attribute("href")
        base_values = await page.locator("#gearDetail .base-grid .base-value").all_inner_texts()
        card_thumb = await page.locator("#gearDetail .card-thumb img").first.get_attribute("src")
        check(
            "gear.viewer_snapshot_and_wiki_mapping",
            mock.inspect_calls == []
            and await page.locator("#drawerBody .gear-slot").count() == 10
            and await page.locator("#drawerBody .gear-slot:not(.is-empty)").count() == 3
            and await page.locator("#drawerBody .gear-slot.is-selected").count() == 1
            and await text(page, "#gearDetail .detail-name") == "太阳神头盔"
            and "Hat of the Sun God" in detail
            and wiki_href == "wiki.html#wiki/equipment/5022"
            and card_href == "wiki.html#wiki/cards/5004372"
            and "白素贞卡片" in detail and "#5004372 · 头饰" in detail
            and "+175% 肉类回复量" in detail and "水漫金山" in detail and "最大 HP +21%" in detail
            and "+50% 肉类回复量" not in detail
            and base_values == ["0", "0", "37.8"]
            and "官方计算基础属性" in detail and "按实例的精炼、品质、星级、阶级换算" in detail
            and "第 10 阶" in detail and "当前阶级" in detail and "★ +10 STR" in detail
            and "急速 +10" in detail and "范围 +10%（技能效果、光环）" in detail
            and f"{skill_name} 伤害 +17%" in detail and "+10 STR" in detail
            and "官方未提供" in detail
            and await page.locator("#gearDetail details.desc-original").count() == 0
            and "官方未提供繁中" not in detail
            and bool(card_thumb) and "assets/cards/4372-sm.webp" in card_thumb,
            f"inspect={mock.inspect_calls} wiki={wiki_href} card={card_href} base={base_values} thumb={card_thumb} detail={detail[:420]!r}",
        )
        monogram = await text(page, "#drawerMonogram")
        section_meta = await text(page, "#drawer-page-gear .section-head .section-count")
        await page.wait_for_timeout(250)
        stat_count = await page.locator("#gearDetail .base-grid .base-cell").count()
        stat_display = await page.locator("#gearDetail .base-grid").evaluate("el => getComputedStyle(el).display")
        slot_heights = await page.locator("#drawerBody .gear-slot").evaluate_all(
            "els => els.map(e => e.getBoundingClientRect().height)"
        )
        drawer_overflow = await page.locator("#drawerBody").evaluate("el => el.scrollWidth <= el.clientWidth + 1")
        wiki_text = await text(page, "#gearDetail .wiki-link")
        wiki_arrow = await page.locator("#gearDetail .wiki-link span[aria-hidden='true']").count()
        affix_rows = await page.locator("#drawerBody .affix-row").count()
        check(
            "gear.viewer_visual_hierarchy",
            monogram == "测" and section_meta == "3 件"
            and stat_count == 3 and stat_display == "grid"
            and min(slot_heights) >= 48 and drawer_overflow
            and "在图鉴查看" in wiki_text and wiki_arrow == 1 and affix_rows == 4,
            f"monogram={monogram!r} meta={section_meta!r} stats={stat_count}/{stat_display} "
            f"heights={slot_heights} overflow={drawer_overflow} link={wiki_text!r}/{wiki_arrow} affixes={affix_rows}",
        )
        await page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']").click()
        detail = await text(page, "#gearDetail")
        weapon_base = await page.locator("#gearDetail .base-grid .base-value").all_inner_texts()
        weapon_card_href = await page.locator("#gearDetail .card-link").first.get_attribute("href")
        check(
            "gear.official_wtype_jobs_tiers",
            await text(page, "#gearDetail .detail-name") == "卡卡普剑"
            and "短剑" in detail and "职业限制" in detail
            and "弓箭手" in detail and "剑士" in detail and "魔法师" in detail
            and "第 12 阶" in detail
            and "★ 中毒、燃烧与出血伤害 +36%" in detail and "★ 命中时晕眩机率 +12%" in detail
            and "第2章" in detail and "官方计算基础属性" in detail
            and "卡卡普剑：第2章装备（尼芙菲姆郊外）。" in detail
            and "专属属性 ★：持续伤害、眩晕" in detail
            and "非官方中文译注 · 官方原文为英文" in detail
            and "Ginnungagap: Chapter 2 equipment" not in detail
            and await page.locator("#gearDetail details.desc-original").evaluate("(el) => el.open") is False
            and await text(page, "#gearDetail details.desc-original summary") == "英文原文（官方）"
            and await text(page, "#gearDetail details.raw-fold summary") == "原始字段（含非官方译注）"
            and weapon_base == ["237", "0", "0"]
            and weapon_card_href == "wiki.html#wiki/cards/4372"
            and "白素贞卡片" in detail and "#4372 · 头饰" in detail
            and "+50% 肉类回复量" in detail and "+175% 肉类回复量" not in detail,
            f"base={weapon_base} card={weapon_card_href} detail={detail[:420]!r}",
        )
        await page.locator("#gearDetail details.desc-original summary").click()
        orig_text = await text(page, "#gearDetail details.desc-original pre")
        await page.locator("#gearDetail details.raw-fold summary").click()
        raw_gear = json.loads(await text(page, "#gearDetail details.raw-fold pre"))
        check(
            "gear.desc_translation_english_and_raw",
            "Ginnungagap: Chapter 2 equipment (Niflheim Fields)." in orig_text
            and "Signature ★: dot, stun" in orig_text
            and "Type: Dagger" in orig_text
            and raw_gear.get("descZhS", "").startswith("卡卡普剑：第2章装备")
            and raw_gear.get("descZh", "").startswith("卡卡普劍：第2章裝備")
            and raw_gear.get("desc", "").startswith("Ginnungagap: Chapter 2 equipment"),
            f"orig={orig_text[:120]!r} keys={sorted(raw_gear.keys())}",
        )
        await page.click("#drawerClose")
        await page.wait_for_selector("#drawerLayer", state="hidden", timeout=5000)
        await page.click("#langHant")
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        await page.click("#drawer-tab-gear")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=15000)
        await page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']").click()
        await page.wait_for_function(
            "() => document.querySelector('#gearDetail .detail-name')?.textContent === '卡卡普劍'",
            timeout=6000,
        )
        detail_trad = await text(page, "#gearDetail")
        check(
            "gear.official_zh_hant",
            "卡卡普劍" in detail_trad and "短劍" in detail_trad and "職業限制" in detail_trad
            and "官方計算基礎屬性" in detail_trad and "官方效果" in detail_trad
            and "第 12 階" in detail_trad and "目前階級" in detail_trad
            and "★ 中毒、燃燒與出血傷害 +36%" in detail_trad
            and "白色素貞卡片" not in detail_trad and "白素貞卡片" in detail_trad
            and "#4372 · 頭飾" in detail_trad and "+50% 肉類回復量" in detail_trad
            and "卡卡普劍：第2章裝備（尼芙菲姆郊外）。" in detail_trad
            and "專屬屬性 ★：持續傷害、眩暈" in detail_trad
            and "非官方中文譯註 · 官方原文為英文" in detail_trad
            and "Ginnungagap: Chapter 2 equipment" not in detail_trad
            and await text(page, "#gearDetail details.raw-fold summary") == "原始欄位（含非官方譯註）"
            and not page_errors,
            f"detail={detail_trad[:360]!r} errors={page_errors}",
        )
        await page.click("#drawerClose")
        await page.wait_for_selector("#drawerLayer", state="hidden", timeout=5000)
        await page.click("#langHans")
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        await page.click("#drawer-tab-gear")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=15000)
        await page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']").click()
        await page.wait_for_function(
            "() => document.querySelector('#gearDetail .detail-name')?.textContent === '卡卡普剑'",
            timeout=6000,
        )
        detail_simp = await text(page, "#gearDetail")
        check(
            "gear.official_switch_back_hans",
            "短剑" in detail_simp and "第 12 阶" in detail_simp and "当前阶级" in detail_simp
            and "★ 中毒、燃烧与出血伤害 +36%" in detail_simp
            and "+50% 肉类回复量" in detail_simp and "#4372 · 头饰" in detail_simp
            and "卡卡普剑：第2章装备（尼芙菲姆郊外）。" in detail_simp
            and "非官方中文译注 · 官方原文为英文" in detail_simp
            and await text(page, "#gearDetail details.raw-fold summary") == "原始字段（含非官方译注）",
            f"detail={detail_simp[:320]!r}",
        )

        await page.locator("#drawerBody .gear-slot[data-gear-slot='armor']").click()
        detail = await text(page, "#gearDetail")
        check(
            "gear.unknown_item_fallback",
            await text(page, "#gearDetail .detail-name") == "#999999"
            and "官方未收录" in detail and "4001" in detail
            and await page.locator("#drawerBody details").count() >= 1
            and not page_errors,
            f"detail={detail[:240]!r} errors={page_errors}",
        )
        check("gear.no_page_errors", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    mock2 = MockRelay()
    snap2 = snapshot_fixture("测试玩家1")
    snap2["players"]["测试玩家1"]["p"]["gear"] = [snap["players"]["测试玩家1"]["p"]["gear"][0]]
    snap2["players"] = {"测试玩家1": snap2["players"]["测试玩家1"]}
    mock2.snapshot_data = snap2
    context, page, page_errors, _console = await new_page(browser, mock=mock2)
    try:
        await page.route("**/data/wiki/gear-lookup.json*", lambda route: route.abort())
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        await page.click("#drawer-tab-gear")
        await page.wait_for_selector("#drawer-page-gear .gear-state .retry-btn", timeout=10000)
        failed_text = await text(page, "#drawer-page-gear .gear-state")
        raw_text = await page.locator("#drawerBody").text_content() or ""
        check(
            "gear.lookup_failure_fallback",
            await page.locator("#drawerBody .detail-card").count() == 0
            and await page.locator("#drawerBody details").count() >= 1
            and "5022" in raw_text and await page.locator("#drawer-page-gear .gear-state .retry-btn").is_enabled(),
            f"state={failed_text!r}",
        )
        await page.unroute("**/data/wiki/gear-lookup.json*")
        await page.click("#drawer-page-gear .gear-state .retry-btn")
        await page.wait_for_selector("#drawerBody .detail-card", timeout=15000)
        check(
            "gear.lookup_retry_recovers",
            await text(page, "#gearDetail .detail-name") == "太阳神头盔"
            and not page_errors,
            f"errors={page_errors}",
        )
    finally:
        await context.close()


async def test_player_drawer_states(browser, page_url: str) -> None:
    mock = MockRelay()
    context, page, page_errors, _console = await new_page(browser, mock=mock)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        cases = [
            ("404", "找不到该玩家", ""),
            ("429", "请求过于频繁", "7 秒"),
            ("502", "官方暂时无法提供详情", ""),
            ("network", "读取详情失败", "请检查网络"),
            ("invalid_shape", "详情数据格式异常", ""),
            ("invalid_json", "详情数据格式异常", ""),
        ]
        for i, (mode, expected, extra) in enumerate(cases):
            mock.inspect_mode = mode
            await page.locator("#rankBody button.player-open").nth(i).click()
            await wait_drawer_ready(page)
            body = await text(page, "#drawerBody")
            check(f"drawer.error.{mode}",
                  expected in body and (not extra or extra in body)
                  and await page.locator("#drawerBody .drawer-retry").count() == 1
                  and await page.locator("#drawerBody .drawer-page").count() == 0,
                  f"body={body[:180]!r}")
            if mode == "404":
                mock.inspect_mode = "full"
                await page.click("#drawerBody .drawer-retry")
                await wait_drawer_ready(page)
                check("drawer.error.retry_recovers",
                      await page.locator("#drawerBody .drawer-page").count() == 6
                      and await page.locator("#drawerBody .drawer-retry").count() == 0)
            await page.keyboard.press("Escape")
            await wait_drawer_closed(page)

        mock.inspect_mode = "timeout"
        await page.locator("#rankBody button.player-open").nth(7).click()
        await page.wait_for_selector("#drawerBody .drawer-state .drawer-retry", timeout=13000)
        timeout_body = await text(page, "#drawerBody")
        check("drawer.error.timeout", "读取详情超时" in timeout_body, f"body={timeout_body[:160]!r}")
        mock.inspect_mode = "full"
        await page.click("#drawerBody .drawer-retry")
        await wait_drawer_ready(page)
        check("drawer.timeout_retry_recovers",
              await page.locator("#drawerBody .drawer-page").count() == 6 and not page_errors)
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)

        mock.inspect_mode = "empty"
        await page.locator("#rankBody button.player-open").nth(8).click()
        await wait_drawer_ready(page)
        empty_details = page.locator("#drawerBody details").first
        if await empty_details.count():
            await empty_details.locator("summary").click()
        empty_body = await text(page, "#drawerBody")
        check("drawer.empty_ok_only",
              "官方未返回玩家详情" in empty_body and "官方响应" in empty_body and "ok" in empty_body
              and await page.locator("#drawerBody .drawer-page").count() == 0
              and await page.locator("#drawerBody .drawer-retry").count() == 0
              and "更新于" in await text(page, "#drawerUpdated"),
              f"body={empty_body[:180]!r}")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)

        mock.inspect_mode = "partial"
        await page.locator("#rankBody button.player-open").nth(9).click()
        await wait_drawer_ready(page)
        partial_body = await drawer_all_text(page)
        check("drawer.partial_fields_show_official_missing",
              await page.locator("#drawerBody .drawer-page").count() == 6
              and "官方未返回" in partial_body and "官方返回为空" in partial_body and "99" in partial_body,
              f"body={partial_body[:200]!r}")
        await page.keyboard.press("Escape")
        await wait_drawer_closed(page)
        check("drawer.no_page_errors_states", not page_errors, f"{page_errors}")
    finally:
        await context.close()

    mock_xss = MockRelay()
    mock_xss.inspect_mode = "xss"
    context, page, page_errors, _console = await new_page(browser, mock=mock_xss)
    try:
        await page.goto(page_url, wait_until="domcontentloaded")
        await wait_success(page, 30)
        await page.locator("#rankBody button.player-open").first.click()
        await wait_drawer_ready(page)
        xss_body = await drawer_all_text(page)
        check("drawer.xss_text_content_only",
              "<img src=x" in xss_body and await page.locator("#drawerBody img[src='x']").count() == 0
              and not await page.evaluate("Boolean(window.__xss)") and not page_errors,
              f"img={await page.locator('#drawerBody img').count()} xss={await page.evaluate('Boolean(window.__xss)')} errors={page_errors}")
    finally:
        await context.close()


async def test_player_drawer_responsive_theme_i18n(browser, page_url: str) -> None:
    viewports = [(1440, 900), (1024, 800), (768, 900), (390, 844), (320, 700)]
    for vw, vh in viewports:
        for scheme in ("light", "dark"):
            mock = MockRelay()
            mock.mode = "long"
            context, page, page_errors, _console = await new_page(
                browser, mock=mock, viewport=(vw, vh), color_scheme=scheme
            )
            try:
                await page.goto(page_url, wait_until="domcontentloaded")
                await wait_success(page, 30)
                hant = vw == 390 and scheme == "dark"
                if hant:
                    await page.click("#mobileMoreBtn")
                    await page.locator("#mobileMorePanel .lang-btn[data-lang='zh-Hant']").click()
                    await page.keyboard.press("Escape")
                    await page.wait_for_timeout(50)
                await page.locator("#rankBody button.player-open").first.click()
                await wait_drawer_ready(page)
                await page.wait_for_selector("#drawerBody .detail-card", state="attached", timeout=15000)
                await page.wait_for_timeout(350)
                layout = await drawer_layout(page)
                mobile = vw <= 720
                r = layout["rect"]
                geometry_ok = (
                    not layout["hidden"]
                    and layout["doc"] <= vw + 1
                    and layout["drawer_scroll"] <= layout["drawer_client"] + 1
                    and layout["body_scroll"] <= layout["body_client"] + 1
                    and not layout["bad"]
                    and r["top"] <= 1 and r["bottom"] >= vh - 1
                )
                if mobile:
                    geometry_ok = geometry_ok and r["left"] <= 1 and abs(r["width"] - vw) <= 2
                else:
                    geometry_ok = geometry_ok and r["right"] <= vw + 1 and r["width"] <= 561 and r["right"] >= vw - 1
                body = await text(page, "#drawerBody")
                raw_body = await page.locator("#drawerBody").text_content() or ""
                sections = await page.locator("#drawerTabs [role='tab']").all_inner_texts()
                has_gear_viewer = await page.locator("#drawerBody .drawer-gear-grid").count() == 1
                has_gear_detail = await page.locator("#drawerBody .detail-card").count() == 1
                expected_titles = ["總覽", "裝備", "素質", "天賦與技能", "寵物與戰績", "外觀"] if hant else [
                    "总览", "装备", "素质", "天赋与技能", "宠物与战绩", "外观"]
                check(
                    f"drawer.layout.{vw}.{scheme}" + (".zh-Hant" if hant else ""),
                    geometry_ok and sections == expected_titles and has_gear_viewer and has_gear_detail
                    and "EndOfLongGearName" in raw_body and not page_errors,
                    f"layout={layout} sections={sections} viewer={has_gear_viewer}/{has_gear_detail} errors={page_errors}",
                )
                if hant:
                    hant_body = await drawer_all_text(page)
                    check("drawer.i18n_zh_hant",
                          sections[0] == "總覽"
                          and await text(page, "#drawerSubtitle") == "唯讀 · 來自 GUOFU 官方詳情介面"
                          and "官方未返回" in hant_body
                          and await page.get_attribute("#drawer-tab-overview", "aria-selected") == "true",
                          f"tabs={sections!r} sub={await text(page, '#drawerSubtitle')!r}")
                audit = await contrast_audit(page)
                bad = [x for x in audit if x["sel"] in DRAWER_AUDIT_SELECTORS and x.get("found") and x["ratio"] < 4.5]
                check(f"drawer.contrast.{vw}.{scheme}", not bad, f"bad={bad}")
                # 320-wide drawer must keep the close control and long title on-screen.
                close_box = await page.locator("#drawerClose").bounding_box()
                title_box = await page.locator("#drawerTitle").bounding_box()
                check(f"drawer.head.{vw}.{scheme}",
                      close_box is not None and title_box is not None
                      and close_box["x"] >= 0 and close_box["x"] + close_box["width"] <= vw + 1
                      and title_box["x"] >= 0 and title_box["x"] + title_box["width"] <= vw + 1,
                      f"close={close_box} title={title_box}")
                await page.keyboard.press("Escape")
                await wait_drawer_closed(page)
            finally:
                await context.close()


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--page-url", default="http://127.0.0.1:8000/")
    parser.add_argument("--node", default=os.environ.get("NODE_BIN") or shutil.which("node") or "node")
    parser.add_argument("--skip-live", action="store_true", help="skip the real-upstream test")
    parser.add_argument("--skip-real-429", action="store_true")
    parser.add_argument("--skip-polling-30s", action="store_true", help="skip the 30-second no-polling wait")
    args = parser.parse_args()
    page_url = args.page_url

    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            if not args.skip_live:
                await test_live(browser, args, page_url)
                await test_live_drawer(browser, page_url)
            await test_categories_and_jobs(browser, page_url)
            await test_race_and_no_polling(browser, page_url, wait_30s=not args.skip_polling_30s)
            await test_xss_and_empty_filter(browser, page_url)
            await test_motion_and_touch(browser, page_url)
            await test_mock_loading_and_failures(browser, page_url)
            await test_theme_auto(browser, page_url)
            await test_player_drawer_core(browser, page_url)
            await test_drawer_v2_views(browser, page_url)
            await test_gear_viewer(browser, page_url)
            await test_player_drawer_snapshot(browser, page_url)
            await test_player_drawer_states(browser, page_url)
            await test_player_drawer_responsive_theme_i18n(browser, page_url)
            if not args.skip_real_429:
                await test_real_429_cors(browser, page_url, args.node)
        finally:
            await browser.close()

    print(f"BROWSER_QA CHECKS={CHECKS} FAILS={FAILS}")
    if FAILS:
        print("FAILED: browser checks")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
