# RO-Guofu

独立的 **GUOFU 实时榜单与官方资料图鉴** 静态站。按分类和职业查看服务器前 30 名，并可从当前榜单点开玩家详情抽屉；另提供从官方公开静态包抽取的职业、技能、装备、卡片等 10 类资料图鉴。数据源时间、刷新状态和失败回退都交代清楚。

仓库名：`guofu-rank`（展示名 `RO-Guofu`）。

## 当前线上

- 站点：https://tihaowei.github.io/guofu-rank/
- 只读中转：https://guofu-rank-relay.pages.dev
- 仓库：https://github.com/tihaowei/guofu-rank （`main` 源码与文档，`gh-pages` 发布产物）
- 当前生产版本：`0b15ac8a54`（2026-12-25 玩家详情抽屉信息层级重做：吸顶分段导航、三格关键数据摘要、未返回字段折叠、装备页与天赋分组展示；图鉴与查表名称按官方中文名称表补全；快照优先与官方资料图鉴沿用；本地与线上验收详见 `docs/qa/acceptance-2026-12-25-player-drawer.md`）
- 已发布快照：`data/profiles.json` 累计 27 名玩家（2026-12-24 本轮抓取 17/30；未取得 `#21 来打来打`、`asd`（旧榜 `#25` / 本轮 `#26`）、`#30 ETJUN`，仅有被动监听期间进入大厅广播资料的 Top30 玩家可被捕获）

## 范围

- 10 个榜单分类，11 个职业筛选项（全部 + 10 个基础职业）。
- 上游只返回前 30 名：保留榜单分页不做的限制，在页面上明确标注 `前 30 名 / 共 {total} 人`。
- 首次打开、切换分类/职业、手动刷新时请求榜单；不做定时轮询，不做玩家历史库、任意名字搜索或计算器。官方资料图鉴是独立的静态数据入口（见下文「官方资料图鉴」）。
- 玩家详情抽屉：仅当前榜单（Top 30）的玩家名可点（原生按钮，键盘可达）；桌面右侧抽屉，≤720px 全屏；`?player=名字` 保留 `cat`/`job` 深链；Esc 关闭、焦点循环并恢复到触发行、背景 `inert`。
- 详情优先读取随站点发布的公开累积快照 `data/profiles.json`（包含 `name` / `look` / `p` / `capturedAt`）；快照未命中时再经只读中继 `GET /api/inspect?name=...` 获取，沿用官方 `/api/inspect` 的字段含义，在抽屉顶部以吸顶分段导航展示「总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观」六页，一次只显示一页并保留各页滚动位置，移动端标签横向排列且全部可见；抽屉顶部合并为玩家名首字 monogram、玩家名与“只读 · 来自 GUOFU 官方详情接口”，更新时间与刷新按钮降为一行 12px meta。总览只列有值字段：等级/职业等级/Gearscore 三格关键数据、职业与进阶职业；未返回字段折叠为“官方未返回 N 项”，展开后逐项显示，原始官方数据始终可展开，不推测或补造数值，`{ok:true}` 显示空态。装备页为 10 槽两列紧凑网格 + 选中装备详情卡（官方图标、中文名、英文名、精炼/品质/星级/物品等级/阶级、三列基础属性、两列表格化词缀、带缩略图的卡片行、状态与图鉴链接，原始装备数据折叠）；`data/wiki/gear-lookup.json`（schemaVersion 2）把 itemId、卡片实例（`%10000`）和技能词缀映射到图鉴条目，并附天赋/宠物/职业名称表。名称优先取官方客户端内置的繁体中文名称表（简体由官方 `zhcn.js` 转换表生成），官方未收录的 ID 回退为原始记录并标注“官方未收录”。天赋页按官方天赋图鉴的职业/分支动态分组折叠，默认只展开第一组，每条显示官方中文名称与当前等级，原始 ID 收入原始数据；宠物页显示官方宠物名、英文名与图标，战绩有值字段直接展示，未返回字段折叠。命中快照时，抽屉的“更新于 …”显示该玩家资料快照的抓取时间，副标题保持“只读 · 来自 GUOFU 官方详情接口”。
- 详情支持手动刷新/重试与约 15 秒客户端缓存，不自动轮询、不批量预取。刷新会重新读取线上最新快照（带缓存破坏参数）并查询只读中继，不触发服务器抓取；若当前展示的是快照资料而刷新失败，保留已有资料并显示“刷新失败，仍显示已缓存/已发布的资料”，不替换成整块错误态。
- 默认简体，支持繁简切换；默认跟随系统深浅色，可手动切换并记住选择。
- 公开只读中继（生产用 Cloudflare Pages Functions；本地开发用 `scripts/dev_relay.mjs`，另保留 `worker/` 的 Worker 版本），浏览器不直接访问上游，不转发或保存任何 GUOFU 登录 session/Cookie。

## 目录

```text
src/              静态站源文件（index.html / styles.css / app.js / i18n.js / config.js / favicon.svg / wiki.html / wiki.css / wiki.js）
data/             公开累积玩家资料快照 profiles.json（仅 name/look/p/capturedAt）与官方资料图鉴 data/wiki/
dist/             构建产物（不手改；由 scripts/build_pages.py 生成，包含 data/profiles.json 与 data/wiki/）
worker/           Cloudflare Worker 只读中继（src/index.js、wrangler.toml、test/worker.test.mjs）
scripts/          构建、QA、本地开发中继、WS 采集、快照合并与图鉴抽取脚本
docs/             API 契约、图鉴数据说明、历史模型设计、WS 资料抓取记录、脱敏样例与 QA 验收记录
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

# 浏览器打开 http://127.0.0.1:8000/ ，图鉴在 http://127.0.0.1:8000/wiki.html
```

开发构建会把 `relayBase` 设为 `http://127.0.0.1:8787`，并在 `dist/build.json` 里标记 `"dev": true`。本地中继只监听 `127.0.0.1`，只允许白名单 Origin（默认 `http://localhost:8000`、`http://127.0.0.1:8000`），方法只放行 `GET` 与 `OPTIONS`，路径只放行 `/api/rank` 与 `/api/inspect`。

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
3. 校验 `data/profiles.json` 的 schema 与公开字段（拒绝 `look.cid`），校验 `data/wiki/` 的 meta/index/10 类数据与资源路径，按源文件 + 最终配置 + 快照 + 图鉴字节计算 10 位构建版本；写入 `dist/build.json` 的文件大小与 SHA-256。
4. 给 HTML 的 CSS/favicon/config/app/wiki 引用和 `app.js` 里的 `i18n.js` 导入追加 `?v=<version>`，替换 `__BUILD_VERSION__`。
5. 清空并重写 `dist/`，把快照复制到 `dist/data/profiles.json`、把图鉴复制到 `dist/data/wiki/`，拒绝残留占位符或指向旧站的字符串。

发布 GitHub Pages 时，将 `dist/` 内容推到目标仓库的 Pages 分支。当前仓库为 `tihaowei/guofu-rank`：`main` 保存源码、文档与 QA 记录，`gh-pages` 只保存 `dist/` 的全量静态产物（含 `wiki.html`、`data/wiki/`、`data/profiles.json`）与空 `.nojekyll`，Pages source 指向 `gh-pages /`，线上地址为 https://tihaowei.github.io/guofu-rank/ 。发布前必须运行 `scripts/qa_site.py`、`scripts/qa_browser.py`、`scripts/qa_wiki_browser.py` 与 `worker/test/worker.test.mjs`；发布后对真实 Pages URL 与中转 URL 做线上验收，并把记录与截图保存到 `docs/qa/`。

## 中继部署

`worker/wrangler.toml` 已给出变量；`ALLOWED_ORIGINS` 默认包含 `https://tihaowei.github.io` 和本地开发 Origin。部署时按实际 GitHub Pages 用户名/域名、Worker 子域调整。

```powershell
# Worker 备用方案（需要本机已安装 wrangler 并登录 Cloudflare）
wrangler deploy --config worker/wrangler.toml
```

生产主用 Cloudflare Pages Functions（项目 `guofu-rank-relay`，地址 `https://guofu-rank-relay.pages.dev`）：`scripts/build_relay_pages.py` 把 `worker/src/index.js` 复制为 `relay_pages_dist/_worker.js`，再用下面的命令上传；当前线上构建的 `_worker.js` SHA-256 前 16 位为 `1c5730d16712b041`（部署地址 `https://a5b7e733.guofu-rank-relay.pages.dev`）。

```powershell
python scripts/build_relay_pages.py
wrangler pages deploy relay_pages_dist --project-name guofu-rank-relay --branch main
```

Cloudflare 无法 fetch 纯 IP 字面量（返回 403 `error code: 1003`），因此 Pages 项目变量 `UPSTREAM_BASE` 与 `worker/wrangler.toml` 都改用 `http://45.207.215.237.sslip.io:3002`（通配 DNS `45-207-215-237.sslip.io` 解析到同一 IP）；`worker/src/index.js` 同时把配置里的 IPv4 字面量自动归一化为 sslip.io 主机名。部署后把 `https://guofu-rank-relay.pages.dev` 传给 `build_pages.py --relay-base` 重新构建 Pages。

## QA 命令

```powershell
python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py scripts/qa_wiki_browser.py scripts/update_profile_snapshot.py scripts/update_wiki.py
node --check worker/src/index.js
node --check scripts/dev_relay.mjs
node --check scripts/capture_ws_profiles.mjs
node worker/test/worker.test.mjs
Get-Content -Raw src\app.js | node --input-type=module --check
Get-Content -Raw src\i18n.js | node --input-type=module --check
Get-Content -Raw src\wiki.js | node --input-type=module --check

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

# 图鉴专用浏览器验收（静态服务已启动；默认地址 http://127.0.0.1:8010）
python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000
```

当前本地验收：榜单/详情浏览器 175 项（真实上游 happy path、键盘与 skip link、简繁/主题持久化、浅深对比度、响应式无溢出、10 分类格式化、11 职业筛选、竞态取消、30 秒无自动轮询、XSS 文本渲染、带职业筛选的空态、加载骨架、首次/刷新失败恢复、429/超时、非法 URL 回退、触控尺寸、减少动态效果偏好、玩家详情抽屉分段导航/三格关键数据/缺失折叠/原始数据/键盘切换、装备页与天赋分组/名称映射/未知回退/图鉴链接/重试、mock 完整字段与 `{ok:true}`/404/429/502/超时/非法响应、刷新失败、15 秒缓存与手动刷新、快照优先与未命中回退、快照并行刷新与失败保留、快照时间行）；图鉴浏览器专项 222 项（10 类列表与详情、跨类关联、搜索/深链/原始字段、键盘与焦点、简繁与深浅色、390×844 无溢出、无 404/error/外部请求，并校验简繁条目标题与描述按 `name/nameS`、`desc/descS` 正确切换）；另有静态站点检查 64 项（本地开发与生产各一次）、24 项 Worker 单测、21 项本地中继契约检查（低限流 429 场景 22 项）。线上验收：116 项通过（`docs/qa/live-browser-visual.log`：线上版本与 `gh-pages` tree blob SHA 全量对照、榜单首页、`0o弑o0` 抽屉六页分段导航、三格关键数据、装备 10 槽与 #5022/#4372 中文名映射、天赋四组、素质、宠物与外观、缺失折叠、原始数据、键盘切换、简繁/深浅色及刷新持久化、390×844 无溢出、图鉴回归）；线上截图见 `docs/qa/live-gear-desktop.png`、`live-gear-desktop-detail.png`、`live-gear-desktop-talents.png`、`live-gear-desktop-hant-dark.png`、`live-gear-desktop-hant-dark-detail.png`、`live-gear-mobile.png`、`live-gear-mobile-detail.png`、`live-gear-mobile-talents.png`、`live-gear-mobile-hant-dark.png`、`live-gear-mobile-hant-dark-detail.png`、`live-gear-wiki-card.png`、`live-gear-wiki-equipment.png`；历史版本日志与截图保留为 `docs/qa/live-browser-snapshot.log`、`docs/qa/live-browser-wiki.log`、`docs/qa/live-browser-gear.log` 及对应历史截图。本地日志见 `docs/qa/browser-qa-v2.log`、`docs/qa/wiki-browser-qa-v2.log`、`docs/qa/site-qa-dev-v2.log`、`docs/qa/site-qa-prod-v2.log`、`docs/qa/worker-tests-v2.log`、`docs/qa/relay-qa-v2.log`、`docs/qa/prod-build-v2.log`、`docs/qa/live-browser-visual.log`；验收记录见 `docs/qa/acceptance-2026-12-25-player-drawer.md`（上一轮见 `docs/qa/acceptance-2026-12-25-gear-viewer.md`，图鉴验收见 `docs/qa/acceptance-2026-12-24-wiki.md`，快照验收见 `docs/qa/acceptance-2026-12-24-snapshot.md`）。

中继使用 `caches.default` 做按玩家约 15 秒的短缓存，缓存是 Cloudflare 边缘节点本地的；连续请求偶尔落到不同 colo（`CF-Ray` 不同）时首次可能为 `MISS`，`scripts/qa_relay.py` 因此最多做 6 次探测，命中 `HIT` 且响应内容一致即通过。

## 官方资料图鉴

`wiki.html` 是同站只读的官方资料图鉴，覆盖职业、技能、天赋、装备、道具、卡片、怪物、关卡、地图、宠物 10 类，当前数据版本 `20261224d`、共 9,865 条。数据从 GUOFU 官方公开静态包与资源清单抽取为 `data/wiki/meta.json`、`data/wiki/index.json`、10 个分类 JSON、`data/wiki/gear-lookup.json`（详情抽屉用的精简查表，schemaVersion 2：装备/卡片/技能/天赋/宠物/职业名称，643,208 字节）与 `data/wiki/assets/` 图片，由 `scripts/update_wiki.py` 与 `scripts/build_gear_lookup.py` 手工更新；构建产物 `data/wiki/` 当前为 3,420 个文件、26,624,056 字节。图鉴与查表的名称优先采用官方客户端内置的繁体中文名称表，简体由官方 `zhcn.js` 转换表生成；未覆盖的名称保留官方英文原文并标注，不做机器翻译或补造；NPC/任务/剧情正文没有官方结构化数据，不收录。字段、路由与限制详见 [docs/WIKI.md](docs/WIKI.md)。

```powershell
python scripts/update_wiki.py                 # 重新抽取官方公开静态包，默认复用已下载图片
python scripts/update_wiki.py --refresh-assets
```

## 玩家详情与登录态

玩家详情使用与榜单相同的只读中转：`GET /api/inspect?name=<URL 编码玩家名>`。中继只校验 `name`（1–128 字符、非空白、无控制字符）、按该玩家做约 15 秒短缓存，并把上游的 `{ok:true}` 空态、404、429、502、超时、非法 JSON/形状映射为稳定错误码；不接受写方法，不接收或转发任何 Cookie / Authorization。

## 已发布玩家资料快照

`data/profiles.json` 是随站点发布的公开只读快照，结构为 `{"schemaVersion":1,"generatedAt":"...","players":{"<精确玩家名>":{"name","look","p","capturedAt"}}}`。每个玩家只保留公开展示字段：`name`、`look`（剔除 `look.cid`）、`p` 与各自的 ISO 8601 `capturedAt`；原始 WS 帧的 `t`、`id` 及浏览器会话凭据都不进入仓库或构建产物。前端先读取 `data/profiles.json`（带 `cache:'no-store'`/缓存破坏参数），命中后直接展示并把抽屉时间行显示为该玩家快照的 `capturedAt`；未命中时才走只读中继 `/api/inspect`。

快照按精确名字累积合并，`CANGKU` 与 `cangku` 视为不同玩家；新抓到的同名玩家覆盖资料并更新 `capturedAt`，本轮未抓到的老玩家继续保留。手动发布流程是：重跑 `scripts/capture_ws_profiles.mjs` 得到原始 `capture.json` → 用 `scripts/update_profile_snapshot.py capture.json` 合并到 `data/profiles.json` → 生产构建 → `qa_site.py` → 发布 `gh-pages`。脚本与构建都不会触发服务器抓取、定时任务或写上游。

```powershell
python scripts/update_profile_snapshot.py captures\run1
# 可一次传入多份 capture.json；已有 data/profiles.json 会自动作为基底保留
python scripts/update_profile_snapshot.py captures\run1 captures\run2 --out data\profiles.json
```

玩家名等文本只用 `textContent` 渲染；任意榜单出现同名玩家时沿用同一份快照资料。原始抓取含真实昵称与角色 id，只留在私有工作目录，不提交仓库。

上游当前没有注册 `/api/inspect` HTTP 路由（未注册的 `/api/*` 一律返回 `200 {"ok":true}`），带测试账号 session 请求也相同；官方前端主包要求 `{name, look, p}` 才显示详情，因此未命中快照的老玩家目前如实显示“官方未返回详情”。本地完整详情验收使用 `scripts/qa_browser.py` 中注入的 mock 快照与 mock 中继 fixture；任何 GUOFU session / Cookie / 密码都不进入站点、构建产物或仓库。

## 玩家资料采集（主城 WS 广播）

官方“查看玩家”菜单通过主城 WebSocket 发 `{"t":"inspect","id":...}`，实测服务端只对聊天/队友等关系返回资料，对榜单上的陌生玩家不回包；但同一大厅的客户端会收到服务端广播的完整资料帧 `{"t":"profile","id","name","look","p"}`（`p` 即官方详情结构）。`scripts/capture_ws_profiles.mjs` 因此只登录长期测试账号、进入大厅并被动监听 Top30 玩家的 profile 广播，不发送 inspect，也不做加好友、聊天、组队、交易或移动操作。

```powershell
$env:RO_NAME='<测试账号>'; $env:RO_PASS='<密码>'
node scripts/capture_ws_profiles.mjs                 # 默认最长 900 秒，抓满 Top30 提前退出
node scripts/capture_ws_profiles.mjs captures\run1   # 指定输出目录
```

可选环境变量：`RO_CHAR_NAME`（默认 `tihao11`）、`RO_CHAR_LOOK`（JSON 外观）、`RO_CAPTURE_SECONDS`、`RO_STOP_WHEN_COMPLETE`、`RO_PROGRESS_MS`。输出 `capture.json` 含榜单快照、覆盖/缺失与原始 profile 帧；真实抓取含玩家昵称和角色 id，默认输出目录 `docs/samples/ws-capture-*/` 已加入 `.gitignore`，不要提交。字段结构、方法、限制与 2026-12-24 实测覆盖率见 [docs/ws-profile-capture.md](docs/ws-profile-capture.md)，脱敏后的完整字段样例见 [docs/samples/ws-profile-sample.json](docs/samples/ws-profile-sample.json)。采集完成后按上一节用 `scripts/update_profile_snapshot.py` 合并到公开快照并随站点发布；`capture.json` 本身不是发布产物。

## 数据与历史边界

不启用历史功能：`src/config.js` 中 `features.history: false`，`docs/history-model.md` 只定义未来数据契约与 `HistoryStore` 接口，不包含采集器、数据库、cron 或历史页面。启用历史功能是后续独立变更，需要后端存储、回填和权限评审。

## 设计说明

界面刻意保持信息型工具站：浅色背景、系统字体、细分隔线、单一蓝色强调、无玻璃拟态/渐变/重阴影。具体 tokens 与组件状态见 [DESIGN.md](DESIGN.md)，产品边界见 [PRODUCT.md](PRODUCT.md)，上游与中继契约见 [docs/API.md](docs/API.md)。
