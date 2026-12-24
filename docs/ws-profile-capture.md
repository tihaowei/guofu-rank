# GUOFU 玩家完整资料抓取记录（2026-12-24）

## 结论

- **HTTP `/api/inspect` 当前不可用**：上游 `http://45.207.215.237:3002` 没有注册该路由，任何未注册的 `/api/*` 都返回 `200 {"ok":true}`；匿名请求与带测试账号 session 的请求结果相同。官方前端主包的详情视图要求响应同时含 `name`、`look`、`p`，所以生产站抽屉目前只能显示“官方未返回详情”空态。
- **主城 WebSocket 的 `inspect` 请求对陌生玩家不回包**：官方客户端点击玩家菜单“查看”会发送 `{"t":"inspect","id":<id>}`，实测对排行榜上的非好友/非队友目标收不到对应 `profile`；站方此前回复口径是聊天、队友可以看，排行榜不行。
- **主城大厅广播包含完整资料**：服务端会向同大厅连接广播 `{"t":"profile","id":<id>,"name":"<昵称>","look":{...},"p":{...}}`，其中 `p` 就是官方详情所需的完整资料对象。被动监听该广播即可拿到 Top30 中在线/正在进城的玩家资料，无需发送 `inspect`，也无需任何社交操作。
- 2026-12-24 18:19（UTC+8）启动、上限 15 分钟的一次实测在约 8 分钟时捕获 Top30 中的 27 人后停止；缺失的 3 人当时没有进入大厅广播。另用仓库脚本做 45 秒短测捕获 11/30，验证脚本可独立跑通；换时段重跑可继续补抓。结果以 `capture.json` 的 `capturedCount` / `missing` 为准；详见下文“覆盖率与限制”。
- 仓库提供脱敏后的完整字段样例 [samples/ws-profile-sample.json](samples/ws-profile-sample.json) 与可复现脚本 [../scripts/capture_ws_profiles.mjs](../scripts/capture_ws_profiles.mjs)。真实玩家原始抓取含昵称和角色 id，只保存在本地，不提交仓库。

## 验证过程摘要

以下均在 2026-12-24 对 `http://45.207.215.237:3002/` 实测：

1. `GET /api/rank?cat=power&job=all&limit=100` 正常返回前 30 名与 `total`（当时 100+）。
2. `GET /api/inspect?name=<Top30 玩家>` 返回 `200 {"ok":true}`；换用登录账号的 `x-session` 或 Cookie 请求，仍为 `{"ok":true}`。
3. 下载官方主包（约 5.2 MB）定位到：
   - 详情请求：`fetch('/api/inspect?name=' + encodeURIComponent(name))`；仅当 `d.p && d.look` 时渲染详情。
   - 主城连接：`ws(s)://<host>/ws?l=1`，建连后发送 `hello`（含账号 token 与角色外观），服务端回 `welcome`（含同大厅玩家 `id/name/look/x/y`）。
   - 玩家菜单点击“查看”：发送 `{"t":"inspect","id":<目标 id>}`；收到 `profile` 时仅当 `id === inspecting` 才展示。
4. 用测试账号创建角色 `tihao11`（剑士，男）进入主城，通过 `window.__TOWN.pl.openMenu({id,name,channel})` 打开菜单并触发“查看”，确认浏览器发出 `{"t":"inspect","id":...}`；对多名在广场内、坐标真实的 Top30 玩家测试均无对应 `profile` 回包，`#inspect` 遮罩未出现。唯一看似成功的帧经核对是目标玩家同时触发的 **join 广播**，不是 `inspect` 响应。
5. 改为只监听服务端广播后，观察到大厅内玩家进城/更新时服务端广播完整 `profile` 帧（带 `name`、`look`、`p`）。用 Node 24 内置 WebSocket/fetch 编写 [capture_ws_profiles.mjs](../scripts/capture_ws_profiles.mjs) 被动收集，不发送 inspect、移动、聊天、加好友、组队或交易帧。

## 官方数据结构

WebSocket 帧（来自服务端广播）：

```json
{
  "t": "profile",
  "id": 1000006,
  "name": "示例玩家",
  "look": {
    "job": "thief",
    "promotion": "guillotine_cross",
    "jl": "thief",
    "cid": "demo000000000000",
    "gender": "m",
    "hair": 1,
    "hairColor": 16,
    "cloth": 1,
    "equip": { "headTop": 5136, "headMid": 5244, "headLow": 5811, "weapon": 13002, "offhand": 13002, "glow": "f" },
    "pet": "seeker"
  },
  "p": {
    "level": 61,
    "jobLevel": 70,
    "stats": { "str": 99, "agi": 99, "vit": 1, "int": 1, "dex": 1, "luk": 76 },
    "talents": { "thief.1.double_attack": 5, "assassin.2.p0": 5, "guillotine_cross.0.s1": 1 },
    "gear": [
      {
        "slot": "weapon",
        "itemId": 13002,
        "cards": [8004147, 8004407, 8004263, 8004399],
        "quality": 4,
        "refine": 7,
        "star": 3,
        "affixes": [
          { "stat": "agi", "value": 10 },
          { "stat": "skill", "value": 0.15, "skill": "volcano" }
        ],
        "ilvl": 10,
        "tier": 10
      }
    ],
    "record": { "stage": 25, "bestLevel": 653, "wins": 1133, "runs": 1455, "totalKills": 208741097, "mvps": 34 },
    "gs": 10841
  }
}
```

与 `GET /api/inspect` 成功响应的对应：官方前端读取 `{"ok": true, "name": "...", "look": {...}, "p": {...}}`；取上面的 `name`、`look`、`p` 并补 `"ok": true` 即等价。完整假名样例见 [samples/ws-profile-sample.json](samples/ws-profile-sample.json)（仅替换玩家名、id、角色 cid、名次战力，其余字段与结构保留自真实抓取）。

### 字段字典

| 位置 | 字段 | 类型 | 说明 / 实测取值 |
| --- | --- | --- | --- |
| `look` | `job` | string | 基础职业 key，如 `thief` / `acolyte` / `merchant` |
| `look` | `promotion` | string | 进阶职业 key，如 `guillotine_cross` / `arch_bishop` / `mechanic`；部分角色缺失 |
| `look` | `jl` | string | 职业谱系 key（样例为 `thief`）；部分帧存在 |
| `look` | `cid` | string | 16 位角色 id（已脱敏为 `demo000000000000`）；部分帧存在 |
| `look` | `gender` | string | `m` / `f` |
| `look` | `hair`、`hairColor`、`cloth` | number | 外观编号 |
| `look` | `equip` | object | 外观装备映射；键见 `headTop/headMid/headLow/weapon/offhand/shield/glow/cart` 等，缺省即无 |
| `look` | `pet` | string | 宠物 key，如 `seeker` / `munak` / `poporing` / `picky` / `bon_gun` |
| `p` | `level`、`jobLevel` | number | 角色等级、职业等级 |
| `p` | `stats` | object | `str`、`agi`、`vit`、`int`、`dex`、`luk` 六维 |
| `p` | `talents` | object | `{ "<职业/分支.层.技能>": <等级>, ... }`，实测 32–56 项 |
| `p` | `gear` | array | 0–10 件装备；槽位实测 `head_top/head_mid/head_low/armor/weapon/shield/garment/shoes/acc1/acc2` |
| `p.gear[]` | `slot`、`itemId`、`cards`、`quality`、`affixes`、`ilvl`、`tier` | 混合 | `cards` 为 item id 数组；`affixes` 为词条对象数组 |
| `p.gear[]` | `refine`、`star` | number | 可选；实测部分装备缺省 |
| `p.gear[].affixes[]` | `stat`、`value` | string / number | 例：`str`、`agi`、`vit`、`int`、`dex`、`luk`、`hp`、`spd`、`cd`、`flee`、`area`、`armor`、`skill` |
| `p.gear[].affixes[]` | `skill` | string | 仅 `stat: "skill"` 时出现，值为技能 key |
| `p` | `record` | object | `stage`、`bestLevel`、`wins`、`runs`、`totalKills`、`mvps` |
| `p` | `gs` | number | 战力值（与榜单 `v` 对应） |

未列出的响应字段属于服务端可能扩展的字段：站点端应使用通用只读兜底（全部 `textContent`）展示，不猜测语义、不计算公式。

## 脚本用法

环境：Node 24+（内置 `fetch` / `WebSocket`），一个可登录的 GUOFU 测试账号，以及该账号下已创建的合法角色（默认 `tihao11`；不同角色需通过 `RO_CHAR_NAME` / `RO_CHAR_LOOK` 指定，否则 `hello` 不会被服务端正常接纳）。

```powershell
$env:RO_NAME='<测试账号>'
$env:RO_PASS='<密码>'
node scripts/capture_ws_profiles.mjs                  # 默认输出 docs/samples/ws-capture-<时间>，最长 900 秒
node scripts/capture_ws_profiles.mjs captures\run1    # 指定输出目录
```

| 环境变量 | 默认 | 说明 |
| --- | --- | --- |
| `RO_NAME` / `RO_PASS` | 无（必填） | 测试账号；只用于 `POST /api/login`，不写盘、不打印 |
| `RO_HTTP_BASE` | `http://45.207.215.237:3002` | 上游源站；会自动从 HTTP 推导 `ws://` |
| `RO_LOBBY` | `1` | 主城大厅编号 |
| `RO_CHAR_NAME` | `tihao11` | `hello` 使用的角色名，必须属于该账号 |
| `RO_CHAR_LOOK` | 剑士男外观 JSON | `hello` 外观；默认 `{"job":"swordsman","gender":"m","hair":1,"hairColor":0,"cloth":0,"equip":{"weapon":1101,"shield":2101}}` |
| `RO_CAPTURE_SECONDS` | `900` | 最长被动监听秒数（最小 10） |
| `RO_STOP_WHEN_COMPLETE` | `1` | 抓满榜单前 N 名即提前退出；`0` 则跑满时长 |
| `RO_PROGRESS_MS` | `30000` | 写盘与进度输出间隔（最小 5000） |

行为说明：

- 登录后拉取 `GET /api/rank?cat=power&job=all&limit=100`，只关注 `rank <= 30` 的玩家名（Top30 快照）。
- 连接 `/ws?l=<lobby>` 发送合法 `hello`，等待 `welcome` 后只读监听；每 30 秒将当前结果写入 `capture.json`，同时写缺失名单。
- 仅当收到的 `profile` 帧 `name` 属于 Top30 且 `p` 为非空对象时记录，保留服务端原始帧（不裁剪字段）。
- WebSocket 断开时 2 秒后自动重连；`finally` 中写最终快照、关闭连接并尝试 `POST /api/logout`。
- 不发送 `inspect`、移动、聊天、加好友、组队、交易等帧；不做轮询或批量预取。

输出 `capture.json` 结构：

```json
{
  "capturedAt": "2026-12-24T10:30:00.000Z",
  "source": { "httpBase": "...", "ws": "ws://.../ws?l=1", "lobby": "1", "method": "passive lobby broadcast: {\"t\":\"profile\",\"id\",\"name\",\"look\",\"p\"}" },
  "rankSnapshot": { "cat": "power", "job": "all", "at": 1766..., "total": 109 },
  "top30Count": 30,
  "capturedCount": 27,
  "missing": [{ "rank": 21, "name": "..." }],
  "captures": [{ "capturedAt": "...", "id": 917566, "name": "...", "rankRow": { "rank": 6, "name": "...", "job": "thief", "promotion": "guillotine_cross", "v": 10840 }, "profile": { "t": "profile", "id": 917566, "name": "...", "look": {}, "p": {} } }]
}
```

## 覆盖率与限制

- 本方法依赖服务端向大厅广播 `profile`：只有在该次监听期间进入主城/重新广播资料的 Top30 玩家会被捕获；一直离线或未触发广播的玩家会留在 `missing`。多次运行或更换时段重跑可提高覆盖率，但每轮都需要重新拉取榜单快照（排名与名单会变化）。
- 一次实测（2026-12-24 18:19 启动，UTC+8）：启动快照 Top30，约 8 分钟时捕获 27/30，缺失为 `#21 来打来打`、`#25 asd`、`#30 ETJUN`（随后停止，未等到 15 分钟上限）；仓库脚本另做 45 秒短测捕获 11/30。监听过程中遇到大小写或编号后缀不同的近似账号名，脚本按榜单 `name` 精确匹配，不合并不同账号。
- 玩家 `id` 每次进城/换线可能变化；跨次记录同一玩家应按 `name` 对齐，不把 `id` 当永久主键。
- WebSocket 广播是实时数据，不是历史库：无回放、无旧快照，也不包含不在线玩家的资料。
- 上游可能随时改动协议；若未来注册了 `/api/inspect` HTTP 路由或开放好友/队友详情权限，应优先用官方接口，本脚本仅作为当前环境下的替代采集方式。
- 账号密码、登录 token 不落盘；`capture.json` 含真实昵称/id，已被 `.gitignore` 排除在 `docs/samples/ws-capture-*/` 与 `captures/` 之外，提交前请核对。
