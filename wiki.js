import {
  SUPPORTED_LANGS,
  THEMES,
  normalizeLang,
  normalizeTheme,
  hasKey,
  jobLabel,
  t,
} from './i18n.js?v=86646b642c';

const CONFIG = Object.assign(
  {
    defaultLang: 'zh-Hans',
    defaultTheme: 'auto',
  },
  window.__ROGUOFU_CONFIG__ || {},
);

const CATS = ['jobs', 'skills', 'talents', 'equipment', 'items', 'cards', 'monsters', 'stages', 'maps', 'pets'];
const STORAGE_KEYS = Object.freeze({ lang: 'roguofu.lang', theme: 'roguofu.theme', lists: 'roguofu.wiki.lists' });
const STEP = 120;

const FLAG_LABELS = {
  starter: ['初始', '初始'], retired: ['已退役', '已退役'], rare: ['稀有', '稀有'],
  secret: ['秘密', '秘密'], xmas: ['圣诞', '聖誕'], hero: ['英雄', '英雄'],
  gift: ['赠礼', '贈禮'], raid: ['团队副本', '團隊副本'], c4k: ['卡片4K', '卡片4K'],
  ch2: ['第2章', '第2章'], ch3: ['第3章', '第3章'], slotCap: ['槽位上限', '槽位上限'],
  lantern: ['灯笼', '燈籠'], gender: ['限定性别', '限定性別'], boss: ['首领', '首領'],
  ranged: ['远程', '遠程'], undead: ['不死', '不死'], duo: ['双人', '雙人'],
  story: ['剧情', '劇情'], storyOnly: ['仅剧情', '僅劇情'], gate: ['门槛', '門檻'],
  hatch: ['孵化', '孵化'], passive: ['被动', '被動'], needsShield: ['需要盾牌', '需要盾牌'],
};

const FIELD_SPECS = {
  jobs: ['base', 'tier', 'rank', 'hp', 'speed', 'armor', 'scaling'],
  skills: ['kind', 'maxLevel', 'type', 'tags', 'weapons', 'needsShield'],
  talents: ['jobId', 'branchName', 'row', 'col', 'maxRank', 'req', 'req2', 'mod', 'gearStat', 'weapons', 'needsShield'],
  equipment: ['slot', 'wtypeName', 'base', 'jobs'],
  items: ['slots'],
  cards: ['monsterName', 'compound'],
  monsters: ['level', 'hp', 'speed', 'damage', 'exp', 'radius'],
  stages: ['mapName', 'chapter', 'bgm', 'runLength', 'jobCap', 'jobExp', 'mobExpBy', 'mobHp', 'mobDmg', 'bossHp'],
  maps: [],
  pets: ['eggName', 'eggId', 'accId', 'from'],
};

const FIELD_LABEL_KEYS = {
  base: 'wiki.f.base', tier: 'wiki.f.tier', rank: 'wiki.f.rank', hp: 'wiki.f.hp',
  speed: 'wiki.f.speed', armor: 'wiki.f.armor', scaling: 'wiki.f.scaling',
  kind: 'wiki.f.kind', maxLevel: 'wiki.f.maxLevel', type: 'wiki.f.type', tags: 'wiki.f.tags',
  weapons: 'wiki.f.weapons', needsShield: 'wiki.f.flags', jobId: 'wiki.f.jobId',
  branchName: 'wiki.f.branchName', row: 'wiki.f.row', col: 'wiki.f.col',
  maxRank: 'wiki.f.maxRank', req: 'wiki.f.req', req2: 'wiki.f.req2', mod: 'wiki.f.mod',
  gearStat: 'wiki.f.gearStat', slot: 'wiki.f.slot', cardSlots: 'wiki.f.cardSlots',
  wtype: 'wiki.f.wtype', jobs: 'wiki.f.jobs', slots: 'wiki.f.slots',
  monsterName: 'wiki.f.monster', compound: 'wiki.f.compound', level: 'wiki.f.level',
  damage: 'wiki.f.damage', exp: 'wiki.f.exp', radius: 'wiki.f.radius',
  mapName: 'wiki.f.map', chapter: 'wiki.f.chapter', bgm: 'wiki.f.bgm',
  runLength: 'wiki.f.runLength', jobCap: 'wiki.f.jobCap', jobExp: 'wiki.f.jobExp',
  mobExpBy: 'wiki.f.mobExpBy', mobHp: 'wiki.f.mobHp', mobDmg: 'wiki.f.mobDmg',
  bossHp: 'wiki.f.bossHp', eggName: 'wiki.f.eggId', eggId: 'wiki.f.eggId',
  accId: 'wiki.f.accId', from: 'wiki.f.from', bonusesRaw: 'wiki.f.bonusesRaw',
  drops: 'wiki.f.drops', stages: 'wiki.f.stages', monster: 'wiki.f.monster',
};

function readStored(key) {
  try { return window.localStorage.getItem(key); } catch (_) { return null; }
}
function writeStored(key, value) {
  try { window.localStorage.setItem(key, value); } catch (_) { /* ignore */ }
}

const storedLang = readStored(STORAGE_KEYS.lang);
const storedTheme = readStored(STORAGE_KEYS.theme);

const state = {
  lang: SUPPORTED_LANGS.includes(storedLang) ? storedLang : normalizeLang(CONFIG.defaultLang),
  theme: THEMES.includes(storedTheme) ? storedTheme : normalizeTheme(CONFIG.defaultTheme),
  build: null,
  meta: null,
  localUsage: null,
  metaStatus: { refreshing: false, error: '' },
  index: [],
  indexMap: new Map(),
  cache: new Map(),
  pending: new Map(),
  route: null,
  listQuery: '',
  listSort: 'name',
  limit: STEP,
  renderSeq: 0,
  booted: false,
  scrollTimer: 0,
  suspendScrollSave: false,
};

function listKeyFor(route) {
  if (!route) return '';
  if (route.view === 'category') {
    const q = (route.q || '').trim();
    const sort = route.sort === 'id' ? 'id' : 'name';
    return `category:${route.cat}:${sort}:${q}`;
  }
  if (route.view === 'search') return `search:${(route.query || '').trim()}`;
  if (route.view === 'home') return 'home';
  return '';
}

function readListStates() {
  try {
    const raw = window.sessionStorage.getItem(STORAGE_KEYS.lists);
    const parsed = raw ? JSON.parse(raw) : {};
    return parsed && typeof parsed === 'object' && !Array.isArray(parsed) ? parsed : {};
  } catch (_) {
    return {};
  }
}

function writeListStates(all) {
  try { window.sessionStorage.setItem(STORAGE_KEYS.lists, JSON.stringify(all)); } catch (_) { /* ignore */ }
}

function readListState(route) {
  const key = listKeyFor(route);
  if (!key) return null;
  const all = readListStates();
  const saved = all[key] && typeof all[key] === 'object' ? all[key] : null;
  const hs = window.history.state && window.history.state.roguofuWiki;
  let scrollY = saved && Number.isFinite(saved.scrollY) ? saved.scrollY : null;
  if (scrollY === null && hs && hs.key === key && Number.isFinite(hs.scrollY)) scrollY = hs.scrollY;
  if (!saved && scrollY === null) return null;
  return Object.assign({ key }, saved || {}, scrollY === null ? {} : { scrollY });
}

function saveListState(route = state.route, y = window.scrollY, updateHistory = true) {
  const key = listKeyFor(route);
  if (!key) return;
  const all = readListStates();
  const prev = all[key] && typeof all[key] === 'object' ? all[key] : {};
  const scrollY = Math.max(0, Math.round(y));
  all[key] = Object.assign({}, prev, {
    scrollY,
    limit: state.limit,
    sort: state.listSort,
  });
  writeListStates(all);
  if (!updateHistory) return;
  try {
    window.history.replaceState(
      Object.assign({}, window.history.state || {}, { roguofuWiki: { key, scrollY } }),
      '',
      window.location.href,
    );
  } catch (_) { /* ignore */ }
}

function saveCurrentListState() {
  if (!state.route) return;
  if (state.route.view === 'home' || state.route.view === 'category' || state.route.view === 'search') {
    saveListState(state.route, window.scrollY);
  }
}

function usageEntry(cat, id) {
  const bucket = state.localUsage && state.localUsage.categories
    ? state.localUsage.categories[cat]
    : null;
  const usage = bucket ? bucket[String(id)] : null;
  return usage && Array.isArray(usage.players) ? usage : null;
}

function categoryHash(cat, q, sort) {
  const params = new URLSearchParams();
  const query = String(q || '').trim();
  if (query) params.set('q', query);
  if (sort === 'id') params.set('sort', 'id');
  const suffix = params.toString();
  return `#wiki/${cat}${suffix ? `?${suffix}` : ''}`;
}

const els = {};
let numberFormatter = makeNumberFormatter();

function makeNumberFormatter() {
  return new Intl.NumberFormat(state.lang === 'zh-Hant' ? 'zh-TW' : 'zh-CN', { maximumFractionDigits: 2 });
}

function h(tag, attrs = null, ...children) {
  const el = document.createElement(tag);
  if (attrs) {
    for (const [key, value] of Object.entries(attrs)) {
      if (value === null || value === undefined || value === false) continue;
      if (key === 'class') el.className = value;
      else if (key === 'text') el.textContent = value;
      else if (key === 'dataset') Object.assign(el.dataset, value);
      else if (key.startsWith('on') && typeof value === 'function') el.addEventListener(key.slice(2), value);
      else if (value === true) el.setAttribute(key, '');
      else el.setAttribute(key, String(value));
    }
  }
  appendChildren(el, children);
  return el;
}

function appendChildren(el, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    el.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
}

function catLabel(cat) {
  return t(state.lang, `wiki.category.${cat}`);
}

function textIsEnglish(value) {
  if (typeof value !== 'string' || value.trim() === '') return false;
  const cjk = (value.match(/[\u3400-\u9fff]/g) || []).length;
  if (!cjk) return true;
  const latin = (value.match(/[A-Za-z]/g) || []).length;
  return latin > 0 && cjk * 10 < latin;
}

function loc(rec, base) {
  if (!rec) return '';
  const s = rec[base + 'S'];
  const v = rec[base];
  if (state.lang === 'zh-Hant') return v || s || '';
  return s || v || '';
}

function missingZh(rec) {
  if (!rec) return false;
  return !/[\u3400-\u9fff]/.test(String(rec.name || '')) && !/[\u3400-\u9fff]/.test(String(rec.nameS || ''));
}

function flagLabel(flag) {
  const pair = FLAG_LABELS[flag];
  if (!pair) return flag;
  return state.lang === 'zh-Hant' ? pair[1] : pair[0];
}

function flagChip(flag) {
  return h('span', { class: `chip flag-${flag}` }, flagLabel(flag));
}

function imgBlock(src, alt, cls = '') {
  if (!src) return h('span', { class: `img-fallback ${cls}`, 'aria-hidden': 'true' }, '·');
  const img = h('img', {
    src: /^(?:data\/|\.\/|https?:)/.test(src) ? src : `data/wiki/${src}`, alt, loading: 'lazy', decoding: 'async', class: cls,
    onerror: (ev) => {
      const fb = h('span', { class: `img-fallback ${cls}`, 'aria-hidden': 'true' }, '·');
      ev.currentTarget.replaceWith(fb);
    },
  });
  return img;
}

function pathFor(cat, id) {
  return `#wiki/${cat}/${encodeURIComponent(String(id))}`;
}

function formatValue(value) {
  if (value === null || value === undefined || value === '') return '—';
  if (typeof value === 'boolean') return t(state.lang, value ? 'boolean.yes' : 'boolean.no');
  if (typeof value === 'number') return numberFormatter.format(value);
  if (typeof value === 'string') return value;
  if (Array.isArray(value)) return value.map((v) => formatValue(v)).join(' / ');
  try { return JSON.stringify(value); } catch (_) { return String(value); }
}

function valueNode(value) {
  if (Array.isArray(value)) {
    if (!value.length) return h('span', { class: 'empty-note' }, t(state.lang, 'field.none'));
    return h('div', { class: 'value-list' },
      value.map((v) => h('span', { class: 'chip' }, formatValue(v))));
  }
  if (value && typeof value === 'object') {
    return h('code', null, JSON.stringify(value));
  }
  return document.createTextNode(formatValue(value));
}

function bonusList(items) {
  if (!Array.isArray(items) || !items.length) return null;
  const rows = items.map((item) => {
    if (typeof item === 'string') return h('li', null, item);
    if (item && typeof item === 'object') {
      return h('li', null, Object.entries(item).map(([k, v]) => `${k}: ${formatValue(v)}`).join(' · '));
    }
    return h('li', null, formatValue(item));
  });
  return h('ul', { class: 'bonus-list' }, rows);
}

function cleanLines(value) {
  if (!Array.isArray(value)) return [];
  return value
    .filter((line) => line !== null && line !== undefined && line !== '')
    .map((line) => (typeof line === 'string' ? line : formatValue(line)))
    .filter((line) => String(line).trim() !== '');
}

function localizedLines(rec, base) {
  if (!rec) return [];
  const trad = cleanLines(rec[base]);
  const simp = cleanLines(rec[base + 'S']);
  return state.lang === 'zh-Hant' ? (trad.length ? trad : simp) : (simp.length ? simp : trad);
}

function tierEffectLines(rec, index) {
  const trad = Array.isArray(rec.tierEffects) ? cleanLines(rec.tierEffects[index]) : [];
  const simp = Array.isArray(rec.tierEffectsS) ? cleanLines(rec.tierEffectsS[index]) : [];
  return state.lang === 'zh-Hant' ? (trad.length ? trad : simp) : (simp.length ? simp : trad);
}

function effectList(lines) {
  if (!Array.isArray(lines) || !lines.length) {
    return h('span', { class: 'empty-note' }, t(state.lang, 'field.none'));
  }
  return h('ul', { class: 'effect-list' }, lines.map((line) => h('li', null, line)));
}

function tierEffectsList(rec) {
  const trad = Array.isArray(rec.tierEffects) ? rec.tierEffects : [];
  const simp = Array.isArray(rec.tierEffectsS) ? rec.tierEffectsS : [];
  const count = Math.max(trad.length, simp.length);
  if (!count) return null;
  const rows = [];
  for (let index = 0; index < count; index += 1) {
    rows.push(h('div', { class: 'tier-row' },
      h('span', { class: 'tier-label' }, t(state.lang, 'wiki.tierN', { tier: index + 1 })),
      effectList(tierEffectLines(rec, index))));
  }
  return h('div', { class: 'tier-table' }, rows);
}

function compoundLabel(value) {
  if (value === null || value === undefined || value === '') return '—';
  const key = `compound.${String(value)}`;
  return hasKey(state.lang, key) ? t(state.lang, key) : String(value);
}

function fieldRow(rec, key, labelKey = null) {
  if (key === 'jobs' && (!Array.isArray(rec.jobs) || rec.jobs.length === 0)) return null;
  const raw = rec[key];
  if (raw === null || raw === undefined || raw === '') return null;
  const label = t(state.lang, labelKey || FIELD_LABEL_KEYS[key] || `wiki.f.${key}`);
  let valueEl;
  if (key === 'base' && raw && typeof raw === 'object' && !Array.isArray(raw)) {
    const stats = ['atk', 'matk', 'def']
      .filter((stat) => raw[stat] !== null && raw[stat] !== undefined)
      .map((stat) => {
        const labelKey = `stat.${stat}`;
        const label = hasKey(state.lang, labelKey) ? t(state.lang, labelKey) : stat.toUpperCase();
        return h('span', { class: 'chip' }, `${label} ${formatValue(raw[stat])}`);
      });
    valueEl = stats.length ? h('div', { class: 'value-list' }, stats) : null;
  } else if (key === 'bonuses') {
    valueEl = bonusList(raw);
  } else if (key === 'jobs' && Array.isArray(raw)) {
    valueEl = h('div', { class: 'value-list' },
      raw.map((job) => h('span', { class: 'chip' }, jobLabel(state.lang, job))));
  } else if (key === 'compound') {
    valueEl = document.createTextNode(compoundLabel(raw));
  } else {
    valueEl = valueNode(raw);
  }
  if (!valueEl) return null;
  return h('div', { class: 'field-row' },
    h('dt', null, label),
    h('dd', null, valueEl));
}

function fieldPanel(titleKey, rows) {
  if (!rows.length) return null;
  return h('section', { class: 'panel' },
    h('h2', null, t(state.lang, titleKey)),
    h('dl', { class: 'field-list' }, rows));
}

function localUsagePanel(cat, rec) {
  const usage = usageEntry(cat, rec.id);
  const fallbackHolders = Array.isArray(rec.holders) ? rec.holders : [];
  const players = usage ? Array.from(new Set(usage.players.map(String))) : [];
  const sourceNames = usage ? players : fallbackHolders;
  const playerCount = state.localUsage && Number.isFinite(Number(state.localUsage.playerCount))
    ? Number(state.localUsage.playerCount)
    : null;
  const titleKey = state.localUsage ? 'section.localUsage' : 'wiki.usedBy';
  const children = [h('h2', null, t(state.lang, titleKey))];
  if (titleKey === 'section.localUsage' && playerCount !== null) {
    children.push(h('p', { class: 'panel-note' }, t(state.lang, 'section.localUsageNote', { n: formatValue(playerCount) })));
  }
  if (usage) {
    children.push(h('p', { class: 'local-usage-summary' }, t(state.lang, 'wiki.localUsageSummary', {
      players: formatValue(players.length),
      occurrences: formatValue(Number(usage.occurrences) || 0),
    })));
  }
  children.push(sourceNames.length
    ? h('div', { class: 'holder-list' },
      sourceNames.map((name) => h('a', {
        class: 'holder-link',
        href: `./index.html?player=${encodeURIComponent(name)}`,
        target: '_blank',
        rel: 'noopener',
      }, name)))
    : h('p', { class: 'empty-note' }, t(state.lang, 'wiki.localUsageEmpty')));
  return h('section', { class: 'panel', id: 'localUsage' }, children);
}

function linkChip(cat, id) {
  const key = `${cat}:${id}`;
  const entry = state.indexMap.get(key);
  const name = entry ? (state.lang === 'zh-Hant' ? entry.name || entry.nameS : entry.nameS || entry.name) : String(id);
  return h('a', { class: 'link-chip', href: pathFor(cat, id) },
    entry && entry.icon ? imgBlock(entry.icon, '', '') : null,
    h('span', null, name));
}

function relationGroup(title, links) {
  if (!links.length) return null;
  return h('div', { class: 'relation-group' },
    h('h3', null, title),
    h('div', { class: 'link-chips' }, links.map(({ cat, id }) => linkChip(cat, id))));
}

function relationGroups(cat, rec) {
  const groups = [];
  const add = (targetCat, ids, titleKey = null) => {
    const list = (Array.isArray(ids) ? ids : [ids]).filter((x) => x !== null && x !== undefined && x !== '');
    if (!list.length) return;
    groups.push(relationGroup(t(state.lang, titleKey || `wiki.category.${targetCat}`), list.map((id) => ({ cat: targetCat, id }))));
  };
  if (cat === 'jobs') {
    add('skills', rec.skillIds);
    add('talents', rec.talentIds);
  } else if (cat === 'skills') {
    add('jobs', rec.jobIds);
  } else if (cat === 'talents') {
    add('jobs', rec.jobId);
  } else if (cat === 'equipment') {
    add('jobs', rec.jobs);
  } else if (cat === 'items') {
    add('equipment', rec.equipmentId);
  } else if (cat === 'cards') {
    add('monsters', rec.monsterId);
  } else if (cat === 'monsters') {
    add('cards', rec.cardId);
    add('stages', rec.stageIds);
    add('items', rec.dropIds);
  } else if (cat === 'stages') {
    add('maps', rec.map);
    add('monsters', rec.monsterIds);
  } else if (cat === 'maps') {
    add('stages', rec.stageIds);
  } else if (cat === 'pets') {
    add('monsters', rec.monsterId);
    add('items', rec.eggId);
    add('items', rec.accId);
  }
  return groups.filter(Boolean);
}

function extrasPanel(cat, rec) {
  const blocks = [];
  if (cat === 'jobs' && Array.isArray(rec.branches) && rec.branches.length) {
    blocks.push(h('div', { class: 'relation-group' },
      h('h3', null, t(state.lang, 'wiki.f.branchName')),
      h('div', { class: 'field-list' },
        rec.branches.map((branch) => h('div', { class: 'field-row' },
          h('dt', null, branch.index + 1),
          h('dd', null,
            h('div', { class: 'value-list' },
              branch.icon ? imgBlock(branch.icon, '', '') : null,
              h('strong', null, state.lang === 'zh-Hant' ? branch.name || branch.nameS : branch.nameS || branch.name)),
            branch.desc ? h('p', { class: 'empty-note', style: 'margin-top:4px' }, state.lang === 'zh-Hant' ? branch.desc || branch.descS : branch.descS || branch.desc) : null))))));
  }
  if (cat === 'pets' && rec.bonusesRaw) {
    blocks.push(h('div', { class: 'relation-group' },
      h('h3', null, t(state.lang, 'wiki.f.bonusesRaw')),
      h('code', { class: 'code-inline' }, String(rec.bonusesRaw))));
  }
  if (!blocks.length) return null;
  return h('section', { class: 'panel' }, blocks);
}

function detailDescNodes(rec) {
  const lang = state.lang;
  const officialRaw = typeof rec.desc === 'string' ? rec.desc : '';
  const officialS = typeof rec.descS === 'string' ? rec.descS : '';
  const official = officialRaw.trim() || officialS.trim();
  if (!official) {
    return [h('p', { class: 'detail-desc missing' }, t(lang, 'wiki.missingDesc'))];
  }
  const translatedValue = lang === 'zh-Hant' ? rec.descZh : rec.descZhS;
  const translated = typeof translatedValue === 'string' ? translatedValue.trim() : '';
  if (translated) {
    return [
      h('p', { class: 'detail-desc' }, translated),
      h('p', { class: 'empty-note detail-desc-note' }, t(lang, 'official.translationNote')),
      h('details', { class: 'desc-original' },
        h('summary', null, t(lang, 'official.originalTitle')),
        h('pre', { class: 'desc-original-text' }, officialRaw || officialS)),
    ];
  }
  if (textIsEnglish(official)) {
    return [
      h('p', { class: 'detail-desc' }, official),
      h('p', { class: 'empty-note detail-desc-note' }, t(lang, 'official.noTranslation')),
      h('p', { class: 'empty-note detail-desc-note' }, t(lang, 'official.englishNote')),
    ];
  }
  const officialZh = loc(rec, 'desc') || official;
  return [h('p', { class: 'detail-desc' }, officialZh)];
}

function detailBody(cat, rec) {
  const name = loc(rec, 'name') || rec.id;
  const en = rec.en && rec.en !== name ? rec.en : '';
  const isCard = cat === 'cards';
  const isMap = cat === 'maps';
  const artSrc = rec.image || rec.thumb || rec.icon || null;
  const art = h('div', { class: `detail-art${isCard ? ' card-art' : ''}${isMap ? ' map-art' : ''}` },
    imgBlock(artSrc, name));

  const chips = h('div', { class: 'detail-chips' });
  if (missingZh(rec)) chips.append(h('span', { class: 'chip accent' }, t(state.lang, 'wiki.notPublished')));
  if (rec.unconfirmed) chips.append(h('span', { class: 'chip flag-secret' }, t(state.lang, 'wiki.unconfirmed')));
  for (const flag of rec.flags || []) chips.append(flagChip(flag));

  const descNodes = detailDescNodes(rec);

  const hero = h('section', { class: 'detail-hero' },
    art,
    h('div', { class: 'detail-head' },
      h('p', { class: 'detail-cat' }, catLabel(cat)),
      h('h1', { class: 'detail-title', tabindex: '-1' }, name),
      en ? h('p', { class: 'detail-en' }, en) : null,
      h('p', { class: 'detail-id' }, `${t(state.lang, 'wiki.f.id')}: ${rec.id}`),
      chips.childNodes.length ? chips : null,
      ...descNodes));

  const fieldRows = [];
  for (const key of FIELD_SPECS[cat] || []) {
    let row = null;
    if (cat === 'equipment' && key === 'wtypeName') {
      const wt = loc(rec, 'wtypeName') || rec.wtype || '';
      if (wt) {
        row = h('div', { class: 'field-row' },
          h('dt', null, t(state.lang, 'wiki.f.wtypeName')),
          h('dd', null, wt));
      }
    } else {
      row = fieldRow(rec, key);
    }
    if (row) fieldRows.push(row);
  }
  if (cat === 'equipment' || cat === 'cards') {
    const effects = localizedLines(rec, 'effects');
    if (effects.length) {
      fieldRows.push(h('div', { class: 'field-row' },
        h('dt', null, t(state.lang, 'wiki.f.effects')),
        h('dd', null, effectList(effects))));
    }
  }
  if (cat === 'equipment') {
    const tiers = tierEffectsList(rec);
    if (tiers) {
      fieldRows.push(h('div', { class: 'field-row' },
        h('dt', null, t(state.lang, 'wiki.f.tierEffects')),
        h('dd', null, tiers)));
    }
  }
  if (cat === 'items' && rec.equipmentId) {
    fieldRows.push(h('div', { class: 'field-row' },
      h('dt', null, t(state.lang, 'wiki.category.equipment')),
      h('dd', null, linkChip('equipment', rec.equipmentId))));
  }
  if (cat === 'pets' && rec.bonusesRaw) {
    fieldRows.push(h('div', { class: 'field-row' },
      h('dt', null, t(state.lang, 'wiki.f.bonusesRaw')),
      h('dd', null, h('code', null, String(rec.bonusesRaw)))));
  }
  if (cat === 'monsters' && Array.isArray(rec.drops) && rec.drops.length) {
    fieldRows.push(h('div', { class: 'field-row' },
      h('dt', null, t(state.lang, 'wiki.f.drops')),
      h('dd', null, h('div', { class: 'value-list' },
        rec.drops.map((drop) => h('span', { class: 'chip' },
          `${drop.id}${drop.chance !== undefined ? ` · ${formatValue(drop.chance)}` : ''}`)))))); 
  }

  const left = h('div', { class: 'detail-main-col' },
    fieldPanel('wiki.details', fieldRows),
    cat === 'equipment' ? h('p', { class: 'formula-note' }, t(state.lang, 'wiki.equipCalcNote')) : null,
    extrasPanel(cat, rec));

  const relations = relationGroups(cat, rec);
  const right = h('div', { class: 'detail-side-col' },
    localUsagePanel(cat, rec),
    relations.length ? h('section', { class: 'panel' },
      h('h2', null, t(state.lang, 'wiki.related')),
      relations) : null);

  const raw = h('details', { class: 'raw-details' },
    h('summary', null, t(state.lang, 'wiki.rawData')),
    h('pre', null, JSON.stringify(rec, null, 2)));

  return h('article', { class: 'wiki-detail' },
    h('a', { class: 'wiki-back', href: `#wiki/${cat}` }, '← ', catLabel(cat)),
    hero,
    h('div', { class: 'detail-grid' }, left, right),
    raw);
}

function renderState(title, body, retry = false) {
  const box = h('div', { class: 'wiki-state' },
    h('span', { class: 'state-icon', 'aria-hidden': 'true' }, '!'),
    h('h2', null, title),
    h('p', null, body));
  if (retry) {
    box.append(h('button', { class: 'wiki-more', type: 'button', onclick: () => window.location.reload() }, t(state.lang, 'wiki.retry')));
  }
  return box;
}

function renderLoading() {
  return h('div', { class: 'wiki-skeleton', 'aria-hidden': 'true' },
    Array.from({ length: 6 }, () => h('div', { class: 'sk' })));
}

function formatBuiltAt() {
  const iso = state.build && state.build.builtAt;
  if (!iso) return '—';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat(state.lang === 'zh-Hant' ? 'zh-TW' : 'zh-CN', {
      year: 'numeric', month: '2-digit', day: '2-digit',
      hour: '2-digit', minute: '2-digit', hour12: false,
    }).format(date);
  } catch (_) {
    return String(iso);
  }
}

function renderMetaBar() {
  if (!els.metaBar) return;
  const status = state.metaStatus || { refreshing: false, error: '' };
  const items = [
    h('span', { class: 'wiki-metabar-item' }, `${t(state.lang, 'wiki.sourceVersion')}: ${state.meta?.source?.version || '—'}`),
    h('span', { class: 'wiki-metabar-item' }, `${t(state.lang, 'wiki.dataTime')}: ${formatBuiltAt()}`),
  ];
  const playerCount = state.localUsage && Number.isFinite(Number(state.localUsage.playerCount))
    ? Number(state.localUsage.playerCount)
    : null;
  if (playerCount !== null) {
    items.push(h('span', { class: 'wiki-metabar-item' },
      t(state.lang, 'section.localUsageNote', { n: formatValue(playerCount) })));
  }
  const children = [h('div', { class: 'wiki-metabar-text' }, items)];
  if (status.error) {
    children.push(h('span', { class: 'wiki-metabar-error', role: 'status' }, t(state.lang, 'wiki.refreshFailed')));
  }
  children.push(h('button', {
    type: 'button',
    id: 'wikiRefreshBtn',
    class: `wiki-refresh-btn${status.refreshing ? ' is-refreshing' : ''}`,
    disabled: Boolean(status.refreshing),
    'aria-busy': String(Boolean(status.refreshing)),
    'aria-label': t(state.lang, 'action.refresh'),
    onclick: () => { refreshWikiData(); },
  },
  h('span', { class: 'wiki-refresh-icon', 'aria-hidden': 'true' }, '↻'),
  h('span', null, t(state.lang, status.refreshing ? 'action.refreshing' : 'action.refresh'))));
  els.metaBar.replaceChildren(...children);
}

function categoryCard(cat) {
  const counts = state.meta?.counts || {};
  return h('a', { class: 'wiki-cat-card', href: `#wiki/${cat}` },
    h('span', { class: 'cat-name' }, catLabel(cat)),
    h('span', { class: 'cat-count' }, t(state.lang, 'wiki.entries', { n: formatValue(counts[cat] ?? 0) })),
    h('span', { class: 'cat-arrow' }, '→'));
}

function usedCard(entry, usage = null) {
  const players = usage ? new Set(usage.players.map(String)).size : entry.holders.length;
  const occurrences = usage ? Number(usage.occurrences) || players : players;
  const summary = usage
    ? t(state.lang, 'wiki.localUsageSummary', { players: formatValue(players), occurrences: formatValue(occurrences) })
    : '';
  return h('a', { class: 'used-card', href: pathFor(entry.cat, entry.id), title: summary || null },
    imgBlock(entry.icon || entry.image, '', ''),
    h('span', { class: 'used-text' },
      h('span', { class: 'used-name' }, state.lang === 'zh-Hant' ? entry.name || entry.nameS : entry.nameS || entry.name),
      h('span', { class: 'used-meta' }, catLabel(entry.cat))),
    h('span', { class: 'used-holders' }, occurrences > players
      ? `${t(state.lang, 'wiki.holderCount', { n: formatValue(players) })} · ${formatValue(occurrences)} 次`
      : t(state.lang, 'wiki.holderCount', { n: formatValue(players) })));
}

function searchForm(value = '') {
  const input = h('input', {
    id: 'wikiSearchInput',
    type: 'search',
    name: 'q',
    value,
    placeholder: t(state.lang, 'wiki.searchPlaceholder'),
    'aria-label': t(state.lang, 'wiki.searchLabel'),
    'aria-keyshortcuts': '/ Control+K Meta+K',
    title: t(state.lang, 'wiki.searchShortcutHint'),
    autocomplete: 'off',
  });
  return h('form', {
    class: 'wiki-search',
    role: 'search',
    onsubmit: (ev) => {
      ev.preventDefault();
      const q = input.value.trim();
      if (!q) return;
      navigate(`#search?q=${encodeURIComponent(q)}`);
    },
  },
  input,
  h('button', { type: 'submit' }, t(state.lang, 'wiki.searchButton')));
}

function renderHome(view) {
  let used;
  if (state.localUsage) {
    used = state.index
      .map((entry) => ({ entry, usage: usageEntry(entry.cat, entry.id) }))
      .filter((item) => item.usage && item.usage.players.length)
      .sort((a, b) => {
        const ap = new Set(a.usage.players.map(String)).size;
        const bp = new Set(b.usage.players.map(String)).size;
        return bp - ap || (Number(b.usage.occurrences) || 0) - (Number(a.usage.occurrences) || 0)
          || a.entry.name.localeCompare(b.entry.name);
      })
      .slice(0, 18);
  } else {
    used = state.index
      .filter((entry) => Array.isArray(entry.holders) && entry.holders.length)
      .slice()
      .sort((a, b) => b.holders.length - a.holders.length || a.name.localeCompare(b.name))
      .slice(0, 18)
      .map((entry) => ({ entry, usage: null }));
  }
  const usageCount = state.localUsage && Number.isFinite(Number(state.localUsage.playerCount))
    ? Number(state.localUsage.playerCount)
    : null;
  const usedTitleKey = state.localUsage ? 'section.localUsage' : 'wiki.topEntities';
  const usedHint = state.localUsage
    ? t(state.lang, 'section.localUsageNote', { n: formatValue(usageCount ?? 0) })
    : t(state.lang, 'wiki.topPlayersHint');

  view.append(
    h('section', { class: 'wiki-hero' },
      h('p', { class: 'wiki-eyebrow' }, 'GUOFU · WIKI'),
      h('h1', { tabindex: '-1' }, t(state.lang, 'wiki.title')),
      h('p', { class: 'lede' }, t(state.lang, 'wiki.lede')),
      searchForm(),
      h('p', { class: 'wiki-source-note' }, t(state.lang, 'wiki.sourceNote'))),
    h('section', { class: 'wiki-section' },
      h('div', { class: 'wiki-section-head' },
        h('h2', null, t(state.lang, 'wiki.categories')),
        h('span', { class: 'section-hint' }, t(state.lang, 'wiki.sourceVersion') + ': ' + (state.meta?.source?.version || '—'))),
      h('div', { class: 'wiki-cat-grid' }, CATS.map(categoryCard))),
    used.length ? h('section', { class: 'wiki-section' },
      h('div', { class: 'wiki-section-head' },
        h('h2', null, t(state.lang, usedTitleKey)),
        h('span', { class: 'section-hint' }, usedHint)),
      h('div', { class: 'used-strip' }, used.map((item) => usedCard(item.entry, item.usage)))) : null,
  );
}

function cardForEntry(entry) {
  const name = state.lang === 'zh-Hant' ? entry.name || entry.nameS : entry.nameS || entry.name;
  const art = entry.image || entry.icon || null;
  if (entry.cat === 'cards') {
    return h('a', { class: 'wiki-card card-art', href: pathFor(entry.cat, entry.id) },
      h('span', { class: 'art-frame' }, imgBlock(entry.image, name, 'thumb')),
      h('span', { class: 'card-body' },
        h('span', { class: 'card-name' }, name),
        entry.sub ? h('span', { class: 'card-sub' }, entry.sub) : null,
        h('span', { class: 'card-id' }, `#${entry.id}`)));
  }
  if (entry.cat === 'maps' && entry.image) {
    return h('a', { class: 'wiki-card map-card', href: pathFor(entry.cat, entry.id) },
      h('span', { class: 'map-frame' }, imgBlock(entry.image, name)),
      h('span', { class: 'card-body' },
        h('span', { class: 'card-name' }, name),
        h('span', { class: 'card-id' }, entry.id)));
  }
  return h('a', { class: 'wiki-card', href: pathFor(entry.cat, entry.id) },
    imgBlock(art, ''),
    h('span', { class: 'card-body' },
      h('span', { class: 'card-name' }, name),
      entry.en && entry.en !== name ? h('span', { class: 'card-en' }, entry.en) : null,
      entry.sub ? h('span', { class: 'card-sub' }, entry.sub) : null,
      h('span', { class: 'card-id' }, `#${entry.id}`)));
}

function sortEntries(list) {
  const key = state.listSort;
  const collator = new Intl.Collator(state.lang === 'zh-Hant' ? 'zh-Hant' : 'zh-Hans', { numeric: true, sensitivity: 'base' });
  const arr = list.slice();
  if (key === 'id') arr.sort((a, b) => collator.compare(String(a.id), String(b.id)));
  else arr.sort((a, b) => collator.compare(state.lang === 'zh-Hant' ? (a.name || a.nameS || '') : (a.nameS || a.name || ''), state.lang === 'zh-Hant' ? (b.name || b.nameS || '') : (b.nameS || b.name || '')) || collator.compare(String(a.id), String(b.id)));
  return arr;
}

function filterEntries(entries, query) {
  const q = query.trim().toLowerCase();
  if (!q) return entries;
  return entries.filter((entry) => q.split(/\s+/).every((token) => entry.search.includes(token)));
}

function renderResultList(container, allEntries, emptyText) {
  container.replaceChildren();
  const filtered = filterEntries(allEntries, state.listQuery);
  const sorted = sortEntries(filtered);
  const shown = sorted.slice(0, state.limit);
  if (!sorted.length) {
    container.append(renderState(t(state.lang, 'wiki.noResults'), emptyText || t(state.lang, 'wiki.searchPlaceholder')));
    return;
  }
  const grid = h('div', { class: 'wiki-grid' }, shown.map(cardForEntry));
  container.append(grid);
  if (sorted.length > state.limit) {
    container.append(h('div', { class: 'wiki-more-wrap' },
      h('button', {
        type: 'button', class: 'wiki-more',
        onclick: () => {
          state.limit += STEP;
          renderResultList(container, allEntries, emptyText);
          saveCurrentListState();
        },
      }, `${t(state.lang, 'wiki.results', { n: formatValue(sorted.length) })} · ${formatValue(Math.min(STEP, sorted.length - state.limit))}+`)));
  }
}

function categoryTabs(current) {
  return h('nav', { class: 'wiki-cat-tabs', 'aria-label': t(state.lang, 'wiki.categories') },
    CATS.map((cat) => h('a', {
      class: 'wiki-cat-tab', href: `#wiki/${cat}`,
      'aria-current': cat === current ? 'page' : null,
    }, catLabel(cat))));
}

function syncCategoryUrl(cat) {
  const nextHash = categoryHash(cat, state.listQuery, state.listSort);
  state.route = { view: 'category', cat, q: state.listQuery, sort: state.listSort };
  const key = listKeyFor(state.route);
  if (window.location.hash !== nextHash) {
    try {
      window.history.replaceState({ roguofuWiki: { key, scrollY: 0 } }, '', nextHash);
    } catch (_) {
      window.location.hash = nextHash;
    }
    window.scrollTo(0, 0);
  }
  saveCurrentListState();
}

async function renderCategory(view, cat) {
  if (!CATS.includes(cat)) {
    view.replaceChildren(renderState(t(state.lang, 'wiki.notFound'), String(cat), false));
    return;
  }
  view.append(
    h('a', { class: 'wiki-back', href: '#wiki' }, '← ', t(state.lang, 'wiki.back')),
    h('section', { class: 'wiki-hero' },
      h('p', { class: 'wiki-eyebrow' }, 'GUOFU · WIKI'),
      h('h1', { tabindex: '-1' }, catLabel(cat)),
      h('p', { class: 'lede' }, t(state.lang, 'wiki.lede'))),
    categoryTabs(cat));

  const resultBox = h('div', { class: 'wiki-results' }, renderLoading());
  const input = h('input', {
    type: 'search', class: 'wiki-filter', id: 'wikiFilterInput', value: state.listQuery,
    placeholder: t(state.lang, 'wiki.searchPlaceholder'),
    'aria-label': t(state.lang, 'wiki.searchLabel'),
    'aria-keyshortcuts': '/ Control+K Meta+K',
    title: t(state.lang, 'wiki.searchShortcutHint'),
    autocomplete: 'off',
  });
  const countEl = h('span', { class: 'result-count' });
  const sortSel = h('select', { class: 'wiki-sort', 'aria-label': t(state.lang, 'wiki.sortLabel') },
    h('option', { value: 'name', selected: state.listSort === 'name' }, t(state.lang, 'wiki.sortName')),
    h('option', { value: 'id', selected: state.listSort === 'id' }, t(state.lang, 'wiki.sortId')));

  const toolbar = h('div', { class: 'wiki-toolbar' },
    h('div', { class: 'toolbar-group' }, input),
    h('div', { class: 'toolbar-group' }, countEl, sortSel));
  view.append(toolbar, resultBox);

  let all = [];
  try {
    await loadCategory(cat);
    all = state.index.filter((entry) => entry.cat === cat);
  } catch (err) {
    resultBox.replaceChildren(renderState(t(state.lang, 'wiki.loadError'), String(err?.message || err), true));
    return;
  }
  if (state.renderSeq !== currentSeq) return;

  const update = () => {
    const filtered = filterEntries(all, state.listQuery);
    countEl.textContent = t(state.lang, 'wiki.results', { n: formatValue(filtered.length) });
    renderResultList(resultBox, all, t(state.lang, 'wiki.noResults'));
  };
  input.addEventListener('input', () => {
    state.listQuery = input.value;
    state.limit = STEP;
    syncCategoryUrl(cat);
    update();
  });
  sortSel.addEventListener('change', () => {
    state.listSort = sortSel.value === 'id' ? 'id' : 'name';
    state.limit = STEP;
    syncCategoryUrl(cat);
    update();
  });
  update();
}

async function renderSearch(view, query) {
  const q = query.trim();
  view.append(
    h('a', { class: 'wiki-back', href: '#wiki' }, '← ', t(state.lang, 'wiki.back')),
    h('section', { class: 'wiki-hero' },
      h('p', { class: 'wiki-eyebrow' }, 'GUOFU · WIKI'),
      h('h1', { tabindex: '-1' }, t(state.lang, 'wiki.searchResults')),
      h('p', { class: 'lede' }, q ? `“${q}”` : t(state.lang, 'wiki.searchPlaceholder')),
      searchForm(q)));

  const resultBox = h('div', { class: 'wiki-results' }, renderLoading());
  view.append(resultBox);
  const all = state.index.filter((entry) => q && entry.search.includes(q.toLowerCase()));
  renderResultList(resultBox, all, t(state.lang, 'wiki.noResults'));
}

async function renderDetail(view, cat, id) {
  if (!CATS.includes(cat)) {
    view.append(renderState(t(state.lang, 'wiki.notFound'), t(state.lang, 'wiki.loadError'), false));
    return;
  }
  view.append(renderLoading());
  let rec;
  try {
    const map = await loadCategoryMap(cat);
    rec = map.get(String(id));
  } catch (err) {
    view.replaceChildren(renderState(t(state.lang, 'wiki.loadError'), String(err?.message || err), true));
    return;
  }
  if (state.renderSeq !== currentSeq) return;
  if (!rec) {
    view.replaceChildren(renderState(t(state.lang, 'wiki.notFound'), `${catLabel(cat)} · ${id}`, false));
    return;
  }
  view.replaceChildren(detailBody(cat, rec));
}

/* ---------- routing ---------- */

let currentSeq = 0;
let firstRender = true;

function parseHash() {
  const raw = window.location.hash.replace(/^#/, '');
  if (!raw || raw === 'wiki' || raw === 'wiki/') return { view: 'home' };
  if (raw.startsWith('search?')) {
    const params = new URLSearchParams(raw.slice(raw.indexOf('?') + 1));
    return { view: 'search', query: params.get('q') || '' };
  }
  const queryAt = raw.indexOf('?');
  const pathPart = queryAt >= 0 ? raw.slice(0, queryAt) : raw;
  const params = new URLSearchParams(queryAt >= 0 ? raw.slice(queryAt + 1) : '');
  const parts = pathPart.split('/').filter(Boolean).map((part) => {
    try { return decodeURIComponent(part); } catch (_) { return part; }
  });
  if (parts[0] !== 'wiki') return { view: 'home' };
  if (parts.length === 1) return { view: 'home' };
  if (parts.length === 2) {
    return {
      view: 'category',
      cat: parts[1],
      q: params.get('q') || '',
      sort: params.get('sort') === 'id' ? 'id' : 'name',
    };
  }
  return { view: 'detail', cat: parts[1], id: parts.slice(2).join('/') };
}

function navigate(hash) {
  if (window.location.hash === hash) handleRoute();
  else window.location.hash = hash;
}

function setTitle(text) {
  document.title = text ? `${text} · RO-Guofu` : 'RO-Guofu · 官方资料图鉴';
}

function restoreListScroll(route, saved, seq) {
  if (!saved || !Number.isFinite(saved.scrollY)) return;
  if (!(route.view === 'home' || route.view === 'category' || route.view === 'search')) return;
  const y = saved.scrollY;
  window.requestAnimationFrame(() => {
    window.requestAnimationFrame(() => {
      if (state.renderSeq !== seq) return;
      window.scrollTo(0, y);
    });
  });
}

async function handleRoute(options = {}) {
  const refresh = Boolean(options.refresh);
  const route = parseHash();
  const refreshScroll = refresh ? window.scrollY : null;
  const refreshLimit = refresh ? state.limit : STEP;
  if (!refresh && state.route && (state.route.view === 'home' || state.route.view === 'category' || state.route.view === 'search')) {
    saveListState(state.route, window.scrollY, false);
  }
  const saved = refresh ? null : readListState(route);
  state.route = route;
  state.listQuery = route.view === 'category' ? route.q || '' : '';
  state.listSort = route.view === 'category' && route.sort === 'id' ? 'id' : 'name';
  state.limit = refresh ? refreshLimit : STEP;
  if (saved && Number.isFinite(saved.limit) && saved.limit >= STEP) state.limit = saved.limit;
  const seq = ++state.renderSeq;
  currentSeq = seq;
  state.suspendScrollSave = true;
  const view = els.view;
  view.replaceChildren();
  window.scrollTo(0, 0);

  if (!state.booted) {
    view.append(renderLoading());
    return;
  }
  if (route.view === 'home') {
    setTitle(t(state.lang, 'wiki.title'));
    renderHome(view);
  } else if (route.view === 'category') {
    if (!CATS.includes(route.cat)) {
      setTitle(t(state.lang, 'wiki.notFound'));
      view.replaceChildren(renderState(t(state.lang, 'wiki.notFound'), String(route.cat), false));
    } else {
      setTitle(`${catLabel(route.cat)} · ${t(state.lang, 'wiki.title')}`);
      await renderCategory(view, route.cat);
    }
  } else if (route.view === 'search') {
    setTitle(`${t(state.lang, 'wiki.searchResults')} · ${t(state.lang, 'wiki.title')}`);
    await renderSearch(view, route.query);
  } else if (route.view === 'detail') {
    setTitle(`${route.id} · ${t(state.lang, 'wiki.title')}`);
    await renderDetail(view, route.cat, route.id);
  }
  if (state.renderSeq !== seq) return;
  const releaseScrollSave = () => {
    window.setTimeout(() => {
      if (state.renderSeq === seq) state.suspendScrollSave = false;
    }, 120);
  };
  if (refresh) {
    if (refreshScroll !== null) {
      const y = refreshScroll;
      window.requestAnimationFrame(() => {
        window.requestAnimationFrame(() => {
          if (state.renderSeq === seq) window.scrollTo(0, y);
        });
      });
    }
    releaseScrollSave();
  } else {
    restoreListScroll(route, saved, seq);
    if (!firstRender) {
      const heading = view.querySelector('h1');
      if (heading) heading.focus({ preventScroll: true });
    }
    releaseScrollSave();
  }
  firstRender = false;
}

/* ---------- data ---------- */

async function fetchJson(url) {
  const res = await fetch(url, { cache: 'no-store' });
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  return res.json();
}

async function fetchCategoryMap(cat) {
  const payload = await fetchJson(`./data/wiki/${cat}.json`);
  const map = new Map();
  for (const item of payload.items || []) map.set(String(item.id), item);
  return map;
}

async function loadCategoryMap(cat) {
  if (state.cache.has(cat)) return state.cache.get(cat);
  if (state.pending.has(cat)) return state.pending.get(cat);
  const p = fetchCategoryMap(cat).then((map) => {
    state.cache.set(cat, map);
    state.pending.delete(cat);
    return map;
  }).catch((err) => {
    state.pending.delete(cat);
    throw err;
  });
  state.pending.set(cat, p);
  return p;
}

async function loadCategory(cat) {
  const map = await loadCategoryMap(cat);
  return Array.from(map.values());
}

async function refreshWikiData() {
  if (!state.booted || state.metaStatus.refreshing) return;
  const route = parseHash();
  state.metaStatus = { refreshing: true, error: '' };
  renderMetaBar();
  try {
    const [build, meta, index, localUsage] = await Promise.all([
      fetchJson('./build.json').catch(() => null),
      fetchJson('./data/wiki/meta.json'),
      fetchJson('./data/wiki/index.json'),
      fetchJson('./data/wiki/local-usage.json').catch(() => null),
    ]);
    if (!meta || !index || !Array.isArray(index.items)) throw new Error('bad wiki index');
    let freshCat = null;
    if ((route.view === 'category' || route.view === 'detail') && CATS.includes(route.cat)) {
      freshCat = await fetchCategoryMap(route.cat);
    }
    if (build) state.build = build;
    state.meta = meta;
    state.index = index.items;
    state.indexMap = new Map(state.index.map((entry) => [`${entry.cat}:${entry.id}`, entry]));
    if (localUsage) state.localUsage = localUsage;
    if (freshCat) {
      state.cache.set(route.cat, freshCat);
      state.pending.delete(route.cat);
    }
    state.metaStatus = { refreshing: false, error: '' };
    renderChrome();
    await handleRoute({ refresh: true });
    const refreshButton = document.getElementById('wikiRefreshBtn');
    if (refreshButton) refreshButton.focus({ preventScroll: true });
  } catch (err) {
    state.metaStatus = { refreshing: false, error: String(err?.message || err) };
    renderMetaBar();
  }
}

function wikiSearchInput() {
  return els.view ? els.view.querySelector('input[type="search"]') : null;
}

function isTypingTarget(target) {
  if (!target || !target.tagName) return false;
  const tag = target.tagName.toLowerCase();
  return tag === 'input' || tag === 'textarea' || tag === 'select' || target.isContentEditable === true;
}

function bindShortcuts() {
  document.addEventListener('keydown', (event) => {
    if (event.defaultPrevented || event.altKey) return;
    const input = wikiSearchInput();
    const active = document.activeElement;
    const typing = isTypingTarget(active);
    if (event.key === '/' && !typing) {
      if (!input) return;
      event.preventDefault();
      input.focus({ preventScroll: true });
      input.select();
      return;
    }
    if ((event.ctrlKey || event.metaKey) && !event.shiftKey && String(event.key).toLowerCase() === 'k') {
      if (!input) return;
      event.preventDefault();
      input.focus({ preventScroll: true });
      input.select();
      return;
    }
    if (event.key === 'Escape' && active === input) {
      if (input.value) {
        event.preventDefault();
        input.value = '';
        state.listQuery = '';
        if (state.route && state.route.view === 'category') {
          state.limit = STEP;
          syncCategoryUrl(state.route.cat);
        }
        input.dispatchEvent(new Event('input', { bubbles: true }));
        input.focus({ preventScroll: true });
      } else {
        event.preventDefault();
        input.blur();
      }
    }
  });
}

/* ---------- chrome ---------- */

function applyTheme() {
  document.documentElement.dataset.theme = state.theme;
  const select = els.themeSelect;
  if (select) select.value = state.theme;
  const mobileSelect = els.mobileThemeSelect;
  if (mobileSelect && mobileSelect.options.length) mobileSelect.value = state.theme;
}

function renderChrome() {
  document.documentElement.lang = state.lang;
  numberFormatter = makeNumberFormatter();
  els.brandName.textContent = t(state.lang, 'brand.name');
  els.brandSub.textContent = t(state.lang, 'brand.sub');
  els.boardLink.textContent = t(state.lang, 'nav.board');
  els.wikiLink.textContent = t(state.lang, 'nav.wiki');
  els.skipLink.textContent = t(state.lang, 'a11y.skip');
  els.langHansFull.textContent = t(state.lang, 'lang.hans.full');
  els.langHansShort.textContent = t(state.lang, 'lang.hans.short');
  els.langHantFull.textContent = t(state.lang, 'lang.hant.full');
  els.langHantShort.textContent = t(state.lang, 'lang.hant.short');
  els.langHans.setAttribute('aria-pressed', String(state.lang === 'zh-Hans'));
  els.langHant.setAttribute('aria-pressed', String(state.lang === 'zh-Hant'));
  for (const button of document.querySelectorAll('.site-header [data-lang]')) {
    button.setAttribute('aria-pressed', String(button.dataset.lang === state.lang));
  }
  const themeOptions = THEMES.map((theme) => h('option', { value: theme }, t(state.lang, `theme.${theme}`)));
  els.themeLabel.textContent = t(state.lang, 'label.theme');
  els.themeSelect.setAttribute('aria-label', t(state.lang, 'label.theme'));
  els.themeSelect.replaceChildren(...themeOptions);
  els.themeSelect.value = state.theme;
  if (els.mobileMoreBtn) {
    els.mobileMoreBtn.setAttribute('aria-label', t(state.lang, 'mobile.openMore'));
    els.mobileMoreLabel.textContent = t(state.lang, 'mobile.more');
    els.mobileMoreTitle.textContent = t(state.lang, 'mobile.menu');
    els.mobileLangLabel.textContent = t(state.lang, 'mobile.language');
    els.mobileThemeLabel.textContent = t(state.lang, 'mobile.theme');
    els.mobileThemeSelect.setAttribute('aria-label', t(state.lang, 'mobile.theme'));
    els.mobileThemeSelect.replaceChildren(...THEMES.map((theme) => h('option', { value: theme }, t(state.lang, `theme.${theme}`))));
    els.mobileThemeSelect.value = state.theme;
  }
  els.footerSource.textContent = `${t(state.lang, 'wiki.officialSource')} · GUOFU`;
  els.buildVersion.textContent = state.build?.version
    ? `${t(state.lang, 'footer.version')} ${state.build.version}`
    : '';
  els.langGroup.setAttribute('aria-label', t(state.lang, 'label.language'));
  renderMetaBar();
}

function closeMobileMore() {
  if (!els.mobileMorePanel || els.mobileMorePanel.hidden) return;
  els.mobileMorePanel.hidden = true;
  els.mobileMoreBtn.setAttribute('aria-expanded', 'false');
}

function bindChrome() {
  els.skipLink.addEventListener('click', (ev) => {
    ev.preventDefault();
    const main = document.getElementById('wikiMain');
    if (main) {
      main.focus({ preventScroll: true });
      main.scrollIntoView({ block: 'start' });
    }
  });
  document.querySelector('.site-header').addEventListener('click', (ev) => {
    const button = ev.target && ev.target.closest ? ev.target.closest('[data-lang]') : null;
    if (!button) return;
    closeMobileMore();
    setLang(button.dataset.lang);
  });
  els.themeSelect.addEventListener('change', () => {
    state.theme = normalizeTheme(els.themeSelect.value);
    writeStored(STORAGE_KEYS.theme, state.theme);
    applyTheme();
  });
  if (els.mobileMoreBtn) {
    els.mobileMoreBtn.addEventListener('click', () => {
      const open = els.mobileMorePanel.hidden;
      els.mobileMorePanel.hidden = !open;
      els.mobileMoreBtn.setAttribute('aria-expanded', String(open));
    });
    els.mobileThemeSelect.addEventListener('change', () => {
      state.theme = normalizeTheme(els.mobileThemeSelect.value);
      writeStored(STORAGE_KEYS.theme, state.theme);
      applyTheme();
    });
    document.addEventListener('click', (ev) => {
      if (els.mobileMorePanel.hidden) return;
      if (ev.target.closest && ev.target.closest('.site-header')) return;
      closeMobileMore();
    });
    document.addEventListener('keydown', (ev) => {
      if (ev.key === 'Escape' && !els.mobileMorePanel.hidden) {
        closeMobileMore();
        els.mobileMoreBtn.focus();
      }
    });
  }
}

function setLang(lang) {
  if (state.lang === lang) return;
  state.lang = normalizeLang(lang);
  writeStored(STORAGE_KEYS.lang, state.lang);
  renderChrome();
  handleRoute();
}

async function boot() {
  const ids = ['brandName', 'brandSub', 'boardLink', 'wikiLink', 'skipLink', 'langGroup', 'langHans', 'langHansFull', 'langHansShort', 'langHant', 'langHantFull', 'langHantShort', 'themeLabel', 'themeSelect', 'mobileMoreBtn', 'mobileMoreLabel', 'mobileMoreTitle', 'mobileLangLabel', 'mobileThemeLabel', 'mobileThemeSelect', 'mobileMorePanel', 'footerSource', 'buildVersion', 'wikiMetaBar', 'wikiView'];
  for (const id of ids) els[id] = document.getElementById(id);
  els.view = els.wikiView;
  els.metaBar = els.wikiMetaBar;
  renderChrome();
  applyTheme();
  bindChrome();
  bindShortcuts();
  window.addEventListener('hashchange', handleRoute);
  window.addEventListener('scroll', () => {
    if (state.suspendScrollSave) return;
    if (!state.route) return;
    if (!(state.route.view === 'home' || state.route.view === 'category' || state.route.view === 'search')) return;
    window.clearTimeout(state.scrollTimer);
    state.scrollTimer = window.setTimeout(saveCurrentListState, 150);
  }, { passive: true });
  window.addEventListener('pagehide', saveCurrentListState);

  try {
    const [build, meta, index, localUsage] = await Promise.all([
      fetchJson('./build.json').catch(() => null),
      fetchJson('./data/wiki/meta.json'),
      fetchJson('./data/wiki/index.json'),
      fetchJson('./data/wiki/local-usage.json').catch(() => null),
    ]);
    state.build = build;
    state.meta = meta;
    state.localUsage = localUsage;
    state.index = Array.isArray(index.items) ? index.items : [];
    state.indexMap = new Map(state.index.map((entry) => [`${entry.cat}:${entry.id}`, entry]));
    state.booted = true;
    renderChrome();
    await handleRoute();
  } catch (err) {
    els.view.replaceChildren(renderState(t(state.lang, 'wiki.loadError'), String(err?.message || err), true));
  }
}

boot();
