# 验收记录：玩家详情装备查看器与图鉴名称中文化（2026-12-25）

## 目标与结论

本轮在已上线装备查看器的基础上完成两项改进：① 按站点既有的信息型工具视觉语言重做玩家详情装备区的信息层级（标题区首字 monogram、两列装备卡片、三宫格基础属性、词缀与卡片行），并保持桌面右侧抽屉与移动端全屏布局；② 图鉴与装备查表名称优先采用 GUOFU 官方客户端内置的繁体中文名称表，简体由官方 `zhcn.js` 转换表生成，官方未覆盖的条目保留英文原文并标注，不做机器翻译。历史记录中的旧版验收结论（版本 `7d7c4d8ff1`、线上验收 188 项）已由本轮结果取代。

- 生产构建版本：`d9af7f0f61`
- 构建命令：`python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev`
- 构建输出：`files=11 wikiFiles=3420 wikiBytes=26104285`（日志 `docs/qa/prod-build-visual.log`）
- 线上发布：`gh-pages` commit `a737635ef3ba1f9fb1614e835b2b89036d8305ab`；`main` 发布提交 `8e780b459e5afe14d0909990932984733aaea546`（源码、文档、QA 记录与 `data/wiki/`；其后仅补记本次发布哈希）
- 线上验收：71 项，失败 0；日志 `docs/qa/live-browser-visual.log`

## 数据

- 查表文件：`data/wiki/gear-lookup.json`，123,437 字节，SHA-256 `7fefcf603fe202eaa6eb7a6a65d7debf30e471263cda32da1c50841f9d3bd4bf`。
- 来源：`scripts/update_wiki.py` 从官方公开静态包生成，`sourceVersion = 20261224d`；`schemaVersion = 1`，包含 `equipment` 90、`cards` 96、`skills` 60 条，覆盖当前 27 人快照引用的全部 itemId、卡片基础 ID 与技能词缀。
- 名称补全：`extract_official_names()` 从官方静态模块 `soul_linker` 内嵌名称表提取 2,343 条官方繁体中文名；三个 T2S 映射由官方 `zhcn.js` 的 `window.__RO_T2S_MAP` 提供。`localized_pair()` 为条目生成 `name`（官方繁体名）与 `nameS`（官方转换表生成的简体名）；卡片派生名与技能名同样回填。`gear-lookup.json` 的 90 件装备、96 张卡片与 60 个技能均有中文名。未覆盖的名称保留官方英文原文，不做机器翻译。
- 名称在构建时写入 `data/wiki/` 的索引、分类 JSON 与查表；前端查表仍做键名规范化回退，兼容旧快照中的大小写/空白差异。
- 卡片实例编码按官方 `base = int(card) % 10000` 查表；技能词缀按 `affix.stat === "skill"` 的 `affix.skill` 查表；未知 ID 保持原值。
- `dist/build.json` 的 `wiki.gearLookup = {equipment: 90, cards: 96, skills: 60}`、`wiki.files = 3420`、`wiki.bytes = 26104285`、`wiki.sha256 = d4dd313faa35b787adf4062897a3326d146dda93d7a09f3cd01e3a0129ec6f4a`；图鉴本体仍为 10 类 9,865 条。

## 实现

- 视觉与信息层级：`src/index.html` 抽屉标题区新增首字 monogram；`src/app.js` 的 `renderDrawer()` 写入 `monogram` 并在打开时更新。`buildGearSection()` 生成 10 个 `.gear-slot-card`（图标 46px、名称、精炼/品质、选中 `aria-pressed`，空槽虚线）；`renderGearDetail()` 展示图标、中文名、状态标签、三宫格基础属性、词缀行与卡片行，并保留 `wiki.html#wiki/equipment/<id>` 与 `wiki.html#wiki/cards/<id>` 链接；`appendGearCards()` 渲染缩略图、中文名与 `#ID`；`appendGearAffix()` 将比例词缀格式化为百分比；原始装备 JSON 保留在折叠区。
- `src/styles.css`：新增 `.gear-viewer`、`.drawer-monogram`、`.gear-viewer-meta`、`.gear-detail-head`、`.gear-viewer-stat-grid`、`.gear-card-name` 等样式；槽位卡片 68px 起、圆角与 spacing 沿用站点 tokens；≤720px 保持两列槽位、详情单列、无横向溢出。暗色与简体/繁體沿用现有主题与 i18n 机制。
- `src/i18n.js`：装备查看器文案（槽位、基础属性、词缀、卡片、未收录、加载失败/重试、图鉴链接等）与技能/属性名保持简繁双语。
- `src/wiki.js`：缺中文名称时仍显示官方英文并标注，不启用机器翻译；已覆盖名称按当前语言读取 `name`/`nameS`。
- `scripts/update_wiki.py`：新增 `extract_official_names()`、`load_bundle_tables()` 的 `t2s` 读取、`localized_pair()` 与各类名称回填；`build_wiki()` / `build_gear_lookup()` 写出中文名。`scripts/build_pages.py` 校验查表结构与覆盖，并计入 `wiki.files`、`wiki.bytes` 与 `build.json`。
- 所有动态文本继续通过 `textContent` / `h()` 渲染；图鉴链接使用相对路径，不引入外部请求。

## 本地验收

| 检查 | 结果 | 日志 |
| --- | --- | --- |
| 生产构建 `build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=d9af7f0f61 files=11 wikiFiles=3420 wikiBytes=26104285` | `docs/qa/prod-build-visual.log` |
| 开发构建 `build_pages.py --dev` | `BUILD OK version=72ea80e6ea files=11 wikiFiles=3420 wikiBytes=26104285` | `docs/qa/dev-build-visual.log` |
| 静态站点 `qa_site.py` | `CHECKS=63 FAILS=0` | `docs/qa/site-qa-visual-prod.log` |
| 浏览器全量 `qa_browser.py --page-url http://127.0.0.1:8000/ --node <node>` | `CHECKS=163 FAILS=0` | `docs/qa/browser-qa-visual.log` |
| 图鉴专项 `qa_wiki_browser.py --url http://127.0.0.1:8010` | `CHECKS=222 FAILS=0` | `docs/qa/wiki-browser-qa-visual.log` |
| Worker 单测 | `PASS=24 FAIL=0` | `docs/qa/worker-tests-visual.log` |
| 本地中继契约 | `CHECKS=21 FAILS=0` | `docs/qa/relay-qa-visual-8787.log` |

浏览器新增/更新覆盖：装备查看器视觉层级（`.gear-viewer-meta`、三宫格 `.gear-viewer-stat-grid`、槽位高度 ≥64px、选中态、卡片行）、简繁中文名（`太阳神头盔`/`太陽神頭盔`、`白素贞卡片`/`白素貞卡片`）、查表 90/96/60 条全部名称中文化、未知 itemId `999999` 与未知卡片 `4001` 的原始回退、查表请求失败的错误态与重试恢复、无 console/page error、快照命中不调用 `/api/inspect`。图鉴专项继续校验 10 类列表与详情、简繁 `name/nameS` 与 `desc/descS` 切换、390×844 无溢出与无外部请求。

实际玩家抽查（本地 mock/真实快照）：`0o弑o0` 10 个槽位、默认选中头饰上 `太阳神头盔`（#5022），`力量 +10`、`敏捷 +10`、`急速 +10%`、`护甲 +4`、`怪物互击 伤害 +17%`，两张 `白素贞卡片`（#4372）；切换到武器 `卡卡普剑` 再切回正常；390×844 无横向溢出。本地截图：

- `docs/qa/gear-drawer-desktop.png`
- `docs/qa/gear-drawer-mobile.png`
- `docs/qa/gear-drawer-desktop-detail.png`
- `docs/qa/gear-drawer-mobile-detail.png`

## 限制与说明

- 装备查看器只读展示官方字段与查表名称，不计算装备总分、不推算未返回的属性或隐藏数值。
- 官方未收录的 itemId/卡片/技能词缀保持原始值并标注，不猜测映射；官方名称表未覆盖的条目保留英文原文并标注。
- `data/profiles.json` 中 `reb`/`createdAt`/`exp`/`jobExp` 仍由官方被动广播缺失，继续显示“官方未返回”。
- 本功能不改变中继 Worker、不新增上游接口、不增加定时任务。

## 线上验收

- 线上地址：https://tihaowei.github.io/guofu-rank/ （`?player=0o%E5%BC%91o0` 深链直接打开该玩家抽屉）。
- 构建与图鉴静态数据：线上 `build.json` 为 `version=d9af7f0f61`、`relayBase=https://guofu-rank-relay.pages.dev`、`wiki.files=3420`、`wiki.bytes=26104285`、`wiki.sha256=d4dd313faa35b787adf4062897a3326d146dda93d7a09f3cd01e3a0129ec6f4a`、`wiki.gearLookup={equipment:90,cards:96,skills:60}`，与本地 `dist/build.json` 完全一致；`data/wiki/gear-lookup.json` 123,437 字节、SHA-256 `7fefcf603fe202eaa6eb7a6a65d7debf30e471263cda32da1c50841f9d3bd4bf`、90/96/60 条，内容与本地一致。18 个代表文件（`index.html`、`styles.css`、`app.js`、`i18n.js`、`wiki.html`、`wiki.css`、`wiki.js`、`config.js`、`favicon.svg`、`data/profiles.json`、`data/wiki/gear-lookup.json`、`equipment.json`、`cards.json`、`index.json`、`meta.json`、`items/5022.png`、`cards/4372.webp`、`cards/4372-sm.webp`）以 `HEAD` 校验 `Content-Length` 与本地一致，未重复下载大 JSON。
- `gh-pages` 对照：head `a737635ef3ba1f9fb1614e835b2b89036d8305ab`，tree `a8332b540a56b5804cec2599099b020105f3fc20`；远程 3,432 个 blob 与本地 3,431 个 dist 文件按 git blob SHA 全量比对，无缺失、无不一致，额外仅 `.nojekyll`（空 blob）。
- 浏览器主流程（桌面 1440×900）：榜单首页 HTTP 200、30 行、10 个分类、标题“实时榜单”与版本 `d9af7f0f61` 显示正常、无横向溢出、无 console/page error；`0o弑o0` 抽屉标题与 monogram `0`、副标题“只读 · 来自 GUOFU 官方详情接口”、10 个槽位按 `head_top/head_mid/head_low/armor/garment/weapon/shield/shoes/acc1/acc2` 展示，默认选中头饰上 `太阳神头盔`（#5022，英文 `Hat of the Sun God`），无“官方未提供繁中”，基础属性 0/0/4、5 条词缀 `力量 +10`、`敏捷 +10`、`急速 +10%`、`护甲 +4`、`怪物互击 伤害 +17%`，两张 `白素贞卡片`（#4372）缩略图与 `wiki.html#wiki/cards/4372` 链接、`wiki.html#wiki/equipment/5022` 图鉴链接（文案“在图鉴查看”）、原始装备数据折叠区完整；详情保留图标、名称、状态标签、三宫格基础属性与卡片行，槽位卡片高度 ≥64px；点击武器槽切换并切回正常；点击卡片名打开 `#wiki/cards/4372` 标签页显示“白素贞卡片”；无外部资源错误。
- 简繁/深浅色与持久化：关闭抽屉后在页头切换繁體与深色主题（抽屉打开时背景对模态 inert），重新打开深链后 Hant 文案为 `太陽神頭盔`、`總覽`、`裝備`、`基礎屬性`、`詞綴`、`白素貞卡片`、`怪物互擊 傷害 +17%`、`在圖鑑查看 ↗`、`唯讀 · 來自 GUOFU 官方詳情介面`；`reload()` 后简繁、主题与装备详情均保持；深色下 body 背景亮度 <80（计算样式阈值校验通过）。
- 移动端 390×844（DPR 2）：视口宽 390，`document`/`body`/装备查看器均无横向溢出，抽屉全屏贴合视口；10 槽位两列、卡片缩略图加载、槽位切换正常；简繁+深色重开深链后同样无溢出、文案正确。
- 图鉴回归：`wiki.html` HTTP 200，`官方资料图鉴` 标题、10 类入口、`40 条` 提示；`#wiki/equipment/5022` 标题 `太阳神头盔`、分类 `装备`、ID 含 5022、英文原文、字段行与配图加载、原始字段可展开；`#wiki/cards/4372` 标题 `白素贞卡片`、分类 `卡片`、字段行与配图加载；搜索 `初心者` 产生结果；无 console/page error。
- 线上截图：`docs/qa/live-gear-desktop.png`、`live-gear-desktop-detail.png`、`live-gear-desktop-hant-dark.png`、`live-gear-desktop-hant-dark-detail.png`、`live-gear-mobile.png`、`live-gear-mobile-detail.png`、`live-gear-mobile-hant-dark.png`、`live-gear-mobile-hant-dark-detail.png`、`live-gear-wiki-card.png`、`live-gear-wiki-equipment.png`。
- 结论：`LIVE_GEAR CHECKS=71 FAILS=0 STATUS=PASS`（`docs/qa/live-browser-visual.log`）。
