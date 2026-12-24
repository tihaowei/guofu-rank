# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Delegated: 纯静态 HTML / CSS / ES modules，无框架、无外链运行时；Python 标准库构建与 QA；Cloudflare Worker 作为只读中转，Python 本地代理用于开发验收。

## Users

GUOFU（同源 RO 幸存者私服）的玩家，在游戏外快速查看当前榜单：谁在战力、等级、关卡、在线时长等维度领先。多数是桌面浏览，也会在手机上看一眼；中文用户，简繁习惯都有。

## Product Purpose

提供一个单页、只读、可快速扫读的实时榜单：10 个分类 × 全部/10 个职业筛选 × 上游返回的前 30 名。成功标准是打开即看懂当前榜单、能在一两步内切换分类或职业、清楚看到数据时间和总人数，并在加载、空、错误、限流、刷新失败时都有可恢复的反馈。

## Positioning

直接读取 GUOFU 公共榜单接口（经独立只读中转补齐 CORS 与缓存），只展示上游当前真实返回的数据；不做历史库、玩家详情、搜索或图鉴，把“查一眼现时榜单”做到轻、准、清楚。

## Operating Context

玩家通常在浏览器中打开站点，查看默认战力榜，再切换分类或职业；会手动刷新，但不需要后台自动轮询。站点是独立 GitHub Pages 静态站，API 由独立 Worker 中转。首版不登录、不写任何数据到上游。

## Capabilities and Constraints

- 分类：`power`、`kafra`、`level`、`job`、`stage`、`kills`、`tower`、`onlineD`、`onlineW`、`online`。
- 职业筛选：`all` + 10 个基础职业（`swordsman`、`archer`、`thief`、`mage`、`acolyte`、`ninja`、`gunslinger`、`taekwon`、`merchant`、`super_novice`）。
- 上游只返回 30 行且不支持分页；显示实际 `total` 与“仅返回前 30 名”提示，不写死人数或关卡数。
- 页面加载、切分类、切职业、手动刷新时请求；不写 `setInterval` 自动轮询。
- 静态页只通过 `${relayBase}/api/rank?cat=...&job=...&limit=100` 请求只读中转，不直连上游。
- 简体默认，可切繁體；默认 `auto` 主题（跟随系统，浅色环境为浅色），可手动浅色/深色；偏好只存 `localStorage` 的 `roguofu.lang`、`roguofu.theme`。
- 玩家名等上游字符串必须用文本节点渲染，禁止 `innerHTML` 拼接。
- 不做玩家详情、搜索、历史榜单、图鉴、计算器、账号、登录、自动抓取、数据库；历史模型只写文档和接口占位，配置 `features.history = false`。
- 首版不使用 Service Worker。

## Brand Commitments

- 展示主标题固定为 `RO-Guofu`，两种语言都不翻译、不变形。
- 保留 `RO幸存者` / `RO倖存者` 品牌副标；中文副标带 `实时榜单` / `即時榜單`。
- `RO国服` / `RO國服` 作为描述词保留，不替代主标题。
- 视觉方向已由用户冻结为 Apple 官网式信息界面：白/浅灰、系统无衬线、黑白灰加单一苹果蓝、细线、轻圆角、大留白、无玻璃拟态/渐变/重阴影。

## Evidence on Hand

- 需求与契约来源：`docs/HANDOFF.md`（完整交接文档）。
- 实测上游接口、字段、职业字典、Q1–Q15 决策均在 `docs/HANDOFF.md` §2–§4。
- 上游仅为运行时数据源，不在仓库中保存榜单快照；浏览器验收使用本地 mock 注入。

## Product Principles

1. 数据与排版是主视觉；装饰让位于扫读速度。
2. 不清楚的状态不可上线：加载、空、错误、限流、刷新失败都要有可见恢复路径。
3. 只读边界清晰：静态页不直连上游，中转不提供写方法，不在浏览器保存凭据。
4. 简繁与深浅只是呈现层切换，不触发重新请求，不改变数据口径。

## Accessibility & Inclusion

- 语义化标题、表格、tablist/tab、表单控件。
- 键盘可达：语言/主题/刷新/分类/职业全部可操作，焦点环清晰可见。
- `aria-live="polite"` 宣布更新与失败；尊重 `prefers-reduced-motion`。
- 正文与次要文字对比度至少 4.5:1，大号文字至少 3:1。
- 320、390、768、1024、1440px 宽度下无页面级横向溢出。
