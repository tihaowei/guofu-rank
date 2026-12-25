# Design

## 设计立场

**克制的实时数据阅读面。** 这是 Operate 模式的工具页：用户来查榜，不在页面里被营销或被装饰打断。视觉世界取自 Apple 官网的信息界面语言——准确、留白充分、层级靠字号/字重/细线而不是堆叠色块。数据表是主角，标题区只提供必要的上下文。

反参考（明确不做）：

- 玻璃拟态、毛玻璃、模糊光斑、渐变文字或大面积渐变底。
- 霓虹电竞紫/绿、赛事直播式描边、金色奖牌、星星、火焰、emoji 图标堆砌。
- 多色 SaaS 卡片墙、夸张投影、重边框、圆角泡泡。
- 过大的海报式 Hero、自动轮播、闪闪发光的排行榜动效。

## 色彩 Token

浅色为基色；暗色在系统偏好为 dark 或 `[data-theme="dark"]` 时启用。唯一强调色是苹果蓝，只用于当前 tab、主操作、焦点环与前三名的小面积提示。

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

## 字体与层级

- 字族：系统 UI 栈（`-apple-system`、`SF Pro`、`PingFang SC/TC`、`Segoe UI`、`system-ui`）。不加载外链字体。
- H1：桌面 56px / 行高 1.04 / 字重 600 / 字距 -0.025em；移动 36px。
- 品牌字：18px / 600 / -0.01em；副标 11px / 500 / 字距 0.02em / `--text-3`。
- 正文：15–16px / 1.6；辅助 12–13px / 1.5。
- 表格数字：`font-variant-numeric: tabular-nums`，主值 15px / 600，附加信息 12px / `--text-2`。
- 标题不渐变、不描边、不用衬线展示字体。

## 间距与版式

- 页面最大宽度 `1120px`，桌面两侧至少 24px；移动 16px。
- 顶栏：高约 64px（移动 56px），底部 1px 细线；实色背景，sticky。
- 标题区：top padding 48–64px，底 32px。Eyebrow、H1、说明、meta bar 自上而下。
- 标题区下方留 32px 进入榜单面板。
- 榜单面板：`--surface` 实底、1px `--line`、`--radius-lg`、无重阴影；内边距桌面 0（表格贴边），移动 0。
- 页脚：上边 1px 细线，上下 32px，12px 次要文字。

## 组件

### 顶栏
- 左：小型 SVG 排名标记（三条递增实心小柱，单色，圆角 1.5px）+ `RO-Guofu` + 副标；其右为「榜单 / 图鉴」两个纯文字导航链接，当前页用 `aria-current="page"` 与浅蓝底胶囊标示（沿用 --accent-soft，不引入第二强调色）。
- 右：语言二段控件（简体/繁體，`aria-pressed` 或 radio 语义）+ 主题原生 `<select>`（浅色/深色/跟随系统）。
- 移动端品牌副标保留，控件不换行溢出；语言按钮窄屏显示“简/繁”。

### 标题区
- Eyebrow：12px 次要文字，前面一个 6px 状态点（加载中蓝、成功绿、过期/失败灰红），文案由 i18n 提供。
- H1 + 一行 lede（最大 62ch）。
- Meta bar：细线分隔的 flex 行，包含数据时间、新鲜度、玩家总数、刷新按钮。时间用等宽数字；刷新按钮为小主按钮（蓝底白字，圆角胶囊或 8px 圆角），带 16px 线性刷新图标。
- 刷新中：按钮文字切换、禁用态降低对比但保持可读；图标旋转（reduced-motion 时静止）。

### 筛选面板
- 分类 tabs：10 个 `button role="tab"`，一行横向排列；当前项文字加粗 + 2px 底部蓝色实线（用 `box-shadow: inset` 或伪元素，不使用渐变）；其他项 `--text-2`；悬停变 `--text`。容器可横向滚动，不撑破页面。左右键盘可移动选中项（roving tabindex）。
- 职业筛选：原生 `<select>`，标签隐藏或用 `aria-label`；右侧显示当前分类的一句短说明（12px，`--text-2`）。
- 面板顶部与 tabs 之间有 1px `--line-soft`。

### 表格
- 列：名次、玩家、职业、数值、附加信息。表头 12px / `--text-3` / 字重 500；行高 56px；行间 1px `--line-soft`，无斑马纹。
- 名次：等宽数字；前三名用 `--accent` 强调，其他 `--text-2`。不用奖牌/图标。
- 玩家：15px / 500，超长截断（`text-overflow: ellipsis`）+ `title`；禁止 HTML 注入。
- 职业：基础职业 +（不同时）`→ 进阶职业` 两行；移动端合并到玩家下方。
- 数值：主值 +（桌面单独列/移动值下）附加信息。
- 行悬停：`--surface-2` 背景过渡 160ms。行本身不绑定点击；玩家名是原生按钮（`.player-open`），悬停/聚焦时文字变 `--accent` 并出现下划线提示，键盘可按 Tab 到达、Enter/Space 打开详情抽屉。
- 移动端 ≤720px：隐藏职业列与附加信息列，职业进入玩家第二行、附加信息进入数值第二行；表格仍为语义 table。

### 状态
- 首次加载：保留表头，显示 8 行骨架（灰条脉冲，reduced-motion 时静态）。
- 空：面板居中或表格下方显示 `state.empty`，保留筛选与刷新。
- 首次错误：错误说明 + 次按钮“重试”；不显示原始异常/堆栈。
- 刷新失败（已有数据）：保留旧行，上方 notice 显示 `state.refreshFailed` + 重试；数据时间不变，不显示“刚刚更新”。
- 429：显示 `state.rateLimited`（含 Retry-After 秒数时）和重试。
- Notice：实底 `--surface-2` 或 `--accent-soft`，1px 细线，12px 圆角，无左侧色条。

### 玩家详情抽屉
- 触发：只从当前榜单的玩家名按钮打开；不提供任意名字搜索或批量预取。打开时 URL 写入 `?player=名字` 并保留 `cat` / `job` 深链，便于刷新/分享后恢复。
- 层级与尺寸：`z-index: 60` 固定层，背景遮罩 `rgba(0,0,0,.34)`（暗色 `.6`）；桌面右侧抽屉 `min(560px, calc(100vw - 48px))`、`100dvh`、左侧 1px `--line`，不用玻璃模糊、渐变或重阴影；≤720px 全宽全屏，去掉左边框。遮罩与抽屉均为实底/半透明纯色。
- 结构：顶部标题区（玩家名首字 monogram 圆、24px/600 玩家名、副标、40px 圆形关闭按钮；更新时间与刷新按钮降为同一头部下方的一行 12px meta，不再占独立灰条工具条）→ 吸顶分段导航（总览 / 装备 / 素质 / 天赋与技能 / 宠物与战绩 / 外观；一次只显示一页，切换不重载并保留该页滚动位置，移动端一次展示全部 6 项、横向可滚动）→ 可滚动正文（`overscroll-behavior: contain`）→ 每页可展开的原始响应 `<details>`。
- 正文分组：沿用官方字段顺序与含义，但在分段页内渐进披露。总览以等级/职业等级/Gearscore 三格关键数据与职业、进阶职业开头；其余有值字段用 `.kv-row` 两列网格（标签 12px `--text-2`，值 13px `--text`，数字 `tabular-nums`，`overflow-wrap: anywhere`）；未返回字段不混入主视图，统一折叠为“官方未返回 N 项”，展开后逐项显示，“官方原始数据”始终可展开。装备页为 10 槽两列紧凑网格（图标 + 名称 + 精炼/品质，卡片实底、选中 `--accent-soft` 与蓝边、空槽虚线）加选中装备详情卡：图标、中文名、英文名/编号、精炼/品质/星级/物品等级/阶级、三列基础属性、两列词缀清单（百分比格式化）、带缩略图/中文名/#ID/图鉴链接的卡片行、状态与图鉴链接，原始装备数据折叠。天赋页按官方天赋图鉴的职业与分支动态分组折叠（默认展开第一组，每条显示官方中文名与当前等级，原始 ID 收入原始数据）。素质为 3 列数字格；宠物为官方名称/英文名/图标卡与 6 条战绩；外观只显示有值的外观字段与缺失折叠。其余数组用换行 pill 列表。
- 缺失与兜底：已知但未返回的字段显示 `--text-3` 的“官方未返回”；空数组显示“暂无数据”；未知字段收进组内 `<details>` 只读列表，键和值都原样文本渲染（对象逐层展开为 `<ul>` / `<dl>`），禁止 `innerHTML`。官方只返回 `{ok:true}` 时显示独立空态与原始响应，不补造资料。
- 状态：加载中显示骨架/“正在读取…”；首次错误显示说明 + 重试按钮；429 附等待秒数；404/502/超时/非法响应/网络失败各有 i18n 文案；刷新失败保留旧内容并在正文顶部显示 notice（含重试），数据时间不变。快照资料刷新失败时继续保留快照内容，notice 固定显示“刷新失败，仍显示已缓存/已发布的资料”。所有状态经抽屉内 `role="status"` / `aria-live="polite"` 宣布。
- 来源与时间：命中公开快照时，副标题保持“只读 · 来自 GUOFU 官方详情接口”（繁體“唯讀 · 來自 GUOFU 官方詳情介面”）不变、不增加额外来源说明行；“更新于 …”时间行显示该玩家快照的 `capturedAt`。刷新按钮对快照玩家附 `title`/`aria-label` 提示“重新读取已发布快照，不触发服务器抓取”，未命中快照回退官方中继时仍显示读取时间。时间统一用现有等宽数字格式。
- 焦点与键盘：打开时焦点进入抽屉（正文或标题），Tab 在抽屉内可聚焦元素间循环；Esc 关闭；关闭后焦点恢复到触发行按钮。背景设置 `inert`，`html.drawer-open` 阻止页面滚动；焦点环沿用 2px `--accent`。移动端关闭按钮 44px。
- 动效：仅遮罩淡入与面板短位移/透明度过渡（160–200ms），`prefers-reduced-motion: reduce` 时移除；刷新图标旋转同样受 reduced-motion 控制。

### 官方资料图鉴（wiki）

- 定位：与榜单同一信息型工具语言，把「榜单 / 图鉴」做成两个对等入口，不另起一套视觉世界；`wiki.html` 复用顶栏、页脚、语言/主题切换与 tokens。
- 首页：eyebrow + H1「官方资料图鉴」（`clamp(32px, 4vw, 44px)` / 700 / -0.03em）+ 说明（最大 720px）；一条搜索输入与主按钮（移动端按钮占整行）；下方 10 个分类卡片，桌面 `auto-fill minmax(184px, 1fr)`，移动 2 列；卡片显示图标、分类名、条数、蓝色进入箭头。其后「榜单在用」展示公开 Top30 快照中实际持有的条目。
- 列表：分类标题 + 条数 + 排序/筛选控件；结果卡片统一 `--surface` 实底、细线、`--radius-md`，图标 44px；卡片/地图使用完整卡面或 16:10 缩略图；长名称 2 行截断，英文副名单行省略，ID 用等宽小字，不用 innerHTML。
- 详情：面包屑返回分类；主卡左侧大图（职业/条目）与右侧名称、英文名、ID、描述；下方「官方字段」为两列键值表，关联条目与持有玩家使用可换行 pill/chip；原始官方数据收入可展开 `<details>`。缺失值显示明确空态，不补造。
- 状态：加载使用静态骨架（reduced-motion 时静止）；无结果、非法分类、不存在的条目分别显示标题、说明与返回操作；图片失败显示文字占位，不阻塞详情。
- 响应式与可访问性：≤720px 单列，分类 2 列，卡片/地图列表自适应；页面级无横向溢出；分类、卡片、关联 chip、玩家名均为可聚焦原生链接/按钮，焦点环沿用 2px --accent；搜索结果与详情切换用 `aria-live` 宣布；跳到正文链接可聚焦 `#wikiMain`。
- 动效与密度：沿用 160ms 细线/轻位移 hover 与卡片过渡，不使用渐变、发光、深重投影；卡面与地图例外使用图片本身的视觉重量。

### 页脚
- 一行数据来源声明（i18n）+ 可选构建版本。不使用外链、不放假的入口。

## 响应式

- 断点：1440 / 1024 / 768 / 720 / 520 / 390 / 320。
- ≤720px：隐藏 `.c-job` 与 `.c-extra`，显示 `.player-job-mobile` 与 `.val-sub-mobile`；标题区 padding 收紧；meta bar 换行，刷新按钮保持 44px 高。
- ≤520px：H1 36px；顶栏 padding 16px；语言按钮显示短字；主题 `<select>` 压缩宽度；表格单元格 padding 12px。
- 320px：无页面横向滚动；分类 tabs 自己横向滚动；玩家名可截断。
- 抽屉：≥721px 右侧 560px 面板；≤720px 全屏（`width: 100%`，无左边框），标题 22px，正文 padding 16px；分段导航的 6 项在 390px 宽度内完整可见（不出现页面横向滚动），长名字与长装备名用 `overflow-wrap: anywhere` 换行；装备详情保持两列词缀网格，卡片行图标与名称不被挤压；≤380px 进一步收紧头部与详情内边距。
- 触达区域：移动端按钮/选择控件最小高度 44px。

## 交互与动效

- 加载/切换：分类切换时清空旧数据并显示骨架；手动刷新时保留旧行并显示“刷新中…”。
- 刷新：点击后按钮禁用，成功后短暂显示蓝色对勾/或文字回原；无自动轮询、无 setTimeout 再请求。
- Tab 下划线过渡 160ms；骨架只做缓慢透明度变化；`prefers-reduced-motion: reduce` 时全部关闭。
- 焦点环：`outline: 2px solid var(--accent); outline-offset: 2px`；深色自动用亮蓝。
- 语言/主题切换：不重新请求；文案与 CSS 变量即时更新；`document.documentElement.lang` 同步。
- 详情抽屉：只在点击当前榜单玩家时打开并读取；先读站点公开快照 `data/profiles.json`，未命中再请求只读中继；同一玩家 15 秒内复用客户端缓存；手动刷新对快照玩家重新读取线上最新快照（缓存破坏）并请求中继，且不触发服务器抓取；不做自动轮询、不做列表预取。

## 简繁与文案

- 所有 UI 字典在 `src/i18n.js`，键集合两种语言一致；玩家名保持原文。
- 品牌主标题 `RO-Guofu` 不翻译；副标 `RO幸存者 · 实时榜单` / `RO倖存者 · 即時榜單`。
- 分类、职业、状态、错误、页脚全部有 `zh-Hans` 与 `zh-Hant`。
- 未知职业键原样显示；`bard` 在女性时显示“舞娘/舞孃”。

## 可访问性

- 语义结构：`header / main / section / table / footer`；表头 `<th scope="col">`。
- `role="tablist"` + `role="tab"` + `aria-selected`；键盘左右/Home/End 切换 tab；`aria-live="polite"` 状态区。
- 刷新按钮、重试按钮为原生 `<button>`；下拉为原生 `<select>`；焦点可见。
- 详情抽屉：`role="dialog"`、`aria-modal="true"`、`aria-labelledby` 指向标题；背景 `inert`；打开时焦点移入，Tab 循环，Esc 关闭并把焦点恢复到触发按钮；`role="status"` / `aria-live="polite"` 宣布加载、空、错与刷新失败。
- 颜色对比：正文/次文本满足 4.5:1；UI 控件边界/焦点满足 3:1。
- 长玩家名、长装备名、空数据、429、502、慢网/错误状态全部验收。

## Direction contract

- **THESIS:** 把实时榜单做成一张克制、清晰的编辑型数据表；拒绝电竞仪表盘与营销卡片墙。
- **OWN-WORLD:** 浅灰底 + 白色榜单面板 + 黑白灰字 + 单一苹果蓝；系统无衬线大字标题、细线分隔、胶囊主按钮、简洁列表；去掉文案后仍能通过“标题—状态行—排版精确的表格”识别。
- **STORY:** 玩家打开页面，先看见“RO-Guofu / 实时榜单”与当前数据时间，再切分类/职业、扫读前 30 名；点一个玩家名，右侧（移动全屏）抽屉按官方字段展示资料或诚实的空/错状态；数据旧了或有错时能一眼看到并重试。
- **FIRST VIEWPORT:** 顶栏之下，左上是大号“实时榜单”与一句说明，下方是带状态点的时间/总数/刷新 meta bar；再往下是带 10 个 tab 和职业下拉的白色榜单面板，首屏能看到表头与多行真实数据。
- **FORM:** 代码驱动的 Operate 页面，无指定 seed（brief 已以 Apple 官网式信息界面与 token 锁定）；采用标题区 + 单面板筛选/表格的纵向结构。
- **FINISH:** unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.

## 实现提醒

- 颜色/尺寸以本文件 token 为准；不要添加第二个强调色。
- 页面仅使用本地 SVG 图标（无 emoji、无外链 icon font）。
- 任何新的 UI 文案都要同步加入 `zh-Hans` 与 `zh-Hant` 字典。
- 构建版本由脚本注入；本文件不随构建发布。
