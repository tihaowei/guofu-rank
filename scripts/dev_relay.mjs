#!/usr/bin/env node
// Local read-only development relay for RO-Guofu.
// Production uses the Cloudflare Worker in ../worker/src/index.js.

import http from 'node:http';

const PORT = Number(process.env.PORT || 8787);
const HOST = '127.0.0.1';
const UPSTREAM_BASE = process.env.UPSTREAM_BASE || 'http://45.207.215.237:3002';
const ALLOWED_ORIGINS = String(
  process.env.ALLOWED_ORIGINS || 'http://localhost:8000,http://127.0.0.1:8000',
).split(',').map((item) => item.trim()).filter(Boolean);
const CACHE_TTL = Math.min(15, Math.max(10, Number(process.env.CACHE_TTL) || 15));
const FETCH_TIMEOUT_MS = Math.min(10000, Math.max(1000, Number(process.env.FETCH_TIMEOUT_MS) || 5000));
const RATE_LIMIT_MAX = Math.min(600, Math.max(1, Number(process.env.RATE_LIMIT_MAX) || 60));
const WINDOW_MS = 60000;

const CATS = new Set([
  'power', 'kafra', 'level', 'job', 'stage',
  'kills', 'tower', 'onlineD', 'onlineW', 'online',
]);
const JOBS = new Set([
  'all', 'swordsman', 'archer', 'thief', 'mage', 'acolyte',
  'ninja', 'gunslinger', 'taekwon', 'merchant', 'super_novice',
]);
const cache = new Map();
const buckets = new Map();

function corsFor(request) {
  const origin = request.headers.origin || '';
  const allowAll = ALLOWED_ORIGINS.includes('*');
  const ok = !origin || allowAll || ALLOWED_ORIGINS.includes(origin);
  return { ok, header: !ok ? '' : (allowAll ? '*' : origin) };
}

function baseHeaders(contentType, corsOrigin, extra = {}) {
  const headers = {
    'Content-Type': contentType,
    'Cache-Control': 'no-store',
    'Vary': 'Origin',
    'Access-Control-Expose-Headers': 'Retry-After, X-Relay-Cache, X-Relay-Fetched-At',
    'X-Content-Type-Options': 'nosniff',
    ...extra,
  };
  if (corsOrigin) headers['Access-Control-Allow-Origin'] = corsOrigin;
  return headers;
}

function sendJson(response, status, payload, corsOrigin, extra = {}) {
  const body = Buffer.from(JSON.stringify(payload), 'utf8');
  response.writeHead(status, baseHeaders('application/json; charset=utf-8', corsOrigin, {
    'Content-Length': body.length,
    ...extra,
  }));
  response.end(body);
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

async function fetchUpstream(url, timeoutMs) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const upstream = await fetch(url, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        'User-Agent': 'RO-Guofu-DevRelay/1.0',
      },
      signal: controller.signal,
    });
    const text = await upstream.text();
    return {
      status: upstream.status,
      ok: upstream.ok,
      text,
      retryAfter: upstream.headers.get('retry-after') || '',
    };
  } finally {
    clearTimeout(timer);
  }
}

async function fetchValidUpstream(url, timeoutMs) {
  let result = null;
  let networkFailure = false;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      result = await fetchUpstream(url, timeoutMs);
      networkFailure = false;
      if (result.ok || result.status < 500) break;
    } catch (_) {
      result = null;
      networkFailure = true;
    }
    if (attempt === 0) await sleep(250);
  }
  if (!result) return { error: 'upstream_unreachable', networkFailure };
  if (!result.ok) {
    return {
      error: 'upstream_error',
      upstreamStatus: result.status,
      networkFailure: false,
    };
  }
  let payload;
  try {
    payload = JSON.parse(result.text);
  } catch (_) {
    return { error: 'upstream_invalid_json', networkFailure: false };
  }
  if (!payload || !Array.isArray(payload.rows) || !Array.isArray(payload.jobs)) {
    return { error: 'upstream_invalid_shape', networkFailure: false };
  }
  return { text: result.text, networkFailure: false };
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function isValidPlayerName(name) {
  if (typeof name !== 'string') return false;
  if (name.length === 0 || name.length > 128) return false;
  if (name.trim() === '') return false;
  return !/[\u0000-\u001f\u007f]/.test(name);
}

function isValidInspectPayload(payload) {
  if (!isPlainObject(payload)) return false;
  if (
    typeof payload.name === 'string'
    && payload.name !== ''
    && isPlainObject(payload.look)
    && isPlainObject(payload.p)
  ) {
    return true;
  }
  const hasDetailKeys = Object.prototype.hasOwnProperty.call(payload, 'name')
    || Object.prototype.hasOwnProperty.call(payload, 'look')
    || Object.prototype.hasOwnProperty.call(payload, 'p');
  return payload.ok === true && !hasDetailKeys;
}

function upstreamRetryAfter(value) {
  const raw = String(value || '').trim();
  if (/^\d+$/.test(raw)) {
    const n = Number.parseInt(raw, 10);
    if (n > 0) return Math.min(n, 60);
  }
  return 5;
}

async function fetchInspectUpstream(url, timeoutMs) {
  let result = null;
  let networkFailure = false;
  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      result = await fetchUpstream(url, timeoutMs);
      networkFailure = false;
      if (result.ok || result.status < 500) break;
    } catch (_) {
      result = null;
      networkFailure = true;
    }
    if (attempt === 0) await sleep(250);
  }
  if (!result) return { error: 'upstream_unreachable', networkFailure };
  if (result.status === 404) {
    return { error: 'upstream_not_found', upstreamStatus: result.status };
  }
  if (result.status === 429) {
    return { error: 'upstream_rate_limited', upstreamStatus: result.status, retryAfter: result.retryAfter };
  }
  if (!result.ok) {
    return { error: 'upstream_error', upstreamStatus: result.status };
  }
  let payload;
  try {
    payload = JSON.parse(result.text);
  } catch (_) {
    return { error: 'upstream_invalid_json', networkFailure: false };
  }
  if (!isValidInspectPayload(payload)) {
    return { error: 'upstream_invalid_shape', networkFailure: false };
  }
  return { text: result.text, networkFailure: false };
}

function clientIp(request) {
  const forwarded = request.headers['x-forwarded-for'];
  if (typeof forwarded === 'string' && forwarded.trim()) return forwarded.split(',')[0].trim();
  return request.socket.remoteAddress || 'unknown';
}

async function handle(request, response) {
  let url;
  try {
    url = new URL(request.url || '/', `http://${HOST}:${PORT}`);
  } catch (_) {
    sendJson(response, 400, { error: 'bad_request' }, '');
    return;
  }
  const cors = corsFor(request);
  if (!cors.ok) {
    sendJson(response, 403, { error: 'origin_not_allowed' }, '');
    return;
  }
  if (request.method === 'OPTIONS') {
    const headers = {
      'Cache-Control': 'no-store',
      'Vary': 'Origin',
      'Access-Control-Allow-Methods': 'GET, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, Accept',
      'Access-Control-Max-Age': '600',
    };
    if (cors.header) headers['Access-Control-Allow-Origin'] = cors.header;
    response.writeHead(204, headers);
    response.end();
    return;
  }
  if (request.method !== 'GET') {
    sendJson(response, 405, { error: 'method_not_allowed' }, cors.header, {
      Allow: 'GET, OPTIONS',
    });
    return;
  }
  if (url.pathname === '/api/inspect') {
    await handleInspect(request, response, url, cors.header);
    return;
  }
  if (url.pathname !== '/api/rank') {
    sendJson(response, 404, { error: 'not_found' }, cors.header);
    return;
  }
  const cat = url.searchParams.get('cat') || '';
  const job = url.searchParams.get('job') || 'all';
  if (!CATS.has(cat) || !JOBS.has(job)) {
    sendJson(response, 400, { error: 'invalid_category_or_job' }, cors.header);
    return;
  }

  const ip = clientIp(request);
  const now = Date.now();
  const bucket = buckets.get(ip);
  if (!bucket || now - bucket.start >= WINDOW_MS) {
    buckets.set(ip, { start: now, count: 1 });
  } else {
    bucket.count += 1;
    if (bucket.count > RATE_LIMIT_MAX) {
      const retryAfter = Math.max(1, Math.ceil((WINDOW_MS - (now - bucket.start)) / 1000));
      sendJson(response, 429, { error: 'rate_limited' }, cors.header, {
        'Retry-After': String(retryAfter),
      });
      return;
    }
  }
  if (buckets.size > 5000) {
    for (const [key, value] of buckets) {
      if (now - value.start >= WINDOW_MS) buckets.delete(key);
    }
    if (buckets.size > 5000) buckets.delete(buckets.keys().next().value);
  }

  const key = `${cat}|${job}`;
  const hit = cache.get(key);
  if (hit && hit.expiresAt > now) {
    response.writeHead(200, baseHeaders('application/json; charset=utf-8', cors.header, {
      'Content-Length': Buffer.byteLength(hit.text),
      'X-Relay-Cache': 'HIT',
      'X-Relay-Fetched-At': hit.fetchedAt,
    }));
    response.end(hit.text);
    return;
  }
  if (hit) cache.delete(key);

  const upstream = new URL('/api/rank', UPSTREAM_BASE);
  upstream.search = new URLSearchParams({ cat, job, limit: '100' }).toString();
  const result = await fetchValidUpstream(upstream.toString(), FETCH_TIMEOUT_MS);
  if (result.error) {
    const payload = { error: result.error };
    if (result.upstreamStatus !== undefined) payload.upstreamStatus = result.upstreamStatus;
    sendJson(response, 502, payload, cors.header);
    return;
  }
  const fetchedAt = new Date().toISOString();
  cache.set(key, { text: result.text, fetchedAt, expiresAt: Date.now() + CACHE_TTL * 1000 });
  response.writeHead(200, baseHeaders('application/json; charset=utf-8', cors.header, {
    'Content-Length': Buffer.byteLength(result.text),
    'X-Relay-Cache': 'MISS',
    'X-Relay-Fetched-At': fetchedAt,
  }));
  response.end(result.text);
}

async function handleInspect(request, response, url, corsOrigin) {
  const name = url.searchParams.get('name');
  if (!isValidPlayerName(name)) {
    sendJson(response, 400, { error: 'invalid_player_name' }, corsOrigin);
    return;
  }

  const ip = clientIp(request);
  const now = Date.now();
  const bucket = buckets.get(ip);
  if (!bucket || now - bucket.start >= WINDOW_MS) {
    buckets.set(ip, { start: now, count: 1 });
  } else {
    bucket.count += 1;
    if (bucket.count > RATE_LIMIT_MAX) {
      const retryAfter = Math.max(1, Math.ceil((WINDOW_MS - (now - bucket.start)) / 1000));
      sendJson(response, 429, { error: 'rate_limited' }, corsOrigin, {
        'Retry-After': String(retryAfter),
      });
      return;
    }
  }
  if (buckets.size > 5000) {
    for (const [key, value] of buckets) {
      if (now - value.start >= WINDOW_MS) buckets.delete(key);
    }
    if (buckets.size > 5000) buckets.delete(buckets.keys().next().value);
  }

  const key = `inspect|${name}`;
  const hit = cache.get(key);
  if (hit && hit.expiresAt > now) {
    response.writeHead(200, baseHeaders('application/json; charset=utf-8', corsOrigin, {
      'Content-Length': Buffer.byteLength(hit.text),
      'X-Relay-Cache': 'HIT',
      'X-Relay-Fetched-At': hit.fetchedAt,
    }));
    response.end(hit.text);
    return;
  }
  if (hit) cache.delete(key);

  const upstream = new URL('/api/inspect', UPSTREAM_BASE);
  upstream.search = new URLSearchParams({ name }).toString();
  const result = await fetchInspectUpstream(upstream.toString(), FETCH_TIMEOUT_MS);
  if (result.error === 'upstream_not_found') {
    sendJson(response, 404, { error: 'player_not_found' }, corsOrigin);
    return;
  }
  if (result.error === 'upstream_rate_limited') {
    sendJson(response, 429, { error: 'rate_limited' }, corsOrigin, {
      'Retry-After': String(upstreamRetryAfter(result.retryAfter)),
    });
    return;
  }
  if (result.error) {
    const payload = { error: result.error };
    if (result.upstreamStatus !== undefined) payload.upstreamStatus = result.upstreamStatus;
    sendJson(response, 502, payload, corsOrigin);
    return;
  }
  const fetchedAt = new Date().toISOString();
  cache.set(key, { text: result.text, fetchedAt, expiresAt: Date.now() + CACHE_TTL * 1000 });
  response.writeHead(200, baseHeaders('application/json; charset=utf-8', corsOrigin, {
    'Content-Length': Buffer.byteLength(result.text),
    'X-Relay-Cache': 'MISS',
    'X-Relay-Fetched-At': fetchedAt,
  }));
  response.end(result.text);
}

const server = http.createServer((request, response) => {
  handle(request, response).catch((error) => {
    console.error('[relay] internal error:', error && error.message ? error.message : error);
    if (!response.headersSent) {
      sendJson(response, 500, { error: 'relay_internal_error' }, '');
    } else {
      response.destroy();
    }
  });
});

server.listen(PORT, HOST, () => {
  console.log(`RO-Guofu dev relay listening on http://${HOST}:${PORT}`);
  console.log(`  upstream: ${UPSTREAM_BASE}/api/rank`);
  console.log(`  origins:  ${ALLOWED_ORIGINS.join(', ')}`);
  console.log(`  cache:    ${CACHE_TTL}s; limit: ${RATE_LIMIT_MAX}/min`);
});

function shutdown() {
  server.close(() => process.exit(0));
  setTimeout(() => process.exit(0), 1500).unref();
}
process.on('SIGINT', shutdown);
process.on('SIGTERM', shutdown);
