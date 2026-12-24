# 官方资料图鉴上线验收记录（2026-12-24）

工作区：`C:\Users\T\Documents\deepseek-harness\guofu-rank`

## 结论

站点已新增随 GitHub Pages 发布的只读「官方资料图鉴」：从 GUOFU 官方公开静态模块与资源清单抽取 10 类、9,865 条数据与 3,407 个图片等资源文件，生成独立 `wiki.html`，不改动榜单与玩家详情抽屉的既有行为。本地全量 QA 已通过，生产构建为 `24fd2291de`，线上部署与浏览器验收结果见下文。

| 项目 | 地址 |
| --- | --- |
| 线上榜单 | https://tihaowei.github.io/guofu-rank/ |
| 线上图鉴 | https://tihaowei.github.io/guofu-rank/wiki.html |
| 生产中转（Cloudflare Pages Functions） | https://guofu-rank-relay.pages.dev |
| 代码仓库 | https://github.com/tihaowei/guofu-rank （`main` = 源码/文档/QA 记录；`gh-pages` = 构建产物） |

- 生产构建版本：`24fd2291de`，`dev=false`，`relayBase=https://guofu-rank-relay.pages.dev`，产物 11 个文件（含 `wiki.html/css/js`、`data/profiles.json` 与 `data/wiki/` 3,419 文件）。
- `gh-pages` 发布 commit：`0ae2d8d78a4e904b9414a73a3f37fe8d14ed52c8`，含 3,430 个 dist 文件 + `.nojekyll`。
- `main` 发布提交：`2c96c8818721747b996188ed31217441c339cd12`（源码、文档、QA 记录与 `data/wiki/`；其后仅补记本验收提交与部署日志）。
- 中继 Worker 本轮未改动，沿用现有生产部署。

## 数据（官方公开静态包）

- 数据版本：`20261224d`，生成文件：`data/wiki/meta.json`、`index.json`、10 个分类 JSON 与 `data/wiki/assets/`。
- 条目总计 **9,865**：职业 40、技能 297、天赋 3,013、装备 846、道具 1,137、卡片 3,950、怪物 384、关卡 97、地图 45、宠物 56；搜索索引同数。
- 资源：`data/wiki` 共 3,419 个文件、25,765,010 字节（12 个 JSON + 3,407 个图片等资源文件）；`dist/build.json` 的 `wiki.sha256=4c873e6835b492bdb6ac092347a9e443360c56a9c741551e96035a6ce072a433`。
- 来源仅为官方公开静态模块与资源清单 `assets/manifest.json`，不读取登录接口、角色、榜单私有数据或会话；抽取脚本 `scripts/update_wiki.py` 不需要账号、密码、token 或 relay。
- 中文只采用官方静态数据已有的 `name/nameS`、`desc/descS`；缺失官方中文的条目保留英文原文并标注，不做机器翻译；NPC/任务/剧情正文未收录，不补造字段。
- 数据为手动更新快照，不是实时同步；当前 `source.version` 可在 `data/wiki/meta.json` 追溯。

## 实现

- 新增 `wiki.html` / `wiki.css` / `wiki.js`：图鉴首页 10 个分类卡片与「榜单在用」条；`#wiki/<cat>` 分类列表、`#wiki/<cat>/<id>` 详情、`#wiki/search/<query>` 搜索；详情含官方字段、关联条目、本榜持有玩家（若在公开 Top30 快照中命中）与原始官方数据折叠块。
- 入口：榜单与图鉴页顶栏均新增「图鉴 / 圖鑑」导航链接；沿用现有简繁与浅/深色设置，切换不重新请求；搜索与详情全部用 `textContent` 渲染。
- 简繁条目内容按官方字段切换：简体优先 `nameS/descS`、回退 `name/desc`；繁体优先 `name/desc`、回退 `nameS/descS`；分支名/描述与关联条目、榜单在用同步处理，避免“简体界面显示繁体名”的错位。
- 运行时仅请求本站 `data/wiki/` 静态 JSON 与 `data/wiki/assets/` 图片，不请求官方站点、不调用 `/api/inspect`，不需要登录；移动端 ≤720px 单列，无页面级横向溢出。
- `scripts/update_wiki.py` 从官方公开静态包与资源清单抽取并下载图片（支持 `--refresh-assets`、`--max-workers`）；`scripts/build_pages.py` 校验 wiki 元数据/计数/索引/资源路径，复制 `data/wiki/` 并把其 SHA-256 计入构建版本；`scripts/qa_site.py` 增补 wiki 文件、计数、资源与文档契约检查。
- 新增 `scripts/qa_wiki_browser.py` 专用浏览器验收；`README.md`、`docs/WIKI.md`、`docs/API.md`、`PRODUCT.md`、`DESIGN.md` 已同步说明。

## 本地 QA 结果

| 检查 | 命令 | 结果 | 日志 |
| --- | --- | --- | --- |
| Python 语法 | `python -m py_compile scripts/build_pages.py scripts/qa_site.py scripts/qa_relay.py scripts/qa_browser.py scripts/qa_wiki_browser.py scripts/update_profile_snapshot.py scripts/update_wiki.py` | 通过 | — |
| 榜单/详情静态与契约（本地开发） | `python scripts/qa_site.py --allow-local` | `QA_SITE CHECKS=59 FAILS=0` | `docs/qa/site-qa-wiki.log` |
| Worker 单测 | `node worker/test/worker.test.mjs` | `WORKER_TESTS PASS=24 FAIL=0` | `docs/qa/worker-tests-wiki.log` |
| 中继 HTTP（8787） | `python scripts/qa_relay.py --base http://127.0.0.1:8787` | `QA_RELAY CHECKS=21 FAILS=0` | `docs/qa/relay-qa-8787-wiki.log` |
| 榜单/详情浏览器全量（本地） | `python scripts/qa_browser.py --page-url http://127.0.0.1:8000/ --node <node.exe>` | `BROWSER_QA CHECKS=157 FAILS=0` | `docs/qa/browser-qa-wiki.log` |
| 图鉴浏览器专项（本地） | `python scripts/qa_wiki_browser.py --url http://127.0.0.1:8010` | `WIKI_BROWSER CHECKS=222 FAILS=0` | `docs/qa/wiki-browser-qa.log` |
| 生产构建 | `python scripts/build_pages.py --relay-base https://guofu-rank-relay.pages.dev` | `BUILD OK version=24fd2291de files=11 wikiFiles=3419` | `docs/qa/prod-build-wiki.log` |
| 静态与契约（生产） | `python scripts/qa_site.py` | `QA_SITE CHECKS=59 FAILS=0` | `docs/qa/site-qa-wiki-prod.log` |

图鉴专用验收覆盖：首页 10 类、全部 10 类列表与详情、跨类关联链接、搜索（中英文/ID）、深链、原始字段、榜单在用与持有玩家、键盘 skip link 与焦点、Esc/无效路由空态、简繁、深浅色、390×844 无横向溢出、无 404、无 console/page error、无外部或中继请求。

## 线上验收（59 项，0 失败）

- `docs/qa/live-browser-wiki.log`：`LIVE_WIKI CHECKS=59 FAILS=0`，目标 https://tihaowei.github.io/guofu-rank/wiki.html ，验证 `build.json` 版本 `24fd2291de`、`dev=false`、`wiki.files=3419`、`indexCount=9865` 与 10 类计数。
- 12 个 wiki JSON 的线上 `Content-Length` 全部匹配本地；`meta.json`、`jobs.json` 下载后 SHA-256 与本地一致；GitHub API 读取 `gh-pages` ref 指向 `0ae2d8d...`、tree `cf84ab...`，3,430 个 dist 文件 blob SHA 与本地逐字节一致，唯一额外文件为 `.nojekyll`。
- 桌面 1440：榜单 30 行与导航正常，图鉴首页 10 类卡片、「上榜在用」条、搜索 `poring`、深链 `#wiki/jobs/super_novice`、官方字段（阶级 / 阶数 / 生命 / 速度 / 护甲 / 成长类型）、图标加载、原始 JSON 折叠、关联条目、列表 40 条、`location.hash` 返回首页均通过；简繁切换后标题 `超級初心者`、描述以 `從不轉職` 开头，深浅色切换与持久化通过。
- 网络与控制台：图鉴运行期无 relay / 官方上游请求、无 404、无 console error、无 page error。
- 移动 390×844：首页、职业列表、职业详情及繁体详情均无横向溢出，懒加载图标可见后 `naturalWidth > 0`；`#wikiLink` 为普通站内链接。
- 线上部署后先发现 `wiki.f.rank` 与 `wiki.f.tier` 都显示“阶级”，已改为 `阶数/階數` 与 `阶级/階級` 并重建部署；最终截图见下。

## 截图

- `docs/qa/live-wiki-desktop.png`（桌面 1440×1000，图鉴首页，简体浅色）
- `docs/qa/live-wiki-detail-desktop.png`（桌面，职业「超级初心者」详情）
- `docs/qa/live-wiki-mobile.png`（移动 390×844，图鉴首页）
- `docs/qa/live-wiki-detail-mobile.png`（移动 390×844，职业详情全页）
