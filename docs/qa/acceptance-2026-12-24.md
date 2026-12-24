# RO-Guofu 验收记录（2026-12-24）

工作区：`C:\Users\T\Documents\deepseek-harness\guofu-rank`

## 结论

已完成并上线。线上站与中转均通过生产验收，本地全量 QA 也全部通过。

| 项目 | 地址 |
| --- | --- |
| 线上站点（GitHub Pages） | https://tihaowei.github.io/guofu-rank/ |
| 生产中转（Cloudflare Pages Functions） | https://guofu-rank-relay.pages.dev |
| 代码仓库 | https://github.com/tihaowei/guofu-rank （`main` = 源码/文档；`gh-pages` = 构建产物） |

- 线上构建版本：`1fd76bb4b5`，`dev=false`，`relayBase=https://guofu-rank-relay.pages.dev`。
- 线上验证：`LIVE_BROWSER CHECKS=17 FAILS=0`，记录见 `docs/qa/live-browser-qa.log`。

## 构建与运行环境

- 生产构建：`dist/`，版本 `1fd76bb4b5`，`relayBase=https://guofu-rank-relay.pages.dev`，`dev=false`。
- 本地开发构建（浏览器全量 QA 用）：版本 `098e1da643`，`relayBase=http://127.0.0.1:8787`，`dev=true`。
- Python：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（设置 `PYTHONUTF8=1`）。
- Node：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`（v24.21.0）。
- 本地验收服务：中继 `127.0.0.1:8787`；低限流中继 `127.0.0.1:8788`（`RATE_LIMIT_MAX=2`）；静态服务 `127.0.0.1:8000` 指向 `dist/`。
- 上游：`GET http://45.207.215.237:3002/api/rank`，本地直连正常。

## QA 结果

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| Python 语法 | `python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py` | 通过 | — |
| 静态与契约（本地） | `python scripts/qa_site.py --allow-local` | `QA_SITE CHECKS=38 FAILS=0` | `docs/qa/site-qa.log` |
| 静态与契约（生产） | `python scripts/qa_site.py` | `QA_SITE CHECKS=38 FAILS=0` | `docs/qa/site-qa.log` |
| Worker 单测 | `node worker/test/worker.test.mjs` | `WORKER_TESTS PASS=12 FAIL=0` | `docs/qa/worker-tests.log` |
| 中继 HTTP（8787） | `python scripts/qa_relay.py --base http://127.0.0.1:8787` | `QA_RELAY CHECKS=11 FAILS=0` | `docs/qa/relay-qa-8787.log` |
| 低限流与 429（8788） | `python scripts/qa_relay.py --base http://127.0.0.1:8788 --check-rate-limit` | `QA_RELAY CHECKS=12 FAILS=0` | `docs/qa/relay-qa-8788.log` |
| 浏览器全量（本地） | `python scripts/qa_browser.py --node <node.exe>` | `BROWSER_QA CHECKS=83 FAILS=0` | `docs/qa/browser-qa.log` |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=1fd76bb4b5` | — |
| 生产中转 HTTP 契约 | `python scripts/qa_relay.py --base https://guofu-rank-relay.pages.dev --origin https://tihaowei.github.io` | `QA_RELAY CHECKS=11 FAILS=0` | `docs/qa/production-relay-qa.log` |
| 线上浏览器验收 | Playwright 打开 `https://tihaowei.github.io/guofu-rank/` | `LIVE_BROWSER CHECKS=17 FAILS=0` | `docs/qa/live-browser-qa.log` |

## 浏览器验收覆盖（本地 83 项）

- 真实上游经本地中继：首屏、30 行上限、数据时间/总数、仅请求中继不直连上游、无控制台/页面错误。
- 交互：skip link、tab 键盘左右键、分类切换、职业筛选、手动刷新、URL 深链与非法参数回退并清理。
- 10 个分类逐一请求与数值格式：power、kafra、level、job、stage、kills、tower、onlineD、onlineW、online。
- 11 个职业筛选（all + 10 职业）逐一请求与筛选保持；带职业筛选的空态保留 `mage`。
- 竞态：kafra 延迟时快速切到 level，最终只显示 level，旧响应不覆盖；刷新按钮加载中禁用。
- 无自动轮询：切换后等待 30 秒，请求次数保持不变。
- 加载骨架、刷新失败保留旧行与重试、首次失败重试、首次/刷新 429 文案与重试、8 秒客户端超时。
- XSS：玩家名 `<img src=x onerror="window.__xss=1">` 仅作为文本与 `title` 渲染，无 `img`/`script` 节点，无脚本执行。
- 主题：浅/深对比度审计（文本对比度门槛 4.5，大标题 3.0）、auto 跟随系统、手动覆盖与刷新后持久化。
- 语言：繁简切换、标题/品牌/按钮文案、刷新后保持。
- 响应式：1440×900、768×1024、390×844、360×740 无页面与控件横向溢出；≤720px 隐藏职业/附加列并在移动端显示子行。
- 移动端 390px：语言、主题、刷新、职业选择、分类 tab 触控高度均 ≥ 44px。
- 减少动态效果：`prefers-reduced-motion: reduce` 生效后，骨架、刷新图标、tab、按钮动画/过渡时长 ≤ 0.001s。
- 真实 429 CORS：本地低限流中继下浏览器读到 `Retry-After` 与 `rate_limited`，测试不依赖 JS 读取不可读的 CORS 响应头。

## 线上验收（17 项）

- 站点返回 200；`build.json` 版本 `1fd76bb4b5`，`config.js` 指向 `https://guofu-rank-relay.pages.dev`，`dev=false`。
- 首屏 30 行，标题 `RO-Guofu · 实时榜单`，显示 `共 106 名玩家`。
- 10 个分类 tab 全部逐一点击：每类均返回 30 行且数值列非空。
- 11 个职业选项全部遍历（all + 10 职业），无错误态；其中部分职业当前榜内为 0 人，走正常空态。
- 手动刷新成功；繁体切换成功（`lang=zh-Hant`，品牌 `RO倖存者 · 即時榜單`）；深色主题切换成功。
- 全程所有 `/api/rank` 请求均指向 `guofu-rank-relay.pages.dev`，无直连上游请求；控制台与页面错误为空。
- 390px 移动端 30 行正常渲染，页面横向溢出为 0。

## 视觉截图

本地：

- `docs/qa/desktop-light-1440.png`
- `docs/qa/desktop-dark-1440.png`
- `docs/qa/mobile-light-390.png`

线上：

- `docs/qa/live-desktop.png`
- `docs/qa/live-mobile.png`

已人工查看，浅/深色桌面与 390px 移动端布局正常；线上截图显示真实榜单数据与当前构建版本。

## 部署记录与注意事项

1. **中转**：生产使用 Cloudflare Pages Functions 项目 `guofu-rank-relay`，源码经 `scripts/build_relay_pages.py` 复制为 `relay_pages_dist/_worker.js`，由 `wrangler pages deploy relay_pages_dist --project-name guofu-rank-relay --branch main` 部署。生产环境变量 `UPSTREAM_BASE=http://45.207.215.237.sslip.io:3002`、`ALLOWED_ORIGINS=https://tihaowei.github.io,http://localhost:8000,http://127.0.0.1:8000`、`CACHE_TTL=15`、`FETCH_TIMEOUT_MS=5000`、`RATE_LIMIT_MAX=60`。
2. **Cloudflare fetch 禁止 IP 字面量**：直接 fetch `http://45.207.215.237:3002` 返回 403 `error code: 1003`。已改用解析到同一 IP 的主机名 `45.207.215.237.sslip.io`；`worker/src/index.js` 同时自动把配置中的 IPv4 字面量规范化为 `a-b-c-d.sslip.io`。若未来 `sslip.io` DNS 不可用，换成自有域名/HTTPS 反代，并同步更新 Pages 环境变量与 `worker/wrangler.toml` 后重新构建发布。
3. **静态页**：`main` 分支保存源码、文档与 QA 记录；`gh-pages` 分支只保存 `dist/` 7 个文件与 `.nojekyll`。GitHub Pages source 配置为 `gh-pages /`。
4. **范围保持**：`features.history=false`；无采集器、无定时轮询、无数据库、无历史页面；浏览器只调用白名单中转。
5. **后续可选**：绑定自有域名、启用 Cloudflare Web Analytics、或把中继迁移到自有域名下的 Worker（当前 `worker/wrangler.toml` 已保留备用）。这些均不影响当前线上验收结论。
