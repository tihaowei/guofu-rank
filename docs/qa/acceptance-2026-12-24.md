# RO-Guofu 本地验收记录（2026-12-24）

工作区：`C:\Users\T\Documents\deepseek-harness\guofu-rank`

## 结论

本地实现与本地 QA 已通过；**尚未部署**。Cloudflare Worker 尚未发布，GitHub 仓库 `tihaowei/guofu-rank` 尚未创建，因此 Pages 生产发布与线上验收待完成。

## 构建与运行环境

- 开发构建：`dist/`，版本 `098e1da643`，`relayBase=http://127.0.0.1:8787`，`dev=true`。
- 生产模式构建冒烟：临时输出，版本 `1fdac2e4b5`，`relayBase=https://ro-guofu-relay.workers.dev`（仅示例 origin，未部署），`dev=false`；`qa_site.py` 通过。临时目录已删除。
- Python：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe`（设置 `PYTHONUTF8=1`）。
- Node：`C:\Users\T\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`（v24.21.0；本机/工作区无 npm、npx、wrangler、git）。
- 本地服务：中继 `127.0.0.1:8787`；低限流中继 `127.0.0.1:8788`（`RATE_LIMIT_MAX=2`）；静态服务 `127.0.0.1:8000` 指向 `dist/`。
- 上游：`GET http://45.207.215.237:3002/api/rank`，本地中继可正常访问。

## QA 结果

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| Python 语法 | `python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py` | 通过 | `docs/qa/compile.log` |
| 静态与契约 | `python scripts/qa_site.py --allow-local` | `QA_SITE CHECKS=38 FAILS=0` | `docs/qa/site-qa.log` |
| Worker 单测 | `node worker/test/worker.test.mjs` | `WORKER_TESTS PASS=11 FAIL=0` | `docs/qa/worker-tests.log` |
| 中继 HTTP（8787） | `python scripts/qa_relay.py --base http://127.0.0.1:8787` | `QA_RELAY CHECKS=11 FAILS=0` | `docs/qa/relay-qa-8787.log` |
| 低限流与 429（8788） | `python scripts/qa_relay.py --base http://127.0.0.1:8788 --check-rate-limit` | `QA_RELAY CHECKS=12 FAILS=0` | `docs/qa/relay-qa-8788.log` |
| 浏览器全量 | `python scripts/qa_browser.py --node <node.exe>` | `BROWSER_QA CHECKS=83 FAILS=0` | `docs/qa/browser-qa.log` |
| 生产模式构建冒烟 | `python scripts/build_pages.py --relay-base https://ro-guofu-relay.workers.dev --out _tmp_dist_prod` + `qa_site.py --dist _tmp_dist_prod` | 构建成功，`QA_SITE CHECKS=38 FAILS=0` | `docs/qa/prod-build-smoke.log` |

## 浏览器验收覆盖（83 项）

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

## 视觉截图

- `docs/qa/desktop-light-1440.png`
- `docs/qa/desktop-dark-1440.png`
- `docs/qa/mobile-light-390.png`

截图时控制台与页面均无错误；已人工查看，浅/深色桌面与 390px 移动端布局正常。

## 部署状态与前置条件

1. **Cloudflare Worker 未部署**：环境没有 `CLOUDFLARE_API_TOKEN`/`CF_*`/`WRANGLER_*` 凭据，没有 `~/.wrangler` 登录态，也没有 npm/wrangler 可执行文件。需要操作者完成 Cloudflare OAuth 登录或提供 API Token（建议 Worker 编辑权限），并确认 Worker 子域/名称。
2. Worker 部署后必须验证它能否访问源站 `http://45.207.215.237:3002`（Cloudflare 到非标准 HTTP 端口可能受限，见 HANDOFF §9）；若受限，按同一契约部署 HTTPS 443 反代。
3. 用部署后的真实 Worker HTTPS origin 重新运行 `scripts/build_pages.py --relay-base ...`，然后创建 `tihaowei/guofu-rank` 仓库并发布 Pages。
4. 最后用真实 Pages URL 做线上验收，核对 dist 哈希/内容、Worker 缓存/限流/CORS，并把结果追加到本目录。

当前生产构建的 `https://ro-guofu-relay.workers.dev` 只是示例 origin，不能作为已部署证明。
