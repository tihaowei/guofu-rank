# RO-Guofu

独立的 **GUOFU 实时榜单与官方资料图鉴** 静态站。按分类和职业查看服务器前 30 名，并可从当前榜单点开玩家详情抽屉；另提供从官方公开静态包抽取的职业、技能、装备、卡片等 10 类资料图鉴。数据源时间、刷新状态和失败回退都交代清楚。

仓库名：`guofu-rank`（展示名 `RO-Guofu`）。

## 当前线上

- 站点：https://tihaowei.github.io/guofu-rank/
- 只读中转：https://guofu-rank-relay.pages.dev
- 仓库：https://github.com/tihaowei/guofu-rank （`main` 源码与文档，`gh-pages` 发布产物）
- 当前生产版本：`143edb6f7c`（2027-01-01 国服官方图鉴数据刷新：官方数据版本 `7a844635bfdb69b50afa30e5`，图鉴 11,687 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 961 / 道具 1,220 / 卡片 5,472 / 怪物 473 / 关卡 110 / 地图 45 / 宠物 56）；`gear-lookup` 装备 95 / 卡牌 327 / 技能 66，`local-usage` jobs 6 / pets 15 / equipment 95 / items 95 / cards 99 / skills 66 / talents 206，玩家快照 31 名；gh-pages `46d88691d0f7`，验收见 `docs/qa/acceptance-2026-12-25-redesign.md` 第 12 节；上一版 `9a8b39d184`（2026-12-29 玩家装备抓取刷新，官方数据版本 `20261224d`，图鉴 9,865 条（装备 846 / 道具 1,137 / 卡片 3,950 / 地图 45），`gear-lookup` 装备 95 / 卡牌 327 / 技能 66，玩家快照 31 名，gh-pages `71a0669beaed`）见第 11 节；2026-12-27 版本 `6ed5f33e1d`（当时 `gear-lookup` 装备 91 / 卡牌 282 / 技能 59，玩家快照 28 名，gh-pages `c46043fa9a41`）见第 10 节；2026-12-26 版本 `b5bfe55b31`（当时 `gear-lookup` 装备 93 / 卡牌 282 / 技能 60）见第 9 节；2026-12-25 全量中文译注版本 `86646b642c`（当时官方数据版本 `20261225H`，图鉴 9,952 条，gh-pages `678039d6417d`）见第 7 节，第 8 节为 GitHub Pages 重新启用记录；更早版本与重设计见同文档第 6 节及 `docs/qa/acceptance-2026-12-25-effects.md`。
- 已发布快照：`data/profiles.json` 累计 31 名玩家（2026-12-29 09:01–09:03Z 重新抓取 Top30 捕获 14/30 名玩家，更新 11 名既有玩家资料并新增 3 名（第三方、人体攻击、胁迫），其余 17 名既有玩家保留旧快照；当时大厅在线 41 人、Top30 在线 27 人；仅有被动监听期间进入大厅广播资料的 Top30 玩家可被捕获）

## 本轮重设计（2026-12-25）

用户全站严格审查后的 P0/P1/P2 重设计已全部落地，旧验收文档保留为历史记录，新记录见 `docs/qa/acceptance-2026-12-25-redesign.md`。

- **一屏一主任务**：榜单页主视图只服务“扫榜—筛榜—刷新”；图鉴页只服务“找条目—读官方资料”；玩家抽屉一次只显示一个分段。图鉴详情先完整展示官方资料与效果，只折叠原始/技术 JSON；抽屉顶部不再堆叠第二层 Hero。
- **单一强调色与三层表面**：浅色仅用页面底 `#f5f5f7`、内容面 `#ffffff`、次级面 `#fbfbfd`；深色 `#000000` / `#1d1d1f` / `#151517`。唯一强调色为苹果蓝（浅色 `#0071e3` / hover `#0077ed`，深色 `#2997ff` / `#4aa8ff`），绿色只保留给“服务器在线”状态点；红/橙色只用于错误与警告。取消渐变、玻璃拟态、重阴影与装饰性色块。
- **去胶囊、去卡片套卡片**：筛选、导航、meta、状态与列表改用文字/细线/留白分组，只保留 1px 浅灰分隔线；主内容是一块连续平面，不再在面板里再套带边框圆角卡片。保留小型圆角仅用于按钮、输入框、选中态与图片。
- **桌面与移动端页头**：桌面一行完成品牌、榜单/图鉴、语言和主题；≤720px 固定单行页头只保留“品牌 / 榜单·图鉴 / 筛选 / 更多”，语言与主题收进“更多”面板，筛选收进“筛选”面板，避免双行挤压。刷新按钮仍在榜单/图鉴/抽屉各自的数据 meta 行内，不藏进“更多”。
- **抽屉单任务与深链**：总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观一次只显示一页，吸顶分段导航保留各页滚动位置。URL 承载 `player`、`tab`、`slot`（并保留 `cat`/`job`）：打开、切换分段、选择装备槽位都写入浏览器历史；Esc 关闭；后退/前进恢复视图；关闭后焦点回到触发行，Tab 焦点在抽屉内循环；支持复制当前深链（Clipboard API，失败时退回隐藏 textarea + `execCommand`）。未知玩家名在页内显示“未找到”，不白屏；抽屉打开时背景 `inert`。
- **图鉴与本服快照关联**：新增 `data/wiki/local-usage.json`（`scripts/build_local_usage.py` 从 31 名玩家的公开快照离线聚合，不增加线上接口负担）。图鉴首页与详情合并“本榜持有玩家”为“本服玩家正在使用”，明确标注“来自本服快照（31 名玩家）”，展示去重玩家数、出现次数与玩家名；首页取使用最多的 18 个条目。该聚合与“官方资料”分区，不混作官方数据。
- **数据时间与分区刷新**：榜单 meta 行显示数据时间与手动刷新；刷新只更新榜单数据区，失败保留旧行。抽屉刷新只重新读取当前玩家的线上快照/中继，保留当前分段、槽位与滚动位置。图鉴 meta 条显示官方数据版本、构建数据时间与快照人数，手动刷新只拉取 `build.json`/`meta.json`/`index.json`/`local-usage.json` 与当前分类（详情再取当前条目），保留当前分段、搜索、排序、筛选与滚动位置；失败就地提示并保留旧数据。图鉴不轮询。
- **搜索、筛选与位置恢复**：图鉴 `/` 或 `Cmd/Ctrl+K` 聚焦首页搜索框，`Esc` 在输入框中先清空、再按一次离开搜索框。图鉴分类/搜索词/排序写入 hash（`q`/`sort`），从详情返回列表恢复筛选与滚动位置；列表“加载更多”的已加载数量与滚动位置通过 history state + `sessionStorage` 恢复，刷新页面也能恢复会话内的列表位置。
- **官方字段缺失口径**：官方未返回或官方数据缺失统一用次级灰字占位，不推测、不补值；简体官方文本缺失回退繁体，再缺则保留官方原文/原始 ID 并标注。官方效果、阶级效果、词缀、卡片全部用 `textContent` 渲染。
- **全量中文译注（非官方）**：全部 2,318 条带说明的记录（装备 902 / 道具 1,057 / 卡片 359，去重后 1,027 条唯一英文说明）中，2,169 条（984 条唯一译文文本）新增逐条中文意译字段 `descZh`（繁体）与 `descZhS`（简体），其余 149 条新装备/道具暂无译注并回退英文，正文全中文（`HP→生命`、`SP→魔力`、`DR→防御`、`DOT→持续伤害`、`STUN→眩晕`、`Type→类型`、`Signature ★→专属属性 ★`、`T6/T7/T8→6/7/8 阶` 等），仅官方名称后缀与无中文官方名的专名保留原样；官方 `desc`/`descS` 原文一字不改。详情与装备抽屉在中文界面显示译注正文并标注“非官方中文译注 · 官方原文为英文”，下方默认收起的“英文原文（官方）”`<details>` 逐字展示官方原文；缺译时显示“本站暂无中文译注”并直接展示英文；官方中文说明与空说明保持原口径。译文源文件 `data/wiki/desc-zh-source.json`（`schemaVersion:1`、`texts:{English:{zhS,zhT}}`，支持 `cat:id` 覆盖）由 `scripts/build_desc_zh.py` 合并进三类分类文件与 `gear-lookup.json`，`update_wiki.py` 每次重跑后自动调用，抓取更新不丢译文；`build_index()` 将官方 `desc` 与 `descZh`/`descZhS` 各前 240 字符纳入搜索文本。原始字段折叠面板标题统一为“原始字段（含非官方译注）”。
- **官方公式与查表**：`data/wiki/gear-lookup.json` 升级为 schemaVersion 3，携带官方静态效果、12 阶效果与 `wtypeName/wtypeNameS`。玩家装备基础属性按官方客户端公式计算（细节见下文与 `docs/API.md`）；卡片先按原始变体卡号查表、再按 `%10000` 基础卡号兜底；词缀按官方格式模板输出。`cardSlots` 保留在原始 JSON 与官方字段折叠区，不在主界面占一行：官方效果与合成部位已能完整回答“这张卡能插哪、产生什么效果”，重复列出历史卡槽字段会制造第二套口径。
- **质检基线**：本地生产构建 `qa_browser.py --skip-live --skip-real-429` 154 项全过、`qa_wiki_browser.py` 265 项全过、`qa_site.py` 生产模式 68 项全过（`--dev` 下仅 relay 本地配置断言 1 项预期差异）、Worker 单测 24 项全过、`qa_live_effects.py` 94 项全过（本地 dist + 生产 relay）；线上 `qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` 265 项全过、`qa_live_effects.py` 94 项全过（`FAILS=0 STATUS=PASS`，0 console/page error、0 坏响应、0 失败请求）；2026-12-29 日志与截图见 `docs/qa/qa-site-2026-12-29-refresh.log`、`docs/qa/worker-test-2026-12-29-refresh.log`、`docs/qa/local-browser-2026-12-29-refresh.log`、`docs/qa/local-wiki-browser-2026-12-29-refresh.log`、`docs/qa/local-effects-2026-12-29-refresh.log`、`docs/qa/local-refresh3-shots/`、`docs/qa/live-wiki-browser-2026-12-29-refresh.log`、`docs/qa/live-effects-2026-12-29-refresh.log`、`docs/qa/live-refresh3-shots/`、`docs/qa/syntax-check-2026-12-29-refresh.log`、`docs/qa/build-verify-2026-12-29-refresh.log` 与 `docs/qa/acceptance-2026-12-25-redesign.md` 第 11 节（2026-12-27 版本见同文档第 10 节；2026-12-25 全量中文译注版本见同文档第 7 节，上一轮 155/254/68/24 与 `docs/qa/live-fixes-shots/` 保留为历史）。

- **2027-01-01 官方图鉴刷新（已于 2027-01-02 发布）**：官方数据版本 `7a844635bfdb69b50afa30e5`，图鉴 11,687 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 961 / 道具 1,220 / 卡片 5,472 / 怪物 473 / 关卡 110 / 地图 45 / 宠物 56）；`gear-lookup` 装备 95 / 卡牌 327 / 技能 66（930,796 字节），`data/wiki/` 3,723 个文件 / 37,773,933 字节；gh-pages `46d88691d0f7`，线上版本 `143edb6f7c` 已匹配（builtAt `2027-01-01T16:05:03Z`）。本地 QA：`qa_site` 68/0、Worker 24/0、本地浏览器 154/0、图鉴浏览器 265/0、本地 `qa_live_effects` 94/0，日志 `docs/qa/*-2027-01-01-refresh.log`，截图 `docs/qa/local-2027-01-01-shots/`。线上 QA：`qa_live_effects` 94/0（`docs/qa/live-effects-2027-01-02-refresh.log`，截图 `docs/qa/live-2027-01-02-shots/`）、`qa_wiki_browser` 重跑 265/0（`docs/qa/live-wiki-browser-2027-01-02-refresh2.log`；首跑 1 项因图片请求被页面导航中止，线上资产返回 200，日志保留于 `...-refresh.log`）。验收见 `docs/qa/acceptance-2026-12-25-redesign.md` 第 12 节（含 12.5 发布与线上验收）。

## 范围

- 10 个榜单分类，11 个职业筛选项（全部 + 10 个基础职业）。
- 上游只返回前 30 名：保留“前 30 名 / 共 {total} 人”的明确标注，不做榜单分页。
- 首次打开、切换分类/职业、手动刷新时请求榜单；不做定时轮询，不做玩家历史库、任意名字搜索或计算器。官方资料图鉴是独立的静态数据入口（见下文“官方资料图鉴”）。
- 玩家详情抽屉：仅当前榜单（Top 30）的玩家名可点（原生按钮，键盘可达）；桌面右侧抽屉，≤720px 全屏；`?player=名字` 配合 `tab`/`slot`/`cat`/`job` 深链可复现当前视图；Esc 关闭、焦点循环并恢复到触发行、背景 `inert`。
- 详情优先读取随站点发布的公开累积快照 `data/profiles.json`（只保留 `name` / `look` / `p` / `capturedAt`）；快照未命中时再经只读中继 `GET /api/inspect?name=...` 获取，沿用官方 `/api/inspect` 的字段含义。抽屉以吸顶分段导航展示「总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观」六页；总览以等级/职业等级/Gearscore 三格与职业/进阶职业开头，未返回字段折叠为“官方未返回 N 项”，原始官方数据始终可展开，不推测或补造数值，`{ok:true}` 显示空态。
- 装备页为 10 槽两列紧凑网格 + 选中装备详情：官方图标、中文名、英文名/编号、精炼/品质/星级/物品等级/阶级、三列官方计算基础属性、官方说明与静态效果、按当前阶级显示的 ★ 效果、武器类型/职业限制、按官方格式输出的词缀、带缩略图/中文名/#ID/官方效果/图鉴链接的卡片行、状态与图鉴链接，原始装备数据折叠。`data/wiki/gear-lookup.json`（schemaVersion 3）把 itemId、卡片实例（原始变体卡号优先，`%10000` 基础卡号兜底）和技能词缀映射到图鉴条目，并附天赋/宠物/职业名称表；卡片与装备的官方效果按 `effectsS/effects`、`tierEffectsS/tierEffects` 逐条渲染，缺简体时回落繁体。名称优先取官方客户端内置繁体名称表（简体由官方 `zhcn.js` 转换），未收录 ID 回退原始记录并标注“官方未收录”。天赋按官方图鉴的职业/分支动态分组折叠，默认展开第一组；宠物显示官方名/英文名/图标与有值战绩。命中快照时“更新于 …”显示该玩家快照的 `capturedAt`，副标题保持“只读 · 来自 GUOFU 官方详情接口”。
- 详情支持手动刷新/重试与约 15 秒客户端缓存，不自动轮询、不批量预取。刷新只重新读取线上最新快照（缓存破坏参数）并查询只读中继，不触发服务器抓取；失败时保留已有资料并就地提示“刷新失败，仍显示已缓存/已发布的资料”，不把整页替换成错误态。
- 默认简体，支持繁简切换；默认跟随系统深浅色，可手动切换并记住选择。
- 公开只读中继（生产用 Cloudflare Pages Functions；本地开发用 `scripts/dev_relay.mjs`，另保留 `worker/` 的 Worker 版本），浏览器不直接访问上游，不转发或保存任何 GUOFU 登录 session/Cookie。

## 目录

```text
src/              静态站源文件（index.html / styles.css / app.js / i18n.js / config.js / favicon.svg / wiki.html / wiki.css / wiki.js）
data/             公开累积玩家资料快照 profiles.json（仅 name/look/p/capturedAt）与官方资料图鉴 data/wiki/
dist/             构建产物（不手改；由 scripts/build_pages.py 生成，包含 data/profiles.json 与 data/wiki/）
worker/           Cloudflare Worker 只读中继（src/index.js、wrangler.toml、test/worker.test.mjs）
scripts/          构建、QA、本地开发中继、WS 采集、快照合并与图鉴抽取脚本（含 build_local_usage.py / build_gear_lookup.py）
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
python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py scripts/qa_wiki_browser.py scripts/qa_live_effects.py scripts/update_profile_snapshot.py scripts/update_wiki.py scripts/build_gear_lookup.py scripts/build_local_usage.py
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

2026-12-25 全量中文译注验收（当时官方数据版本 `20261225H`，生产版本 `86646b642c`）：本地生产 dist 的 `qa_wiki_browser.py` 265 项、`qa_browser.py --skip-live --skip-real-429` 154 项、`qa_live_effects.py` 94 项（`FAILS=0 STATUS=PASS`）、`qa_site.py` 68 项、Worker 单测 24 项全部通过；线上 `qa_wiki_browser.py --url https://tihaowei.github.io/guofu-rank` 265 项全过，线上 `qa_live_effects.py` 94 项全过（0 console/page error、0 坏响应、0 失败请求，请求主机仅 `guofu-rank-relay.pages.dev` 与 `tihaowei.github.io`），另有 35 项线上译注专项检查（13002/5022/4001/5004372、官方原文折叠逐字校验、原始字段面板、简繁切换、深色、移动端无溢出）。新增覆盖：13002 中文译注正文（“尼芙菲姆郊外”“专属属性 ★”）与非官方标注、默认收起的“英文原文（官方）”折叠区及展开后官方原文逐字一致、原始字段面板标题“原始字段（含非官方译注）”与 `desc`/`descS`/`descZh`/`descZhS`、5022 空说明无折叠区、缺译兜底、官方中文说明不挂非官方标注、中文译注关键词搜索命中、简繁译文切换与移动端译注不溢出。构建日志 `docs/qa/prod-build-2026-12-25-desc-zh.log`；本地日志 `docs/qa/local-wiki-browser-2026-12-25-desc-zh.log`、`docs/qa/local-browser-2026-12-25-desc-zh.log`、`docs/qa/local-live-effects-2026-12-25-desc-zh.log`，本地截图 `docs/qa/local-desc-zh-shots/`；线上日志 `docs/qa/live-desc-zh.log`、`docs/qa/live-wiki-browser-2026-12-25-desc-zh.log`、`docs/qa/live-desc-zh-browser.log`，线上截图 `docs/qa/live-desc-zh-shots/`；发布日志 `docs/qa/deploy-ghpages-2026-12-25-desc-zh.log`、`docs/qa/deploy-main-2026-12-25-desc-zh.log`。完整记录见 `docs/qa/acceptance-2026-12-25-redesign.md` 第 7 节。

上一轮验收（2026-12-25 后续修复，历史）：榜单/详情浏览器生产 dist（`--skip-live`）155 项、dev 完整基线 182 项（真实上游 happy path、键盘与 skip link、简繁/主题持久化、浅深对比度、响应式无溢出、移动端页头直达榜单/图鉴与“更多”主题同步、10 分类格式化、11 职业筛选、竞态取消、无自动轮询、XSS 文本渲染、加载/刷新失败恢复、429/超时、玩家详情抽屉分段导航、深链 tab/slot 历史/焦点恢复/复制链接、未知玩家页内空态、装备官方计算基础属性/词缀/阶级 ★ 效果/卡片官方效果/图鉴链接、天赋分组与未知回退、mock 完整字段与 `{ok:true}`/404/429/502/超时/非法响应、快照优先与回退）；图鉴浏览器专项 254 项（10 类列表与详情、跨类关联、搜索/深链/原始字段、键盘与焦点、简繁与深浅色、390×844 无溢出、无 404/error/外部请求，并校验装备命名基础属性/官方说明/静态效果/12 阶阶级效果、`<NAVI>` 清洗与英文说明提示、卡片官方效果与合成部位中文、本服聚合、数据时间与刷新、`/` 与 `Ctrl/Cmd+K` 快捷键、筛选写 URL 与返回恢复、加载更多后的滚动恢复、分区刷新保留状态、移动端页头主导航可点）；静态站点检查生产 68 项全过（`--dev --allow-local` 下 1 项 relay 配置断言预期差异）、Worker 单测 24 项、本地中继契约 21 项（低限流 429 场景 22 项）。本轮生产构建日志见 `docs/qa/prod-build-2026-12-25-fixes.log`，本地验收日志见 `docs/qa/prod-site-qa-2026-12-25-fixes.log`、`docs/qa/local-browser-2026-12-25-fixes.log`、`docs/qa/local-wiki-browser-2026-12-25-fixes.log`、`docs/qa/local-live-effects-2026-12-25-fixes.log`；线上验收日志见 `docs/qa/live-fixes-browser.log`、截图 `docs/qa/live-fixes-shots/`，线上验收 87 项全过；完整记录见 `docs/qa/acceptance-2026-12-25-redesign.md` 第 6 节，上一轮重设计验收见同一文件第 1–5 节，更早见 `docs/qa/acceptance-2026-12-25-effects.md` 及更早记录。

中继使用 `caches.default` 做按玩家约 15 秒的短缓存，缓存是 Cloudflare 边缘节点本地的；连续请求偶尔落到不同 colo（`CF-Ray` 不同）时首次可能为 `MISS`，`scripts/qa_relay.py` 因此最多做 6 次探测，命中 `HIT` 且响应内容一致即通过。

## 官方资料图鉴

`wiki.html` 是同站只读的官方资料图鉴，覆盖职业、技能、天赋、装备、道具、卡片、怪物、关卡、地图、宠物 10 类；当前（2027-01-01 官方刷新，已于 2027-01-02 发布，gh-pages `46d88691d0f7`）数据版本 `7a844635bfdb69b50afa30e5`、共 11,687 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 961 / 道具 1,220 / 卡片 5,472 / 怪物 473 / 关卡 110 / 地图 45 / 宠物 56）。数据从 GUOFU 官方公开静态包与资源清单抽取为 `data/wiki/meta.json`、`data/wiki/index.json`、10 个分类 JSON、`data/wiki/gear-lookup.json`（详情抽屉用的精简查表，schemaVersion 3：装备 95 / 卡片 327 / 技能 66 / 天赋 3,013 / 宠物 56 / 职业 40，930,796 字节，equipment 与 cards 含 `descZh`/`descZhS`）、`data/wiki/local-usage.json`（基于 31 名玩家快照的本服使用聚合，schemaVersion 1，jobs 6 / pets 15 / equipment 95 / items 95 / cards 99 / skills 66 / talents 206，93,667 字节）与 `data/wiki/assets/` 图片，由 `scripts/update_wiki.py`、`scripts/build_gear_lookup.py` 与 `scripts/build_local_usage.py` 手工更新；构建产物 `data/wiki/` 当前为 3,723 个文件、37,773,933 字节。卡片 5,472 条全部带官方效果（简体效果 4,910 条，其余回退繁体），装备 961 条中 58 条带静态效果、798 条带 12 阶效果、502 条带武器类型（简体 344 条）；图鉴与查表名称优先采用官方客户端内置的繁体中文名称表，简体由官方 `zhcn.js` 转换表生成；未覆盖的名称保留官方英文原文并标注，不做机器翻译或补造。官方说明中的 `<NAVI>…<INFO>…</INFO></NAVI>` 导航标记在数据层清洗为可读的 `Name (map x,y)`。带说明的 2,318 条记录（装备 902 / 道具 1,057 / 卡片 359，去重后 1,027 条唯一英文说明）中，2,169 条带有非官方中文译注：`descZh`（繁体）与 `descZhS`（简体）来自 `data/wiki/desc-zh-source.json`（984 条唯一译文文本），界面标注“非官方中文译注 · 官方原文为英文”并把官方英文原文放进默认收起的 `<details>`；其余 149 条新装备/道具暂无译注，显示英文原文；官方中文说明不挂非官方标注。NPC/任务/剧情正文没有官方结构化数据，不收录。字段、路由与限制详见 [docs/WIKI.md](docs/WIKI.md)。

```powershell
python scripts/update_wiki.py                 # 重新抽取官方公开静态包，默认复用已下载图片
python scripts/update_wiki.py --refresh-assets
python scripts/update_wiki.py --reindex-only  # 不联网，仅从本地分类文件重建 index/meta 计数/gear-lookup（含译注合并）
python scripts/build_desc_zh.py               # 单独把 desc-zh-source.json 合并进分类文件并校验
python scripts/build_gear_lookup.py           # 重建 schema 3 查表（update_wiki.py 也会调用）
python scripts/build_local_usage.py           # 从 data/profiles.json 重建本服使用聚合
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
