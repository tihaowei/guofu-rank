# RO-Guofu 玩家详情抽屉验收记录（2026-12-24）

工作区：`C:\Users\T\Documents\deepseek-harness\guofu-rank`

## 结论

玩家详情抽屉已完成并上线。本地全量 QA 与生产烟雾全部通过；生产匿名上游目前返回 `200 {"ok":true}`，因此线上抽屉走「官方未返回玩家详情」空态；完整六组资料由本地 mock 验收覆盖，真实登录态资料仍需临时 GUOFU session 才能复核。

| 项目 | 地址 |
| --- | --- |
| 线上站点（GitHub Pages） | https://tihaowei.github.io/guofu-rank/ |
| 生产中转（Cloudflare Pages Functions） | https://guofu-rank-relay.pages.dev |
| 代码仓库 | https://github.com/tihaowei/guofu-rank （`main` = 源码/文档/QA 记录；`gh-pages` = 构建产物） |

- 线上构建版本：`1716c9e60e`，`dev=false`，`relayBase=https://guofu-rank-relay.pages.dev`。
- `gh-pages` 发布 commit：`b5e79a9ef8fc6ecf65f605572e05c9b247be8454`（父 `3599193648`），共 7 个 dist 文件 + `.nojekyll`。
- 中继 `_worker.js` SHA-256 前 16 位：`1c5730d16712b041`；Pages 部署地址 `https://a5b7e733.guofu-rank-relay.pages.dev`，项目别名 `https://guofu-rank-relay.pages.dev`。

## 构建与运行环境

- 生产构建：`dist/`，版本 `1716c9e60e`，`relayBase=https://guofu-rank-relay.pages.dev`，`dev=false`。
- 本地开发构建（浏览器全量 QA 用）：版本 `09d5e861b2`，`relayBase=http://127.0.0.1:8787`，`dev=true`。
- Python：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（`PYTHONUTF8=1`）。
- Node：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`（v24.21.0）。
- 本地验收服务：中继 `127.0.0.1:8787`（`scripts/dev_relay.mjs`）；低限流中继 `127.0.0.1:8788`（`PORT=8788 RATE_LIMIT_MAX=2`）；静态服务 `127.0.0.1:8000` 指向 `dist/`。
- 上游：`GET http://45.207.215.237:3002/api/rank` 与 `/api/inspect?name=...`。

## QA 结果

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| Python 语法 | `python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py` | 通过 | — |
| JS 语法 | `node --check worker/src/index.js`、`node --check scripts/dev_relay.mjs`、`Get-Content -Raw src/app.js \| node --input-type=module --check`、`Get-Content -Raw src/i18n.js \| node --input-type=module --check` | 通过 | — |
| 开发构建 | `python scripts/build_pages.py --dev` | `BUILD OK version=09d5e861b2` | `docs/qa/dev-build-drawer.log` |
| 静态与契约（本地开发） | `python scripts/qa_site.py --allow-local` | `QA_SITE CHECKS=42 FAILS=0` | `docs/qa/site-qa-dev-drawer.log` |
| Worker 单测 | `node worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-tests.log` |
| 中继 HTTP（8787） | `python scripts/qa_relay.py --base http://127.0.0.1:8787` | `QA_RELAY CHECKS=21 FAILS=0` | `docs/qa/relay-qa-8787.log` |
| 低限流与 429（8788） | `python scripts/qa_relay.py --base http://127.0.0.1:8788 --check-rate-limit` | `QA_RELAY CHECKS=22 FAILS=0` | `docs/qa/relay-qa-8788.log` |
| 浏览器全量（本地） | `python scripts/qa_browser.py --node <node.exe>` | `BROWSER_QA CHECKS=147 FAILS=0` | `docs/qa/browser-qa.log` |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=1716c9e60e` | `docs/qa/prod-build-drawer.log` |
| 静态与契约（生产） | `python scripts/qa_site.py` | `QA_SITE CHECKS=42 FAILS=0` | `docs/qa/site-qa-drawer.log` |
| 生产中转 HTTP 契约 | `python scripts/qa_relay.py --base https://guofu-rank-relay.pages.dev --origin https://tihaowei.github.io` | `QA_RELAY CHECKS=21 FAILS=0` | `docs/qa/production-relay-qa-drawer.log` |
| 线上浏览器验收 | Playwright 打开 `https://tihaowei.github.io/guofu-rank/` | `LIVE_BROWSER CHECKS=19 FAILS=0` | `docs/qa/live-browser-qa-drawer.log` |

说明：中继缓存使用 `caches.default`，是 Cloudflare 边缘节点本地缓存；连续请求偶尔落到不同 colo（`CF-Ray` 不同）时首次可能返回 `MISS`。`scripts/qa_relay.py` 对缓存命中最多探测 6 次，只有出现 `X-Relay-Cache=HIT` 且 `X-Relay-Fetched-At`、响应 JSON 与前次一致才判通过，生产复测 21 项全过。

## 浏览器验收覆盖（本地 147 项）

- 原有 83 项回归全部保留并通过：真实上游 happy path、键盘与 skip link、10 分类、11 职业、竞态取消、30 秒无自动轮询、XSS 文本渲染、空态、加载骨架、首次/刷新失败恢复、429/超时、非法 URL 回退、浅深对比度、响应式无溢出、触控尺寸、减少动态效果与真实 429 CORS。
- 玩家抽屉入口：`Top 30` 每行玩家名为原生 `<button>`（`.player-open`），键盘 Enter/Space 可打开；`?player=名字` 与 `cat`/`job` 深链保留；非榜单玩家名字深链不打开抽屉。
- 对话框语义与焦点：`role="dialog"`、`aria-modal="true"`、`aria-labelledby`/`aria-describedby`；打开后焦点进入关闭按钮，Tab/Shift+Tab 在抽屉内循环，背景设置 `inert`；Esc 或关闭按钮关闭、移除 `player` 参数并把焦点还给触发行；遮罩点击关闭并恢复焦点。
- 状态：加载骨架、六组完整资料、`{ok:true}` 空态、部分字段缺失显示「官方未返回」、404/429/502/网络失败/非法 JSON/非法形状/客户端超时；错误重试恢复；刷新失败保留旧内容与重试。
- 缓存与刷新：同玩家 15 秒内复开不重复请求；手动刷新强制请求；关闭抽屉取消在途请求；不自动轮询、不批量预取。
- 字段映射：按官方 `/api/inspect` 的 `look`/`p` 结构展示总览、装备（槽位/精炼/强化/卡片/词条/品级等）、素质、天赋与技能、宠物与战绩、外观；未知字段只读通用兜底，全部经 `textContent` 渲染；不计算、不推测数值；mock 覆盖完整装备/素质/天赋/宠物/外观、长名字与长装备名。
- XSS：玩家名、装备名、卡片名、词条等注入 `<img onerror>`/`<script>` 时仅作为文本显示，无对应节点、无脚本执行。
- 响应式：抽屉在 1440、1024、768、390、320 宽度下逐一检查浅色/深色、简繁切换、无横向溢出、遮罩与面板几何；≤720px 全屏；390 深色繁体与 320 两色均做对比度审计与头部检查。
- 布局/无障碍：触控目标 ≥44px；`prefers-reduced-motion` 下过渡时长 ≤0.001s；焦点可见；控制台与页面错误为空。

## 线上验收（19 项）

- 页面标题 `RO-Guofu · 实时榜单`、版本 `1716c9e60e`、首屏 30 行。
- 切换 `卡普拉`（`cat=kafra`）成功；首位玩家按钮可键盘操作。
- 打开首位玩家 `刺杀天使`：`/api/inspect` 经 `https://guofu-rank-relay.pages.dev` 返回 200；URL 为 `?cat=kafra&job=all&player=刺杀天使`；抽屉标题正确；匿名上游返回 `{ok:true}`，抽屉显示「官方未返回玩家详情」空态。
- 刷新整页后深链仍打开抽屉且 `cat/job/player` 保留。
- Esc 关闭：抽屉隐藏、URL 移除 `player`、焦点回到触发行。
- 手动刷新：生产 relay 返回 200，抽屉回到终态。
- 深色主题 + 繁体：`data-theme=dark`、`lang=zh-Hant`、品牌副标题 `RO倖存者 · 即時榜單`、抽屉眉题 `玩家詳情`。
- 390×844 移动端抽屉全屏：x=0、width=390、height=844；页面 `scrollWidth=390`，无横向溢出。
- 全程请求只到 GitHub Pages / `guofu-rank-relay.pages.dev`（无上游直连）；控制台与页面错误为空。

## 视觉截图

- `docs/qa/live-drawer-desktop.png`（桌面 1440 深色，空态抽屉）
- `docs/qa/live-drawer-mobile.png`（移动 390 深色，全屏空态抽屉）

## 仍待环境项

- 生产匿名 `/api/inspect` 仍只返回 `{ok:true}`；如需线上复核完整六组真实字段，需要一个临时 GUOFU 登录 session 做一次性人工验收。session 不写入仓库、构建产物或生产环境，使用后即失效。
- 在收到 session 之前，完整字段渲染以 `scripts/qa_browser.py` 中的 mock fixture（按官方 `look`/`p` 结构构造）为验收依据。
