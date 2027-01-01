# 2026-12-25 全站严格审查与重设计验收

- 范围：`m01958` 全站严格审查 + P0/P1/P2 重设计；`m02024` 九个问题全部按推荐口径确认并实施。
- 上游数据版本：`2026-12-23T13:54:56.687Z`（官方 wiki pack，`wiki-source-version` 不变）。
- 生产构建：`version=c5fb720780`，`builtAt=2026-12-25T05:20:34Z`，`relayBase=https://guofu-rank-relay.pages.dev`，`wikiFiles=3421`，`wikiBytes=28442353`，wiki 产物 SHA-256 `37d00fdad8ce4ead1aeedf3d72e5aad16a3d5bf0f821bed992b651da6ee8cceb`。
- gh-pages 发布：commit `0d9e5f01b6ed95cac9b9eda50e266711e9000ae0`，tree `96ceccb1b59dd8fc7b7e0141683e3803912553be`（3433 blobs：dist 3432 文件 + 空 `.nojekyll`）；线上 `build.json` 已匹配 `version=c5fb720780`（Pages builtAt `2026-12-25T05:20:34Z`）。
- 历史验收文档保留：`acceptance-2026-12-25-effects.md` 及更早记录不覆盖。

## 1. 需求与决策

1. **一屏一主任务**：玩家详情按“总览 / 装备 / 卡牌 / 技能 / 天赋 / 宠物 / 原始数据”分段；图鉴列表与详情主信息先呈现，原始字段折叠。
2. **统一表面**：浅色仅 `#f5f5f7`（页面底）/ `#ffffff`（内容面）/ `#fbfbfd`（次级面）；深色 `#000000` / `#1d1d1f` / `#151517`（CSS 实际令牌）；仅 1px 浅灰分隔，取消堆叠卡片、胶囊标签与多余阴影。
3. **苹果蓝唯一强调色**：浅色 `#0071e3`、深色 `#2997ff`；绿色仅用于服务器状态点。
4. **移动端**：390px 一行主任务；页头单行 sticky（品牌 / 榜单图鉴 / 筛选 / 更多）；筛选与“更多”底栏；语言、主题、刷新收进“更多”面板。
5. **抽屉与深链**：`?player&tab&slot` 深链可复现视图；抽屉打开、分段切换、槽位切换写入历史；关闭/后退恢复焦点；`ESC` 关闭；未知玩家页内显示“未找到”；支持复制链接（含 clipboard fallback）。
6. **图鉴聚合**：官方资料与“本服玩家正在使用”分区；后者离线聚合 27 份玩家快照，标注“来自本服快照（27 名玩家）”，展示去重玩家数、使用次数与玩家名，不新增接口负担。
7. **搜索、筛选与滚动**：榜单筛选写入 URL；图鉴分类/搜索词/排序写入 hash；`/` 与 `Cmd/Ctrl+K` 聚焦搜索，`Esc` 清空、再次离开；列表滚动位置通过 history state/sessionStorage 恢复。
8. **数据新鲜度**：榜单与图鉴头部显示“数据时间 + 手动刷新”；刷新仅更新对应数据区，保留当前玩家/分段/槽位、图鉴条目/搜索词/筛选与滚动。
9. **官方字段**：官方未返回的字段统一灰字“官方未返回”，不推断补值；官方公式计算的基础属性、词缀格式化与聚合数据均明确标注来源/公式。
10. **官方数据补齐**：卡片 3950 条全有官方 `effects`；装备 58 条有 `effects`、756 条有 12 阶 `tierEffects`、445 条有 `wtypeName`；卡牌变体按 raw id 优先、4 位 fallback；`5004372` 强化效果与 `4372` 基础效果分别正确；`5022` 防御 37.8/12 阶；`13002` 攻击 134、短剑/短劍；`cardSlots` 仅保留在原始 JSON，不占主界面。
11. **无渐变 / 玻璃拟态 / 悬浮阴影**；抽屉 0.28s、分段 0.16s 缓出，遵守 `prefers-reduced-motion`；桌面/移动/深浅色/简繁均无横溢。
12. `gear-lookup.json` `schemaVersion=3`：equipment=90、cards=258、skills=60、talents=3013、pets=56、jobs=40；`build_local_usage.py` 离线生成 `data/wiki/local-usage.json`，不改官方 wiki pack。

## 2. 本地验证

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| 语法 | `python -m py_compile scripts/*.py` + `node --check src/app.js src/i18n.js src/wiki.js` | 全部通过 | 本文件 |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=c5fb720780`，wikiFiles=3421 | `docs/qa/prod-build-redesign.log` |
| 站点静态契约（生产 dist） | `python scripts/qa_site.py` | `QA_SITE CHECKS=68 FAILS=0` | `docs/qa/prod-qa-site-redesign.log` |
| Worker | `node --test worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-test-redesign.log` |
| 图鉴浏览器 | `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` | `WIKI_BROWSER CHECKS=250 FAILS=0` | `docs/qa/local-wiki-browser-redesign.log` |
| 榜单/详情浏览器（生产 dist，本地服务，跳过依赖 dev relay 的 live 段） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe> --skip-live` | `BROWSER_QA CHECKS=152 FAILS=0`（含新增 `drawer.deeplink_honors_tab_and_slot` 回归） | `docs/qa/local-browser-redesign.log` |
| 榜单/详情浏览器（dev 完整基线） | 本地 dev 静态 8000 + relay 8787，`python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe>` | `CHECKS=178 FAILS=0` | 交接基线 |
| dev 站点契约 | `python scripts/qa_site.py --dev --allow-local` | 67/68，唯一失败为 `config.relay_transport`（dev relayBase 本地 vs 生产断言），生产模式通过 | 交接基线 |

图鉴专项覆盖：250 项，含 10 类列表与详情、跨类关联、搜索/深链/原始字段、键盘与焦点、简繁/深浅色、390×844 无溢出、无 404/error/外部请求、装备官方基础属性/说明/静态效果/12 阶阶级效果、卡片官方效果与合成部位中文、本服聚合、数据时间与分区刷新、`/` 与 `Ctrl/Cmd+K` 快捷键、筛选写 URL 与返回恢复、加载更多后的滚动恢复。

截图（本地 QA 产出，位于 `docs/qa/`）：`wiki-shots/*.png`（桌面/移动、浅色/深色、简繁、列表/详情、原始字段、空态等）、`wiki-shots/after-*` 交互后状态；榜单/详情本地截图见 `browser-*.png`（旧名保留）。

## 3. 生产发布

- 方式：GitHub REST API + `urllib`，token 由 `RORank/app/_load_token.py` 读取且不输出。
- gh-pages：仅上传变更 blob；POST **完整显式文件树**（3421 wiki 文件 + 顶层 index/build/app/i18n/css/config 等 + 空 `.nojekyll`），GET 新 tree 校验完整路径与 SHA 后创建单父提交并 force 更新 `refs/heads/gh-pages`。
- main：保留现有 main 文件，合入本轮 dist 之外的源码/文档/QA 更新，删除仅限本地已不存在的文件；同样完整显式树校验后提交。
- 上线等待：轮询 `https://tihaowei.github.io/guofu-rank/build.json`，待 `version=c5fb720780`（实测约 21 秒，Pages builtAt `2026-12-25T05:20:34Z`）。
- 发布说明：首次 gh-pages 发布 `00fbd8a800`（commit `ea765f5a58`）后，线上深链验收发现抽屉加载阶段把 `tab` 重置为总览；已修复 `src/app.js` 并在 `scripts/qa_browser.py` 增加 `drawer.deeplink_honors_tab_and_slot` 回归断言，随后以 `c5fb720780` 重新构建并发布（gh-pages `0d9e5f01b6`）。旧版本提交仅作历史，不再对外提供。

## 4. 线上验收

- 线上 URL：`https://tihaowei.github.io/guofu-rank/`；生产 relay：`https://guofu-rank-relay.pages.dev`。
- `python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev`：`LIVE_EFFECTS CHECKS=80 FAILS=0 STATUS=PASS`；`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0`，实际请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`。日志：`docs/qa/live-redesign-browser.log`。
- 覆盖：`build.json` 版本与本地一致、`relayBase` 为生产中转、`gear-lookup.json` schemaVersion 3 与分区计数、卡片 `5004372` 繁体/简体官方效果、装备 `5022` 12 阶 `tierEffects` 与 `13002` 武器类型、真实玩家 `0o弑o0` 首页/装备/简繁深色/深链、图鉴装备与卡片在浅色/深色/简体/繁体/移动端 390×844 下无横溢、`cardSlots` 不占主界面、原始 `raw` 保留、本服使用聚合、数据时间与分区刷新、移动端“更多”面板。
- 线上截图（`docs/qa/`）：
  - 重设计：`live-redesign-deeplink.png`（真实玩家 `0o弑o0` 装备深链）、`live-redesign-mobile-more.png`（移动端“更多”面板）、`live-redesign-wiki-metabar-local-usage.png`（图鉴数据时间/本服聚合）。
  - 官方资料：`live-effects-board-desktop.png`、`live-effects-board-hant-dark.png`、`live-effects-wiki-equipment-5022.png`、`live-effects-wiki-equipment-13002.png`、`live-effects-wiki-card-5004372.png`、`live-effects-wiki-hant-dark.png`、`live-effects-mobile-board.png`、`live-effects-mobile-equipment.png`、`live-effects-mobile-card.png`。
- 线上验收通过后，main 以完整显式树更新文档、脚本、QA 日志与截图；发布提交与回填记录见第 5 节。

## 5. 提交与回填记录

- gh-pages：commit `0d9e5f01b6ed95cac9b9eda50e266711e9000ae0`，tree `96ceccb1b59dd8fc7b7e0141683e3803912553be`（3433 blobs，单父提交，force 更新 `refs/heads/gh-pages`）。
- main 发布提交：`5208e632c71b0b05fc7fa7475429ec41fc66142d`，tree `5dc81d9cfdc7c4dfe21a10150d4462664f546112`（3589 blobs：保留既有文件，上传 22 个变更 blob，0 删除；父 `6c21d233c72c25ae338e16664e8bc3a559baa535`）。
- `build.json` 版本：`c5fb720780`（线上与本地 `dist/build.json` 一致）。

## 6. 2026-12-25 后续修复（官方数据版本 `20261225H`，生产版本 `83f87a522e`）

### 6.1 范围与变更

- 数据：重跑官方 wiki 抽取，数据版本升至 `20261225H`，图鉴 9,952 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 846 / 道具 1,211 / 卡片 3,950 / 怪物 384 / 关卡 97 / 地图 58 / 宠物 56），`gear-lookup.json` 861,349 字节（schemaVersion 3：装备 90 / 卡片 258 / 技能 60 / 天赋 3,013 / 宠物 56 / 职业 40），`local-usage.json` 81,818 字节（27 名玩家快照；榜单快照未变，仍为 2026-12-24 的 27 名玩家）。`data/wiki/` 3,656 个文件、32,946,068 字节。
- 官方说明清洗：`<NAVI>Almond J<INFO>izlude,108,139,0,100,0,0</INFO></NAVI>` 在抽取阶段转为 `Almond J (izlude 108,139)`，UI 不再出现原始标记。官方说明为英文（允许夹杂极少量中文，如 `13002` 的 `二章T6／T7／T8`）时，详情显示“官方仅提供英文说明，以下保留原文。”；`textIsEnglish` 判定为：无 CJK 即英文，有 CJK 时拉丁字符数 > 0 且 `cjk * 10 < latin`。
- 移动端页头：`header-nav` 在 ≤720px 恢复显示，单行页头为“品牌 + 榜单/图鉴 + 操作”（榜单页：筛选/更多；图鉴页：更多）；隐藏品牌副标，≤360px 隐藏品牌标记并收紧间距，320px 不溢出；“更多”面板里的主题选择与桌面主题选择同步。
- 文档：README / DESIGN / PRODUCT / docs/WIKI.md / docs/API.md 同步本轮数据版本、计数、移动端页头、NAVI 清洗、英文说明提示与 QA 数字。

### 6.2 本地验证

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| 语法 | `python -m py_compile scripts/*.py` + `node --check src/app.js src/i18n.js src/wiki.js` | 全部通过 | 本文件 |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `version=83f87a522e`，`builtAt=2026-12-25T06:11:14Z`，wikiFiles=3656，wikiBytes=32946068，indexCount=9952 | `docs/qa/prod-build-2026-12-25-fixes.log` |
| 站点静态契约（生产 dist） | `python scripts/qa_site.py` | `QA_SITE CHECKS=68 FAILS=0` | `docs/qa/prod-site-qa-2026-12-25-fixes.log` |
| Worker | `node --test worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-test-2026-12-25-fixes.log` |
| 图鉴浏览器（本地生产 dist 8000） | `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` | `CHECK=254 FAIL=0` | `docs/qa/local-wiki-browser-2026-12-25-fixes.log` |
| 榜单/详情浏览器（本地生产 dist，跳过 live） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe> --skip-live` | `BROWSER_QA CHECKS=155 FAILS=0` | `docs/qa/local-browser-2026-12-25-fixes.log` |
| 榜单/详情浏览器（dev 完整基线） | 本地 dev 静态 8000 + relay 8787，`python scripts/qa_browser.py --node <node.exe>` | `BROWSER_QA CHECKS=182 FAILS=0`（新增移动端目标、更多主题同步、英文说明等断言） | 交接与本地基线 |
| 本地生产 dist 上线预检 | `python scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev` | `LIVE_EFFECTS CHECKS=87 FAILS=0 STATUS=PASS` | `docs/qa/local-live-effects-2026-12-25-fixes.log` |

- 抓取重试：交接凭据为占位符，`capture_ws_profiles.mjs` 连接返回 401，未更新玩家快照；既有 27 名玩家快照保留。
- 新增断言：移动端页头“榜单/图鉴”可点且不溢出（320/390）、“更多”主题与桌面同步、图鉴装备 `5022` / `13002` 官方说明无 `<NAVI>`、`13002` 英文说明提示、卡片/装备官方字段与移动端布局。

### 6.3 生产发布与线上验收

- gh-pages：commit `97a6c4f5e1b1f278c14ae8e21e39f0e12710c855`，父 `0d9e5f01b6ed95cac9b9eda50e266711e9000ae0`，tree `4573978e3383f2b591265f3d29796d6ef510797b`，3,668 blobs（dist 3,667 文件 + 空 `.nojekyll`），变更 248 blob、0 删除；完整显式树，GET tree 校验通过。部署日志 `docs/qa/deploy-ghpages-2026-12-25-fixes.log`。
- 上线等待：轮询 `https://tihaowei.github.io/guofu-rank/build.json`，第 9 次匹配 `version=83f87a522e`。
- 线上验收：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev` → `LIVE_EFFECTS CHECKS=87 FAILS=0 STATUS=PASS`，`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`。日志 `docs/qa/live-fixes-browser.log`。
- 线上截图（`docs/qa/live-fixes-shots/`）：`live-effects-board-desktop.png`、`live-effects-board-hant-dark.png`、`live-redesign-deeplink.png`、`live-redesign-wiki-metabar-local-usage.png`、`live-effects-wiki-equipment-5022.png`、`live-effects-wiki-equipment-13002.png`、`live-effects-wiki-card-5004372.png`、`live-effects-wiki-hant-dark.png`、`live-redesign-mobile-more.png`、`live-effects-mobile-board.png`、`live-effects-mobile-equipment.png`、`live-effects-mobile-card.png`。
- 线上验收覆盖：`build.json` 版本、`gear-lookup.json` schema 3 计数、卡片 `5004372` 官方效果、装备 `5022`/`13002` 计算基础属性与 12 阶效果、`<NAVI>` 清洗与英文说明提示、真实玩家 `0o弑o0` 抽屉深链与简繁/深色、图鉴本服聚合与数据时间、移动端 390×844 页头主导航和“更多”面板、无 console/page error。

### 6.4 提交与回填记录

- gh-pages：commit `97a6c4f5e1b1f278c14ae8e21e39f0e12710c855`，tree `4573978e3383f2b591265f3d29796d6ef510797b`（3,668 blobs，单父 `0d9e5f01b6ed95cac9b9eda50e266711e9000ae0`，force 更新 `refs/heads/gh-pages`）。
- main 发布提交：`667d290d7c0ecddaf4be3ff7b7c16cfb3d43783d`，tree `7220cbc8e4b434cd77cd7fc51e6d6bd967ddd4df`（3,845 blobs，上传 277 个变更 blob，0 删除；父 `beefc170db33dda6b8164c8e92746c2328528a00`；完整显式树校验通过；日志 `docs/qa/deploy-main-2026-12-25-fixes.log`）。
- main 回填提交：`11f8ae1aff3e3f1684e16bcc261bf5d8dedf7b92`，tree `cef565bd2bbda571d1a48c3661206a8f8dbdc948`（3,845 blobs，2 个变更：验收文档回填与发布日志；父 `667d290d7c0ecddaf4be3ff7b7c16cfb3d43783d`；日志 `docs/qa/deploy-main-backfill-2026-12-25-fixes.log`）。
- `build.json` 版本：`83f87a522e`（线上与本地 `dist/build.json` 一致）。

## 7. 2026-12-25 全量中文译注（官方数据版本 `20261225H`，生产版本 `86646b642c`）

### 7.1 范围与数据结构

- 全部带说明记录 2,181 条（装备 836 / 道具 1,001 / 卡片 344），去重后 984 条唯一官方英文说明；`desc` 为空的 4,045 条记录不造说明。
- 每条记录新增 `descZh`（繁体）与 `descZhS`（简体）；官方 `desc`/`descS` 原文保持不变。`gear-lookup.json` 的 equipment（90）与 cards（258）同步携带译文字段。
- 可审查源文件 `data/wiki/desc-zh-source.json`：`schemaVersion:1`、`note`、`allowedLatin`（`MVP`/`Boundless`/`THUNDER`/`Scatleton`）、`texts`（984 条，官方英文全文 → `{zhS, zhT}`）、`overrides`（`cat:id` 覆盖，当前 0 条）。简体为人工意译（规则模板 + 逐行人工），繁体由 OpenCC `s2t` 转换后固化。
- 合并脚本 `scripts/build_desc_zh.py` 由 `scripts/update_wiki.py` 每次抽取后自动调用，并支持 `update_wiki.py --reindex-only` 重跑合并、索引与 gear-lookup；校验缺译、英文残留、行结构与字段一致性。

### 7.2 界面与搜索

- 中文界面：有译注时正文显示 `descZhS`（简体）或 `descZh`（繁体），标注“非官方中文译注 · 官方原文为英文”，官方英文原文放入默认收起的 `<details>`，标题“英文原文（官方）”，逐字保留换行/下划线/`Signature ★`；缺译时显示“本站暂无中文译注”并直接展示英文；官方中文说明不挂非官方标注；空说明仍“官方未提供说明”；原始字段面板标题为“原始字段（含非官方译注）”，完整展示 `desc`/`descS`/`descZh`/`descZhS`。装备抽屉与图鉴详情共用同一套结构。
- `index.json` 的 `search` 纳入官方 `desc` 与 `descZh`/`descZhS` 各前 240 字符（例如 13002 可被“尼芙菲姆郊外”命中）。

### 7.3 本地验证

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| 语法 | `python -m py_compile scripts/*.py` + `node --check src/app.js src/i18n.js src/wiki.js` | 全部通过 | — |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `version=86646b642c`，`builtAt=2026-12-25T07:46:36Z`，wikiFiles=3657，wikiBytes=36128725，indexCount=9952，dist 3,668 文件 | `docs/qa/prod-build-2026-12-25-desc-zh.log` |
| 站点静态契约（生产 dist） | `python scripts/qa_site.py` | `QA_SITE CHECKS=68 FAILS=0` | — |
| Worker | `node --test worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | — |
| 图鉴浏览器（本地 dist） | `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` | `WIKI_BROWSER CHECKS=265 FAILS=0` | `docs/qa/local-wiki-browser-2026-12-25-desc-zh.log` |
| 榜单/详情浏览器（本地 dist，跳过 live 与上游 429 探测） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe> --skip-live --skip-real-429` | `BROWSER_QA CHECKS=154 FAILS=0` | `docs/qa/local-browser-2026-12-25-desc-zh.log` |
| 上线预检脚本（本地 dist + 生产 relay） | `python scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/local-desc-zh-shots` | `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（0 console/page error、0 坏响应、0 失败请求） | `docs/qa/local-live-effects-2026-12-25-desc-zh.log`，截图 `docs/qa/local-desc-zh-shots/` |

- 新增断言：`qa_wiki_browser.py` 265 项——13002 中文译注正文（“尼芙菲姆郊外”“专属属性 ★”）/非官方标注/默认收起“英文原文（官方）”/展开后官方原文逐字校验/译注正文无英文残留、“原始字段（含非官方译注）”含 `desc`/`descZh`/`descZhS`、5022 空说明无折叠区、缺译兜底（“本站暂无中文译注”+英文直显+无折叠区）、官方中文说明不挂非官方标注、中文译注关键词搜索命中、简繁译文切换、移动端译注不溢出。`qa_browser.py` 新增装备抽屉 13002 译注/折叠/标注与 5022 空说明断言（共 154 项，含既有基线）。
- 上游故障说明：发布前后一度探测官方榜单上游 `http://45.207.215.237.sslip.io:3002/api/rank...` 持续返回 HTTP 500，生产中继随之返回 502，`wait_fresh`（等 `#statusDot.is-fresh`）因此超时；随后上游恢复（`cat=power`/`cat=level` 200，108 名玩家、57 stages），本地与线上 `qa_live_effects.py` 均以 94 项全过重跑并覆盖日志（`FAILS=0 STATUS=PASS`）。

### 7.4 生产发布与线上验收

- gh-pages 发布：commit `678039d6417d72d0df5b932d3f44710ae1943481`，tree `3b7eee9ddaf88c2c5dc1fd16f967f7ed6e3a377f`（3,669 blobs，含空 `.nojekyll`；完整显式树校验通过；单父 `97a6c4f5e1b1f278c14ae8e21e39f0e12710c855`，force 更新 `refs/heads/gh-pages`；上传 14 个变更 blob、0 删除：`app.js`、`build.json`、`cards.json`、`equipment.json`、`items.json`、`gear-lookup.json`、`index.json`、`desc-zh-source.json`、`i18n.js`、`index.html`、`styles.css`、`wiki.css`、`wiki.html`、`wiki.js`；日志 `docs/qa/deploy-ghpages-2026-12-25-desc-zh.log`）。
- `https://tihaowei.github.io/guofu-rank/build.json` 第 4 次轮询匹配本轮版本 `86646b642c`；线上 `build.json`/`wiki.html`/`wiki.js`/`wiki.css`/`app.js`/`i18n.js`/`styles.css`/`index.html`/`index.json`/`gear-lookup.json`/`meta.json`/`desc-zh-source.json` 与本地 `dist` 字节（sha256）一致。
- 线上图鉴浏览器专项：`python scripts/qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` → `WIKI_BROWSER CHECKS=265 FAILS=0`，日志 `docs/qa/live-wiki-browser-2026-12-25-desc-zh.log`。
- 线上效果/译注回归：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-desc-zh-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），日志 `docs/qa/live-desc-zh.log`，截图 `docs/qa/live-desc-zh-shots/`。
- 线上译注专项验收（35 项全过，`LIVE_DESC_ZH CHECKS=35 PASS=35 FAIL=0`，日志 `docs/qa/live-desc-zh.log`、`docs/qa/live-desc-zh-browser.log`，截图 `docs/qa/live-desc-zh-shots/`）：
  - 装备 `13002` 图鉴：简体正文以“卡卡普剑：第2章装备（尼芙菲姆郊外）。”开头、含“专属属性 ★”，标注“非官方中文译注 · 官方原文为英文”；“英文原文（官方）”`<details>` 默认收起，展开后与官方 `desc` 逐字一致；繁体正文“卡卡普劍：第2章裝備（尼芙菲姆郊外）。”、标注“非官方中文譯註 · 官方原文為英文”；深色主题与 390 宽移动端无溢出。
  - 装备 `5022` 图鉴：空说明显示“官方未提供说明”，无译注正文、无英文折叠区。
  - 卡片 `4001`（波利卡片）：简体正文以“幸运 +2\n完全闪避 +1”开头、繁体以“幸運 +2”开头；卡片 `5004372` 官方无说明，按空说明口径显示。
  - 原始字段面板标题“原始字段（含非官方译注）”，展开后完整含 `desc`/`descS`/`descZh`/`descZhS`。
  - 深链、`/` 与 `Ctrl/Cmd+K` 搜索、中文译注关键词（如“尼芙菲姆郊外”）命中、简繁切换、深色主题、移动端无溢出；线上 0 pageerror / console error / 坏响应。
  - 截图：`docs/qa/live-desc-zh-shots/live-wiki-equipment-13002.png`、`live-wiki-equipment-5022.png`、`live-wiki-card-4001.png`、`live-wiki-card-5004372.png`、`live-wiki-equipment-13002-hant-dark.png`、`live-wiki-equipment-13002-mobile.png`、`live-board-upstream-state.png`。

### 7.5 提交与回填记录

- main 发布提交：`461e6f7af29444c209b4854eb9b5007ea6d168df`，tree `13d1b0630da50e750d4260490103f40b269c512b`（3,889 blobs，上传 65 个变更 blob，0 删除；父 `bcec71ab6d1e2e8b4cafb3d30117e282225af6ea`；完整显式树校验通过；日志 `docs/qa/deploy-main-2026-12-25-desc-zh.log`）。
- main 回填提交：`686a971d46abe370fb7a3979c716c19d63342955`，tree `cced7b020c387fde44fa5ae866186b20ec726568`（3,890 blobs，2 个变更：验收文档回填与 `docs/qa/deploy-main-2026-12-25-desc-zh.log`；父 `461e6f7af29444c209b4854eb9b5007ea6d168df`；日志 `docs/qa/deploy-main-backfill-2026-12-25-desc-zh.log`）。
- 回填内容：本节 7.3–7.5 最终数字与提交哈希、`README.md` 当前生产版本说明、`docs/qa/deploy-main-2026-12-25-desc-zh.log` 完整日志；最终记录提交为本文件所在提交（父 `686a971d46abe370fb7a3979c716c19d63342955`，记录回填哈希并入库回填日志）。

## 8. 2026-12-25 23:14 GitHub Pages 重新启用记录（上线恢复）

- 现象：`https://tihaowei.github.io/guofu-rank/`、`/build.json`、`/wiki.html`、`/data/wiki/index.json` 一度全部返回 404。GitHub API `GET /repos/tihaowei/guofu-rank` 正常（`private:false`、`has_pages:false`、`default_branch:main`），`GET /repos/tihaowei/guofu-rank/pages` 返回 404，两分支 head 未变（gh-pages `678039d6417d72d0df5b932d3f44710ae1943481`、main `23036250e99183b02fa67e9940599bc3a6604eb4`）→ GitHub Pages 站点被停用，已发布内容完好。
- 中继：`https://guofu-rank-relay.pages.dev/` 根路径 `/` 与 `/build.json` 返回 404 属设计（Cloudflare Pages 纯 Functions 项目，无静态首页）；`/api/rank?cat=level|power`、`/api/inspect?name=0o弑o0` 实测 200（带 `Origin: https://tihaowei.github.io` 正常），无需也不存在重新部署。
- 恢复操作：`POST /repos/tihaowei/guofu-rank/pages`，请求体 `{"source":{"branch":"gh-pages","path":"/"}}` → 201（`status:"building"`、`build_type:"legacy"`、`https_enforced:true`）；轮询至 `GET /pages` `status:"built"`、`GET /pages/builds/latest` id 1503804132 `status:"built"`。
- 恢复后实测：线上 `build.json` 200 且 `version` 为 `86646b642c`（与本地 dist 一致）；`/`、`wiki.html`、`data/wiki/index.json`、`data/wiki/meta.json`、`data/wiki/equipment.json` 以及 `app.js`/`i18n.js`/`wiki.js`/`styles.css`/`wiki.css` 均为 200；gh-pages 内容未做任何改动。
- 线上回归：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-relaunch-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0 aborted_by_navigation=1`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），日志 `docs/qa/live-relaunch-2026-12-25.log`，截图 `docs/qa/live-relaunch-shots/`（12 张，覆盖装备 5022/13002、卡片 5004372、简繁/深色、深链、移动端）。
- QA 脚本健壮性调整（`scripts/qa_live_effects.py`）：`wait_fresh` 单次等待 45s→60s 并支持 3 次经页面自身重试按钮重试；`open_player_gear` 最多 5 次等待 `#drawer-tab-gear` 可见（瞬态 inspect 失败时点击 `.drawer-retry` 重试）；`wait_wiki_title` 与 `goto` 等待放宽至 240s（本次 GitHub Pages 到本机链路偏慢，约 1.87 MB 的 `data/wiki/equipment.json` 实测耗时约 76s；站点与资源字节均正常）。
- 说明：中继根路径如需返回状态页，需重新登录 Cloudflare 后经 wrangler 部署；现有本机 wrangler OAuth 凭据调 Cloudflare API 返回 401，无法直接补静态首页，本次未改动中继。
- 提交与回填记录：main 发布提交 `8ab55ed5c9299909d631a7b43a6fde3a85aa9d8d`，tree `fee3fa882b58440f001d1bdbf2d67ff8fa005e53`（3,904 blobs，新增 13 / 修改 3 / 删除 0，父 `23036250e99183b02fa67e9940599bc3a6604eb4`；上传 16 个变更 blob；完整显式树校验 `mismatched=0 extra=0 truncated=False`；日志 `docs/qa/deploy-main-relaunch-2026-12-25.log`）。gh-pages 未改动，仍为 `678039d6417d72d0df5b932d3f44710ae1943481`（build version `86646b642c`）。回填提交为本文件所在提交（父 `8ab55ed5c9299909d631a7b43a6fde3a85aa9d8d`，回填本节提交哈希、`docs/qa/live-relaunch-2026-12-25.log` 与 `docs/qa/live-relaunch-shots/` 12 张截图、`scripts/qa_live_effects.py` 等待策略加固及 `docs/qa/deploy-main-relaunch-2026-12-25.log`）。

## 9. 2026-12-26 国服数据与玩家快照刷新、汉斯服复查

### 9.1 触发与范围

- 用户要求：“汉斯服的也帮我重新上线 国服的帮我抓取一遍”。
- 汉斯服（ro-rank）：`https://tihaowei.github.io/ro-rank/` 实测 200（`index.html` 363,327 字节、`sw.js` 1,742 字节），仓库 `tihaowei/ro-rank` `has_pages=true`；`live-data` 分支 head `bc9a3011b8a15ba0502bf881e80fd199af91c149`（`live data 2026-12-26 01:07:33`），`main` 分支 head `555f8467b4d571e00e1edc42c5180707a991266f`（`publish wiki.html`）。本次未改动 ro-rank 仓库内容，仅确认线上可达。
- 国服（guofu-rank）：重新运行 `scripts/update_wiki.py` 抓取官方公开静态包与 Top30 玩家快照，随后重建 `gear-lookup.json`、`local-usage.json` 与生产 `dist`。

### 9.2 数据刷新结果

- 官方数据版本 `20261224d`（上一轮 `20261225H`，官方侧回滚）：图鉴 9,865 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 846 / 道具 1,137 / 卡片 3,950 / 怪物 384 / 关卡 97 / 地图 45 / 宠物 56）；较上一轮：道具 1,211→1,137（-74）、地图 58→45（-13），其余分类不变。
- 带说明记录 2,154 条（装备 836 / 道具 974 / 卡片 344），唯一英文说明 957 条，全部命中 `desc-zh-source.json` 既有 984 条译文（缺译 0）；`desc-zh-source.json` 844,113 字节，`texts` 984 / `overrides` 0。
- `gear-lookup.json`：schemaVersion 3，`sourceVersion=20261224d`，装备 93 / 卡牌 282 / 技能 60 / 天赋 3,013 / 宠物 56 / 职业 40，964,525 字节。
- `data/profiles.json`：累计 28 名玩家（重新抓取 Top30 捕获 17 名在线玩家，更新 17 名 `capturedAt`、新增 1 名 `笑饮杯中酒01`，保留其余旧快照；未捕获 13 名多为当时未上线），295,297 字节；`local-usage.json` 基于 28 名快照，playerCount 28，84,573 字节。
- `build_pages.py` 生产构建：version `b5bfe55b31`，builtAt `2026-12-25T16:35:55Z`，relayBase `https://guofu-rank-relay.pages.dev`，dev false，indexCount 9,865，wikiFiles 3,657 / wikiBytes 36,067,457（日志 `docs/qa/prod-build-2026-12-26-refresh.log`）。

### 9.3 本地 QA（静态 `dist`，`http://127.0.0.1:8000`）

- `python -m py_compile scripts/*.py`、`node --check src/app.js src/i18n.js src/wiki.js` 通过。
- `scripts/qa_site.py` → `QA_SITE CHECKS=68 FAILS=0`（日志 `docs/qa/prod-site-qa-2026-12-26-refresh.log`）；`gear.lookup_official_fields` 期望更新为装备 93 / 卡牌 282 / 技能 60。
- Worker 单测 `node --test worker/test/worker.test.mjs` → `WORKER_TESTS PASS=24 FAIL=0`（日志 `docs/qa/worker-test-2026-12-26-refresh.log`）。
- `scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` → `WIKI_BROWSER CHECKS=265 FAILS=0`（日志 `docs/qa/wiki-browser-2026-12-26-refresh.log`）。
- `scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --skip-live --skip-real-429` → `BROWSER_QA CHECKS=154 FAILS=0`（日志 `docs/qa/browser-2026-12-26-refresh.log`）；两个跳过开关仅跳过依赖上游实时接口的用例，本地静态与浏览器断言全部执行。
- `scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/local-refresh-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（console/page error、坏响应、失败请求均为 0；日志 `docs/qa/local-live-effects-2026-12-26-refresh.log`，截图 12 张 `docs/qa/local-refresh-shots/`）。首跑因玩家 0o弑o0 的装备 5022 当前挂载卡片变为 `兽人英雄卡片 #9004143`（`+53.55 护甲`、`+714 最大 HP`、`最大 HP +89.3%`、`英雄的意志`）失败 5 项，已把 `scripts/qa_live_effects.py` 的 5022 卡片断言更新为实时数据后全过。

### 9.4 生产发布与线上验收

- gh-pages 发布：commit `cecba191facd6ab267e319b1f697cdb364a95560`，tree `7eb110f12c118b7c88d16f95ee1ffdf8228099c4`（3,669 blobs，含空 `.nojekyll`；完整显式树校验通过；单父 `678039d6417d72d0df5b932d3f44710ae1943481`，force 更新 `refs/heads/gh-pages`；上传 12 个变更 blob、0 删除：`app.js`、`build.json`、`data/profiles.json`、`data/wiki/gear-lookup.json`、`index.json`、`items.json`、`local-usage.json`、`maps.json`、`meta.json`、`index.html`、`wiki.html`、`wiki.js`；日志 `docs/qa/deploy-ghpages-2026-12-26-refresh.log`）。
- `https://tihaowei.github.io/guofu-rank/build.json` 轮询匹配本轮版本 `b5bfe55b31`；线上与本地 `dist` 的 20 个关键文件（`build.json`、`index.html`、`styles.css`、`app.js`、`i18n.js`、`wiki.html`、`wiki.css`、`wiki.js`、`config.js`、`favicon.svg`、`data/profiles.json`、`data/wiki/{index,meta,gear-lookup,items,maps,local-usage,equipment,cards,desc-zh-source}.json`）sha256 全部一致（`VERIFY_LIVE total=20 bad=0`）。
- 线上图鉴浏览器专项：`python scripts/qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` → `WIKI_BROWSER CHECKS=265 FAILS=0`，日志 `docs/qa/live-wiki-browser-2026-12-26-refresh.log`。首跑在 `test_lang_theme_storage` 的刷新等待处 30s 超时（本机到 GitHub Pages 链路慢），已把 `scripts/qa_wiki_browser.py` 的页面默认超时与导航超时提升到 240s 后重跑通过。
- 线上效果/译注回归：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-refresh-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0 aborted_by_navigation=4`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），日志 `docs/qa/live-effects-2026-12-26-refresh.log`，截图 `docs/qa/live-refresh-shots/`（12 张，覆盖装备 5022/13002、卡片 5004372、简繁/深色、深链、移动端）。

### 9.5 提交与回填记录

- main 发布提交：`457c9a12abf380ba31b5518fcc43a2011bdf9b49`，tree `d96fb7266ed7c334a22ebb52673f43c8d893b1a8`（3,940 blobs，上传 51 个变更 blob，0 删除；父 `65d00922da18afcc9116474c5b4638db4c59fd32`；完整显式树校验 `mismatched=0`；变更覆盖刷新后的数据文件 `data/profiles.json`、`data/wiki/{gear-lookup,index,items,local-usage,maps,meta}.json`，`DESIGN.md`/`PRODUCT.md`/`README.md`/`docs/API.md`/`docs/WIKI.md`/验收文档，QA 脚本与本地/线上日志及截图；发布日志 `docs/qa/deploy-main-2026-12-26-refresh.log` 随回填提交入库）。
- main 回填提交：`fd3eabd299f5017c6da9298965b55c92bdf8f1d8`，tree `4094403b7baff5415cf47d06ab621099005c29c7`（3,941 blobs，上传 2 个变更 blob，0 删除；父 `457c9a12abf380ba31b5518fcc43a2011bdf9b49`；完整显式树校验 `mismatched=0`；变更：`docs/qa/acceptance-2026-12-25-redesign.md` 回填本发布哈希、`docs/qa/deploy-main-2026-12-26-refresh.log` 入库；本次回填日志 `docs/qa/deploy-main-backfill-2026-12-26-refresh.log`）。
- 最终记录提交：`281f787a98350fd3bc36e1f296cd2a5452caa918`，tree `68a50cbbeb1af56ae4e583f2a2e0bdd5c63bcd7d`（3,942 blobs，上传 2 个变更 blob，0 删除；父 `fd3eabd299f5017c6da9298965b55c92bdf8f1d8`；完整显式树校验 `mismatched=0`；变更：本验收文档记录回填提交、`docs/qa/deploy-main-backfill-2026-12-26-refresh.log` 入库）。
- 最终日志提交：本文件所在提交（父 `281f787a98350fd3bc36e1f296cd2a5452caa918`）：入库 `docs/qa/deploy-main-record-2026-12-26-refresh.log` 并记录上述记录提交；提交后 `main` 与本地源码/文档快照一致（仅 `gh-pages` 额外含空 `.nojekyll`，符合预期）。

## 10. 2026-12-27 国服玩家装备数据抓取刷新

### 10.1 触发与范围

- 用户要求：“国服帮我跑一遍玩家装备数据抓取”。
- 范围：复用长期测试账号进入主城大厅，被动监听 Top30 玩家 profile 广播 900s；合并公开快照后重建 `local-usage.json`、`gear-lookup.json` 与生产 `dist`，完成本地 QA、`gh-pages` 发布与线上 QA。官方图鉴源数据、英文说明与既有中文译注文案不改，原始 capture（含真实昵称与角色 id）不提交，凭据不写入日志、仓库或构建产物。
- 抓取脚本只登录并监听大厅广播，不发送 inspect、加好友、聊天、组队、交易或移动操作。

### 10.2 抓取与快照合并

- 首次 WS 瞬态返回 `code 4008`，重试后成功进入大厅：`lobby=1`，大厅在线 39 人，Top30 在线 25 人；900s 抓取完成并退出 0，`Top30 捕获 7/30`。原始输出 `default-workspace\guofu-snapshot-capture-2026-12-27\capture.json` 仅保留在私有工作区，不提交。
- 捕获 7 名既有玩家：待到秋来九月八我花开后百花杀、妙手空空、欲买桂花同载酒终不似少年游、江山如此多娇引无数英雄竞折腰、波罗丁、悍匪、dodo。
- 合并：`python scripts/update_profile_snapshot.py <capture.json>` → `SNAPSHOT MERGED players=28 added=0 retained=28 processed=7`；`data/profiles.json` 296,394 字节，generatedAt `2026-12-27T07:03:33Z`，7 名玩家的 capturedAt 为 `2026-12-27T07:01Z`–`07:03Z`。
- 等级 / Gearscore 变化：dodo 65→99 / 7292→8041；妙手空空 59→99 / 6483→14248；待到秋来九月八我花开后百花杀 99→99 / 17870→20458；悍匪 60→95 / 7414→8197；欲买桂花同载酒终不似少年游 54→99；江山如此多娇引无数英雄竞折腰 52→94；波罗丁 60→79 / 6154→8258（装备、属性、外观与天赋均有变化）。全部为既有玩家，无新增，累计仍为 28 名。

### 10.3 数据与生产构建

- 官方图鉴未刷新，仍为 `20261224d`：9,865 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 846 / 道具 1,137 / 卡片 3,950 / 怪物 384 / 关卡 97 / 地图 45 / 宠物 56）；带说明记录 2,154 条（装备 836 / 道具 974 / 卡片 344），唯一英文说明 957 条；`desc-zh-source.json` 844,113 字节、`texts` 984 / `overrides` 0，官方英文说明与既有中文译注未改。
- `python scripts/build_local_usage.py` → `players=28 jobs=6 pets=12 equipment=91 items=91 cards=94 skills=59 talents=206`；`data/wiki/local-usage.json` 84,760 字节，generatedAt `2026-12-27T07:03:48Z`，playerCount 28。
- `python scripts/build_gear_lookup.py` → `equipment=91 cards=282 skills=59 bytes=958226 sha256=4c3ac2745bb3370c7a2b2fb60f58eb6bc6711e2cf6e00c9f6d1909de2f3b472c`（快照宠物 `picky_acc` 不在导出的官方 wiki pack 中，保留 raw id）。
- `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` → `BUILD OK version=6ed5f33e1d relayBase=https://guofu-rank-relay.pages.dev dev=False files=11 wikiFiles=3657 wikiBytes=36061346`；`dist/build.json` builtAt `2026-12-27T07:03:56Z`，wiki sha256 `43455fc1a076846a1654cc295739c91b5261c9c1da2b0fb225fa58412ba55727`；`data/profiles.json` 296,394 字节。
- 复现校验：`python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev --out <临时目录>` 退出 0，版本与计数一致；3,668 个 dist 文件除 `build.json` 的 builtAt 外逐字节一致（`REBUILD_COMPARE ... differing_except_build_json=0`），日志 `docs/qa/build-verify-2026-12-27-refresh.log`。

### 10.4 本地 QA（静态 `dist`，`http://127.0.0.1:8000`）

- `python -m py_compile scripts/*.py`（12 个脚本）与 `node --check src/app.js src/i18n.js src/wiki.js` 全部通过，日志 `docs/qa/syntax-check-2026-12-27-refresh.log`。
- `python scripts/qa_site.py` → `QA_SITE CHECKS=68 FAILS=0`（日志 `docs/qa/qa-site-2026-12-27-refresh.log`）；`gear.lookup_official_fields` 期望已更新为装备 91 / 卡片 282 / 技能 59。首跑 `gear.lookup_localized_names` 失败 1 项，原因是断言仍引用本轮快照不再出现的技能 `arrow_shower`；改为快照内实际存在的 `abracadabra`（隨機技能）后通过。
- `node --test worker/test/worker.test.mjs` → `WORKER_TESTS PASS=24 FAIL=0`（日志 `docs/qa/worker-test-2026-12-27-refresh.log`）。
- `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` → `WIKI_BROWSER CHECKS=265 FAILS=0`（日志 `docs/qa/local-wiki-browser-2026-12-27-refresh.log`）。
- `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --skip-live --skip-real-429` → `BROWSER_QA CHECKS=154 FAILS=0`（日志 `docs/qa/local-browser-2026-12-27-refresh.log`）；两个跳过开关仅跳过依赖上游实时接口的用例。首跑 `gear.viewer_snapshot_and_wiki_mapping` 失败 1 项，原因是测试夹具仍硬编码 `arrow_shower`；改为从 `data/wiki/gear-lookup.json` 动态选取快照技能并构造断言后通过。
- `python scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/local-refresh2-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0`），日志 `docs/qa/local-effects-2026-12-27-refresh.log`，截图 12 张 `docs/qa/local-refresh2-shots/`。

### 10.5 生产发布与线上验收

- `gh-pages` 发布：commit `c46043fa9a418fd6ba98ff2d7fdfc4385e5cc48c`，tree `3b030a54de438f2c1ce484557e2f688c88a8c970`（3,669 blobs，含空 `.nojekyll`；完整显式树校验 `mismatched=0 extra=0 missing=0`；单父 `cecba191facd6ab267e319b1f697cdb364a95560`，force 更新 `refs/heads/gh-pages`；上传 8 个变更 blob、0 删除：`app.js`、`build.json`、`data/profiles.json`、`data/wiki/gear-lookup.json`、`data/wiki/local-usage.json`、`index.html`、`wiki.html`、`wiki.js`；未变子树复用既有 tree SHA，避免扁平 3,669 条创建超时；日志 `docs/qa/deploy-ghpages-2026-12-27-refresh.log`）。
- 轮询 `https://tihaowei.github.io/guofu-rank/build.json` 匹配本轮版本 `6ed5f33e1d`（builtAt `2026-12-27T07:03:56Z`）。线上与本地 `dist` 的 20 个关键文件（清单同第 9 节）sha256 全部一致：`VERIFY_LIVE total=20 bad=0`，日志 `docs/qa/verify-live-2026-12-27-refresh.log`。
- 线上图鉴浏览器专项：`python scripts/qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` → `WIKI_BROWSER CHECKS=265 FAILS=0`，日志 `docs/qa/live-wiki-browser-2026-12-27-refresh.log`。
- 线上效果/译注回归：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-refresh2-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0 aborted_by_navigation=3`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），日志 `docs/qa/live-effects-2026-12-27-refresh.log`，截图 12 张 `docs/qa/live-refresh2-shots/`。

### 10.6 提交与回填记录

- main 发布提交：`c318d23ba4b3f6443728ba91d12a32d652d4c0fa`。
- main 回填提交：`e322cdf690a88843dd927e7cabd6891e6acdd29b`。
- 最终记录提交：`04e1a93a00fa242f6052e675e6234da62ed4a275`。
- 最终日志提交：本文件所在提交（父 `04e1a93a00fa242f6052e675e6234da62ed4a275`）：入库 `docs/qa/deploy-main-record-2026-12-27-refresh.log` 并记录上述记录提交；`main` 与本地源码/文档快照一致（仅 `gh-pages` 额外含空 `.nojekyll`，符合预期）。

## 11. 2026-12-29 实时抓取检查与国服玩家装备数据抓取刷新

### 11.1 触发与范围

- 用户要求：“先帮我检查一下实时抓取装备数据是否能用了 如果不能就帮我跑一遍国服的WS抓取”；抓取、合并、重建与本地 QA 完成后，用户要求“上线”。
- 实时接口检查：上游 `http://45.207.215.237:3002` 与生产 relay `https://guofu-rank-relay.pages.dev` 的 `/api/inspect` 匿名及登录态请求均返回 HTTP 200、12 字节 `{"ok":true}`（仅 `ok` 字段），不含 `name`、`look`、`p` 等玩家资料，判定实时 inspect 数据尚未恢复；因此执行 WS 大厅广播被动抓取。检查期间 `/api/rank` 登录态首次请求 35s 超时，放宽到 45s 后返回 30 行；`/api/login` 与 `/api/logout` 均返回 200。
- 范围：复用长期测试账号进入主城大厅，被动监听 Top30 玩家 profile 广播 900s；合并公开快照后重建 `local-usage.json`、`gear-lookup.json` 与生产 `dist`，完成本地 QA、`gh-pages` 发布与线上 QA。官方图鉴源数据、英文说明与既有中文译注文案不改，原始 capture（含真实昵称与角色 id）不提交，凭据不写入日志、仓库或构建产物。
- 抓取脚本只登录并监听大厅广播，不发送 inspect、加好友、聊天、组队、交易或移动操作。

### 11.2 抓取与快照合并

- 首次调用即进入大厅：`lobby=1`，大厅在线 41 人，Top30 在线 27 人；900s 抓取完成并退出 0，`Top30 捕获 14/30`。原始输出 `default-workspace\guofu-snapshot-capture-2026-12-29\capture.json`（177,859 字节）仅保留在私有工作区，不提交。
- 捕获 14 名玩家：Myth、刺杀天使、待到秋来九月八我花开后百花杀、皇帝、尖叫扭曲阴暗的爬行、0o弑o0、戴立辉、打人你就不对、妙手空空、欲买桂花同载酒终不似少年游、江山如此多娇引无数英雄竞折腰、第三方、人体攻击、胁迫。
- 合并：`python scripts/update_profile_snapshot.py <capture.json>` → `SNAPSHOT MERGED players=31 added=3 retained=28 processed=14`；`data/profiles.json` 331,511 字节，sha256 `4df247c77cc6bd6b2a0d0922b21518e07a97cf07eda3af94d166100c6aee9583`，generatedAt `2026-12-29T09:03:30Z`，14 名玩家 capturedAt 为 `2026-12-29T09:01:12Z`–`09:02:39Z`。
- 新增 3 名玩家：第三方（level 98 / jobLevel 70 / gs 9231）、人体攻击（99 / 70 / 8982）、胁迫（95 / 70 / 8736）。
- 更新 11 名既有玩家：`0o弑o0` 99→99 / gs 16506→20649（look 变化）；`Myth` 95→99 / 35951→42243（look 变化）；`刺杀天使` 99→99 / 26105→35799（look 变化）；`妙手空空` 99→99 / 14248→14248（仅 record 变化）；`尖叫扭曲阴暗的爬行` 52→99 / 9680→22533（look 变化）；`待到秋来九月八我花开后百花杀` 99→99 / 20458→33387；`戴立辉` 99→99 / 9060→16746（look 变化）；`打人你就不对` 99→99 / 14499→16059；`欲买桂花同载酒终不似少年游` 99→99 / 9320→10547；`江山如此多娇引无数英雄竞折腰` 94→99 / 8676→10007（look 变化）；`皇帝` 99→99 / 18208→27482（look 变化）。其余 17 名既有玩家保留旧快照。

### 11.3 数据与生产构建

- 官方图鉴未刷新，仍为 `20261224d`：9,865 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 846 / 道具 1,137 / 卡片 3,950 / 怪物 384 / 关卡 97 / 地图 45 / 宠物 56）；带说明记录 2,154 条（装备 836 / 道具 974 / 卡片 344），唯一英文说明 957 条；`desc-zh-source.json` 844,113 字节、`texts` 984 / `overrides` 0，官方英文说明与既有中文译注未改。
- `python scripts/build_local_usage.py` → `LOCAL_USAGE OK players=31 jobs=6 pets=15 equipment=95 items=95 cards=99 skills=66 talents=206`；`data/wiki/local-usage.json` 93,667 字节，sha256 `f360f3003986539fb6794f458864e83dab96550bce3d80b3f53868937db9cf60`，generatedAt `2026-12-29T09:03:46Z`，playerCount 31。
- `python scripts/build_gear_lookup.py` → `equipment=95 cards=327 skills=66 bytes=1028811 sha256=99c314a7360a4405265aa5fa93fe7a13fd2e1f0b3cedc634acd0006d4062a7b3`（快照宠物 `picky_acc` 不在导出的官方 wiki pack 中，保留 raw id；Windows 换行写入文件 1,028,812 字节；较上轮装备 91→95、卡牌 282→327、技能 59→66）。
- `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` → `BUILD OK version=9a8b39d184 relayBase=https://guofu-rank-relay.pages.dev dev=False files=11 wikiFiles=3657 wikiBytes=36140838`；`dist/build.json` builtAt `2026-12-29T09:03:54Z`，sha256 `7402518359e6bd1f088f3f386cf134ee6d2900ef7f678eda6629b363d637dd17`；`data/profiles.json` 331,511 字节。
- 复现校验：`python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev --out <临时目录>` 退出 0，版本与计数一致；首轮对比脚本因局部 `NameError` 中断（非构建问题），修正后 3,668 个 dist 文件除 `build.json` 的 builtAt 外逐字节一致（`REBUILD_COMPARE ... differing_except_build_json=0`），日志 `docs/qa/build-verify-2026-12-29-refresh.log`。

### 11.4 本地 QA（静态 `dist`，`http://127.0.0.1:8000`）

- `python -m py_compile scripts/*.py`（12 个脚本）与 `node --check src/app.js src/i18n.js src/wiki.js` 全部通过，日志 `docs/qa/syntax-check-2026-12-29-refresh.log`。
- `python scripts/qa_site.py` → `QA_SITE CHECKS=68 FAILS=0`（日志 `docs/qa/qa-site-2026-12-29-refresh.log`）；`gear.lookup_official_fields` 期望已更新为装备 95 / 卡片 327 / 技能 66，首次运行因计数断言旧值失败 1 项后修正。
- `node --test worker/test/worker.test.mjs` → `WORKER_TESTS PASS=24 FAIL=0`（日志 `docs/qa/worker-test-2026-12-29-refresh.log`）。
- `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` → `WIKI_BROWSER CHECKS=265 FAILS=0`（日志 `docs/qa/local-wiki-browser-2026-12-29-refresh.log`）；玩家数断言更新为 31，首页/详情 5022 本服使用人数从 10 更新为 12（当前快照 12 名玩家、12 次使用）。
- `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --skip-live --skip-real-429` → `BROWSER_QA CHECKS=154 FAILS=0`（日志 `docs/qa/local-browser-2026-12-29-refresh.log`）；两个跳过开关仅跳过依赖上游实时接口的用例。
- `python scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/local-refresh3-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0`），日志 `docs/qa/local-effects-2026-12-29-refresh.log`，截图 12 张 `docs/qa/local-refresh3-shots/`；装备 5022 卡片数量断言按当前快照更新为 4。

### 11.5 生产发布与线上验收

- `gh-pages` 发布：commit `71a0669beaeda308ecbc60e24544a86388a27bb7`，tree `d11dd546375aeea14f642a2abc5ba76894fdb613`（3,669 blobs，含空 `.nojekyll`；完整显式树校验 `mismatched=0 extra=0 missing=0`；单父 `c46043fa9a418fd6ba98ff2d7fdfc4385e5cc48c`，force 更新 `refs/heads/gh-pages`；上传 8 个变更 blob、0 删除：`app.js`、`build.json`、`data/profiles.json`、`data/wiki/gear-lookup.json`、`data/wiki/local-usage.json`、`index.html`、`wiki.html`、`wiki.js`；未变子树复用既有 tree SHA；日志 `docs/qa/deploy-ghpages-2026-12-29-refresh.log`）。
- 轮询 `https://tihaowei.github.io/guofu-rank/build.json` 匹配本轮版本 `9a8b39d184`（builtAt `2026-12-29T09:03:54Z`，日志 `docs/qa/prod-build-2026-12-29-refresh.log`）。线上与本地 `dist` 的 20 个关键文件（清单同第 9 节）sha256 全部一致：`VERIFY_LIVE total=20 bad=0`，日志 `docs/qa/verify-live-2026-12-29-refresh.log`。
- 线上图鉴浏览器专项：`python scripts/qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` → `WIKI_BROWSER CHECKS=265 FAILS=0`，日志 `docs/qa/live-wiki-browser-2026-12-29-refresh.log`。
- 线上效果/译注回归：`python scripts/qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-refresh3-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（`console_errors=0 page_errors=0 bad_responses=0 failed_requests=0 aborted_by_navigation=0`，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），日志 `docs/qa/live-effects-2026-12-29-refresh.log`，截图 12 张 `docs/qa/live-refresh3-shots/`。

### 11.6 提交与回填记录

- main 发布提交：`f22b21889695a7829c2b1b35e9f2bf599ae30af5`，tree `12381f322a7f266c231613db7f6fec989036b5b4`（4,017 blobs，上传 48 个变更 blob，0 删除；父 `f2a80226ea93df882de78ae48946bb8953940830`；完整显式树校验 `mismatched=0 extra=0 missing=0`；发布日志 `docs/qa/deploy-main-2026-12-29-refresh.log` 随本次回填提交入库）。
- main 回填提交：`b8d1bcb49ec755e57ea8eefd4ef158a01c4fac06`，tree `7e78f10abfacdd030396462cd4c3e732e6b404f0`（4,018 blobs，上传 2 个变更 blob，0 删除；父 `f22b21889695a7829c2b1b35e9f2bf599ae30af5`；完整显式树校验 `mismatched=0 extra=0 missing=0`；变更：本验收文档回填 main 发布哈希、`docs/qa/deploy-main-2026-12-29-refresh.log` 入库；本次回填日志 `docs/qa/deploy-main-backfill-2026-12-29-refresh.log` 随下一次提交入库）。
- 最终记录提交：`b141c520f5dae5e26cb0cf5cd812ef857d76f59d`，tree `7a36d03f77d2ec3aa341a390f7bf0672fba453aa`（4,019 blobs，上传 2 个变更 blob，0 删除；父 `b8d1bcb49ec755e57ea8eefd4ef158a01c4fac06`；完整显式树校验 `mismatched=0 extra=0 missing=0`；变更：本验收文档记录回填提交、`docs/qa/deploy-main-backfill-2026-12-29-refresh.log` 入库）。
- 最终日志提交：本文件所在提交（父 `b141c520f5dae5e26cb0cf5cd812ef857d76f59d`）：入库 `docs/qa/deploy-main-record-2026-12-29-refresh.log` 并记录上述记录提交；`main` 与本地源码/文档快照一致（仅 `gh-pages` 额外含空 `.nojekyll`，符合预期）。

## 12. 2027-01-01 国服/汉斯服官方图鉴数据刷新（2027-01-02 发布）

### 12.1 触发与范围

- 用户要求：“国服和汉斯服都根据游戏官方数据更新一下图鉴”。范围为两站的官方图鉴数据与本地构建/QA：国服 `guofu-rank`、汉斯服 `RORank`。12.1–12.4 记录本地更新阶段（当时未创建 git commit、未推送、未部署 `gh-pages`）；12.5 记录 2027-01-02 的发布与线上验证。
- 国服使用官方公开静态包 `soul_linker` / `main` 模块与资源清单；汉斯服使用官方 `ro.hans-webgametw.com` 当前 `soul_linker-DllBVIRO.hzb867f554.js` 与主模块数据。两站均保留本地旧记录中无法由官方 bundle 提供的扩展字段（市场、历史、GS、天赋/套装/宠物等）。

### 12.2 国服图鉴数据与代码

- `scripts/update_wiki.py`：官方零阶占位 bonus（`{noLap, bsp, bv: 0}`，空文本）跳过，其余空文本/异常仍立即失败；重新运行退出 0，官方数据版本 `7a844635bfdb69b50afa30e5`，资源索引 3,161 项、下载新资源 51 个、失败 0。
- 图鉴计数：共 11,687 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 961 / 道具 1,220 / 卡片 5,472 / 怪物 473 / 关卡 110 / 地图 45 / 宠物 56）；卡片 5,472 条全部带官方效果（简体 4,910 条），装备 58 条静态效果、798 条 12 阶效果、502 条武器类型名称。
- 中文名称与译注：官方内置繁体名表可用条目继续优先使用，简体由官方转换表生成；带说明记录 2,318 条（装备 902 / 道具 1,057 / 卡片 359，去重后 1,027 条唯一英文说明）中 2,169 条有非官方中文译注（984 条唯一译文文本），其余 149 条新装备/道具暂无译注并回退官方英文原文。
- 派生数据：`build_local_usage.py` → `players=31 jobs=6 pets=15 equipment=95 items=95 cards=99 skills=66 talents=206`，`local-usage.json` 93,667 字节；`build_gear_lookup.py` → `equipment=95 cards=327 skills=66 bytes=930796 sha256=c1e920f507c38f5eacb6bbb88f4f4cbb202c4cf4c602fef8459718f3f641b089`。
- 构建：`build_pages.py --relay-base https://guofu-rank-relay.pages.dev` → `BUILD OK version=143edb6f7c ... files=11 wikiFiles=3723 wikiBytes=37773933`，`dist/build.json` builtAt `2027-01-01T16:05:03Z`；图鉴数据在 `data/wiki/` 与 `dist/data/wiki/`（发布记录见 12.5）。

### 12.3 汉斯服图鉴数据与代码

- 官方 bundle 抽取：`bT` 卡片 5,619（4 位基础卡 454，其余为高阶变体，不纳入基础图鉴）；`br` 装备 960；`g` 技能 297；`bj` 怪物 475；`cU` 职业 40；`ca` 关卡 111。效果提取（Playwright）：卡片基础效果 5,619 条、特殊效果 2,627 条（空占位 156 条）、装备静态效果 58 条、装备阶级效果 870 条，提取错误 0。
- 合并结果（`RORank/app/wiki/wiki-data.json`）：卡片 344→454（+110）、装备 815→960（+145）、技能 246→297（+51）、怪物 439→531（+92，另保留 56 个官方当前 bundle 没有的旧怪）、职业 40→42（+2，另保留 2 个旧 rank3 职业）、关卡 33 维持且更新 33 关的官方波次/怪池/BOSS 数据；官方关卡的其余 78 个新章节/副本关（名称为西语）未纳入基础图鉴列表，避免污染中文列表；旧卡/装备的丰富字段（GS、市场、历史、来源、来源套装等）保留。新记录补齐 `b/src/tg/ca/sl/jn` 等前端所需默认字段；旧 70 张特殊效果卡继续使用 `cocard/cdesc` 其 22 档卡效注入。
- 前端修复：`RORank/app/wiki/app.js` 支持 `mn[].st` 的 `{id,boss,verified}` 对象结构（怪物筛选/列表/详情不再显示 `[object Object]`）；懒加载 XP 分片改为到达时重新构建 `buildXP()`，修复 XP 页空标题/空表。
- RORank 本地构建与验证：`_build_wiki2.py` `BUILD OK`（13 个页签、懒加载分片 `it/job/st/pt/mc/xp/bal` 生成、cocard/cdesc 与分片完整性检查通过）；`node --check RORank/app/wiki/app.js` 退出 0；`RORANK_BASE=http://127.0.0.1:8765 python RORank/app/_verify_final.py` → `CHECKS=10 TOTAL_BAD=0`（13 tabs、所有分页 h2 非空、默认页与深链、errors=0）；独立浏览器检查 `HANS_WIKI_CHECK_OK`（cd454 / it960 / sk297 / mn531 / sg33，深链 4013/1118/angelus/alligator/prontera 内容正确；唯一 404 为官方资产 `assets/items/1152_art.png` 缺失）。
- 本次修改的汉斯文件：`RORank/app/wiki/wiki-data.json`、`RORank/app/wiki/app.js`、`RORank/app/wiki/wiki.html`、`RORank/app/assets/wiki/{it,job,st,pt,mc,xp,bal}.json`。

### 12.4 国服本地 QA

- `python scripts/qa_site.py` → `QA_SITE CHECKS=68 FAILS=0`（日志 `docs/qa/qa-site-2027-01-01-refresh.log`；期望计数/搜索索引/官方效果统计已随新数据更新）。
- `node --test worker/test/worker.test.mjs` → `WORKER_TESTS PASS=24 FAIL=0`（日志 `docs/qa/worker-test-2027-01-01-refresh.log`）。
- `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --skip-live --skip-real-429` → `BROWSER_QA CHECKS=154 FAILS=0`（日志 `docs/qa/local-browser-2027-01-01-refresh.log`）。
- `python scripts/qa_live_effects.py --base http://127.0.0.1:8000 --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/local-2027-01-01-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`，请求错误均为 0（日志 `docs/qa/local-effects-2027-01-01-refresh.log`，截图 12 张 `docs/qa/local-2027-01-01-shots/`）。
- `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` → `WIKI_BROWSER CHECKS=265 FAILS=0`（日志 `docs/qa/local-wiki-browser-2027-01-01-refresh.log`；首次 3 项失败为新官方短文案与原长文案断言不一致，已更新断言）。
- 本地与汉斯服务已停止，临时抓取/对比脚本与备份未进入版本库；本地阶段变更当时未提交/推送，后续发布记录见 12.5。

### 12.5 发布与线上验收（2027-01-02）

- 国服发布：`gh-pages` 经 GitHub API 发布，commit `46d88691d0f7aa3cbb8891d7b00980d92de9ba43`（父 `71a0669beada308ecbc60e24544a86388a27bb7`，tree `3200f57f5721d694a288a0fc3a4037a0e86593da`）；本轮上传 84 个 blob，远端整树校验 3,735 个 blob 无缺失/多余/不匹配。首次尝试因整棵树请求过大返回 422 超时，改为复用未变的 `base_tree` 子树后重试成功。线上 `build.json` 于 `00:49:20`（Asia/Shanghai）匹配版本 `143edb6f7c`（builtAt `2027-01-01T16:05:03Z`，wiki 3,723 files / 37,773,933 B）；线上 `data/wiki/gear-lookup.json` 930,796 B、`meta.json` 1,795 B。
- 国服线上 QA：`qa_live_effects.py --base https://tihaowei.github.io/guofu-rank --relay https://guofu-rank-relay.pages.dev --out-dir docs/qa/live-2027-01-02-shots` → `LIVE_EFFECTS CHECKS=94 FAILS=0 STATUS=PASS`（0 console/page error、0 坏响应、0 失败请求，日志 `docs/qa/live-effects-2027-01-02-refresh.log`，截图 12 张 `docs/qa/live-2027-01-02-shots/`）。`qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` 首跑 265 项 1 失败：`translation.fallback` 中图片 `data/wiki/assets/items/13002.png` 的请求被页面导航中止（`net::ERR_ABORTED`），该线上资产实测返回 200/619 B；重跑 `WIKI_BROWSER CHECKS=265 FAILS=0`，日志 `docs/qa/live-wiki-browser-2027-01-02-refresh2.log`（首跑日志 `...-refresh.log` 保留）。
- 汉斯服发布：`RORank/app/_prepare_pages.py` 重建 `app/pages` 后，`publish_gh.py --repo ro-rank` 发布 `main` 分支，上传 3 个文件（`wiki.html`、`assets/wiki/it.json`、`assets/wiki/job.json`，其余 2,162 个文件未变）；线上 https://tihaowei.github.io/ro-rank/wiki.html 已含新卡片 4013 且不再显示旧计数 344。线上复核 13 个分页全部渲染：卡片 454 / 装备 960 / 关卡 33 / 怪物 531 / 职业 42 / 技能 297 / 套装 16 / 宠物 44 / 机制 27 / 经验 24 关×6 段 / 合成 5 / 行情 264 / 版本 68；深链 4013、1118、angelus、alligator、prontera 与套装 `#st/st:angel` 正常，无页面异常，仅官方资产 `assets/items/1152_art.png` 404。`_verify_final.py` 在线调用时因每页仅等待 280ms、懒加载分片尚未返回而误报 8 个分页空；等待 6s 后全部正常（本地 `CHECKS=10 TOTAL_BAD=0`）。
- 本轮未创建本地 git commit：`guofu-rank` 无 `.git`，其 `main` 源码/文档通过 GitHub API 发布；`RORank` 源仓库保持未提交状态，线上产物通过 `publish_gh.py` 发布。
