# GUOFU 战力榜玩家详情快照验收记录（2026-12-24）

工作区：`C:\Users\T\Documents\deepseek-harness\guofu-rank`

## 结论

玩家详情抽屉已改为“随站点发布的公开快照优先，未命中再经只读中继 `/api/inspect` 回退”，并完成累积快照合并、刷新失败保留、时间行与站内只读范围同步。本地全量 QA 已通过；生产构建为 `1dd45a287c`，线上部署与浏览器验收结果见下文。

| 项目 | 地址 |
| --- | --- |
| 线上站点（GitHub Pages） | https://tihaowei.github.io/guofu-rank/ |
| 生产中转（Cloudflare Pages Functions） | https://guofu-rank-relay.pages.dev |
| 代码仓库 | https://github.com/tihaowei/guofu-rank （`main` = 源码/文档/QA 记录；`gh-pages` = 构建产物） |

- 生产构建版本：`1dd45a287c`，`dev=false`，`relayBase=https://guofu-rank-relay.pages.dev`，产物 8 个文件（含 `data/profiles.json`）。
- `gh-pages` 发布 commit：`a22a98d081e863dc7d97385b721dde947085b296`（父 `b5e79a9ef8fc6ecf65f605572e05c9b247be8454`），共 8 个 dist 文件 + `.nojekyll`。
- `main` 提交：本记录所在提交（通过 GitHub REST Git Data API 更新，未使用 git CLI）。
- 中继 Worker 本轮未改动，沿用现有生产部署。

## 公开快照数据

- 文件：`data/profiles.json`，`schemaVersion=1`，`generatedAt=2026-12-24T11:19:09Z`。
- 累积玩家：27 名；结构为 `{schemaVersion, generatedAt, players: {"<精确玩家名>": {name, look, p, capturedAt}}}`。
- 本轮抓取：2026-12-24 19:10–19:18（UTC+8）被动监听大厅广播，捕获 17/30；其中 17 名玩家与已有快照同名，已更新 `look`、`p` 与各自 `capturedAt`。
- 累积来源：此前同日一轮 27/30 抓取保留其余 10 名玩家；两轮合并后共 27 名。
- 从未取得：`#21 来打来打`、`asd`（较早一轮榜单 `#25`，本轮榜单 `#26`）、`#30 ETJUN`。大厅广播只覆盖监听期间进入大厅/触发广播的 Top30 玩家；三人未在该时段广播，故不在快照中。
- 公开字段：仅 `name`、`look`（剔除 `look.cid`）、`p`、`capturedAt`；原始 WS 帧的 `id`、`t` 与浏览器会话凭据均未进入仓库、构建产物或日志。
- 快照按玩家名精确匹配、大小写敏感；其他榜单出现同名玩家时沿用同一份资料，不按 `id` 关联。

## 实现与行为

- 抽屉打开时先读取 `data/profiles.json`（15 秒内复用客户端缓存）；命中后直接渲染 6 组（总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观），标记 `data-source=snapshot`，时间行显示该玩家 `capturedAt` 的 Asia/Shanghai 时间，不请求 `/api/inspect`。
- 未命中快照或快照请求/形状失败时，回退只读中继 `GET /api/inspect?name=...`，标记 `data-source=relay`。
- 手动刷新并行重读最新快照（URL 带 `?_=` 缓存破坏参数、`cache:'no-store'`）与只读中继；若当前为快照资料且任一失败，保留已有 6 组资料并显示非阻塞提示“刷新失败，仍显示已缓存/已发布的资料”；若中继匿名返回 `{ok:true}` 而快照命中，仍保持快照资料。
- 刷新按钮的 `aria-label` 与 `title` 含“重新读取已发布快照，不会触发服务器抓取”。
- 抽屉副标题：简体“只读 · 来自 GUOFU 官方详情接口”；繁体“唯讀 · 來自 GUOFU 官方詳情介面”。
- 不自动轮询、不批量预取；不直连上游，不转发或保存登录 session/Cookie。

## 本地 QA 结果

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| Python 语法 | `python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py scripts/update_profile_snapshot.py` | 通过 | — |
| 开发构建 | `python scripts/build_pages.py --dev` | `BUILD OK version=236f8ce40e` | — |
| 静态与契约（本地开发） | `python scripts/qa_site.py --allow-local` | `QA_SITE CHECKS=46 FAILS=0` | — |
| Worker 单测 | `node worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-tests.log` |
| 中继 HTTP（8787） | `python scripts/qa_relay.py --base http://127.0.0.1:8787` | `QA_RELAY CHECKS=21 FAILS=0` | `docs/qa/relay-qa-8787.log` |
| 浏览器全量（本地） | `python scripts/qa_browser.py --node <node.exe>` | `BROWSER_QA CHECKS=157 FAILS=0` | `docs/qa/browser-qa.log` |
| 快照 quick（本地） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --skip-live --skip-real-429 --skip-polling-30s` | `BROWSER_QA CHECKS=127 FAILS=0` | `docs/qa/browser-snapshot-quick.log` |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=1dd45a287c files=8` | `docs/qa/prod-build-snapshot.log` |
| 静态与契约（生产） | `python scripts/qa_site.py` | `QA_SITE CHECKS=46 FAILS=0` | `docs/qa/site-qa-snapshot.log` |

## 线上验收（25 项，0 失败）

- 部署后轮询 `https://tihaowei.github.io/guofu-rank/build.json`，第 7 次轮询确认 `version=1dd45a287c`、`builtAt=2026-12-24T11:29:31Z`、`files=7`（外加 `build.json` 共 8 个产物文件）。
- 抓取线上 `data/profiles.json`：290,567 字节，SHA-256 `6fa872ff839ab2b92e5cd1caea1a43701144037d20e03cac3fba8556d9a046cf`，与本地 `dist/data/profiles.json` 逐字节一致；`schemaVersion=1`、`generatedAt=2026-12-24T11:19:09Z`、27 名玩家；每名玩家仅含 `name/look/p/capturedAt`，无 `id`/`cid`/`t`，`look` 无 `cid`。
- 页面标题 `RO-Guofu · 实时榜单`，首屏 30 行；当前榜单命中名为 `Myth` 的玩家，快照 `capturedAt=2026-12-24T11:17:54.022Z`，抽屉时间行显示 `更新于 2026-12-24 19:17:54`（Asia/Shanghai）。
- 打开命中玩家：仅新增 `data/profiles.json` 请求，未请求 `/api/inspect`；`data-source=snapshot`、6 组分组、`Gearscore 18,060`、`关卡进度`、`MVP 次数` 均显示，副标题为“只读 · 来自 GUOFU 官方详情接口”，刷新按钮 `title` 为“重新读取已发布快照，不会触发服务器抓取”。
- 手动刷新：发出新的 `data/profiles.json?_=...` 与 `/api/inspect?name=Myth` 请求；等待结束后仍为 `data-source=snapshot`、6 组快照内容与正确时间行，无错误提示（生产匿名中继返回 `{ok:true}`，快照命中优先生效）。
- 快照未命中回退：当前 Top30 有 3 名未入快照玩家，点开其中一名后 `data-source=relay` 且出现 `/api/inspect` 请求，生产匿名响应如实显示“官方未返回玩家详情”空态。
- 深链 `?cat=power&job=all&player=Myth` 刷新后重开抽屉并保持筛选、快照 6 组内容且不请求 `/api/inspect`。
- 键盘：聚焦玩家按钮按 Enter 打开、焦点进入关闭按钮、Tab 保持对话框内循环；Esc 关闭后移除 `player` 参数并把焦点还给触发行。
- 响应式与主题语言：桌面 1440×900 简体浅色；移动 390×844 繁体深色全屏抽屉（`x=0`、`width=390`、`height=844`），页面与抽屉正文均无横向溢出；繁体抽屉眉题为“玩家詳情”、副标题为“唯讀 · 來自 GUOFU 官方詳情介面”、标题为玩家名，仍显示 6 组快照内容。
- 网络与错误：请求主机仅 `tihaowei.github.io` 与 `guofu-rank-relay.pages.dev`，无上游直连；桌面与移动上下文均无 console error、无 page error。
- 浏览器检查日志：`docs/qa/live-browser-snapshot.log`，结果 `LIVE_BROWSER CHECKS=25 FAILS=0`。

## 截图

- `docs/qa/live-snapshot-desktop.png`（桌面 1440×900，简体浅色，`Myth` 快照 6 组详情）
- `docs/qa/live-snapshot-mobile.png`（移动 390×844，繁体深色，全屏抽屉）
