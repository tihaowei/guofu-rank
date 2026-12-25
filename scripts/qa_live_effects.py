"""Live acceptance QA for official card/equipment effects (guofu-rank).

Runs against the public GitHub Pages deployment, verifies the production build
manifest and schema-3 gear lookup, then drives desktop + mobile Chromium through
the real player drawer and wiki pages. Screenshots are written next to the QA
logs so the acceptance record can cite durable evidence.

Usage:
  python scripts/qa_live_effects.py
  python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank
"""
from __future__ import annotations

import argparse
import asyncio
import json
import re
import sys
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote

from playwright.async_api import async_playwright

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BASE = "https://tihaowei.github.io/guofu-rank"
DEFAULT_RELAY = "https://guofu-rank-relay.pages.dev"

checks = 0
fails: list[str] = []
console_errors: list[str] = []
page_errors: list[str] = []
bad_responses: list[str] = []
failed_requests: list[str] = []
aborted_requests: list[str] = []
seen_hosts: set[str] = set()


def check(name: str, ok: bool, detail: str = "") -> None:
    global checks
    checks += 1
    if ok:
        print(f"[ok] {name}")
        return
    msg = f"{name}: {detail}" if detail else name
    fails.append(msg)
    print(f"[fail] {msg}")


def norm(text: str) -> str:
    return re.sub(r"\s+", " ", text or "").strip()


def http_json(url: str):
    req = urllib.request.Request(
        url + ("&" if "?" in url else "?") + f"ts={int(time.time() * 1000)}",
        headers={"Cache-Control": "no-cache", "User-Agent": "guofu-rank-live-qa"},
    )
    with urllib.request.urlopen(req, timeout=45) as resp:
        return json.loads(resp.read().decode("utf-8"))


def attach(page):
    page.on("pageerror", lambda exc: page_errors.append(str(exc)))
    page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)

    def on_response(resp):
        try:
            host = re.sub(r"^https?://", "", resp.url).split("/")[0]
            if host:
                seen_hosts.add(host)
        except Exception:
            pass
        if resp.status >= 400:
            bad_responses.append(f"{resp.status} {resp.url}")

    def on_failed(req):
        failure = req.failure or ""
        if "ERR_ABORTED" in failure:
            aborted_requests.append(f"{req.url} ({failure})")
        else:
            failed_requests.append(f"{req.url} ({failure})")

    page.on("response", on_response)
    page.on("requestfailed", on_failed)


async def wait_fresh(page, attempts: int = 3) -> None:
    # The production relay can take 10-30s per upstream refresh when the upstream is slow;
    # allow a longer single wait and retry through the page's own retry button on failure.
    for attempt in range(attempts):
        try:
            await page.wait_for_function(
                "() => document.querySelector('#statusDot')?.classList.contains('is-fresh')"
                " && !document.querySelector('#refreshBtn')?.disabled",
                timeout=60000,
            )
            return
        except Exception:
            if attempt == attempts - 1:
                raise
            retry = page.locator("#statePanel .retry-btn, #notice .notice-btn").first
            if await retry.count() and await retry.is_visible():
                await retry.click()
            else:
                await page.wait_for_timeout(2000)


async def open_player_gear(page, player: str) -> None:
    target = page.locator("#rankBody button.player-open", has_text=player).first
    await target.scroll_into_view_if_needed()
    await target.click()
    # The live inspect call can hit a transient upstream/relay failure; the drawer then
    # renders its own retry state with the tab strip hidden. Retry through that button.
    for attempt in range(5):
        try:
            await page.wait_for_function(
                "() => { const l=document.querySelector('#drawerLayer'); const b=document.querySelector('#drawerRefresh');"
                " const t=document.querySelector('#drawer-tab-gear');"
                " const r=t && t.getBoundingClientRect();"
                " return l && !l.hidden && b && !b.disabled && !document.querySelector('#drawerBody .drawer-spinner')"
                " && r && r.width > 0 && r.height > 0; }",
                timeout=20000,
            )
            break
        except Exception:
            if attempt == 4:
                raise
            retry = page.locator("#drawerBody .drawer-retry").first
            if await retry.count() and await retry.is_visible():
                await retry.click()
            else:
                await page.wait_for_timeout(1500)
    await page.click("#drawer-tab-gear")
    await page.wait_for_selector("#drawerBody .detail-card, #drawer-page-gear .gear-state", timeout=30000)


async def wait_gear_name(page, name: str) -> None:
    await page.wait_for_function(
        "(name) => document.querySelector('#gearDetail .detail-name')?.textContent === name",
        arg=name,
        timeout=45000,
    )
    await page.wait_for_timeout(350)


async def wait_wiki_title(page, title: str, exact: bool = True) -> None:
    # GitHub Pages can be very slow from this host (the ~1.9 MB data/wiki/<cat>.json
    # bundle has been observed taking 60-80s), so live wiki waits need a wide margin.
    if exact:
        await page.wait_for_function(
            "(title) => document.querySelector('.detail-title')?.textContent === title",
            arg=title,
            timeout=240000,
        )
    else:
        await page.wait_for_function(
            "(title) => (document.querySelector('.detail-title')?.textContent || '').includes(title)",
            arg=title,
            timeout=240000,
        )
    await page.wait_for_timeout(450)


async def no_overflow(page, selector: str) -> bool:
    return await page.evaluate(
        """(selector) => {
            const el = document.querySelector(selector);
            const root = document.documentElement;
            return !!el && el.scrollWidth <= el.clientWidth + 1 && root.scrollWidth <= root.clientWidth + 1;
        }""",
        selector,
    )


async def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", default=DEFAULT_BASE)
    parser.add_argument("--relay", default=DEFAULT_RELAY)
    parser.add_argument("--out-dir", default=str(ROOT / "docs" / "qa"))
    args = parser.parse_args()
    base = args.base.rstrip("/")
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    # ---- static production contract -------------------------------------------------
    build_manifest = http_json(base + "/build.json")
    local_manifest = json.loads((ROOT / "dist" / "build.json").read_text(encoding="utf-8"))
    check("static.build.version", bool(build_manifest.get("version")), str(build_manifest)[:200])
    check(
        "static.build.version_matches_local",
        build_manifest.get("version") == local_manifest.get("version"),
        f"live={build_manifest.get('version')} local={local_manifest.get('version')}",
    )
    check(
        "static.build.relay_base",
        build_manifest.get("relayBase") == args.relay,
        f"got={build_manifest.get('relayBase')}",
    )
    lookup = http_json(base + "/data/wiki/gear-lookup.json")
    sections = lookup.get("sections") if isinstance(lookup.get("sections"), dict) else lookup
    check("static.lookup.schema3", lookup.get("schemaVersion") == 3, str(lookup.get("schemaVersion")))
    counts = {k: len(lookup.get(k) or {}) for k in ("equipment", "cards", "skills", "talents", "pets", "jobs")}
    check(
        "static.lookup.section_counts",
        counts == {"equipment": 93, "cards": 282, "skills": 60, "talents": 3013, "pets": 56, "jobs": 40},
        json.dumps(counts),
    )
    card_raw = (lookup.get("cards") or {}).get("5004372") or {}
    card_effects = card_raw.get("effects") or []
    card_effects_s = card_raw.get("effectsS") or []
    check("static.lookup.card5004372.effects", len(card_effects) == 4 and any("+175%" in x for x in card_effects), str(card_effects)[:200])
    check("static.lookup.card5004372.effectsS", len(card_effects_s) == 4 and any("水漫金山" in x for x in card_effects_s), str(card_effects_s)[:200])
    equip_5022 = (lookup.get("equipment") or {}).get("5022") or {}
    tiers = equip_5022.get("tierEffects") or []
    check(
        "static.lookup.equip5022.12tiers",
        len(tiers) == 12 and "★ +10 STR" in (tiers[9] if len(tiers) > 9 else []),
        f"tiers={len(tiers)} t10={tiers[9] if len(tiers) > 9 else None}",
    )
    equip_13002 = (lookup.get("equipment") or {}).get("13002") or {}
    check(
        "static.lookup.equip13002.wtype",
        equip_13002.get("wtypeNameS") == "短剑" and equip_13002.get("wtypeName") == "短劍",
        f"{equip_13002.get('wtypeName')} / {equip_13002.get('wtypeNameS')}",
    )
    check(
        "static.lookup.equip13002.desc_zh",
        (equip_13002.get("descZhS") or "").startswith("卡卡普剑：第2章装备")
        and (equip_13002.get("descZh") or "").startswith("卡卡普劍：第2章裝備")
        and (equip_13002.get("desc") or "").startswith("Ginnungagap: Chapter 2 equipment"),
        f"{str(equip_13002.get('descZhS'))[:60]} / {str(equip_13002.get('desc'))[:60]}",
    )
    equip_2302 = (lookup.get("equipment") or {}).get("2302") or {}
    desc_2302 = equip_2302.get("descS") or ""
    check(
        "static.lookup.equip2302.desc_cleaned",
        "Almond J (izlude 108,139)" in desc_2302
        and all(tag not in desc_2302 for tag in ("<NAVI>", "<INFO>", "</NAVI>", "</INFO>")),
        desc_2302[:300],
    )
    check(
        "static.lookup.equip2302.desc_zh",
        "阿尔蒙德 J（伊斯鲁德 108,139）" in (equip_2302.get("descZhS") or "")
        and "阿爾蒙德 J（伊斯魯德 108,139）" in (equip_2302.get("descZh") or ""),
        str(equip_2302.get("descZhS"))[:160],
    )
    card_4001 = (lookup.get("cards") or {}).get("4001") or {}
    check(
        "static.lookup.card4001.desc_zh",
        "幸运 +2" in (card_4001.get("descZhS") or "")
        and "幸運 +2" in (card_4001.get("descZh") or "")
        and "类型：卡片" in (card_4001.get("descZhS") or "")
        and (card_4001.get("desc") or "").strip() != "",
        str(card_4001.get("descZhS"))[:120],
    )
    check(
        "static.lookup.desc_zh_coverage",
        all(
            (not ((item.get("desc") or "").strip())) == (not ((item.get("descZhS") or "").strip()))
            and bool((item.get("descZhS") or "").strip()) == bool((item.get("descZh") or "").strip())
            for item in (lookup.get("equipment") or {}).values()
        )
        and all(
            (not ((card.get("desc") or "").strip())) == (not ((card.get("descZhS") or "").strip()))
            and bool((card.get("descZhS") or "").strip()) == bool((card.get("descZh") or "").strip())
            for card in (lookup.get("cards") or {}).values()
        ),
        "translation coverage mismatch in gear-lookup",
    )
    check(
        "static.lookup.equipment.no_navi_markup",
        all(
            all(tag not in (item.get("desc") or "") and tag not in (item.get("descS") or "") for tag in ("<NAVI>", "<INFO>"))
            for item in (lookup.get("equipment") or {}).values()
        ),
    )

    async with async_playwright() as p:
        browser = await p.chromium.launch()

        # ---- desktop: player drawer ------------------------------------------------
        ctx = await browser.new_context(
            viewport={"width": 1440, "height": 1050}, device_scale_factor=1.25, locale="zh-CN"
        )
        page = await ctx.new_page()
        attach(page)
        await page.goto(base + "/", wait_until="domcontentloaded", timeout=240000)
        await wait_fresh(page)
        check("desktop.home.fresh", True)
        check("desktop.header.primary_nav", await page.locator(".header-nav .header-link").count() == 2)
        check("desktop.meta.time", bool(norm(await page.locator("#dataTime").inner_text())))
        check("desktop.meta.refresh", await page.locator("#refreshBtn").is_visible())
        check("desktop.home.rows", await page.locator("#rankBody tr").count() >= 20)
        check("desktop.home.player", await page.locator("#rankBody button.player-open", has_text="0o弑o0").count() >= 1)
        await open_player_gear(page, "0o弑o0")
        check("desktop.drawer.tabs", await page.locator("#drawerTabs [role='tab']").count() == 6)
        head = page.locator("#drawerBody .gear-slot[data-gear-slot='head_top']")
        await page.wait_for_selector("#drawerBody .gear-slot[data-gear-slot='head_top']", timeout=20000)
        check("desktop.gear.head_slot", await head.count() == 1)
        await head.first.click()
        await wait_gear_name(page, "太阳神头盔")
        gear_text = norm(await page.locator("#gearDetail").inner_text())
        check("desktop.gear.5022.name", "太阳神头盔" in gear_text and "#5022" in gear_text)
        labels = [norm(x) for x in await page.locator("#gearDetail .base-label").all_inner_texts()]
        values = [norm(x) for x in await page.locator("#gearDetail .base-value").all_inner_texts()]
        check("desktop.gear.5022.base_labels", labels == ["物理攻击", "魔法攻击", "物理防御"], str(labels))
        check("desktop.gear.5022.base_values_def37_8", values == ["0", "0", "37.8"], str(values))
        check("desktop.gear.5022.base_hint", "按实例的精炼、品质、星级、阶级换算" in gear_text)
        check(
            "desktop.gear.5022.sections",
            all(x in gear_text for x in ("官方计算基础属性", "官方效果", "阶级效果", "词缀", "卡片")),
            gear_text[:240],
        )
        check("desktop.gear.5022.tier_star", "★ +10 STR" in gear_text)
        affixes = [norm(x) for x in await page.locator("#gearDetail .affix-text").all_inner_texts()]
        check(
            "desktop.gear.5022.affix_official_format",
            affixes == ["+10 STR", "+10 AGI", "急速 +10", "+4 护甲", "怪物互击 伤害 +17%"],
            str(affixes),
        )
        card_rows = page.locator("#gearDetail .card-link")
        card_count = await card_rows.count()
        check("desktop.gear.5022.card_count", card_count == 2, str(card_count))
        if card_count:
            first_card = norm(await card_rows.first.inner_text())
            check("desktop.gear.5022.card_name", "兽人英雄卡片" in first_card, first_card[:160])
            check("desktop.gear.5022.card_id_compound", "#9004143 · 头饰" in first_card, first_card[:160])
            check(
                "desktop.gear.5022.card_effects",
                all(x in first_card for x in ("+53.55 护甲", "+714 最大 HP", "最大 HP +89.3%", "英雄的意志")),
                first_card[:260],
            )
            href = await card_rows.first.get_attribute("href") or ""
            check("desktop.gear.5022.card_link_raw", href.endswith("wiki.html#wiki/cards/9004143"), href)
        check("desktop.gear.5022.flags", "第3章" in gear_text and "原始字段（含非官方译注）" in gear_text)
        check(
            "desktop.gear.5022.no_legacy_fields",
            all(x not in gear_text for x in ("cardSlots", "bonusList", "[object Object]")),
        )
        check("desktop.gear.no_overflow", await no_overflow(page, "#drawerBody"))
        await page.screenshot(path=str(out_dir / "live-effects-board-desktop.png"))

        weapon = page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']")
        check("desktop.gear.weapon_slot", await weapon.count() == 1)
        await weapon.first.click()
        await wait_gear_name(page, "卡卡普剑")
        weapon_text = norm(await page.locator("#gearDetail").inner_text())
        weapon_values = [norm(x) for x in await page.locator("#gearDetail .base-value").all_inner_texts()]
        check("desktop.gear.13002.base_atk134", weapon_values == ["134", "0", "0"], str(weapon_values))
        check("desktop.gear.13002.wtype", "武器类型" in weapon_text and "短剑" in weapon_text, weapon_text[:240])
        weapon_desc = norm(await page.locator("#gearDetail .detail-desc-text").first.inner_text())
        check(
            "desktop.gear.13002.description",
            "卡卡普剑：第2章装备（尼芙菲姆郊外）。" in weapon_desc
            and "专属属性 ★：持续伤害、眩晕" in weapon_desc
            and "Ginnungagap" not in weapon_desc and "Official" not in weapon_desc,
            weapon_desc[:240],
        )
        check(
            "desktop.gear.13002.translation_note",
            "非官方中文译注 · 官方原文为英文" in weapon_text
            and "英文原文（官方）" in weapon_text
            and "原始字段（含非官方译注）" in weapon_text
            and await page.locator("#gearDetail details.desc-original").evaluate("(el) => el.open") is False
            and all(tag not in weapon_text for tag in ("<NAVI>", "<INFO>", "</NAVI>", "</INFO>")),
            weapon_text[:420],
        )
        jobs_section = page.locator("#gearDetail .detail-section").filter(has_text="职业限制")
        job_chips = [norm(x) for x in await jobs_section.locator(".chip").all_inner_texts()]
        check(
            "desktop.gear.13002.jobs",
            job_chips == ["弓箭手", "魔法师", "商人", "忍者", "剑士", "盗贼"],
            str(job_chips),
        )
        tier_lines = [norm(x) for x in await page.locator("#gearDetail .tier-effect-list .effect-line").all_inner_texts()]
        check(
            "desktop.gear.13002.tier10_two_lines",
            len(tier_lines) == 24
            and tier_lines[18:20] == ["★ 中毒、燃烧与出血伤害 +30%", "★ 命中时晕眩机率 +10%"],
            str(tier_lines),
        )
        check("desktop.gear.13002.no_overflow", await no_overflow(page, "#drawerBody"))

        await page.click("#drawerClose")
        await page.wait_for_selector("#drawerLayer", state="hidden", timeout=10000)
        await page.click("#langHant")
        await page.wait_for_function("() => document.documentElement.lang === 'zh-Hant'", timeout=10000)
        await page.select_option("#themeSelect", "dark")
        await page.wait_for_function("() => document.documentElement.dataset.theme === 'dark'", timeout=10000)
        await open_player_gear(page, "0o弑o0")
        await page.wait_for_selector("#drawerBody .gear-slot[data-gear-slot='weapon']", timeout=20000)
        await page.locator("#drawerBody .gear-slot[data-gear-slot='weapon']").click()
        await wait_gear_name(page, "卡卡普劍")
        await page.wait_for_timeout(450)
        hant_text = norm(await page.locator("#gearDetail").inner_text())
        check(
            "desktop.gear.hant_dark",
            all(x in hant_text for x in ("卡卡普劍", "武器類型", "短劍", "職業限制", "官方計算基礎屬性")),
            hant_text[:260],
        )
        check(
            "desktop.gear.hant_dark.tier",
            "★ 中毒、燃燒與出血傷害 +30%" in hant_text and "★ 命中時暈眩機率 +10%" in hant_text,
            hant_text[:400],
        )
        await page.screenshot(path=str(out_dir / "live-effects-board-hant-dark.png"))
        await ctx.close()

        # ---- desktop: redesign deep link and share control --------------------------
        dctx = await browser.new_context(
            viewport={"width": 1440, "height": 1050}, device_scale_factor=1.25, locale="zh-CN"
        )
        dpage = await dctx.new_page()
        attach(dpage)
        await dpage.goto(
            base + "/?player=" + quote("0o弑o0") + "&tab=gear&slot=head_top",
            wait_until="domcontentloaded",
        )
        await wait_fresh(dpage)
        await dpage.wait_for_selector("#drawerLayer:not([hidden])", timeout=30000)
        await dpage.wait_for_selector("#drawer-tab-gear[aria-selected='true']", timeout=30000)
        await dpage.wait_for_selector("#drawerBody .gear-slot[data-gear-slot='head_top'].is-selected", timeout=30000)
        await wait_gear_name(dpage, "太阳神头盔")
        check(
            "redesign.deep_link.player_tab_slot",
            all(x in dpage.url for x in ("player=", "tab=gear", "slot=head_top")),
            dpage.url,
        )
        check("redesign.deep_link.drawer_open", await dpage.locator("#drawerLayer").is_visible())
        check("redesign.share.button", await dpage.locator("#drawerShare").is_visible())
        await dpage.screenshot(path=str(out_dir / "live-redesign-deeplink.png"))
        await dctx.close()

        # ---- desktop: wiki ---------------------------------------------------------
        ctx2 = await browser.new_context(
            viewport={"width": 1440, "height": 1050}, device_scale_factor=1.25, locale="zh-CN"
        )
        wiki = await ctx2.new_page()
        attach(wiki)
        await wiki.goto(base + "/wiki.html#wiki/equipment/5022", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "太阳神头盔")
        wiki_5022 = norm(await wiki.locator(".wiki-detail").inner_text())
        wiki_meta = norm(await wiki.locator("#wikiMetaBar").inner_text())
        check(
            "redesign.wiki.meta_time_and_source",
            "官方数据版本" in wiki_meta and "数据时间" in wiki_meta,
            wiki_meta[:200],
        )
        check("redesign.wiki.refresh_button", await wiki.locator("#wikiRefreshBtn").is_visible())
        wiki_usage = norm(await wiki.locator("#localUsage").inner_text())
        check(
            "redesign.wiki.local_usage",
            "本服玩家正在使用" in wiki_usage and "来自本服快照（28 名玩家）" in wiki_usage,
            wiki_usage[:240],
        )
        await wiki.screenshot(path=str(out_dir / "live-redesign-wiki-metabar-local-usage.png"))
        fields_5022 = norm(" ".join(await wiki.locator(".field-row").all_inner_texts()))
        tier_rows = wiki.locator(".tier-row")
        check("wiki.equipment.5022.tier_rows_12", await tier_rows.count() == 12, str(await tier_rows.count()))
        check(
            "wiki.equipment.5022.tier10",
            "★ +10 STR" in norm(await tier_rows.nth(9).inner_text()),
            norm(await tier_rows.nth(9).inner_text()),
        )
        check(
            "wiki.equipment.5022.named_base",
            all(x in fields_5022 for x in ("物理攻击 0", "魔法攻击 0", "物理防御 4")),
            fields_5022[:240],
        )
        check("wiki.equipment.5022.no_description", "官方未提供说明" in wiki_5022)
        check("wiki.equipment.5022.no_legacy_fields", "bonusList" not in fields_5022 and "cardSlots" not in fields_5022)
        check("wiki.equipment.5022.no_overflow", await no_overflow(wiki, ".wiki-detail"))
        await wiki.screenshot(path=str(out_dir / "live-effects-wiki-equipment-5022.png"))

        await wiki.goto(base + "/wiki.html#wiki/equipment/13002", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "卡卡普剑")
        wiki_13002 = norm(await wiki.locator(".wiki-detail").inner_text())
        check(
            "wiki.equipment.13002.metadata",
            all(x in wiki_13002 for x in ("卡卡普剑：第2章装备（尼芙菲姆郊外）。", "专属属性 ★：持续伤害、眩晕", "武器类型", "短剑", "可用职业", "弓箭手", "盗贼")),
            wiki_13002[:420],
        )
        check(
            "wiki.equipment.13002.tier10_two_lines",
            "★ 中毒、燃烧与出血伤害 +30%" in wiki_13002 and "★ 命中时晕眩机率 +10%" in wiki_13002,
            wiki_13002[:500],
        )
        wiki_13002_desc = norm(await wiki.locator(".wiki-detail .detail-desc").first.inner_text())
        check(
            "wiki.equipment.13002.translation_note",
            "非官方中文译注 · 官方原文为英文" in wiki_13002
            and "英文原文（官方）" in wiki_13002
            and "Ginnungagap" not in wiki_13002_desc
            and await wiki.locator("details.desc-original").evaluate("(el) => el.open") is False
            and all(tag not in wiki_13002 for tag in ("<NAVI>", "<INFO>", "</NAVI>", "</INFO>")),
            wiki_13002[:500],
        )
        await wiki.screenshot(path=str(out_dir / "live-effects-wiki-equipment-13002.png"))

        await wiki.goto(base + "/wiki.html#wiki/equipment/2302", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "棉衬衫")
        wiki_2302 = norm(await wiki.locator(".wiki-detail").inner_text())
        check(
            "wiki.equipment.2302.navi_cleaned",
            "阿尔蒙德 J（伊斯鲁德 108,139）" in wiki_2302
            and "Almond J" not in wiki_2302
            and all(tag not in wiki_2302 for tag in ("<NAVI>", "<INFO>", "</NAVI>", "</INFO>"))
            and "非官方中文译注 · 官方原文为英文" in wiki_2302,
            wiki_2302[:500],
        )

        await wiki.goto(base + "/wiki.html#wiki/equipment/1107", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "厚刃剑")
        wiki_1107 = norm(await wiki.locator(".wiki-detail").inner_text())
        check("wiki.equipment.1107.static_effect", "官方效果" in wiki_1107 and "+8% 伤害" in wiki_1107, wiki_1107[:300])

        await wiki.goto(base + "/wiki.html#wiki/cards/5004372", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "白素贞卡片")
        card_fields = norm(" ".join(await wiki.locator(".field-row").all_inner_texts()))
        wiki_card = norm(await wiki.locator(".wiki-detail").inner_text())
        check("wiki.card.5004372.monster", "白素貞" in card_fields, card_fields[:160])
        check("wiki.card.5004372.compound_cn", "镶嵌部位" in card_fields and "头饰" in card_fields, card_fields[:220])
        check(
            "wiki.card.5004372.effects",
            all(x in card_fields for x in ("官方效果", "+175% 肉类回复量", "+7 HP/秒", "最大 HP +21%", "水漫金山")),
            card_fields[:320],
        )
        check(
            "wiki.card.5004372.no_legacy_fields",
            "bonusList" not in card_fields and "cardSlots" not in card_fields and "effectsS" not in card_fields,
        )
        check("wiki.card.5004372.raw_kept", await wiki.locator(".raw-details").count() >= 1)
        check("wiki.card.5004372.no_overflow", await no_overflow(wiki, ".wiki-detail"))
        check(
            "wiki.card.5004372.no_description",
            "官方未提供说明" in wiki_card
            and await wiki.locator("details.desc-original").count() == 0,
            wiki_card[:200],
        )
        await wiki.screenshot(path=str(out_dir / "live-effects-wiki-card-5004372.png"))

        await wiki.goto(base + "/wiki.html#wiki/cards/4001", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "波利卡片")
        wiki_4001 = norm(await wiki.locator(".wiki-detail").inner_text())
        check(
            "wiki.card.4001.desc_zh",
            "幸运 +2" in wiki_4001 and "类型：卡片" in wiki_4001
            and "非官方中文译注 · 官方原文为英文" in wiki_4001
            and await wiki.locator("details.desc-original").evaluate("(el) => el.open") is False
            and "LUK" not in wiki_4001,
            wiki_4001[:300],
        )

        await wiki.click("#langHant")
        await wiki.wait_for_function("() => document.documentElement.lang === 'zh-Hant'", timeout=10000)
        await wiki.select_option("#themeSelect", "dark")
        await wiki.wait_for_function("() => document.documentElement.dataset.theme === 'dark'", timeout=10000)
        await wiki.goto(base + "/wiki.html#wiki/equipment/5022", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "太陽神頭盔")
        wiki_hant = norm(await wiki.locator(".wiki-detail").inner_text())
        check(
            "wiki.hant_dark.5022",
            all(x in wiki_hant for x in ("太陽神頭盔", "階級效果", "★ +10 STR", "物理防禦 4")),
            wiki_hant[:320],
        )
        check("wiki.hant_dark.no_overflow", await no_overflow(wiki, ".wiki-detail"))
        await wiki.screenshot(path=str(out_dir / "live-effects-wiki-hant-dark.png"))
        await wiki.goto(base + "/wiki.html#wiki/equipment/13002", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(wiki, "卡卡普劍")
        wiki_hant_13002 = norm(await wiki.locator(".wiki-detail").inner_text())
        wiki_hant_13002_desc = norm(await wiki.locator(".wiki-detail .detail-desc").first.inner_text())
        check(
            "wiki.hant.13002.desc_zh_trad",
            "卡卡普劍：第2章裝備（尼芙菲姆郊外）。" in wiki_hant_13002_desc
            and "專屬屬性 ★：持續傷害、眩暈" in wiki_hant_13002_desc
            and "非官方中文譯註 · 官方原文為英文" in wiki_hant_13002
            and "英文原文（官方）" in wiki_hant_13002
            and "Ginnungagap" not in wiki_hant_13002_desc
            and "原始欄位（含非官方譯註）" in wiki_hant_13002,
            wiki_hant_13002[:320],
        )
        await ctx2.close()

        # ---- mobile: drawer + wiki -------------------------------------------------
        mctx = await browser.new_context(
            viewport={"width": 390, "height": 844}, device_scale_factor=2, locale="zh-CN",
            is_mobile=True, has_touch=True,
        )
        mobile = await mctx.new_page()
        attach(mobile)
        await mobile.goto(base + "/", wait_until="domcontentloaded", timeout=240000)
        await wait_fresh(mobile)
        check(
            "mobile.header.filters_and_more",
            await mobile.locator("#mobileFiltersBtn").is_visible()
            and await mobile.locator("#mobileMoreBtn").is_visible(),
        )
        mobile_nav = await mobile.evaluate(
            """() => [...document.querySelectorAll('.header-nav .header-link')].map(a => {
                const r = a.getBoundingClientRect();
                return {href: a.getAttribute('href'), l: r.left, r: r.right, h: r.height,
                        display: getComputedStyle(a).display, vw: innerWidth};
            })"""
        )
        check(
            "mobile.header.primary_nav",
            len(mobile_nav) == 2
            and [n["href"] for n in mobile_nav] == ["./", "./wiki.html"]
            and all(n["display"] != "none" and n["l"] >= -1 and n["r"] <= n["vw"] + 1 and n["h"] >= 44 for n in mobile_nav),
            str(mobile_nav),
        )
        check(
            "mobile.home.no_overflow",
            await mobile.evaluate("() => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1"),
        )
        await mobile.click("#mobileMoreBtn")
        await mobile.wait_for_selector("#mobileMorePanel:not([hidden])", timeout=10000)
        mobile_themes = await mobile.evaluate(
            "() => [...document.querySelectorAll('#mobileThemeSelect option')].map(o => o.value)"
        )
        check(
            "mobile.more.panel",
            await mobile.locator("#mobileThemeSelect").is_visible()
            and mobile_themes == ["auto", "light", "dark"],
            str(mobile_themes),
        )
        await mobile.select_option("#mobileThemeSelect", "dark")
        await mobile.wait_for_function("() => document.documentElement.dataset.theme === 'dark'", timeout=10000)
        check(
            "mobile.more.theme_sync",
            await mobile.input_value("#themeSelect") == "dark"
            and await mobile.input_value("#mobileThemeSelect") == "dark",
        )
        await mobile.select_option("#mobileThemeSelect", "auto")
        await mobile.wait_for_function("() => document.documentElement.dataset.theme === 'auto'", timeout=10000)
        await mobile.screenshot(path=str(out_dir / "live-redesign-mobile-more.png"))
        await mobile.keyboard.press("Escape")
        await mobile.wait_for_function("() => document.getElementById('mobileMorePanel').hidden", timeout=10000)
        await open_player_gear(mobile, "0o弑o0")
        mhead = mobile.locator("#drawerBody .gear-slot[data-gear-slot='head_top']")
        await mobile.wait_for_selector("#drawerBody .gear-slot[data-gear-slot='head_top']", timeout=20000)
        check("mobile.gear.head_slot", await mhead.count() == 1)
        await mhead.first.click()
        await wait_gear_name(mobile, "太阳神头盔")
        mobile_gear = norm(await mobile.locator("#gearDetail").inner_text())
        check("mobile.gear.5022.effects", "37.8" in mobile_gear and "★ +10 STR" in mobile_gear and "英雄的意志" in mobile_gear)
        check("mobile.gear.no_overflow", await no_overflow(mobile, "#drawerBody"))
        await mobile.screenshot(path=str(out_dir / "live-effects-mobile-board.png"))

        await mobile.goto(base + "/wiki.html#wiki/equipment/5022", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(mobile, "太阳神头盔")
        check("mobile.wiki.equipment.tier_rows_12", await mobile.locator(".tier-row").count() == 12)
        mobile_wiki_usage = norm(await mobile.locator("#localUsage").inner_text())
        check(
            "mobile.wiki.local_usage",
            "本服玩家正在使用" in mobile_wiki_usage and "来自本服快照（28 名玩家）" in mobile_wiki_usage,
            mobile_wiki_usage[:200],
        )
        await mobile.click("#mobileMoreBtn")
        await mobile.wait_for_selector("#mobileMorePanel:not([hidden])", timeout=10000)
        check("mobile.wiki.more_panel", await mobile.locator("#mobileThemeSelect").is_visible())
        await mobile.click("#mobileMoreBtn")
        check("mobile.wiki.equipment.no_overflow", await no_overflow(mobile, ".wiki-detail"))
        await mobile.screenshot(path=str(out_dir / "live-effects-mobile-equipment.png"), full_page=True)

        await mobile.goto(base + "/wiki.html#wiki/cards/5004372", wait_until="domcontentloaded", timeout=240000)
        await wait_wiki_title(mobile, "白素贞卡片")
        mobile_card = norm(" ".join(await mobile.locator(".field-row").all_inner_texts()))
        check("mobile.wiki.card.effects", "+175% 肉类回复量" in mobile_card and "水漫金山" in mobile_card)
        check("mobile.wiki.card.no_overflow", await no_overflow(mobile, ".wiki-detail"))
        await mobile.screenshot(path=str(out_dir / "live-effects-mobile-card.png"), full_page=True)
        await mctx.close()
        await browser.close()

    check("browser.page_errors_zero", not page_errors, "; ".join(page_errors[:3]))
    check("browser.console_errors_zero", not console_errors, "; ".join(console_errors[:3]))
    check("browser.bad_responses_zero", not bad_responses, "; ".join(bad_responses[:5]))
    check("browser.failed_requests_zero", not failed_requests, "; ".join(failed_requests[:5]))
    print(f"[info] hosts={sorted(seen_hosts)}")
    print(
        "[info] console_errors=%d page_errors=%d bad_responses=%d failed_requests=%d aborted_by_navigation=%d"
        % (len(console_errors), len(page_errors), len(bad_responses), len(failed_requests), len(aborted_requests))
    )
    status = "PASS" if not fails else "FAIL"
    print(f"LIVE_EFFECTS CHECKS={checks} FAILS={len(fails)} STATUS={status}")
    if fails:
        for fail in fails:
            print("[reason]", fail)
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
