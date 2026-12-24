# 数据与中继契约

本文记录已实测的上游字段、站点请求方式和中继行为。上游是只读公开榜单接口，**不要**在中继转发任何写操作、Cookie、Authorization 或用户身份。

## 1. 上游（只读观察）

- Base：`http://45.207.215.237:3002`（Cloudflare 出站必须改用主机名 `http://45.207.215.237.sslip.io:3002`，解析到同一 IP；直接使用 IP 字面量会被 Cloudflare fetch 以 403 `error code: 1003` 拒绝）
- Endpoint：`GET /api/rank`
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
| 403 | `origin_not_allowed` | `Origin` 不在 `ALLOWED_ORIGINS`（响应不带 CORS 头） |
| 404 | `not_found` | 路径不是 `/api/rank` |
| 405 | `method_not_allowed` | 非 `GET`/`OPTIONS`；附 `Allow: GET, OPTIONS` |
| 429 | `rate_limited` | 每 IP 每分钟超过 `RATE_LIMIT_MAX`；附 `Retry-After` 秒数 |
| 500 | `relay_internal_error` | 中继未预期异常 |
| 502 | `upstream_unreachable` | 上游网络失败（中继重试一次后仍失败） |
| 502 | `upstream_error` | 上游非 2xx（5xx 重试一次；4xx 不重试）；附 `upstreamStatus` |
| 502 | `upstream_invalid_json` | 上游 200 但不是合法 JSON |
| 502 | `upstream_invalid_shape` | 上游 JSON 缺少 `rows` 或 `jobs` 数组 |

### CORS 预检

```http
OPTIONS /api/rank?cat=power&job=all
Origin: http://127.0.0.1:8000
```

- 允许的 Origin：`204 No Content`，带 `Access-Control-Allow-Origin`、`Access-Control-Allow-Methods: GET, OPTIONS`、`Access-Control-Allow-Headers: Content-Type, Accept`、`Access-Control-Max-Age: 600`、`Vary: Origin`。
- 不允许的 Origin：`403`，不带 `Access-Control-Allow-Origin`。
- 不需要 `Access-Control-Allow-Credentials`，站点不发送凭据。

## 3. 中继行为

- **只读边界**：只接受 `GET` 与 `OPTIONS`；只转发 `/api/rank`；不转发客户端 Cookie/Authorization/自定义查询参数；不接受 POST/写入。
- **短缓存**：按 `(cat, job)` 在 Cloudflare Cache API 或本地内存中缓存 10–15 秒（默认 15 秒）。缓存命中不重新请求上游；缓存未命中时请求上游并在成功后写入。错误响应不写入缓存。本地代理可用环境变量 `CACHE_TTL` 调整，Worker 用 `CACHE_TTL` 平台变量。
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

# 自动化契约
python scripts/qa_relay.py --base http://127.0.0.1:8787
```

`qa_relay.py` 会校验预检、CORS、白名单、缓存 MISS→HIT、方法/路径限制、非法参数与 429（可用 `RATE_LIMIT_MAX=2` 启动本地中继后加 `--check-rate-limit` 验证）。

## 6. 与历史模型的关系

本文件只描述实时榜单代理。历史快照的 `Snapshot`、`RankEntry`、`rank_entries` 和 `HistoryStore` 接口在 [docs/history-model.md](history-model.md) 定义；实时站不启用历史功能（`features.history = false`）。
