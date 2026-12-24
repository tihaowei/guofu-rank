# RO-Guofu 同源游戏实时榜单站 · 交接文档

> **状态：** 访谈已收敛，产品、视觉、数据、发布决策全部锁定；待在新工作区实施。
> **实测日期：** 2026-12-24（Asia/Shanghai）
> **新项目名（占位）：** `guofu-rank`
> **展示名：** `RO-Guofu`
> **上游目标：** `http://45.207.215.237:3002/`（页面标题：RO倖存者 · GUOFU 伺服器）
> **文档目标：** 新工作区的 AI / 开发者读完即可动手，不需要回看旧会话，也不依赖 RORank 运行时。

---

## 0. 一句话目标

为 GUOFU（同源 RO 幸存者服务器）做一个独立的、只读的 **实时榜单单页站**：从 GUOFU 公开的 `/api/rank` 经自建只读中转读取数据，提供 10 类榜单 × 全部/10 职业筛选 × Top 30 展示，支持简繁切换、浅色/深色主题，用 GitHub Pages 托管静态页。名字显示为 **RO-Guofu**，保留 **RO幸存者 / RO倖存者** 品牌字样。

---

## 1. 交付边界（先看）

### 1.1 v1 必须做

- 单页实时榜单，**只做榜单**。
- 10 个分类 tab：`power`、`kafra`、`level`、`job`、`stage`、`kills`、`tower`、`onlineD`、`onlineW`、`online`。
- 职业筛选：`全部职业` + 10 个基础职业（`swordsman`、`archer`、`thief`、`mage`、`acolyte`、`ninja`、`gunslinger`、`taekwon`、`merchant`、`super_novice`）。
- 展示接口返回的 Top 30；显示上游 `total`，并说明“接口仅返回前 30 名”，不做分页。
- 新建独立工作区、新独立仓库、独立公开静态 GitHub Pages。
- 新建独立只读中转服务（首选 Cloudflare Worker），负责补 CORS、缓存 10–15 秒、超时/重试/简单限流、参数校验。
- 刷新策略：**页面加载、切分类、切职业、点“刷新”** 时请求；显示服务端 `at/now` 与“刚刚更新”；**不做后台自动轮询**。
- 默认简体中文，顶栏简繁切换；默认 `auto` 主题（跟随系统，浅色环境下为浅色），可手动切浅色/深色。
- 品牌 `RO-Guofu`；保留“RO幸存者”字样。
- 必须按 `impeccable` 流程做设计（见 §5.5）。

### 1.2 v1 明确不做

- 不做玩家详情、玩家搜索、历史榜单、历史曲线、全服榜中榜。
- 不做图鉴、Wiki、计算器、卡片、装备、拍卖、活动页。
- 不做自动定时抓取、采集器、数据库、Cron、计划任务；定时抓取只保留数据模型与接口占位（见 §6）。
- 不做登录、账号、“我的排名”、`me` 回显；匿名请求下 `mine` 恒为 false。
- 不做分页（上游忽略 `limit/page/offset/per`，每次只给 30 行）。
- 不写任何数据到 GUOFU；中转只允许 `GET /api/rank`。
- 不把公共 CORS 代理作为生产依赖。
- 不引入前端框架、CDN、外链字体、外部运行时脚本；首版不加 Service Worker。
- 不改动现有 RORank 仓库、页面、脚本或计划任务。

### 1.3 成功标准

- 新站独立部署后可公开访问；首屏不请求任何非本站资源（除中转 API）。
- 10 个分类与 11 个职业筛选均能成功取数并正确格式化。
- 切换分类/职业/手动刷新结果正确、无竞态串数据、无控制台报错。
- 加载、刷新、空数据、429、上游 502/超时、非法响应都有可见且可恢复的状态。
- 简繁切换完整覆盖所有界面文案；主题与语言偏好刷新后保留。
- 桌面 1440×900 与移动 390×844 无页面级横向溢出，键盘可达，焦点可见。
- 自动检查 + 浏览器验收 + 线上验证均有记录。

---

## 2. 已拍板决策（Q1–Q15，已冻结）

| # | 已确认决定 | 实施口径 |
|---|---|---|
| Q1 | 目标服务器 = GUOFU | 上游根地址 `http://45.207.215.237:3002/` |
| Q2 | v1 只做统计榜单、只做实时查询；定时抓取只保留模型，先不启用 | 不建库、不写采集器、不建计划任务；历史契约写入 docs |
| Q3 | 独立工作区 + 独立新仓库；只借鉴 RORank 的工程/QA 经验，不整库 fork | 不复制 RORank 的 wiki/inspect/拍卖/大量旧脚本 |
| Q4 | 首版直接实时轮询（按操作请求，不后台定时） | 见 Q11 的刷新时机 |
| Q5 | 新工作区 + 新 GitHub 仓库 + 独立公开静态 Pages | 发布目录/分支由新工作区按操作者指令决定 |
| Q6 | 用 `impeccable` 防设计偏差；Apple 风格；简繁可选；保留 RO幸存者 | 见 §5 |
| Q7 | 本轮只交付交接文档；默认路径 `RORank/docs/同源游戏榜单站-交接文档.md` | 不创建新工作区、不改站点代码 |
| Q8 | 单页实时榜单：10 类 tabs + 全部/10 职业 + Top 30 表格 + 时间/刷新；不做首页摘要、玩家详情、搜索、历史榜、图鉴、计算器 | 见 §5.1 |
| Q9 | 接受上游 Top 30；显示 `total` 与“仅返回前 30 名”；不做分页 | 不硬编码 106 |
| Q10 | 独立只读中转；首选 Cloudflare Worker（CORS、缓存 10–15 秒、超时/重试/简单限流）；Pages 只调 Worker；无 Worker 账号时部署为上线前置，开发用本地临时代理；不用公共 CORS 代理作生产依赖 | 见 §4.4，部署前验证 Worker 能否访问 3002 端口 |
| Q11 | 页面加载/切分类/切职业/点刷新时请求；显示 `at/now` 与“刚刚更新”；**不做后台自动轮询** | 不写 `setInterval` 自动取数 |
| Q12 | 定时抓取只留设计：文档定义 `snapshot` / `rank_entries`、`HistoryStore` 接口占位、功能开关关闭 | 见 §6；v1 不创建数据库 |
| Q13 | 默认简体，顶栏简/繁切换；主标题用户最终改为 `RO-Guofu`；保留 `RO幸存者` / `RO倖存者` 品牌字样；副标“实时榜单 / 即時榜單”；“RO国服”可作描述词保留 | 品牌锁定字串见 §5.3 |
| Q14 | Apple 官网式信息界面：白/浅灰、系统无衬线、黑白灰 + 单一苹果蓝 `#0071e3`、细分隔线、轻圆角、无毛玻璃/渐变/重阴影、大留白、数字层级清晰；默认浅色、跟随系统暗色、可手动切换 | 见 §5.4；设计 token 可直接用，亦可由 DESIGN.md 细化但不得违背 |
| Q15 | 强制 `impeccable`：context/init → 产 PRODUCT.md / DESIGN.md → 读 craft-floor → 实现 → 渲染验收 | 见 §5.5；不扩功能范围 |

---

## 3. 事实基线（2026-12-24 实测）

> 这些是实测结果，不是猜测。榜单内容会随线上变化；`106`、`57`、样例玩家只是当时快照，不要硬编码。

### 3.1 上游端点

- 站点根：`http://45.207.215.237:3002/`
- 榜单接口：`GET http://45.207.215.237:3002/api/rank?cat=<cat>&job=<all|jobKey>&limit=100`
- 公开，无需鉴权、无需 Cookie。
- `GET` 响应**没有** `Access-Control-Allow-Origin` 头。
- `OPTIONS /api/rank?...` 实测返回 **501**，无 CORS 预检支持。
- 结论：**浏览器不能从 GitHub Pages 直连上游**，必须有中转。

### 3.2 请求与响应

实测请求：

```http
GET /api/rank?cat=power&job=all&limit=100 HTTP/1.1
Host: 45.207.215.237:3002
```

实测响应结构（`power/all`，裁剪 `rows` 为 1 条）：

```json
{
  "cat": "power",
  "job": "all",
  "at": 1798093843607,
  "now": 1798093843607,
  "total": 106,
  "stages": 57,
  "rows": [
    {
      "rank": 1,
      "name": "刺杀天使",
      "job": "thief",
      "promotion": "guillotine_cross",
      "v": 17145,
      "sub": 0,
      "mine": false,
      "g": "m"
    }
  ],
  "me": [],
  "jobs": [
    "acolyte", "thief", "archer", "swordsman", "mage",
    "merchant", "ninja", "taekwon", "gunslinger", "super_novice"
  ]
}
```

字段与行为：

- 顶层字段：`cat`、`job`、`at`、`now`、`total`、`stages`、`rows`、`me`、`jobs`。
- `rows` 数量固定 **30**。`limit=100`、`limit=1000`、`page=2`、`offset`、`per` 均不改变结果；没有可用分页。
- `total` 是玩家总数（实测 106，动态）；`stages` 是关卡总数（实测 57，动态）。
- `at`、`now` 实测为毫秒时间戳；为防上游改成秒，前端做归一化：`v < 1e12 ? v * 1000 : v`。
- `me` 匿名时为空数组；`mine` 匿名时 false；v1 不展示。
- `jobs` 是 10 个基础职业键的数组（不含 `all`）；本次顺序与 RORank 的顺序不同。**界面的职业筛选顺序建议固定为下方规范顺序**；若上游新增职业可另行处理，v1 只支持白名单 10 个。
- `rows[].job` 是基础职业键；`promotion` 是进阶职业键；当无进阶或未转职时，实测可出现 `promotion === job`（如 `swordsman`→`swordsman`），也有 `power` 榜首 `job:thief, promotion:guillotine_cross`。前端显示“基础职业 → 进阶职业（若不同）”。
- `g` 是性别标识 `m` / `f`；RORank 仅用它把 `bard` 女性显示为“舞孃”。v1 可沿用该规则；未知值不影响显示。
- `kafra` 的行可能额外带 `up`（实测 `"up": 1`）。语义尚未完整验证；**v1 不展示 `up`**，避免误导。
- 10 个分类均实测 `200`；`job=swordsman` 实测 `200`。非法参数行为未测试，中转层必须自行校验。
- `/api/inspect?name=...` 与 `/api/live/inspect?name=...` 实测只返回 `{"ok":true}`（12 B）；没有可用的玩家详情数据。**榜单站不包含玩家详情页**。
- `/api/auction` 属拍卖数据，与本项目无关，不在中转白名单内。

### 3.3 分类、标签与数值口径

分类白名单（顺序即 tabs 顺序）：

| key | 简体标签 | 繁體標籤 | 含义（RORank 既有口径） | 页面主值 | 附加信息 |
|---|---|---|---|---|---|
| `power` | 战力榜 | 戰力榜 | 战力（装备分 / Gearscore） | `v` 千分位整数 | 无 |
| `kafra` | 卡普拉币 | 卡普拉幣 | 账号拥有的卡普拉点数 | `v` 千分位 + `点/點` | 无（`up` 不展示） |
| `level` | 等级榜 | 等級榜 | 先比转生次数，再比基本等级，同级比经验 | `等级 v` | `sub > 0` 时显示 `转生 sub` |
| `job` | 职业等级 | 職業等級 | 职业等级，同级比职业经验 | `职业等级 v` | 无 |
| `stage` | 关卡榜 | 關卡榜 | 按顺序打倒的 MVP 关卡进度，同进度比 MVP 种类数 | `v / stages` | `MVP sub`（无值显示 0） |
| `kills` | 击杀数 | 擊殺數 | 角色累计击杀怪物数 | `v` 千分位 + `只/隻` | 无 |
| `tower` | 无限之塔 | 無限之塔 | 无尽塔历代最佳分数，同分比楼层 | `v` 千分位 + `分` | `sub` + `层/層` |
| `onlineD` | 在线（日） | 在線（日） | 今日（服务器日界，台湾时间 0 点起）在线时间 | 时长 | 无 |
| `onlineW` | 在线（周） | 在線（週） | 本周（周一 0 点起）在线时间 | 时长 | 无 |
| `online` | 在线时长 | 在線時長 | 排行开放以来累计在线时间 | 时长 | 无 |

补充：

- 千分位格式用 `Intl.NumberFormat` 按当前 locale 排版；排名显示普通整数（1、2、3…），不补零。
- 时长 `v` 单位是**秒**。显示规则：`h = floor(v/3600)`、`m = floor((v%3600)/60)`；`h > 0` 显示 `h 小时 m 分` / `h 小時 m 分`，否则 `m 分`；`title` 可保留原始秒数。
- **不要移植 RORank 的 `RKSTAGES` 关卡名列表**：该列表只有 15 个旧名，上游 `stages` 现为 57；v1 只显示数字进度 `v / stages`。
- 附加信息为空或 0 时按上述规则隐藏/显示；表格布局要允许主值与附加信息两行显示。
- 所有分类主值和附加信息的后缀必须随简繁切换（`只/隻`、`点/點`、`层/層`、`小时/小時` 等）。

### 3.4 职业字典

界面筛选顺序（`all` 在前）：

```js
const JOB_FILTERS = [
  'all', 'swordsman', 'archer', 'thief', 'mage', 'acolyte',
  'ninja', 'gunslinger', 'taekwon', 'merchant', 'super_novice'
];
```

基础职业标签：

| key | 简体 | 繁體 |
|---|---|---|
| `swordsman` | 剑士 | 劍士 |
| `archer` | 弓箭手 | 弓箭手 |
| `thief` | 盗贼 | 盜賊 |
| `mage` | 魔法师 | 魔法師 |
| `acolyte` | 服事 | 服事 |
| `ninja` | 忍者 | 忍者 |
| `gunslinger` | 神枪手 | 神槍手 |
| `taekwon` | 跆拳少年 | 跆拳少年 |
| `merchant` | 商人 | 商人 |
| `super_novice` | 超级初心者 | 超級初心者 |

进阶职业显示用映射（来源：RORank `src/site/tpl.html` 的 `JOBNAME`；**只抄字典，不引用文件**）。`bard` 在 `g === 'f'` 时显示 `舞孃/舞娘`；其余按键显示：

| key | 简体 | 繁體 |
|---|---|---|
| `knight` | 骑士 | 騎士 |
| `crusader` | 十字军 | 十字軍 |
| `wizard` | 巫师 | 巫師 |
| `sage` | 贤者 | 賢者 |
| `hunter` | 猎人 | 獵人 |
| `bard` | 吟游诗人（女：舞娘） | 吟遊詩人（女：舞孃） |
| `priest` | 祭司 | 祭司 |
| `monk` | 武道家 | 武道家 |
| `assassin` | 刺客 | 刺客 |
| `rogue` | 流氓 | 流氓 |
| `blacksmith` | 铁匠 | 鐵匠 |
| `alchemist` | 炼金术师 | 鍊金術師 |
| `star_gladiator` | 拳圣 | 拳聖 |
| `soul_linker` | 悟灵士 | 悟靈士 |
| `kagerou` | 影狼／胧 | 影狼／朧 |
| `rebellion` | 叛乱者 | 叛亂者 |
| `rune_knight` | 卢恩骑士 | 盧恩騎士 |
| `royal_guard` | 皇家禁卫队 | 皇家禁衛隊 |
| `warlock` | 咒术士 | 咒術士 |
| `sorcerer` | 妖术师 | 妖術師 |
| `ranger` | 游侠 | 遊俠 |
| `minstrel` | 吟游诗人 | 吟遊詩人 |
| `arch_bishop` | 大主教 | 大主教 |
| `sura` | 修罗 | 修羅 |
| `guillotine_cross` | 十字斩首者 | 十字斬首者 |
| `shadow_chaser` | 魅影追踪者 | 魅影追蹤者 |
| `mechanic` | 机械工匠 | 機械工匠 |
| `genetic` | 基因学者 | 基因學者 |

显示规则：职业列显示基础职业本地化名称；`promotion` 非空且不等于 `job` 时，再显示 `→ 进阶职业`（例如“盗贼 → 十字斩首者”）。未知 key 原样显示，不抛错。

---

## 4. 架构与实现契约

### 4.1 总览

```text
浏览器
  │  静态资源：GitHub Pages（独立仓库）
  │  API 调用：fetch(`${RELAY_BASE}/api/rank?cat=...&job=...&limit=100`)
  ▼
只读中转（首选 Cloudflare Worker，失败时同契约 HTTPS 443 反代）
  │  GET http://45.207.215.237:3002/api/rank?cat=...&job=...&limit=100
  ▼
GUOFU 上游接口（只读，不写入）
```

- 静态页与中转**分开部署**：Pages 只放 HTML/CSS/JS/配置；中转单独上线、可独立更新缓存/限流。
- 中转不代理除 `/api/rank` 以外的任何路径，不接受 POST/PUT/DELETE。
- 中转不保存或转发用户身份；不记录 Cookie/Authorization；不发送任何敏感请求头。
- 不增加任何上游写入能力。

### 4.2 新工作区布局（建议）

```text
guofu-rank/                          # 新独立工作区；名称可换
├─ PRODUCT.md                       # impeccable init 产出
├─ DESIGN.md                        # impeccable init/new-work 产出；设计 token 与组件约定
├─ README.md                        # 启动、构建、部署、本地代理说明
├─ docs/
│  ├─ HANDOFF.md                    # 复制本交接文档
│  ├─ API.md                        # 实测记录、Worker 契约、错误码
│  ├─ history-model.md              # §6 的历史数据模型（仅文档）
│  └─ qa/                           # QA 结果与截图/日志
├─ src/
│  ├─ index.html
│  ├─ styles.css
│  ├─ app.js                        # ES module
│  ├─ i18n.js
│  ├─ config.example.js             # relayBase 占位
│  └─ config.js                     # 公开配置：relayBase（可构建时注入）
├─ worker/
│  ├─ wrangler.toml
│  └─ src/index.js                  # §4.4 参考实现
├─ scripts/
│  ├─ build_pages.py                # src → dist，版本戳、build.json
│  ├─ qa_site.py                    # 静态/契约/自动检查
│  ├─ qa_relay.py                   # 中转 HTTP/CORS/缓存/错误检查（可用本地 dev worker）
│  └─ publish_remote_check.py       # 发布后一致性检查（名称可改）
├─ tests/                           # 可选：Worker 单测 / Playwright
└─ dist/                            # 构建产物（发布 Pages 的目录；不入源码也可）
```

约束：

- 新站代码不得出现对 `RORank` 的运行时依赖、路径引用或外部链接。
- 所有运行所需 CSS/JS/字体均来自本仓库；不引外链字体、CDN、统计脚本。
- 首版不注册 Service Worker，避免缓存版本导致榜单过期；静态文件由 Pages 缓存，榜单由中转缓存 10–15 秒。
- 构建脚本用 Python 3 标准库；若工作区已有 Node，可用 `node --check` 做 JS 语法检查。不要为了构建引入大型工具链。

### 4.3 前端实现契约

**配置**（公开文件，不含密钥）：

```js
window.__ROGUOFU_CONFIG__ = {
  relayBase: 'https://<worker-name>.<account>.workers.dev', // 构建或部署时替换
  defaultLang: 'zh-Hans',
  defaultTheme: 'auto',
  requestTimeoutMs: 8000,
};
```

**状态与刷新**：

- 初始状态：`cat = 'power'`、`job = 'all'`；语言、主题从 `localStorage` 读取并校验。`localStorage` 只存 `roguofu.lang`、`roguofu.theme`；不缓存榜单数据。
- 初始化：渲染骨架 → 读取 URL 查询参数（`cat`、`job`，合法才用）→ 调用 `loadRank()`。
- `loadRank({reason})`：`AbortController` 取消上一个未完成请求；`requestSeq` 递增，只渲染最后一次请求的结果；请求中按原因显示“加载中/刷新中”；失败显示错误与重试按钮。分类/职业切换后如无旧数据，用骨架行占位。
- 切换分类、切换职业、点击刷新触发 `loadRank`；**不要写定时器自动拉取**。
- 成功后：保存本次数据；把 `cat`、`job` 用 `history.replaceState` 写入 URL（保留当前路径）；渲染表格和元信息；更新 `document.title` 中无需放分类名（可选）。
- 简繁/主题切换**不重新请求**榜单，只重渲染文案与样式。
- 每次请求带 `signal` 和客户端超时（默认 8 秒）；取消/超时与其他错误分开提示，取消不显示错误。

**请求函数**：

```js
async function requestRank({ cat, job, signal }) {
  const base = String(window.__ROGUOFU_CONFIG__.relayBase || '').replace(/\/+$/, '');
  if (!base) throw new Error('relay_base_missing');
  const qs = new URLSearchParams({ cat, job, limit: '100' });
  const res = await fetch(`${base}/api/rank?${qs.toString()}`, {
    method: 'GET',
    mode: 'cors',
    credentials: 'omit',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
    signal,
  });
  if (!res.ok) {
    let detail = null;
    try { detail = await res.json(); } catch (_) {}
    throw Object.assign(new Error('rank_request_failed'), { status: res.status, detail });
  }
  const data = await res.json();
  if (!data || !Array.isArray(data.rows) || !Array.isArray(data.jobs)) {
    throw new Error('bad_rank_shape');
  }
  return data;
}
```

**安全与健壮性**：

- 玩家名、职业名、任何上游字符串必须用 `textContent` 或显式转义后渲染；**禁止**把上游字段拼进 `innerHTML`。
- 上游可能返回未知职业 key、缺字段、`rows` 为空或 `total` 为 0；全部要有兜底显示。
- 不信任 `at`、`now` 是秒还是毫秒：用 `toMillis(v) = v < 1e12 ? v * 1000 : v`。
- 用服务端 `now - at` 计算“刚刚/可能过期”，不要用本机时钟判断新鲜度；本机时间只用于显示格式化。`now` 缺失时回退 `at`。
- 显示时区统一 `Asia/Shanghai`（服务端标注的台湾时间日界与其一致；无需额外换算成用户本地时区，避免日榜/周榜口径混乱）。
- 新请求开始时清掉旧错误；如果刷新失败且已有旧数据，优先保留旧数据并显示“刷新失败，显示上次数据（时间 …）”+ 重试；首次加载失败显示完整错误态。

### 4.4 中转契约（Worker 参考实现）

公开端点（Worker 自身的 `/api/rank`）：

```http
GET /api/rank?cat=power&job=all
Origin: https://<pages-origin>
```

要求：

- 校验 `cat` ∈ 10 个白名单，`job` ∈ `all` + 10 个基础职业；不合法返回 `400 {"error":"invalid_category_or_job"}`，不要请求上游。
- `GET`、`OPTIONS` 允许；其他方法返回 `405`，`Allow: GET, OPTIONS`。
- 对允许的 Origin 返回 `Access-Control-Allow-Origin: <origin>` 或 `*`；总是带 `Vary: Origin`。
- `OPTIONS` 返回 `204`，带 `Access-Control-Allow-Methods: GET, OPTIONS`、`Access-Control-Allow-Headers: Content-Type, Accept`、`Access-Control-Max-Age: 600`。
- 向上游只发 `GET http://45.207.215.237:3002/api/rank?cat=...&job=...&limit=100`。
- 超时默认 5000 ms，网络错误/超时/上游 5xx 重试 1 次（间隔约 250ms）；4xx 不重试。
- 缓存 10–15 秒（默认 15），只缓存成功且结构有效的响应；缓存键包含 `cat` + `job`；浏览器返回 `Cache-Control: no-store`，由 Worker 边缓存。
- 缓存响应不要携带首个请求的 `ACAO` 再发给其他 Origin；从缓存取出后按当前请求的允许 Origin 重新构造 CORS 头。
- 失败返回 JSON 错误和 CORS 头：400 参数错误、403 Origin 不允许、404 路径不存在、405 方法不允许、429 限流（带 `Retry-After`）、502 上游不可达/非 2xx/非法 JSON/结构异常。
- 简单限流：按 `CF-Connecting-IP` 每 60 秒 60 次（仅单 isolate 内存，尽力而为；文档如实说明不是严格全局限流）。
- 响应头可带 `X-Relay-Cache: HIT|MISS`、`X-Relay-Fetched-At: <ISO>`，并在 `Access-Control-Expose-Headers` 暴露；前端可选择不展示。

参考实现 `worker/src/index.js`：

```js
const CATS = new Set([
  'power', 'kafra', 'level', 'job', 'stage',
  'kills', 'tower', 'onlineD', 'onlineW', 'online',
]);
const JOBS = new Set([
  'all', 'swordsman', 'archer', 'thief', 'mage', 'acolyte',
  'ninja', 'gunslinger', 'taekwon', 'merchant', 'super_novice',
]);
const WINDOW_MS = 60000;
const buckets = new Map();

function getCors(request, env) {
  const origin = request.headers.get('Origin') || '';
  const list = String(env.ALLOWED_ORIGINS || '*').split(',').map((s) => s.trim()).filter(Boolean);
  const allowAll = list.includes('*');
  const ok = !origin || allowAll || list.includes(origin);
  return { ok, origin: !ok ? '' : (allowAll ? '*' : origin) };
}

function makeHeaders(contentType, corsOrigin, extra = {}) {
  const h = new Headers({
    'Content-Type': contentType,
    'Cache-Control': 'no-store',
    'Vary': 'Origin',
    'Access-Control-Expose-Headers': 'X-Relay-Cache, X-Relay-Fetched-At',
  });
  if (corsOrigin) h.set('Access-Control-Allow-Origin', corsOrigin);
  for (const [k, v] of Object.entries(extra)) h.set(k, String(v));
  return h;
}

function jsonError(payload, status, corsOrigin, extra = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: makeHeaders('application/json; charset=utf-8', corsOrigin, extra),
  });
}

async function fetchUpstream(url, timeoutMs) {
  const ctl = new AbortController();
  const timer = setTimeout(() => ctl.abort(), timeoutMs);
  try {
    return await fetch(url, {
      method: 'GET',
      headers: { Accept: 'application/json', 'User-Agent': 'RO-Guofu-Relay/1.0' },
      signal: ctl.signal,
      cf: { cacheTtl: 0, cacheEverything: false },
    });
  } finally {
    clearTimeout(timer);
  }
}

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    const cors = getCors(request, env);
    if (!cors.ok) return jsonError({ error: 'origin_not_allowed' }, 403, '');

    if (request.method === 'OPTIONS') {
      const h = new Headers({
        Vary: 'Origin',
        'Access-Control-Allow-Methods': 'GET, OPTIONS',
        'Access-Control-Allow-Headers': 'Content-Type, Accept',
        'Access-Control-Max-Age': '600',
      });
      if (cors.origin) h.set('Access-Control-Allow-Origin', cors.origin);
      return new Response(null, { status: 204, headers: h });
    }
    if (request.method !== 'GET') {
      return jsonError({ error: 'method_not_allowed' }, 405, cors.origin, { Allow: 'GET, OPTIONS' });
    }
    if (url.pathname !== '/api/rank') {
      return jsonError({ error: 'not_found' }, 404, cors.origin);
    }

    const cat = url.searchParams.get('cat') || '';
    const job = url.searchParams.get('job') || 'all';
    if (!CATS.has(cat) || !JOBS.has(job)) {
      return jsonError({ error: 'invalid_category_or_job' }, 400, cors.origin);
    }

    const limit = Math.max(10, Math.min(600, Number(env.RATE_LIMIT_MAX || 60)));
    const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
    const now = Date.now();
    const bucket = buckets.get(ip);
    if (!bucket || now - bucket.start >= WINDOW_MS) {
      buckets.set(ip, { start: now, count: 1 });
    } else {
      bucket.count += 1;
      if (bucket.count > limit) {
        const retry = Math.max(1, Math.ceil((WINDOW_MS - (now - bucket.start)) / 1000));
        return jsonError({ error: 'rate_limited' }, 429, cors.origin, { 'Retry-After': retry });
      }
    }
    if (buckets.size > 5000) {
      for (const [k, v] of buckets) if (now - v.start >= WINDOW_MS) buckets.delete(k);
      if (buckets.size > 5000) buckets.delete(buckets.keys().next().value);
    }

    const ttl = Math.max(10, Math.min(15, Number(env.CACHE_TTL || 15)));
    const timeoutMs = Math.max(1000, Math.min(10000, Number(env.FETCH_TIMEOUT_MS || 5000)));
    const upstream = new URL('/api/rank', env.UPSTREAM_BASE || 'http://45.207.215.237:3002');
    upstream.search = new URLSearchParams({ cat, job, limit: '100' }).toString();

    const cacheKey = new Request(
      `${url.origin}/__relay_cache/rank?cat=${encodeURIComponent(cat)}&job=${encodeURIComponent(job)}`,
      { method: 'GET' }
    );
    const cache = caches.default;
    const cached = await cache.match(cacheKey);
    if (cached) {
      const h = makeHeaders('application/json; charset=utf-8', cors.origin, {
        'X-Relay-Cache': 'HIT',
        'X-Relay-Fetched-At': cached.headers.get('X-Relay-Fetched-At') || '',
      });
      return new Response(await cached.text(), { status: 200, headers: h });
    }

    let upstreamRes = null;
    for (let attempt = 0; attempt < 2; attempt += 1) {
      try {
        upstreamRes = await fetchUpstream(upstream.toString(), timeoutMs);
        if (upstreamRes.ok || upstreamRes.status < 500) break;
      } catch (_) {
        upstreamRes = null;
      }
      if (attempt === 0) await new Promise((resolve) => setTimeout(resolve, 250));
    }
    if (!upstreamRes) return jsonError({ error: 'upstream_unreachable' }, 502, cors.origin);
    if (!upstreamRes.ok) {
      return jsonError({ error: 'upstream_error', upstreamStatus: upstreamRes.status }, 502, cors.origin);
    }

    const text = await upstreamRes.text();
    let payload;
    try { payload = JSON.parse(text); } catch (_) {
      return jsonError({ error: 'upstream_invalid_json' }, 502, cors.origin);
    }
    if (!payload || !Array.isArray(payload.rows) || !Array.isArray(payload.jobs)) {
      return jsonError({ error: 'upstream_invalid_shape' }, 502, cors.origin);
    }

    const fetchedAt = new Date().toISOString();
    ctx.waitUntil(cache.put(cacheKey, new Response(text, {
      status: 200,
      headers: {
        'Content-Type': 'application/json; charset=utf-8',
        'Cache-Control': `public, max-age=${ttl}`,
        'X-Relay-Fetched-At': fetchedAt,
      },
    })));
    const responseHeaders = makeHeaders('application/json; charset=utf-8', cors.origin, {
      'X-Relay-Cache': 'MISS',
      'X-Relay-Fetched-At': fetchedAt,
    });
    return new Response(text, { status: 200, headers: responseHeaders });
  },
};
```

`worker/wrangler.toml` 参考：

```toml
name = "ro-guofu-relay"
main = "src/index.js"
compatibility_date = "2026-12-24"

[vars]
UPSTREAM_BASE = "http://45.207.215.237:3002"
ALLOWED_ORIGINS = "https://<account>.github.io,http://localhost:8000,http://127.0.0.1:8000"
CACHE_TTL = "15"
FETCH_TIMEOUT_MS = "5000"
RATE_LIMIT_MAX = "60"
```

**部署前必须验证的上游可达性（P0 门槛）：**

Cloudflare Workers 对出站端口存在限制，`http://45.207.215.237:3002` 使用的是非标准 3002 端口。上线前先用 Worker（或 `wrangler dev --remote`）实际请求一次 `/api/rank?cat=power&job=all`，确认返回 200 且为有效 JSON。若无法连通：

1. 保持公开契约与前端代码不变；
2. 改在中转主机（有公网 HTTPS 443 的轻量 VPS / 支持出站 3002 的托管运行时）部署一个只读反代，将 `/api/rank` 映射到上游 `/api/rank`，同样实现 CORS、缓存、超时、限流；
3. 记录实际中转地址与原因。不要用公共 CORS 代理作为生产依赖。

**本地开发**：`wrangler dev`（或运行同契约的本地 Node/Python 代理）监听 `http://127.0.0.1:8787`，临时把 `src/config.js` 的 `relayBase` 指向它；本地 Origin（如 `http://localhost:8000`）必须加入 `ALLOWED_ORIGINS`。提交前不要把本机地址当生产地址。

### 4.5 构建与部署

- **构建脚本** `scripts/build_pages.py`：
  1. 读取 `src/`，校验 `config.js` 的 `relayBase` 不是占位符（本地开发除外）；
  2. 生成 `dist/`；给 `styles.css`、`app.js`、`i18n.js` 等静态引用追加 `?v=<构建版本>`（构建版本取源文件哈希前 10 位或日期+哈希），替换占位符或写 `dist/build.json`；
  3. 校验 `dist/index.html` 无未替换的 `__BUILD_VERSION__` / `relayBase` 占位符；
  4. 不把 `worker/node_modules`、`_bak`、测试输出打进 Pages。
- **GitHub Pages**：新仓库独立发布 `dist/`（Actions 部署 Pages 或专用发布分支二选一）；最终 Pages URL 写回 Worker 的 `ALLOWED_ORIGINS`（若使用 GitHub Pages 项目站点，Origin 是 `https://<account>.github.io`，不含子路径）。
- **Worker 部署**：在 `worker/` 下 `npx wrangler deploy`；部署后把 `relayBase` 写入 `src/config.js` 并重新构建 Pages。若使用自定义域名，把自定义 Origin 也加入 `ALLOWED_ORIGINS`。
- **不修改 RORank**，不在本交接文档中执行 commit/push 或部署；新工作区是否发布、何时发布按操作者当时的指令执行。
- V1 不使用 Service Worker；如以后要加，必须先给所有缓存资源与 API 请求做版本化并重新验收，不能把旧榜单长期留在缓存里。

---

## 5. 页面与视觉契约

### 5.1 信息架构

单页，自上而下：

1. **顶栏（sticky）**
   - 左：品牌锁。主字 `RO-Guofu`；旁边/下方小字品牌副标：简 `RO幸存者`，繁 `RO倖存者`；可加小标签 `RO国服`（描述词）和 `GUOFU`。不要放“資料庫 / 計算器 / 查看裝備”等旧站导航。
   - 右：语言切换（简体 / 繁體）、主题切换（浅色 / 深色 / 跟随系统，移动端可收进图标按钮+菜单）。
   - 顶栏背景为实色或近实色，不做毛玻璃。
2. **标题区**
   - Eyebrow：`RO国服 · GUOFU 服务器` / `RO國服 · GUOFU 伺服器`
   - H1：`实时榜单` / `即時榜單`
   - 一行说明：数据来自 GUOFU 公共接口，经只读中转读取；按分类与职业查看前 30 名。
   - 元信息条：数据时间（`at`，格式 `YYYY-MM-DD HH:mm:ss`，时区 Asia/Shanghai）、新鲜度（`刚刚更新` / `数据可能已过期` / `正在更新…`）、玩家总数（`共 106 名玩家`，用实际 `total`）、刷新按钮。
3. **筛选区**
   - 分类 tabs：10 个（顺序同 §3.3），桌面可一行，窄屏横向滚动且不撑破页面；当前项有实色下划线或实色文字，不靠渐变。
   - 职业筛选：原生 `<select>` 或自定义无障碍列表；默认“全部职业”；选项顺序同 §3.4。
   - 可选：右侧显示当前分类说明的一句短描述（例如“按通关进度排序”），来自 i18n，不要长段落。
4. **榜单表格**
   - 列：`名次`、`玩家`、`职业`、`数值`、`附加信息`（`附加信息` 在移动端可合并到数值下方或隐藏空列）。
   - 数值列按分类显示 §3.3 的主值+附加信息（如 `等级 99` 下方 `转生 15`；`27/57` 下方 `MVP 36`）。
   - 前三名用克制的视觉层级（字重/浅色底/小号序号），不用奖牌图片、金色渐变或夸张动画。
   - 每行高度舒适（桌面约 48–56px）；玩家名过长截断并加 `title`；不要横向撑破页面。
   - 表格上方或下方显示“上游仅返回前 30 名，共 {total} 人”（当 `total > rows.length`；否则显示 `共 {total} 人` 或 `显示 {n} 人`）。
5. **页脚**
   - 数据来源说明：`数据来自 GUOFU 公共接口 · 非官方粉丝站点` / `資料來自 GUOFU 公共介面 · 非官方粉絲站點`
   - 可选显示构建版本号（来自 `build.json`）；不放外部链接、不放假入口。
6. **移动端（≤720px）**
   - 顶栏高度收紧，语言/主题控件不挤压品牌；筛选区横向滚动有清晰边缘提示（不依赖 hover）。
   - 表格可改为“排名 + 玩家/职业/数值”纵向紧凑行或横向滚动表格（选其一实现并验收）；页面本身不得横向滚动。
   - 主要按钮触达区域 ≥44×44px。

### 5.2 状态与交互

| 状态 | 显示 | 行为 |
|---|---|---|
| 首次加载 | 标题/筛选/表头 + 轻骨架行 | 请求进行中，刷新按钮禁用或显示“刷新中…” |
| 刷新中（已有旧数据） | 保留旧行，顶部/按钮显示“正在更新…” | 可切分类/职业并取消旧请求 |
| 成功 | 新数据 + 数据时间 + 新鲜度 | 若 `total > rows.length` 显示 Top 30 提示 |
| 空数据（200 且 `rows=[]`） | 空状态插画可省，显示“暂无榜单数据” | 保留筛选与刷新按钮 |
| 首次加载失败 | 错误说明 + 重试按钮 | 重试调用 `loadRank` |
| 刷新失败但已有旧数据 | 保留旧数据 + “刷新失败，显示上次数据” toast/行内提示 + 重试 | 不把旧数据误标成“刚刚更新” |
| 429 限流 | `请求过于频繁，请稍后重试`，有 Retry-After 时可显示秒数 | 重试按钮手动触发，不自动重试 |
| Worker 502/超时/格式错 | `读取榜单失败，请稍后重试` + 重试 | 不显示上游原始堆栈/错误文本 |
| 非法分类/职业（URL 参数） | 回退 `power/all` 并清理 URL | 不调用非法请求 |
| 改变语言 | 所有 UI、分类/职业标签、表头、错误/空状态、页脚立即更新 | 不重新请求数据；`document.documentElement.lang` 同步 |
| 改变主题 | 立即切换 CSS 变量；`auto` 跟随系统 `prefers-color-scheme` | 写入 `localStorage`；不重新请求数据 |
| 无障碍 | 用 `aria-live="polite"` 宣布“已更新/读取失败”；tabs 用 `role=tablist/tab` + `aria-selected`；焦点可见；关闭动画时尊重 `prefers-reduced-motion` | 键盘可完成全部操作 |

禁止：

- 任何自动定时轮询（包括成功后的 `setTimeout` 刷新）。
- 让旧请求覆盖新请求（必须 Abort + 序列号双保险）。
- 切换分类/职业时把旧榜单当新分类的结果显示（除非明确标注“上次数据”并很快替换；更简单：切换筛选时清空旧行显示骨架）。
- 将 `total`、`stages` 或榜单行数写死。
- 用 `innerHTML` 拼接玩家名。

### 5.3 品牌字串（锁定）

- 主标题：`RO-Guofu`（两种语言都不翻译、不变形）。
- 品牌副标：
  - 简体：`RO幸存者 · 实时榜单`
  - 繁體：`RO倖存者 · 即時榜單`
- 保留描述词：`RO国服` / `RO國服`（可放在 eyebrow 或副标，不可替代主标题）。
- 页面 H1：简体 `实时榜单`；繁體 `即時榜單`。
- 主要 UI 文案（实施时以 `i18n.js` 为唯一来源）：

| key | zh-Hans | zh-Hant |
|---|---|---|
| `brand.name` | `RO-Guofu` | `RO-Guofu` |
| `brand.sub` | `RO幸存者 · 实时榜单` | `RO倖存者 · 即時榜單` |
| `brand.region` | `RO国服` | `RO國服` |
| `hero.eyebrow` | `RO国服 · GUOFU 服务器` | `RO國服 · GUOFU 伺服器` |
| `hero.title` | `实时榜单` | `即時榜單` |
| `hero.lede` | `从 GUOFU 最新榜单读取数据，按分类与职业查看前 30 名。` | `從 GUOFU 最新榜單讀取資料，按分類與職業查看前 30 名。` |
| `job.all` | `全部职业` | `全部職業` |
| `action.refresh` | `刷新` | `重新整理` |
| `action.refreshing` | `刷新中…` | `重新整理中…` |
| `action.retry` | `重试` | `重試` |
| `meta.dataTime` | `数据时间` | `資料時間` |
| `meta.justUpdated` | `刚刚更新` | `剛剛更新` |
| `meta.stale` | `数据可能已过期` | `資料可能已過期` |
| `meta.total` | `共 {total} 名玩家` | `共 {total} 名玩家` |
| `meta.cap` | `上游仅返回前 30 名，共 {total} 人` | `上游僅返回前 30 名，共 {total} 人` |
| `state.loading` | `正在读取榜单…` | `正在讀取榜單…` |
| `state.empty` | `暂无榜单数据` | `暫無榜單資料` |
| `state.error` | `读取榜单失败，请稍后重试` | `讀取榜單失敗，請稍後重試` |
| `state.refreshFailed` | `刷新失败，显示的是上次数据` | `重新整理失敗，顯示的是上次資料` |
| `state.rateLimited` | `请求过于频繁，请稍后重试` | `請求過於頻繁，請稍後重試` |
| `col.rank` | `名次` | `名次` |
| `col.player` | `玩家` | `玩家` |
| `col.job` | `职业` | `職業` |
| `col.value` | `数值` | `數值` |
| `col.extra` | `附加信息` | `附加資訊` |
| `footer.source` | `数据来自 GUOFU 公共接口 · 非官方粉丝站点` | `資料來自 GUOFU 公共介面 · 非官方粉絲站點` |
| `theme.auto` | `跟随系统` | `跟隨系統` |
| `theme.light` | `浅色` | `淺色` |
| `theme.dark` | `深色` | `深色` |

分类/职业标签见 §3.3、§3.4；所有可见文案都必须能从 i18n 字典取得。

### 5.4 设计规范（Apple 官网式信息界面）

方向：**克制、精确、呼吸感强的数据阅读面**。不是游戏官网、不是赛博仪表盘、不是紫蓝渐变 SaaS 卡片墙、不是玻璃拟态；不做多余装饰，数据与排版是主视觉。遵循 `impeccable` 的 Operate/Read 模式原则：可扫读、状态一致、少干扰。

建议 token（若 DESIGN.md 有扩展，不得偏离这些基准）：

```css
:root {
  color-scheme: light;
  --bg: #f5f5f7;
  --surface: #ffffff;
  --surface-2: #fbfbfd;
  --text: #1d1d1f;
  --text-2: #6e6e73;
  --text-3: #86868b;
  --line: rgba(0, 0, 0, 0.12);
  --line-soft: rgba(0, 0, 0, 0.07);
  --accent: #0071e3;
  --accent-hover: #0077ed;
  --accent-soft: rgba(0, 113, 227, 0.10);
  --danger: #b42318;
  --success: #1d7a3e;
  --radius-sm: 8px;
  --radius-md: 12px;
  --radius-lg: 18px;
  --space-1: 4px;
  --space-2: 8px;
  --space-3: 12px;
  --space-4: 16px;
  --space-5: 24px;
  --space-6: 32px;
  --space-7: 48px;
  --maxw: 1120px;
  --font: -apple-system, BlinkMacSystemFont, "SF Pro Text", "SF Pro Display",
          "PingFang SC", "PingFang TC", "Segoe UI", system-ui, sans-serif;
}

@media (prefers-color-scheme: dark) {
  :root:not([data-theme="light"]) {
    color-scheme: dark;
    --bg: #000000;
    --surface: #1d1d1f;
    --surface-2: #151517;
    --text: #f5f5f7;
    --text-2: #a1a1a6;
    --text-3: #8e8e93;
    --line: rgba(255, 255, 255, 0.16);
    --line-soft: rgba(255, 255, 255, 0.10);
    --accent: #2997ff;
    --accent-hover: #4aa8ff;
    --accent-soft: rgba(41, 151, 255, 0.16);
    --danger: #ff6961;
    --success: #5ac878;
  }
}

:root[data-theme="dark"] {
  color-scheme: dark;
  --bg: #000000;
  --surface: #1d1d1f;
  --surface-2: #151517;
  --text: #f5f5f7;
  --text-2: #a1a1a6;
  --text-3: #8e8e93;
  --line: rgba(255, 255, 255, 0.16);
  --line-soft: rgba(255, 255, 255, 0.10);
  --accent: #2997ff;
  --accent-hover: #4aa8ff;
  --accent-soft: rgba(41, 151, 255, 0.16);
  --danger: #ff6961;
  --success: #5ac878;
}
```

说明：主题实现可用 `data-theme="light|dark|auto"`；`auto` 时删掉/忽略显式 dark 覆盖，让 `prefers-color-scheme` 生效。必须在暗色与浅色下都检查对比度（正文/次要文字 ≥ 4.5:1，大号文字 ≥ 3:1）。

布局与字体：

- 桌面最大宽 1120px 居中；两侧至少 24px；移动 16–20px 边距。
- H1 桌面 44–56px / 行高 1.05，移动 32–36px；字重 600；字距收紧（约 -0.02em）。
- 正文 15–16px，辅助 12–13px；数字用 `font-variant-numeric: tabular-nums`。
- 卡片/面板最多 1px 细线 + `--radius-lg`，投影仅极轻或无；禁止大面积渐变、发光、玻璃模糊、高饱和描边。
- 仅一个强调色（苹果蓝）用于当前 tab、主按钮、焦点环和链接；危险/成功仅用于状态。
- 按钮：主按钮实色 `--accent` 白字；次按钮透明/浅灰底+细边；hover 只做颜色/轻微位移，不做夸张缩放。
- 动效 150–200ms ease；`prefers-reduced-motion: reduce` 时关闭过渡与骨架动画。
- 焦点态：`outline: 2px solid var(--accent); outline-offset: 2px;` 清晰可见。
- 不做暗黑霓虹、电竞紫、玻璃拟态、厚重阴影、金色奖牌/星星、渐变文字、emoji 图标堆砌。
- 响应式断点至少覆盖：320、390、768、1024、1440px；不能用 `overflow-x:hidden` 掩盖溢出，必须保证内容适配。

### 5.5 必须执行的 `impeccable` 流程

新工作区开始界面工作前：

1. 加载技能 `impeccable`。
2. 以**新工作区**为 cwd 运行技能说明中的 context（每会话一次），按提示读取所需参考；新界面属于新 surface，按 `init` → `new-work` 路由，产出 `PRODUCT.md` 与 `DESIGN.md`：
   - `PRODUCT.md`：用户是谁（GUOFU 玩家）、场景（快速查当前榜）、页面唯一任务（按分类/职业看前 30 名实时榜）、不做什么。
   - `DESIGN.md`：设计立场、反参考（拒绝玻璃拟态/霓虹电竞/渐变 SaaS 卡片/厚重阴影）、色彩 token、字体与字号层级、间距、组件状态、响应式规则、简繁文案策略。本文 §5.4 作为直接输入，不得偏离。
3. 首次改动任何 UI 前，读取 `reference/craft-floor.md`（按技能给出的路径）。
4. 实现后用技能提供的浏览器/截图方式在**实际交付尺寸**（桌面 1440×900、移动 390×844）检查：视觉层级、对比度、键盘焦点、溢出、加载/空/错/限流状态、简繁切换与暗色模式；持续到问题修复。
5. 收尾按技能建议做 polish/harden；不要增加本文范围外的页面或功能。

---

## 6. 定时抓取保留数据模型（仅文档，不实施）

v1 不创建数据库、不写采集器、不加计划任务、不调用任何写接口。以下只用于接口设计与未来扩展；可在 `docs/history-model.md` 保存，并在配置中保留 `features.history = false`。**不要在 v1 页面请求、构建或部署中启用它。**

### 6.1 概念模型

- `snapshot`：一次对某个 `cat + job` 的上游抓取结果（元数据）。
- `rank_entries`：该快照中 30 行名次明细。
- 唯一性：同一 `(cat, job, upstream_at)` 或同 payload hash 不应重复入库。
- 历史接口只能读；永不写回上游。

PostgreSQL 示意（仅供未来迁移使用，**v1 不执行**）：

```sql
CREATE TABLE rank_snapshots (
  id            BIGSERIAL PRIMARY KEY,
  cat           TEXT NOT NULL,
  job           TEXT NOT NULL,
  fetched_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
  upstream_at   BIGINT NOT NULL,
  upstream_now  BIGINT,
  total         INTEGER,
  stages        INTEGER,
  row_count     INTEGER NOT NULL,
  payload_hash  TEXT NOT NULL,
  raw_json      JSONB,
  UNIQUE (cat, job, upstream_at)
);
CREATE INDEX rank_snapshots_lookup_idx
  ON rank_snapshots (cat, job, fetched_at DESC);

CREATE TABLE rank_entries (
  snapshot_id BIGINT NOT NULL REFERENCES rank_snapshots(id) ON DELETE CASCADE,
  rank        INTEGER NOT NULL,
  name        TEXT NOT NULL,
  job         TEXT,
  promotion   TEXT,
  value       NUMERIC,      -- 上游 v；时长单位为秒，其余按分类口径
  sub         NUMERIC,      -- 上游 sub：转生/MVP数/楼层等，按分类解释
  gender      CHAR(1),      -- 上游 g: m/f
  is_mine     BOOLEAN DEFAULT false,
  up          INTEGER,      -- 仅 kafra 可选字段；语义确认前只存不用
  PRIMARY KEY (snapshot_id, rank)
);
CREATE INDEX rank_entries_name_idx ON rank_entries (name);
```

### 6.2 `HistoryStore` 接口占位

```ts
// features.history = false in v1; no implementation is instantiated.
interface SnapshotQuery {
  cat: string;
  job: string;
  from?: string;   // ISO timestamp
  to?: string;
  limit?: number;
}

interface HistoryStore {
  saveSnapshot(snapshot: RankSnapshot, entries: RankEntry[]): Promise<number>;
  listSnapshots(query: SnapshotQuery): Promise<RankSnapshot[]>;
  getEntries(snapshotId: number): Promise<RankEntry[]>;
  latestSnapshot(cat: string, job: string): Promise<RankSnapshot | null>;
}
```

v1 可只定义类型/注释或空接口占位；不安装数据库驱动、不写迁移脚本、不把任何历史查询接到页面。

---

## 7. 新工作区实施顺序

### 步骤 0：环境与外部前置

确认三项，缺少的按操作者提供值记录，不要猜：

- [ ] 新工作区路径、新 GitHub 仓库名/账号、Pages 最终 Origin（占位：`guofu-rank`、`https://<account>.github.io`）。
- [ ] 中转宿主：Cloudflare 账号/workers.dev 子域，或可用的 HTTPS 443 反代主机。
- [ ] Worker/反代到 `45.207.215.237:3002` 的实际连通性（先做最小 GET 验证）。

### 步骤 1：设计初始化（impeccable）

- 加载 `impeccable`，运行 context（每会话一次）。
- 走 `init` → `new-work`，创建 `PRODUCT.md`、`DESIGN.md`（范围、约束、反参考、token、状态、响应式）。
- 在写任何 UI 代码前读取 `reference/craft-floor.md`。

### 步骤 2：搭独立仓库与前端骨架

- 建新工作区结构（§4.2）；把本文复制为 `docs/HANDOFF.md`。
- 写 `src/index.html`、`styles.css`、`i18n.js`、`app.js`、`config.example.js`、`config.js`。
- 用 `src/config.example.js` 作为模板；本地开发指向本地 dev relay（`http://127.0.0.1:8787`），生产指向最终 Worker URL。
- 先用 mock JSON/SVG 检查布局与长名字截断，再接入真实中转。

### 步骤 3：中转实现与自测

- 在 `worker/` 落 §4.4 参考实现；`wrangler.toml` 填入 `UPSTREAM_BASE` 和本地/Pages 允许 Origin。
- 本地 `wrangler dev` 或同契约本地代理启动后，执行最小契约测试：
  - [ ] `GET /api/rank?cat=power&job=all` 返回 200 且 `rows/jobs/at/total` 存在；
  - [ ] 10 个分类逐一 200（job=all）；
  - [ ] `OPTIONS` 返回 204，含允许方法/头与正确 ACAO；
  - [ ] 非法 `cat` / `job` 返回 400，不访问上游；
  - [ ] 两次连续请求看缓存（MISS→HIT；15 秒后再 MISS）；
  - [ ] 429/502/上游超时路径可通过故障注入或单元测试验证；
  - [ ] `Origin: https://<pages-origin>` 返回允许的 ACAO；未授权 Origin 返回 403。
- 部署 Worker（或 443 反代）；把实际 `relayBase` 写入 `src/config.js`，确保 `ALLOWED_ORIGINS` 包含 Pages Origin 和本地开发 Origin。

### 步骤 4：构建与自动检查

- 实现 `scripts/build_pages.py`（或等价脚本）：`python scripts/build_pages.py` 生成 `dist/` 和版本戳。
- `node --check src/app.js`、`node --check src/i18n.js`、`node --check worker/src/index.js`（若使用 JS 语法检查；Worker 代码在 Cloudflare 模块语法下检查）。
- 实现并运行 `scripts/qa_site.py`：
  - 产物存在；HTML 引用的 CSS/JS 都在 `dist/`；
  - 无外链字体/CDN/运行时脚本；
  - 无 `RORank` 运行时引用、无占位符残留；
  - `i18n` 简繁 key 一致；
  - 包含 10 个分类键、11 个职业过滤键、白名单与错误码；
  - 配置里 `relayBase` 为最终生产 URL（本地构建可例外并标记）；
  - `worker/` 源码只代理 `/api/rank`，无 POST/PUT/DELETE 转发，无密钥。
- 运行 `scripts/qa_relay.py` 对本地/已部署中转做 HTTP 契约测试并保存输出到 `docs/qa/`。

### 步骤 5：浏览器验收

用 Playwright/可用浏览器自动化在 `dist/` 本地静态服务（如 `python -m http.server 8000 -d dist`）上跑 §8.2 清单，截图保存 `docs/qa/`。如果环境无浏览器自动化，逐项手工验证并记录命令/证据，不要跳过。

### 步骤 6：发布与线上验证

- 按操作者指令创建公开新仓库、发布 `dist/` 到 Pages；不要触碰 RORank。
- 发布完成后更新 Worker `ALLOWED_ORIGINS` 为最终 Pages Origin（含自定义域名时一并加入）并重新部署。
- 用实际 Pages URL 做线上验收（§8.4）：从线上 Origin 请求 Worker、打开页面、检查 10 类筛选、简繁/主题/localStorage、网络请求与错误状态；保存结果。
- 输出最终报告：Pages URL、Worker URL、`build.json` 版本、测试命令与结果、上线前置项（端口/账号等）、任何与交接文档的差异。

---

## 8. QA 门槛与验收

### 8.1 自动检查（`scripts/qa_site.py` 至少覆盖）

- [ ] 构建产物：`dist/index.html`、`styles.css`、`app.js`、`i18n.js`、`config.js`、`build.json` 存在且非空。
- [ ] 无 `RORank` 运行时依赖；无 `file://`/绝对本机路径；无外链 CDN/字体。
- [ ] HTML 引用文件存在；版本参数 `?v=` 在 CSS/JS 上存在。
- [ ] `zh-Hans` 与 `zh-Hant` key 集合一致；每个分类/职业/列名/状态/错误文案都有两种语言值。
- [ ] 分类白名单 10 个、职业过滤 11 个（含 `all`）；无 `page`/`offset`/`limit` 变化逻辑依赖。
- [ ] 前端包含 `AbortController`/请求序号/`cache:'no-store'`/`credentials:'omit'`；不含 `setInterval` 数据轮询。
- [ ] Worker 白名单仅 `/api/rank`；含 CATS/JOBS 校验、CORS、OPTIONS、超时重试、TTL 10–15 秒、429/502；无写方法转发。
- [ ] 占位符未残留（构建模式下）；`relayBase` 非空且不是示例域名（本地开发构建用显式标记）。

### 8.2 浏览器验收（桌面 1440×900 + 移动 390×844；另抽查 768/1024/320）

- [ ] 初始加载：默认 `power` + `all`；显示品牌、H1、10 个分类 tab、全部职业+10 职业、表头、榜单行、数据时间、总人数。
- [ ] 首屏只发 1 次榜单请求；等待 30 秒，确认没有自动轮询/定时请求。
- [ ] 依次点击 10 个分类：网络请求 URL 的 `cat` 正确，表格按该分类格式显示；加载中不显示上一分类的旧数据。
- [ ] 切换全部/10 个职业：`job` 参数正确；无结果/空数据时显示空态；筛选状态保留。
- [ ] 快速连点 A→B→C 分类：最终只显示 C 的数据，无过期响应覆盖（Abort + seq）。
- [ ] 点刷新：按钮进入刷新态/禁用；成功后数据时间更新；不产生后台轮询。
- [ ] 当 `total > rows.length` 显示“上游仅返回前 30 名，共 {total} 人”；`total`、`rows.length` 使用接口值。
- [ ] 刷新失败 mock（未启动代理/拦截请求）：初次加载显示错误+重试；已有数据时保留旧数据并标“刷新失败”，不冒充刚刚更新。
- [ ] 模拟 429 与 502 响应：显示友好错误和重试，控制台无未捕获异常。
- [ ] 简繁切换：H1、副标、分类/职业标签、表头、时间/总数/上限提示、按钮、错误/空状态、页脚全部切换为对应语言；`document.lang` 更新；刷新页面后语言保留；切换不发生榜单请求。
- [ ] 主题：浅色/深色/跟随系统可用；跟随系统时切系统主题能即时跟随；刷新页面后保留手动选择；两套主题文字对比度可读。
- [ ] 注入测试玩家名（如 `<img src=x onerror=...>` 的 mock 响应）在页面中只能作为纯文本显示，不执行脚本；所有上游字符串按文本渲染。
- [ ] 键盘：Tab 可达语言/主题/刷新/分类/职业；焦点环可见；回车/空格可操作按钮；表格可读。
- [ ] 响应式：320/390/768/1024/1440 宽度下无页面级横向滚动；长玩家名/长职业名截断不破版；按钮点击区≥44px（移动）。
- [ ] `prefers-reduced-motion` 下无冗余动画；骨架/过渡可关闭。
- [ ] 控制台无报错；除 Worker API 外无第三方网络请求。

### 8.3 中转验收（对本地 dev 与最终部署各跑一次）

- [ ] `GET /api/rank?cat=power&job=all` 经 Worker 返回 200，JSON 结构与上游一致。
- [ ] 10 个分类全部 200；`job=swordsman` 200。
- [ ] `OPTIONS` 204 + 允许头；`GET` 带 Pages Origin 含正确 `Access-Control-Allow-Origin`，且 `Vary: Origin`。
- [ ] 不允许的 Origin 得到 403 或不放行 CORS（按实现契约）。
- [ ] `cat=bad`/`job=bad` 400；`POST /api/rank` 405；`/api/other` 404。
- [ ] 连续请求同一分类：第 2 次约 15 秒内命中缓存（`X-Relay-Cache: HIT` 或计数验证）；超过 TTL 重新命中上游。
- [ ] 超时/上游 5xx/非法 JSON：返回 502 且不泄漏堆栈；重试逻辑有测试证据。
- [ ] 限流：单元测试或短时间大量请求触发 429，并带 `Retry-After`；说明其尽力而为性质。
- [ ] 响应中没有 `Set-Cookie`、没有上游凭据、没有内部路径；缓存响应按当前 Origin 重写 CORS。
- [ ] 最终部署确认 Worker 实际访问 `45.207.215.237:3002` 成功；若使用 443 反代也通过同一契约测试。

### 8.4 发布后验收

- [ ] 打开真实 Pages URL：首屏无 404、无混合内容、无 CORS 报错。
- [ ] 10 个分类与全部/若干职业筛选经线上 Worker 返回真实数据；显示线上 `total` 与 cap 提示。
- [ ] 静态资源响应 200，版本戳正确；`build.json` 与发布文件哈希一致（如脚本支持）。
- [ ] Worker 实际返回 CORS 头匹配最终 Pages Origin；本地开发 Origin 若不再需要可从生产 allowlist 移除。
- [ ] 用真实浏览器或 `curl` 校验页面 HTML/CSS/JS 哈希与 `dist/` 一致；无旧版缓存残留。
- [ ] 移动端真实尺寸或设备模拟验收通过；简繁/主题偏好刷新后保留。
- [ ] 记录线上证据（截图、请求/响应头、测试日志）到 `docs/qa/`。

### 8.5 Definition of Done

- [ ] 范围仅为 §1.1；§1.2 的非目标一个都没做。
- [ ] 设计：`PRODUCT.md`、`DESIGN.md` 存在；impeccable 的 context/init/new-work/craft-floor 流程有记录；渲染验收通过。
- [ ] 前端：10 分类、11 职业筛选、Top 30 + cap、状态齐全、简繁、主题、键盘可达、无溢出、无 XSS。
- [ ] 中转：独立部署、只读 `/api/rank`、CORS、缓存、超时/重试、限流、错误语义、端口连通性验证。
- [ ] 自动检查、浏览器验收、中转验收、线上验收全部有证据。
- [ ] 新仓库/RORank 互不影响；无 RORank 运行时引用；无密钥入库。
- [ ] 最终报告已交付（URL、测试结果、上线前置、已知限制）。

---

## 9. 已知坑与反模式

1. **直连上游必失败**：`GET` 没有 ACAO，`OPTIONS` 是 501；不要在浏览器直接 `fetch('http://45.207.215.237:3002/...')`。必须经中转。
2. **上游不是分页 API**：`limit/page/offset/per` 都被忽略，固定 30 行；不要做分页器，也不要用 `page=2` 尝试拿 31–60 名。
3. **不要写死 106 / 57 / 30**：`total` 会随玩家数变，`stages` 会随版本变，`rows` 可能少于 30；一律按响应值显示并验证类型。
4. **Worker 出站端口风险**：3002 不是标准 443/80；部署前必须实测 Workers 是否能访问；失败时换同契约的 443 反代。把连不通当成上线阻断，不要默默让前端报错。
5. **缓存与 CORS 组合坑**：不要把带有某 Origin 的 `Access-Control-Allow-Origin` 的缓存响应直接发给另一个 Origin。参考实现缓存正文，再按当前请求重建响应头。
6. **Worker 内存限流不是全局**：不同边缘节点/isolate 各自计数；文档和报告要如实写“简单尽力限流”，不要宣称严格全局限流或防 DDoS。
7. **不要移植 RORank 的旧关卡名列表**：`RKSTAGES` 只有 15 项，上游 `stages` 已是 57；只展示数字进度。RORank 的其他 Big JSON、wiki/inspect 分片、拍卖、Service Worker 都与此站无关。
8. **XSS**：玩家名是上游不受控文本；必须 `textContent`/转义，不能拼 `innerHTML`；mock 测试带 `<img onerror>` 的名字。
9. **时间戳单位**：`at/now` 可能是 ms（实测）；用 `v < 1e12 ? v*1000 : v` 归一化；用服务端 `now-at` 判断新鲜度，不用本机时钟硬判；展示固定 `Asia/Shanghai`。
10. **`up` 字段语义未定**：只看到 kafra 有；v1 不显示、不据此排序。`me/mine` 匿名不展示，不做登录。
11. **职业键与进阶**：`promotion` 可能与 `job` 相同；不同则显示“基础 → 进阶”；未知键回退原字符串；`bard` 女性显示舞娘/舞孃。
12. **刷新竞态**：用户快速切分类/职业时，旧请求晚到会覆盖新数据；AbortController + 请求序号都要有。切换筛选时不要展示上一分类的数据标签为新分类。
13. **自动轮询**：用户明确不做后台定时刷新；不要因“实时”字样自行加 `setInterval`。手动刷新与切筛选已足够。
14. **翻译**：只翻 UI 文案与固定标签；玩家名保持原样；不要引在线翻译 API。简体/繁體 key 必须同步维护。
15. **缓存旧版**：首版不用 Service Worker；静态资源用版本戳；Worker 只缓存 10–15 秒且榜单数据不落 localStorage。
16. **新工作区隔离**：不复制 RORank 的大量历史脚本/计划任务，不改 RORank 页面或发布目录。

---

## 10. 上线前置待办（需要操作者/新工作区确认）

- [ ] **新仓库与 Pages**：GitHub 账号/仓库名（占位 `guofu-rank`）、公开访问、最终 Pages Origin（用于 CORS allowlist）。
- [ ] **中转宿主**：Cloudflare 账号及 workers.dev 子域；或备用 HTTPS 443 反代主机（若 3002 在 Workers 出站被拦）。
- [ ] **端口连通性**：部署前用 Worker 或反代实测上游 3002 端口；记录结果。
- [ ] **发布时间**：按新工作区的操作者指令执行；本交接不包含 commit/push。

无其他未决产品问题：Q1–Q15 已全部确认；名字最终以 **RO-Guofu** 展示，保留 RO幸存者/RO倖存者字样。

---

## 11. 新会话启动提示词（复制到新工作区）

> 使用方式：先把本交接文档复制到新工作区的 `docs/HANDOFF.md`，再把下段发给新工作区的 AI。

```text
你在一个全新的独立工作区里负责实现「RO-Guofu 同源游戏实时榜单站」。第一步：完整阅读 `docs/HANDOFF.md`（这是唯一需求与契约来源），并在开始任何设计或代码前，加载 `impeccable` 技能，按它的流程在新工作区执行 context，然后 init / new-work，产出 PRODUCT.md 与 DESIGN.md；首次改 UI 前读 craft-floor。

硬约束：只做单页实时榜单——10 个分类 tab × 全部/10 个职业筛选 × Top 30 表格，带数据时间/总人数/刷新按钮；默认简体并可切繁體；默认 auto 主题（跟随系统，浅色环境为浅色）并可手动切换；品牌主标题 RO-Guofu，保留 RO幸存者/RO倖存者副标。不要做玩家详情、搜索、历史榜单、图鉴、计算器、自动后台轮询、定时抓取、数据库；历史只按交接文档 §6 留文档与接口占位。不要修改 RORank；本站在新工作区、新仓库、独立 Pages 上。

数据路径固定：静态页只通过独立只读中转请求 `${relayBase}/api/rank?cat=...&job=...&limit=100`；中转首选 Cloudflare Worker（按 §4.4 参考实现补 CORS、缓存 10–15 秒、超时重试、简单限流、白名单校验），绝不可直连上游。先验证 Worker/反代能否访问 http://45.207.215.237:3002（非标准端口）；若不能，按文档换成同契约的 HTTPS 443 反代并把原因写入报告。

工作顺序：读取 HANDOFF → 检查/索取上线前置（新仓库账号、Pages Origin、Worker 或备用反代）→ 按 impeccable 产设计文档 → 实现静态页和中转 → 自动 QA → 桌面 1440×900 与移动 390×844 浏览器验收（加载/错误/429/上限提示/竞态取消/简繁/主题/XSS）→ 在操作者许可下发布并做线上验收。不得猜造未验证的 API 行为；缺访问信息时只问具体缺失项。最终交付 Pages URL、Worker URL、构建版本、测试证据与已知限制。

交接文档 §3 的实测数据、§4 的契约、§5 的品牌/视觉规则与 §8 的 QA 门槛全部适用；完成标准按 §8.5。
```

---

*本文档记录的是 2026-12-24 的实测与冻结决策。上游数据/接口若变化，先复测再更新 §3 与 §4，不要悄悄改变已确认的产品范围。*
