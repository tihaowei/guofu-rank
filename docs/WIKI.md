# 官方资料图鉴（Wiki）

站点提供一套随 GitHub Pages 发布的只读资料图鉴 `wiki.html`。数据从 GUOFU **公开**静态模块与资源清单抽取，覆盖职业、技能、天赋、装备、道具、卡片、怪物、关卡、地图、宠物 10 类，共 **11,687** 条（2027-01-01 官方刷新，已于 2027-01-02 发布）；页面运行时不请求官方站点、不使用中继 `/api/inspect`，也不接收任何账号或会话信息。

## 数据来源与边界

- 来源：GUOFU 官方前端公开静态文件（`build/main-*.js`、`build/soul_linker-*.js`、官方资源清单 `assets/index.json`）与公开图片资源。
- 不来源：登录接口、账号角色、排行榜玩家资料、私聊/组队等任何私有数据；抽取脚本不使用测试凭据，也不调用写接口。
- 中文内容：只采用官方静态数据中已经有中文的字段（`name` / `nameS`、`desc` / `descS`、`effects` / `effectsS`、装备 `wtypeName` / `wtypeNameS`），装备武器类型由官方 `main.js` 的 `AH_WT` 表解析繁体并生成简体。缺失官方中文名称时，简体界面保留英文/原文并标注，不做机器翻译；缺少 `effectsS` 的卡片/装备回退到官方繁体 `effects`。
- **非官方中文译注**：对带说明的记录（2,318 条：装备 902 / 道具 1,057 / 卡片 359；按唯一英文说明去重 1,027 条）中，2,169 条（984 条唯一译文文本）提供逐条中文意译，写入新增字段 `descZh`（繁体）与 `descZhS`（简体），其余 149 条新装备/道具暂无译注并回退英文原文，不改动官方 `desc`/`descS` 原文。译文源文件 `data/wiki/desc-zh-source.json` 按精确英文说明文本匹配（`texts`），并支持 `cat:id` 形式的单条覆盖；简体 `zhS` 为人工意译（术语统一：生命/魔力/防御/持续伤害/眩晕/类型/专属属性 ★/6·7·8 阶，仅官方名称后缀与无中文官方名的专名保留原样），繁体 `zhT` 由 OpenCC 转换后固化。`scripts/build_desc_zh.py` 把译文合并进 `equipment.json`/`items.json`/`cards.json` 与 `gear-lookup.json`，并在 `update_wiki.py` 每次重跑后自动执行，抓取更新不会丢失译文。界面标注“非官方中文译注 · 官方原文为英文”，不冒充官方。
- 官方未提供的结构化字段（例如 NPC 对话、任务文本、剧情正文）不收录，也不推测补写。
- 资源全部为官方公开图标/卡面/道具图的静态副本，运行时只从本站 `data/wiki/assets/` 读取。

## 数据文件

```text
data/wiki/
  meta.json            数据版本、来源、分类名、各类条数、字段说明
  index.json           全量搜索索引（schemaVersion / count / items）
  jobs.json            职业
  skills.json          技能
  talents.json         天赋
  equipment.json       装备
  items.json           道具
  cards.json           卡片
  monsters.json        怪物
  stages.json          关卡
  maps.json            地图
  pets.json            宠物
  gear-lookup.json     详情抽屉精简查表 schemaVersion 3（equipment/cards/skills 与 talents/pets/jobs 名称及官方效果）
  desc-zh-source.json  可审查的非官方中文译注源文件（schemaVersion 1：texts + 专名/术语 + cat:id 覆盖）
  local-usage.json     本服玩家公开快照的使用聚合（schemaVersion 1，非官方数据）
  assets/              目录内图片（icons / items / cards 等）
```

`data/wiki/index.json` 是搜索用的轻量索引，每项至少含 `cat`、`id`、`name`、`nameS`、`en`、`icon`、`image`、`sub`、`search`；`search` 文本由官方 `desc` 与 `descZh`/`descZhS` 各截取前 240 字符连同 ID/名称/英文名/元数据拼接而成，中英文关键词都能命中。分类文件统一为 `{schemaVersion, cat, count, items}`；每条记录保留 `id`、名称、英文名、描述、图标/图片路径与分类专属字段（例如职业 `branches` / `tier` / `hp`，装备 `slot` / `wtypeName` / `effects` / `tierEffects` / `cards` / `holders`，卡片 `compound` / `effects` / `bonuses` / `cardSlots` / `holders`）。带说明的记录另含 `descZh`（繁体）与 `descZhS`（简体）；`desc` 为空的记录不生成译文字段。`cards[].effects` 与 `cards[].effectsS` 为 5,472 张卡片全量非空的官方效果行（简体 4,910 条，其余回退繁体）；装备 `effects`/`effectsS` 覆盖 58 条带静态效果的装备，`tierEffects`/`tierEffectsS` 为 798 条装备的 12 阶嵌套数组（`tierEffects[0]` 为第 1 阶），`wtypeName`/`wtypeNameS` 覆盖 502 条（简体 344 条）。`cardSlots` 属于历史字段，只在原始 JSON 中保留，图鉴与详情抽屉主界面不展示。完整字段以 `data/wiki/meta.json` 的 `source` 与各分类 JSON 为准。

`data/wiki/gear-lookup.json` 供玩家详情抽屉使用，schemaVersion 3，顶层为 `{schemaVersion:3, sourceVersion, equipment, cards, skills, talents, pets, jobs}`：`equipment` 以 itemId 为键，含名称/英文名/图标/部位/基础属性/武器类型（`wtypeName`/`wtypeNameS`）/官方说明与译注（`desc`/`descS`/`descZh`/`descZhS`）/静态官方效果（`effects`/`effectsS`）/12 阶阶级效果（`tierEffects`/`tierEffectsS`）/职业限制/状态；`cards` 同时保留原始变体卡号（如 `5004372`）与基础卡 ID（如 `4372`，玩家卡片实例 `%10000` 的回落键），含名称/描述与译注（`desc`/`descS`/`descZh`/`descZhS`）/卡图与缩略图/怪物/合成部位/官方效果（`effects`/`effectsS`）/加成/状态；`skills` 以技能 key 为键，含名称/英文名；`talents` 为全部 3,013 条天赋的名称与职业/分支信息，`pets` 为 56 条宠物名称/图标，`jobs` 为 40 条职业名称。当前 `equipment` 95 / `cards` 327 / `skills` 66。名称（`name` 繁体、`nameS` 简体）优先采用官方客户端内置的繁体中文名称表，简体由官方 `zhcn.js` 的 T2S 表转换；`update_wiki.py` 从官方静态模块 `soul_linker` 的内嵌名称表回填，前端查表时还会对条目名做规范化回退。该文件由 `scripts/build_gear_lookup.py` 在 `update_wiki.py` 之后生成（`update_wiki.py` 同步调用生成逻辑），当前为 930,796 字节。

`data/wiki/local-usage.json` 是**本服公开快照聚合**，不是官方数据。由 `scripts/build_local_usage.py` 读取 `data/profiles.json` 的 31 名玩家离线生成，页面与构建过程都不发网络请求。结构：

```json
{
  "schemaVersion": 1,
  "generatedAt": "2027-01-01T16:04:53Z",
  "source": "本地玩家快照（data/profiles.json）",
  "playerCount": 31,
  "categories": {
    "equipment": { "<itemId>": { "players": ["玩家名"], "occurrences": 10 } },
    "cards": { "<baseCardId>": { "players": ["玩家名"], "occurrences": 12,
      "variants": { "<rawCardId>": { "players": ["玩家名"], "occurrences": 12 } } } },
    "items": {}, "skills": {}, "talents": {}, "jobs": {}, "pets": {}
  }
}
```

- `players` 按玩家名去重，`occurrences` 为快照中出现次数；`cards` 以 `%10000` 基础卡 ID 聚合，同时保留原始变体统计。
- 当前类别条目数：jobs 6 / pets 15 / equipment 95 / items 95 / cards 99 / skills 66 / talents 206。
- 主页“本服玩家正在使用”取使用最多的 18 个条目；详情页合并“本榜持有玩家”为单一聚合区，显示去重人数、出现次数与玩家名（链到榜单抽屉深链），并明确标注“来自本服快照（31 名玩家）”。旧的 `holders` 字段仅作为无 `local-usage.json` 时的回退。

当前构建 `data/wiki/` 共 3,723 个文件（含 desc-zh-source.json、gear-lookup.json、local-usage.json 与 assets）、37,773,933 字节，图鉴本体为 10 类、11,687 条（职业 40 / 技能 297 / 天赋 3,013 / 装备 961 / 道具 1,220 / 卡片 5,472 / 怪物 473 / 关卡 110 / 地图 45 / 宠物 56），数据版本 `7a844635bfdb69b50afa30e5`；2,318 条带官方说明的记录（装备 902 / 道具 1,057 / 卡片 359，去重后 1,027 条唯一英文说明）中 2,169 条带非官方中文译注（984 条唯一译文文本），其余 149 条新装备/道具暂无译注并回退英文原文。

### 官方效果与装备资料抽取

- `scripts/update_wiki.py` 在浏览器中用官方 `soul_linker` 模块读取卡片与装备定义：遍历全部 `m.bT` 卡片，对每个 bonus 调用 `.text(1)` 取官方效果，跳过 `{noLap, bsp, bv: 0}` 等官方零阶空占位；装备遍历 `m.br` 的静态 bonus `.text(1)`，并遍历 `m.bs(id, 1..12)` 取 12 阶效果；其余空值或异常立即失败，不写入半成品。
- 武器类型用官方 `main.js` 的 `AH_WT` 表把韩文 wtype 解析为繁体中文名，再由官方 T2S 表生成简体。
- 简化版写入 `effectsS`/`tierEffectsS`/`wtypeNameS`；官方没有简体文本时保留繁体回退。强化版卡号（如 `5004372`）与基础版（如 `4372`）分别保留各自官方效果；查询时原始卡号优先、基础 ID 兜底。

当前数据版本：`source.version = 7a844635bfdb69b50afa30e5`（以 `meta.json` 实际值为准）。

## 更新数据

抽取脚本：`scripts/update_wiki.py`。它从官方公开静态包重新生成 `data/wiki`，默认复用已下载的图片。

```powershell
python scripts/update_wiki.py
python scripts/update_wiki.py --refresh-assets
python scripts/update_wiki.py --max-workers 8
python scripts/update_wiki.py --reindex-only   # 不联网，仅用本地分类文件重建 index/meta/gear-lookup
python scripts/build_desc_zh.py                # 合并 data/wiki/desc-zh-source.json 并校验
python scripts/build_gear_lookup.py
python scripts/build_local_usage.py
```

- 需要本机能访问 GUOFU 公开静态站点；不需要账号、密码、token 或 relay。
- 脚本只读官方公开资产，写出 `data/wiki/meta.json`、`index.json`、10 个分类 JSON 与 `data/wiki/assets/`；更新前建议备份当前 `data/wiki/`，脚本重跑会覆盖生成的 JSON 数据。抽取完成后 `update_wiki.py` 会自动调用 `build_desc_zh.apply_source_to_records` 合并 `data/wiki/desc-zh-source.json` 中的译注并输出缺译统计（缺失译文不阻塞构建，界面回退为“本站暂无中文译注”并直接展示英文），再生成 `index.json` 与 `gear-lookup.json`。完成后再运行 `build_gear_lookup.py`（若未同步生成）、`build_local_usage.py` 与 `scripts/build_pages.py`，构建脚本会校验 Wiki 数据文件、复制到 `dist/data/wiki/`，并把它计入构建版本的 SHA-256。
- 维护译文：编辑 `data/wiki/desc-zh-source.json`（`texts` 以官方英文说明全文为键，`{zhS, zhT}`；单条覆盖用 `overrides` 的 `cat:id` 键），简体人工意译、繁体由 OpenCC `s2t` 生成后固化；`scripts/build_desc_zh.py` 校验每对译文非空、与英文原文行结构一致、英文残留仅限官方专名/后缀（`MVP`、`Boundless`、`THUNDER` 等）。

## 页面与交互

- 入口：桌面顶栏「图鉴」→ `wiki.html`；移动端顶栏直接显示「榜单 / 图鉴」；首页展示 10 个分类入口、“本服玩家正在使用”（最多 18 个）与搜索框，搜索对 `index.json` 建立内存索引，支持中文名、英文名、ID 与关键词，全部用文本节点渲染。
- 路由：`#wiki/<cat>` 分类列表（可带 `?q=<搜索词>&sort=name|id`）、`#wiki/<cat>/<id>` 详情、`#wiki/search?q=<query>` 搜索；无 hash 为图鉴首页，非法分类/不存在的条目显示明确空态。
- 详情：面包屑返回分类；主区展示图标/卡面、名称、英文名、ID、描述，随后是官方字段（装备含部位、武器类型、官方公式计算的基础属性、静态官方效果与 12 阶效果表；卡片含关联怪物、镶嵌部位与官方效果）、关联条目、“本服玩家正在使用”聚合与“原始字段（含非官方译注）”折叠块（完整展示 `desc`/`descS`/`descZh`/`descZhS`）。`cardSlots` 不进入主展示字段，只保留在原始字段中。所有官方文本与译注通过 `textContent` 写入；缺失官方字段显示统一灰字占位。
- 说明与译注展示：中文界面下，官方英文说明有译注时正文显示 `descZhS`（简体）或 `descZh`（繁体），下方标注“非官方中文译注 · 官方原文为英文”，官方英文原文放入默认收起的 `<details>`，标题“英文原文（官方）”，逐字保留换行、下划线与 `Signature ★` 等原文；缺译时正文显示“本站暂无中文译注”并直接展示英文原文，保留“官方仅提供英文说明，以下保留原文。”说明；官方中文说明不挂非官方标注；空说明显示“官方未提供说明”且不渲染折叠区。装备抽屉使用同一套结构。
- 首页搜索快捷键：`/` 或 `Ctrl/Cmd+K` 聚焦并选中搜索框；输入框内 `Esc` 先清空、再按一次移出焦点；分类筛选输入框内 `Esc` 同样先清空再离开。搜索框带 `aria-keyshortcuts` 宣告。
- 筛选与位置恢复：分类/搜索词/排序写进 hash 的 `q`/`sort`，从详情返回或 Browser Back 会恢复筛选；列表滚动位置与“加载更多”后的已加载数量通过 history state + `sessionStorage` 保存并在返回时恢复，刷新页面也能恢复当前会话的列表位置。
- 数据时间与刷新：meta 条显示官方数据版本、构建数据时间（`build.json` 的 `builtAt`）、快照人数与刷新按钮。点击刷新只重新获取 `build.json`、`meta.json`、`index.json`、`local-usage.json` 与当前分类（详情再取当前条目），不整页 reload；保留当前条目、搜索词、排序、筛选、分段状态与滚动位置，刷新后焦点回到刷新按钮。失败在 meta 条就地提示并保留旧数据。
- 主题与语言：沿用站点的简体/繁体与浅色/深色设置，改动不触发数据重新请求。
- 移动端：≤720px 单列布局，无页面级横向溢出；顶栏保留品牌、榜单/图鉴与「更多」（榜单页另含「筛选」）；分类入口 2 列；列表/详情文本与图片不撑破容器；跳转链接、键盘焦点与 `aria-live` 状态与榜单页一致。刷新仍在数据 meta 条。
- 不提供任意玩家资料查询、不写站点数据、不需要登录；本页不调用中继 `/api/inspect`，但“本服玩家正在使用”的玩家名会链到 `index.html?player=...` 的只读抽屉。

## 构建与验收

```powershell
python scripts/build_pages.py --dev
python scripts/qa_site.py --allow-local
python scripts/qa_wiki_browser.py --url http://127.0.0.1:8000
python scripts/qa_browser.py --node <node.exe 路径>
```

- `scripts/qa_site.py` 校验 10 类必需文件、分类计数、索引数量、资源路径与引用、`effects`/`tierEffects`/`wtypeName` 数据完整性与查表 schema 3 字段契约、i18n、文档契约与敏感串。
- `scripts/qa_wiki_browser.py` 是专用浏览器验收（当前 265 项），覆盖首页、全部 10 类列表与详情、深链、搜索、键盘 skip link、简繁、深浅色、390×844 移动端、无 404、无 console/page error、无外部请求或中继请求；并覆盖本服聚合、meta 数据时间与刷新、`/`/`Ctrl/Cmd+K`/`Esc`、筛选写 URL 与返回恢复、加载更多后的滚动恢复、刷新只更新当前数据区且保留状态、移动端页头主导航与“更多”主题同步、`<NAVI>` 清洗与英文说明提示；本轮新增：13002 中文译注正文/非官方标注/默认收起的“英文原文（官方）”折叠区/展开后官方原文逐字校验、“原始字段（含非官方译注）”内容含 `desc`/`descZh`/`descZhS`、5022 空说明无折叠区、缺译兜底（“本站暂无中文译注”+英文直显+无折叠区）、官方中文说明不挂非官方标注、中文译注关键词搜索命中、简繁译文切换与移动端译注不溢出。
- 具体数字与日志见 [README.md](../README.md) 的 QA 小节及 `docs/qa/acceptance-2026-12-25-redesign.md`。

## 已知限制

- 数据随官方静态包更新，不是实时抓取；`meta.json` 的 `source.version` 与构建版本用于追溯。数据时间显示的是本次构建时间，不代表官方数据的发布精确时刻。
- 官方静态包未提供中文名称的条目按英文原样显示；官方说明中的 `<NAVI>…<INFO>…</INFO></NAVI>` 导航标记在抽取时清洗为可读的 `Name (map x,y)`。英文说明的中文译注为**非官方**人工意译，源文件与分类字段可审查，界面明确标注，不冒充官方；未来官方新增英文说明若暂无译文，正文显示“本站暂无中文译注”并直接展示官方英文原文，不阻断构建。译文源文件包含 984 条唯一说明；当前数据版本（`7a844635bfdb69b50afa30e5`）的 2,318 条带说明记录中 2,169 条已匹配译文，其余 149 条新装备/道具保留官方英文原文并显示“本站暂无中文译注”。
- 官方静态数据未包含的字段保持缺省，不补造；`local-usage.json` 只代表 31 名公开快照玩家的覆盖情况，不代表全服真实持有率，也不等同于官方资料。
- 图鉴刷新只重新读取同源静态文件；若线上静态文件未更新，刷新后内容不变。`build.json` 或 `local-usage.json` 读取失败时保留已有内存数据并继续展示。
