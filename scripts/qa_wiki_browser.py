#!/usr/bin/env python3
"""Browser QA for the static official wiki (wiki.html)."""
from __future__ import annotations

import argparse
import asyncio
import json
import sys
from pathlib import Path
from urllib.parse import quote, unquote

from playwright.async_api import async_playwright

CHECKS = 0
FAILS = 0
BASE = ""
ROOT = Path(__file__).resolve().parents[1]
SOURCE_VERSION = json.loads((ROOT / "data" / "wiki" / "meta.json").read_text(encoding="utf-8"))["source"]["version"]

CATEGORIES = [
    ("jobs", "职业", 40),
    ("skills", "技能", 297),
    ("talents", "天赋", 3013),
    ("equipment", "装备", 961),
    ("items", "道具", 1220),
    ("cards", "卡片", 5472),
    ("monsters", "怪物", 473),
    ("stages", "关卡", 110),
    ("maps", "地图", 45),
    ("pets", "宠物", 56),
]


def check(name: str, condition: bool, detail: str = "") -> None:
    global CHECKS, FAILS
    CHECKS += 1
    if condition:
        print(f"[ok] {name}")
    else:
        FAILS += 1
        print(f"[FAIL] {name}: {detail}")


def wire(context, page):
    errors = []
    console_errors = []
    bad_responses = []
    requests = []
    page.on("pageerror", lambda exc: errors.append(str(exc)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
    page.on("requestfailed", lambda req: console_errors.append(f"requestfailed {req.url} {req.failure}"))
    page.on("request", lambda req: requests.append(req.url))
    page.on("response", lambda res: bad_responses.append(f"{res.status} {res.url}") if res.status >= 400 else None)
    return errors, console_errors, bad_responses, requests


async def new_page(browser, *, viewport=(1440, 900), color_scheme=None, mobile=False):
    context = await browser.new_context(viewport={"width": viewport[0], "height": viewport[1]},
                                        color_scheme=color_scheme, has_touch=mobile,
                                        is_mobile=mobile, device_scale_factor=1)
    page = await context.new_page()
    page.set_default_timeout(240000)
    page.set_default_navigation_timeout(240000)
    signals = wire(context, page)
    return context, page, signals


async def goto(page, hash_part: str = "", *, wait_selector: str = ".wiki-cat-grid"):
    await page.goto(f"{BASE}/wiki.html{hash_part}", wait_until="domcontentloaded")
    await page.wait_for_selector(wait_selector, timeout=240000)
    await page.wait_for_function("() => !document.querySelector('#wikiView .wiki-skeleton')")


async def wait_detail(page):
    await page.wait_for_selector(".wiki-detail", timeout=240000)
    await page.wait_for_function("() => !document.querySelector('#wikiView .wiki-skeleton')")


async def wait_category(page, label: str):
    await page.wait_for_function(
        """(label) => {
            const h = document.querySelector('#wikiView h1');
            return h && h.textContent === label && document.querySelector('.wiki-results .wiki-grid')
                && !document.querySelector('.wiki-results .wiki-skeleton');
        }""",
        arg=label,
        timeout=240000,
    )


async def overflow_info(page) -> dict:
    return await page.evaluate(
        """() => {
            const de = document.documentElement;
            const bad = [];
            for (const el of document.querySelectorAll('header a, header button, header select, .wiki-toolbar input, .wiki-toolbar select, .wiki-hero h1, .wiki-detail h1')) {
                const r = el.getBoundingClientRect();
                if (r.width && (r.right > window.innerWidth + 1 || r.left < -1)) bad.push(el.id || el.className || el.tagName);
            }
            return {doc: de.scrollWidth, body: document.body.scrollWidth, win: window.innerWidth, bad};
        }"""
    )


async def test_home_and_nav(browser, signals_acc):
    context, page, signals = await new_page(browser)
    try:
        await goto(page)
        h1 = await page.locator("#wikiView h1").inner_text()
        check("home.title", h1 == "官方资料图鉴", h1)
        check("home.title_doc", "官方资料图鉴" in (await page.title()), await page.title())
        check("home.categories_count", await page.locator(".wiki-cat-card").count() == 10)
        check("home.category_jobs_count", "40 条" in await page.locator(".wiki-cat-card[href='#wiki/jobs']").inner_text(),
              await page.locator(".wiki-cat-card[href='#wiki/jobs']").inner_text())
        used = await page.locator(".used-card").count()
        check("home.used_strip", 1 <= used <= 18, str(used))
        check("home.used_card_link", (await page.locator(".used-card").first.get_attribute("href") or "").startswith("#wiki/"))
        check("home.source_version", SOURCE_VERSION in await page.locator(".section-hint").first.inner_text(),
              await page.locator(".section-hint").first.inner_text())
        check("home.source_note", "官方公开静态包" in await page.locator(".wiki-source-note").inner_text())
        check("nav.wiki_current", await page.locator("#wikiLink").get_attribute("aria-current") == "page")
        check("nav.board_href", (await page.locator("#boardLink").get_attribute("href") or "").startswith("index.html"))
        check("nav.board_text", await page.locator("#boardLink").inner_text() == "榜单")
        check("nav.wiki_text", await page.locator("#wikiLink").inner_text() == "图鉴")
        bv = await page.locator("#buildVersion").inner_text()
        check("chrome.build_version", "03c8" in bv or any(c.isdigit() for c in bv) and "—" not in bv, bv)

        # keyboard skip link
        await page.evaluate("() => document.body.focus()")
        await page.keyboard.press("Tab")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("a11y.skip_link_focus", focused == "skipLink", str(focused))
        await page.keyboard.press("Enter")
        focused2 = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("a11y.skip_link_target", focused2 == "wikiMain", str(focused2))

        # theme control labels and language buttons
        check("a11y.theme_label", bool(await page.locator("#themeSelect").get_attribute("aria-label")))
        check("a11y.lang_pressed", await page.locator("#langHans").get_attribute("aria-pressed") == "true")
        check("home.search_form", await page.locator("form.wiki-search input[name='q']").count() == 1
              and await page.locator("form.wiki-search button").inner_text() == "搜索")

        # search flow
        await page.locator("form.wiki-search input[name='q']").fill("初心者")
        await page.keyboard.press("Enter")
        await page.wait_for_function("() => location.hash.startsWith('#search?q=')")
        await page.wait_for_selector(".wiki-results .wiki-grid .wiki-card", timeout=240000)
        count = await page.locator(".wiki-results .wiki-card").count()
        check("search.results", count > 0, str(count))
        check("search.hash_encoded", "%E5%88%9D" in await page.evaluate("() => location.hash"), await page.evaluate("() => location.hash"))
        check("search.focused_heading", await page.evaluate("() => document.activeElement && document.activeElement.tagName === 'H1'"))
        first_href = await page.locator(".wiki-results .wiki-card").first.get_attribute("href")
        await page.locator(".wiki-results .wiki-card").first.click()
        await wait_detail(page)
        check("search.result_click_detail", (await page.locator(".detail-title").inner_text()) != "")
        check("search.result_href", (first_href or "").startswith("#wiki/"), str(first_href))

        # no results
        await page.evaluate("() => { location.hash = '#search?q=' + encodeURIComponent('zzzz-no-such-entry'); }")
        await page.wait_for_selector("#wikiView .wiki-state", timeout=240000)
        check("search.no_results", await page.locator(".wiki-card").count() == 0)
        check("search.no_results_message", "没有" in await page.locator("#wikiView .wiki-state").inner_text(),
              await page.locator("#wikiView .wiki-state").inner_text())

        # xss via search query
        payload = '<img src=x onerror="window.__wikiXss=1">'
        await page.evaluate("(q) => { location.hash = '#search?q=' + encodeURIComponent(q); }", payload)
        await page.wait_for_function("() => document.querySelector('#wikiView .lede')?.textContent.includes('<img src=x')", timeout=240000)
        await page.wait_for_timeout(150)
        check("xss.query_escaped", await page.evaluate("() => window.__wikiXss === undefined"))
        check("xss.query_literal", "<img src=x" in await page.locator("#wikiView .lede").inner_text())
        check("xss.no_injected_img", await page.locator("img[src='x']").count() == 0)

        # invalid routes are graceful
        await page.evaluate("() => { location.hash = '#wiki/nope'; }")
        await page.wait_for_selector("#wikiView .wiki-state", timeout=240000)
        check("route.invalid_category", await page.locator("#wikiView .wiki-state").is_visible())
        await page.evaluate("() => { location.hash = '#wiki/jobs/does-not-exist'; }")
        await page.wait_for_selector("#wikiView .wiki-state", timeout=240000)
        check("route.invalid_detail", await page.locator("#wikiView .wiki-state").is_visible())

        # no outside or relay calls
        outside = [u for u in signals[3] if not (u.startswith(BASE + "/") or u.startswith("data:") or u.startswith("blob:"))]
        check("network.local_only", not outside, str(outside[:5]))
        check("network.no_relay", not any("/api/inspect" in u for u in signals[3]))
        check("console.no_errors", not signals[1], str(signals[1][:5]))
        check("page.no_errors", not signals[0], str(signals[0][:5]))
        check("http.no_failed", not signals[2], str(signals[2][:5]))
        signals_acc.update(errors=signals[0], console=signals[1], bad=signals[2])
    finally:
        await context.close()


async def test_categories_and_details(browser, signals_acc):
    context, page, signals = await new_page(browser)
    try:
        await goto(page, "#wiki/jobs", wait_selector=".wiki-results .wiki-grid .wiki-card")
        check("jobs.heading", await page.locator("#wikiView h1").inner_text() == "职业")
        check("jobs.count_40", await page.locator(".wiki-results .wiki-card").count() == 40)
        check("jobs.result_count", "40 条" in await page.locator(".result-count").inner_text(),
              await page.locator(".result-count").inner_text())
        check("category.active_tab", await page.locator(".wiki-cat-tab[href='#wiki/jobs']").get_attribute("aria-current") == "page")
        check("a11y.filter_label", bool(await page.locator(".wiki-filter").get_attribute("aria-label")))

        # filter reduces cards and uses count
        await page.locator(".wiki-filter").fill("初心者")
        await page.wait_for_function("() => document.querySelectorAll('.wiki-results .wiki-card').length < 40")
        filtered = await page.locator(".wiki-results .wiki-card").count()
        check("jobs.filter_reduces", 1 <= filtered < 40, str(filtered))
        check("jobs.filter_count", f"{filtered} 条" in await page.locator(".result-count").inner_text(),
              await page.locator(".result-count").inner_text())
        await page.locator(".wiki-filter").fill("")

        # filter xss
        await page.locator(".wiki-filter").fill('<img src=x onerror="window.__wikiXss2=1">')
        await page.wait_for_timeout(150)
        check("xss.filter_escaped", await page.evaluate("() => window.__wikiXss2 === undefined"))
        check("xss.filter_no_img", await page.locator("img[src='x']").count() == 0)
        await page.locator(".wiki-filter").fill("")

        # every category via hash; counts and show-more
        labels = {cat: label for cat, label, _ in CATEGORIES}
        for cat, label, total in CATEGORIES:
            await page.evaluate("(h) => { location.hash = h; }", f"#wiki/{cat}")
            await wait_category(page, label)
            shown = await page.locator(".wiki-results .wiki-card").count()
            expected = min(120, total)
            check(f"category.{cat}.count", shown == expected and shown > 0, f"{shown}/{expected}")
            check(f"category.{cat}.title", await page.locator("#wikiView h1").inner_text() == label)
            if cat != "jobs":
                check(f"category.{cat}.focused", await page.evaluate("() => document.activeElement && document.activeElement.tagName === 'H1'"))
            if total > 120:
                more = page.locator(".wiki-results .wiki-more")
                check(f"category.{cat}.more_button", await more.count() == 1)
                await more.click()
                await page.wait_for_function("(n) => document.querySelectorAll('.wiki-results .wiki-card').length === n",
                                             arg=min(240, total))
                check(f"category.{cat}.more_loaded", await page.locator(".wiki-results .wiki-card").count() == min(240, total))
            if cat in ("cards", "maps"):
                ok_img = await page.wait_for_function(
                    "() => { const im = document.querySelector('.wiki-results .wiki-card img'); return im && im.complete && im.naturalWidth > 0; }",
                    timeout=240000,
                )
                check(f"category.{cat}.image_loaded", bool(ok_img))

        # click the first card in every category and validate detail
        for cat, label, _total in CATEGORIES:
            await page.evaluate("(h) => { location.hash = h; }", f"#wiki/{cat}")
            await wait_category(page, label)
            first = page.locator(".wiki-results .wiki-card").first
            expect_href = await first.get_attribute("href")
            await first.click()
            await wait_detail(page)
            title = await page.locator(".detail-title").inner_text()
            check(f"detail.{cat}.title", bool(title.strip()), title)
            check(f"detail.{cat}.category", await page.locator(".detail-cat").inner_text() == label,
                  await page.locator(".detail-cat").inner_text())
            current_hash = await page.evaluate("() => location.hash")
            record_id = unquote(current_hash.split("/", 2)[2])
            detail_id = await page.locator(".detail-id").inner_text()
            check(f"detail.{cat}.id", record_id in detail_id, f"{record_id!r} not in {detail_id!r}")
            check(f"detail.{cat}.back_link", (await page.locator(".wiki-back").get_attribute("href") or "") == f"#wiki/{cat}")
            check(f"detail.{cat}.raw_json", await page.locator(".raw-details").count() == 1)
            check(f"detail.{cat}.no_error", await page.locator("#wikiView .wiki-state").count() == 0)
            check(f"detail.{cat}.href_roundtrip", (await page.evaluate("() => location.hash")) == (expect_href or ""),
                  f"{await page.evaluate('() => location.hash')} vs {expect_href}")
            imgs = await page.locator(".detail-art img").count()
            if cat in ("cards", "maps", "jobs"):
                check(f"detail.{cat}.art_present", imgs == 1)
            if imgs:
                done = await page.wait_for_function(
                    "() => { const im = document.querySelector('.detail-art img'); return im && im.complete && im.naturalWidth > 0; }",
                    timeout=240000,
                )
                check(f"detail.{cat}.art_loaded", bool(done))
                check(f"detail.{cat}.art_alt", bool(await page.locator(".detail-art img").get_attribute("alt")))
            if cat == "jobs":
                check("detail.jobs.fields", await page.locator(".detail-main-col .field-row").count() >= 3)
                check("detail.jobs.branches", await page.locator(".relation-group").count() >= 2)
                check("detail.jobs.skill_links", await page.locator(".relation-group a.link-chip").count() >= 1)
            if cat == "pets":
                check("detail.pets.bonuses", await page.locator(".relation-group .code-inline").count() >= 1)
                check("detail.pets.from_link", await page.locator(".relation-group a.link-chip").count() >= 1)
            if cat == "cards":
                check("detail.cards.fields", await page.locator(".detail-main-col .field-row").count() >= 1)
            if cat == "stages":
                check("detail.stages.map_link", await page.locator("a.link-chip[href^='#wiki/maps/']").count() >= 1)

        # explicit deep link loads directly
        await page.evaluate("() => { location.hash = '#wiki/jobs/super_novice'; }")
        await wait_detail(page)
        check("detail.jobs.deep_title", await page.locator(".detail-title").inner_text() == "超级初心者", await page.locator(".detail-title").inner_text())
        check("detail.jobs.hans_desc", (await page.locator(".detail-desc").inner_text()).startswith("从不转职"))
        check("detail.jobs.deep_focused", await page.evaluate("() => document.activeElement && document.activeElement.classList.contains('detail-title')"))
        # raw JSON expands
        await page.locator(".raw-details summary").click()
        check("detail.raw_open", await page.locator(".raw-details").evaluate("(el) => el.open"))
        # browser back returns to previous detail and heading
        await page.go_back()
        await page.wait_for_function("() => location.hash === '#wiki/pets/' + location.hash.split('/')[2]", timeout=240000)

        # search with multiple tokens
        await page.evaluate("() => { location.hash = '#search?q=' + encodeURIComponent('poring card'); }")
        await page.wait_for_function("() => document.querySelectorAll('.wiki-results .wiki-card').length > 0", timeout=240000)
        check("search.multi_token", await page.locator(".wiki-results .wiki-card").count() > 0)
        check("route.hash_search_kept", (await page.evaluate("() => location.hash")).startswith("#search?q="))

        outside = [u for u in signals[3] if not (u.startswith(BASE + "/") or u.startswith("data:") or u.startswith("blob:"))]
        check("wiki.network.local_only", not outside, str(outside[:5]))
        check("wiki.network.no_relay", not any("/api/inspect" in u for u in signals[3]))
        check("wiki.console.no_errors", not signals[1], str(signals[1][:5]))
        check("wiki.page.no_errors", not signals[0], str(signals[0][:5]))
        reports = await page.evaluate("() => performance.getEntriesByType('resource').map(e => e.name)")
        check("wiki.no_external_resources", not [u for u in reports if not u.startswith(BASE + "/")], str(reports[:3]))
    finally:
        await context.close()


async def wait_title(page, title: str):
    await page.wait_for_function(
        "(title) => document.querySelector('.detail-title')?.textContent === title",
        arg=title,
        timeout=240000,
    )


async def test_equipment_and_card_effects(browser, signals_acc):
    context, page, signals = await new_page(browser)
    try:
        await goto(page)
        # equipment with official static effect, weapon type and job restriction
        await page.evaluate("() => { location.hash = '#wiki/equipment/1107'; }")
        await wait_title(page, "厚刃剑")
        main = await page.locator(".detail-main-col").inner_text()
        check(
            "effects.equipment.static",
            "武器类型" in main and "单手剑" in main
            and "可用职业" in main and "剑士" in main
            and "官方效果" in main and "+8% 伤害" in main
            and "实例基础属性按官方公式实时计算" in main
            and await page.locator(".raw-details").count() == 1
            and await page.locator(".detail-main-col .effect-list").count() == 1,
            main[:420],
        )

        # 12 tier effects, official weapon type and six jobs
        await page.evaluate("() => { location.hash = '#wiki/equipment/13002'; }")
        await wait_title(page, "卡卡普剑")
        main = await page.locator(".detail-main-col").inner_text()
        rows = page.locator(".tier-row")
        tier_count = await rows.count()
        last_tier = await rows.last.inner_text()
        tenth_tier = await rows.nth(9).inner_text()
        check(
            "effects.equipment.tiers_jobs",
            "武器类型" in main and "短剑" in main
            and all(name in main for name in ("弓箭手", "剑士", "魔法师", "商人", "盗贼", "忍者"))
            and tier_count == 12
            and "第 1 阶" in await rows.first.inner_text()
            and "★ 中毒、燃烧与出血伤害 +3%" in await rows.first.inner_text()
            and "第 10 阶" in tenth_tier and "★ 中毒、燃烧与出血伤害 +30%" in tenth_tier
            and "★ 命中时晕眩机率 +10%" in tenth_tier
            and "第 12 阶" in last_tier
            and "★ 中毒、燃烧与出血伤害 +36%" in last_tier and "★ 命中时晕眩机率 +12%" in last_tier
            and await page.locator(".raw-details").count() == 1,
            f"tiers={tier_count} tenth={tenth_tier!r} last={last_tier!r} main={main[:260]!r}",
        )
        detail_text = await page.locator(".wiki-detail").inner_text()
        desc_13002 = await page.locator(".detail-desc").inner_text()
        note_13002 = (await page.locator(".detail-desc-note").inner_text()).strip()
        orig_13002 = page.locator("details.desc-original")
        orig_summary_13002 = (await orig_13002.locator("summary").inner_text()).strip()
        raw_13002 = page.locator(".raw-details")
        raw_summary_13002 = (await raw_13002.locator("summary").inner_text()).strip()
        check(
            "effects.equipment.desc_translation",
            "卡卡普剑：第2章装备" in desc_13002
            and "专属属性 ★：持续伤害、眩晕" in desc_13002
            and "类型：短剑" in desc_13002
            and "Ginnungagap" not in desc_13002
            and "Signature" not in desc_13002
            and "Chapter 2" not in desc_13002
            and note_13002 == "非官方中文译注 · 官方原文为英文"
            and orig_summary_13002 == "英文原文（官方）"
            and await orig_13002.evaluate("(el) => el.open") is False
            and await orig_13002.locator("pre").is_visible() is False
            and raw_summary_13002 == "原始字段（含非官方译注）",
            f"desc={desc_13002[:200]!r} note={note_13002!r} orig={orig_summary_13002!r} raw={raw_summary_13002!r}",
        )
        await orig_13002.locator("summary").click()
        orig_text = await orig_13002.locator("pre").inner_text()
        check(
            "effects.equipment.english_original_fold",
            await orig_13002.evaluate("(el) => el.open")
            and "Ginnungagap: Chapter 2 equipment (Niflheim Fields)." in orig_text
            and "Signature ★: dot, stun" in orig_text
            and "Type: Dagger" in orig_text,
            orig_text[:200],
        )
        await raw_13002.locator("summary").click()
        raw_json = json.loads(await raw_13002.locator("pre").inner_text())
        check(
            "effects.equipment.raw_fields",
            "desc" in raw_json and "descZh" in raw_json and "descZhS" in raw_json
            and raw_json["descZhS"].startswith("卡卡普剑：第2章装备")
            and raw_json["desc"].startswith("Ginnungagap: Chapter 2 equipment"),
            str(sorted(raw_json.keys())),
        )

        # official NAVI/INFO directives are rendered as readable Chinese text
        await page.evaluate("() => { location.hash = '#wiki/equipment/2302'; }")
        await wait_title(page, "棉衬衫")
        desc_2302 = await page.locator(".detail-desc").inner_text()
        note_2302 = (await page.locator(".detail-desc-note").inner_text()).strip()
        check(
            "effects.equipment.navi_cleaned",
            "阿尔蒙德 J（伊斯鲁德 108,139）" in desc_2302
            and all(tag not in desc_2302 for tag in ("<NAVI>", "<INFO>", "</NAVI>", "</INFO>"))
            and "Almond J" not in desc_2302
            and note_2302 == "非官方中文译注 · 官方原文为英文",
            f"{desc_2302[:320]!r} / note={note_2302!r}",
        )

        # 5022 has no official description at all: keep the empty-state copy, no fold
        await page.evaluate("() => { location.hash = '#wiki/equipment/5022'; }")
        await wait_title(page, "太阳神头盔")
        check(
            "effects.equipment.empty_desc",
            "官方未提供说明" in await page.locator(".detail-desc").inner_text()
            and await page.locator("details.desc-original").count() == 0
            and await page.locator(".detail-desc-note").count() == 0,
            (await page.locator(".detail-desc").inner_text())[:120],
        )

        # strengthened variant keeps its own ID and its own official effect
        await page.evaluate("() => { location.hash = '#wiki/cards/5004372'; }")
        await wait_title(page, "白素贞卡片")
        main = await page.locator(".detail-main-col").inner_text()
        check(
            "effects.card.strengthened_variant",
            await page.locator(".detail-id").inner_text() == "ID: 5004372"
            and "镶嵌部位" in main and "头饰" in main
            and "官方效果" in main and "+175% 肉类回复量" in main and "+7 HP/秒" in main
            and "最大 HP +21%" in main and "护盾＋大水 3 倍伤害" in main and "寻宝率 +3%" in main
            and "+50% 肉类回复量" not in main
            and await page.locator(".detail-main-col .effect-list li").count() == 4
            and await page.locator(".raw-details").count() == 1,
            main[:460],
        )

        # base variant of the same card shows the base effect and artwork
        await page.evaluate("() => { location.hash = '#wiki/cards/4372'; }")
        await page.wait_for_function(
            "() => document.querySelector('.detail-main-col')?.innerText.includes('+50% 肉类回复量')",
            timeout=240000,
        )
        main = await page.locator(".detail-main-col").inner_text()
        img = page.locator(".detail-art img")
        img_ok = False
        if await img.count():
            await page.wait_for_function(
                "() => { const im = document.querySelector('.detail-art img'); return im && im.complete && im.naturalWidth > 0; }",
                timeout=240000,
            )
            img_ok = bool(await img.evaluate("(el) => el.naturalWidth > 0"))
        check(
            "effects.card.base_variant",
            await page.locator(".detail-id").inner_text() == "ID: 4372"
            and "+50% 肉类回复量" in main and "+2 HP/秒" in main and "最大 HP +6%" in main
            and "护盾＋大水 2 倍伤害" in main and "寻宝率 +3%" in main
            and "+175% 肉类回复量" not in main
            and "头饰" in main and img_ok,
            f"image={img_ok} main={main[:420]!r}",
        )

        # Traditional Chinese uses official zh-Hant effect and tier text
        await page.locator("#langHant").click()
        await page.wait_for_function(
            "() => document.querySelector('.detail-main-col')?.innerText.includes('+50% 肉類回復量')",
            timeout=240000,
        )
        main = await page.locator(".detail-main-col").inner_text()
        check(
            "effects.card.zh_hant",
            "白素貞卡片" in await page.locator(".detail-title").inner_text()
            and "鑲嵌部位" in main and "頭飾" in main and "官方效果" in main
            and "+50% 肉類回復量" in main and "最大 HP +6%" in main
            and "護盾＋大水 2 倍傷害" in main and "尋寶率 +3%" in main,
            main[:380],
        )
        await page.evaluate("() => { location.hash = '#wiki/equipment/13002'; }")
        await wait_title(page, "卡卡普劍")
        main = await page.locator(".detail-main-col").inner_text()
        last_tier = await page.locator(".tier-row").last.inner_text()
        check(
            "effects.equipment.zh_hant",
            "短劍" in main and "職業限制" not in main and "可用職業" in main
            and "官方效果" not in main and "階級效果" in main
            and "第 12 階" in last_tier
            and "★ 中毒、燃燒與出血傷害 +36%" in last_tier
            and "★ 命中時暈眩機率 +12%" in last_tier,
            f"{last_tier!r} {main[:320]!r}",
        )
        check(
            "effects.equipment.zh_hant_desc",
            "卡卡普劍：第2章裝備（尼芙菲姆郊外）。" in await page.locator(".detail-desc").inner_text()
            and "專屬屬性 ★：持續傷害、眩暈" in await page.locator(".detail-desc").inner_text()
            and (await page.locator(".detail-desc-note").inner_text()).strip() == "非官方中文譯註 · 官方原文為英文"
            and (await page.locator("details.desc-original summary").inner_text()).strip() == "英文原文（官方）"
            and (await page.locator(".raw-details summary").inner_text()).strip() == "原始欄位（含非官方譯註）",
            (await page.locator(".detail-desc").inner_text())[:200],
        )

        # switch back to Simplified Chinese: tier rows use effectsS
        await page.locator("#langHans").click()
        await wait_title(page, "卡卡普剑")
        last_tier = await page.locator(".tier-row").last.inner_text()
        check(
            "effects.equipment.zh_hans_restored",
            "短剑" in await page.locator(".detail-main-col").inner_text()
            and "第 12 阶" in last_tier
            and "★ 中毒、燃烧与出血伤害 +36%" in last_tier
            and "★ 命中时晕眩机率 +12%" in last_tier
            and "卡卡普剑：第2章装备（尼芙菲姆郊外）。" in await page.locator(".detail-desc").inner_text(),
            last_tier,
        )

        outside = [u for u in signals[3] if not (u.startswith(BASE + "/") or u.startswith("data:") or u.startswith("blob:"))]
        check("effects.network.local_only", not outside, str(outside[:5]))
        check("effects.page.no_errors", not signals[0], str(signals[0][:5]))
        check("effects.console.no_errors", not signals[1], str(signals[1][:5]))
        signals_acc.update(errors=signals[0], console=signals[1], bad=signals[2])
    finally:
        await context.close()


async def test_translation_fallback_and_search(browser, signals_acc):
    # Simulate a future record that has an English description but no translation yet.
    context, page, signals = await new_page(browser)
    try:
        async def strip_translation(route):
            response = await route.fetch()
            body = await response.json()
            for item in body.get("items", []):
                if str(item.get("id")) == "13002":
                    item.pop("descZh", None)
                    item.pop("descZhS", None)
            await route.fulfill(response=response, json=body)

        await page.route("**/data/wiki/equipment.json*", strip_translation)
        await goto(page, "#wiki/equipment/13002", wait_selector=".wiki-detail")
        await wait_title(page, "卡卡普剑")
        desc = await page.locator(".detail-desc").inner_text()
        notes = await page.locator(".detail-desc-note").all_inner_texts()
        check(
            "translation.missing_fallback",
            "Ginnungagap: Chapter 2 equipment (Niflheim Fields)." in desc
            and "Signature ★: dot, stun" in desc
            and "卡卡普剑：第2章装备" not in desc
            and await page.locator("details.desc-original").count() == 0
            and any("本站暂无中文译注" in n for n in notes)
            and any("官方仅提供英文说明" in n for n in notes),
            f"desc={desc[:160]!r} notes={notes!r}",
        )
        await page.locator(".raw-details summary").click()
        raw_json = json.loads((await page.locator(".raw-details pre").text_content() or "").strip())
        check(
            "translation.missing_raw_fields",
            "descZh" not in raw_json and "descZhS" not in raw_json
            and raw_json.get("desc", "").startswith("Ginnungagap: Chapter 2 equipment"),
            str(sorted(raw_json.keys())),
        )

        # Chinese keyword from the non-official translation must hit in search.
        await goto(page)
        await page.locator("form.wiki-search input[name='q']").fill("尼芙菲姆郊外")
        await page.keyboard.press("Enter")
        await page.wait_for_function("() => location.hash.startsWith('#search?q=')")
        await page.wait_for_selector(".wiki-results .wiki-card", timeout=240000)
        hrefs = await page.locator(".wiki-results .wiki-card").evaluate_all(
            "els => els.map(e => e.getAttribute('href') || '')")
        check(
            "search.chinese_translation_hit",
            any(h.endswith("#wiki/equipment/13002") or h == "#wiki/equipment/13002" for h in hrefs),
            str(hrefs[:12]),
        )
        errors, console_errors, bad_responses, _ = signals
        check(
            "translation.fallback.no_errors",
            not errors and not console_errors and not bad_responses,
            f"errors={errors} console={console_errors} bad={bad_responses}",
        )
    finally:
        await context.close()

    # Official Chinese descriptions stay official: no non-official note, no English fold.
    context, page, signals = await new_page(browser)
    try:
        await goto(page, "#wiki/jobs/super_novice", wait_selector=".wiki-detail")
        desc = await page.locator(".detail-desc").inner_text()
        check(
            "translation.official_chinese_untouched",
            desc.startswith("从不转职")
            and await page.locator(".detail-desc-note").count() == 0
            and await page.locator("details.desc-original").count() == 0,
            f"desc={desc[:80]!r}",
        )
        errors, console_errors, bad_responses, _ = signals
        check(
            "translation.official.no_errors",
            not errors and not console_errors and not bad_responses,
            f"errors={errors} console={console_errors} bad={bad_responses}",
        )
    finally:
        await context.close()


async def test_lang_theme_storage(browser):
    context, page, signals = await new_page(browser)
    try:
        await goto(page)
        # language switch
        await page.locator("#langHant").click()
        await page.wait_for_function("() => document.querySelector('#wikiView h1')?.textContent === '官方資料圖鑑'", timeout=240000)
        check("i18n.hant_title", await page.locator("#wikiView h1").inner_text() == "官方資料圖鑑")
        check("i18n.hant_lang_attr", await page.evaluate("() => document.documentElement.lang") == "zh-Hant")
        check("i18n.hant_nav", await page.locator("#wikiLink").inner_text() == "圖鑑" and await page.locator("#boardLink").inner_text() == "榜單")
        check("i18n.hant_category", await page.locator(".wiki-cat-card[href='#wiki/jobs'] .cat-name").inner_text() == "職業")
        check("i18n.hant_pressed", await page.locator("#langHant").get_attribute("aria-pressed") == "true")
        await page.evaluate("() => { location.hash = '#wiki/jobs/super_novice'; }")
        await page.wait_for_selector(".detail-title", timeout=240000)
        check("i18n.hant_detail_title", await page.locator(".detail-title").inner_text() == "超級初心者", await page.locator(".detail-title").inner_text())
        check("i18n.hant_detail_desc", (await page.locator(".detail-desc").inner_text()).startswith("從不轉職"))
        await page.evaluate("() => { location.hash = '#wiki'; }")
        await page.wait_for_function("() => document.querySelector('#wikiView h1')?.textContent === '官方資料圖鑑'", timeout=240000)
        check("i18n.storage_lang", await page.evaluate("() => localStorage.getItem('roguofu.lang')") == "zh-Hant")
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_selector(".wiki-cat-grid")
        check("i18n.hant_reload", await page.locator("#wikiView h1").inner_text() == "官方資料圖鑑")
        await page.locator("#langHans").click()
        await page.wait_for_function("() => document.querySelector('#wikiView h1')?.textContent === '官方资料图鉴'", timeout=240000)
        check("i18n.hans_restored", await page.locator("#wikiView h1").inner_text() == "官方资料图鉴")

        # theme switch and persistence
        before = await page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        await page.locator("#themeSelect").select_option("dark")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'")
        after = await page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        check("theme.dark_applied", await page.evaluate("() => document.documentElement.dataset.theme") == "dark")
        check("theme.dark_changes_bg", before != after, f"{before} -> {after}")
        check("theme.storage_theme", await page.evaluate("() => localStorage.getItem('roguofu.theme')") == "dark")
        await page.reload(wait_until="domcontentloaded")
        await page.wait_for_selector(".wiki-cat-grid")
        check("theme.dark_persists", await page.evaluate("() => document.documentElement.dataset.theme") == "dark")
        await page.locator("#themeSelect").select_option("light")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'light'")
        light_bg = await page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        check("theme.light_applied", light_bg != after)

        # deep link survives reload
        await page.evaluate("() => { location.hash = '#wiki/skills/bash'; }")
        await wait_detail(page)
        await page.reload(wait_until="domcontentloaded")
        await wait_detail(page)
        check("route.deep_reload", await page.locator(".detail-title").inner_text() != "")
        check("route.deep_reload_hash", (await page.evaluate("() => location.hash")) == "#wiki/skills/bash")
    finally:
        await context.close()


async def test_auto_theme(browser):
    context, page, signals = await new_page(browser, color_scheme="dark")
    try:
        await goto(page)
        # default theme auto
        check("theme.auto_default", await page.locator("#themeSelect").input_value() == "auto")
        bg = await page.evaluate("() => getComputedStyle(document.body).backgroundColor")
        check("theme.auto_scheme_applied", await page.evaluate("() => matchMedia('(prefers-color-scheme: dark)').matches"))
        # switch to light while OS dark, then back auto follows OS
        await page.locator("#themeSelect").select_option("light")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'light'")
        await page.locator("#themeSelect").select_option("auto")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'auto'")
        check("theme.auto_returns", await page.locator("#themeSelect").input_value() == "auto")
    finally:
        await context.close()


async def test_mobile(browser):
    context, page, signals = await new_page(browser, viewport=(390, 844), mobile=True)
    try:
        await goto(page)
        info = await overflow_info(page)
        check("mobile.home.no_overflow", info["doc"] <= info["win"] + 1 and not info["bad"], str(info))
        check("mobile.home.categories", await page.locator(".wiki-cat-card").count() == 10)
        boxes = await page.evaluate("""() => ['#brandLink','#mobileMoreBtn'].map(s => {
            const r = document.querySelector(s).getBoundingClientRect();
            return {s, l:r.left, r:r.right, w:r.width, h:r.height, vw: window.innerWidth};
        })""")
        check("mobile.header.in_viewport", all(b["l"] >= -1 and b["r"] <= b["vw"] + 1 and b["w"] > 0 for b in boxes), str(boxes))
        check("mobile.tap_targets", all(b["h"] >= 32 for b in boxes)
              and await page.locator("#mobileMoreBtn").evaluate("(el) => el.getBoundingClientRect().height") >= 44, str(boxes))
        nav_links = await page.evaluate("""() => [...document.querySelectorAll('.header-nav .header-link')].map(a => {
            const r = a.getBoundingClientRect();
            return {href: a.getAttribute('href'), display: getComputedStyle(a).display,
                    l: r.left, r: r.right, w: r.width, h: r.height, vw: innerWidth};
        })""")
        check(
            "mobile.nav.primary_links",
            len(nav_links) == 2
            and [n["href"] for n in nav_links] == ["index.html", "./wiki.html"]
            and all(n["display"] != "none" and n["l"] >= -1 and n["r"] <= n["vw"] + 1 and n["w"] > 0 and n["h"] >= 44 for n in nav_links),
            str(nav_links),
        )
        await page.locator("#mobileMoreBtn").click()
        await page.wait_for_function("() => !document.getElementById('mobileMorePanel').hidden")
        theme_options = await page.evaluate("() => [...document.querySelectorAll('#mobileThemeSelect option')].map(o => o.value)")
        check("mobile.more_panel", await page.locator("#mobileMorePanel .lang-btn").count() == 2
              and theme_options == ["auto", "light", "dark"], f"{theme_options} {boxes}")
        await page.locator("#mobileThemeSelect").select_option("dark")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'")
        await page.locator("#mobileThemeSelect").select_option("light")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'light'")
        check(
            "mobile.more.theme_switch_sync",
            await page.input_value("#themeSelect") == "light" and await page.input_value("#mobileThemeSelect") == "light",
        )
        await page.keyboard.press("Escape")
        await page.wait_for_function("() => document.getElementById('mobileMorePanel').hidden")

        await page.evaluate("() => { location.hash = '#wiki/jobs'; }")
        await wait_category(page, "职业")
        info = await overflow_info(page)
        check("mobile.category.no_overflow", info["doc"] <= info["win"] + 1 and not info["bad"], str(info))
        first = page.locator(".wiki-results .wiki-card").first
        await first.click()
        await wait_detail(page)
        info = await overflow_info(page)
        check("mobile.detail.no_overflow", info["doc"] <= info["win"] + 1 and not info["bad"], str(info))
        art_w = await page.locator(".detail-art").evaluate("(el) => el.getBoundingClientRect().width")
        check("mobile.detail.art_fits", art_w <= 390, str(art_w))
        check("mobile.detail.title", bool(await page.locator(".detail-title").inner_text()))

        # official tier effects must fit and remain readable on a narrow screen
        await page.evaluate("() => { location.hash = '#wiki/equipment/13002'; }")
        await wait_title(page, "卡卡普剑")
        info = await overflow_info(page)
        tier_box = await page.locator(".tier-table").bounding_box()
        last_tier = await page.locator(".tier-row").last.inner_text()
        check(
            "mobile.effects.equipment",
            info["doc"] <= info["win"] + 1 and not info["bad"]
            and await page.locator(".tier-row").count() == 12
            and bool(tier_box) and tier_box["x"] >= 0 and tier_box["x"] + tier_box["width"] <= 391
            and "第 12 阶" in last_tier and "+36%" in last_tier,
            f"{info} box={tier_box} last={last_tier!r}",
        )
        desc_box = await page.locator(".detail-desc").bounding_box()
        orig_el = page.locator("details.desc-original")
        check(
            "mobile.desc.translated_fit",
            "卡卡普剑：第2章装备" in await page.locator(".detail-desc").inner_text()
            and await orig_el.evaluate("(el) => el.open") is False
            and await orig_el.locator("summary").is_visible()
            and bool(desc_box) and desc_box["x"] >= 0 and desc_box["x"] + desc_box["width"] <= 391,
            f"box={desc_box}",
        )

        # dark theme + strengthened card effect block on mobile
        await page.locator("#mobileMoreBtn").click()
        await page.wait_for_function("() => !document.getElementById('mobileMorePanel').hidden")
        await page.locator("#mobileThemeSelect").select_option("dark")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'")
        await page.keyboard.press("Escape")
        await page.wait_for_function("() => document.getElementById('mobileMorePanel').hidden")
        await page.evaluate("() => { location.hash = '#wiki/cards/5004372'; }")
        await wait_title(page, "白素贞卡片")
        info = await overflow_info(page)
        main = await page.locator(".detail-main-col").inner_text()
        check(
            "mobile.effects.card_dark",
            info["doc"] <= info["win"] + 1 and not info["bad"]
            and await page.evaluate("() => document.documentElement.dataset.theme") == "dark"
            and await page.locator(".detail-main-col .effect-list li").count() == 4
            and "+175% 肉类回复量" in main and "【水漫金山】" in main and "头饰" in main,
            f"{info} main={main[:300]!r}",
        )
    finally:
        await context.close()


async def test_wiki_enhancements(browser, signals_acc):
    context, page, signals = await new_page(browser)
    try:
        await goto(page)
        meta = await page.locator("#wikiMetaBar").inner_text()
        check(
            "wiki.metabar.data",
            "官方数据版本" in meta and "数据时间" in meta and SOURCE_VERSION in meta
            and "本服快照（31 名玩家）" in meta and "数据时间: —" not in meta,
            repr(meta),
        )
        refresh_btn = page.locator("#wikiRefreshBtn")
        check(
            "wiki.metabar.refresh_button",
            await refresh_btn.count() == 1 and "刷新" in await refresh_btn.inner_text(),
            repr(await refresh_btn.inner_text() if await refresh_btn.count() else ""),
        )
        home_text = await page.locator("#wikiView").inner_text()
        used_cards = await page.locator(".used-strip .used-card").count()
        first_used = await page.locator(".used-strip .used-card").first.inner_text() if used_cards else ""
        check(
            "wiki.home.local_usage",
            "本服玩家正在使用" in home_text and "来自本服快照（31 名玩家）" in home_text
            and 0 < used_cards <= 18 and "人" in first_used,
            f"count={used_cards} first={first_used!r}",
        )

        await page.keyboard.press("/")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("wiki.shortcut.slash_focus", focused == "wikiSearchInput", str(focused))
        await page.keyboard.type("白素贞")
        await page.keyboard.press("Escape")
        value = await page.locator("#wikiSearchInput").input_value()
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("wiki.shortcut.esc_clear", value == "" and focused == "wikiSearchInput", f"{value!r} {focused!r}")
        await page.keyboard.press("Escape")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("wiki.shortcut.esc_blur", focused != "wikiSearchInput", str(focused))
        await page.keyboard.press("Control+k")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        shortcuts = await page.locator("#wikiSearchInput").get_attribute("aria-keyshortcuts") or ""
        check("wiki.shortcut.ctrl_k_focus", focused == "wikiSearchInput" and "Control+K" in shortcuts and "Meta+K" in shortcuts,
              f"{focused!r} {shortcuts!r}")

        await page.evaluate("() => { location.hash = '#wiki/equipment/5022'; }")
        await wait_detail(page)
        panel = await page.locator("#localUsage").inner_text()
        holder_href = await page.locator("#localUsage .holder-link").first.get_attribute("href")
        check(
            "wiki.detail.local_usage",
            "本服玩家正在使用" in panel and "来自本服快照（31 名玩家）" in panel
            and "去重 12 人 · 共 12 次" in panel and "0o弑o0" in panel
            and holder_href is not None and "index.html?player=" in holder_href,
            f"{panel!r} href={holder_href!r}",
        )

        await page.evaluate("() => { location.hash = '#wiki/jobs'; }")
        await wait_category(page, "职业")
        await page.locator(".wiki-filter").fill("初心者")
        await page.wait_for_function("() => new URLSearchParams(location.hash.split('?')[1] || '').get('q') === '初心者'")
        filtered_count = await page.locator(".wiki-results .wiki-card").count()
        await page.locator(".wiki-sort").select_option("id")
        await page.wait_for_function("() => new URLSearchParams(location.hash.split('?')[1] || '').get('sort') === 'id'")
        check(
            "wiki.filter.url",
            0 < filtered_count < 40 and "sort=id" in await page.evaluate("() => location.hash"),
            f"count={filtered_count} hash={await page.evaluate('() => location.hash')}",
        )
        await page.evaluate("() => { const a = document.querySelector('.wiki-results .wiki-card'); if (a) a.click(); }")
        await wait_detail(page)
        await page.go_back()
        await wait_category(page, "职业")
        await page.wait_for_function("() => { const el = document.querySelector('.wiki-filter'); return el && el.value === '初心者'; }")
        restored_count = await page.locator(".wiki-results .wiki-card").count()
        restored_q = await page.evaluate("() => new URLSearchParams(location.hash.split('?')[1] || '').get('q')")
        check(
            "wiki.filter.back_restores",
            restored_count == filtered_count and restored_q == "初心者" and await page.locator(".wiki-sort").input_value() == "id",
            f"count={restored_count}/{filtered_count} q={restored_q!r}",
        )
        await page.locator(".wiki-filter").focus()
        await page.keyboard.press("Escape")
        await page.wait_for_function("() => { const el = document.querySelector('.wiki-filter'); return el && el.value === ''; }")
        cleared_count = await page.locator(".wiki-results .wiki-card").count()
        cleared_q = await page.evaluate("() => new URLSearchParams(location.hash.split('?')[1] || '').get('q')")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check(
            "wiki.filter.esc_clear",
            cleared_count == 40 and cleared_q is None and focused == "wikiFilterInput",
            f"count={cleared_count} q={cleared_q!r} focus={focused!r}",
        )
        await page.keyboard.press("Escape")
        focused = await page.evaluate("() => document.activeElement && document.activeElement.id")
        check("wiki.filter.esc_blur", focused != "wikiFilterInput", str(focused))

        await page.evaluate("() => { location.hash = '#wiki/skills'; }")
        await wait_category(page, "技能")
        await page.locator(".wiki-more").click()
        await page.wait_for_function("() => document.querySelectorAll('.wiki-results .wiki-card').length >= 240")
        await page.evaluate("() => window.scrollTo(0, 1400)")
        await page.wait_for_timeout(300)
        y0 = await page.evaluate("() => window.scrollY")
        clicked = await page.evaluate(
            """() => {
                const cards = [...document.querySelectorAll('.wiki-results .wiki-card')];
                const card = cards.find((el) => {
                    const r = el.getBoundingClientRect();
                    return r.top > 120 && r.bottom < window.innerHeight - 10;
                });
                if (!card) return false;
                card.click();
                return true;
            }"""
        )
        await wait_detail(page)
        await page.go_back()
        await wait_category(page, "技能")
        await page.wait_for_timeout(450)
        y1 = await page.evaluate("() => window.scrollY")
        restored_cards = await page.locator(".wiki-results .wiki-card").count()
        check(
            "wiki.scroll.restored_with_load_more",
            clicked and y0 > 900 and abs(y1 - y0) <= 120 and restored_cards >= 240,
            f"clicked={clicked} y0={y0} y1={y1} cards={restored_cards}",
        )

        await page.evaluate("() => { location.hash = '#wiki/equipment/5022'; }")
        await wait_detail(page)
        await page.evaluate("() => { window.__wikiMarker = 'keep'; window.scrollTo(0, 420); }")
        await page.wait_for_timeout(250)
        refresh_y0 = await page.evaluate("() => window.scrollY")
        request_start = len(signals[3])
        await page.evaluate("() => { document.getElementById('wikiRefreshBtn').click(); }")
        await page.wait_for_function("() => { const b = document.getElementById('wikiRefreshBtn'); return b && !b.disabled; }")
        await page.wait_for_timeout(300)
        refresh_y1 = await page.evaluate("() => window.scrollY")
        marker = await page.evaluate("() => window.__wikiMarker")
        refresh_requests = signals[3][request_start:]
        check(
            "wiki.refresh.region_only",
            marker == "keep" and await page.locator("#localUsage").count() == 1
            and "本服玩家正在使用" in await page.locator("#localUsage").inner_text()
            and abs(refresh_y1 - refresh_y0) <= 80
            and any("equipment.json" in url for url in refresh_requests)
            and any("local-usage.json" in url for url in refresh_requests)
            and any("meta.json" in url for url in refresh_requests),
            f"marker={marker!r} y={refresh_y0}->{refresh_y1} reqs={refresh_requests[:8]}",
        )
        errors, console_errors, bad_responses, _ = signals
        check(
            "wiki.enhancements.no_errors",
            not errors and not console_errors and not bad_responses,
            f"errors={errors} console={console_errors} bad={bad_responses}",
        )
    finally:
        await context.close()


async def main() -> int:
    global BASE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:8010",
                        help="site origin or wiki.html URL, e.g. http://127.0.0.1:8010")
    args = parser.parse_args()
    BASE = args.url.rstrip("/")
    if BASE.endswith("/wiki.html"):
        BASE = BASE[: -len("/wiki.html")]
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)
        try:
            acc = {}
            await test_home_and_nav(browser, acc)
            await test_categories_and_details(browser, acc)
            await test_equipment_and_card_effects(browser, acc)
            await test_translation_fallback_and_search(browser, acc)
            await test_lang_theme_storage(browser)
            await test_auto_theme(browser)
            await test_wiki_enhancements(browser, acc)
            await test_mobile(browser)
        finally:
            await browser.close()
    print(f"WIKI_BROWSER CHECKS={CHECKS} FAILS={FAILS}")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
