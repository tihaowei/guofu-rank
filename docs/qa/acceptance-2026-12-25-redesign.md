# 2026-12-25 全站严格审查与重设计验收

- 范围：`m01958` 全站严格审查 + P0/P1/P2 重设计；`m02024` 九个问题全部按推荐口径确认并实施。
- 上游数据版本：`2026-12-23T13:54:56.687Z`（官方 wiki pack，`wiki-source-version` 不变）。
- 生产构建：`version=00fbd8a800`，`builtAt=2026-12-25T05:02:44Z`，`relayBase=https://guofu-rank-relay.pages.dev`，`wikiFiles=3421`，`wikiBytes=28442353`。
- gh-pages 发布：commit `ea765f5a58b902baf76dd2dd898b9e776f468131`，tree `04b1f97f0dbd0c88eebc54e6ea7917570d8c3831`（3433 blobs：dist 3432 文件 + 空 `.nojekyll`）；线上 `build.json` 已匹配 `version=00fbd8a800`；main：`[待回填]`。
- 历史验收文档保留：`acceptance-2026-12-25-effects.md` 及更早记录不覆盖。

## 1. 需求与决策

1. **一屏一主任务**：玩家详情按“总览 / 装备 / 卡牌 / 技能 / 天赋 / 宠物 / 原始数据”分段；图鉴列表与详情主信息先呈现，原始字段折叠。
2. **统一表面**：浅色仅 `#f5f5f7`（页面底）/ `#ffffff`（内容面）/ `#fbfbfd`（次级面）；深色 `#000000` / `#1d1d1f` / `#f5f5f7`；仅 1px 浅灰分隔，取消堆叠卡片、胶囊标签与多余阴影。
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
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=00fbd8a800`，wikiFiles=3421 | `docs/qa/prod-build-redesign.log` |
| 站点静态契约（生产 dist） | `python scripts/qa_site.py` | `QA_SITE CHECKS=68 FAILS=0` | `docs/qa/prod-qa-site-redesign.log` |
| Worker | `node --test worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-test-redesign.log` |
| 图鉴浏览器 | `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000` | `WIKI_BROWSER CHECKS=250 FAILS=0` | `docs/qa/local-wiki-browser-redesign.log` |
| 榜单/详情浏览器（生产 dist，本地服务，跳过依赖 dev relay 的 live 段） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe> --skip-live` | `BROWSER_QA CHECKS=151 FAILS=0` | `docs/qa/local-browser-redesign.log` |
| 榜单/详情浏览器（dev 完整基线） | 本地 dev 静态 8000 + relay 8787，`python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe>` | `CHECKS=178 FAILS=0` | 交接基线 |
| dev 站点契约 | `python scripts/qa_site.py --dev --allow-local` | 67/68，唯一失败为 `config.relay_transport`（dev relayBase 本地 vs 生产断言），生产模式通过 | 交接基线 |

图鉴专项覆盖：250 项，含 10 类列表与详情、跨类关联、搜索/深链/原始字段、键盘与焦点、简繁/深浅色、390×844 无溢出、无 404/error/外部请求、装备官方基础属性/说明/静态效果/12 阶阶级效果、卡片官方效果与合成部位中文、本服聚合、数据时间与分区刷新、`/` 与 `Ctrl/Cmd+K` 快捷键、筛选写 URL 与返回恢复、加载更多后的滚动恢复。

截图（本地 QA 产出，位于 `docs/qa/`）：`wiki-shots/*.png`（桌面/移动、浅色/深色、简繁、列表/详情、原始字段、空态等）、`wiki-shots/after-*` 交互后状态；榜单/详情本地截图见 `browser-*.png`（旧名保留）。

## 3. 生产发布

- 方式：GitHub REST API + `urllib`，token 由 `RORank/app/_load_token.py` 读取且不输出。
- gh-pages：仅上传变更 blob；POST **完整显式文件树**（3421 wiki 文件 + 顶层 index/build/app/i18n/css/config 等 + 空 `.nojekyll`），GET 新 tree 校验完整路径与 SHA 后创建单父提交并 force 更新 `refs/heads/gh-pages`。
- main：保留现有 main 文件，合入本轮 dist 之外的源码/文档/QA 更新，删除仅限本地已不存在的文件；同样完整显式树校验后提交。
- 上线等待：轮询 `https://tihaowei.github.io/guofu-rank/build.json`，待 `version=00fbd8a800`。

## 4. 线上验收

- 线上 URL：`https://tihaowei.github.io/guofu-rank/`；生产 relay：`https://guofu-rank-relay.pages.dev`。
- 结果：[待线上运行后回填]。
- 线上日志与截图：`docs/qa/live-redesign-browser.log`、`docs/qa/live-redesign-*.png`（首页、图鉴 5022 元信息/本服聚合、移动端更多面板、玩家装备深链等）及 `docs/qa/live-effects-*.png`。
- `scripts/qa_live_effects.py` 已按新 UI 文案、深链与移动端断言更新；记录 build.json version、首页/图鉴/玩家深链、gear-lookup schema 3、卡片 `5004372`、装备 `5022/13002`、真实玩家 `0o弑o0` 装备页、简繁、深色、移动端、无 pageerror。
