# 验收记录：玩家详情装备查看器（2026-12-25）

## 目标与结论

玩家详情抽屉的装备组改为旧站式查看器：左侧/上方列出 10 个部位槽位，选中槽位后展示官方图标、名称、基础属性、词缀与卡片，并把 itemId、卡片实例和技能词缀映射到已发布图鉴；官方未收录的 ID 回退原始记录并标注“官方未收录”。本次不改变 `data/profiles.json` 快照内容，也不增加对官方站点的运行时请求。

- 生产构建版本：`7d7c4d8ff1`
- 构建命令：`python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev`
- 构建输出：`files=11 wikiFiles=3420 wikiBytes=25884049`（日志 `docs/qa/prod-build-gear.log`）
- 线上发布：`gh-pages` commit `dd9192468af2cd7d6d1711146e5e222aa854da9f`；`main` 发布提交 `258e39bf216758ab5e88b2c675b8aa563da00fc0`（源码、文档、QA 记录与 `data/wiki/`；其后仅补记本验收文档与部署日志）
- 线上验收：188 项，失败 0；日志 `docs/qa/live-browser-gear.log`

## 数据

- 查表文件：`data/wiki/gear-lookup.json`，119,039 字节，SHA-256 `4bf2e6f311e895fa60a5ab5111e360cd91e9098d6045d8db42e7ec515f83ae8d`。
- 来源：`scripts/update_wiki.py` 从官方公开静态包生成，`sourceVersion = 20261224d`；`schemaVersion = 1`，包含 `equipment` 90、`cards` 96、`skills` 60 条（覆盖当前 27 人快照引用的全部 itemId、卡片基础 ID 与技能词缀）。
- 卡片实例编码按官方 `base = int(card) % 10000` 查表；技能词缀按 `affix.stat === "skill"` 的 `affix.skill` 查表；未知 ID 保持原值。
- `dist/build.json` 的 `wiki.gearLookup = {equipment: 90, cards: 96, skills: 60}`；图鉴本体仍为 10 类 9,865 条。
- 官方静态包中装备/卡片名称多为英文，页面保留英文原文并标注“官方未提供繁中”，不做机器翻译。

## 实现

- `src/app.js`：`gearLookupReady()`、`loadGearLookup()` 读取同源 `data/wiki/gear-lookup.json`（15 秒缓存，可重试）；`buildGearSection()` 生成 10 个 `.gear-slot-card`（空槽、已装备、选中、`aria-pressed`）；`renderGearDetail()` 展示图标、名称、图鉴链接、基础属性、词缀、卡片与状态；`appendGearCards()` 渲染卡片缩略图与图鉴链接；`appendGearAffix()` 将比例词缀格式化为百分比；未知条目显示 `#ID` 与“官方未收录”；原始装备 JSON 始终保留在折叠区。
- `src/i18n.js`：新增装备查看器文案（槽位、基础属性、词缀、卡片、未收录、加载失败/重试、图鉴链接等）与技能/属性名。
- `src/styles.css`：`.gear-grid` 两列槽位、`.gear-slot-card` 状态样式、`.gear-detail` 详情、`.gear-affix-list` 词缀行、`.gear-card-list` 卡片行；≤720px 抽屉全屏与 390px 无横向溢出。
- `scripts/update_wiki.py`：新增 `build_gear_lookup()` 并写入 `data/wiki/gear-lookup.json`；`scripts/build_pages.py` 校验查表结构/覆盖并计入 `wiki.files` 与 `build.json`。
- 所有动态文本继续通过 `textContent`/`h()` 渲染；图鉴链接使用相对路径 `wiki.html#wiki/<category>/<id>`，不引入外部请求。

## 本地验收

| 检查 | 结果 | 日志 |
| --- | --- | --- |
| 静态站点 `qa_site.py --allow-local` | `CHECKS=62 FAILS=0` | `docs/qa/site-qa-gear.log` |
| 浏览器全量 `qa_browser.py --page-url http://127.0.0.1:8000/ --node <node>` | `CHECKS=162 FAILS=0` | `docs/qa/browser-qa-gear.log` |
| 图鉴专项 `qa_wiki_browser.py --url http://127.0.0.1:8010` | `CHECKS=222 FAILS=0` | `docs/qa/wiki-browser-qa.log` |
| Worker 单测 | `PASS=24 FAIL=0` | `docs/qa/worker-tests-wiki.log` |
| 本地中继契约 | `CHECKS=21 FAILS=0` | `docs/qa/relay-qa-8787-wiki.log` |

浏览器新增覆盖：快照玩家 10 槽位渲染（2 件已装备、1 个选中）、`5022 Hat of the Sun God` 名称/图标/基础属性/`力量 +10`/`箭雨 +17%`、`4372 White Lady Card` 卡图与 `wiki.html#wiki/cards/4372` 链接、`wiki.html#wiki/equipment/5022` 链接、未知 itemId `999999` 与未知卡片 `4001` 的原始回退、查表请求失败的错误态与重试恢复、无 console/page error、快照命中不调用 `/api/inspect`。

实际玩家抽查（本地 mock/真实快照）：`0o弑o0` 10 个槽位、默认选中头饰上 `Hat of the Sun God`（#5022），切换第 5 槽为 `Morpheus's Shawl`；卡片显示 `White Lady Card` 与 `#4372`；移动端 390×844 无横向溢出。截图：

- `docs/qa/gear-drawer-desktop.png`
- `docs/qa/gear-drawer-mobile.png`
- `docs/qa/gear-drawer-desktop-detail.png`
- `docs/qa/gear-drawer-mobile-detail.png`

## 限制与说明

- 装备查看器只读展示官方字段与查表名称，不计算装备总分、不推算未返回的属性或隐藏数值。
- 官方未收录的 itemId/卡片/技能词缀保持原始值并标注，不猜测映射。
- `data/profiles.json` 中 `reb`/`createdAt`/`exp`/`jobExp` 仍由官方被动广播缺失，继续显示“官方未返回”。
- 本功能不改变中继 Worker、不新增上游接口、不增加定时任务。

## 线上验收

- 线上地址：https://tihaowei.github.io/guofu-rank/ （`?player=0o%E5%BC%91o0` 深链直接打开该玩家抽屉）。
- 构建与图鉴静态数据：线上 `build.json` 为 `version=7d7c4d8ff1`、`files` 清单 10 项、`wiki.files=3420`、`wiki.bytes=25884049`、`wiki.sha256=df7118ad9fd685d15e8a6fa6ada09a33e622bf811b0a65fa91d5dbabc85ff2b9`、`wiki.gearLookup={equipment:90,cards:96,skills:60}`，与本地 `dist/build.json` 完全一致；`index.html`/`config.js` 的 SHA-256 与本地一致；`data/wiki/gear-lookup.json` 119,039 字节、SHA-256 `4bf2e6f311e895fa60a5ab5111e360cd91e9098d6045d8db42e7ec515f83ae8d`、90/96/60 条。27 个文件（10 个顶层文件、`data/profiles.json`、13 个图鉴 JSON、卡片图 `4372.webp`/`4372-sm.webp` 与装备图 `5022.png`）以 `HEAD` 校验 `Content-Length` 与本地一致，未重复下载大 JSON。
- `gh-pages` 对照：head `dd9192468af2cd7d6d1711146e5e222aa854da9f`，tree `bdf034c06c564e7aa99497d4c091c04ce2938412`；远程 3,432 个 blob 与本地 3,431 个 dist 文件按 git blob SHA 全量比对，无缺失、无不一致，额外仅 `.nojekyll`（空 blob）。
- 浏览器主流程（桌面 1440×900）：榜单首页 HTTP 200、30 行、10 个分类、导航与版本 `7d7c4d8ff1` 显示正常、无横向溢出、无 console/page error；`0o弑o0` 抽屉 10 个槽位按 `head_top/head_mid/head_low/armor/garment/weapon/shield/shoes/acc1/acc2` 展示，默认选中头饰上 `Hat of the Sun God`（#5022），基础属性 物攻 0 / 魔攻 0 / 物防 4，5 条词缀 `力量 +10`、`敏捷 +10`、`急速 +10%`、`护甲 +4`、`怪物互击 伤害 +17%`，两张 `White Lady Card`（#4372）缩略图与 `wiki.html#wiki/cards/4372` 链接、`wiki.html#wiki/equipment/5022` 图鉴链接、原始装备数据折叠区完整；槽位切换到披风 `Morpheus's Shawl`（`wiki.html#wiki/equipment/2518`）再切回正常。抽屉深链读取 `data/profiles.json` 与 `data/wiki/gear-lookup.json`，无 `/api/inspect`/`/api/player` 请求，页面仅访问 `tihaowei.github.io` 与中转（榜单 `/api/rank`）。
- 简繁/深浅色与持久化：关闭抽屉后在页头切换繁體与深色主题（抽屉打开时背景对模态 inert），重新打开深链后 Hant 文案为 `基礎屬性`/`詞綴`/`卡片`、`在圖鑑查看 ↗`、`怪物互擊 傷害 +17%`、副标题 `唯讀 · 來自 GUOFU 官方詳情介面`；`page.reload()` 后简繁、主题与装备详情均保持；深色下 body/抽屉背景暗、文字亮（计算样式阈值校验通过），再切回简体浅色完成图鉴跳转。
- 移动端 390×844（DPR 2）：视口宽 390，`document`/`body`/装备查看器均无横向溢出，抽屉全屏贴合视口；10 槽位两列、卡片缩略图加载、槽位切换（披风/头饰上）正常；简繁+深色重开深链后同样无溢出、文案正确。
- 图鉴回归：`wiki.html` HTTP 200，10 类入口、`40 条` 提示、`官方资料图鉴` 标题；`#wiki/jobs` 列出 40 张卡片且 tab 激活；`#wiki/equipment/5022` 标题 `Hat of the Sun God`、分类 `装备`、ID 含 5022、字段行与配图加载、原始字段可展开；`#wiki/cards/4372` 标题 `White Lady Card`、分类 `卡片`、字段行与配图加载；搜索 `初心者` 产生 `#search?q=` 结果；无 console/page error。
- 线上截图：`docs/qa/live-gear-desktop.png`、`live-gear-desktop-detail.png`、`live-gear-desktop-hant-dark.png`、`live-gear-desktop-hant-dark-detail.png`、`live-gear-mobile.png`、`live-gear-mobile-detail.png`、`live-gear-mobile-hant-dark.png`、`live-gear-mobile-hant-dark-detail.png`、`live-gear-wiki-card.png`、`live-gear-wiki-equipment.png`（抽屉图鉴链接）、`live-gear-wiki-equipment-view.png`（图鉴回归）。
- 结论：`LIVE_GEAR CHECKS=188 FAILS=0 STATUS=PASS`（`docs/qa/live-browser-gear.log`）。
