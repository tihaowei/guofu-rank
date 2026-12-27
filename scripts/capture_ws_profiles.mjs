#!/usr/bin/env node
/**
 * 采集 GUOFU 主城大厅 WebSocket 广播中的玩家完整资料。
 *
 * 背景（2026-12-24 实测）：
 * - GUOFU HTTP 服务器没有 /api/inspect 路由（未注册 /api/* 一律返回 {"ok":true}），
 *   官方排行榜页主包的详情请求因此拿不到 {name, look, p}。
 * - 官方客户端在主城使用 WS：玩家进主城/资料更新时，服务端向同大厅广播
 *   {"t":"profile","id":..,"name":..,"look":{..},"p":{..}}；其中 p 即完整资料。
 * - 客户端菜单的「查看」会发 {"t":"inspect","id":..}，但实测服务端只对聊天/队友等
 *   场景返回资料（官方管理员口径），普通玩家之间的 inspect 请求不会收到回包。
 *   因此本脚本只做被动监听广播，不发送 inspect，也不做邀请/私聊/加好友/交易/组队。
 *
 * 用法（PowerShell）：
 *   $env:RO_NAME='account'; $env:RO_PASS='password'
 *   node scripts/capture_ws_profiles.mjs [outDir]
 *
 * 可选环境变量：
 *   RO_HTTP_BASE       默认 http://45.207.215.237:3002
 *   RO_LOBBY           默认 1
 *   RO_CHAR_NAME       默认 tihao11（必须为账号下存在的角色名）
 *   RO_CHAR_LOOK       JSON，默认战士外观（见 DEFAULT_LOOK）
 *   RO_CAPTURE_SECONDS 最长监听秒数，默认 900
 *   RO_STOP_WHEN_COMPLETE 默认 1：抓满当前 Top30 即提前退出
 *   RO_PROGRESS_MS     进度输出间隔，默认 30000
 *
 * 输出：outDir/capture.json（默认 docs/samples/ws-capture-<ISO时间>/），包含榜单快照、
 * 覆盖统计、缺失名单与每个玩家最新的完整 profile 帧。不要把真实玩家原始抓取提交到仓库。
 * 登录 token 与密码只保存在内存中，不写盘。
 */
import { mkdir, writeFile } from 'node:fs/promises';
import path from 'node:path';
import process from 'node:process';

const HTTP_BASE = (process.env.RO_HTTP_BASE || 'http://45.207.215.237:3002').replace(/\/?$/, '/');
const LOBBY = String(process.env.RO_LOBBY || '1');
const NAME = process.env.RO_NAME || '';
const PASS = process.env.RO_PASS || '';
const CHAR_NAME = process.env.RO_CHAR_NAME || 'tihao11';
const DEFAULT_LOOK = {
  job: 'swordsman', gender: 'm', hair: 1, hairColor: 0, cloth: 0,
  equip: { weapon: 1101, shield: 2101 },
};
let CHAR_LOOK = DEFAULT_LOOK;
try {
  if (process.env.RO_CHAR_LOOK) CHAR_LOOK = JSON.parse(process.env.RO_CHAR_LOOK);
} catch {
  console.error('RO_CHAR_LOOK 不是合法 JSON');
  process.exit(2);
}
const SECONDS = Math.max(10, Number(process.env.RO_CAPTURE_SECONDS || 900));
const STOP_WHEN_COMPLETE = process.env.RO_STOP_WHEN_COMPLETE !== '0';
const PROGRESS_MS = Math.max(5000, Number(process.env.RO_PROGRESS_MS || 30000));
const stamp = new Date().toISOString().replace(/[:.]/g, '-').slice(0, 19);
const OUT_DIR = path.resolve(process.argv[2] || process.env.RO_OUT || `docs/samples/ws-capture-${stamp}`);
const OUT_FILE = path.join(OUT_DIR, 'capture.json');

if (!NAME || !PASS) {
  console.error('请设置环境变量 RO_NAME 与 RO_PASS 后运行：node scripts/capture_ws_profiles.mjs [outDir]');
  process.exit(2);
}

const base = new URL(HTTP_BASE);
const sleep = ms => new Promise(resolve => setTimeout(resolve, ms));
const randomId = (len) => {
  const chars = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
  let out = '';
  for (let i = 0; i < len; i++) out += chars[Math.floor(Math.random() * chars.length)];
  return out;
};

async function requestJson(rel, { method = 'GET', token, body } = {}) {
  const headers = { 'user-agent': 'guofu-rank-ws-profile-capture/1.0' };
  if (body !== undefined) headers['content-type'] = 'application/json';
  if (token) headers['x-session'] = token;
  const res = await fetch(new URL(rel, base), {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  let data = null;
  try { data = await res.json(); } catch {}
  if (!res.ok) throw new Error(`${method} ${rel} -> HTTP ${res.status}`);
  return data;
}

const login = await requestJson('api/login', { method: 'POST', body: { name: NAME, password: PASS } });
if (!login || login.ok !== true || typeof login.token !== 'string') {
  console.error('登录失败：未取得 token');
  process.exit(1);
}
const token = login.token;
let loggedOut = false;
async function logout() {
  if (loggedOut) return;
  loggedOut = true;
  try { await requestJson('api/logout', { method: 'POST', token, body: {} }); } catch {}
}

let rank = null;
for (let attempt = 0; attempt < 3; attempt++) {
  try {
    rank = await requestJson('api/rank?cat=power&job=all&limit=100');
    if (Array.isArray(rank?.rows) && rank.rows.length) break;
  } catch (err) {
    console.error(`榜单请求失败（第 ${attempt + 1} 次）：${String(err?.message || err)}`);
  }
  await sleep(2000);
}
if (!rank || !Array.isArray(rank.rows)) {
  console.error('无法获取 /api/rank 快照');
  await logout();
  process.exit(1);
}
const topRows = rank.rows.filter(row => row && row.rank <= 30);
if (!topRows.length) {
  console.error('榜单响应里没有前 30 名');
  await logout();
  process.exit(1);
}
const topByName = new Map(topRows.map(row => [row.name, row]));
const wsUrl = new URL('ws', base);
wsUrl.protocol = base.protocol === 'https:' ? 'wss:' : 'ws:';
wsUrl.searchParams.set('l', LOBBY);

const captures = new Map(); // name -> { capturedAt, id, name, rankRow, profile }
const rankSnapshot = { cat: rank.cat ?? null, job: rank.job ?? null, at: rank.at ?? null, total: rank.total ?? null };

function missingRows() {
  return topRows.filter(row => !captures.has(row.name)).map(row => ({ rank: row.rank, name: row.name }));
}

async function writeSnapshot() {
  const now = new Date().toISOString();
  const payload = {
    capturedAt: now,
    source: {
      httpBase: base.href,
      ws: `${wsUrl.protocol}//${wsUrl.host}${wsUrl.pathname}?l=${LOBBY}`,
      lobby: LOBBY,
      method: 'passive lobby broadcast: {"t":"profile","id","name","look","p"}',
      note: 'token/password are never written to disk; no inspect/social packets are sent',
    },
    rankSnapshot,
    top30Count: topRows.length,
    capturedCount: captures.size,
    missing: missingRows(),
    captures: [...captures.values()].sort((a, b) => a.rankRow.rank - b.rankRow.rank),  };
  await mkdir(OUT_DIR, { recursive: true });
  await writeFile(OUT_FILE, `${JSON.stringify(payload, null, 2)}\n`, 'utf8');
}

function onMessage(msg) {
  if (!msg || typeof msg !== 'object') return;
  if (msg.t === 'welcome') {
    const players = Array.isArray(msg.players) ? msg.players : [];
    const onlineTop = players.filter(p => p && topByName.has(p.name));
    console.log(`已进入大厅 lobby=${LOBBY}，在线 ${players.length} 人，其中当前 Top30 ${onlineTop.length} 人`);
    return;
  }
  if (msg.t !== 'profile' || !msg.p || typeof msg.p !== 'object' || !msg.name) return;
  const rankRow = topByName.get(msg.name);
  if (!rankRow) return;
  const prev = captures.get(msg.name);
  const changed = !prev || JSON.stringify(prev.profile) !== JSON.stringify(msg);
  captures.set(msg.name, {
    capturedAt: changed ? new Date().toISOString() : prev.capturedAt,
    id: msg.id,
    name: msg.name,
    rankRow,
    profile: msg,
  });
  if (changed) {
    const p = msg.p;
    console.log(`捕获 #${rankRow.rank} ${msg.name}  level=${p.level ?? '?'} jobLevel=${p.jobLevel ?? '?'} gs=${p.gs ?? '?'} gear=${Array.isArray(p.gear) ? p.gear.length : '?'}  (${captures.size}/${topRows.length})`);
  }
}

let ws = null;
let stopping = false;
function connect() {
  return new Promise((resolve, reject) => {
    ws = new WebSocket(wsUrl);
    let welcomed = false;
    ws.addEventListener('open', () => {
      ws.send(JSON.stringify({
        t: 'hello',
        page: Date.now().toString(36) + randomId(8),
        v: 15,
        name: CHAR_NAME,
        look: CHAR_LOOK,
        x: 2048,
        y: 2378,
        f: 192,
        cn: false,
        tf: true,
        q: true,
        lb: true,
        c6: 1,
        mob: 0,
        sr: 1,
        lang: 'zh-CN',
        key: randomId(18),
        token,
      }));
    });
    ws.addEventListener('message', event => {
      let msg;
      try { msg = JSON.parse(String(event.data)); } catch { return; }
      if (!welcomed && msg && msg.t === 'welcome') {
        welcomed = true;
        resolve();
      }
      onMessage(msg);
    });
    ws.addEventListener('error', () => { if (!welcomed) reject(new Error('WebSocket 连接错误')); });
    ws.addEventListener('close', event => {
      if (!welcomed) { reject(new Error(`WebSocket 在 welcome 前关闭（code ${event.code}${event.reason ? ` reason=${event.reason}` : ''}）`)); return; }
      if (stopping) return;
      console.log(`WebSocket 断开（code ${event.code}），2 秒后重连`);
      setTimeout(() => { connect().catch(err => console.error(`重连失败：${String(err?.message || err)}`)); }, 2000);
    });
  });
}

const startedAt = Date.now();
let timer = null;
let progressTimer = null;
let resolveFinish = null;
const finished = new Promise(resolve => { resolveFinish = resolve; });
function finish() {
  if (stopping) return;
  stopping = true;
  resolveFinish('done');
}

try {
  await connect();
  await writeSnapshot();
  timer = setTimeout(finish, SECONDS * 1000);
  progressTimer = setInterval(async () => {
    await writeSnapshot().catch(() => {});
    const missing = missingRows();
    console.log(`进度 ${Math.round((Date.now() - startedAt) / 1000)}s：已捕获 ${captures.size}/${topRows.length}；缺失 ${missing.map(m => `#${m.rank} ${m.name}`).join('、') || '无'}`);
    if (STOP_WHEN_COMPLETE && captures.size >= topRows.length) finish();
  }, PROGRESS_MS);
  if (STOP_WHEN_COMPLETE && captures.size >= topRows.length) finish();
  await finished;
} catch (err) {
  console.error(`采集失败：${String(err?.message || err)}`);
  stopping = true;
} finally {
  clearTimeout(timer);
  clearInterval(progressTimer);
  await writeSnapshot().catch(() => {});
  try { ws?.close(); } catch {}
  await logout();
}

console.log(`完成：Top30 捕获 ${captures.size}/${topRows.length}，结果写入 ${OUT_FILE}`);
process.exit(captures.size > 0 ? 0 : 1);
