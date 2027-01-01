# 数据与中继契约

本文记录已实测的上游字段、站点请求方式和中继行为。上游是只读的公开榜单与玩家详情接口，**不要**在中继转发任何写操作、Cookie、Authorization 或用户身份。

## 1. 上游（只读观察）

- Base：`http://45.207.215.237:3002`（Cloudflare 出站必须改用主机名 `http://45.207.215.237.sslip.io:3002`，解析到同一 IP；直接使用 IP 字面量会被 Cloudflare fetch 以 403 `error code: 1003` 拒绝）
- 榜单 Endpoint：`GET /api/rank`
- 玩家详情 Endpoint：`GET /api/inspect?name=<URL 编码的玩家名>`
- 实测（2026-12-24）：不带登录态可访问；10 个分类与 `job=all` / `job=swordsman` 均返回 200。
- 上游返回固定前 30 行（`total=106`），对 `limit`、`page`、`offset`、`per` 等参数不改变结果。站点不尝试翻页。
- 实测响应顶层字段：

```json
{
  "cat": "power",
  "job": "all",
  "at": 1798090000123,
  "now": 1798090000456,
  "total": 106,
  "stages": 57,
  "jobs": ["swordsman", "archer", "..."],
  "rows": [
    {
      "rank": 1,
      "name": "玩家名",
      "job": "swordsman",
      "promotion": null,
      "v": 12345,
      "sub": 0,
      "g": "m"
    }
  ]
}
```

- 行字段说明：`rank` 名次；`name` 玩家名；`job` 基础职业 key；`promotion` 可为 `null`；`v` 主数值（含义按分类）；`sub` 附加数值（分类相关）；`g` 性别/分组标记；部分分类行可出现 `up`，还有 `mine` 可选字段，前端不显示 `up`/`mine`。
- `at` / `now` 可能是毫秒时间戳；站点 `toMillis(v)` 兼容秒与毫秒（`v < 1e12` 时乘 1000），显示时区固定 `Asia/Shanghai`。
- 中继只把白名单参数转发给上游：`cat`（10 类之一）、`job`（`all` 或 10 个职业 key）、`limit=100`（固定）。
- 上游响应可能因源站维护、超时或返回非 JSON 而失败；中继不得把上游原始错误正文或堆栈透传给浏览器。

### 1.1 玩家详情 `GET /api/inspect?name=...`

- 字段结构来自 GUOFU 官方前端 bundle 的 `RO_RKI_OPEN` / `RO_RKI_SHOW` 渲染链路（`RO_RKI_OPEN` 请求 `GET /api/inspect?name=...`，主包要求响应含 `{name, look, p}` 才渲染详情）。
- 2026-12-24 实测：上游没有注册 `/api/inspect` HTTP 路由（未注册的 `/api/*` 一律返回 `200 {"ok":true}`），匿名与带测试账号 session 请求结果相同。官方主城 WebSocket 服务端广播的 `{"t":"profile","id","name","look","p"}` 帧含有实际完整资料，字段实测与采集方法见 [ws-profile-capture.md](ws-profile-capture.md) 与脱敏样例 [samples/ws-profile-sample.json](samples/ws-profile-sample.json)。站点与中继**不**携带、不保存、不转发任何 session/Cookie/Authorization；未命中公开快照时生产匿名访问只会得到 `{"ok":true}` 空态。
- 完整响应形状（实际抓取值，可选字段随玩家/装备缺省）：

```json
{
  "ok": true,
  "name": "玩家名",
  "look": {
    "job": "thief", "promotion": "guillotine_cross", "jl": "thief", "cid": "role-id",
    "gender": "m", "hair": 1, "hairColor": 16, "cloth": 1,
    "equip": { "headTop": 5136, "headMid": 5244, "headLow": 5811, "weapon": 13002, "offhand": 13002, "glow": "f" },
    "pet": "seeker"
  },
  "p": {
    "level": 61, "jobLevel": 70, "gs": 10841,
    "stats": { "str": 99, "agi": 99, "vit": 1, "int": 1, "dex": 1, "luk": 76 },
    "talents": { "thief.1.double_attack": 5, "assassin.2.p0": 5 },
    "gear": [
      { "slot": "weapon", "itemId": 13002, "cards": [8004147, 8004407], "refine": 7, "star": 3,
        "quality": 4, "affixes": [{ "stat": "str", "value": 10 }, { "stat": "skill", "value": 0.15, "skill": "volcano" }],
        "ilvl": 10, "tier": 10 }
    ],
    "record": { "stage": 25, "bestLevel": 653, "wins": 1133, "runs": 1455, "totalKills": 208741097, "mvps": 34 }
  }
}
```

- 中继响应形状接受两类：完整详情（`name` 非空字符串 + `look` 对象 + `p` 对象）；或最小空态 `{"ok":true}` 且不带 `name`/`look`/`p`。其余视为 `upstream_invalid_shape`。
- 站点只按字段原样展示 `look`、`p.stats`、`talents`、`gear[].cards/affixes`、`record` 等 map/数组，`look.pet` 等字符串直接显示；不套用旧 RORank 的公式或百科，服务端未来新增的未知字段由只读通用兜底展示。缺失字段显示“官方未返回”。唯一的前端派生值是装备基础属性（见下文官方公式）与词缀格式，界面均标明来源口径。
- 官方未返回、404、429、502、超时、非法 JSON/形状均由中继映射为下表错误，不把上游原文或堆栈透传给浏览器。

## 2. 浏览器 → 中继

### 请求

```http
GET {relayBase}/api/rank?cat=power&job=all&limit=100
Accept: application/json
Origin: https://<pages-origin>
```

- `cat` 必填，白名单：`power`, `kafra`, `level`, `job`, `stage`, `kills`, `tower`, `onlineD`, `onlineW`, `online`。
- `job` 可省略，默认 `all`；白名单：`all`, `swordsman`, `archer`, `thief`, `mage`, `acolyte`, `ninja`, `gunslinger`, `taekwon`, `merchant`, `super_novice`。
- 浏览器 `fetch` 参数：`method: 'GET'`, `mode: 'cors'`, `credentials: 'omit'`, `cache: 'no-store'`，只发送 `Accept: application/json`。
- 站点只在首次加载、分类切换、职业切换、手动刷新时请求，不做 `setInterval` 轮询。客户端 8 秒超时并中止请求；较旧请求的结果不能覆盖较新的筛选状态。
- 本地开发时 `relayBase` 为 `http://127.0.0.1:8787`；发布构建必须注入部署后的 HTTPS Worker origin。

### 玩家详情请求

```http
GET {relayBase}/api/inspect?name=<URL 编码的玩家名>
Accept: application/json
Origin: https://<pages-origin>
```

- `name` 必填，首尾空白裁剪后 1–128 个字符，不允许控制字符；不合法返回 400 `invalid_player_name`。站点只允许当前榜单里的玩家名，不提供任意名字输入框。
- 浏览器同样使用 `GET`、`mode: 'cors'`、`credentials: 'omit'`、`cache: 'no-store'`；只携带 `Accept`。点开玩家时请求，同一玩家 15 秒内复用客户端缓存；手动刷新强制重新请求；不自动轮询、不批量预取。
- 详情响应成功后原样转发上游 JSON；`{ok:true}` 空态也是 200 成功，前端据此显示“官方未返回详情”。

### 静态玩家资料快照

站点同源发布只读文件 `data/profiles.json`（生产为 `https://tihaowei.github.io/guofu-rank/data/profiles.json`）：

```json
{
  "schemaVersion": 1,
  "generatedAt": "2026-12-24T11:19:00Z",
  "players": {
    "<精确玩家名>": {
      "name": "<精确玩家名>",
      "look": { "job": "...", "gender": "...", "equip": {} },
      "p": { "level": 92, "gear": [], "stats": {}, "talents": {}, "record": {} },
      "capturedAt": "2026-12-24T11:17:54.022Z"
    }
  }
}
```

- 每项只允许 `name` / `look` / `p` / `capturedAt` 四个键；`look.cid`、WS 帧的 `t` / `id` 与所有会话凭据都不写入快照。`p` 与 `look` 的结构直接来自 GUOFU 主城广播的 `profile` 帧，字段清单见 [ws-profile-capture.md](ws-profile-capture.md)。
- 快照按玩家名精确字符串累积合并（区分大小写，不合并 `CANGKU` 与 `cangku`）：同名新资料覆盖旧资料并更新该玩家的 `capturedAt`，本轮未抓到的老玩家继续保留。合并由 `scripts/update_profile_snapshot.py capture.json` 手动执行；`scripts/build_pages.py` 校验 schema 后复制到 `dist/data/profiles.json` 并把其字节计入构建版本与 `build.json` 哈希。
- 浏览器点开玩家时先请求 `data/profiles.json`（`GET`、`credentials:'omit'`、`cache:'no-store'`）；命中则展示并把抽屉“更新于 …”改为该玩家快照的 `capturedAt`，未命中才请求中继 `/api/inspect`。命中/未命中结果都约 15 秒客户端复用。
- 手动刷新时重新读取线上最新快照（URL 带 `?_=时间戳` 缓存破坏参数）并发起中继请求，不触发任何服务器抓取；若当前展示的是快照资料且任一刷新路径失败，保留已有资料并显示非阻塞提示“刷新失败，仍显示已缓存/已发布的资料”。页面不自动轮询、不预取、不自行更新快照文件。

### 官方资料图鉴静态数据

站点另发布同源只读目录 `data/wiki/`（生产为 `https://tihaowei.github.io/guofu-rank/data/wiki/`），由 `scripts/update_wiki.py` 从 GUOFU 官方公开静态包与公开资源清单抽取，包含：

- `meta.json`：数据版本、来源、分类名与各类条数；
- `index.json`：全量搜索索引 `{schemaVersion, count, items}`；
- `jobs.json`、`skills.json`、`talents.json`、`equipment.json`、`items.json`、`cards.json`、`monsters.json`、`stages.json`、`maps.json`、`pets.json`：统一 `{schemaVersion, cat, count, items}`；
- `gear-lookup.json`：玩家详情抽屉使用的精简查表 schemaVersion 3，结构 `{schemaVersion, sourceVersion, equipment, cards, skills, talents, pets, jobs}`（装备 95 条按 itemId，卡片 327 条同时保留原始变体卡号与基础卡 ID，技能 66 条按 key；天赋 3,013 条名称与职业/分支信息、宠物 56 条名称/图标、职业 40 条名称；名称含简体/繁体 `nameS`/`name` 与官方效果 `effects/effectsS`、装备 `tierEffects/tierEffectsS`（12 阶嵌套数组）、`wtypeName/wtypeNameS`；`equipment` 与 `cards` 同步携带 `desc`/`descS`/`descZh`/`descZhS`（`desc` 为空的记录不带译注字段）；名称优先采用官方客户端内置的繁体中文名称表，简体由官方转换表生成；当前 930,796 字节）；
- `desc-zh-source.json`：可审查的非官方中文译注源文件，`{schemaVersion:1, note, allowedLatin, texts:{官方英文说明全文:{zhS, zhT}}, overrides:{"cat:id":{zhS, zhT}}}`；由 `scripts/build_desc_zh.py` 合并进 `equipment/items/cards` 分类 JSON 与 `gear-lookup.json`，不进入前端请求路径；
- `local-usage.json`：由 `scripts/build_local_usage.py` 离线读取 `data/profiles.json` 31 名玩家生成的**本服快照使用聚合**，schemaVersion 1，顶层 `{schemaVersion, generatedAt, source, playerCount, categories}`；`categories` 含 `jobs/pets/equipment/items/cards/skills/talents`，每个条目为 `{players:[去重玩家名], occurrences, variants?}`；卡片按 `%10000` 基础 ID 聚合，`variants` 保留原始变体统计。该文件不是官方数据，界面必须与官方资料分区并标注快照来源；当前类别条目数 jobs 6 / pets 15 / equipment 95 / items 95 / cards 99 / skills 66 / talents 206，93,667 字节；
- `assets/`：公开图标、道具与卡面图片的静态副本。

浏览器只在打开 `wiki.html` 时读取上述同源文件；页面运行时不请求官方站点、不调用 `/api/rank` 或 `/api/inspect`，也不接收或转发凭据。名称（`name` 繁体、`nameS` 简体）优先采用官方客户端内置的繁体中文名称表，简体由官方 `zhcn.js` 转换表生成；未覆盖的条目保留官方英文原文并标注，不做机器翻译或补造。官方说明中的 `<NAVI>…<INFO>…</INFO></NAVI>` 导航标记在抽取时清洗为可读的 `Name (map x,y)`。带说明的 2,318 条记录（装备 902 / 道具 1,057 / 卡片 359，去重后 1,027 条唯一英文说明）中，2,169 条带有 984 条唯一译文文本匹配出的非官方中文译注字段 `descZh`（繁体）与 `descZhS`（简体），其余 149 条新装备/道具暂无译注并回退英文原文，官方 `desc`/`descS` 原文一字不改；`index.json` 的 `search` 文本纳入官方 `desc` 与 `descZh`/`descZhS` 各前 240 字符。界面在中文模式下显示译注正文并标注“非官方中文译注 · 官方原文为英文”，官方英文原文放入默认收起的“英文原文（官方）”`<details>`；缺译时显示“本站暂无中文译注”并直接展示英文；官方中文说明不挂非官方标注；原始字段折叠区标题为“原始字段（含非官方译注）”，完整展示 `desc`/`descS`/`descZh`/`descZhS`。卡片/装备官方效果来自官方 `soul_linker` 内嵌定义，`qa_site.py` 校验 `cards[].effects` 5,472 条全量非空、装备静态效果 58 条、12 阶 `tierEffects` 798 条与 `wtypeName` 502 条；`scripts/build_pages.py` 校验 `data/wiki/` 并复制到 `dist/data/wiki/`，字段与更新方法见 [WIKI.md](WIKI.md)。

图鉴顶部“数据时间”取同源 `build.json` 的 `builtAt`（构建写入的 UTC ISO 时间），不是官方数据源发布时间；官方版本取 `meta.json` 的 `source.version`。点击图鉴刷新会重新读取 `build.json`、`meta.json`、`index.json`、`local-usage.json` 与当前分类（详情再读取当前条目），不整页 reload；保留筛选、排序、条目与滚动位置。官网版本与聚合结构变更需重新构建发布后才可见。

玩家详情中的装备基础属性不是在响应中直接存在的字段，而是前端按官方客户端公式派生、并在界面标注“官方计算基础属性”的展示值。当前实现口径（`src/app.js` 的 `gearOfficialBase` 与相邻辅助函数）：

- **官方阶级**：优先取装备实例 `tier`（缺省 1）。若 `rg === 1` 则阶级 `+1`（上限 12）；否则基础上限为 `tier > 8 ? max(tier, 10) : (tier > 3 ? 8 : 3)`，秘密装备（`secret === true` 或 flags 含 `秘密`）再 `+1`，最后不超过上限。
- **防具/饰品**：`基础防御 = 部位基础防御 × 官方阶级`；部位基础防御为铠甲 4、盾牌 3、头饰上 2、披风 2、鞋子 2，其余部位 0；不产出攻击/魔攻。
- **武器**：先用武器类型系数算 `weaponBase = (25 + 20 × factor) × 1.1^(tier-1) × qualityMult`；`factor` 官方表（如短剑 0、剑 0.35、弓 0.55、双手斧 1，未知回退 0.15），`qualityMult` 取 quality 0–4 对应 `[1, 1.05, 1.1, 1.15, 1.2]`。法杖/书（`롯드`/`책`）取 `matk = weaponBase`、`atk = weaponBase × 0.4`；其他武器取 `atk = weaponBase`，仅当官方 `base.matk` 为真时 `matk = weaponBase`。
- **实例缩放**：`scale = refineMult × 1.05^min(star,10) × dropMult`；`refineMult = 1 + 前 min(refine,10) 项之和`，前 4 级每级 +0.04、5–7 级每级 +0.06、8–10 级每级 +0.12；掉落升阶倍率仅对官方标记的 `dg6`（`dx.mult` 在 1.05–1.12 时采用）、`dg7`/`dg8`（`dx` 合法时 2.7，否则 1）生效，其余为 1。初始装备（`starter` / flags 含 `初始`）直接返回 0。
- **取整**：攻击/魔攻四舍五入到整数，防御保留 1 位小数。
- **词缀**：按官方格式模板输出，例如核心属性 `+10 STR`、急速 `急速 +10`、范围 `範圍 +10%（技能效果、光環）`、箭雨 `怪物互擊 傷害 +17%`。
- **卡片与卡槽**：卡片先按原始卡号查官方变体（如 `5004372`），未命中再按 `%10000` 基础卡号（如 `4372`）；`cardSlots` 只保留在原始装备 JSON 与折叠区，不在详情主界面展示。

### 成功响应

- `200 OK`，`Content-Type: application/json; charset=utf-8`。
- 响应正文保留上游 JSON（至少含 `rows` 数组与 `jobs` 数组；缺少任一字段视为 `upstream_invalid_shape`）。
- 中继响应头：

| Header | 值 | 说明 |
| --- | --- | --- |
| `Access-Control-Allow-Origin` | 请求的允许 Origin | 不允许的 Origin 返回 403 且不带此头 |
| `Cache-Control` | `no-store` | 浏览器不缓存榜单响应；中继内部短缓存由 `X-Relay-Cache` 标示 |
| `Vary` | `Origin` | CORS 缓存隔离 |
| `X-Relay-Cache` | `HIT` / `MISS` | 是否命中中继短缓存 |
| `X-Relay-Fetched-At` | ISO-8601 UTC | 中继拿到的响应时间 |
| `Access-Control-Expose-Headers` | `Retry-After, X-Relay-Cache, X-Relay-Fetched-At` | 允许前端读取重试等待时间与中继头 |
| `X-Content-Type-Options` | `nosniff` | 防 MIME 嗅探 |

### 错误响应

统一 JSON：`{"error":"<code >"}`（部分错误附带 `upstreamStatus`）。

| HTTP | error | 触发条件 |
| --- | --- | --- |
| 400 | `invalid_category_or_job` | `cat`/`job` 不在白名单 |
| 400 | `invalid_player_name` | `/api/inspect` 的 `name` 缺失、空白、超过 128 字符或含控制字符 |
| 403 | `origin_not_allowed` | `Origin` 不在 `ALLOWED_ORIGINS`（响应不带 CORS 头） |
| 404 | `not_found` | 路径不是 `/api/rank` 或 `/api/inspect` |
| 404 | `player_not_found` | 上游 `/api/inspect` 返回 404 |
| 405 | `method_not_allowed` | 非 `GET`/`OPTIONS`；附 `Allow: GET, OPTIONS` |
| 429 | `rate_limited` | 每 IP 每分钟超过 `RATE_LIMIT_MAX`，或上游 inspect 返回 429；附 `Retry-After` 秒数 |
| 500 | `relay_internal_error` | 中继未预期异常 |
| 502 | `upstream_unreachable` | 上游网络失败（中继重试一次后仍失败） |
| 502 | `upstream_error` | 上游非 2xx（5xx 重试一次；4xx 不重试，例外：inspect 的 404→`player_not_found`、429→`rate_limited`）；附 `upstreamStatus` |
| 502 | `upstream_invalid_json` | 上游 200 但不是合法 JSON |
| 502 | `upstream_invalid_shape` | 榜单 JSON 缺少 `rows`/`jobs` 数组；或 inspect 既不是完整 `{name,look,p}` 也不是 `{"ok":true}` 空态 |

### CORS 预检

```http
OPTIONS /api/rank?cat=power&job=all
Origin: http://127.0.0.1:8000

OPTIONS /api/inspect?name=playername
Origin: http://127.0.0.1:8000
```

- 允许的 Origin：`204 No Content`，带 `Access-Control-Allow-Origin`、`Access-Control-Allow-Methods: GET, OPTIONS`、`Access-Control-Allow-Headers: Content-Type, Accept`、`Access-Control-Max-Age: 600`、`Vary: Origin`。
- 不允许的 Origin：`403`，不带 `Access-Control-Allow-Origin`。
- 不需要 `Access-Control-Allow-Credentials`，站点不发送凭据。

## 3. 中继行为

- **只读边界**：只接受 `GET` 与 `OPTIONS`；只转发 `/api/rank` 与 `/api/inspect`；不转发客户端 Cookie/Authorization/自定义查询参数；不接受 POST/写入；不携带任何登录态。
- **短缓存**：榜单按 `(cat, job)`、详情按 `name` 在 Cloudflare Cache API 或本地内存中缓存 10–15 秒（默认 15 秒）。缓存命中不重新请求上游；未命中时请求上游并在成功后写入；错误响应与 `{ok:true}` 空态按成功响应处理（后者也进入短缓存）。本地代理可用环境变量 `CACHE_TTL` 调整，Worker 用 `CACHE_TTL` 平台变量。
- **上游超时与重试**：单次上游请求默认 5 秒超时；5xx 或网络异常最多重试一次（间隔约 250ms）；4xx 不重试；最终非 2xx 映射为 502。
- **限流**：按 `CF-Connecting-IP`（本地代理为连接地址/`X-Forwarded-For`）做每 60 秒窗口的进程内简单限流，默认 60 次/分钟；超限返回 429 + `Retry-After`。这是尽力而为的隔离，不是分布式精确配额。
- **允许 Origin**：Worker 变量 `ALLOWED_ORIGINS`（逗号分隔，支持 `*`；生产必须显式写 Pages Origin）；本地代理默认 `http://localhost:8000,http://127.0.0.1:8000`。不依赖浏览器 CORS 做鉴权，中继本身只暴露公开只读数据。
- **CORS 与错误**：允许 Origin 的错误响应也带确切 `Access-Control-Allow-Origin`，前端才能读到 JSON 错误并显示中文提示；不允许的 Origin 一律 403 且不带 CORS 头。

## 4. Worker 平台变量

`worker/wrangler.toml`：

| 变量 | 示例 | 说明 |
| --- | --- | --- |
| `UPSTREAM_BASE` | `http://45.207.215.237.sslip.io:3002` | 上游源站主机名 origin（等价解析到 `45.207.215.237`；Worker 也会自动把 IPv4 字面量改写为 sslip.io 主机名） |
| `ALLOWED_ORIGINS` | `https://tihaowei.github.io,http://localhost:8000,http://127.0.0.1:8000` | 逗号分隔的允许 Origin |
| `CACHE_TTL` | `15` | 秒，Worker 内夹在 10–15 |
| `FETCH_TIMEOUT_MS` | `5000` | 毫秒，夹在 1000–10000 |
| `RATE_LIMIT_MAX` | `60` | 每分钟每 IP 上限，夹在 10–600 |

若使用自定义域名、不同 GitHub 用户名或独立仓库路径，只需更新 `ALLOWED_ORIGINS`（Origin 不含路径），然后用实际 Worker origin 重新构建 Pages。

## 5. 手工验收命令

```powershell
# 本地中继已启动在 8787
curl.exe -i "http://127.0.0.1:8787/api/rank?cat=power&job=all&limit=100" -H "Origin: http://127.0.0.1:8000"
curl.exe -i -X OPTIONS "http://127.0.0.1:8787/api/rank?cat=power" -H "Origin: http://127.0.0.1:8000"
curl.exe -i "http://127.0.0.1:8787/api/rank?cat=bad&job=all" -H "Origin: http://127.0.0.1:8000"
curl.exe -i "http://127.0.0.1:8787/api/rank?cat=power" -H "Origin: https://evil.example"

# 玩家详情（玩家名需 URL 编码；匿名上游通常返回 {"ok":true}）
curl.exe -i "http://127.0.0.1:8787/api/inspect?name=%E7%8E%A9%E5%AE%B6%E7%94%B2" -H "Origin: http://127.0.0.1:8000"
curl.exe -i -X OPTIONS "http://127.0.0.1:8787/api/inspect?name=x" -H "Origin: http://127.0.0.1:8000"
curl.exe -i "http://127.0.0.1:8787/api/inspect?name=" -H "Origin: http://127.0.0.1:8000"

# 自动化契约
python scripts/qa_relay.py --base http://127.0.0.1:8787
```

`qa_relay.py` 会校验预检、CORS、白名单、缓存 MISS→HIT、方法/路径限制、非法参数与 429（可用 `RATE_LIMIT_MAX=2` 启动本地中继后加 `--check-rate-limit` 验证），以及 `/api/inspect` 的参数校验、只读方法、匿名空态/完整形状、CORS 与缓存（共 21 项）。

## 6. 与历史模型的关系

本文件描述实时榜单与玩家详情代理。历史快照的 `Snapshot`、`RankEntry`、`rank_entries` 和 `HistoryStore` 接口在 [docs/history-model.md](history-model.md) 定义；实时站不启用历史功能（`features.history = false`）。
