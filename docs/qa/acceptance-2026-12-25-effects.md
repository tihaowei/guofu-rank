# 验收记录：官方卡片效果 + 装备资料（2026-12-25）

## 任务与决策

用户反馈（对话 m04728）：卡片加成未正确显示、装备资料不足，卡片特殊效果也需要展示。经两轮确认后用户 m04941 回复“全部按推荐”，批准以下方案：

- 以官方 `soul_linker` 内嵌定义补齐装备与卡片的官方效果文本；不自行编写效果。
- 玩家详情装备页按官方实例公式计算基础属性，并展示静态效果、当前阶级 ★ 效果、武器类型、职业限制、官方格式词缀与卡片官方效果。
- `cardSlots` 保留在原始装备 JSON，不在主界面展示，避免与按卡片实例展开的卡片行重复。
- 卡片实例先查原始变体卡号（如 `5004372`），未命中再按 `%10000` 基础卡号（如 `4372`）回落；两者各自保留官方效果。
- 未知条目继续回退 ID / 原文并标注，不补造数据；官方效果逐条用 `textContent` 渲染。

## 数据同步

`scripts/update_wiki.py` 从官方 `main.js` 的 `AH_WT` 解析武器类型（繁体 + 简体），并用 Playwright 在官方页遍历 `m.bT` 卡片与 `m.br`/`m.bs` 装备调用官方 `text(1)` 接口，空值/异常即失败。`scripts/build_gear_lookup.py` 同步升级为 schemaVersion 3，收集原始变体卡号与基础卡号。

同步日志 `docs/qa/wiki-sync-effects.log`（退出码 0）：

- `assets failures=0`
- `gear lookup: equipment=90 cards=258 skills=60 bytes=861678`（落盘 861,679 字节）
- `data/wiki/cards.json`：3,950 条全部有非空 `effects`；简体 `effectsS` 3,345 条，其余回退繁体。
- `data/wiki/equipment.json`：846 条中 58 条静态 `effects`、756 条 12 阶 `tierEffects`、445 条 `wtypeName`。
- `data/wiki/gear-lookup.json`：`equipment` 90 / `cards` 258 / `skills` 60 / `talents` 3,013 / `pets` 56 / `jobs` 40。
- 代表性样本：`#5004372` 强化版白素贞卡片（`+175% 肉类回复量`、`+7 HP/秒`、`最大 HP +21%`、水漫金山）；`#4372` 基础版；`#30004980` 官方效果完整；`#5022` 12 阶 `★ +n STR`；`#13002` 武器类型短劍/短剑、阶级 10 双 ★ 效果、阶级 12 双数值；`#1107` 静态效果 `+8% 伤害`。
- 当前 `data/wiki/` 共 3,420 个文件、28,360,535 字节。

## 前端与构建改动

- `src/i18n.js`：繁简同步新增官方效果、阶级效果、官方说明、武器类型、职业限制、单词缀标签、基础属性说明、词缀官方格式模板、合成部位中文与卡片 ID 标签等键。
- `src/app.js`：`ensureGearLookup` 接受 schemaVersion 3 并保留字段容错；装备详情按官方公式派生基础属性（常量见 `docs/API.md`），展示官方说明、武器类型、职业限制、静态效果、当前阶级 ★ 效果、`+10 STR` / `急速 +10` / `怪物互击 伤害 +17%` 等官方格式词缀、卡片官方效果与原始卡号链接；`cardSlots` 不在主界面展示；全部官方文本使用 `textContent`。
- `src/wiki.js` + `src/wiki.css`：图鉴装备详情展示命名基础属性、官方说明、武器类型、静态效果与 12 阶阶级效果；卡片详情展示官方效果与合成部位中文；移除主界面的 `cardSlots` 主展示，原始 JSON 折叠保留；新增效果多行、阶级表、武器类型字段样式并修正窄屏布局。
- `scripts/build_pages.py` 升级 schemaVersion 3；`scripts/qa_site.py` 校验 3,950 卡全量 `effects`、58 条装备静态效果、756 条 12 阶 `tierEffects`、445 条 `wtypeName`、原始/基础卡号查表与字段契约。
- `scripts/qa_browser.py`、`scripts/qa_wiki_browser.py` 升级 fixture 至 schema 3，新增官方效果、公式、词缀、阶级、卡片变体、简繁/深色/移动端、无溢出与无 pageerror 测试。
- 新增 `scripts/qa_live_effects.py`：线上生产契约 + 桌面/移动端真实浏览器专项验收。

## 验证结果

| 检查 | 结果 | 日志/证据 |
| --- | --- | --- |
| Python 编译、JS 语法 | 全部通过 | `py_compile`、`node --check` |
| 图鉴同步 | 退出 0，assets failures=0 | `docs/qa/wiki-sync-effects.log` |
| 榜单/详情浏览器 QA | 151 项通过，0 失败 | `docs/qa/browser.log` |
| 图鉴浏览器 QA | 234 项通过，0 失败 | `docs/qa/wiki-browser.log` |
| 静态站点 QA（开发/生产） | 各 68 项通过，0 失败 | `docs/qa/site-qa-effects-dev.log`、`docs/qa/site-qa-effects-prod.log` |
| Worker 单测 | 24 通过，0 失败 | `docs/qa/worker-tests-effects.log` |
| 本地中继契约 | 21 项通过，0 失败 | `docs/qa/relay-qa-effects.log` |
| 生产构建 | `version=f6448a518e`，`relayBase=https://guofu-rank-relay.pages.dev` | `docs/qa/prod-build-effects.log` |
| 线上效果专项 | 66 项通过，0 失败，0 pageerror/console error/坏响应/失败请求 | `docs/qa/live-browser-effects.log` |

线上效果专项覆盖：

- 静态契约：线上与本地 `build.json` 版本均为 `f6448a518e`、中继地址正确、lookup 为 schema 3 且六段计数为 90/258/60/3013/56/40；`#5004372` 官方效果、`#5022` 12 阶、`#13002` 武器类型简繁一致。
- 玩家 `0o弑o0`：六页分段导航；#5022 基础属性 `0/0/37.8`、官方说明/静态效果/第 10 阶 `★ +10 STR`、五个官方格式词缀、两张 #5004372 白素贞卡片（实例数据中本就重复两次，非前端重复渲染）、卡片官方效果与 `wiki.html#wiki/cards/5004372` 原始卡号链接、状态与原始装备数据折叠；#13002 基础攻击 `134/0/0`、官方说明、武器类型短剑、可用职业、阶级 10 双 ★ 效果；繁体 + 深色切换正确；抽屉无横向溢出。
- 图鉴：#5022 命名基础属性（物理攻击 0 / 魔法攻击 0 / 物理防御 4）、12 阶表、官方未提供说明提示与公式说明；#13002 官方说明、武器类型、可用职业与 12 阶双效果；#1107 静态效果 `+8% 伤害`；#5004372 关联怪物白素貞、合成部位头饰、4 条官方效果、原始字段保留且主字段无 `bonusList/cardSlots`；繁简/深色正确；无横向溢出。
- 390×844 移动端：玩家装备详情与图鉴装备/卡片详情均无横向溢出，关键效果与 12 阶表可见。
- 截图：`docs/qa/live-effects-board-desktop.png`、`live-effects-board-hant-dark.png`、`live-effects-wiki-equipment-5022.png`、`live-effects-wiki-equipment-13002.png`、`live-effects-wiki-card-5004372.png`、`live-effects-wiki-hant-dark.png`、`live-effects-mobile-board.png`、`live-effects-mobile-equipment.png`、`live-effects-mobile-card.png`。

## 发布记录

- GitHub Pages（`gh-pages`）发布提交：`60a47ee3b4cad2947330d06257c2e8add6ae1c78`，tree `6239384472600774b8274237c608a21deb464baa`，父提交 `95864f2967f5c10118a94e94cdbbe78302abbf11`；全树 3,432 blobs，增量上传 11 个文件、删除 0 个，`build.json` version `f6448a518e`。
- 首次发布尝试 `c4d591dd9c80d652b0d7e02ab392a3ea66cf89a0` 因 tree 不完整已立即回滚且无引用，线上未受影响；随后用完整显式树 + blob 数校验重新发布。
- 线上地址：https://tihaowei.github.io/guofu-rank/ ，实测 `build.json` 与页面版本均为 `f6448a518e`。
- 源码/文档 `main` 提交：`66cfd126bfa6aa0aa99f9bfdfb8a89f7e75dc09a`（tree `01d6c03855d754d16bab8790bb297fa82c8a6697`，父提交 `4ae426c61b682f9651f23cdf5b88952ba748260c`；增量上传 39 个文件、全树 3,575 blobs；验收哈希回填提交见 Git 历史）。

## 保留与注意

- 装备基础属性为官方实例公式展示值，与图鉴静态基础值不同属于预期：例如 #13002 玩家实例（精炼 4、品质传说、星级 10、阶级 10）计算攻击 134，图鉴静态基础攻击 148；#5022 玩家实例物理防御 37.8，图鉴静态基础物理防御 4。
- 上一轮玩家详情抽屉验收记录保留在 `docs/qa/acceptance-2026-12-25-player-drawer.md`，本记录不覆盖历史。
