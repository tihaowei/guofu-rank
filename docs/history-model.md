# 历史榜单数据模型（预留，不在首版启用）

首版站点只做实时查询。本文件定义未来可以接入历史榜单时的数据契约与接口边界，**不包含**采集任务、数据库实例、cron 或历史页面。`src/config.js` 中 `features.history` 必须保持 `false`；`app.js` 不会在首版读取历史数据或渲染历史 UI。

## 1. 设计原则

- **快照优先**：历史榜单以一次“服务器返回的榜单状态”为单位保存，不把实时轮询结果当成历史事实。
- **不篡改上游**：快照保留上游原始 `at`、`now`、`total`、`stages`、`jobs`、`rows`；派生的展示字段单独存放。
- **幂等与去重**：同一来源、同一 `(cat, job, at)` 的重复采集只保留一条；以 `at` 作为服务器侧观测时间，不使用采集者本机时钟覆盖。
- **按需启用**：只有存储、采集频率、保留周期、隐私与查询接口都确定后，才把 `features.history` 置为 `true`。

## 2. 数据形状

### 2.1 `Snapshot`

一次榜单快照（对应一次成功的上游响应）：

```ts
type Snapshot = {
  id: string;              // 稳定唯一键，建议 `${source}:${cat}:${job}:${at}`
  source: 'guofu';
  cat: string;             // 10 类之一
  job: string;             // 'all' 或 10 个基础职业 key 之一
  at: number;              // 上游榜单生成时间（毫秒）
  now: number | null;      // 上游响应时间（毫秒）；缺失时为 null
  total: number;           // 上游 total（完整榜单人数，不只是前 30）
  stages: number | null;   // 上游 stages 原值
  jobs: string[];          // 上游 jobs 原值
  capturedAt: string;      // 采集/入库时间（ISO UTC），仅用于运维排查
  rowCount: number;        // rows.length，预期 <= 30
  rows: RankEntry[];       // 原始行（见下）
};
```

### 2.2 `RankEntry` / `rank_entries` 表

每条榜单行单独存储，便于按玩家、分类或时间查询；`Snapshot.rows` 是完整快照的原始副本。

```ts
type RankEntry = {
  rank: number;            // 上游名次
  name: string;            // 玩家名
  job: string;             // 基础职业 key
  promotion: string | null; // 进阶职业 key，可为空
  v: number;               // 主数值（含义由 cat 决定）
  sub: number;             // 附加数值（分类相关）
  g: string;               // 上游分组/性别标记
  up?: number;             // 上游可选字段；首版不展示，保留原值
  mine?: number;           // 上游可选字段；不用于展示
};
```

关系表（未来数据库迁移时的最小结构）：

| 表 | 关键列 | 约束 |
| --- | --- | --- |
| `rank_snapshots` | `id`, `source`, `cat`, `job`, `at`, `now`, `total`, `stages`, `jobs`, `captured_at`, `row_count` | `UNIQUE(source, cat, job, at)`；`at` 为毫秒整数 |
| `rank_entries` | `snapshot_id`, `rank`, `name`, `job`, `promotion`, `v`, `sub`, `g`, `up`, `mine` | 外键指向 `rank_snapshots(id)`；`(snapshot_id, rank)` 唯一；仅保存上游 `rows` 中实际出现的行 |
| `history_state` | `key`, `value` | 记录已确认的游标/最新快照，便于增量采集与重试 |

时间统一存 UTC 毫秒（`at`/`now`）或 ISO-8601 UTC 字符串（`capturedAt`）；页面展示仍以 `Asia/Shanghai` 格式化。`total` 与 `rows.length` 分开保存，不能假设历史快照永远包含完整榜单。

## 3. `HistoryStore` 接口（占位）

首版不实现真实存储，仅冻结调用形状。未来存储适配器（SQLite、Postgres、KV 等）必须满足：

```ts
interface HistoryStore {
  /** 幂等写入一次快照；已存在相同 id 时返回已有记录或 no-op。 */
  putSnapshot(snapshot: Snapshot): Promise<{ inserted: boolean }>;

  /** 按分类/职业与时间范围返回快照摘要（不含 rows，避免大响应）。 */
  listSnapshots(query: {
    cat: string;
    job: string;
    from?: number;   // 含，毫秒
    to?: number;     // 含，毫秒
    limit?: number;  // 默认 50，最大 200
    cursor?: string;
  }): Promise<{ items: SnapshotSummary[]; nextCursor: string | null }>;

  /** 取单个快照完整 rows。 */
  getSnapshot(id: string): Promise<Snapshot | null>;

  /** 可选：按玩家名查历史名次，只返回该玩家实际出现过的行。 */
  findPlayer?(query: {
    name: string;
    cat?: string;
    job?: string;
    from?: number;
    to?: number;
    limit?: number;
  }): Promise<Array<{ snapshotId: string; at: number; entry: RankEntry }>>;
}

type SnapshotSummary = Omit<Snapshot, 'rows'>;
```

约束：

- 写入必须先校验上游形状（与 `docs/API.md` 的 `rows`/`jobs` 校验一致）；失败响应、非 2xx 或空壳错误不得写入历史。
- 不保存中继 HTTP 头、用户 Cookie、IP 或浏览器会话；历史数据仅来自公开榜单响应。
- 读取接口默认不含 `rows`；`getSnapshot` 才返回行，避免列表页一次拉取大量数据。
- 采集频率与上游压力需单独评审；历史功能启用前不得在首版站点里偷偷发采集请求。

## 4. 启用步骤（未来独立变更）

1. 确定存储与部署方案，实现 `HistoryStore` 及迁移脚本；建立 `rank_snapshots` / `rank_entries` 索引（`cat, job, at`、`name`）。
2. 新增采集任务：先记录原始 `Snapshot`，再做幂等去重；采集时间、并发、失败重试单独配置，不与实时页面同步触发。
3. 增加只读历史 API（建议 `/api/history/...`，与 `/api/rank` 分离）；仍沿用白名单与只读边界。
4. 页面在 `features.history` 为 `true` 且历史 API 可用时才显示入口；默认保持 `false`，不改变首版实时榜信息架构。
5. 更新 `docs/API.md`、QA 契约与测试，再单独发布。

## 5. 明确非目标（首版）

- 不做后台数据库、不建表、不跑 cron/collector、不保存任何历史数据。
- 不做玩家详情、搜索、跨日/跨周对比榜单、历史曲线图。
- 不要求中继对历史请求做任何兼容；`/api/rank` 的实时契约保持不变。
