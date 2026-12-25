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
} from './i18n.js?v=b5bfe55b31';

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
    tab: 'overview',
    scrollTops: {},
    historyPushed: false,
  },
  pendingTab: null,
  pendingSlot: null,
  listScrollY: 0,
  mobilePanel: null,
};
const DRAWER_TABS = ['overview', 'gear', 'stats', 'talents', 'pet', 'appearance'];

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
  'drawerLayer', 'drawerBackdrop', 'playerDrawer', 'drawerMonogram', 'drawerTitle',
  'drawerSubtitle', 'drawerClose', 'drawerUpdated', 'drawerShare', 'drawerRefresh', 'drawerRefreshLabel',
  'drawerTabsWrap', 'drawerTabs', 'drawerBody', 'drawerLive',
  'mobileFiltersBtn', 'mobileFiltersLabel', 'mobileFilterCount',
  'mobileMoreBtn', 'mobileMoreLabel', 'mobileFiltersPanel', 'mobileCatLabel',
  'mobileCatSelect', 'mobileJobLabel', 'mobileJobSelect', 'mobileFiltersDone',
  'mobileMorePanel', 'mobileMoreTitle', 'mobileLangLabel', 'mobileThemeLabel', 'mobileThemeSelect',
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

  const mobileCatFragment = document.createDocumentFragment();
  for (const cat of CATS) {
    const option = document.createElement('option');
    option.value = cat;
    mobileCatFragment.appendChild(option);
  }
  D.mobileCatSelect.replaceChildren(mobileCatFragment);

  const mobileJobFragment = document.createDocumentFragment();
  for (const key of JOB_FILTERS) {
    const option = document.createElement('option');
    option.value = key;
    mobileJobFragment.appendChild(option);
  }
  D.mobileJobSelect.replaceChildren(mobileJobFragment);

  for (const select of [D.themeSelect, D.mobileThemeSelect]) {
    const themeFragment = document.createDocumentFragment();
    for (const theme of THEMES) {
      const option = document.createElement('option');
      option.value = theme;
      themeFragment.appendChild(option);
    }
    select.replaceChildren(themeFragment);
  }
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
  const rawTab = url.searchParams.get('tab');
  const rawSlot = url.searchParams.get('slot');
  if (rawTab !== null) {
    if (DRAWER_TABS.includes(rawTab)) state.pendingTab = rawTab;
    else {
      url.searchParams.delete('tab');
      changed = true;
    }
  }
  if (rawSlot !== null) {
    if (/^[a-z][a-z0-9_]{0,23}$/.test(rawSlot)) state.pendingSlot = rawSlot;
    else {
      url.searchParams.delete('slot');
      changed = true;
    }
  }

  if (changed) {
    const query = url.searchParams.toString();
    window.history.replaceState(window.history.state, '', `${url.pathname}${query ? `?${query}` : ''}${url.hash}`);
  }
}

function writeUrl({ push = false } = {}) {
  const url = new URL(window.location.href);
  url.searchParams.set('cat', state.cat);
  url.searchParams.set('job', state.job);
  if (state.drawer.open && state.drawer.player) {
    url.searchParams.set('player', state.drawer.player);
    if (DRAWER_TABS.includes(state.drawer.tab) && state.drawer.tab !== 'overview') {
      url.searchParams.set('tab', state.drawer.tab);
    } else {
      url.searchParams.delete('tab');
    }
    if (state.drawer.gearSlot) url.searchParams.set('slot', state.drawer.gearSlot);
    else url.searchParams.delete('slot');
  } else {
    url.searchParams.delete('player');
    url.searchParams.delete('tab');
    url.searchParams.delete('slot');
  }
  const next = `${url.pathname}?${url.searchParams.toString()}${url.hash}`;
  if (push) {
    window.history.pushState({ roguofu: true }, '', next);
    state.drawer.historyPushed = true;
  } else {
    window.history.replaceState(window.history.state, '', next);
  }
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
  D.mobileMoreTitle.textContent = t(lang, 'mobile.menu');
  D.mobileLangLabel.textContent = t(lang, 'mobile.language');
  D.mobileThemeLabel.textContent = t(lang, 'mobile.theme');
  for (const option of D.mobileThemeSelect.options) option.textContent = t(lang, `theme.${option.value}`);
  D.mobileThemeSelect.value = state.theme;
  D.mobileFiltersLabel.textContent = t(lang, 'mobile.filters');
  D.mobileMoreLabel.textContent = t(lang, 'mobile.more');
  D.mobileCatLabel.textContent = t(lang, 'label.categoryTabs');
  D.mobileJobLabel.textContent = t(lang, 'label.jobFilter');
  D.mobileFiltersDone.textContent = t(lang, 'mobile.apply');
  D.mobileFiltersBtn.setAttribute('aria-label', t(lang, 'mobile.openFilters'));
  D.mobileMoreBtn.setAttribute('aria-label', t(lang, 'mobile.openMore'));
  D.drawerShare.setAttribute('aria-label', t(lang, 'ui.copyLink'));
  D.drawerShare.title = t(lang, 'ui.copyLink');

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
  for (const option of D.mobileCatSelect.options) option.textContent = catLabel(lang, option.value);
  D.mobileCatSelect.value = state.cat;
  for (const option of D.mobileJobSelect.options) option.textContent = jobFilterLabel(option.value);
  D.mobileJobSelect.value = state.job;
  const activeFilters = (state.cat !== 'power' ? 1 : 0) + (state.job !== 'all' ? 1 : 0);
  D.mobileFilterCount.textContent = activeFilters ? t(lang, 'mobile.filterCount', { n: activeFilters }) : '';
  D.mobileFilterCount.hidden = !activeFilters;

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

function extrasOf(value, known) {
  const extras = {};
  if (!isPlainObject(value)) return extras;
  for (const [key, item] of Object.entries(value)) {
    if (!known.has(key)) extras[key] = item;
  }
  return extras;
}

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

/* Player detail drawer — v2 (six pages, progressive disclosure) */

function makeDrawerPage(id) {
  const page = h('section', 'drawer-page');
  page.id = `drawer-page-${id}`;
  page.dataset.page = id;
  page.setAttribute('role', 'tabpanel');
  page.setAttribute('aria-labelledby', `drawer-tab-${id}`);
  return page;
}

function appendSectionHead(parent, text, { first = false, count = '' } = {}) {
  const head = h('div', `section-head${first ? ' first' : ''}`);
  head.appendChild(h('span', 'section-label', text));
  if (count) head.appendChild(h('span', 'section-count', count));
  parent.appendChild(head);
  return head;
}

function appendRowsCard(parent, rows) {
  const card = h('div', 'rows-card');
  for (const [label, value] of rows) {
    const item = h('div', 'rows-item');
    item.appendChild(h('span', 'row-label', label));
    item.appendChild(h('span', 'row-value', value));
    card.appendChild(item);
  }
  parent.appendChild(card);
  return card;
}

function appendFold(parent, summaryText, value, className = '') {
  const details = h('details', `fold-card${className ? ` ${className}` : ''}`);
  const summary = h('summary');
  summary.appendChild(h('span', '', summaryText));
  summary.appendChild(h('span', 'chev'));
  details.appendChild(summary);
  const pre = h('pre', 'raw-pre');
  try {
    pre.textContent = JSON.stringify(value === undefined ? null : value, null, 2);
  } catch (_) {
    pre.textContent = String(value);
  }
  details.appendChild(pre);
  parent.appendChild(details);
  return details;
}

function appendMissingFold(parent, labels) {
  if (!labels || labels.length === 0) return null;
  const details = h('details', 'fold-card missing-fold');
  const summary = h('summary');
  summary.appendChild(h('span', '', t(state.lang, 'drawer.missingCount', { n: labels.length })));
  summary.appendChild(h('span', 'chev'));
  details.appendChild(summary);
  const list = h('div', 'missing-list');
  for (const label of labels) {
    const item = h('div', 'missing-item');
    item.appendChild(h('span', '', label));
    item.appendChild(h('span', 'missing-tag', t(state.lang, 'field.missing')));
    list.appendChild(item);
  }
  details.appendChild(list);
  parent.appendChild(details);
  return details;
}

function compactValueText(value) {
  const lang = state.lang;
  if (value === null || value === undefined) return t(lang, 'field.missing');
  if (typeof value === 'number') {
    if (!Number.isFinite(value)) return String(value);
    return Number.isInteger(value) ? numberFormatter.format(value) : String(Math.round(value * 100) / 100);
  }
  if (typeof value === 'string') return value;
  if (typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) {
    return value
      .map((item) => (item === null || typeof item !== 'object' ? compactValueText(item) : JSON.stringify(item)))
      .join('、');
  }
  try {
    return JSON.stringify(value);
  } catch (_) {
    return String(value);
  }
}

function genderText(value) {
  if (value === 'm' || value === 'M') return t(state.lang, 'gender.m');
  if (value === 'f' || value === 'F') return t(state.lang, 'gender.f');
  return compactValueText(value);
}

function chevronNode() {
  return h('span', 'chev');
}

/* ---------- Official lookup (schemaVersion 3) ---------- */

const GEAR_SLOT_ORDER = [
  'head_top', 'head_mid', 'head_low', 'armor', 'garment', 'weapon', 'shield', 'shoes', 'acc1', 'acc2',
];
const GEAR_BASE_ORDER = ['atk', 'matk', 'def', 'wlv', 'elv'];
const GEAR_PERCENT_STATS = new Set(['cd', 'crit', 'flee', 'area', 'spd', 'pierce', 'skill']);
const GEAR_OFFICIAL_REFINE = [0.04, 0.04, 0.04, 0.04, 0.06, 0.06, 0.06, 0.12, 0.12, 0.12];
const GEAR_OFFICIAL_WTYPE_FACTOR = Object.freeze({
  '단검': 0, '너클': 0.15, '채찍': 0.15, '악기': 0.2, '책': 0.25,
  '롯드': 0.3, '클럽': 0.3, '검': 0.35, '창': 0.4, '도끼': 0.45,
  '활': 0.55, '권총': 0.55, '라이플': 0.7, '카타르': 0.75, '수리검': 0.75,
  '샷건': 0.85, '양손검': 0.9, '양손창': 0.95, '양손도끼': 1,
});
const GEAR_OFFICIAL_MATK_WTYPES = new Set(['롯드', '책']);
const GEAR_OFFICIAL_SLOT_DEF = Object.freeze({ armor: 4, shield: 3, head_top: 2, garment: 2, shoes: 2 });
const GEAR_OFFICIAL_QUALITY = [1, 1.05, 1.1, 1.15, 1.2];
const GEAR_OFFICIAL_ATK_BASE = 25;
const GEAR_OFFICIAL_ATK_SPAN = 20;
const AFFIX_PERCENT_TEMPLATES = Object.freeze({
  area: 'gear.affix.area', spd: 'gear.affix.spd', flee: 'gear.affix.flee',
  crit: 'gear.affix.crit', pierce: 'gear.affix.pierce',
});
const AFFIX_FLAT_TEMPLATES = Object.freeze({ armor: 'gear.affix.armor', hp: 'gear.affix.hp' });
const AFFIX_CORE_STATS = new Set(['str', 'agi', 'vit', 'int', 'dex', 'luk']);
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

function lookupFailed() {
  return gearLookup.version === gearBuildVersion() && gearLookup.status === 'error';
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
      const sections = ['equipment', 'cards', 'skills', 'talents', 'pets', 'jobs'];
      if (!isPlainObject(data) || data.schemaVersion !== 3 || sections.some((key) => !isPlainObject(data[key]))) {
        throw new Error('invalid lookup');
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
  if (!D.drawerBody || !d.open || d.kind !== 'full' || !isPlainObject(d.data)) return;
  renderDrawer();
}

function retryGearLookup() {
  gearLookup.version = null;
  gearLookup.status = 'idle';
  gearLookup.error = null;
  gearLookup.data = null;
  gearLookup.promise = null;
  renderDrawer();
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

function gearPercent(n) {
  return `${Math.round(n * 10000) / 100}%`;
}

function gearNumber(n) {
  if (Number.isInteger(n)) return numberFormatter.format(n);
  return String(Math.round(n * 100) / 100);
}

function gearStatLabel(key) {
  const lang = state.lang;
  const statKey = `stat.${key}`;
  if (hasKey(lang, statKey)) return t(lang, statKey);
  const baseKey = `gear.base.${key}`;
  if (hasKey(lang, baseKey)) return t(lang, baseKey);
  const gearKey = `gear.stat.${key}`;
  if (hasKey(lang, gearKey)) return t(lang, gearKey);
  return String(key);
}

function gearPercentNumber(n) {
  return Math.round(n * 10000) / 100;
}

function gearClampTier(value) {
  const n = Number(value);
  if (!Number.isFinite(n)) return 1;
  return Math.max(1, Math.min(12, Math.trunc(n)));
}

function gearOfficialTier(entry, record) {
  const rawTier = Number.isFinite(Number(entry.tier)) && Number(entry.tier) > 0
    ? Math.trunc(Number(entry.tier))
    : 1;
  const secret = Boolean(record && (record.secret === true || (Array.isArray(record.flags) && record.flags.includes('秘密'))));
  if (entry.rg === 1) return Math.min(12, rawTier + 1);
  const cap = rawTier > 8 ? Math.max(rawTier, 10) : (rawTier > 3 ? 8 : 3);
  return Math.min(cap, rawTier + (secret ? 1 : 0));
}

function gearRefineMultiplier(refine) {
  const n = Number(refine);
  const count = Number.isFinite(n) ? Math.max(0, Math.min(12, Math.trunc(n))) : 0;
  let sum = 1;
  for (let i = 0; i < Math.min(count, GEAR_OFFICIAL_REFINE.length); i += 1) sum += GEAR_OFFICIAL_REFINE[i];
  return sum;
}

function gearStarMultiplier(star) {
  const n = Number(star);
  const count = Number.isFinite(n) ? (n | 0) : 0;
  return count > 0 ? Math.pow(1.05, Math.min(10, count)) : 1;
}

function gearDxOk(entry) {
  const dx = entry && entry.dx;
  return Boolean(dx)
    && entry.dg >= 1 && entry.dg <= 5
    && typeof dx === 'object'
    && typeof dx.stat === 'string' && dx.stat !== 'skill'
    && typeof dx.value === 'number' && dx.value > 0;
}

function gearDropMultiplier(entry) {
  const src = entry && typeof entry.srvsrc === 'string' ? entry.srvsrc : '';
  const dxOk = gearDxOk(entry);
  const dg6 = Boolean(entry) && entry.dg === 6 && /:d6$/.test(src);
  const dg7 = Boolean(entry) && entry.dg === 7 && entry.tier === 11 && entry.rg === 1
    && /^gacha:[a-z0-9_-]{1,20}:d7$/.test(src);
  const dg8 = Boolean(entry) && entry.dg === 8 && entry.tier === 11 && entry.rg === 1
    && /^gacha:[a-z0-9_-]{1,20}:d8$/.test(src);
  if (dg6 && dxOk && entry.dx.mult >= 1.05 && entry.dx.mult <= 1.12) return Number(entry.dx.mult);
  if (dg7 || dg8) return dxOk ? 2.7 : 1;
  return 1;
}

function gearOfficialBase(entry, record) {
  const zero = { atk: 0, matk: 0, def: 0 };
  if (!isPlainObject(entry) || !isPlainObject(record)) return zero;
  if (record.starter === true || (Array.isArray(record.flags) && record.flags.includes('初始'))) return zero;
  const tier = gearOfficialTier(entry, record);
  let raw;
  if (record.slot !== 'weapon') {
    const slotDef = Object.prototype.hasOwnProperty.call(GEAR_OFFICIAL_SLOT_DEF, record.slot)
      ? GEAR_OFFICIAL_SLOT_DEF[record.slot]
      : 0;
    raw = { atk: 0, matk: 0, def: slotDef * tier };
  } else {
    const wtype = typeof record.wtype === 'string' ? record.wtype : '';
    const factor = Object.prototype.hasOwnProperty.call(GEAR_OFFICIAL_WTYPE_FACTOR, wtype)
      ? GEAR_OFFICIAL_WTYPE_FACTOR[wtype]
      : 0.15;
    const qualityValue = Number(entry.quality ?? 0);
    const qualityIndex = Number.isFinite(qualityValue) ? Math.max(0, Math.min(4, Math.trunc(qualityValue))) : 0;
    const weaponBase = (GEAR_OFFICIAL_ATK_BASE + GEAR_OFFICIAL_ATK_SPAN * factor)
      * Math.pow(1.1, tier - 1)
      * GEAR_OFFICIAL_QUALITY[qualityIndex];
    if (GEAR_OFFICIAL_MATK_WTYPES.has(wtype)) {
      raw = { atk: weaponBase * 0.4, matk: weaponBase, def: 0 };
    } else {
      const hasMatk = Boolean(record.base && record.base.matk);
      raw = { atk: weaponBase, matk: hasMatk ? weaponBase : 0, def: 0 };
    }
  }
  const scale = gearRefineMultiplier(entry.refine)
    * gearStarMultiplier(entry.star)
    * gearDropMultiplier(entry);
  return {
    atk: Math.round(raw.atk * scale),
    matk: Math.round(raw.matk * scale),
    def: Math.round(raw.def * scale * 10) / 10,
  };
}

function gearTextList(value) {
  if (!Array.isArray(value)) return [];
  return value
    .filter((line) => line !== null && line !== undefined && line !== '')
    .map((line) => (typeof line === 'string' ? line : compactValueText(line)))
    .filter((line) => String(line).trim() !== '');
}

function gearEffects(record, lang) {
  if (!isPlainObject(record)) return [];
  const primary = lang === 'zh-Hant'
    ? record.effects
    : (gearTextList(record.effectsS).length ? record.effectsS : record.effects);
  return gearTextList(primary);
}

function gearTierEffects(record, tier, lang) {
  if (!isPlainObject(record)) return [];
  const index = gearClampTier(tier) - 1;
  let row = null;
  if (lang !== 'zh-Hant' && Array.isArray(record.tierEffectsS)) row = record.tierEffectsS[index];
  if (!Array.isArray(row) || row.length === 0) {
    row = Array.isArray(record.tierEffects) ? record.tierEffects[index] : null;
  }
  return gearTextList(row);
}

function gearDescription(record, lang) {
  if (!isPlainObject(record)) return '';
  const value = lang === 'zh-Hant' ? (record.desc || record.descS) : (record.descS || record.desc);
  return typeof value === 'string' ? value.trim() : '';
}

function gearOfficialDesc(record) {
  if (!isPlainObject(record)) return '';
  const raw = typeof record.desc === 'string' ? record.desc.trim() : '';
  if (raw) return raw;
  return typeof record.descS === 'string' ? record.descS.trim() : '';
}

function appendGearDesc(section, record, lang) {
  const official = gearOfficialDesc(record);
  if (!official) {
    section.appendChild(h('p', 'empty-note', t(lang, 'gear.notProvided')));
    return;
  }
  const translatedValue = isPlainObject(record) ? (lang === 'zh-Hant' ? record.descZh : record.descZhS) : '';
  const translated = typeof translatedValue === 'string' ? translatedValue.trim() : '';
  if (translated) {
    section.appendChild(h('p', 'detail-desc-text', translated));
    section.appendChild(h('p', 'empty-note detail-desc-note', t(lang, 'official.translationNote')));
    const details = h('details', 'desc-original');
    details.appendChild(h('summary', '', t(lang, 'official.originalTitle')));
    details.appendChild(h('pre', 'desc-original-text', official));
    section.appendChild(details);
    return;
  }
  if (textIsEnglish(official)) {
    section.appendChild(h('p', 'detail-desc-text', official));
    section.appendChild(h('p', 'empty-note detail-desc-note', t(lang, 'official.noTranslation')));
    section.appendChild(h('p', 'empty-note detail-desc-note', t(lang, 'official.englishNote')));
    return;
  }
  const officialZh = lang === 'zh-Hant' ? (record.desc || record.descS) : (record.descS || record.desc);
  const text = typeof officialZh === 'string' && officialZh.trim() ? officialZh.trim() : official;
  section.appendChild(h('p', 'detail-desc-text', text));
}

function textIsEnglish(value) {
  if (typeof value !== 'string' || value.trim() === '') return false;
  const cjk = (value.match(/[\u3400-\u9fff]/g) || []).length;
  if (!cjk) return true;
  const latin = (value.match(/[A-Za-z]/g) || []).length;
  return latin > 0 && cjk * 10 < latin;
}

function gearWtypeName(record, lang) {
  if (!isPlainObject(record)) return '';
  if (lang === 'zh-Hant') return record.wtypeName || record.wtypeNameS || record.wtype || '';
  return record.wtypeNameS || record.wtypeName || record.wtype || '';
}

function gearJobNames(record) {
  if (!isPlainObject(record) || !Array.isArray(record.jobs)) return [];
  return record.jobs
    .map((key) => jobDisplayName(key))
    .filter((name) => typeof name === 'string' && name.trim() !== '');
}

function cardRawId(card) {
  if (typeof card === 'number' && Number.isFinite(card)) return String(Math.abs(Math.trunc(card)));
  if (typeof card === 'string' && /^\d+$/.test(card.trim())) {
    const text = card.trim();
    const n = Number(text);
    return Number.isSafeInteger(n) ? String(n) : text;
  }
  return null;
}

function resolveGearCard(card, lookup) {
  const raw = cardRawId(card);
  const base = cardBaseId(card);
  const map = lookup && isPlainObject(lookup.cards) ? lookup.cards : null;
  let record = null;
  let lookupId = raw;
  if (raw !== null && map && isPlainObject(map[raw])) {
    record = map[raw];
    lookupId = raw;
  } else if (base !== null && map && isPlainObject(map[String(base)])) {
    record = map[String(base)];
    lookupId = String(base);
  } else if (raw === null && base !== null) {
    lookupId = String(base);
  }
  return { raw, base, record, lookupId };
}

function gearCompoundLabel(value) {
  if (value === null || value === undefined || value === '') return '';
  const key = `compound.${String(value)}`;
  return hasKey(state.lang, key) ? t(state.lang, key) : String(value);
}

function gearSkillName(skillId, lookup) {
  const record = lookup && lookup.skills && skillId !== null && skillId !== undefined
    ? lookup.skills[String(skillId)]
    : null;
  if (isPlainObject(record)) return gearName(record) || record.en || String(skillId);
  return String(skillId);
}

function gearAffixText(affix, lookup) {
  const lang = state.lang;
  if (!isPlainObject(affix)) return compactValueText(affix);
  const stat = typeof affix.stat === 'string' ? affix.stat : '';
  const value = affix.value;
  const numeric = typeof value === 'number' && Number.isFinite(value);
  if (affix.skill) {
    const skillName = gearSkillName(affix.skill, lookup);
    if (numeric) {
      return t(lang, 'gear.affix.skillNamed', { skill: skillName, value: gearNumber(gearPercentNumber(value)) });
    }
    return `${skillName} ${compactValueText(value)}`;
  }
  if (stat === 'cd' && numeric) {
    return t(lang, 'gear.affix.cd', { value: gearNumber(gearPercentNumber(value)) });
  }
  if (stat && Object.prototype.hasOwnProperty.call(AFFIX_PERCENT_TEMPLATES, stat) && numeric) {
    return t(lang, AFFIX_PERCENT_TEMPLATES[stat], { value: gearNumber(gearPercentNumber(value)) });
  }
  if (stat && Object.prototype.hasOwnProperty.call(AFFIX_FLAT_TEMPLATES, stat) && numeric) {
    return t(lang, AFFIX_FLAT_TEMPLATES[stat], { value: gearNumber(value) });
  }
  if (stat && AFFIX_CORE_STATS.has(stat) && numeric) {
    return t(lang, 'gear.affix.stat', { value: gearNumber(value), stat: stat.toUpperCase() });
  }
  if (stat) {
    const label = gearStatLabel(stat);
    if (!numeric) return `${label} ${compactValueText(value)}`;
    const suffix = GEAR_PERCENT_STATS.has(stat) ? `${gearNumber(gearPercentNumber(value))}%` : gearNumber(value);
    return `${label} +${suffix}`;
  }
  if (numeric) return `+${gearNumber(value)}`;
  return compactValueText(value);
}

function jobDisplayName(key, gender) {
  if (key === null || key === undefined || key === '') return '';
  const lookup = gearLookupReady();
  const record = lookup && lookup.jobs ? lookup.jobs[String(key)] : null;
  if (isPlainObject(record)) {
    const name = gearName(record);
    if (name) return name;
  }
  return jobLabel(state.lang, String(key), gender);
}

function appendLookupState(parent) {
  const lang = state.lang;
  const failed = lookupFailed();
  const box = h('div', 'gear-state');
  box.appendChild(h('p', 'gear-state-text', t(lang, failed ? 'drawer.lookupError' : 'drawer.lookupLoading')));
  if (failed) {
    const retry = h('button', 'retry-btn', t(lang, 'gear.retry'));
    retry.type = 'button';
    retry.addEventListener('click', () => retryGearLookup());
    box.appendChild(retry);
  }
  parent.appendChild(box);
  return box;
}

/* ---------- Overview ---------- */

function buildOverviewSection(raw) {
  const lang = state.lang;
  const p = isPlainObject(raw.p) ? raw.p : {};
  const look = isPlainObject(raw.look) ? raw.look : {};
  const page = makeDrawerPage('overview');
  const missing = [];
  const rawObj = {};
  if (fieldPresent(raw, 'name')) rawObj.name = raw.name;

  const metricCard = h('div', 'metric-card');
  let metricCount = 0;
  for (const key of ['level', 'jobLevel', 'gs']) {
    if (fieldPresent(p, key)) {
      if (metricCount === 0) appendSectionHead(page, t(lang, 'drawer.keyData'), { first: true });
      const cell = h('div', 'metric');
      cell.appendChild(h('span', 'metric-label', fieldLabel(key)));
      cell.appendChild(h('span', 'metric-value', compactValueText(p[key])));
      metricCard.appendChild(cell);
      rawObj[key] = p[key];
      metricCount += 1;
    } else {
      missing.push(fieldLabel(key));
    }
  }
  if (metricCount > 0) page.appendChild(metricCard);

  const rows = [];
  for (const key of ['job', 'promotion']) {
    const present = fieldPresent(p, key) || fieldPresent(look, key);
    const value = fieldPresent(p, key) ? p[key] : (fieldPresent(look, key) ? look[key] : null);
    if (present) {
      const text = typeof value === 'string' || typeof value === 'number'
        ? jobDisplayName(value, look.gender)
        : compactValueText(value);
      rows.push([fieldLabel(key), text]);
      rawObj[key] = value;
    } else {
      missing.push(fieldLabel(key));
    }
  }
  for (const key of ['reb', 'createdAt', 'exp', 'jobExp']) {
    if (fieldPresent(p, key)) {
      rows.push([fieldLabel(key), compactValueText(p[key])]);
      rawObj[key] = p[key];
    } else {
      missing.push(fieldLabel(key));
    }
  }
  const pExtras = extrasOf(p, KNOWN_P_KEYS);
  const rootExtras = extrasOf(raw, KNOWN_ROOT_KEYS);
  Object.assign(rawObj, pExtras, rootExtras);
  if (rows.length > 0) {
    appendSectionHead(page, t(lang, 'drawer.basicInfo'), { first: metricCount === 0 });
    appendRowsCard(page, rows);
  }
  appendMissingFold(page, missing);
  appendFold(page, t(lang, 'drawer.rawData'), rawObj);
  return page;
}

/* ---------- Gear ---------- */

function cardBaseId(card) {
  if (typeof card === 'number' && Number.isFinite(card)) return Math.abs(Math.trunc(card)) % 10000;
  if (typeof card === 'string' && /^\d+$/.test(card.trim())) {
    const n = Number(card.trim());
    if (Number.isSafeInteger(n)) return n % 10000;
  }
  return null;
}

function appendGearIcon(container, record) {
  if (record && record.icon) {
    const img = document.createElement('img');
    img.src = `./data/wiki/${record.icon}`;
    img.alt = '';
    img.loading = 'lazy';
    img.decoding = 'async';
    container.appendChild(img);
  }
}

function renderGearDetail(host, entry, lookup, rawIdOverride) {
  const lang = state.lang;
  host.replaceChildren();
  if (!isPlainObject(entry)) {
    host.appendChild(rawNode(entry === undefined ? null : entry));
    return;
  }
  const rawId = rawIdOverride !== undefined && rawIdOverride !== null
    ? rawIdOverride
    : (fieldPresent(entry, 'itemId') ? entry.itemId : (fieldPresent(entry, 'id') ? entry.id : null));
  const item = lookup && lookup.equipment && rawId !== null && rawId !== undefined
    ? lookup.equipment[String(rawId)]
    : null;
  const itemRecord = isPlainObject(item) ? item : null;
  const slot = fieldPresent(entry, 'slot') ? entry.slot : null;
  const displayName = itemRecord
    ? (gearName(itemRecord) || itemRecord.en || (rawId !== null ? `#${rawId}` : t(lang, 'gear.unknown')))
    : (rawId !== null && rawId !== undefined ? `#${rawId}` : t(lang, 'gear.unknown'));

  const card = h('article', 'detail-card');
  const head = h('div', 'detail-head');
  const icon = h('span', 'detail-icon');
  appendGearIcon(icon, itemRecord);
  head.appendChild(icon);

  const title = h('div', 'detail-title');
  if (slot !== null) title.appendChild(h('span', 'detail-slot', slotLabel(slot)));
  title.appendChild(h('h3', 'detail-name', displayName));
  if (itemRecord && itemRecord.en && itemRecord.en !== displayName) {
    title.appendChild(h('span', 'detail-sub', itemRecord.en));
  }
  const badges = h('div', 'detail-badges');
  if (rawId !== null && rawId !== undefined) badges.appendChild(h('span', 'id-badge', `#${rawId}`));
  if (!itemRecord) badges.appendChild(h('span', 'chip', t(lang, 'gear.unknown')));
  else if (!gearHasChinese(itemRecord.name) && !gearHasChinese(itemRecord.nameS)) {
    badges.appendChild(h('span', 'chip', t(lang, 'wiki.notPublished')));
  }
  head.appendChild(title);
  if (badges.childNodes.length > 0) head.appendChild(badges);
  card.appendChild(head);

  if (!itemRecord) {
    card.appendChild(h('p', 'empty-note', t(lang, 'gear.unknownHint')));
  }

  const specRows = [];
  if (fieldPresent(entry, 'refine')) specRows.push([fieldLabel('refine'), compactValueText(entry.refine)]);
  if (fieldPresent(entry, 'quality')) specRows.push([fieldLabel('quality'), gearQualityName(entry.quality)]);
  for (const key of ['star', 'ilvl', 'tier']) {
    if (fieldPresent(entry, key)) specRows.push([fieldLabel(key), compactValueText(entry[key])]);
  }
  const wtypeName = itemRecord ? gearWtypeName(itemRecord, lang) : '';
  if (wtypeName) specRows.push([t(lang, 'gear.wtype'), wtypeName]);
  const baseStats = itemRecord && isPlainObject(itemRecord.base) ? itemRecord.base : null;
  if (baseStats) {
    for (const key of ['wlv', 'elv']) {
      if (fieldPresent(baseStats, key)) specRows.push([gearStatLabel(key), compactValueText(baseStats[key])]);
    }
  }
  const weight = itemRecord && fieldPresent(itemRecord, 'weight')
    ? compactValueText(itemRecord.weight)
    : t(lang, 'gear.notProvided');
  specRows.push([t(lang, 'gear.weight'), weight]);
  const spec = h('div', 'detail-spec');
  for (const [label, value] of specRows) {
    const span = document.createElement('span');
    span.appendChild(document.createTextNode(`${label}`));
    span.appendChild(h('b', '', value));
    spec.appendChild(span);
  }
  card.appendChild(spec);

  const descSection = h('div', 'detail-section');
  descSection.appendChild(h('div', 'detail-label', t(lang, 'gear.description')));
  appendGearDesc(descSection, itemRecord, lang);
  card.appendChild(descSection);

  const baseSection = h('div', 'detail-section');
  baseSection.appendChild(h('div', 'detail-label', t(lang, 'gear.officialBase')));
  if (!itemRecord) {
    baseSection.appendChild(h('p', 'empty-note', t(lang, 'gear.notProvided')));
  } else {
    const computed = gearOfficialBase(entry, itemRecord);
    const grid = h('div', 'base-grid');
    grid.style.setProperty('--cols', '3');
    for (const key of ['atk', 'matk', 'def']) {
      const cell = h('div', 'base-cell');
      cell.appendChild(h('span', 'base-label', gearStatLabel(key)));
      cell.appendChild(h('span', 'base-value', gearNumber(computed[key])));
      grid.appendChild(cell);
    }
    baseSection.appendChild(grid);
    baseSection.appendChild(h('p', 'base-hint', t(lang, 'gear.officialBaseHint')));
  }
  card.appendChild(baseSection);

  const jobs = gearJobNames(itemRecord);
  const jobsSection = h('div', 'detail-section');
  jobsSection.appendChild(h('div', 'detail-label', t(lang, 'gear.jobs')));
  const jobList = h('div', 'chip-list');
  if (!itemRecord) {
    jobList.appendChild(h('span', 'chip', t(lang, 'gear.notProvided')));
  } else if (jobs.length === 0) {
    jobList.appendChild(h('span', 'chip', t(lang, 'gear.allJobs')));
  } else {
    for (const job of jobs) jobList.appendChild(h('span', 'chip', job));
  }
  jobsSection.appendChild(jobList);
  card.appendChild(jobsSection);

  const effects = gearEffects(itemRecord, lang);
  const effectsSection = h('div', 'detail-section');
  effectsSection.appendChild(h('div', 'detail-label', t(lang, 'gear.effectsTitle')));
  if (!itemRecord) {
    effectsSection.appendChild(h('p', 'empty-note', t(lang, 'gear.notProvided')));
  } else if (effects.length === 0) {
    effectsSection.appendChild(h('p', 'empty-note', t(lang, 'gear.noEffects')));
  } else {
    const effectList = h('ul', 'effect-list');
    for (const line of effects) effectList.appendChild(h('li', 'effect-line', line));
    effectsSection.appendChild(effectList);
  }
  card.appendChild(effectsSection);

  const tierNumber = gearClampTier(fieldPresent(entry, 'tier') ? entry.tier : 1);
  const tierRows = Array.from({ length: 12 }, (_, index) => ({
    tier: index + 1,
    lines: gearTierEffects(itemRecord, index + 1, lang),
  }));
  const tierSection = h('div', 'detail-section');
  tierSection.appendChild(h('div', 'detail-label', t(lang, 'gear.tierEffectsTitle')));
  if (!itemRecord) {
    tierSection.appendChild(h('p', 'empty-note', t(lang, 'gear.notProvided')));
  } else if (tierRows.every((row) => row.lines.length === 0)) {
    tierSection.appendChild(h('p', 'empty-note', t(lang, 'gear.noTierEffects')));
  } else {
    const tierList = h('div', 'tier-effect-list');
    for (const row of tierRows) {
      const block = h('div', `tier-effect-row${row.tier === tierNumber ? ' is-current' : ''}`);
      const label = h('div', 'tier-effect-label', t(lang, 'gear.tierN', { tier: row.tier }));
      if (row.tier === tierNumber) label.appendChild(h('span', 'tier-current', t(lang, 'gear.currentTier')));
      block.appendChild(label);
      if (row.lines.length === 0) {
        block.appendChild(h('p', 'empty-note', t(lang, 'gear.noTierEffects')));
      } else {
        const list = h('ul', 'effect-list');
        for (const line of row.lines) list.appendChild(h('li', 'effect-line', line));
        block.appendChild(list);
      }
      tierList.appendChild(block);
    }
    tierSection.appendChild(tierList);
  }
  card.appendChild(tierSection);

  const affixSection = h('div', 'detail-section');
  affixSection.appendChild(h('div', 'detail-label', t(lang, 'gear.affixesTitle')));
  if (!fieldPresent(entry, 'affixes')) {
    affixSection.appendChild(h('p', 'empty-note', t(lang, 'field.missing')));
  } else if (!Array.isArray(entry.affixes)) {
    affixSection.appendChild(rawNode(entry.affixes));
  } else if (entry.affixes.length === 0) {
    affixSection.appendChild(h('p', 'empty-note', t(lang, 'field.none')));
  } else {
    const grid = h('div', 'affix-grid');
    for (const affix of entry.affixes) {
      const row = h('div', 'affix-row');
      row.appendChild(h('span', 'affix-text', gearAffixText(affix, lookup)));
      grid.appendChild(row);
    }
    affixSection.appendChild(grid);
  }
  card.appendChild(affixSection);

  const cardsSection = h('div', 'detail-section');
  cardsSection.appendChild(h('div', 'detail-label', t(lang, 'gear.cardsTitle')));
  if (!fieldPresent(entry, 'cards')) {
    cardsSection.appendChild(h('p', 'empty-note', t(lang, 'field.missing')));
  } else if (!Array.isArray(entry.cards)) {
    cardsSection.appendChild(rawNode(entry.cards));
  } else {
    const cards = entry.cards.filter((card) => card !== null && card !== undefined && card !== '');
    if (cards.length === 0) {
      cardsSection.appendChild(h('p', 'empty-note', t(lang, 'field.none')));
    } else {
      const list = h('div', 'card-list');
      for (const card of cards) {
        const resolved = resolveGearCard(card, lookup);
        const cardRec = resolved.record;
        const lookupId = resolved.lookupId;
        const cardName = cardRec
          ? (gearName(cardRec) || cardRec.en || (lookupId !== null ? `#${lookupId}` : t(lang, 'gear.unknown')))
          : (lookupId !== null ? `#${lookupId}` : compactValueText(card));
        const row = lookupId !== null ? document.createElement('a') : h('div');
        row.className = 'card-link';
        if (lookupId !== null) {
          row.href = `wiki.html#wiki/cards/${encodeURIComponent(lookupId)}`;
          row.target = '_blank';
          row.rel = 'noopener';
        }
        const thumb = h('span', 'card-thumb');
        let thumbPath = cardRec ? (cardRec.thumb || cardRec.image) : '';
        if (!thumbPath && resolved.base !== null && lookup && lookup.cards && isPlainObject(lookup.cards[String(resolved.base)])) {
          const baseRec = lookup.cards[String(resolved.base)];
          thumbPath = baseRec.thumb || baseRec.image || '';
        }
        if (thumbPath) {
          const img = document.createElement('img');
          img.src = `./data/wiki/${thumbPath}`;
          img.alt = '';
          img.loading = 'lazy';
          img.decoding = 'async';
          thumb.appendChild(img);
        }
        row.appendChild(thumb);
        const text = h('span', 'card-text');
        text.appendChild(h('span', 'card-name', cardName));
        const idParts = [];
        if (lookupId !== null) idParts.push(`#${lookupId}`);
        if (cardRec && cardRec.compound) idParts.push(gearCompoundLabel(cardRec.compound));
        if (lookupId !== null && !cardRec) idParts.push(t(lang, 'gear.unknown'));
        else if (cardRec && !gearHasChinese(cardRec.name) && !gearHasChinese(cardRec.nameS)) {
          idParts.push(t(lang, 'wiki.notPublished'));
        }
        if (idParts.length > 0) text.appendChild(h('span', 'card-id', idParts.join(' · ')));
        const cardEffects = gearEffects(cardRec, lang);
        if (cardEffects.length > 0) {
          const effectList = h('ul', 'card-effects');
          for (const line of cardEffects) effectList.appendChild(h('li', 'card-effect', line));
          text.appendChild(effectList);
        }
        row.appendChild(text);
        if (lookupId !== null) {
          const tail = h('span', 'link-tail');
          tail.appendChild(document.createTextNode(t(lang, 'drawer.cardWiki')));
          tail.appendChild(document.createTextNode(' '));
          const arrow = document.createElement('span');
          arrow.setAttribute('aria-hidden', 'true');
          arrow.textContent = '↗';
          tail.appendChild(arrow);
          row.appendChild(tail);
        }
        list.appendChild(row);
      }
      cardsSection.appendChild(list);
    }
  }
  card.appendChild(cardsSection);

  const flags = itemRecord && Array.isArray(itemRecord.flags) ? itemRecord.flags : [];
  if (flags.length > 0 || itemRecord) {
    const footer = h('div', 'detail-footer');
    const flagGroup = h('div', 'flag-group');
    if (flags.length > 0) {
      flagGroup.appendChild(h('span', 'flag-label', t(lang, 'gear.flags')));
      for (const flag of flags) {
        const chip = h('span', 'chip', typeof flag === 'string' || typeof flag === 'number' ? flag : compactValueText(flag));
        flagGroup.appendChild(chip);
      }
    }
    footer.appendChild(flagGroup);
    if (itemRecord && rawId !== null && rawId !== undefined) {
      const link = document.createElement('a');
      link.className = 'wiki-link';
      link.href = `wiki.html#wiki/equipment/${encodeURIComponent(rawId)}`;
      link.target = '_blank';
      link.rel = 'noopener';
      link.appendChild(document.createTextNode(`${t(lang, 'gear.viewWiki')} `));
      const arrow = document.createElement('span');
      arrow.setAttribute('aria-hidden', 'true');
      arrow.textContent = '↗';
      link.appendChild(arrow);
      footer.appendChild(link);
    }
    card.appendChild(footer);
  }

  appendFold(card, t(lang, 'gear.rawFields'), itemRecord ? Object.assign({}, entry, itemRecord) : entry, 'raw-fold');
  host.appendChild(card);
}

function buildGearSection(rawP) {
  const p = isPlainObject(rawP) ? rawP : {};
  const lang = state.lang;
  const page = makeDrawerPage('gear');
  if (!fieldPresent(p, 'gear')) {
    appendSectionHead(page, t(lang, 'drawer.gearSection'), { first: true });
    page.appendChild(h('p', 'empty-note', t(lang, 'field.missing')));
    appendFold(page, t(lang, 'drawer.gearRaw'), { gear: null });
    return page;
  }
  if (!Array.isArray(p.gear)) {
    appendSectionHead(page, t(lang, 'drawer.gearSection'), { first: true });
    page.appendChild(rawNode(p.gear));
    appendFold(page, t(lang, 'drawer.gearRaw'), { gear: p.gear });
    return page;
  }
  appendSectionHead(page, t(lang, 'drawer.gearSection'), {
    first: true,
    count: t(lang, 'gear.count', { n: p.gear.length }),
  });
  if (p.gear.length === 0) {
    page.appendChild(h('p', 'empty-note', t(lang, 'field.empty')));
    appendFold(page, t(lang, 'drawer.gearRaw'), { gear: [] });
    return page;
  }
  const lookup = gearLookupReady();
  if (!lookup) {
    appendLookupState(page);
    appendFold(page, t(lang, 'drawer.gearRaw'), { gear: p.gear });
    return page;
  }

  const bySlot = new Map();
  const extras = [];
  for (const entry of p.gear) {
    if (isPlainObject(entry) && typeof entry.slot === 'string' && entry.slot !== '' && !bySlot.has(entry.slot)) {
      bySlot.set(entry.slot, entry);
    } else {
      extras.push(entry);
    }
  }
  if (bySlot.size === 0) {
    page.appendChild(rawNode(p.gear));
    appendFold(page, t(lang, 'drawer.gearRaw'), { gear: p.gear });
    return page;
  }

  let selected = state.drawer.gearSlot;
  if (!selected || !bySlot.has(selected)) {
    selected = GEAR_SLOT_ORDER.find((slot) => bySlot.has(slot)) || bySlot.keys().next().value;
  }
  state.drawer.gearSlot = selected;

  const grid = h('div', 'drawer-gear-grid');
  grid.id = 'gearGrid';
  grid.setAttribute('role', 'group');
  grid.setAttribute('aria-label', t(lang, 'gear.slots'));
  const detailHost = h('div', 'drawer-gear-detail');
  detailHost.id = 'gearDetail';

  for (const slot of GEAR_SLOT_ORDER) {
    const entry = bySlot.get(slot);
    const isSelected = Boolean(entry) && slot === selected;
    const button = h('button', `gear-slot${isSelected ? ' is-selected' : ''}${entry ? '' : ' is-empty'}`);
    button.type = 'button';
    button.dataset.slot = slot;
    button.dataset.gearSlot = slot;
    button.setAttribute('aria-pressed', isSelected ? 'true' : 'false');
    const thumb = h('span', 'gear-thumb');
    const text = h('span', 'gear-text');
    if (!entry) {
      button.disabled = true;
      button.setAttribute('aria-label', `${slotLabel(slot)} · ${t(lang, 'gear.emptySlot')}`);
      thumb.textContent = '';
      text.appendChild(h('span', 'slot-label', slotLabel(slot)));
      text.appendChild(h('span', 'slot-name', t(lang, 'gear.emptySlot')));
      button.appendChild(thumb);
      button.appendChild(text);
      grid.appendChild(button);
      continue;
    }
    const rawId = fieldPresent(entry, 'itemId') ? entry.itemId : (fieldPresent(entry, 'id') ? entry.id : null);
    const lookupRec = rawId !== null && rawId !== undefined ? lookup.equipment[String(rawId)] : null;
    const record = isPlainObject(lookupRec) ? lookupRec : null;
    appendGearIcon(thumb, record);
    const name = record
      ? (gearName(record) || record.en || t(lang, 'gear.unknown'))
      : (rawId !== null && rawId !== undefined ? `#${rawId}` : t(lang, 'gear.unknown'));
    text.appendChild(h('span', 'slot-label', slotLabel(slot)));
    text.appendChild(h('span', 'slot-name', name));
    const meta = [];
    if (fieldPresent(entry, 'refine')) meta.push(`+${compactValueText(entry.refine)}`);
    if (fieldPresent(entry, 'quality')) meta.push(gearQualityName(entry.quality));
    if (!record) meta.push(t(lang, 'gear.unknown'));
    if (meta.length > 0) text.appendChild(h('span', 'slot-meta', meta.join(' · ')));
    button.appendChild(thumb);
    button.appendChild(text);
    button.addEventListener('click', () => {
      if (state.drawer.gearSlot === slot) return;
      state.drawer.gearSlot = slot;
      writeUrl({ push: true });
      for (const sibling of grid.querySelectorAll('.gear-slot')) {
        const on = sibling.dataset.slot === slot;
        sibling.classList.toggle('is-selected', on);
        sibling.setAttribute('aria-pressed', on ? 'true' : 'false');
      }
      renderGearDetail(detailHost, entry, lookup, rawId);
    });
    grid.appendChild(button);
  }
  page.appendChild(grid);
  const selectedEntry = bySlot.get(selected) || null;
  const selectedRawId = selectedEntry
    ? (fieldPresent(selectedEntry, 'itemId') ? selectedEntry.itemId : (fieldPresent(selectedEntry, 'id') ? selectedEntry.id : null))
    : null;
  renderGearDetail(detailHost, selectedEntry, lookup, selectedRawId);
  page.appendChild(detailHost);
  if (extras.length > 0) appendFold(page, t(lang, 'gear.rawFallback'), extras);
  return page;
}

/* ---------- Stats ---------- */

function buildStatsSection(rawP) {
  const lang = state.lang;
  const p = isPlainObject(rawP) ? rawP : {};
  const page = makeDrawerPage('stats');
  if (!fieldPresent(p, 'stats')) {
    appendSectionHead(page, t(lang, 'drawer.tab.stats'), { first: true });
    page.appendChild(h('p', 'empty-note', t(lang, 'field.missing')));
    appendFold(page, t(lang, 'drawer.rawData'), { stats: null });
    return page;
  }
  if (!isPlainObject(p.stats)) {
    appendSectionHead(page, t(lang, 'drawer.tab.stats'), { first: true });
    page.appendChild(rawNode(p.stats));
    appendFold(page, t(lang, 'drawer.rawData'), { stats: p.stats });
    return page;
  }
  const entries = Object.entries(p.stats);
  if (entries.length === 0) {
    appendSectionHead(page, t(lang, 'drawer.tab.stats'), { first: true });
    page.appendChild(h('p', 'empty-note', t(lang, 'field.empty')));
    appendFold(page, t(lang, 'drawer.rawData'), { stats: {} });
    return page;
  }
  entries.sort((a, b) => {
    const ia = STAT_ORDER.indexOf(a[0]);
    const ib = STAT_ORDER.indexOf(b[0]);
    if (ia === -1 && ib === -1) return a[0].localeCompare(b[0]);
    if (ia === -1) return 1;
    if (ib === -1) return -1;
    return ia - ib;
  });
  appendSectionHead(page, t(lang, 'drawer.tab.stats'), { first: true });
  const grid = h('div', 'stat-grid');
  for (const [key, value] of entries) {
    const cell = h('div', 'stat-cell');
    cell.appendChild(h('span', 'stat-label', statLabel(key)));
    cell.appendChild(h('span', 'stat-value', compactValueText(value)));
    grid.appendChild(cell);
  }
  page.appendChild(grid);
  appendFold(page, t(lang, 'drawer.rawData'), p.stats);
  return page;
}

/* ---------- Talents & skills ---------- */

function buildTalentsSection(rawP) {
  const lang = state.lang;
  const p = isPlainObject(rawP) ? rawP : {};
  const page = makeDrawerPage('talents');
  const missing = [];
  const rawObj = {};

  const extras = ['spec', 'specs', 'jobLvOf', 'skills'];
  const talentsPresent = fieldPresent(p, 'talents');
  const talentsIsObject = talentsPresent && isPlainObject(p.talents);
  const talentEntries = talentsIsObject ? Object.entries(p.talents) : [];

  for (const key of ['spec', 'specs', 'jobLvOf']) {
    if (!fieldPresent(p, key)) missing.push(fieldLabel(key));
  }
  if (!talentsPresent) missing.push(fieldLabel('talents'));
  if (!fieldPresent(p, 'skills')) missing.push(fieldLabel('skills'));

  if (talentEntries.length > 0) {
    const lookup = gearLookupReady();
    if (!lookup) {
      appendLookupState(page);
    } else {
      const groups = [];
      const byKey = new Map();
      const fullGroups = [];
      for (const [id, rank] of talentEntries) {
        const recRaw = lookup.talents ? lookup.talents[id] : null;
        const record = isPlainObject(recRaw) ? recRaw : null;
        const jobId = record && record.jobId !== null && record.jobId !== undefined ? String(record.jobId) : '';
        const branchRaw = record ? (record.branch === null || record.branch === undefined ? '' : String(record.branch)) : '';
        let groupKey = 'unknown';
        if (record) groupKey = `${jobId}::${branchRaw}`;
        let group = byKey.get(groupKey);
        if (!group) {
          const jobName = record ? jobDisplayName(jobId) : '';
          let branchName = '';
          if (record) {
            const branchRec = {
              name: typeof record.branchName === 'string' ? record.branchName : '',
              nameS: typeof record.branchNameS === 'string' ? record.branchNameS : '',
              en: branchRaw,
            };
            branchName = gearName(branchRec) || branchRaw;
          }
          group = {
            key: groupKey,
            jobName: jobName || (record ? '' : t(lang, 'talent.unknownGroup')),
            branchName,
            items: [],
          };
          byKey.set(groupKey, group);
          groups.push(group);
        }
        const name = record ? (gearName(record) || record.en || String(id)) : String(id);
        const levelText = t(lang, 'talent.rank', { rank: compactValueText(rank) });
        group.items.push({ name, levelText });
      }

      const summary = h('div', 'talent-summary');
      const summaryLeft = h('span');
      summaryLeft.appendChild(h('strong', '', String(talentEntries.length)));
      summaryLeft.appendChild(document.createTextNode(` ${t(lang, 'talent.summaryRest', { groups: groups.length })}`));
      summary.appendChild(summaryLeft);
      summary.appendChild(h('span', 'section-count', t(lang, 'talent.groupedBy')));
      page.appendChild(summary);

      const groupsHost = h('div', 'talent-groups');
      let index = 0;
      for (const group of groups) {
        const details = h('details', 'talent-group');
        if (index === 0) details.open = true;
        const sum = h('summary');
        let titleText = group.jobName || t(lang, 'talent.unknownGroup');
        if (group.jobName && group.branchName) {
          const title = h('span', 'tg-title');
          title.appendChild(document.createTextNode(group.jobName));
          title.appendChild(h('span', 'tg-dot', '·'));
          title.appendChild(document.createTextNode(group.branchName));
          sum.appendChild(title);
        } else if (group.jobName) {
          sum.appendChild(h('span', 'tg-title', group.jobName));
        } else {
          sum.appendChild(h('span', 'tg-title', titleText));
        }
        const right = h('span', 'tg-right');
        right.appendChild(h('span', 'tg-count', t(lang, 'talent.groupItems', { n: group.items.length })));
        right.appendChild(chevronNode());
        sum.appendChild(right);
        details.appendChild(sum);
        const grid = h('div', 'talent-grid');
        for (const item of group.items) {
          const row = h('div', 'talent-row');
          row.appendChild(h('span', 'talent-name', item.name));
          row.appendChild(h('span', 'talent-level', item.levelText));
          grid.appendChild(row);
        }
        details.appendChild(grid);
        groupsHost.appendChild(details);
        index += 1;
      }
      page.appendChild(groupsHost);
    }
  }

  const extraRows = [];
  for (const key of extras) {
    if (fieldPresent(p, key)) {
      extraRows.push([fieldLabel(key), compactValueText(p[key])]);
    }
  }
  if (extraRows.length > 0) {
    appendSectionHead(page, t(lang, 'talent.extra'));
    appendRowsCard(page, extraRows);
  }
  for (const key of ['spec', 'specs', 'jobLvOf', 'talents', 'skills']) {
    if (fieldPresent(p, key)) rawObj[key] = p[key];
  }
  appendMissingFold(page, missing);
  appendFold(page, t(lang, 'drawer.rawData'), rawObj);
  return page;
}

/* ---------- Pet & record ---------- */

function buildPetSection(raw) {
  const lang = state.lang;
  const p = isPlainObject(raw.p) ? raw.p : {};
  const look = isPlainObject(raw.look) ? raw.look : {};
  const page = makeDrawerPage('pet');
  const lookup = gearLookupReady();
  const missing = [];
  const rawObj = {};
  const petPresent = fieldPresent(p, 'pet') || fieldPresent(look, 'pet');
  let petValue = fieldPresent(p, 'pet') ? p.pet : (fieldPresent(look, 'pet') ? look.pet : null);
  if (isPlainObject(petValue) && fieldPresent(petValue, 'id')) petValue = petValue.id;
  if (petPresent) {
    rawObj.pet = petValue;
    const petId = typeof petValue === 'object' || petValue === null ? '' : String(petValue);
    const recRaw = petId !== '' && lookup && lookup.pets ? lookup.pets[petId] : null;
    const record = isPlainObject(recRaw) ? recRaw : null;
    const petName = record ? (gearName(record) || record.en || petId) : (petId || compactValueText(petValue));
    const card = h('div', 'pet-card');
    const icon = h('span', 'pet-icon');
    if (record && record.icon) {
      const img = document.createElement('img');
      img.src = `./data/wiki/${record.icon}`;
      img.alt = '';
      img.loading = 'lazy';
      img.decoding = 'async';
      icon.appendChild(img);
    }
    card.appendChild(icon);
    const info = h('div', 'pet-info');
    info.appendChild(h('h3', 'pet-name', petName));
    if (record && record.en && record.en !== petName) info.appendChild(h('span', 'pet-en', record.en));
    card.appendChild(info);
    card.appendChild(h('span', 'chip', t(lang, 'pet.tag')));
    page.appendChild(card);
  } else {
    missing.push(fieldLabel('pet'));
  }

  const recordPresent = fieldPresent(p, 'record');
  const recordObject = recordPresent && isPlainObject(p.record) ? p.record : null;
  appendSectionHead(page, t(lang, 'pet.recordsTitle'), { first: !petPresent });
  const recordKeys = ['stage', 'bestLevel', 'bestTime', 'bestKills', 'totalKills', 'runs', 'wins', 'mvps', 'mvpsDefeated'];
  const rows = [];
  if (!recordPresent) {
    missing.push(fieldLabel('record'));
  } else if (!recordObject) {
    page.appendChild(rawNode(p.record));
    rawObj.record = p.record;
  } else {
    rawObj.record = p.record;
    for (const key of recordKeys) {
      if (fieldPresent(p.record, key)) rows.push([fieldLabel(key), compactValueText(p.record[key])]);
      else missing.push(fieldLabel(key));
    }
    const recExtras = extrasOf(p.record, KNOWN_RECORD_KEYS);
    for (const [key, value] of Object.entries(recExtras)) {
      rows.push([key, compactValueText(value)]);
    }
  }
  if (rows.length > 0) appendRowsCard(page, rows);
  appendMissingFold(page, missing);
  appendFold(page, t(lang, 'drawer.rawData'), rawObj);
  return page;
}

/* ---------- Appearance ---------- */

function buildAppearanceSection(raw) {
  const lang = state.lang;
  const p = isPlainObject(raw.p) ? raw.p : {};
  const look = isPlainObject(raw.look) ? raw.look : null;
  const page = makeDrawerPage('appearance');
  const missing = [];
  const rows = [];
  const rawObj = {};
  rawObj.look = raw.look === undefined ? null : raw.look;

  const lookKeys = ['gender', 'hair', 'hairColor', 'cloth'];
  if (!look) {
    for (const key of lookKeys) missing.push(fieldLabel(key));
  } else {
    for (const key of lookKeys) {
      if (!fieldPresent(look, key)) {
        missing.push(fieldLabel(key));
      } else if (key === 'gender') {
        rows.push([fieldLabel(key), genderText(look[key])]);
      } else {
        rows.push([fieldLabel(key), compactValueText(look[key])]);
      }
    }
  }
  if (rows.length > 0) {
    appendSectionHead(page, t(lang, 'appearance.baseTitle'), { first: true });
    appendRowsCard(page, rows);
  }
  if (fieldPresent(p, 'cos')) {
    rawObj.cos = p.cos;
    const cosRows = [];
    if (!isPlainObject(p.cos)) {
      cosRows.push([fieldLabel('cos'), compactValueText(p.cos)]);
    } else {
      for (const key of ['head_top', 'head_mid', 'head_low']) {
        if (fieldPresent(p.cos, key)) cosRows.push([slotLabel(key), compactValueText(p.cos[key])]);
        else missing.push(`${fieldLabel('cos')} · ${slotLabel(key)}`);
      }
      for (const [key, value] of Object.entries(extrasOf(p.cos, KNOWN_COS_KEYS))) {
        cosRows.push([key, compactValueText(value)]);
      }
    }
    if (cosRows.length > 0) {
      appendSectionHead(page, fieldLabel('cos'), { first: !rows.length });
      appendRowsCard(page, cosRows);
    }
  } else {
    missing.push(fieldLabel('cos'));
  }
  appendMissingFold(page, missing);
  appendFold(page, t(lang, 'drawer.rawData'), rawObj);
  return page;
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

function syncDrawerTabLabels(lang) {
  if (!D.drawerTabs) return;
  let buttons = D.drawerTabs.querySelectorAll('[role="tab"]');
  if (buttons.length !== DRAWER_TABS.length) {
    const fragment = document.createDocumentFragment();
    for (const id of DRAWER_TABS) {
      const button = document.createElement('button');
      button.type = 'button';
      button.className = 'drawer-tab';
      button.id = `drawer-tab-${id}`;
      button.dataset.tab = id;
      button.setAttribute('role', 'tab');
      button.setAttribute('aria-controls', `drawer-page-${id}`);
      button.textContent = t(lang, `drawer.tab.${id}`);
      fragment.appendChild(button);
    }
    D.drawerTabs.replaceChildren(fragment);
    buttons = D.drawerTabs.querySelectorAll('[role="tab"]');
  }
  for (const button of buttons) {
    const label = t(lang, `drawer.tab.${button.dataset.tab}`);
    if (button.textContent !== label) button.textContent = label;
  }
}

function showDrawerTab(id) {
  const d = state.drawer;
  if (d.kind !== 'full' || !DRAWER_TABS.includes(id)) return;
  if (d.tab === id && !d.gearSlot) return;
  const body = D.drawerBody;
  const oldPage = body.querySelector('.drawer-page.is-active');
  if (oldPage) d.scrollTops[d.tab] = body.scrollTop;
  d.tab = id;
  d.gearSlot = null;
  writeUrl({ push: true });
  if (D.drawerTabs) {
    for (const button of D.drawerTabs.querySelectorAll('[role="tab"]')) {
      const on = button.dataset.tab === id;
      button.setAttribute('aria-selected', on ? 'true' : 'false');
      button.tabIndex = on ? 0 : -1;
    }
  }
  for (const page of body.querySelectorAll('.drawer-page')) {
    page.classList.toggle('is-active', page.dataset.page === id);
  }
  body.scrollTop = d.scrollTops[id] || 0;
  const active = D.drawerTabs ? D.drawerTabs.querySelector('[aria-selected="true"]') : null;
  if (active && D.drawerTabs.scrollWidth > D.drawerTabs.clientWidth + 1 && active.scrollIntoView) {
    const reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    active.scrollIntoView({ block: 'nearest', inline: 'center', behavior: reduced ? 'auto' : 'smooth' });
  }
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

  const full = d.kind === 'full' && isPlainObject(d.data);
  syncDrawerTabLabels(lang);
  if (D.drawerTabsWrap) {
    D.drawerTabsWrap.hidden = !full;
    D.drawerTabsWrap.style.display = full ? '' : 'none';
  }
  if (!DRAWER_TABS.includes(d.tab)) d.tab = 'overview';

  const activeBefore = document.activeElement;
  const focusWasInBody = Boolean(activeBefore && D.drawerBody.contains(activeBefore));
  const samePlayer = d.renderedPlayer === d.player;
  const previousScroll = D.drawerBody.scrollTop;
  if (full && samePlayer && D.drawerBody.querySelector('.drawer-page')) {
    d.scrollTops[d.tab] = previousScroll;
  }
  if (!d.scrollTops || typeof d.scrollTops !== 'object') d.scrollTops = {};
  const fragment = document.createDocumentFragment();

  if (d.notice) appendDrawerNotice(fragment);
  if (full) {
    const raw = d.data;
    const pages = [
      buildOverviewSection(raw),
      buildGearSection(raw.p),
      buildStatsSection(raw.p),
      buildTalentsSection(raw.p),
      buildPetSection(raw),
      buildAppearanceSection(raw),
    ];
    for (const page of pages) {
      if (page.dataset.page === d.tab) page.classList.add('is-active');
      fragment.appendChild(page);
    }
  } else if (d.kind === 'empty') {
    appendDrawerState(fragment, t(lang, 'drawer.state.okOnly.title'), t(lang, 'drawer.state.okOnly.body'));
    if (d.emptyRaw && typeof d.emptyRaw === 'object') {
      appendFold(fragment, t(lang, 'drawer.rawResponse'), d.emptyRaw);
    }
  } else if (d.error) {
    const copy = inspectErrorCopy(d.error);
    appendDrawerState(fragment, copy.title, copy.body, { retry: true });
  } else {
    appendDrawerState(fragment, t(lang, 'drawer.loading.title'), t(lang, 'drawer.loading.body'), { loading: true });
  }

  D.drawerBody.replaceChildren(fragment);
  if (full) D.drawerBody.scrollTop = samePlayer ? (d.scrollTops[d.tab] || 0) : 0;
  else D.drawerBody.scrollTop = 0;
  if (D.drawerTabs) {
    for (const button of D.drawerTabs.querySelectorAll('[role="tab"]')) {
      const on = full && button.dataset.tab === d.tab;
      button.setAttribute('aria-selected', on ? 'true' : 'false');
      button.tabIndex = on ? 0 : -1;
    }
  }
  d.renderedPlayer = d.player;
  if (full) loadGearLookupForDrawer();
  if (focusWasInBody) {
    if (full && D.drawerTabs) {
      const active = D.drawerTabs.querySelector('[aria-selected="true"]');
      if (active) active.focus({ preventScroll: true });
      else D.drawerClose.focus({ preventScroll: true });
    } else {
      D.drawerClose.focus({ preventScroll: true });
    }
  }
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

function openDrawer(
  name,
  { updateUrl = true, trigger = null, tab = 'overview', slot = null, fromUrl = false } = {},
) {
  if (!isValidPlayerName(name)) return;
  const d = state.drawer;
  const nextTab = DRAWER_TABS.includes(tab) ? tab : 'overview';
  const nextSlot = nextTab === 'gear' && slot && /^[a-z][a-z0-9_]{0,23}$/.test(slot) ? slot : null;
  if (d.open && d.player === name) {
    const changed = d.tab !== nextTab || d.gearSlot !== nextSlot;
    d.tab = nextTab;
    d.gearSlot = nextSlot;
    if (changed) {
      d.scrollTops = {};
      renderDrawer();
    }
    if (updateUrl) writeUrl({ push: true });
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
    d.returnFocus = trigger || findPlayerTrigger(name) || D.rankPanel;
    setBackgroundInert(true);
    D.drawerLayer.hidden = false;
    document.documentElement.classList.add('drawer-open');
  }
  if (fromUrl) d.historyPushed = false;

  d.tab = nextTab;
  d.gearSlot = nextSlot;
  if (updateUrl) writeUrl({ push: true });
  d.scrollTops = {};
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
  d.tab = 'overview';
  d.scrollTops = {};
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
  const url = new URL(window.location.href);
  const rawPlayer = url.searchParams.get('player');
  const d = state.drawer;
  const known = rawPlayer !== null && dataRows(state.data).some((row) => row && row.name === rawPlayer);
  if (known && isValidPlayerName(rawPlayer)) {
    if (!(d.open && d.player === rawPlayer)) {
      const tab = state.pendingTab || url.searchParams.get('tab');
      const slot = state.pendingSlot || url.searchParams.get('slot');
      state.pendingTab = null;
      state.pendingSlot = null;
      openDrawer(rawPlayer, {
        updateUrl: false,
        tab: DRAWER_TABS.includes(tab) ? tab : 'overview',
        slot: slot && /^[a-z][a-z0-9_]{0,23}$/.test(slot) ? slot : null,
        fromUrl: true,
      });
    } else {
      state.pendingTab = null;
      state.pendingSlot = null;
    }
    return;
  }
  if (d.open && !d.player) {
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
  if (event.key === 'Escape' && state.mobilePanel) {
    event.preventDefault();
    closeMobilePanels();
    return;
  }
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
  const url = new URL(window.location.href);
  const rawPlayer = url.searchParams.get('player');
  closeMobilePanels();
  if (rawPlayer === null || !isValidPlayerName(rawPlayer)) {
    if (d.open) closeDrawer({ updateUrl: false, restoreFocus: true });
    return;
  }
  const tab = url.searchParams.get('tab');
  const slot = url.searchParams.get('slot');
  const nextTab = DRAWER_TABS.includes(tab) ? tab : 'overview';
  const nextSlot = nextTab === 'gear' && slot && /^[a-z][a-z0-9_]{0,23}$/.test(slot) ? slot : null;
  if (!(d.open && d.player === rawPlayer)) {
    openDrawer(rawPlayer, { updateUrl: false, tab: nextTab, slot: nextSlot, fromUrl: true });
    d.historyPushed = true;
    return;
  }
  if (d.tab !== nextTab || d.gearSlot !== nextSlot) {
    d.tab = nextTab;
    d.gearSlot = nextSlot;
    d.scrollTops = {};
    renderDrawer();
  }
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

function setMobilePanel(name) {
  const next = name === 'filters' || name === 'more' ? name : null;
  state.mobilePanel = next;
  D.mobileFiltersBtn.setAttribute('aria-expanded', String(next === 'filters'));
  D.mobileMoreBtn.setAttribute('aria-expanded', String(next === 'more'));
  D.mobileFiltersPanel.hidden = next !== 'filters';
  D.mobileMorePanel.hidden = next !== 'more';
  document.documentElement.classList.toggle('mobile-panel-open', Boolean(next));
}

function closeMobilePanels() {
  if (state.mobilePanel) setMobilePanel(null);
}

async function copyDrawerLink() {
  const url = window.location.href;
  let copied = false;
  try {
    if (navigator.clipboard && typeof navigator.clipboard.writeText === 'function') {
      await navigator.clipboard.writeText(url);
      copied = true;
    }
  } catch (_) {
    /* Clipboard API unavailable: fall back to a temporary selection. */
  }
  if (!copied) {
    const field = document.createElement('textarea');
    field.value = url;
    field.setAttribute('readonly', '');
    field.style.position = 'fixed';
    field.style.opacity = '0';
    document.body.appendChild(field);
    field.select();
    try {
      copied = document.execCommand('copy');
    } catch (_) {
      copied = false;
    }
    field.remove();
  }
  if (copied) announce(t(state.lang, 'ui.copied'));
}

function bindEvents() {
  document.querySelector('.site-header').addEventListener('click', (event) => {
    const button = event.target && event.target.closest
      ? event.target.closest('button[data-lang]')
      : null;
    if (!button) return;
    const next = button.dataset.lang;
    closeMobilePanels();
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
    renderControls();
    D.mobileThemeSelect.value = state.theme;
  });

  D.mobileThemeSelect.addEventListener('change', () => {
    state.theme = normalizeTheme(D.mobileThemeSelect.value);
    writeStored(STORAGE_KEYS.theme, state.theme);
    applyTheme();
    renderControls();
    D.themeSelect.value = state.theme;
  });

  D.mobileFiltersBtn.addEventListener('click', () => {
    setMobilePanel(state.mobilePanel === 'filters' ? null : 'filters');
  });
  D.mobileMoreBtn.addEventListener('click', () => {
    setMobilePanel(state.mobilePanel === 'more' ? null : 'more');
  });
  D.mobileFiltersDone.addEventListener('click', () => {
    closeMobilePanels();
    D.mobileFiltersBtn.focus();
  });
  D.mobileCatSelect.addEventListener('change', () => {
    selectCategory(D.mobileCatSelect.value);
  });
  D.mobileJobSelect.addEventListener('change', () => {
    selectJob(D.mobileJobSelect.value);
  });
  document.addEventListener('click', (event) => {
    if (!state.mobilePanel) return;
    if (event.target.closest && event.target.closest('.site-header')) return;
    closeMobilePanels();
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
  D.drawerShare.addEventListener('click', () => {
    copyDrawerLink();
  });
  D.drawerRefresh.addEventListener('click', () => {
    const player = state.drawer.player;
    if (!player || state.drawer.loading) return;
    loadInspect(player, { force: true, reason: 'refresh' });
  });
  if (D.drawerTabs) {
    D.drawerTabs.addEventListener('click', (event) => {
      const button = event.target && event.target.closest
        ? event.target.closest('[role="tab"]')
        : null;
      if (!button || !D.drawerTabs.contains(button)) return;
      showDrawerTab(button.dataset.tab);
    });
    D.drawerTabs.addEventListener('keydown', (event) => {
      const button = event.target && event.target.closest
        ? event.target.closest('[role="tab"]')
        : null;
      if (!button || !D.drawerTabs.contains(button)) return;
      if (state.drawer.kind !== 'full') return;
      const current = DRAWER_TABS.indexOf(state.drawer.tab);
      let next = -1;
      if (event.key === 'ArrowRight') next = (current + 1) % DRAWER_TABS.length;
      else if (event.key === 'ArrowLeft') next = (current - 1 + DRAWER_TABS.length) % DRAWER_TABS.length;
      else if (event.key === 'Home') next = 0;
      else if (event.key === 'End') next = DRAWER_TABS.length - 1;
      else return;
      event.preventDefault();
      const nextId = DRAWER_TABS[next];
      showDrawerTab(nextId);
      const nextButton = D.drawerTabs.querySelector(`[data-tab="${nextId}"]`);
      if (nextButton) nextButton.focus();
    });
  }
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
