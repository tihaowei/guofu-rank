import assert from 'node:assert/strict';
import worker from '../src/index.js';

const ENV = {
  UPSTREAM_BASE: 'http://upstream.test:3002',
  ALLOWED_ORIGINS: 'https://site.test,http://localhost:8000',
  CACHE_TTL: '15',
  FETCH_TIMEOUT_MS: '5000',
  RATE_LIMIT_MAX: '10',
};
const ORIGIN = 'https://site.test';

function makeCache() {
  const store = new Map();
  return {
    store,
    async match(req) {
      const hit = store.get(req.url);
      return hit ? hit.clone() : undefined;
    },
    async put(req, res) {
      store.set(req.url, res.clone());
    },
  };
}

let fetchImpl = async () => {
  throw new Error('fetch mock not configured');
};
globalThis.fetch = (...args) => fetchImpl(...args);
let cache = makeCache();
globalThis.caches = {
  get default() {
    return cache;
  },
};

async function call(path, { method = 'GET', origin = ORIGIN, ip = '1.1.1.1', headers = {}, env = ENV } = {}) {
  const requestHeaders = new Headers(headers);
  if (origin) requestHeaders.set('Origin', origin);
  if (ip) requestHeaders.set('CF-Connecting-IP', ip);
  const request = new Request(`https://relay.test${path}`, { method, headers: requestHeaders });
  const pending = [];
  const ctx = { waitUntil(promise) { pending.push(promise); } };
  const response = await worker.fetch(request, env, ctx);
  await Promise.all(pending);
  return response;
}

function upstreamPayload() {
  return {
    cat: 'power',
    job: 'all',
    at: 1798090000123,
    now: 1798090000456,
    total: 106,
    stages: 57,
    jobs: ['swordsman', 'archer'],
    rows: [{ rank: 1, name: '玩家甲', job: 'swordsman', promotion: null, v: 12345, sub: 0, g: 'm' }],
  };
}

function mockOk(payload = upstreamPayload()) {
  return async () => new Response(JSON.stringify(payload), {
    status: 200,
    headers: { 'Content-Type': 'application/json' },
  });
}

let passed = 0;
async function test(name, fn) {
  try {
    await fn();
    passed += 1;
    console.log(`PASS ${name}`);
  } catch (error) {
    console.error(`FAIL ${name}`);
    throw error;
  }
}

await test('allowed preflight returns 204 with exact CORS origin', async () => {
  const response = await call('/api/rank?cat=power', { method: 'OPTIONS', origin: 'http://localhost:8000' });
  assert.equal(response.status, 204);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), 'http://localhost:8000');
  assert.equal(response.headers.get('Access-Control-Allow-Methods'), 'GET, OPTIONS');
  assert.equal(response.headers.get('Vary'), 'Origin');
});

await test('disallowed origin returns 403 without CORS allow header', async () => {
  const response = await call('/api/rank?cat=power', { origin: 'https://evil.test' });
  assert.equal(response.status, 403);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), null);
  assert.deepEqual(await response.json(), { error: 'origin_not_allowed' });
});

await test('invalid category or job returns 400 JSON with CORS', async () => {
  const badCat = await call('/api/rank?cat=RORank');
  assert.equal(badCat.status, 400);
  assert.equal(badCat.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.deepEqual(await badCat.json(), { error: 'invalid_category_or_job' });
  const badJob = await call('/api/rank?cat=power&job=admin');
  assert.equal(badJob.status, 400);
});

await test('POST is 405, unknown path is 404', async () => {
  const post = await call('/api/rank?cat=power', { method: 'POST' });
  assert.equal(post.status, 405);
  assert.equal(post.headers.get('Allow'), 'GET, OPTIONS');
  const missing = await call('/api/auction');
  assert.equal(missing.status, 404);
  assert.deepEqual(await missing.json(), { error: 'not_found' });
});

await test('valid GET forwards only whitelisted params, caches, then returns cache HIT', async () => {
  cache = makeCache();
  let calls = 0;
  let seenUrl = '';
  let seenInit = null;
  fetchImpl = async (url, init) => {
    calls += 1;
    seenUrl = String(url);
    seenInit = init;
    return new Response(JSON.stringify(upstreamPayload()), { status: 200 });
  };
  const first = await call('/api/rank?cat=power&job=all&extra=evil&limit=999', { ip: '2.2.2.2' });
  assert.equal(first.status, 200);
  assert.equal(first.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.equal(first.headers.get('X-Relay-Cache'), 'MISS');
  assert.equal(first.headers.get('Cache-Control'), 'no-store');
  assert.match(first.headers.get('Access-Control-Expose-Headers'), /Retry-After/);
  assert.match(first.headers.get('Access-Control-Expose-Headers'), /X-Relay-Cache/);
  assert.ok(first.headers.get('X-Relay-Fetched-At'));
  const parsed = await first.json();
  assert.equal(parsed.rows.length, 1);
  assert.equal(seenUrl, 'http://upstream.test:3002/api/rank?cat=power&job=all&limit=100');
  assert.equal(seenInit.method, 'GET');
  assert.equal(seenInit.headers.Accept, 'application/json');
  assert.equal(calls, 1);

  const second = await call('/api/rank?cat=power&job=all', { ip: '2.2.2.2' });
  assert.equal(second.status, 200);
  assert.equal(second.headers.get('X-Relay-Cache'), 'HIT');
  assert.equal(second.headers.get('X-Relay-Fetched-At'), first.headers.get('X-Relay-Fetched-At'));
  assert.equal(calls, 1);
});

await test('missing job defaults to all', async () => {
  cache = makeCache();
  let seenUrl = '';
  fetchImpl = async (url) => {
    seenUrl = String(url);
    return new Response(JSON.stringify(upstreamPayload()), { status: 200 });
  };
  const response = await call('/api/rank?cat=level', { ip: '3.3.3.3' });
  assert.equal(response.status, 200);
  assert.equal(seenUrl, 'http://upstream.test:3002/api/rank?cat=level&job=all&limit=100');
});

await test('IPv4 upstream base is rewritten to sslip.io hostname', async () => {
  cache = makeCache();
  let seenUrl = '';
  fetchImpl = async (url) => {
    seenUrl = String(url);
    return new Response(JSON.stringify(upstreamPayload()), { status: 200 });
  };
  const request = new Request('https://relay.test/api/rank?cat=power&job=all', {
    headers: { Origin: ORIGIN, 'CF-Connecting-IP': '9.9.9.9' },
  });
  const pending = [];
  const res = await worker.fetch(request, {
    ...ENV,
    UPSTREAM_BASE: 'http://45.207.215.237:3002',
  }, { waitUntil(promise) { pending.push(promise); } });
  await Promise.all(pending);
  assert.equal(res.status, 200);
  assert.equal(seenUrl, 'http://45-207-215-237.sslip.io:3002/api/rank?cat=power&job=all&limit=100');
});

await test('upstream 500 is retried once then returns 502 upstream_error', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response('nope', { status: 500 });
  };
  const response = await call('/api/rank?cat=power&job=all', { ip: '4.4.4.4' });
  assert.equal(response.status, 502);
  assert.equal(calls, 2);
  assert.deepEqual(await response.json(), { error: 'upstream_error', upstreamStatus: 500 });
});

await test('upstream 404 is not retried and returns 502 upstream_error', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response('nope', { status: 404 });
  };
  const response = await call('/api/rank?cat=power&job=all', { ip: '5.5.5.5' });
  assert.equal(response.status, 502);
  assert.equal(calls, 1);
  assert.deepEqual(await response.json(), { error: 'upstream_error', upstreamStatus: 404 });
});

await test('network errors return 502 upstream_unreachable after one retry', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    throw new TypeError('network down');
  };
  const response = await call('/api/rank?cat=power&job=all', { ip: '6.6.6.6' });
  assert.equal(response.status, 502);
  assert.equal(calls, 2);
  assert.deepEqual(await response.json(), { error: 'upstream_unreachable' });
});

await test('invalid upstream json/shape returns 502 and is not cached', async () => {
  cache = makeCache();
  fetchImpl = mockOk({ rows: [] });
  const badShape = await call('/api/rank?cat=power&job=all', { ip: '7.7.7.7' });
  assert.equal(badShape.status, 502);
  assert.deepEqual(await badShape.json(), { error: 'upstream_invalid_shape' });
  fetchImpl = async () => new Response('{oops', { status: 200 });
  const badJson = await call('/api/rank?cat=power&job=all', { ip: '7.7.7.7' });
  assert.equal(badJson.status, 502);
  assert.deepEqual(await badJson.json(), { error: 'upstream_invalid_json' });
  assert.equal(cache.store.size, 0);
});

await test('rate limit returns 429 with Retry-After on the 11th request', async () => {
  cache = makeCache();
  fetchImpl = mockOk();
  for (let i = 0; i < 10; i += 1) {
    const response = await call('/api/rank?cat=power&job=all', { ip: '8.8.8.8' });
    assert.equal(response.status, 200);
  }
  const blocked = await call('/api/rank?cat=power&job=all', { ip: '8.8.8.8' });
  assert.equal(blocked.status, 429);
  assert.equal(blocked.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.match(blocked.headers.get('Access-Control-Expose-Headers'), /Retry-After/);
  assert.ok(Number(blocked.headers.get('Retry-After')) >= 1);
  assert.deepEqual(await blocked.json(), { error: 'rate_limited' });
});

await test('inspect preflight and disallowed origin follow relay CORS contract', async () => {
  const preflight = await call('/api/inspect?name=x', { method: 'OPTIONS', origin: 'http://localhost:8000' });
  assert.equal(preflight.status, 204);
  assert.equal(preflight.headers.get('Access-Control-Allow-Origin'), 'http://localhost:8000');
  assert.equal(preflight.headers.get('Access-Control-Allow-Methods'), 'GET, OPTIONS');
  assert.equal(preflight.headers.get('Vary'), 'Origin');

  const blocked = await call('/api/inspect?name=x', { origin: 'https://evil.test' });
  assert.equal(blocked.status, 403);
  assert.equal(blocked.headers.get('Access-Control-Allow-Origin'), null);
  assert.deepEqual(await blocked.json(), { error: 'origin_not_allowed' });
});

await test('inspect rejects writes and invalid player names', async () => {
  const post = await call('/api/inspect?name=x', { method: 'POST' });
  assert.equal(post.status, 405);
  assert.equal(post.headers.get('Allow'), 'GET, OPTIONS');
  assert.deepEqual(await post.json(), { error: 'method_not_allowed' });

  const badPaths = [
    '/api/inspect',
    '/api/inspect?name=',
    '/api/inspect?name=%20%20',
    '/api/inspect?name=%00x',
    `/api/inspect?name=${'a'.repeat(129)}`,
  ];
  for (const path of badPaths) {
    const response = await call(path, { ip: '10.1.0.1' });
    assert.equal(response.status, 400);
    assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
    assert.deepEqual(await response.json(), { error: 'invalid_player_name' });
  }
});

await test('inspect valid GET forwards only name, caches, then returns cache HIT', async () => {
  cache = makeCache();
  let calls = 0;
  let seenUrl = '';
  let seenInit = null;
  const payload = inspectPayload();
  fetchImpl = async (url, init) => {
    calls += 1;
    seenUrl = String(url);
    seenInit = init;
    return new Response(JSON.stringify(payload), { status: 200 });
  };
  const name = '玩家 甲&x=1';
  const path = `/api/inspect?name=${encodeURIComponent(name)}&token=evil&limit=100`;
  const first = await call(path, { ip: '10.2.0.1' });
  assert.equal(first.status, 200);
  assert.equal(first.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.equal(first.headers.get('X-Relay-Cache'), 'MISS');
  assert.equal(first.headers.get('Cache-Control'), 'no-store');
  assert.match(first.headers.get('Access-Control-Expose-Headers'), /X-Relay-Cache/);
  assert.ok(first.headers.get('X-Relay-Fetched-At'));
  assert.deepEqual(await first.json(), payload);
  const upstream = new URL(seenUrl);
  assert.equal(upstream.origin, 'http://upstream.test:3002');
  assert.equal(upstream.pathname, '/api/inspect');
  assert.deepEqual(Array.from(upstream.searchParams.entries()), [['name', name]]);
  assert.equal(seenInit.method, 'GET');
  assert.equal(calls, 1);

  const second = await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6%20%E7%94%B2%26x%3D1', { ip: '10.2.0.2' });
  assert.equal(second.status, 200);
  assert.equal(second.headers.get('X-Relay-Cache'), 'HIT');
  assert.equal(second.headers.get('X-Relay-Fetched-At'), first.headers.get('X-Relay-Fetched-At'));
  assert.equal(calls, 1);
});

await test('inspect anonymous {ok:true} passes through and is cached', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response(JSON.stringify({ ok: true }), { status: 200 });
  };
  const first = await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6', { ip: '10.3.0.1' });
  assert.equal(first.status, 200);
  assert.equal(first.headers.get('X-Relay-Cache'), 'MISS');
  assert.deepEqual(await first.json(), { ok: true });
  const second = await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6', { ip: '10.3.0.2' });
  assert.equal(second.status, 200);
  assert.equal(second.headers.get('X-Relay-Cache'), 'HIT');
  assert.equal(calls, 1);
});

await test('inspect cache key is per player name', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response(JSON.stringify(inspectPayload()), { status: 200 });
  };
  assert.equal((await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6A', { ip: '10.4.0.1' })).status, 200);
  assert.equal((await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6B', { ip: '10.4.0.1' })).status, 200);
  assert.equal(calls, 2);
  const hit = await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6A', { ip: '10.4.0.1' });
  assert.equal(hit.headers.get('X-Relay-Cache'), 'HIT');
  assert.equal(calls, 2);
});

await test('inspect IPv4 upstream base is rewritten to sslip.io hostname', async () => {
  cache = makeCache();
  let seenUrl = '';
  fetchImpl = async (url) => {
    seenUrl = String(url);
    return new Response(JSON.stringify(inspectPayload()), { status: 200 });
  };
  const response = await call('/api/inspect?name=%E7%8E%A9%E5%AE%B6', {
    ip: '10.5.0.1',
    env: { ...ENV, UPSTREAM_BASE: 'http://45.207.215.237:3002' },
  });
  assert.equal(response.status, 200);
  assert.equal(seenUrl, 'http://45-207-215-237.sslip.io:3002/api/inspect?name=%E7%8E%A9%E5%AE%B6');
});

await test('inspect upstream 404 returns relay 404 and is not cached', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response('missing', { status: 404 });
  };
  const response = await call('/api/inspect?name=ghost', { ip: '10.6.0.1' });
  assert.equal(response.status, 404);
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.deepEqual(await response.json(), { error: 'player_not_found' });
  assert.equal(calls, 1);
  assert.equal(cache.store.size, 0);
});

await test('inspect upstream 429 preserves retry-after and is not cached', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response('slow down', { status: 429, headers: { 'Retry-After': '7' } });
  };
  const response = await call('/api/inspect?name=x', { ip: '10.7.0.1' });
  assert.equal(response.status, 429);
  assert.equal(response.headers.get('Retry-After'), '7');
  assert.equal(response.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.deepEqual(await response.json(), { error: 'rate_limited' });
  assert.equal(calls, 1);
  assert.equal(cache.store.size, 0);
});

await test('inspect upstream 500 retries once then returns 502 upstream_error', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    return new Response('nope', { status: 500 });
  };
  const response = await call('/api/inspect?name=x', { ip: '10.8.0.1' });
  assert.equal(response.status, 502);
  assert.equal(calls, 2);
  assert.deepEqual(await response.json(), { error: 'upstream_error', upstreamStatus: 500 });
  assert.equal(cache.store.size, 0);
});

await test('inspect invalid upstream json and shapes return 502 and are not cached', async () => {
  cache = makeCache();
  fetchImpl = async () => new Response('{oops', { status: 200 });
  const badJson = await call('/api/inspect?name=x', { ip: '10.9.0.1' });
  assert.equal(badJson.status, 502);
  assert.deepEqual(await badJson.json(), { error: 'upstream_invalid_json' });

  for (const payload of [{ ok: false }, { name: 'x', look: {}, p: null }, { name: 'x' }, []] ) {
    fetchImpl = async () => new Response(JSON.stringify(payload), { status: 200 });
    const badShape = await call('/api/inspect?name=x', { ip: '10.9.0.2' });
    assert.equal(badShape.status, 502);
    assert.deepEqual(await badShape.json(), { error: 'upstream_invalid_shape' });
  }
  assert.equal(cache.store.size, 0);
});

await test('inspect network failure and timeout return 502 after one retry', async () => {
  cache = makeCache();
  let calls = 0;
  fetchImpl = async () => {
    calls += 1;
    throw new TypeError('network down');
  };
  const network = await call('/api/inspect?name=x', { ip: '10.10.0.1' });
  assert.equal(network.status, 502);
  assert.equal(calls, 2);
  assert.deepEqual(await network.json(), { error: 'upstream_unreachable' });

  calls = 0;
  fetchImpl = async (url, init) => new Promise((resolve, reject) => {
    calls += 1;
    const onAbort = () => reject(Object.assign(new Error('aborted'), { name: 'AbortError' }));
    if (init.signal.aborted) onAbort();
    else init.signal.addEventListener('abort', onAbort, { once: true });
  });
  const timeout = await call('/api/inspect?name=y', {
    ip: '10.10.0.2',
    env: { ...ENV, FETCH_TIMEOUT_MS: '1000' },
  });
  assert.equal(timeout.status, 502);
  assert.equal(calls, 2);
  assert.deepEqual(await timeout.json(), { error: 'upstream_unreachable' });
});

await test('inspect shares the IP rate limit and returns 429 with Retry-After', async () => {
  cache = makeCache();
  fetchImpl = mockOk(inspectPayload());
  for (let i = 0; i < 10; i += 1) {
    const response = await call('/api/inspect?name=x', { ip: '10.11.0.1' });
    assert.equal(response.status, 200);
  }
  const blocked = await call('/api/inspect?name=x', { ip: '10.11.0.1' });
  assert.equal(blocked.status, 429);
  assert.equal(blocked.headers.get('Access-Control-Allow-Origin'), ORIGIN);
  assert.ok(Number(blocked.headers.get('Retry-After')) >= 1);
  assert.deepEqual(await blocked.json(), { error: 'rate_limited' });
});

function inspectPayload() {
  return {
    ok: true,
    name: '玩家甲',
    look: { gender: 'm', hair: 1, hairColor: 2, cloth: 3, job: 'swordsman', promotion: null },
    p: {
      level: 99,
      jobLevel: 70,
      gs: 12345,
      reb: 3,
      createdAt: '2025-01-01',
      exp: 100,
      jobExp: 200,
      spec: 'rune',
      specs: { rune: 3 },
      jobLvOf: { rune: 70 },
      talents: { 1001: 3 },
      stats: { str: 99, agi: 88 },
      gear: [{ slot: 'weapon', itemId: 1501, cards: [4001], refine: 7, quality: 3, star: 2, affixes: ['x'], ilvl: 100, tier: 1 }],
      record: { bestLevel: 10, bestTime: 300, bestKills: 50, totalKills: 500, runs: 9, wins: 4, mvpsDefeated: [1] },
      pet: { id: 1001, acc: 0 },
      cos: { head_top: 2001, head_mid: 0, head_low: 0 },
    },
  };
}

console.log(`WORKER_TESTS PASS=${passed} FAIL=0`);
