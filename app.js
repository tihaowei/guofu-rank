import {
  SUPPORTED_LANGS,
  THEMES,
  CATS,
  JOB_FILTERS,
  normalizeLang,
  normalizeTheme,
  t,
  catLabel,
  catDesc,
  jobLabel,
  isCat,
  isJobFilter,
} from './i18n.js?v=1fd76bb4b5';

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
  'skipLink', 'brandLink', 'brandName', 'brandSub',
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
  'footerSource', 'buildVersion',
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

function readInitialQuery() {
  const url = new URL(window.location.href);
  const rawCat = url.searchParams.get('cat');
  const rawJob = url.searchParams.get('job');
  let invalid = false;

  if (rawCat !== null) {
    if (isCat(rawCat)) state.cat = rawCat;
    else invalid = true;
  }
  if (rawJob !== null) {
    if (isJobFilter(rawJob)) state.job = rawJob;
    else invalid = true;
  }

  if (invalid) {
    url.searchParams.delete('cat');
    url.searchParams.delete('job');
    const query = url.searchParams.toString();
    window.history.replaceState(window.history.state, '', `${url.pathname}${query ? `?${query}` : ''}${url.hash}`);
  }
}

function writeUrl() {
  const url = new URL(window.location.href);
  url.searchParams.set('cat', state.cat);
  url.searchParams.set('job', state.job);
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

  const name = safeRow.name === null || safeRow.name === undefined || safeRow.name === ''
    ? '—'
    : String(safeRow.name);
  const job = rowJobParts(safeRow);

  const playerCell = h('td', 'c-player');
  const nameSpan = h('span', 'player-name', name);
  nameSpan.title = name;
  playerCell.appendChild(nameSpan);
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

function renderAll() {
  renderStaticText();
  renderControls();
  renderRefreshButton();
  renderMeta();
  renderTable();
  renderStatePanel();
  renderNotice();
  renderFootNotes();
}

function announce(message) {
  if (!D.liveRegion) return;
  D.liveRegion.textContent = message;
}

function selectCategory(cat) {
  if (!isCat(cat) || cat === state.cat) return;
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
  formatRowValue,
  formatTimestamp,
  toMillis,
};
