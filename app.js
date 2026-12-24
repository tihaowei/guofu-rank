import {
  SUPPORTED_LANGS,
  THEMES,
  CATS,
  JOB_FILTERS,
  normalizeLang,
  normalizeTheme,
  t,
  hasKey,
  catLabel,
  catDesc,
  jobLabel,
  isCat,
  isJobFilter,
} from './i18n.js?v=d9af7f0f61';

const CONFIG = Object.assign(
  {
    relayBase: '',
    defaultLang: 'zh-Hans',
    defaultTheme: 'auto',
    requestTimeoutMs: 8000,
  },
  window.__ROGUOFU_CONFIG__ || {},
);

const RELAY_BASE = String(CONFIG.relayBase || '').trim().replace(/\/+$/, '');
const REQUEST_TIMEOUT_MS = Number.isFinite(Number(CONFIG.requestTimeoutMs)) && Number(CONFIG.requestTimeoutMs) > 0
  ? Number(CONFIG.requestTimeoutMs)
  : 8000;
const FRESH_WINDOW_MS = 60000;
const MAX_ROWS = 30;
const SKELETON_ROWS = 8;
const INSPECT_CACHE_MS = 15000;
const PLAYER_NAME_MAX = 128;
const inspectCache = new Map();
let snapshotCache = null;

const STORAGE_KEYS = Object.freeze({
  lang: 'roguofu.lang',
  theme: 'roguofu.theme',
});

function readStored(key) {
  try {
    return window.localStorage.getItem(key);
  } catch (_) {
    return null;
  }
}

function writeStored(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch (_) {
    /* storage can be disabled; in-memory state still works */
  }
}

const storedLang = readStored(STORAGE_KEYS.lang);
const storedTheme = readStored(STORAGE_KEYS.theme);

const state = {
  lang: SUPPORTED_LANGS.includes(storedLang) ? storedLang : normalizeLang(CONFIG.defaultLang),
  theme: THEMES.includes(storedTheme) ? storedTheme : normalizeTheme(CONFIG.defaultTheme),
  cat: 'power',
  job: 'all',
  data: null,
  loading: false,
  error: null,
  notice: null,
  seq: 0,
  controller: null,
  timeoutId: null,
  drawer: {
    open: false,
    player: null,
    kind: null,
    data: null,
    emptyRaw: null,
    source: null,
    loading: false,
    error: null,
    notice: null,
    loadedAt: null,
    seq: 0,
    controller: null,
    timeoutId: null,
    returnFocus: null,
    renderedPlayer: null,
    gearSlot: null,
  },
};

const D = Object.create(null);
const tabButtons = new Map();
let numberFormatter = new Intl.NumberFormat(state.lang === 'zh-Hant' ? 'zh-TW' : 'zh-CN', {
  maximumFractionDigits: 0,
});

const TIME_FORMATTER = new Intl.DateTimeFormat('en-CA', {
  timeZone: 'Asia/Shanghai',
  year: 'numeric',
  month: '2-digit',
  day: '2-digit',
  hour: '2-digit',
  minute: '2-digit',
  second: '2-digit',
  hourCycle: 'h23',
});

const DOM_IDS = [
  'skipLink', 'brandLink', 'brandName', 'brandSub', 'boardLink', 'wikiLink',
  'langGroup', 'langHans', 'langHansFull', 'langHansShort',
  'langHant', 'langHantFull', 'langHantShort',
  'themeLabel', 'themeSelect',
  'heroTitle', 'heroEyebrow', 'heroLede',
  'statusDot', 'metaTimeLabel', 'dataTime', 'freshnessText', 'totalText',
  'refreshBtn', 'refreshLabel',
  'boardHeading', 'catTabs', 'jobLabel', 'jobSelect', 'catDesc',
  'rankPanel', 'notice', 'rankTable', 'tableCaption',
  'thRank', 'thPlayer', 'thJob', 'thValue', 'thExtra',
  'rankBody', 'statePanel', 'capNote', 'shownNote', 'liveRegion',
  'footerSource', 'buildVersion', 'main',
  'drawerLayer', 'drawerBackdrop', 'playerDrawer', 'drawerMonogram', 'drawerKicker', 'drawerTitle',
  'drawerSubtitle', 'drawerClose', 'drawerUpdated', 'drawerRefresh', 'drawerRefreshLabel',
  'drawerBody', 'drawerLive',
];

function h(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined && text !== null) node.textContent = String(text);
  return node;
}

function cacheDom() {
  for (const id of DOM_IDS) D[id] = document.getElementById(id);
  D.metaVersion = document.querySelector('meta[name="build-version"]');
  return DOM_IDS.every((id) => Boolean(D[id]));
}

function updateNumberFormatter() {
  numberFormatter = new Intl.NumberFormat(state.lang === 'zh-Hant' ? 'zh-TW' : 'zh-CN', {
    maximumFractionDigits: 0,
  });
}

function toFiniteNumber(value) {
  if (value === null || value === undefined || value === '') return null;
  const n = Number(value);
  return Number.isFinite(n) ? n : null;
}

function isPlainObject(value) {
  return Boolean(value) && typeof value === 'object' && !Array.isArray(value);
}

function fieldPresent(obj, key) {
  if (!isPlainObject(obj)) return false;
  if (!Object.prototype.hasOwnProperty.call(obj, key)) return false;
  const value = obj[key];
  if (value === null || value === undefined) return false;
  return !(typeof value === 'string' && value === '');
}

function fmtInt(value) {
  const n = toFiniteNumber(value);
  if (n === null) return '—';
  return numberFormatter.format(Math.trunc(n));
}

function toMillis(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return NaN;
  return n < 1e12 ? n * 1000 : n;
}

function formatTimestamp(ms) {
  if (!Number.isFinite(ms) || ms <= 0) return '—';
  const date = new Date(ms);
  if (Number.isNaN(date.getTime())) return '—';
  const parts = {};
  for (const part of TIME_FORMATTER.formatToParts(date)) parts[part.type] = part.value;
  return `${parts.year}-${parts.month}-${parts.day} ${parts.hour}:${parts.minute}:${parts.second}`;
}

function formatDuration(seconds) {
  const n = toFiniteNumber(seconds);
  if (n === null) return '—';
  const total = Math.max(0, Math.floor(n));
  const hours = Math.floor(total / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  if (hours > 0) {
    return `${hours} ${t(state.lang, 'unit.hour')} ${minutes} ${t(state.lang, 'unit.minute')}`;
  }
  return `${minutes} ${t(state.lang, 'unit.minute')}`;
}

function formatRowValue(cat, row, meta) {
  const safeRow = row && typeof row === 'object' ? row : {};
  const v = toFiniteNumber(safeRow.v);
  const sub = toFiniteNumber(safeRow.sub);
  const stages = toFiniteNumber(meta && meta.stages);

  switch (cat) {
    case 'kafra':
      return {
        main: v === null ? '—' : `${fmtInt(v)} ${t(state.lang, 'unit.point')}`,
        sub: '',
      };
    case 'level':
      return {
        main: v === null ? '—' : `${t(state.lang, 'value.level')} ${fmtInt(v)}`,
        sub: sub !== null && sub > 0 ? `${t(state.lang, 'value.rebirth')} ${fmtInt(sub)}` : '',
      };
    case 'job':
      return {
        main: v === null ? '—' : `${t(state.lang, 'value.jobLevel')} ${fmtInt(v)}`,
        sub: '',
      };
    case 'stage': {
      let main = '—';
      if (v !== null) main = stages === null ? fmtInt(v) : `${fmtInt(v)} / ${fmtInt(stages)}`;
      return { main, sub: `MVP ${fmtInt(sub === null ? 0 : sub)}` };
    }
    case 'kills':
      return {
        main: v === null ? '—' : `${fmtInt(v)} ${t(state.lang, 'unit.animal')}`,
        sub: '',
      };
    case 'tower':
      return {
        main: v === null ? '—' : `${fmtInt(v)} ${t(state.lang, 'unit.score')}`,
        sub: `${fmtInt(sub === null ? 0 : sub)} ${t(state.lang, 'unit.floor')}`,
      };
    case 'onlineD':
    case 'onlineW':
    case 'online':
      return { main: formatDuration(v), sub: '' };
    case 'power':
    default:
      return { main: v === null ? '—' : fmtInt(v), sub: '' };
  }
}

function rowJobParts(row) {
  const safeRow = row && typeof row === 'object' ? row : {};
  const baseKey = safeRow.job;
  const base = baseKey ? jobLabel(state.lang, baseKey, safeRow.g) : '—';
  const promoKey = safeRow.promotion;
  const promo = promoKey && promoKey !== baseKey ? jobLabel(state.lang, promoKey, safeRow.g) : '';
  return {
    base,
    promo,
    full: promo ? `${base} → ${promo}` : base,
  };
}

function jobFilterLabel(key) {
  if (key === 'all') return t(state.lang, 'job.all');
  return jobLabel(state.lang, key);
}

function dataRows(data) {
  return data && Array.isArray(data.rows) ? data.rows.slice(0, MAX_ROWS) : [];
}

function buildControls() {
  const tabsFragment = document.createDocumentFragment();
  for (const cat of CATS) {
    const button = h('button', 'cat-tab');
    button.type = 'button';
    button.id = `tab-${cat}`;
    button.dataset.cat = cat;
    button.setAttribute('role', 'tab');
    button.setAttribute('aria-controls', 'rankPanel');
    tabsFragment.appendChild(button);
    tabButtons.set(cat, button);
  }
  D.catTabs.replaceChildren(tabsFragment);

  const jobFragment = document.createDocumentFragment();
  for (const key of JOB_FILTERS) {
    const option = document.createElement('option');
    option.value = key;
    jobFragment.appendChild(option);
  }
  D.jobSelect.replaceChildren(jobFragment);

  const themeFragment = document.createDocumentFragment();
  for (const theme of THEMES) {
    const option = document.createElement('option');
    option.value = theme;
    themeFragment.appendChild(option);
  }
  D.themeSelect.replaceChildren(themeFragment);
}

function isValidPlayerName(name) {
  if (typeof name !== 'string') return false;
  if (name.length === 0 || name.length > PLAYER_NAME_MAX) return false;
  if (name.trim() === '') return false;
  return !/[\u0000-\u001f\u007f]/.test(name);
}

function readInitialQuery() {
  const url = new URL(window.location.href);
  const rawCat = url.searchParams.get('cat');
  const rawJob = url.searchParams.get('job');
  const rawPlayer = url.searchParams.get('player');
  let changed = false;

  if (rawCat !== null) {
    if (isCat(rawCat)) state.cat = rawCat;
    else {
      url.searchParams.delete('cat');
      changed = true;
    }
  }
  if (rawJob !== null) {
    if (isJobFilter(rawJob)) state.job = rawJob;
    else {
      url.searchParams.delete('job');
      changed = true;
    }
  }
  if (rawPlayer !== null && !isValidPlayerName(rawPlayer)) {
    url.searchParams.delete('player');
    changed = true;
  }

  if (changed) {
    const query = url.searchParams.toString();
    window.history.replaceState(window.history.state, '', `${url.pathname}${query ? `?${query}` : ''}${url.hash}`);
  }
}

function writeUrl() {
  const url = new URL(window.location.href);
  url.searchParams.set('cat', state.cat);
  url.searchParams.set('job', state.job);
  if (state.drawer.open && state.drawer.player) {
    url.searchParams.set('player', state.drawer.player);
  } else {
    url.searchParams.delete('player');
  }
  window.history.replaceState(window.history.state, '', `${url.pathname}?${url.searchParams.toString()}${url.hash}`);
}

function applyTheme() {
  document.documentElement.setAttribute('data-theme', state.theme);
}

function parseRetryAfter(value) {
  if (!value) return 0;
  const raw = String(value).trim();
  if (/^\d+$/.test(raw)) return Math.max(0, Number.parseInt(raw, 10));
  const timestamp = Date.parse(raw);
  if (Number.isFinite(timestamp)) return Math.max(0, Math.ceil((timestamp - Date.now()) / 1000));
  return 0;
}

async function requestRank({ cat, job, signal }) {
  if (!RELAY_BASE) {
    throw Object.assign(new Error('relay_base_missing'), { code: 'relay_base_missing' });
  }
  const qs = new URLSearchParams({ cat, job, limit: '100' });
  const res = await fetch(`${RELAY_BASE}/api/rank?${qs.toString()}`, {
    method: 'GET',
    mode: 'cors',
    credentials: 'omit',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!res.ok) {
    let detail = null;
    try {
      detail = await res.json();
    } catch (_) {
      /* non-JSON error body: keep null */
    }
    const retryAfter = parseRetryAfter(res.headers.get('Retry-After'));
    throw Object.assign(new Error('rank_request_failed'), {
      status: res.status,
      detail,
      retryAfter,
    });
  }

  let data;
  try {
    data = await res.json();
  } catch (cause) {
    throw Object.assign(new Error('bad_rank_json'), { code: 'bad_rank_json', cause });
  }
  if (!data || !Array.isArray(data.rows) || !Array.isArray(data.jobs)) {
    throw Object.assign(new Error('bad_rank_shape'), { code: 'bad_rank_shape' });
  }
  return data;
}

function inspectPayloadKind(data) {
  if (!isPlainObject(data)) return 'invalid';
  if (
    typeof data.name === 'string'
    && data.name !== ''
    && isPlainObject(data.look)
    && isPlainObject(data.p)
  ) {
    return 'full';
  }
  const hasDetailKeys = Object.prototype.hasOwnProperty.call(data, 'name')
    || Object.prototype.hasOwnProperty.call(data, 'look')
    || Object.prototype.hasOwnProperty.call(data, 'p');
  if (data.ok === true && !hasDetailKeys) return 'empty';
  return 'invalid';
}

async function requestInspect(name, { signal } = {}) {
  if (!isValidPlayerName(name)) {
    throw Object.assign(new Error('invalid_name'), { code: 'invalid_name' });
  }
  if (!RELAY_BASE) {
    throw Object.assign(new Error('relay_base_missing'), { code: 'relay_base_missing' });
  }
  const qs = new URLSearchParams({ name });
  const res = await fetch(`${RELAY_BASE}/api/inspect?${qs.toString()}`, {
    method: 'GET',
    mode: 'cors',
    credentials: 'omit',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
    signal,
  });

  if (!res.ok) {
    let detail = null;
    try {
      detail = await res.json();
    } catch (_) {
      /* non-JSON error body: keep null */
    }
    const retryAfter = parseRetryAfter(res.headers.get('Retry-After'));
    throw Object.assign(new Error('inspect_request_failed'), {
      status: res.status,
      detail,
      retryAfter,
    });
  }

  let data;
  try {
    data = await res.json();
  } catch (cause) {
    throw Object.assign(new Error('bad_inspect_json'), { code: 'bad_inspect_json', cause });
  }
  const kind = inspectPayloadKind(data);
  if (kind === 'invalid') {
    throw Object.assign(new Error('bad_inspect_shape'), { code: 'bad_inspect_shape' });
  }
  return { kind, data };
}

function parseSnapshotTime(value) {
  if (typeof value === 'string') {
    const parsed = Date.parse(value);
    return Number.isFinite(parsed) ? parsed : NaN;
  }
  return toMillis(value);
}

function snapshotForPlayer(snapshot, name) {
  if (!isPlainObject(snapshot) || !isPlainObject(snapshot.players)) return null;
  if (!Object.prototype.hasOwnProperty.call(snapshot.players, name)) return null;
  const entry = snapshot.players[name];
  if (!isPlainObject(entry) || entry.name !== name) return null;
  if (!isPlainObject(entry.look) || !isPlainObject(entry.p)) return null;
  const capturedAt = parseSnapshotTime(entry.capturedAt);
  if (!Number.isFinite(capturedAt) || capturedAt <= 0) return null;
  return {
    data: { name: entry.name, look: entry.look, p: entry.p },
    capturedAt,
  };
}

async function requestSnapshot({ signal } = {}) {
  const url = new URL('data/profiles.json', document.baseURI);
  url.searchParams.set('_', String(Date.now()));
  const res = await fetch(url.href, {
    method: 'GET',
    mode: 'cors',
    credentials: 'omit',
    cache: 'no-store',
    headers: { Accept: 'application/json' },
    signal,
  });
  if (!res.ok) {
    throw Object.assign(new Error('snapshot_request_failed'), {
      status: res.status,
      code: 'snapshot_request_failed',
    });
  }
  let data;
  try {
    data = await res.json();
  } catch (cause) {
    throw Object.assign(new Error('bad_snapshot_json'), { code: 'bad_snapshot_json', cause });
  }
  if (!isPlainObject(data) || !isPlainObject(data.players)) {
    throw Object.assign(new Error('bad_snapshot_shape'), { code: 'bad_snapshot_shape' });
  }
  return data;
}

async function loadSnapshot({ force = false, signal } = {}) {
  if (!force && snapshotCache && snapshotCache.expiresAt > Date.now()) {
    return snapshotCache.data;
  }
  const data = await requestSnapshot({ signal });
  const now = Date.now();
  snapshotCache = { data, fetchedAt: now, expiresAt: now + INSPECT_CACHE_MS };
  return data;
}

function errorMessage(err) {
  if (err && err.status === 429) return rateLimitMessage(err);
  if (err && err.code === 'timeout') return t(state.lang, 'state.timeout');
  return t(state.lang, 'state.error');
}

function rateLimitMessage(err) {
  const seconds = err && Number.isFinite(Number(err.retryAfter)) ? Math.floor(Number(err.retryAfter)) : 0;
  return seconds > 0
    ? t(state.lang, 'state.rateLimitedWithWait', { seconds })
    : t(state.lang, 'state.rateLimited');
}

function setStatusDot(kind) {
  D.statusDot.classList.remove('is-fresh', 'is-stale', 'is-loading', 'is-error');
  if (kind) D.statusDot.classList.add(`is-${kind}`);
}

function freshnessMode() {
  if (!state.data) return null;
  if (state.loading) return 'loading';
  if (state.notice) return 'stale';
  const at = toMillis(state.data.at);
  if (!Number.isFinite(at)) return 'stale';
  const nowRaw = toMillis(state.data.now);
  const now = Number.isFinite(nowRaw) ? nowRaw : at;
  return now - at <= FRESH_WINDOW_MS ? 'fresh' : 'stale';
}

function renderStaticText() {
  const lang = state.lang;
  document.documentElement.lang = lang;
  document.title = `${t(lang, 'brand.name')} · ${t(lang, 'hero.title')}`;

  D.brandLink.setAttribute('aria-label', t(lang, 'brand.name'));
  D.brandName.textContent = t(lang, 'brand.name');
  D.brandSub.textContent = t(lang, 'brand.sub');
  D.boardLink.textContent = t(lang, 'nav.board');
  D.wikiLink.textContent = t(lang, 'nav.wiki');

  D.skipLink.textContent = t(lang, 'a11y.skip');

  D.langGroup.setAttribute('aria-label', t(lang, 'label.language'));
  D.langHansFull.textContent = t(lang, 'lang.hans.full');
  D.langHansShort.textContent = t(lang, 'lang.hans.short');
  D.langHantFull.textContent = t(lang, 'lang.hant.full');
  D.langHantShort.textContent = t(lang, 'lang.hant.short');
  D.langHans.setAttribute('aria-label', t(lang, 'lang.hans.full'));
  D.langHant.setAttribute('aria-label', t(lang, 'lang.hant.full'));
  D.langHans.setAttribute('aria-pressed', state.lang === 'zh-Hans' ? 'true' : 'false');
  D.langHant.setAttribute('aria-pressed', state.lang === 'zh-Hant' ? 'true' : 'false');

  D.themeLabel.textContent = t(lang, 'label.theme');
  D.themeSelect.setAttribute('aria-label', t(lang, 'label.theme'));
  for (const option of D.themeSelect.options) option.textContent = t(lang, `theme.${option.value}`);
  D.themeSelect.value = state.theme;

  D.heroTitle.textContent = t(lang, 'hero.title');
  D.heroEyebrow.textContent = t(lang, 'hero.eyebrow');
  D.heroLede.textContent = t(lang, 'hero.lede');

  D.metaTimeLabel.textContent = t(lang, 'meta.dataTime');
  D.boardHeading.textContent = t(lang, 'board.heading');
  D.catTabs.setAttribute('aria-label', t(lang, 'label.categoryTabs'));
  D.jobLabel.textContent = t(lang, 'label.jobFilter');
  D.footerSource.textContent = t(lang, 'footer.source');

  D.thRank.textContent = t(lang, 'col.rank');
  D.thPlayer.textContent = t(lang, 'col.player');
  D.thJob.textContent = t(lang, 'col.job');
  D.thValue.textContent = t(lang, 'col.value');
  D.thExtra.textContent = t(lang, 'col.extra');

  const version = D.metaVersion ? D.metaVersion.getAttribute('content') : '';
  const hasVersion = Boolean(version) && /^[0-9a-f]{10}$/i.test(version);
  D.buildVersion.textContent = hasVersion ? `${t(lang, 'footer.version')} ${version}` : '';
  D.buildVersion.hidden = !hasVersion;
}

function renderControls() {
  const lang = state.lang;
  for (const cat of CATS) {
    const button = tabButtons.get(cat);
    if (!button) continue;
    button.textContent = catLabel(lang, cat);
    const selected = cat === state.cat;
    button.setAttribute('aria-selected', selected ? 'true' : 'false');
    button.tabIndex = selected ? 0 : -1;
  }

  for (const option of D.jobSelect.options) option.textContent = jobFilterLabel(option.value);
  D.jobSelect.value = state.job;

  D.catDesc.textContent = catDesc(lang, state.cat);
  D.rankPanel.setAttribute('aria-labelledby', `tab-${state.cat}`);
}

function renderRefreshButton() {
  D.refreshBtn.disabled = state.loading;
  D.refreshBtn.classList.toggle('is-spinning', state.loading);
  D.refreshLabel.textContent = t(state.lang, state.loading ? 'action.refreshing' : 'action.refresh');
}

function renderMeta() {
  const lang = state.lang;
  D.metaTimeLabel.textContent = t(lang, 'meta.dataTime');

  if (!state.data) {
    D.dataTime.textContent = '—';
    D.dataTime.removeAttribute('datetime');
    D.totalText.textContent = '';
    if (state.loading) {
      D.freshnessText.textContent = t(lang, 'meta.refreshing');
      setStatusDot('loading');
    } else if (state.error) {
      D.freshnessText.textContent = '';
      setStatusDot('error');
    } else {
      D.freshnessText.textContent = '';
      setStatusDot(null);
    }
    return;
  }

  const atMs = toMillis(state.data.at);
  const timeText = formatTimestamp(atMs);
  D.dataTime.textContent = timeText;
  if (Number.isFinite(atMs) && atMs > 0) {
    D.dataTime.setAttribute('datetime', new Date(atMs).toISOString());
  } else {
    D.dataTime.removeAttribute('datetime');
  }

  const total = toFiniteNumber(state.data.total);
  D.totalText.textContent = total === null ? '' : t(lang, 'meta.total', { total: fmtInt(total) });

  const mode = freshnessMode();
  if (mode === 'loading') {
    D.freshnessText.textContent = t(lang, 'meta.refreshing');
    setStatusDot('loading');
  } else if (mode === 'stale') {
    D.freshnessText.textContent = t(lang, 'meta.stale');
    setStatusDot('stale');
  } else {
    D.freshnessText.textContent = t(lang, 'meta.justUpdated');
    setStatusDot('fresh');
  }
}

function renderFootNotes() {
  if (!state.data) {
    D.capNote.textContent = '';
    D.shownNote.textContent = '';
    return;
  }
  const rows = dataRows(state.data);
  const total = toFiniteNumber(state.data.total);
  if (total !== null && total > rows.length) {
    D.capNote.textContent = t(state.lang, 'meta.cap', { total: fmtInt(total) });
  } else {
    D.capNote.textContent = '';
  }
  D.shownNote.textContent = t(state.lang, 'meta.shown', { n: fmtInt(rows.length) });
}

function buildDataRow(row, index) {
  const safeRow = row && typeof row === 'object' ? row : {};
  const tr = h('tr', 'data-row');

  const rankValue = toFiniteNumber(safeRow.rank);
  const rankText = rankValue === null ? '—' : String(Math.trunc(rankValue));
  const rankCell = h('td', 'c-rank');
  rankCell.appendChild(h('span', 'rank-num', rankText));
  tr.appendChild(rankCell);
  if (rankValue !== null && rankValue >= 1 && rankValue <= 3) tr.classList.add('is-top');

  const rawName = safeRow.name === null || safeRow.name === undefined || safeRow.name === ''
    ? ''
    : String(safeRow.name);
  const name = rawName || '—';
  const job = rowJobParts(safeRow);

  const playerCell = h('td', 'c-player');
  if (rawName && isValidPlayerName(rawName)) {
    tr.dataset.player = rawName;
    const openButton = h('button', 'player-open');
    openButton.type = 'button';
    openButton.dataset.player = rawName;
    openButton.setAttribute('aria-haspopup', 'dialog');
    openButton.setAttribute('aria-label', t(state.lang, 'drawer.openLabel', { name: rawName }));
    openButton.title = rawName;
    const nameLabel = h('span', 'player-name', rawName);
    nameLabel.title = rawName;
    openButton.appendChild(nameLabel);
    playerCell.appendChild(openButton);
  } else {
    const nameSpan = h('span', 'player-name', name);
    nameSpan.title = name;
    playerCell.appendChild(nameSpan);
  }
  const mobileJob = h('span', 'player-job-mobile', job.full);
  mobileJob.title = job.full;
  playerCell.appendChild(mobileJob);
  tr.appendChild(playerCell);

  const jobCell = h('td', 'c-job');
  const jobMain = h('span', 'job-main', job.base);
  jobMain.title = job.base;
  jobCell.appendChild(jobMain);
  if (job.promo) {
    const jobPromo = h('span', 'job-promo', `→ ${job.promo}`);
    jobPromo.title = `→ ${job.promo}`;
    jobCell.appendChild(jobPromo);
  }
  tr.appendChild(jobCell);

  const value = formatRowValue(state.cat, safeRow, state.data);
  const valueCell = h('td', 'c-value');
  const valueMain = h('span', 'v-main', value.main);
  valueCell.appendChild(valueMain);
  if (value.sub) valueCell.appendChild(h('span', 'v-sub-mobile', value.sub));
  tr.appendChild(valueCell);

  const extraCell = h('td', 'c-extra');
  if (value.sub) extraCell.appendChild(h('span', 'extra-value', value.sub));
  tr.appendChild(extraCell);

  tr.dataset.index = String(index);
  return tr;
}

function renderSkeleton() {
  const fragment = document.createDocumentFragment();
  for (let i = 0; i < SKELETON_ROWS; i += 1) {
    const tr = h('tr', 'skeleton-row');
    tr.setAttribute('aria-hidden', 'true');
    const rankCell = h('td', 'c-rank');
    rankCell.appendChild(h('span', 'sk w18'));
    const playerCell = h('td', 'c-player');
    playerCell.appendChild(h('span', 'sk w56'));
    const jobCell = h('td', 'c-job');
    jobCell.appendChild(h('span', 'sk w72'));
    const valueCell = h('td', 'c-value');
    valueCell.appendChild(h('span', 'sk w42 right'));
    const extraCell = h('td', 'c-extra');
    extraCell.appendChild(h('span', 'sk w56 right'));
    tr.append(rankCell, playerCell, jobCell, valueCell, extraCell);
    fragment.appendChild(tr);
  }
  D.rankBody.replaceChildren(fragment);
}

function renderTable() {
  D.rankTable.setAttribute('aria-busy', state.loading ? 'true' : 'false');

  if (!state.data) {
    D.rankBody.replaceChildren();
    D.tableCaption.textContent = t(state.lang, 'board.heading');
    if (state.loading) renderSkeleton();
    return;
  }

  const rows = dataRows(state.data);
  D.tableCaption.textContent = t(state.lang, 'table.caption', {
    cat: catLabel(state.lang, state.cat),
    job: jobFilterLabel(state.job),
    count: fmtInt(rows.length),
  });

  const fragment = document.createDocumentFragment();
  rows.forEach((row, index) => fragment.appendChild(buildDataRow(row, index)));
  D.rankBody.replaceChildren(fragment);
}

function renderStatePanel() {
  D.statePanel.replaceChildren();

  if (!state.data && state.loading) {
    D.statePanel.hidden = true;
    return;
  }

  if (!state.data && state.error) {
    D.statePanel.hidden = false;
    D.statePanel.appendChild(h('p', 'state-text', errorMessage(state.error)));
    const retry = h('button', 'retry-btn', t(state.lang, 'action.retry'));
    retry.type = 'button';
    retry.addEventListener('click', () => loadRank('retry'));
    D.statePanel.appendChild(retry);
    return;
  }

  if (state.data) {
    const rows = dataRows(state.data);
    if (rows.length === 0) {
      D.statePanel.hidden = false;
      D.statePanel.appendChild(h('p', 'state-text', t(state.lang, 'state.empty')));
      return;
    }
    D.statePanel.hidden = true;
    return;
  }

  D.statePanel.hidden = true;
}

function renderNotice() {
  D.notice.replaceChildren();
  if (!state.notice) {
    D.notice.hidden = true;
    return;
  }

  const err = state.notice.error;
  let message;
  if (err && err.status === 429) {
    message = `${rateLimitMessage(err)} · ${t(state.lang, 'state.refreshFailed')}`;
  } else if (err && err.code === 'timeout') {
    message = `${t(state.lang, 'state.timeout')} · ${t(state.lang, 'state.refreshFailed')}`;
  } else {
    message = t(state.lang, 'state.refreshFailed');
  }
  const atText = state.data ? formatTimestamp(toMillis(state.data.at)) : '—';
  if (atText !== '—') message = `${message} (${atText})`;

  D.notice.hidden = false;
  D.notice.appendChild(h('span', 'notice-text', message));
  const retry = h('button', 'notice-btn', t(state.lang, 'action.retry'));
  retry.type = 'button';
  retry.addEventListener('click', () => loadRank('retry'));
  D.notice.appendChild(retry);
}

/* Player detail drawer */

const KNOWN_P_KEYS = new Set([
  'level', 'jobLevel', 'gs', 'reb', 'job', 'promotion', 'createdAt', 'exp', 'jobExp',
  'spec', 'specs', 'jobLvOf', 'talents', 'skills', 'stats', 'gear', 'record', 'pet', 'cos',
]);
const KNOWN_LOOK_KEYS = new Set(['gender', 'hair', 'hairColor', 'cloth', 'job', 'promotion', 'pet']);
const KNOWN_GEAR_KEYS = new Set([
  'slot', 'itemId', 'cards', 'quality', 'refine', 'star', 'affixes', 'ilvl', 'tier',
]);
const KNOWN_RECORD_KEYS = new Set([
  'stage', 'bestLevel', 'bestTime', 'bestKills', 'totalKills', 'runs', 'wins', 'mvps', 'mvpsDefeated',
]);
const KNOWN_PET_KEYS = new Set(['id', 'acc']);
const KNOWN_COS_KEYS = new Set(['head_top', 'head_mid', 'head_low']);
const KNOWN_ROOT_KEYS = new Set(['name', 'look', 'p']);
const STAT_ORDER = [
  'str', 'agi', 'vit', 'int', 'dex', 'luk',
  'hp', 'sp', 'atk', 'matk', 'def', 'mdef', 'hit', 'flee', 'crit', 'aspd',
];

function fieldLabel(key) {
  const dictKey = `field.${key}`;
  return hasKey(state.lang, dictKey) ? t(state.lang, dictKey) : String(key);
}

function slotLabel(key) {
  const dictKey = `slot.${key}`;
  return hasKey(state.lang, dictKey) ? t(state.lang, dictKey) : String(key);
}

function statLabel(key) {
  const dictKey = `stat.${key}`;
  return hasKey(state.lang, dictKey) ? t(state.lang, dictKey) : String(key);
}

function appendRawValue(parent, value, depth = 0) {
  const lang = state.lang;
  if (value === null) {
    parent.appendChild(h('span', 'field-empty', t(lang, 'field.none')));
    return;
  }
  if (Array.isArray(value)) {
    if (value.length === 0) {
      parent.appendChild(h('span', 'field-empty', t(lang, 'field.empty')));
      return;
    }
    const simple = value.every((item) => (
      item === null || ['string', 'number', 'boolean'].includes(typeof item)
    ));
    if (simple) {
      const ul = h('ul', 'pill-list');
      for (const item of value) {
        const li = h('li', 'pill');
        if (item === null) li.textContent = t(lang, 'field.none');
        else if (typeof item === 'boolean') li.textContent = item ? t(lang, 'boolean.yes') : t(lang, 'boolean.no');
        else li.textContent = String(item);
        ul.appendChild(li);
      }
      parent.appendChild(ul);
      return;
    }
    const ul = h('ul', 'raw-list');
    for (const item of value) {
      const li = h('li');
      appendRawValue(li, item, depth + 1);
      ul.appendChild(li);
    }
    parent.appendChild(ul);
    return;
  }
  if (typeof value === 'object') {
    const entries = Object.entries(value);
    if (entries.length === 0) {
      parent.appendChild(h('span', 'field-empty', t(lang, 'field.empty')));
      return;
    }
    if (depth >= 6) {
      parent.appendChild(h('span', 'raw-text', JSON.stringify(value)));
      return;
    }
    const dl = h('dl', 'raw-kv');
    for (const [key, val] of entries) {
      const row = h('div', 'raw-row');
      row.appendChild(h('dt', 'raw-key', key));
      const dd = h('dd', 'raw-val');
      appendRawValue(dd, val, depth + 1);
      row.appendChild(dd);
      dl.appendChild(row);
    }
    parent.appendChild(dl);
    return;
  }
  if (typeof value === 'boolean') {
    parent.appendChild(h('span', 'raw-text', value ? t(lang, 'boolean.yes') : t(lang, 'boolean.no')));
    return;
  }
  parent.appendChild(h('span', 'raw-text', String(value)));
}

function rawNode(value) {
  const wrap = h('span', 'raw-node');
  appendRawValue(wrap, value, 0);
  return wrap;
}

function appendScalarValue(dd, value) {
  if (dd.childNodes.length > 0) dd.replaceChildren();
  if (typeof value === 'number' && Number.isFinite(value)) {
    dd.classList.add('is-number');
    dd.textContent = Number.isInteger(value) ? numberFormatter.format(value) : String(value);
    return;
  }
  if (typeof value === 'boolean') {
    dd.textContent = value ? t(state.lang, 'boolean.yes') : t(state.lang, 'boolean.no');
    return;
  }
  if (typeof value === 'string') {
    dd.textContent = value;
    return;
  }
  if (value === null || value === undefined) {
    dd.classList.add('is-missing');
    dd.textContent = t(state.lang, 'field.missing');
    return;
  }
  appendRawValue(dd, value, 0);
}

function appendFieldRow(dl, label, value, {
  present = true,
  numeric = false,
  emphasis = false,
  formatter = null,
} = {}) {
  const row = h('div', 'kv-row');
  row.appendChild(h('dt', 'kv-key', label));
  const dd = h('dd', `kv-value${numeric ? ' is-number' : ''}${emphasis ? ' is-emphasized' : ''}`);
  if (!present) {
    dd.classList.add('is-missing');
    dd.textContent = t(state.lang, 'field.missing');
  } else if (formatter) {
    formatter(dd, value);
  } else {
    appendScalarValue(dd, value);
  }
  row.appendChild(dd);
  dl.appendChild(row);
  return dd;
}

function appendKnownOrMissing(dl, label, obj, key, options = {}) {
  const present = fieldPresent(obj, key);
  return appendFieldRow(dl, label, present ? obj[key] : null, Object.assign({ present }, options));
}

function extrasOf(obj, knownSet) {
  if (!isPlainObject(obj)) return {};
  const out = {};
  for (const key of Object.keys(obj).sort()) {
    if (!knownSet.has(key)) out[key] = obj[key];
  }
  return out;
}

function appendExtraRows(dl, obj, knownSet) {
  const extras = extrasOf(obj, knownSet);
  for (const [key, value] of Object.entries(extras)) {
    appendFieldRow(dl, key, value);
  }
}

function appendDetails(parent, summaryText, value) {
  const details = h('details', 'drawer-extra');
  details.appendChild(h('summary', '', summaryText));
  const body = h('div', 'raw-node');
  appendRawValue(body, value, 0);
  details.appendChild(body);
  parent.appendChild(details);
  return details;
}

function makeDrawerSection(id) {
  const section = h('section', 'drawer-section');
  section.dataset.section = id;
  const title = h('h3', 'drawer-section-title', t(state.lang, `drawer.tab.${id}`));
  title.id = `drawer-sec-${id}`;
  section.setAttribute('aria-labelledby', title.id);
  const head = h('div', 'drawer-section-head');
  head.appendChild(title);
  section.appendChild(head);
  return section;
}

function appendSectionMeta(section, text) {
  const head = section.querySelector('.drawer-section-head');
  if (head && text) head.appendChild(h('span', 'drawer-section-meta', text));
}

function formatJobValue(dd, value, gender) {
  if (typeof value === 'string' || typeof value === 'number') {
    dd.textContent = jobLabel(state.lang, String(value), gender);
    return;
  }
  appendRawValue(dd, value, 0);
}

function formatGenderValue(dd, value) {
  if (value === 'm' || value === 'M') {
    dd.textContent = t(state.lang, 'gender.m');
    return;
  }
  if (value === 'f' || value === 'F') {
    dd.textContent = t(state.lang, 'gender.f');
    return;
  }
  appendScalarValue(dd, value);
}

function formatCosValue(dd, value) {
  if (value === 0 || value === '0') {
    dd.textContent = t(state.lang, 'field.none');
    return;
  }
  if (typeof value === 'number' && Number.isFinite(value)) {
    dd.classList.add('is-number');
    dd.textContent = `#${numberFormatter.format(value)}`;
    return;
  }
  appendScalarValue(dd, value);
}

function formatCardsValue(dd, value) {
  const lang = state.lang;
  if (!Array.isArray(value)) {
    appendScalarValue(dd, value);
    return;
  }
  const cards = value.filter((item) => item !== null && item !== undefined && item !== '');
  if (cards.length === 0) {
    dd.appendChild(h('span', 'field-empty', t(lang, 'field.empty')));
    return;
  }
  const ul = h('ul', 'pill-list');
  for (const card of cards) {
    const li = h('li', 'pill');
    if (typeof card === 'number' && Number.isFinite(card)) li.textContent = `#${numberFormatter.format(card)}`;
    else if (typeof card === 'string') li.textContent = card;
    else appendRawValue(li, card, 0);
    ul.appendChild(li);
  }
  dd.appendChild(ul);
}

function formatTalentsValue(dd, value) {
  const lang = state.lang;
  if (!isPlainObject(value)) {
    appendRawValue(dd, value, 0);
    return;
  }
  const entries = Object.entries(value);
  if (entries.length === 0) {
    dd.appendChild(h('span', 'field-empty', t(lang, 'field.empty')));
    return;
  }
  const dl = h('dl', 'raw-kv');
  for (const [id, rank] of entries) {
    const row = h('div', 'raw-row');
    row.appendChild(h('dt', 'raw-key', id));
    const val = h('dd', 'raw-val');
    if (typeof rank === 'number' || typeof rank === 'string') {
      val.textContent = t(lang, 'talent.rank', { rank: String(rank) });
    } else {
      appendRawValue(val, rank, 0);
    }
    row.appendChild(val);
    dl.appendChild(row);
  }
  dd.appendChild(dl);
}

function buildOverviewSection(raw) {
  const p = raw.p;
  const look = raw.look;
  const gender = look.gender;
  const section = makeDrawerSection('overview');
  const dl = h('dl', 'kv-list');
  appendKnownOrMissing(dl, fieldLabel('name'), raw, 'name');
  appendKnownOrMissing(dl, fieldLabel('level'), p, 'level', { emphasis: true });
  appendKnownOrMissing(dl, fieldLabel('jobLevel'), p, 'jobLevel', { emphasis: true });
  appendKnownOrMissing(dl, fieldLabel('gs'), p, 'gs', { emphasis: true });
  appendKnownOrMissing(dl, fieldLabel('reb'), p, 'reb', { emphasis: true });

  const jobPresent = fieldPresent(p, 'job') || fieldPresent(look, 'job');
  const jobValue = fieldPresent(p, 'job') ? p.job : (fieldPresent(look, 'job') ? look.job : null);
  appendFieldRow(dl, fieldLabel('job'), jobValue, {
    present: jobPresent,
    formatter: (dd, value) => formatJobValue(dd, value, gender),
  });

  const promoPresent = fieldPresent(p, 'promotion') || fieldPresent(look, 'promotion');
  const promoValue = fieldPresent(p, 'promotion') ? p.promotion : (fieldPresent(look, 'promotion') ? look.promotion : null);
  appendFieldRow(dl, fieldLabel('promotion'), promoValue, {
    present: promoPresent,
    formatter: (dd, value) => formatJobValue(dd, value, gender),
  });

  appendKnownOrMissing(dl, fieldLabel('createdAt'), p, 'createdAt');
  appendKnownOrMissing(dl, fieldLabel('exp'), p, 'exp');
  appendKnownOrMissing(dl, fieldLabel('jobExp'), p, 'jobExp');
  section.appendChild(dl);

  const pExtras = extrasOf(p, KNOWN_P_KEYS);
  if (Object.keys(pExtras).length > 0) {
    appendDetails(section, t(state.lang, 'field.unknown'), pExtras);
  }
  const rootExtras = extrasOf(raw, KNOWN_ROOT_KEYS);
  if (Object.keys(rootExtras).length > 0) {
    appendDetails(section, t(state.lang, 'field.unknown'), rootExtras);
  }
  return section;
}

const GEAR_SLOT_ORDER = [
  'head_top', 'head_mid', 'head_low', 'armor', 'garment', 'weapon', 'shield', 'shoes', 'acc1', 'acc2',
];
const GEAR_BASE_ORDER = ['atk', 'matk', 'def', 'wlv', 'elv'];
const GEAR_PERCENT_STATS = new Set(['cd', 'crit', 'flee', 'area', 'spd', 'pierce', 'skill']);
const gearLookup = {
  version: null,
  status: 'idle',
  data: null,
  error: null,
  promise: null,
};

function gearBuildVersion() {
  return D.metaVersion && D.metaVersion.content ? D.metaVersion.content : 'dev';
}

function gearLookupReady() {
  return gearLookup.version === gearBuildVersion() && gearLookup.status === 'ready' && isPlainObject(gearLookup.data)
    ? gearLookup.data
    : null;
}

function ensureGearLookup() {
  const version = gearBuildVersion();
  if (gearLookup.version === version && gearLookup.status === 'ready' && gearLookup.data) {
    return Promise.resolve(gearLookup.data);
  }
  if (gearLookup.version === version && gearLookup.status === 'loading' && gearLookup.promise) {
    return gearLookup.promise;
  }
  gearLookup.version = version;
  gearLookup.status = 'loading';
  gearLookup.error = null;
  gearLookup.data = null;
  const url = `./data/wiki/gear-lookup.json?v=${encodeURIComponent(version)}`;
  gearLookup.promise = fetch(url, { cache: 'no-store' })
    .then((response) => {
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      return response.json();
    })
    .then((data) => {
      if (!isPlainObject(data) || !isPlainObject(data.equipment) || !isPlainObject(data.cards) || !isPlainObject(data.skills)) {
        throw new Error('invalid gear lookup');
      }
      if (gearLookup.version === version) {
        gearLookup.status = 'ready';
        gearLookup.data = data;
        gearLookup.promise = null;
      }
      return data;
    })
    .catch((error) => {
      if (gearLookup.version === version) {
        gearLookup.status = 'error';
        gearLookup.error = error;
        gearLookup.data = null;
        gearLookup.promise = null;
      }
      throw error;
    });
  return gearLookup.promise;
}

function loadGearLookupForDrawer() {
  const d = state.drawer;
  if (!d.open || d.kind !== 'full' || !isPlainObject(d.data)) return;
  const version = gearBuildVersion();
  if (gearLookup.version === version && (gearLookup.status === 'ready' || gearLookup.status === 'error')) return;
  const player = d.player;
  ensureGearLookup().then(() => {
    if (!state.drawer.open || state.drawer.player !== player || state.drawer.kind !== 'full') return;
    updateGearSectionInPlace();
  }).catch(() => {
    if (!state.drawer.open || state.drawer.player !== player || state.drawer.kind !== 'full') return;
    updateGearSectionInPlace();
  });
}

function updateGearSectionInPlace() {
  const d = state.drawer;
  if (!D.drawerBody || !d.open || d.kind !== 'full' || !isPlainObject(d.data) || !isPlainObject(d.data.p)) return;
  const old = D.drawerBody.querySelector('[data-section="gear"]');
  if (!old) return;
  const active = document.activeElement;
  const focusSlot = active && old.contains(active) && active.dataset ? active.dataset.gearSlot : null;
  const fresh = buildGearSection(d.data.p);
  old.replaceWith(fresh);
  if (focusSlot) {
    for (const button of fresh.querySelectorAll('.gear-slot-card')) {
      if (button.dataset.gearSlot === focusSlot) {
        button.focus({ preventScroll: true });
        break;
      }
    }
  }
}

function retryGearLookup() {
  gearLookup.version = null;
  gearLookup.status = 'idle';
  gearLookup.error = null;
  gearLookup.data = null;
  gearLookup.promise = null;
  updateGearSectionInPlace();
  loadGearLookupForDrawer();
}

function gearHasChinese(text) {
  return typeof text === 'string' && /[\u3400-\u9fff]/.test(text);
}

function gearName(record) {
  if (!isPlainObject(record)) return '';
  if (state.lang === 'zh-Hant') return record.name || record.nameS || record.en || '';
  return record.nameS || record.name || record.en || '';
}

function gearQualityName(value) {
  if (value === null || value === undefined || value === '') return t(state.lang, 'field.missing');
  const key = `gear.quality.${String(value)}`;
  return hasKey(state.lang, key) ? t(state.lang, key) : String(value);
}

function gearPercent(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  return `${Math.round(n * 10000) / 100}%`;
}

function gearNumber(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return String(value);
  return Number.isInteger(n) ? numberFormatter.format(n) : String(Math.round(n * 100) / 100);
}

function appendGearAffixes(parent, entry, lookup) {
  const lang = state.lang;
  if (!fieldPresent(entry, 'affixes')) {
    parent.appendChild(h('p', 'field-missing', t(lang, 'field.missing')));
    return;
  }
  if (!Array.isArray(entry.affixes)) {
    parent.appendChild(rawNode(entry.affixes));
    return;
  }
  if (entry.affixes.length === 0) {
    parent.appendChild(h('p', 'field-empty', t(lang, 'field.empty')));
    return;
  }
  const ul = h('ul', 'gear-affix-list');
  for (const affix of entry.affixes) {
    const li = h('li', 'gear-affix');
    if (!isPlainObject(affix) || !fieldPresent(affix, 'stat')) {
      li.appendChild(rawNode(affix));
      ul.appendChild(li);
      continue;
    }
    const stat = String(affix.stat);
    let label;
    if (stat === 'skill' && affix.skill) {
      const skill = lookup && lookup.skills ? lookup.skills[String(affix.skill)] : null;
      const skillName = skill ? gearName(skill) : String(affix.skill);
      label = t(lang, 'gear.affix.skillNamed', { skill: skillName });
    } else if (hasKey(lang, `stat.${stat}`)) {
      label = statLabel(stat);
    } else if (hasKey(lang, `gear.stat.${stat}`)) {
      label = t(lang, `gear.stat.${stat}`);
    } else {
      label = stat;
    }
    li.appendChild(h('span', 'gear-affix-label', label));
    const value = Number(affix.value);
    if (Number.isFinite(value)) {
      const text = GEAR_PERCENT_STATS.has(stat) ? `+${gearPercent(value)}` : `+${gearNumber(value)}`;
      li.appendChild(h('span', 'gear-affix-value', text));
    } else {
      li.appendChild(document.createTextNode(': '));
      li.appendChild(rawNode(affix.value));
    }
    ul.appendChild(li);
  }
  parent.appendChild(ul);
}

function appendGearCards(parent, entry, lookup) {
  const lang = state.lang;
  if (!fieldPresent(entry, 'cards')) {
    parent.appendChild(h('p', 'field-missing', t(lang, 'field.missing')));
    return;
  }
  if (!Array.isArray(entry.cards)) {
    parent.appendChild(rawNode(entry.cards));
    return;
  }
  const cards = entry.cards.filter((item) => item !== null && item !== undefined && item !== '');
  if (cards.length === 0) {
    parent.appendChild(h('p', 'field-empty', t(lang, 'field.empty')));
    return;
  }
  const ul = h('ul', 'gear-card-list');
  for (const card of cards) {
    const li = h('li', 'gear-card');
    let base = null;
    if (typeof card === 'number' || (typeof card === 'string' && /^\d+$/.test(card))) {
      const number = Number(card);
      if (Number.isFinite(number) && number > 0) base = String(number % 10000);
    }
    const record = base && lookup && lookup.cards ? lookup.cards[base] : null;
    if (record) {
      const thumb = record.thumb || record.image;
      if (thumb) {
        const img = document.createElement('img');
        img.className = 'gear-card-thumb';
        img.src = `./data/wiki/${thumb}`;
        img.alt = '';
        img.loading = 'lazy';
        img.decoding = 'async';
        li.appendChild(img);
      }
      const body = h('div', 'gear-card-body');
      const link = h('a', 'gear-card-name', gearName(record));
      link.href = `wiki.html#wiki/cards/${encodeURIComponent(base)}`;
      link.target = '_blank';
      link.rel = 'noopener';
      body.appendChild(link);
      const meta = h('div', 'gear-card-meta');
      meta.appendChild(h('span', 'gear-id', `#${base}`));
      if (!gearHasChinese(record.name) && !gearHasChinese(record.nameS)) {
        meta.appendChild(h('span', 'gear-note', t(lang, 'wiki.notPublished')));
      }
      body.appendChild(meta);
      li.appendChild(body);
    } else {
      li.appendChild(h('span', 'gear-card-name', `#${card}`));
      if (base) li.appendChild(h('span', 'gear-note', t(lang, 'gear.unknown')));
    }
    ul.appendChild(li);
  }
  parent.appendChild(ul);
}

function renderGearDetail(container, entry, lookup) {
  const lang = state.lang;
  container.replaceChildren();
  if (!entry) {
    container.appendChild(h('p', 'gear-hint', t(lang, 'gear.selectHint')));
    return;
  }
  if (!isPlainObject(entry)) {
    container.appendChild(rawNode(entry));
    return;
  }
  const id = fieldPresent(entry, 'itemId') ? String(entry.itemId) : '';
  const item = id && lookup && lookup.equipment ? lookup.equipment[id] || null : null;
  const head = h('div', 'gear-detail-head');
  const icon = h('div', 'gear-detail-icon');
  if (item && item.icon) {
    const img = document.createElement('img');
    img.src = `./data/wiki/${item.icon}`;
    img.alt = '';
    img.loading = 'lazy';
    img.decoding = 'async';
    icon.appendChild(img);
  } else {
    icon.classList.add('is-placeholder');
    icon.textContent = item ? '?' : '—';
  }
  head.appendChild(icon);

  const titles = h('div', 'gear-detail-titles');
  const displayName = item ? gearName(item) : (id ? `#${id}` : t(lang, 'field.missing'));
  titles.appendChild(h('div', 'gear-detail-name', displayName));
  if (item && item.en && item.en !== displayName) titles.appendChild(h('div', 'gear-detail-en', item.en));
  const badges = h('div', 'gear-badges');
  if (id) badges.appendChild(h('span', 'gear-id', `#${id}`));
  if (item && !gearHasChinese(item.name) && !gearHasChinese(item.nameS)) {
    badges.appendChild(h('span', 'gear-note', t(lang, 'wiki.notPublished')));
  }
  if (!item) badges.appendChild(h('span', 'gear-note', t(lang, 'gear.unknown')));
  titles.appendChild(badges);
  if (!item && id) titles.appendChild(h('p', 'gear-hint', t(lang, 'gear.unknownHint')));
  head.appendChild(titles);
  container.appendChild(head);

  const dl = h('dl', 'kv-list');
  appendFieldRow(dl, fieldLabel('slot'), entry.slot, {
    present: fieldPresent(entry, 'slot'),
    formatter: (dd, value) => { dd.textContent = slotLabel(String(value)); },
  });
  for (const key of ['refine', 'quality', 'star', 'ilvl', 'tier']) {
    if (key === 'quality') {
      appendFieldRow(dl, fieldLabel('quality'), entry.quality, {
        present: fieldPresent(entry, 'quality'),
        formatter: (dd, value) => { dd.textContent = gearQualityName(value); },
      });
    } else {
      appendKnownOrMissing(dl, fieldLabel(key), entry, key, { numeric: true });
    }
  }
  container.appendChild(dl);

  const baseBlock = h('div', 'gear-block');
  baseBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.baseStats')));
  const base = item && isPlainObject(item.base) ? item.base : null;
  if (!base || Object.keys(base).length === 0) {
    baseBlock.appendChild(h('p', 'field-empty', t(lang, 'gear.noBaseStats')));
  } else {
    const baseList = h('dl', 'kv-list gear-stat-list');
    const seen = new Set();
    for (const key of GEAR_BASE_ORDER) {
      if (!fieldPresent(base, key)) continue;
      seen.add(key);
      const label = (key === 'wlv' || key === 'elv') ? t(lang, `gear.base.${key}`) : statLabel(key);
      appendFieldRow(baseList, label, base[key], { present: true, numeric: true });
    }
    for (const [key, value] of Object.entries(base)) {
      if (!seen.has(key)) appendFieldRow(baseList, key, value, { present: true });
    }
    baseBlock.appendChild(baseList);
  }
  container.appendChild(baseBlock);

  const affixBlock = h('div', 'gear-block');
  affixBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.affixesTitle')));
  appendGearAffixes(affixBlock, entry, lookup);
  container.appendChild(affixBlock);

  const cardBlock = h('div', 'gear-block');
  cardBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.cardsTitle')));
  appendGearCards(cardBlock, entry, lookup);
  container.appendChild(cardBlock);

  if (item) {
    const desc = state.lang === 'zh-Hant'
      ? (item.desc || item.descS || '')
      : (item.descS || item.desc || '');
    if (desc) {
      const descBlock = h('div', 'gear-block');
      descBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.description')));
      descBlock.appendChild(h('p', 'gear-desc', desc));
      container.appendChild(descBlock);
    }
    if (Array.isArray(item.jobs) && item.jobs.length > 0) {
      const jobsBlock = h('div', 'gear-block');
      jobsBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.jobs')));
      const ul = h('ul', 'pill-list');
      for (const job of item.jobs) ul.appendChild(h('li', 'pill', jobLabel(lang, String(job))));
      jobsBlock.appendChild(ul);
      container.appendChild(jobsBlock);
    }
    if (Array.isArray(item.flags) && item.flags.length > 0) {
      const flagsBlock = h('div', 'gear-block');
      flagsBlock.appendChild(h('h4', 'gear-subtitle', t(lang, 'gear.flags')));
      const ul = h('ul', 'pill-list');
      for (const flag of item.flags) ul.appendChild(h('li', 'pill', String(flag)));
      flagsBlock.appendChild(ul);
      container.appendChild(flagsBlock);
    }
    const link = h('a', 'gear-wiki-link');
    link.appendChild(h('span', 'gear-wiki-label', `${t(lang, 'gear.viewWiki')} `));
    const arrow = h('span', 'gear-wiki-arrow', '↗');
    arrow.setAttribute('aria-hidden', 'true');
    link.appendChild(arrow);
    link.href = `wiki.html#wiki/equipment/${encodeURIComponent(id)}`;
    link.target = '_blank';
    link.rel = 'noopener';
    container.appendChild(link);
  }
  appendDetails(container, t(lang, 'gear.rawFallback'), entry);
}

function buildGearSection(p) {
  const lang = state.lang;
  const section = makeDrawerSection('gear');
  if (!fieldPresent(p, 'gear')) {
    section.appendChild(h('p', 'field-missing', t(lang, 'field.missing')));
    return section;
  }
  if (!Array.isArray(p.gear)) {
    section.appendChild(rawNode(p.gear));
    return section;
  }
  if (p.gear.length === 0) {
    section.appendChild(h('p', 'field-empty', t(lang, 'field.empty')));
    return section;
  }
  appendSectionMeta(section, t(lang, 'gear.count', { n: p.gear.length }));

  const lookup = gearLookupReady();
  const viewer = h('div', 'gear-viewer');
  section.appendChild(viewer);
  if (!lookup) {
    const box = h('div', 'gear-state');
    if (gearLookup.version === gearBuildVersion() && gearLookup.status === 'error') {
      box.appendChild(h('p', 'gear-state-text', t(lang, 'gear.loadError')));
      const retry = h('button', 'retry-btn', t(lang, 'gear.retry'));
      retry.type = 'button';
      retry.addEventListener('click', () => retryGearLookup());
      box.appendChild(retry);
    } else {
      box.appendChild(h('p', 'gear-state-text', t(lang, 'gear.loading')));
    }
    viewer.appendChild(box);
    appendDetails(section, t(lang, 'gear.rawFallback'), p.gear);
    return section;
  }

  const bySlot = new Map();
  const extras = [];
  for (const entry of p.gear) {
    if (!isPlainObject(entry)) {
      extras.push(entry);
      continue;
    }
    const slot = fieldPresent(entry, 'slot') ? String(entry.slot) : '';
    if (GEAR_SLOT_ORDER.includes(slot) && !bySlot.has(slot)) bySlot.set(slot, entry);
    else extras.push(entry);
  }

  let selected = state.drawer.gearSlot;
  if (!selected || !bySlot.has(selected)) selected = GEAR_SLOT_ORDER.find((slot) => bySlot.has(slot)) || null;
  state.drawer.gearSlot = selected;

  const layout = h('div', 'gear-layout');
  const grid = h('div', 'gear-grid');
  grid.setAttribute('role', 'group');
  grid.setAttribute('aria-label', t(lang, 'gear.slots'));
  const detail = h('div', 'gear-detail');

  for (const slot of GEAR_SLOT_ORDER) {
    const entry = bySlot.get(slot) || null;
    const button = h('button', 'gear-slot-card');
    button.type = 'button';
    button.dataset.gearSlot = slot;
    const isSelected = Boolean(entry) && slot === selected;
    button.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
    if (isSelected) button.classList.add('is-selected');
    if (!entry) {
      button.classList.add('is-empty');
      button.disabled = true;
    }

    const icon = h('span', 'gear-slot-icon');
    let record = null;
    let id = '';
    if (entry) {
      id = fieldPresent(entry, 'itemId') ? String(entry.itemId) : '';
      record = id && lookup.equipment ? lookup.equipment[id] || null : null;
      if (record && record.icon) {
        const img = document.createElement('img');
        img.src = `./data/wiki/${record.icon}`;
        img.alt = '';
        img.loading = 'lazy';
        img.decoding = 'async';
        icon.appendChild(img);
      } else {
        icon.classList.add('is-placeholder');
        icon.textContent = record ? '?' : '—';
      }
    } else {
      icon.classList.add('is-placeholder');
      icon.textContent = '—';
    }
    button.appendChild(icon);

    const text = h('span', 'gear-slot-text');
    text.appendChild(h('span', 'gear-slot-label', slotLabel(slot)));
    let nameText;
    if (!entry) nameText = t(lang, 'gear.emptySlot');
    else if (record) nameText = gearName(record);
    else nameText = id ? `#${id}` : t(lang, 'field.missing');
    text.appendChild(h('span', 'gear-slot-name', nameText));
    if (entry) {
      const meta = [];
      if (fieldPresent(entry, 'refine') && Number(entry.refine) > 0) meta.push(`+${entry.refine}`);
      if (fieldPresent(entry, 'quality')) meta.push(gearQualityName(entry.quality));
      if (meta.length > 0) text.appendChild(h('span', 'gear-slot-meta', meta.join(' · ')));
      if (!record && id) text.appendChild(h('span', 'gear-note', t(lang, 'gear.unknown')));
    }
    button.appendChild(text);
    if (entry) {
      button.addEventListener('click', () => {
        state.drawer.gearSlot = slot;
        for (const item of grid.querySelectorAll('.gear-slot-card')) {
          const on = item.dataset.gearSlot === slot;
          item.classList.toggle('is-selected', on);
          item.setAttribute('aria-pressed', on ? 'true' : 'false');
        }
        renderGearDetail(detail, entry, lookup);
      });
    }
    grid.appendChild(button);
  }

  renderGearDetail(detail, selected ? bySlot.get(selected) : null, lookup);
  layout.appendChild(grid);
  layout.appendChild(detail);
  viewer.appendChild(layout);
  if (extras.length > 0) appendDetails(section, t(lang, 'gear.rawFallback'), extras);
  appendDetails(section, t(lang, 'gear.rawFallback'), p.gear);
  return section;
}

function buildStatsSection(p) {
  const lang = state.lang;
  const section = makeDrawerSection('stats');
  if (!fieldPresent(p, 'stats')) {
    section.appendChild(h('p', 'field-missing', t(lang, 'field.missing')));
    return section;
  }
  if (!isPlainObject(p.stats)) {
    section.appendChild(rawNode(p.stats));
    return section;
  }
  const entries = Object.entries(p.stats);
  if (entries.length === 0) {
    section.appendChild(h('p', 'field-empty', t(lang, 'field.empty')));
    return section;
  }
  entries.sort((a, b) => {
    const ia = STAT_ORDER.indexOf(a[0]);
    const ib = STAT_ORDER.indexOf(b[0]);
    if (ia === -1 && ib === -1) return a[0].localeCompare(b[0]);
    if (ia === -1) return 1;
    if (ib === -1) return -1;
    return ia - ib;
  });
  const dl = h('dl', 'kv-list');
  for (const [key, value] of entries) {
    appendFieldRow(dl, statLabel(key), value);
  }
  section.appendChild(dl);
  return section;
}

function buildTalentsSection(p) {
  const section = makeDrawerSection('talents');
  const dl = h('dl', 'kv-list');
  appendKnownOrMissing(dl, fieldLabel('spec'), p, 'spec');
  appendKnownOrMissing(dl, fieldLabel('specs'), p, 'specs');
  appendKnownOrMissing(dl, fieldLabel('jobLvOf'), p, 'jobLvOf');
  appendKnownOrMissing(dl, fieldLabel('talents'), p, 'talents', { formatter: formatTalentsValue });
  appendKnownOrMissing(dl, fieldLabel('skills'), p, 'skills');
  section.appendChild(dl);
  return section;
}

function buildPetSection(raw) {
  const lang = state.lang;
  const p = raw.p;
  const look = raw.look;
  const section = makeDrawerSection('pet');

  const petValue = fieldPresent(p, 'pet') ? p.pet : (fieldPresent(look, 'pet') ? look.pet : null);
  const petPresent = fieldPresent(p, 'pet') || fieldPresent(look, 'pet');
  section.appendChild(h('h4', 'drawer-subhead', fieldLabel('pet')));
  const petDl = h('dl', 'kv-list');
  if (!petPresent) {
    appendFieldRow(petDl, fieldLabel('pet'), null, { present: false });
  } else if (!isPlainObject(petValue)) {
    appendFieldRow(petDl, fieldLabel('pet'), petValue, { formatter: (dd, value) => appendRawValue(dd, value, 0) });
  } else {
    appendKnownOrMissing(petDl, t(lang, 'field.petId'), petValue, 'id');
    appendKnownOrMissing(petDl, t(lang, 'field.petAcc'), petValue, 'acc');
    appendExtraRows(petDl, petValue, KNOWN_PET_KEYS);
  }
  section.appendChild(petDl);

  section.appendChild(h('h4', 'drawer-subhead', fieldLabel('record')));
  const recordDl = h('dl', 'kv-list');
  if (!fieldPresent(p, 'record')) {
    appendFieldRow(recordDl, fieldLabel('record'), null, { present: false });
  } else if (!isPlainObject(p.record)) {
    appendFieldRow(recordDl, fieldLabel('record'), p.record, { formatter: (dd, value) => appendRawValue(dd, value, 0) });
  } else {
    for (const key of ['stage', 'bestLevel', 'bestTime', 'bestKills', 'totalKills', 'runs', 'wins', 'mvps', 'mvpsDefeated']) {
      appendKnownOrMissing(recordDl, fieldLabel(key), p.record, key, key === 'mvpsDefeated' ? {} : { numeric: true });
    }
    appendExtraRows(recordDl, p.record, KNOWN_RECORD_KEYS);
  }
  section.appendChild(recordDl);
  return section;
}

function buildAppearanceSection(raw) {
  const lang = state.lang;
  const p = raw.p;
  const look = raw.look;
  const section = makeDrawerSection('appearance');

  section.appendChild(h('h4', 'drawer-subhead', fieldLabel('look')));
  const lookDl = h('dl', 'kv-list');
  if (!isPlainObject(look)) {
    appendFieldRow(lookDl, fieldLabel('look'), null, { present: false });
  } else {
    appendKnownOrMissing(lookDl, fieldLabel('gender'), look, 'gender', { formatter: formatGenderValue });
    appendKnownOrMissing(lookDl, fieldLabel('hair'), look, 'hair', { numeric: true });
    appendKnownOrMissing(lookDl, fieldLabel('hairColor'), look, 'hairColor', { numeric: true });
    appendKnownOrMissing(lookDl, fieldLabel('cloth'), look, 'cloth', { numeric: true });
    appendExtraRows(lookDl, look, KNOWN_LOOK_KEYS);
  }
  section.appendChild(lookDl);

  section.appendChild(h('h4', 'drawer-subhead', fieldLabel('cos')));
  const cosDl = h('dl', 'kv-list');
  if (!fieldPresent(p, 'cos')) {
    appendFieldRow(cosDl, fieldLabel('cos'), null, { present: false });
  } else if (!isPlainObject(p.cos)) {
    appendFieldRow(cosDl, fieldLabel('cos'), p.cos, { formatter: (dd, value) => appendRawValue(dd, value, 0) });
  } else {
    for (const key of ['head_top', 'head_mid', 'head_low']) {
      appendKnownOrMissing(cosDl, slotLabel(key), p.cos, key, { formatter: formatCosValue });
    }
    appendExtraRows(cosDl, p.cos, KNOWN_COS_KEYS);
  }
  section.appendChild(cosDl);
  return section;
}

function inspectErrorCopy(err) {
  const lang = state.lang;
  if (err && err.status === 429) {
    const seconds = Number.isFinite(Number(err.retryAfter)) ? Math.floor(Number(err.retryAfter)) : 0;
    return {
      title: t(lang, 'drawer.state.rateLimited.title'),
      body: seconds > 0
        ? t(lang, 'drawer.state.rateLimited.bodyWait', { seconds })
        : t(lang, 'drawer.state.rateLimited.body'),
    };
  }
  if (err && err.status === 404) {
    return { title: t(lang, 'drawer.state.notFound.title'), body: t(lang, 'drawer.state.notFound.body') };
  }
  if (err && err.status === 403) {
    return { title: t(lang, 'drawer.state.forbidden.title'), body: t(lang, 'drawer.state.forbidden.body') };
  }
  if (err && (err.status === 400 || err.code === 'invalid_name')) {
    return { title: t(lang, 'drawer.state.invalidName.title'), body: t(lang, 'drawer.state.invalidName.body') };
  }
  if (err && err.code === 'timeout') {
    return { title: t(lang, 'drawer.state.timeout.title'), body: t(lang, 'drawer.state.timeout.body') };
  }
  if (err && (err.code === 'bad_inspect_json' || err.code === 'bad_inspect_shape')) {
    return { title: t(lang, 'drawer.state.invalid.title'), body: t(lang, 'drawer.state.invalid.body') };
  }
  if (err && (err.status >= 500 || err.status === 502)) {
    return { title: t(lang, 'drawer.state.upstream.title'), body: t(lang, 'drawer.state.upstream.body') };
  }
  return { title: t(lang, 'drawer.state.network.title'), body: t(lang, 'drawer.state.network.body') };
}

function appendDrawerState(parent, title, body, { retry = false, loading = false } = {}) {
  const box = h('div', 'drawer-state');
  if (loading) {
    box.setAttribute('role', 'status');
    box.appendChild(h('span', 'drawer-spinner'));
  }
  box.appendChild(h('p', 'drawer-state-title', title));
  box.appendChild(h('p', 'drawer-state-body', body));
  if (retry) {
    const button = h('button', 'drawer-retry', t(state.lang, 'drawer.retry'));
    button.type = 'button';
    button.addEventListener('click', () => {
      const player = state.drawer.player;
      if (player && !state.drawer.loading) loadInspect(player, { force: true, reason: 'retry' });
    });
    box.appendChild(button);
  }
  parent.appendChild(box);
}

function appendDrawerNotice(parent) {
  const notice = state.drawer.notice;
  const err = notice && notice.error;
  if (!err) return;
  const isSnapshot = state.drawer.source === 'snapshot';
  const copy = inspectErrorCopy(err);
  const box = h('div', 'drawer-notice');
  box.setAttribute('role', 'status');
  const noticeText = isSnapshot
    ? t(state.lang, 'drawer.refreshFailedSnapshot')
    : `${t(state.lang, 'drawer.refreshFailed')} · ${copy.title} ${copy.body}`;
  box.appendChild(h('span', 'drawer-notice-text', noticeText));
  const retry = h('button', 'drawer-retry', t(state.lang, 'drawer.retry'));
  retry.type = 'button';
  retry.addEventListener('click', () => {
    const player = state.drawer.player;
    if (player && !state.drawer.loading) loadInspect(player, { force: true, reason: 'refresh' });
  });
  box.appendChild(retry);
  parent.appendChild(box);
}

function announceDrawer(message) {
  if (D.drawerLive) D.drawerLive.textContent = message;
}

function renderDrawer() {
  const d = state.drawer;
  if (!D.drawerLayer) return;
  if (!d.open) {
    D.drawerLayer.hidden = true;
    return;
  }
  D.drawerLayer.hidden = false;
  const lang = state.lang;
  D.drawerKicker.textContent = t(lang, 'drawer.kicker');
  D.drawerTitle.textContent = d.player || '—';
  if (D.drawerMonogram) {
    const initial = d.player ? Array.from(d.player.trim())[0] || '—' : '—';
    D.drawerMonogram.textContent = initial.toUpperCase();
    D.drawerMonogram.classList.toggle('is-empty', !d.player);
  }
  D.drawerSubtitle.textContent = t(lang, 'drawer.subtitle');
  D.drawerClose.setAttribute('aria-label', t(lang, 'drawer.close'));
  D.drawerRefreshLabel.textContent = t(lang, d.loading ? 'drawer.refreshing' : 'drawer.refresh');
  D.drawerRefresh.disabled = d.loading;
  D.drawerRefresh.classList.toggle('is-spinning', d.loading);
  const refreshText = t(lang, d.loading ? 'drawer.refreshing' : 'drawer.refresh');
  const refreshHint = d.source === 'snapshot' ? t(lang, 'drawer.refreshHintSnapshot') : '';
  D.drawerRefresh.setAttribute('aria-label', refreshHint ? `${refreshText} · ${refreshHint}` : refreshText);
  D.drawerRefresh.title = refreshHint;
  D.playerDrawer.dataset.source = d.source || '';
  D.drawerUpdated.textContent = d.loadedAt
    ? t(lang, 'drawer.updated', { time: formatTimestamp(d.loadedAt) })
    : '';
  D.drawerBody.setAttribute('aria-busy', d.loading ? 'true' : 'false');

  const activeBefore = document.activeElement;
  const focusWasInBody = Boolean(activeBefore && D.drawerBody.contains(activeBefore));
  const previousScroll = D.drawerBody.scrollTop;
  const samePlayer = d.renderedPlayer === d.player;
  const fragment = document.createDocumentFragment();

  if (d.notice) appendDrawerNotice(fragment);
  if (d.kind === 'full' && isPlainObject(d.data)) {
    const raw = d.data;
    fragment.appendChild(buildOverviewSection(raw));
    fragment.appendChild(buildGearSection(raw.p));
    fragment.appendChild(buildStatsSection(raw.p));
    fragment.appendChild(buildTalentsSection(raw.p));
    fragment.appendChild(buildPetSection(raw));
    fragment.appendChild(buildAppearanceSection(raw));
  } else if (d.kind === 'empty') {
    appendDrawerState(fragment, t(lang, 'drawer.state.okOnly.title'), t(lang, 'drawer.state.okOnly.body'));
    if (d.emptyRaw && typeof d.emptyRaw === 'object') {
      appendDetails(fragment, t(lang, 'drawer.rawResponse'), d.emptyRaw);
    }
  } else if (d.error) {
    const copy = inspectErrorCopy(d.error);
    appendDrawerState(fragment, copy.title, copy.body, { retry: true });
  } else {
    appendDrawerState(fragment, t(lang, 'drawer.loading.title'), t(lang, 'drawer.loading.body'), { loading: true });
  }

  D.drawerBody.replaceChildren(fragment);
  if (samePlayer) D.drawerBody.scrollTop = previousScroll;
  else D.drawerBody.scrollTop = 0;
  d.renderedPlayer = d.player;
  if (d.kind === 'full' && isPlainObject(d.data)) loadGearLookupForDrawer();
  if (focusWasInBody) D.drawerClose.focus({ preventScroll: true });
}

function setBackgroundInert(inert) {
  const nodes = [
    D.skipLink,
    document.querySelector('.site-header'),
    D.main,
    document.querySelector('.site-footer'),
  ];
  for (const node of nodes) {
    if (!node) continue;
    if (inert) node.setAttribute('inert', '');
    else node.removeAttribute('inert');
  }
}

function findPlayerTrigger(name) {
  if (!D.rankBody || !name) return null;
  const buttons = D.rankBody.querySelectorAll('button.player-open');
  for (const button of buttons) {
    if (button.dataset.player === name) return button;
  }
  return null;
}

function currentRowNames() {
  const names = new Set();
  for (const row of dataRows(state.data)) {
    if (row && typeof row.name === 'string' && row.name !== '') names.add(row.name);
  }
  return names;
}

function abortDrawerRequest() {
  const d = state.drawer;
  d.seq += 1;
  if (d.controller) {
    try {
      d.controller.abort();
    } catch (_) {
      /* already settled */
    }
    d.controller = null;
  }
  if (d.timeoutId) {
    window.clearTimeout(d.timeoutId);
    d.timeoutId = null;
  }
  d.loading = false;
}

function openDrawer(name, { updateUrl = true, trigger = null } = {}) {
  if (!isValidPlayerName(name)) return;
  if (!currentRowNames().has(name)) return;
  const d = state.drawer;
  if (d.open && d.player === name) {
    if (updateUrl) writeUrl();
    return;
  }

  if (d.open) {
    abortDrawerRequest();
    d.player = name;
    d.kind = null;
    d.data = null;
    d.emptyRaw = null;
    d.source = null;
    d.error = null;
    d.notice = null;
    d.loadedAt = null;
    d.loading = false;
    d.renderedPlayer = null;
    d.gearSlot = null;
  } else {
    d.open = true;
    d.player = name;
    d.kind = null;
    d.data = null;
    d.emptyRaw = null;
    d.source = null;
    d.error = null;
    d.notice = null;
    d.loadedAt = null;
    d.loading = false;
    d.renderedPlayer = null;
    d.gearSlot = null;
    d.returnFocus = trigger || findPlayerTrigger(name) || D.rankPanel;
    setBackgroundInert(true);
    D.drawerLayer.hidden = false;
    document.documentElement.classList.add('drawer-open');
  }

  if (updateUrl) writeUrl();
  renderDrawer();
  D.drawerClose.focus({ preventScroll: true });

  const cached = inspectCache.get(name);
  if (cached && cached.expiresAt > Date.now()) {
    d.kind = cached.kind;
    d.data = cached.kind === 'full' ? cached.data : null;
    d.emptyRaw = cached.kind === 'empty' ? cached.data : null;
    d.source = cached.source || 'relay';
    d.loadedAt = Number.isFinite(cached.loadedAt) ? cached.loadedAt : cached.fetchedAt;
    d.loading = false;
    d.error = null;
    d.notice = null;
    renderDrawer();
    announceDrawer(t(state.lang, d.kind === 'full' ? 'live.inspectLoaded' : 'live.inspectEmpty', { name }));
    return;
  }

  loadInspect(name, { force: true, reason: 'open' });
}

function closeDrawer({ updateUrl = true, restoreFocus = true, silent = false } = {}) {
  const d = state.drawer;
  if (!d.open) return;
  const player = d.player;
  const savedFocus = d.returnFocus;
  abortDrawerRequest();
  d.open = false;
  d.player = null;
  d.kind = null;
  d.data = null;
  d.emptyRaw = null;
  d.source = null;
  d.error = null;
  d.notice = null;
  d.loadedAt = null;
  d.renderedPlayer = null;
  d.gearSlot = null;
  d.returnFocus = null;
  if (D.drawerLayer) D.drawerLayer.hidden = true;
  if (D.drawerBody) D.drawerBody.replaceChildren();
  document.documentElement.classList.remove('drawer-open');
  setBackgroundInert(false);
  if (updateUrl) writeUrl();
  if (restoreFocus) {
    const target = findPlayerTrigger(player)
      || (savedFocus && savedFocus.isConnected ? savedFocus : null)
      || D.rankPanel;
    if (target && typeof target.focus === 'function') target.focus({ preventScroll: true });
  }
  if (!silent) announceDrawer('');
}

function finishDrawerLoad(name, seq, { kind, data, source, loadedAt }) {
  const d = state.drawer;
  if (seq !== d.seq || !d.open || d.player !== name) return false;
  const now = Date.now();
  d.kind = kind;
  d.data = kind === 'full' ? data : null;
  d.emptyRaw = kind === 'empty' ? data : null;
  d.source = source;
  d.loadedAt = loadedAt;
  d.loading = false;
  d.error = null;
  d.notice = null;
  inspectCache.set(name, {
    kind,
    data: kind === 'full' ? d.data : d.emptyRaw,
    source,
    loadedAt,
    fetchedAt: now,
    expiresAt: now + INSPECT_CACHE_MS,
  });
  renderDrawer();
  announceDrawer(t(state.lang, kind === 'full' ? 'live.inspectLoaded' : 'live.inspectEmpty', { name }));
  return true;
}

function loadInspect(name, { force = false, reason = 'open' } = {}) {
  const d = state.drawer;
  if (!d.open || d.player !== name) return;
  const seq = ++d.seq;
  if (d.controller) {
    try {
      d.controller.abort();
    } catch (_) {
      /* already settled */
    }
  }
  if (d.timeoutId) {
    window.clearTimeout(d.timeoutId);
    d.timeoutId = null;
  }

  const isForcedRefresh = force && reason !== 'open';
  const hadContent = d.kind !== null;
  d.loading = true;
  d.error = null;
  d.notice = null;
  if (!hadContent) {
    d.kind = null;
    d.data = null;
    d.emptyRaw = null;
    d.source = null;
    d.loadedAt = null;
  }
  renderDrawer();

  const controller = new AbortController();
  d.controller = controller;
  let timedOut = false;
  const timerId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);
  d.timeoutId = timerId;

  (async () => {
    try {
      if (!isForcedRefresh) {
        let snapshotData = null;
        try {
          snapshotData = await loadSnapshot({ signal: controller.signal });
        } catch (err) {
          if (err && err.name === 'AbortError') throw err;
          /* Snapshot unavailable: fall back to the read-only relay. */
        }
        if (seq !== d.seq || !d.open || d.player !== name) return;
        const hit = snapshotForPlayer(snapshotData, name);
        if (hit) {
          finishDrawerLoad(name, seq, {
            kind: 'full',
            data: hit.data,
            source: 'snapshot',
            loadedAt: hit.capturedAt,
          });
          return;
        }
        const result = await requestInspect(name, { signal: controller.signal });
        finishDrawerLoad(name, seq, {
          kind: result.kind,
          data: result.data,
          source: 'relay',
          loadedAt: Date.now(),
        });
        return;
      }

      const [snapSettled, relaySettled] = await Promise.allSettled([
        loadSnapshot({ force: true, signal: controller.signal }),
        requestInspect(name, { signal: controller.signal }),
      ]);
      if (seq !== d.seq || !d.open || d.player !== name) return;
      const snapOk = snapSettled.status === 'fulfilled';
      const relayOk = relaySettled.status === 'fulfilled';
      const hit = snapOk ? snapshotForPlayer(snapSettled.value, name) : null;
      const wasSnapshot = d.source === 'snapshot';
      if (wasSnapshot && (!snapOk || !relayOk)) {
        throw (relayOk ? snapSettled.reason : relaySettled.reason)
          || Object.assign(new Error('snapshot_refresh_failed'), { code: 'snapshot_refresh_failed' });
      }
      if (hit) {
        finishDrawerLoad(name, seq, {
          kind: 'full',
          data: hit.data,
          source: 'snapshot',
          loadedAt: hit.capturedAt,
        });
        return;
      }
      if (relayOk) {
        finishDrawerLoad(name, seq, {
          kind: relaySettled.value.kind,
          data: relaySettled.value.data,
          source: 'relay',
          loadedAt: Date.now(),
        });
        return;
      }
      throw relaySettled.reason || snapSettled.reason;
    } catch (err) {
      if (seq !== d.seq || !d.open || d.player !== name) return;
      if (err && err.name === 'AbortError' && !timedOut) return;
      const finalError = timedOut
        ? Object.assign(new Error('inspect_timeout'), { code: 'timeout' })
        : err;
      d.loading = false;
      if (d.kind !== null) {
        d.notice = { error: finalError };
        d.error = null;
      } else {
        d.error = finalError;
        d.notice = null;
      }
      renderDrawer();
      announceDrawer(t(state.lang, 'live.inspectFailed', { name }));
    } finally {
      window.clearTimeout(timerId);
      if (d.timeoutId === timerId) d.timeoutId = null;
      if (d.controller === controller) d.controller = null;
    }
  })();
}

function syncDrawerAfterRank() {
  const rawPlayer = new URL(window.location.href).searchParams.get('player');
  const names = currentRowNames();
  const d = state.drawer;
  if (rawPlayer !== null && isValidPlayerName(rawPlayer) && names.has(rawPlayer)) {
    if (!(d.open && d.player === rawPlayer)) openDrawer(rawPlayer, { updateUrl: false });
    return;
  }
  if (d.open && (!d.player || !names.has(d.player))) {
    closeDrawer({ restoreFocus: false, updateUrl: false, silent: true });
  }
}

function drawerFocusable() {
  const nodes = D.playerDrawer.querySelectorAll(
    'button:not([disabled]), a[href], summary, [tabindex]:not([tabindex="-1"])',
  );
  return Array.from(nodes).filter((node) => !node.hidden && node.getClientRects().length > 0);
}

function onDocumentKeydown(event) {
  const d = state.drawer;
  if (!d.open) return;
  if (event.key === 'Escape') {
    event.preventDefault();
    closeDrawer();
    return;
  }
  if (event.key !== 'Tab') return;
  const items = drawerFocusable();
  if (items.length === 0) {
    event.preventDefault();
    D.playerDrawer.focus();
    return;
  }
  const first = items[0];
  const last = items[items.length - 1];
  const active = document.activeElement;
  if (event.shiftKey) {
    if (active === first || !D.playerDrawer.contains(active)) {
      event.preventDefault();
      last.focus();
    }
  } else if (active === last || !D.playerDrawer.contains(active)) {
    event.preventDefault();
    first.focus();
  }
}

function handlePopState() {
  const d = state.drawer;
  const rawPlayer = new URL(window.location.href).searchParams.get('player');
  if (rawPlayer === null || !isValidPlayerName(rawPlayer) || !currentRowNames().has(rawPlayer)) {
    if (d.open) closeDrawer({ updateUrl: false, restoreFocus: true });
    return;
  }
  if (!(d.open && d.player === rawPlayer)) openDrawer(rawPlayer, { updateUrl: false });
}

function renderAll() {
  renderStaticText();
  renderControls();
  renderRefreshButton();
  renderMeta();
  renderTable();
  renderStatePanel();
  renderNotice();
  renderFootNotes();
  renderDrawer();
}

function announce(message) {
  if (!D.liveRegion) return;
  D.liveRegion.textContent = message;
}

function selectCategory(cat) {
  if (!isCat(cat) || cat === state.cat) return;
  if (state.drawer.open) closeDrawer({ restoreFocus: false, updateUrl: true });
  state.cat = cat;
  state.data = null;
  state.error = null;
  state.notice = null;
  loadRank('filter');
}

function selectJob(job) {
  if (!isJobFilter(job)) {
    D.jobSelect.value = state.job;
    return;
  }
  if (job === state.job) return;
  if (state.drawer.open) closeDrawer({ restoreFocus: false, updateUrl: true });
  state.job = job;
  state.data = null;
  state.error = null;
  state.notice = null;
  loadRank('filter');
}

async function loadRank(reason = 'refresh') {
  const seq = ++state.seq;

  if (state.controller) {
    try {
      state.controller.abort();
    } catch (_) {
      /* already settled */
    }
  }
  if (state.timeoutId) {
    window.clearTimeout(state.timeoutId);
    state.timeoutId = null;
  }

  const controller = new AbortController();
  state.controller = controller;
  state.loading = true;
  state.error = null;
  state.notice = null;
  if (reason === 'filter') state.data = null;

  renderAll();

  let timedOut = false;
  const timerId = window.setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, REQUEST_TIMEOUT_MS);
  state.timeoutId = timerId;

  try {
    const data = await requestRank({ cat: state.cat, job: state.job, signal: controller.signal });
    if (seq !== state.seq) return;
    state.data = data;
    state.error = null;
    state.notice = null;
    state.loading = false;
    syncDrawerAfterRank();
    writeUrl();
    renderAll();
    announce(t(state.lang, 'live.updated', { count: fmtInt(dataRows(data).length) }));
  } catch (err) {
    if (seq !== state.seq) return;
    if (err && err.name === 'AbortError' && !timedOut) return;

    state.loading = false;
    const finalError = timedOut
      ? Object.assign(new Error('request_timeout'), { code: 'timeout' })
      : err;

    if (state.data) {
      state.notice = { error: finalError };
      state.error = null;
    } else {
      state.error = finalError;
      state.notice = null;
    }
    renderAll();
    announce(t(state.lang, 'live.failed'));
  } finally {
    window.clearTimeout(timerId);
    if (state.timeoutId === timerId) state.timeoutId = null;
    if (state.controller === controller) state.controller = null;
  }
}

function bindEvents() {
  D.langGroup.addEventListener('click', (event) => {
    const button = event.target && event.target.closest
      ? event.target.closest('button[data-lang]')
      : null;
    if (!button) return;
    const next = button.dataset.lang;
    if (!SUPPORTED_LANGS.includes(next) || next === state.lang) return;
    state.lang = next;
    updateNumberFormatter();
    writeStored(STORAGE_KEYS.lang, next);
    renderAll();
  });

  D.themeSelect.addEventListener('change', () => {
    state.theme = normalizeTheme(D.themeSelect.value);
    writeStored(STORAGE_KEYS.theme, state.theme);
    applyTheme();
  });

  D.refreshBtn.addEventListener('click', () => {
    if (state.loading) return;
    loadRank('refresh');
  });

  D.catTabs.addEventListener('click', (event) => {
    const button = event.target && event.target.closest
      ? event.target.closest('button[data-cat]')
      : null;
    if (!button || !D.catTabs.contains(button)) return;
    selectCategory(button.dataset.cat);
  });

  D.catTabs.addEventListener('keydown', (event) => {
    if (!['ArrowRight', 'ArrowLeft', 'Home', 'End'].includes(event.key)) return;
    event.preventDefault();
    const current = CATS.indexOf(state.cat);
    let next = current;
    if (event.key === 'ArrowRight') next = (current + 1) % CATS.length;
    if (event.key === 'ArrowLeft') next = (current - 1 + CATS.length) % CATS.length;
    if (event.key === 'Home') next = 0;
    if (event.key === 'End') next = CATS.length - 1;
    const nextCat = CATS[next];
    if (!nextCat) return;
    if (nextCat !== state.cat) selectCategory(nextCat);
    const nextButton = tabButtons.get(nextCat);
    if (nextButton) nextButton.focus();
  });

  D.jobSelect.addEventListener('change', () => {
    selectJob(D.jobSelect.value);
  });

  D.rankBody.addEventListener('click', (event) => {
    const target = event.target;
    const trigger = target && target.closest ? target.closest('button.player-open') : null;
    if (trigger && D.rankBody.contains(trigger)) {
      const name = trigger.dataset.player;
      if (name) openDrawer(name, { trigger });
      return;
    }
    const row = target && target.closest ? target.closest('tr.data-row') : null;
    if (!row || !D.rankBody.contains(row)) return;
    const selection = window.getSelection ? String(window.getSelection()) : '';
    if (selection) return;
    const name = row.dataset.player;
    if (name) openDrawer(name, { trigger: row.querySelector('button.player-open') });
  });

  D.drawerClose.addEventListener('click', () => closeDrawer());
  D.drawerBackdrop.addEventListener('click', () => closeDrawer());
  D.drawerRefresh.addEventListener('click', () => {
    const player = state.drawer.player;
    if (!player || state.drawer.loading) return;
    loadInspect(player, { force: true, reason: 'refresh' });
  });
  document.addEventListener('keydown', onDocumentKeydown, true);
  window.addEventListener('popstate', handlePopState);
}

function init() {
  if (!cacheDom()) return;
  readInitialQuery();
  buildControls();
  bindEvents();
  applyTheme();
  renderAll();
  loadRank('initial');
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init, { once: true });
} else {
  init();
}

export {
  requestRank,
  requestInspect,
  formatRowValue,
  formatTimestamp,
  toMillis,
};
