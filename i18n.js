// All visible UI copy lives here. Both languages must keep identical key sets.
export const SUPPORTED_LANGS = ['zh-Hans', 'zh-Hant'];
export const THEMES = ['auto', 'light', 'dark'];

export const CATS = [
  'power', 'kafra', 'level', 'job', 'stage',
  'kills', 'tower', 'onlineD', 'onlineW', 'online',
];

export const JOB_FILTERS = [
  'all', 'swordsman', 'archer', 'thief', 'mage', 'acolyte',
  'ninja', 'gunslinger', 'taekwon', 'merchant', 'super_novice',
];

export const JOB_KEYS = [
  ...JOB_FILTERS.slice(1),
  'knight', 'crusader', 'wizard', 'sage', 'hunter', 'bard',
  'priest', 'monk', 'assassin', 'rogue', 'blacksmith', 'alchemist',
  'star_gladiator', 'soul_linker', 'kagerou', 'rebellion', 'rune_knight',
  'royal_guard', 'warlock', 'sorcerer', 'ranger', 'minstrel', 'arch_bishop',
  'sura', 'guillotine_cross', 'shadow_chaser', 'mechanic', 'genetic',
];

export const DICT = {
  'zh-Hans': {
    'brand.name': 'RO-Guofu',
    'brand.sub': 'RO幸存者 · 实时榜单',
    'brand.region': 'RO国服',
    'hero.eyebrow': 'RO国服 · GUOFU 服务器',
    'hero.title': '实时榜单',
    'hero.lede': '从 GUOFU 最新榜单读取数据，按分类与职业查看前 30 名。',

    'job.all': '全部职业',
    'job.swordsman': '剑士',
    'job.archer': '弓箭手',
    'job.thief': '盗贼',
    'job.mage': '魔法师',
    'job.acolyte': '服事',
    'job.ninja': '忍者',
    'job.gunslinger': '神枪手',
    'job.taekwon': '跆拳少年',
    'job.merchant': '商人',
    'job.super_novice': '超级初心者',
    'job.knight': '骑士',
    'job.crusader': '十字军',
    'job.wizard': '巫师',
    'job.sage': '贤者',
    'job.hunter': '猎人',
    'job.bard': '吟游诗人',
    'job.bard.female': '舞娘',
    'job.priest': '祭司',
    'job.monk': '武道家',
    'job.assassin': '刺客',
    'job.rogue': '流氓',
    'job.blacksmith': '铁匠',
    'job.alchemist': '炼金术师',
    'job.star_gladiator': '拳圣',
    'job.soul_linker': '悟灵士',
    'job.kagerou': '影狼／胧',
    'job.rebellion': '叛乱者',
    'job.rune_knight': '卢恩骑士',
    'job.royal_guard': '皇家禁卫队',
    'job.warlock': '咒术士',
    'job.sorcerer': '妖术师',
    'job.ranger': '游侠',
    'job.minstrel': '吟游诗人',
    'job.arch_bishop': '大主教',
    'job.sura': '修罗',
    'job.guillotine_cross': '十字斩首者',
    'job.shadow_chaser': '魅影追踪者',
    'job.mechanic': '机械工匠',
    'job.genetic': '基因学者',

    'cat.power': '战力榜',
    'cat.power.desc': '按战力从高到低排列',
    'cat.kafra': '卡普拉币',
    'cat.kafra.desc': '按账号卡普拉点数排列',
    'cat.level': '等级榜',
    'cat.level.desc': '先比转生次数，再比等级与经验',
    'cat.job': '职业等级',
    'cat.job.desc': '按职业等级与职业经验排列',
    'cat.stage': '关卡榜',
    'cat.stage.desc': '按 MVP 关卡进度排列',
    'cat.kills': '击杀数',
    'cat.kills.desc': '按累计击杀怪物数排列',
    'cat.tower': '无限之塔',
    'cat.tower.desc': '按无限之塔最佳成绩排列',
    'cat.onlineD': '在线（日）',
    'cat.onlineD.desc': '按今日在线时长排列（台湾时间 0 点起算）',
    'cat.onlineW': '在线（周）',
    'cat.onlineW.desc': '按本周在线时长排列（周一 0 点起算）',
    'cat.online': '在线时长',
    'cat.online.desc': '按排行开放以来的累计在线时长排列',

    'action.refresh': '刷新',
    'action.refreshing': '刷新中…',
    'action.retry': '重试',
    'meta.dataTime': '数据时间',
    'meta.justUpdated': '刚刚更新',
    'meta.stale': '数据可能已过期',
    'meta.refreshing': '正在更新…',
    'meta.total': '共 {total} 名玩家',
    'meta.cap': '上游仅返回前 30 名，共 {total} 人',
    'meta.shown': '显示 {n} 人',
    'state.loading': '正在读取榜单…',
    'state.empty': '暂无榜单数据',
    'state.error': '读取榜单失败，请稍后重试',
    'state.refreshFailed': '刷新失败，显示的是上次数据',
    'state.rateLimited': '请求过于频繁，请稍后重试',
    'state.rateLimitedWithWait': '请求过于频繁，请 {seconds} 秒后重试',
    'state.timeout': '请求超时，请重试',
    'col.rank': '名次',
    'col.player': '玩家',
    'col.job': '职业',
    'col.value': '数值',
    'col.extra': '附加信息',
    'footer.source': '数据来自 GUOFU 公共接口 · 非官方粉丝站点',
    'footer.version': '版本',
    'theme.auto': '跟随系统',
    'theme.light': '浅色',
    'theme.dark': '深色',

    'value.level': '等级',
    'value.rebirth': '转生',
    'value.jobLevel': '职业等级',
    'unit.hour': '小时',
    'unit.minute': '分',
    'unit.point': '点',
    'unit.animal': '只',
    'unit.floor': '层',
    'unit.score': '分',

    'label.language': '语言',
    'label.theme': '主题',
    'a11y.skip': '跳到榜单',
    'label.jobFilter': '职业筛选',
    'label.categoryTabs': '榜单分类',
    'lang.hans.full': '简体',
    'lang.hans.short': '简',
    'lang.hant.full': '繁體',
    'lang.hant.short': '繁',
    'board.heading': '榜单',
    'table.caption': '分类：{cat}；职业：{job}；显示前 {count} 名',
    'live.updated': '榜单已更新，共显示 {count} 名玩家',
    'live.failed': '读取榜单失败',
  },

  'zh-Hant': {
    'brand.name': 'RO-Guofu',
    'brand.sub': 'RO倖存者 · 即時榜單',
    'brand.region': 'RO國服',
    'hero.eyebrow': 'RO國服 · GUOFU 伺服器',
    'hero.title': '即時榜單',
    'hero.lede': '從 GUOFU 最新榜單讀取資料，按分類與職業查看前 30 名。',

    'job.all': '全部職業',
    'job.swordsman': '劍士',
    'job.archer': '弓箭手',
    'job.thief': '盜賊',
    'job.mage': '魔法師',
    'job.acolyte': '服事',
    'job.ninja': '忍者',
    'job.gunslinger': '神槍手',
    'job.taekwon': '跆拳少年',
    'job.merchant': '商人',
    'job.super_novice': '超級初心者',
    'job.knight': '騎士',
    'job.crusader': '十字軍',
    'job.wizard': '巫師',
    'job.sage': '賢者',
    'job.hunter': '獵人',
    'job.bard': '吟遊詩人',
    'job.bard.female': '舞孃',
    'job.priest': '祭司',
    'job.monk': '武道家',
    'job.assassin': '刺客',
    'job.rogue': '流氓',
    'job.blacksmith': '鐵匠',
    'job.alchemist': '鍊金術師',
    'job.star_gladiator': '拳聖',
    'job.soul_linker': '悟靈士',
    'job.kagerou': '影狼／朧',
    'job.rebellion': '叛亂者',
    'job.rune_knight': '盧恩騎士',
    'job.royal_guard': '皇家禁衛隊',
    'job.warlock': '咒術士',
    'job.sorcerer': '妖術師',
    'job.ranger': '遊俠',
    'job.minstrel': '吟遊詩人',
    'job.arch_bishop': '大主教',
    'job.sura': '修羅',
    'job.guillotine_cross': '十字斬首者',
    'job.shadow_chaser': '魅影追蹤者',
    'job.mechanic': '機械工匠',
    'job.genetic': '基因學者',

    'cat.power': '戰力榜',
    'cat.power.desc': '按戰力從高到低排列',
    'cat.kafra': '卡普拉幣',
    'cat.kafra.desc': '按帳號卡普拉點數排列',
    'cat.level': '等級榜',
    'cat.level.desc': '先比轉生次數，再比等級與經驗',
    'cat.job': '職業等級',
    'cat.job.desc': '按職業等級與職業經驗排列',
    'cat.stage': '關卡榜',
    'cat.stage.desc': '按 MVP 關卡進度排列',
    'cat.kills': '擊殺數',
    'cat.kills.desc': '按累計擊殺怪物數排列',
    'cat.tower': '無限之塔',
    'cat.tower.desc': '按無限之塔最佳成績排列',
    'cat.onlineD': '在線（日）',
    'cat.onlineD.desc': '按今日在線時長排列（台灣時間 0 點起算）',
    'cat.onlineW': '在線（週）',
    'cat.onlineW.desc': '按本週在線時長排列（週一 0 點起算）',
    'cat.online': '在線時長',
    'cat.online.desc': '按排行開放以來的累計在線時長排列',

    'action.refresh': '重新整理',
    'action.refreshing': '重新整理中…',
    'action.retry': '重試',
    'meta.dataTime': '資料時間',
    'meta.justUpdated': '剛剛更新',
    'meta.stale': '資料可能已過期',
    'meta.refreshing': '正在更新…',
    'meta.total': '共 {total} 名玩家',
    'meta.cap': '上游僅返回前 30 名，共 {total} 人',
    'meta.shown': '顯示 {n} 人',
    'state.loading': '正在讀取榜單…',
    'state.empty': '暫無榜單資料',
    'state.error': '讀取榜單失敗，請稍後重試',
    'state.refreshFailed': '重新整理失敗，顯示的是上次資料',
    'state.rateLimited': '請求過於頻繁，請稍後重試',
    'state.rateLimitedWithWait': '請求過於頻繁，請 {seconds} 秒後重試',
    'state.timeout': '請求逾時，請重試',
    'col.rank': '名次',
    'col.player': '玩家',
    'col.job': '職業',
    'col.value': '數值',
    'col.extra': '附加資訊',
    'footer.source': '資料來自 GUOFU 公共介面 · 非官方粉絲站點',
    'footer.version': '版本',
    'theme.auto': '跟隨系統',
    'theme.light': '淺色',
    'theme.dark': '深色',

    'value.level': '等級',
    'value.rebirth': '轉生',
    'value.jobLevel': '職業等級',
    'unit.hour': '小時',
    'unit.minute': '分',
    'unit.point': '點',
    'unit.animal': '隻',
    'unit.floor': '層',
    'unit.score': '分',

    'label.language': '語言',
    'label.theme': '主題',
    'a11y.skip': '跳至榜單',
    'label.jobFilter': '職業篩選',
    'label.categoryTabs': '榜單分類',
    'lang.hans.full': '簡體',
    'lang.hans.short': '简',
    'lang.hant.full': '繁體',
    'lang.hant.short': '繁',
    'board.heading': '榜單',
    'table.caption': '分類：{cat}；職業：{job}；顯示前 {count} 名',
    'live.updated': '榜單已更新，共顯示 {count} 名玩家',
    'live.failed': '讀取榜單失敗',
  },
};

const hasOwn = (obj, key) => Object.prototype.hasOwnProperty.call(obj, key);

export function normalizeLang(value) {
  return SUPPORTED_LANGS.includes(value) ? value : 'zh-Hans';
}

export function normalizeTheme(value) {
  return THEMES.includes(value) ? value : 'auto';
}

export function hasKey(lang, key) {
  return hasOwn(DICT[normalizeLang(lang)], key);
}

export function t(lang, key, params = {}) {
  const normalized = normalizeLang(lang);
  let value = DICT[normalized][key];
  if (value === undefined) value = DICT['zh-Hans'][key];
  if (value === undefined) return key;
  return String(value).replace(/\{(\w+)\}/g, (match, name) => (
    params[name] !== undefined && params[name] !== null ? String(params[name]) : match
  ));
}

export function catLabel(lang, cat) {
  const key = `cat.${cat}`;
  return hasKey(lang, key) ? t(lang, key) : String(cat ?? '—');
}

export function catDesc(lang, cat) {
  const key = `cat.${cat}.desc`;
  return hasKey(lang, key) ? t(lang, key) : '';
}

export function jobLabel(lang, key, gender) {
  if (key === null || key === undefined || key === '') return '—';
  const normalized = String(key);
  if (normalized === 'bard' && gender === 'f') return t(lang, 'job.bard.female');
  const dictKey = `job.${normalized}`;
  return hasKey(lang, dictKey) ? t(lang, dictKey) : normalized;
}

export function isCat(value) {
  return typeof value === 'string' && CATS.includes(value);
}

export function isJobFilter(value) {
  return typeof value === 'string' && JOB_FILTERS.includes(value);
}
