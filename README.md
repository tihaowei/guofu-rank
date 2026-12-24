# RO-Guofu

独立的 **GUOFU 实时榜单** 静态站。首版只做一件事：按分类和职业查看服务器前 30 名，并把数据源时间、刷新状态和失败回退交代清楚。

仓库名：`guofu-rank`（展示名 `RO-Guofu`）。

## 当前线上

- 站点：https://tihaowei.github.io/guofu-rank/
- 只读中转：https://guofu-rank-relay.pages.dev
- 仓库：https://github.com/tihaowei/guofu-rank （`main` 源码与文档，`gh-pages` 发布产物）
- 当前生产版本：`1fd76bb4b5`（2026-12-24 上线；线上与本地验收详见 `docs/qa/acceptance-2026-12-24.md`）

## 范围

- 10 个榜单分类，11 个职业筛选项（全部 + 10 个基础职业）。
- 上游只返回前 30 名：保留榜单分页不做的限制，在页面上明确标注 `前 30 名 / 共 {total} 人`。
- 首次打开、切换分类/职业、手动刷新时请求；不做定时轮询，不做历史库，不做玩家详情/搜索/图鉴/计算器。
- 默认简体，支持繁简切换；默认跟随系统深浅色，可手动切换并记住选择。
- 公开只读中继（生产用 Cloudflare Pages Functions；本地开发用 `scripts/dev_relay.mjs`，另保留 `worker/` 的 Worker 版本），浏览器不直接访问上游。

## 目录

```text
src/              静态站源文件（index.html / styles.css / app.js / i18n.js / config.js / favicon.svg）
dist/             构建产物（不手改；由 scripts/build_pages.py 生成）
worker/           Cloudflare Worker 只读中继（src/index.js、wrangler.toml、test/worker.test.mjs）
scripts/          构建、QA、本地开发中继
docs/             API 契约、历史模型设计、交接文档
PRODUCT.md        产品定位与范围
DESIGN.md         设计方向、tokens、组件规则
```

## 本地开发

需要 Node.js 24+ 和 Python 3.11+。本工作区缺少 `npm`/`wrangler`，因此本地静态服务和中继都不依赖 npm 包。

```powershell
# 终端 A：启动本地只读中继（默认 http://127.0.0.1:8787）
node scripts/dev_relay.mjs

# 终端 B：先生成开发版 dist/，再启动静态服务
python scripts/build_pages.py --dev
python -m http.server 8000 --directory dist

# 浏览器打开 http://127.0.0.1:8000/
```

开发构建会把 `relayBase` 设为 `http://127.0.0.1:8787`，并在 `dist/build.json` 里标记 `"dev": true`。本地中继只监听 `127.0.0.1`，只允许白名单 Origin（默认 `http://localhost:8000`、`http://127.0.0.1:8000`），方法只放行 `GET` 与 `OPTIONS`，路径只放行 `/api/rank`。

### 本地环境变量

| 变量 | 默认值 | 说明 |
| --- | --- | --- |
| `PORT` | `8787` | 本地中继端口 |
| `UPSTREAM_BASE` | `http://45.207.215.237.sslip.io:3002`（等价指向 `45.207.215.237`） | 上游源站 origin；Cloudflare 中继必须使用主机名，直接写 IP 会被 Cloudflare fetch 以 403/1003 拒绝，Worker 内会把 IPv4 字面量自动改写为 sslip.io 主机名 |
| `ALLOWED_ORIGINS` | `http://localhost:8000,http://127.0.0.1:8000` | 逗号分隔的允许 Origin |
| `CACHE_TTL` | `15` | 秒；夹在 10–15 秒之间 |
| `FETCH_TIMEOUT_MS` | `5000` | 单次上游请求超时，1000–10000 毫秒内夹取 |
| `RATE_LIMIT_MAX` | `60` | 每 IP 每分钟请求上限（进程内计数） |

## 生产构建与发布

生产构建必须显式提供部署后的 HTTPS 中转 origin；`src/config.js` 中的本地地址不会被当作发布配置放行。当前生产构建命令：

```powershell
python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev
python scripts/qa_site.py
```

构建脚本会：

1. 校验 `relayBase` 是纯 origin、无占位符、无凭据、生产环境必须是 HTTPS 且非 localhost。
2. 把解析后的 `relayBase` 注入 `dist/config.js`，移除“本地开发”注释。
3. 按源文件 + 最终配置计算 10 位构建版本；写入 `dist/build.json` 的文件大小与 SHA-256。
4. 给 HTML 的 CSS/favicon/config/app 引用和 `app.js` 里的 `i18n.js` 导入追加 `?v=<version>`，替换 `__BUILD_VERSION__`。
5. 清空并重写 `dist/`，拒绝残留占位符或指向旧站的字符串。

发布 GitHub Pages 时，将 `dist/` 内容推到目标仓库的 Pages 分支。当前仓库为 `tihaowei/guofu-rank`：`main` 保存源码、文档与 QA 记录，`gh-pages` 只保存 `dist/` 的 7 个文件与 `.nojekyll`，Pages source 指向 `gh-pages /`，线上地址为 https://tihaowei.github.io/guofu-rank/ 。发布前必须运行 `scripts/qa_site.py` 与 `worker/test/worker.test.mjs`；发布后对真实 Pages URL 与中转 URL 做线上验收，并把记录与截图保存到 `docs/qa/`。

## 中继部署

`worker/wrangler.toml` 已给出变量；`ALLOWED_ORIGINS` 默认包含 `https://tihaowei.github.io` 和本地开发 Origin。部署时按实际 GitHub Pages 用户名/域名、Worker 子域调整。

```powershell
# Worker 备用方案（需要本机已安装 wrangler 并登录 Cloudflare）
wrangler deploy --config worker/wrangler.toml
```

生产主用 Cloudflare Pages Functions（项目 `guofu-rank-relay`，地址 `https://guofu-rank-relay.pages.dev`）：`scripts/build_relay_pages.py` 把 `worker/src/index.js` 复制为 `relay_pages_dist/_worker.js`，再用下面的命令上传；当前线上构建对应的部署 hash 为 `6dbe889e`。

```powershell
python scripts/build_relay_pages.py
wrangler pages deploy relay_pages_dist --project-name guofu-rank-relay --branch main
```

Cloudflare 无法 fetch 纯 IP 字面量（返回 403 `error code: 1003`），因此 Pages 项目变量 `UPSTREAM_BASE` 与 `worker/wrangler.toml` 都改用 `http://45.207.215.237.sslip.io:3002`（通配 DNS `45-207-215-237.sslip.io` 解析到同一 IP）；`worker/src/index.js` 同时把配置里的 IPv4 字面量自动归一化为 sslip.io 主机名。部署后把 `https://guofu-rank-relay.pages.dev` 传给 `build_pages.py --relay-base` 重新构建 Pages。

## QA 命令

```powershell
python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py
node --check worker/src/index.js
node --check scripts/dev_relay.mjs
node worker/test/worker.test.mjs
node --input-type=module --check src/app.js
node --input-type=module --check src/i18n.js

# 本地开发产物
python scripts/build_pages.py --dev
python scripts/qa_site.py --allow-local

# 生产产物（当前部署的中转 origin）
python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev
python scripts/qa_site.py

# 中继 HTTP 契约（需先启动本地中继）
python scripts/qa_relay.py --base http://127.0.0.1:8787

# 低限流中继（启动时设置 RATE_LIMIT_MAX=2）含 429 CORS 验证
python scripts/qa_relay.py --base http://127.0.0.1:8788 --check-rate-limit

# 生产中转 HTTP 契约
python scripts/qa_relay.py --base https://guofu-rank-relay.pages.dev --origin https://tihaowei.github.io

# 全量浏览器验收（需上述本地中继与 8000 静态服务在运行）
python scripts/qa_browser.py --node <node.exe 路径>
```

当前浏览器验收为 83 项：真实上游 happy path、键盘与 skip link、简繁/主题持久化、浅深对比度、响应式无溢出、10 分类格式化、11 职业筛选、竞态取消、30 秒无自动轮询、XSS 文本渲染、带职业筛选的空态、加载骨架、首次/刷新失败恢复、429/超时、非法 URL 回退、触控尺寸、减少动态效果偏好与真实 429 CORS。线上另做了 17 项生产验收（真实 Pages 页面 + 生产中转，10 分类、11 职业、刷新、繁简、暗色、移动端无溢出、无直连上游与无控制台错误）。记录见 `docs/qa/acceptance-2026-12-24.md`、`docs/qa/browser-qa.log` 与 `docs/qa/live-browser-qa.log`，截图在同目录。

## 数据与历史边界

首版不启用历史功能：`src/config.js` 中 `features.history: false`，`docs/history-model.md` 只定义未来数据契约与 `HistoryStore` 接口，不包含采集器、数据库、cron 或历史页面。启用历史功能是后续独立变更，需要后端存储、回填和权限评审。

## 设计说明

界面刻意保持信息型工具站：浅色背景、系统字体、细分隔线、单一蓝色强调、无玻璃拟态/渐变/重阴影。具体 tokens 与组件状态见 [DESIGN.md](DESIGN.md)，产品边界见 [PRODUCT.md](PRODUCT.md)，上游与中继契约见 [docs/API.md](docs/API.md)。
