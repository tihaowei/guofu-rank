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


class MockRelay:
    def __init__(self) -> None:
        self.mode = "ok"
        self.delay = 0.0
        self.delays: dict[str, float] = {}
        self.calls: list[tuple[str, str]] = []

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
          const sels = ['#heroTitle', '#heroLede', '.meta-label', '.cat-desc', '.cat-tab[aria-selected="true"]', '.player-name', '.v-main', '#refreshBtn'];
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
            """() => ['langHans', 'langHant', 'themeSelect', 'refreshBtn', 'jobSelect', 'tab-power']
              .map(id => { const el = document.getElementById(id); if (!el) return {id, h: 0};
                const r = el.getBoundingClientRect(); return {id, h: Math.round(r.height * 10) / 10}; })"""
        )
        check(
            "a11y.touch_targets_44px_390",
            len(targets) == 6 and all(t["h"] >= 44 for t in targets),
            f"targets={targets}",
        )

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
            await test_categories_and_jobs(browser, page_url)
            await test_race_and_no_polling(browser, page_url, wait_30s=not args.skip_polling_30s)
            await test_xss_and_empty_filter(browser, page_url)
            await test_motion_and_touch(browser, page_url)
            await test_mock_loading_and_failures(browser, page_url)
            await test_theme_auto(browser, page_url)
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
