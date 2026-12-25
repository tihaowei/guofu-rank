# 验收记录：玩家详情抽屉信息层级重做与官方名称整合（2026-12-25）

## 目标与结论

本轮在不改变官方字段含义、不补造数据的前提下，重做玩家详情抽屉的信息层级：顶部吸顶分段导航（总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观）、合并玩家标题区与刷新行、总览三格关键数据、缺失字段折叠、原始数据始终可展开；装备页沿用并打磨 10 槽装备网格 + 选中详情结构；天赋页按官方天赋图鉴的职业与分支动态分组折叠。图鉴与查表名称继续优先使用 GUOFU 官方客户端内置繁体中文名称表（简体由官方 `zhcn.js` T2S 表转换），未覆盖条目保留原文并标注“官方未译/官方未譯”，不做机器翻译。上一轮验收（版本 `d9af7f0f61`、线上 71 项）见 `docs/qa/acceptance-2026-12-25-gear-viewer.md`。

- 生产构建版本：`0b15ac8a54`（`builtAt = 2026-12-25T02:08:46Z`）
- 构建命令：`python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev`
- 构建输出：`files=11 wikiFiles=3420 wikiBytes=26624056`（日志 `docs/qa/prod-build-v2.log`）；`dist/` 共 3,431 个文件、27,176,225 字节
- 线上发布：`gh-pages` commit `95864f2967f5c10118a94e94cdbbe78302abbf11`（tree `76293217426f885346708de5d3bf5cc8bb422140`，3,432 blobs）；`main` 发布提交 `256c098d2515cbc5f7e78774294a29491f529639`（tree `de7609b2250e03bf51b9f250a8f5cda9b16725bd`，3,555 blobs；源码、文档、QA 记录与 `data/wiki/`；其后仅补记本次发布哈希）
- 线上验收：116 项，失败 0；日志 `docs/qa/live-browser-visual.log`

## 数据

- `data/wiki/gear-lookup.json`：schemaVersion 2，643,208 字节，SHA-256 `783d76225680896dc1418a70ceccdef3b660944ce1a26c796a16ca4169a0cdcf`；`equipment` 90、`cards` 96、`skills` 60，并新增全部 `talents` 3,013 条（id/名称/英文名/职业/分支/分支简繁名）、`pets` 56 条（id/名称/英文名/图标）、`jobs` 40 条（id/名称/英文名）名称表。
- 名称策略：`scripts/update_wiki.py` 的 `extract_official_names()` 从官方 `soul_linker` 静态模块提取 2,343 条繁体中文名，`localized_pair()` 同时生成 `name`（官方繁体）与 `nameS`（官方转换表简体）；已有官方中文名的条目不重复转换。查表样本：装备 `5022` 为 `太陽神頭盔 / 太阳神头盔 / Hat of the Sun God`，卡片 `4372` 为 `白素貞卡片 / 白素贞卡片 / White Lady Card`，技能 `arrow_shower` 为 `箭雨`，宠物 `poporing` 为 `波波利 / Poporing`（该条 `nameS` 为 null，按 `nameS || name || en` 读取，属官方数据正常形态），职业 `thief` 为 `盜賊 / 盗贼`。
- 图鉴覆盖：equipment 842/846、cards 3,236/3,950、skills 296/297、items 1,084/1,137、monsters 383/384、maps 6/45、pets 56/56、jobs 40/40、talents 3,012/3,013、stages 3/97；未覆盖条目保留英文原文并标注，不机翻、不引第三方。
- `scripts/build_gear_lookup.py` 生成 schemaVersion 2 查表；`scripts/qa_site.py` 校验 schemaVersion、6 个 section 键、查询引用覆盖、名称中文化以及新增的 `gear.lookup_profile_sections`（天赋 3,013 / 宠物 56 / 职业 40、`thief.1.dagger`、`poporing`、`thief` 与无 `cid` 泄漏）。构建时对快照里引用但官方导出图鉴包缺失的宠物 `picky_acc` 输出提示并以原始 ID 回退，不改写快照、不猜测中文名。
- `dist/build.json`：`wiki.files = 3420`、`wiki.bytes = 26624056`、`wiki.sha256 = 7efcd10e83e22e5d2b31f9be479a598d98957a4e970ca13c18f146979ef7a429`、`wiki.gearLookup = {equipment: 90, cards: 96, skills: 60}`、`indexCount = 9865`、`files` 清单 10 项；图鉴本体仍为 10 类 9,865 条。

## 实现

- `src/index.html`：抽屉头部改为 `.drawer-head-main`（monogram + 标题区 + 圆形关闭按钮）与 `.drawer-meta`（更新时间 + 刷新按钮）合并；移除旧 `.drawer-toolbar` 与 kicker；新增吸顶分段导航容器 `#drawerTabsWrap > #drawerTabs[role=tablist]`，正文 `#drawerBody` 由 JS 渲染单页内容。
- `src/app.js`：新增 `DRAWER_TABS`、分段导航与页面渲染（`#drawer-page-*`、`role=tabpanel`）、`showDrawerTab()` 与键盘（←/→/Home/End）切页；按 tab 记录 `state.drawer.scrollTops` 保留滚动位置，打开/关闭时复位；总览渲染三格关键数据（等级 / 职业等级 / Gearscore）与基础信息；缺失字段统一折叠为 `details.fold`（“官方未返回 N 项”“官方原始数据”）；装备页使用 `.drawer-gear-grid` 与 `.detail-card`（三列基础属性格、两列词缀、带缩略图的卡片行与图鉴链接）；天赋页按 `jobId + branch` 动态分组为 4 组（默认仅首组展开，原始 ID 留在原始数据）；宠物页为 `.pet-card` + 有值战绩与折叠缺失；外观页不直接展开 `look.equip`，原始 JSON 保留。查表加载由 `data/wiki/gear-lookup.json` 提供 schemaVersion 2 的名称表；未知 ID、查表失败与重试路径保留。
- `src/styles.css`：新增抽屉 v2 的 scoped 样式（头部 monogram 36–40px、meta 行、吸顶 tablist、`.metric-card`、`.drawer-page`、`.fold`、`.detail-card`、`.base-grid`/`.base-cell`、`.affix-row`、`.card-row`、`.talent-group`、`.pet-card`、`.notice` 等）；原有抽屉/装备样式保留在文件前部但被 v2 规则覆盖。浅色/深色/繁體/简体与 390×844/320 小屏无横向溢出；首屏在 1440×1000 桌面单页适配；仅功能性过渡，`prefers-reduced-motion: reduce` 全局停用动画。补充 `--tag-ink` 使缺失标签在浅色主题达到 4.5:1 对比度。
- `src/i18n.js`：简繁同步新增 `drawer.tabsLabel`、`drawer.keyData`、`drawer.basicInfo`、`drawer.missingCount`、`drawer.rawData`、`drawer.gearSection`、`drawer.gearRaw`、`drawer.cardWiki`、`drawer.lookupLoading`、`drawer.lookupError`、`talent.summaryRest`、`talent.groupedBy`、`talent.groupItems`、`talent.unknownGroup`、`talent.extra`、`pet.tag`、`pet.recordsTitle`、`appearance.baseTitle` 等；`wiki.notPublished` 为“官方未译/官方未譯”。
- 渲染安全：所有动态文本仍走 `textContent` / `h()`；不使用 `innerHTML`；原始数据折叠保持只读；图鉴链接使用同源相对路径；不新增上游请求、定时轮询或历史存储。

## 本地验收

| 检查 | 结果 | 日志 |
| --- | --- | --- |
| 生产构建 | `BUILD OK version=0b15ac8a54 files=11 wikiFiles=3420 wikiBytes=26624056` | `docs/qa/prod-build-v2.log` |
| 静态站点 `qa_site.py`（开发/生产） | `QA_SITE CHECKS=64 FAILS=0` | `docs/qa/site-qa-dev-v2.log`、`docs/qa/site-qa-prod-v2.log` |
| 浏览器全量 `qa_browser.py --node <node>` | `BROWSER_QA CHECKS=175 FAILS=0` | `docs/qa/browser-qa-v2.log` |
| 图鉴专项 `qa_wiki_browser.py` | `WIKI_BROWSER CHECKS=222 FAILS=0` | `docs/qa/wiki-browser-qa-v2.log` |
| Worker 单测 | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-tests-v2.log` |
| 本地中继契约 | `QA_RELAY CHECKS=21 FAILS=0` | `docs/qa/relay-qa-v2.log` |
| 语法检查 | Python `py_compile`、`node --check`、`node --input-type=module --check` 全部通过 | 见执行记录 |

浏览器覆盖新增/更新：六个 tab 切换并保留各页滚动位置、键盘切换、总览三格关键数据与“官方未返回 N 项”折叠、原始数据折叠、装备 10 槽与 `.detail-card`（默认 #1502 与选中武器 #1501 的槽位切换、三列基础属性、两列词缀、卡片行）、天赋 4 组（5/11/17/21，仅首组展开、展开第二组）、素质 6 格、宠物官方名/英文/图标与战绩、外观 4 行、缺失折叠、未知 itemId `999999` 与未知卡片 `4001` 回退、查表失败重试恢复、Hant 文案与简繁/深浅色持久化、响应式 1440/1024/768/390/320 无横向溢出。图鉴专项继续覆盖 10 类列表与详情、简繁 `name/nameS`、搜索/深链/原始字段、390×844 与无外部请求。

实际快照 `0o弑o0`（`data/profiles.json`，`capturedAt = 2026-12-24T10:27:25.215Z`）：10 槽位为 `太阳神头盔/天使翅膀耳饰/小丑鼻子/那迦鳞片铠甲/摩菲斯披肩/卡卡普剑/卡卡普剑/海滩鞋/火忍西怒毕的腰带×2`；默认头饰上 #5022：精炼 4、品质传说、星级 10、物品等级 99、阶级 10；基础属性物理攻击 0 / 魔法攻击 0 / 物理防御 4；词缀 `力量 +10`、`敏捷 +10`、`急速 +10%`、`护甲 +4`、`怪物互击 伤害 +17%`；卡片两张 `白素贞卡片` #4372；天赋分组 `盗贼·战斗 5 / 盗贼·暗影 11 / 刺客·暗影 17 / 十字斩首者·回旋刃舞 21`，合计 54 条；宠物 `波波利 / Poporing`，战绩 21/489/379,977,903/2,672/1,951/24；外观基础 4 项、未返回 1 项；总览未返回 4 项。全部为官方快照原值。

当前本地截图（`docs/qa/`）：`gear-drawer-desktop.png`、`gear-drawer-desktop-detail.png`、`gear-drawer-desktop-talents.png`、`gear-drawer-desktop-hant-dark-detail.png`、`gear-drawer-mobile.png`、`gear-drawer-mobile-detail.png`、`gear-drawer-mobile-hant-dark-detail.png`。

## 限制与说明

- 玩家详情仍只读展示官方快照/中继实际返回的字段；官方未返回的字段折叠后仍逐项写明“官方未返回”，不推测、不补造。
- 已知字段位置与含义沿用官方 `/api/inspect`；`nameS` 为空但已有官方中文名（如 `箭雨`、`波波利`）时按 `nameS || name || en` 读取，不视为数据缺失。
- 官方名称表未覆盖的条目保留英文原文并在图鉴标注“官方未译/官方未譯”；不机翻、不引入第三方名称。
- 本轮只改玩家详情抽屉与配套查表/名称表，不修改榜单首页与图鉴页面的布局；不改变中继 Worker、上游接口、15 秒缓存与 30 秒无轮询等既有约束；`features.history` 仍为 false。
- 构建时快照宠物 `picky_acc` 不在官方导出图鉴包中，回退原始 ID；不补造名称。

## 线上验收

- 线上地址：https://tihaowei.github.io/guofu-rank/ （`?player=0o%E5%BC%91o0` 深链直接打开该玩家抽屉）。
- 构建与静态数据：线上 `build.json` 的 `version=0b15ac8a54`、`builtAt=2026-12-25T02:08:46Z`、`relayBase=https://guofu-rank-relay.pages.dev`、`wiki.files=3420`、`wiki.bytes=26624056`、`wiki.sha256=7efcd10e83e22e5d2b31f9be479a598d98957a4e970ca13c18f146979ef7a429`、`wiki.gearLookup={90,96,60}`、`indexCount=9865` 与本地一致。线上 `data/wiki/gear-lookup.json` 为 643,208 字节、SHA-256 `783d76225680896dc1418a70ceccdef3b660944ce1a26c796a16ca4169a0cdcf`、schemaVersion 2，6 个 section 计数 90/96/60/3013/56/40，名称样本（5022/4372/arrow_shower/poporing/thief）校验通过。
- 静态文件：动态读取 `build.files` 全部 10 个顶层文件 HEAD `Content-Length` 与本地一致；额外 12 个数据文件（`profiles.json`、`gear-lookup.json` 及图鉴 JSON/资源）HEAD 长度一致；未重复下载大 JSON。
- `gh-pages` 对照：head `95864f2967f5c10118a94e94cdbbe78302abbf11`、tree `76293217426f885346708de5d3bf5cc8bb422140`；本地部署脚本报告新增 8 个 blob、校验通过；远程 3,432 个 blob 与本地 3,431 个 `dist` 文件及空 `.nojekyll` 按 git blob SHA 全量一致（部署阶段 `verify` 校验 missing=0 extra=0 mismatch=0）。
- 浏览器主流程（桌面 1440×1000）：首页 30 行、10 个分类、标题“实时榜单”、版本 `0b15ac8a54`、无横向溢出；`0o弑o0` 抽屉默认总览，标题、monogram `0`、副标题“只读 · 来自 GUOFU 官方详情接口”、更新时间 `2026-12-24 18:27:25`、6 个 tab、3 格关键数据 `99 / 70 / 8,566`、职业盗贼/进阶职业十字斩首者、4 项官方未返回折叠与原始数据折叠；装备页 10 槽、默认头饰上 `太阳神头盔` / `Hat of the Sun God` / `#5022`、精炼 4/品质传说/星级 10/物品等级 99/阶级 10、基础属性 0/0/4、5 条词缀、两张 `白素贞卡片` #4372、`wiki.html#wiki/cards/4372` 与 `wiki.html#wiki/equipment/5022` 链接、第 3 章状态与原始装备折叠；切到武器槽显示 `卡卡普剑` 再切回正常；天赋页 4 组标题与 54 条、首组展开与第二组可展开；素质 6 格；宠物 `波波利` / `Poporing` 与 6 条战绩、3 项未返回；外观 4 行、1 项未返回；键盘 ←/→/Home/End 可切页。
- 简繁/深浅色与持久化：关闭抽屉后切到繁體与深色（抽屉模态期间背景 `inert`），重开深链检查 `太陽神頭盔`、`總覽`、`裝備`、`基礎屬性`、`詞綴`、`白素貞卡片`、`怪物互擊 傷害 +17%`、`在圖鑑查看` 等 Hant 文案、`html[data-theme=dark]` 与 localStorage 持久化；刷新后保持；无 console error、pageerror、4xx/5xx 或失败请求。
- 移动端 390×844（DPR 2）：全屏抽屉、6 个 tab 全部可见、3 格关键数据、装备 10 槽两列、触控高度 ≥44px、无横向溢出；装备详情、天赋 4 组、深色繁體重开均正常。
- 图鉴回归：首页标题“官方资料图鉴”（Hant“官方資料圖鑑”）、10 个分类入口、`#wiki/equipment/5022` 标题 `太阳神头盔`（Hant 为 `太陽神頭盔`）与原始字段折叠、`#wiki/cards/4372` 标题 `白素贞卡片`（Hant 为 `白素貞卡片`），无错误。
- 线上截图（`docs/qa/`）：`live-gear-desktop.png`、`live-gear-desktop-detail.png`、`live-gear-desktop-talents.png`、`live-gear-desktop-hant-dark.png`、`live-gear-desktop-hant-dark-detail.png`、`live-gear-mobile.png`、`live-gear-mobile-detail.png`、`live-gear-mobile-talents.png`、`live-gear-mobile-hant-dark.png`、`live-gear-mobile-hant-dark-detail.png`、`live-gear-wiki-card.png`、`live-gear-wiki-equipment.png`。
- 结论：`LIVE_GEAR CHECKS=116 FAILS=0 STATUS=PASS`（`docs/qa/live-browser-visual.log`：console_errors=0、page_errors=0、bad_responses=0、failed_requests=0、aborted=0）。
