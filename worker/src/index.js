const CATS = new Set([
  'power', 'kafra', 'level', 'job', 'stage',
  'kills', 'tower', 'onlineD', 'onlineW', 'online',
]);

const JOBS = new Set([
  'all', 'swordsman', 'archer', 'thief', 'mage', 'acolyte',
  'ninja', 'gunslinger', 'taekwon', 'merchant', 'super_novice',
]);

const WINDOW_MS = 60000;
const DIRECT_UPSTREAM_BASE = 'http://45.207.215.237:3002';
// Cloudflare fetch rejects raw IP-literal origins (HTTP 403, error code 1003).
// sslip.io resolves this dashed IPv4 hostname straight back to the same origin IP.
const DEFAULT_UPSTREAM_BASE = 'http://45.207.215.237.sslip.io:3002';
const IPV4_HOST = /^\d{1,3}(?:\.\d{1,3}){3}$/;
const buckets = new Map();

function clampNumber(value, min, max, fallback) {
  const n = Number(value);
  if (!Number.isFinite(n)) return fallback;
  return Math.min(max, Math.max(min, n));
}

function getCors(request, env) {
  const origin = request.headers.get('Origin') || '';
  const list = String(env.ALLOWED_ORIGINS || '*')
    .split(',')
    .map((item) => item.trim())
    .filter(Boolean);
  const allowAll = list.includes('*');
  const ok = !origin || allowAll || list.includes(origin);
  return { ok, origin: !ok ? '' : (allowAll ? '*' : origin) };
}

function makeHeaders(contentType, corsOrigin, extra = {}) {
  const headers = new Headers({
    'Content-Type': contentType,
    'Cache-Control': 'no-store',
    'Vary': 'Origin',
    'Access-Control-Expose-Headers': 'Retry-After, X-Relay-Cache, X-Relay-Fetched-At',
    'X-Content-Type-Options': 'nosniff',
  });
  if (corsOrigin) headers.set('Access-Control-Allow-Origin', corsOrigin);
  for (const [key, value] of Object.entries(extra)) {
    if (value !== undefined && value !== null) headers.set(key, String(value));
  }
  return headers;
}

function jsonError(payload, status, corsOrigin, extra = {}) {
  return new Response(JSON.stringify(payload), {
    status,
    headers: makeHeaders('application/json; charset=utf-8', corsOrigin, extra),
  });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function normalizeUpstreamBase(value) {
  const base = new URL(value || DEFAULT_UPSTREAM_BASE);
  if (IPV4_HOST.test(base.hostname)) {
    base.hostname = `${base.hostname.replace(/\./g, '-')}.sslip.io`;
  }
  return base;
}

async function fetchUpstream(url, timeoutMs) {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);
  try {
    const response = await fetch(url, {
      method: 'GET',
      headers: {
        Accept: 'application/json',
        'User-Agent': 'RO-Guofu-Relay/1.0',
      },
      signal: controller.signal,
      cf: { cacheTtl: 0, cacheEverything: false },
    });
    const text = await response.text();
    return { response, text };
  } finally {
    clearTimeout(timer);
  }
}

async function fetchValidUpstream(url, timeoutMs) {
  let result = null;
  let lastWasNetworkFailure = false;

  for (let attempt = 0; attempt < 2; attempt += 1) {
    try {
      result = await fetchUpstream(url, timeoutMs);
      lastWasNetworkFailure = false;
      if (result.response.ok || result.response.status < 500) break;
    } catch (_) {
      result = null;
      lastWasNetworkFailure = true;
    }
    if (attempt === 0) await sleep(250);
  }

  if (!result) {
    return { error: 'upstream_unreachable', networkFailure: lastWasNetworkFailure };
  }
  if (!result.response.ok) {
    return {
      error: 'upstream_error',
      upstreamStatus: result.response.status,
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

export default {
  async fetch(request, env, ctx) {
    try {
      const url = new URL(request.url);
      const cors = getCors(request, env || {});
      if (!cors.ok) {
        return jsonError({ error: 'origin_not_allowed' }, 403, '');
      }

      if (request.method === 'OPTIONS') {
        const headers = new Headers({
          'Vary': 'Origin',
          'Access-Control-Allow-Methods': 'GET, OPTIONS',
          'Access-Control-Allow-Headers': 'Content-Type, Accept',
          'Access-Control-Max-Age': '600',
          'Cache-Control': 'no-store',
        });
        if (cors.origin) headers.set('Access-Control-Allow-Origin', cors.origin);
        return new Response(null, { status: 204, headers });
      }
      if (request.method !== 'GET') {
        return jsonError({ error: 'method_not_allowed' }, 405, cors.origin, {
          Allow: 'GET, OPTIONS',
        });
      }
      if (url.pathname !== '/api/rank') {
        return jsonError({ error: 'not_found' }, 404, cors.origin);
      }

      const cat = url.searchParams.get('cat') || '';
      const job = url.searchParams.get('job') || 'all';
      if (!CATS.has(cat) || !JOBS.has(job)) {
        return jsonError({ error: 'invalid_category_or_job' }, 400, cors.origin);
      }

      const limit = clampNumber((env || {}).RATE_LIMIT_MAX, 10, 600, 60);
      const ip = request.headers.get('CF-Connecting-IP') || 'unknown';
      const now = Date.now();
      const bucket = buckets.get(ip);
      if (!bucket || now - bucket.start >= WINDOW_MS) {
        buckets.set(ip, { start: now, count: 1 });
      } else {
        bucket.count += 1;
        if (bucket.count > limit) {
          const retry = Math.max(1, Math.ceil((WINDOW_MS - (now - bucket.start)) / 1000));
          return jsonError({ error: 'rate_limited' }, 429, cors.origin, {
            'Retry-After': retry,
          });
        }
      }
      if (buckets.size > 5000) {
        for (const [key, value] of buckets) {
          if (now - value.start >= WINDOW_MS) buckets.delete(key);
        }
        if (buckets.size > 5000) buckets.delete(buckets.keys().next().value);
      }

      const ttl = clampNumber((env || {}).CACHE_TTL, 10, 15, 15);
      const timeoutMs = clampNumber((env || {}).FETCH_TIMEOUT_MS, 1000, 10000, 5000);
      const upstream = new URL(
        '/api/rank',
        normalizeUpstreamBase((env || {}).UPSTREAM_BASE || DEFAULT_UPSTREAM_BASE),
      );
      upstream.search = new URLSearchParams({ cat, job, limit: '100' }).toString();

      const cacheKey = new Request(
        `${url.origin}/__relay_cache/rank?cat=${encodeURIComponent(cat)}&job=${encodeURIComponent(job)}`,
        { method: 'GET' },
      );
      const cache = caches.default;
      const cached = await cache.match(cacheKey);
      if (cached) {
        const headers = makeHeaders('application/json; charset=utf-8', cors.origin, {
          'X-Relay-Cache': 'HIT',
          'X-Relay-Fetched-At': cached.headers.get('X-Relay-Fetched-At') || '',
        });
        return new Response(await cached.text(), { status: 200, headers });
      }

      const upstreamResult = await fetchValidUpstream(upstream.toString(), timeoutMs);
      if (upstreamResult.error) {
        const payload = { error: upstreamResult.error };
        if (upstreamResult.upstreamStatus !== undefined) {
          payload.upstreamStatus = upstreamResult.upstreamStatus;
        }
        return jsonError(payload, 502, cors.origin);
      }

      const fetchedAt = new Date().toISOString();
      ctx.waitUntil(cache.put(cacheKey, new Response(upstreamResult.text, {
        status: 200,
        headers: {
          'Content-Type': 'application/json; charset=utf-8',
          'Cache-Control': `public, max-age=${ttl}`,
          'X-Relay-Fetched-At': fetchedAt,
        },
      })));

      const headers = makeHeaders('application/json; charset=utf-8', cors.origin, {
        'X-Relay-Cache': 'MISS',
        'X-Relay-Fetched-At': fetchedAt,
      });
      return new Response(upstreamResult.text, { status: 200, headers });
    } catch (_) {
      const cors = getCors(request, env || {});
      return jsonError({ error: 'relay_internal_error' }, 500, cors.ok ? cors.origin : '');
    }
  },
};
