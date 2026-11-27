/* ==========================================================================
   WorkBuddy 中转站 · app.js
   ========================================================================== */
(() => {
'use strict';

/* ---------------------------------------------------------------- 基础工具 */
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => [...r.querySelectorAll(s)];
const esc = (s) => String(s ?? '').replace(/[&<>"']/g, (c) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));
const num = (n, d = 2) => Number(n || 0).toLocaleString('zh-CN', {
  minimumFractionDigits: d, maximumFractionDigits: d,
});
const int = (n) => Number(n || 0).toLocaleString('zh-CN');
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const pct = (a, b) => (b ? Math.round((a / b) * 100) : 0);
const shortTime = (s) => (s || '').replace(/^\d{4}-/, '').slice(0, 16);
const dateOnly = (s) => (s || '').slice(5, 10);
const todayStr = () => new Date(Date.now() + 8 * 3600e3).toISOString().slice(0, 10);
const greet = () => {
  const h = Number(new Date().toLocaleString('en-GB', { timeZone: 'Asia/Shanghai', hour: '2-digit', hour12: false }));
  if (h < 5) return '夜深了';
  if (h < 11) return '早上好';
  if (h < 14) return '中午好';
  if (h < 18) return '下午好';
  return '晚上好';
};
const copyText = async (text, label = '已复制') => {
  try {
    await navigator.clipboard.writeText(text);
  } catch (e) {
    const ta = document.createElement('textarea');
    ta.value = text; document.body.appendChild(ta); ta.select();
    document.execCommand('copy'); ta.remove();
  }
  toast(label, String(text).slice(0, 48), 'info');
};

/* ---------------------------------------------------------------- 图标 */
const ICONS = {
  dash: '<rect x="3" y="3" width="7" height="9" rx="1.6"/><rect x="14" y="3" width="7" height="5" rx="1.6"/><rect x="14" y="12" width="7" height="9" rx="1.6"/><rect x="3" y="16" width="7" height="5" rx="1.6"/>',
  cube: '<path d="M12 3l8 4.5v9L12 21l-8-4.5v-9L12 3z"/><path d="M4 7.5l8 4.5 8-4.5"/><path d="M12 12v9"/>',
  key: '<circle cx="8" cy="15" r="4"/><path d="M11 12l8-8"/><path d="M16 4h4v4"/><path d="M13.5 9.5l3 3"/>',
  chart: '<path d="M4 19V5"/><path d="M4 19h16"/><path d="M8 15l3-4 3 2 4-6"/>',
  signal: '<circle cx="12" cy="12" r="2"/><path d="M5.6 5.6a9 9 0 000 12.8"/><path d="M18.4 5.6a9 9 0 010 12.8"/><path d="M8.5 8.5a5 5 0 000 7"/><path d="M15.5 8.5a5 5 0 010 7"/>',
  gift: '<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M5 12v8h14v-8"/><path d="M12 8v12"/><path d="M12 8S9 7 8 5s1-3 2.5-1.5S12 8 12 8z"/><path d="M12 8s3-1 4-3-1-3-2.5-1.5S12 8 12 8z"/>',
  wallet: '<rect x="3" y="6" width="18" height="13" rx="3"/><path d="M3 10h18"/><path d="M16 15h2"/>',
  work: '<rect x="4" y="7" width="16" height="11" rx="3"/><circle cx="9" cy="12" r="1"/><circle cx="15" cy="12" r="1"/><path d="M12 4v3"/><path d="M8 18v2M16 18v2"/>',
  shield: '<path d="M12 3l7 3v6c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V6l7-3z"/><path d="M9 12l2 2 4-4"/>',
  gear: '<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M4.9 4.9l2.1 2.1M17 17l2.1 2.1M19.1 4.9L17 7M7 17l-2.1 2.1"/>',
  sun: '<circle cx="12" cy="12" r="4"/><path d="M12 2v2M12 20v2M2 12h2M20 12h2M4.9 4.9l1.4 1.4M17.7 17.7l1.4 1.4M19.1 4.9l-1.4 1.4M6.3 17.7l-1.4 1.4"/>',
  moon: '<path d="M20 14.5A8.5 8.5 0 019.5 4 7 7 0 1020 14.5z"/>',
  bell: '<path d="M6 9a6 6 0 1112 0c0 5 2 6 2 6H4s2-1 2-6z"/><path d="M10 20a2 2 0 004 0"/>',
  menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
  logout: '<path d="M9 21H5a2 2 0 01-2-2V5a2 2 0 012-2h4"/><path d="M16 17l5-5-5-5"/><path d="M21 12H9"/>',
  copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15H4a2 2 0 01-2-2V4a2 2 0 012-2h9a2 2 0 012 2v1"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 14h10l1-14"/>',
  refresh: '<path d="M21 12a9 9 0 11-3-6.7"/><path d="M21 3v6h-6"/>',
  check: '<path d="M20 6L9 17l-5-5"/>',
  arrow: '<path d="M5 12h14M13 6l6 6-6 6"/>',
  out: '<path d="M14 4h6v6"/><path d="M20 4L10 14"/><path d="M20 14v5a2 2 0 01-2 2H6a2 2 0 01-2-2V6a2 2 0 012-2h5"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  spark: '<path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z"/>',
  lock: '<rect x="4" y="10" width="16" height="10" rx="2"/><path d="M8 10V7a4 4 0 018 0v3"/>',
  info: '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 8h.01"/>',
  warn: '<path d="M12 3l9 16H3L12 3z"/><path d="M12 9v5M12 17h.01"/>',
  card: '<rect x="2" y="5" width="20" height="14" rx="2.5"/><path d="M2 10h20M6 15h4"/>',
  doc: '<path d="M6 3h8l4 4v14H6z"/><path d="M14 3v4h4"/><path d="M9 12h6M9 16h6"/>',
  users: '<circle cx="9" cy="8" r="3.2"/><path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6"/><path d="M16 4.5a3.2 3.2 0 010 6.2M18 20c0-2.4-1-4.5-2.6-5.8"/>',
  box: '<path d="M3 7l9-4 9 4-9 4-9-4z"/><path d="M3 7v10l9 4 9-4V7"/><path d="M12 11v10"/>',
};
const icon = (name, cls = '') => `<svg class="${cls}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[name] || ICONS.info}</svg>`;

/* ---------------------------------------------------------------- 状态 */
const S = {
  token: localStorage.getItem('wb_token') || '',
  user: null, stats: null, site: null, counts: {},
  models: [], gift: null, work: null, channels: null,
  keys: [], plans: [], faq: [],
  mode: localStorage.getItem('wb_mode') || 'standard',
  page: 'dashboard', adminTab: 'overview', loaded: {},
};

const NAV = [
  { group: '工作台', items: [{ p: 'dashboard', label: '仪表盘', ic: 'dash' }] },
  { group: '接入', items: [
    { p: 'models', label: '模型广场', ic: 'cube' },
    { p: 'keys', label: 'API 密钥', ic: 'key', badge: 'keys' },
    { p: 'logs', label: '使用日志', ic: 'chart' },
    { p: 'channels', label: '渠道状态', ic: 'signal' },
    { p: 'prices', label: '价格', ic: 'token' },
  ] },
  { group: '福利', items: [
    { p: 'gifts', label: '新人礼包', ic: 'gift', badge: 'gifts' },
    { p: 'invite', label: '邀请好友', ic: 'users' },
    { p: 'rank', label: '排行榜', ic: 'spark' },
  ] },
  { group: '账户', items: [
    { p: 'recharge', label: '充值', ic: 'wallet' },
    { p: 'settings', label: '设置', ic: 'gear' },
  ] },
  { group: 'Work', items: [{ p: 'work', label: 'Work 模式', ic: 'work', badge: 'work' }] },
  { group: '管理', admin: true, items: [{ p: 'admin', label: '管理后台', ic: 'shield' }] },
];

/* ---------------------------------------------------------------- API */
async function api(path, opts = {}) {
  const headers = { 'Content-Type': 'application/json', ...(opts.headers || {}) };
  if (S.token) headers.Authorization = 'Bearer ' + S.token;
  let res;
  try {
    res = await fetch(path, {
      method: opts.method || 'GET',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch (e) {
    throw new Error('网络连接失败，检查服务是否在运行');
  }
  let data = null;
  try { data = await res.json(); } catch (e) { /* ignore */ }
  if (!res.ok) {
    let msg = data && data.detail;
    if (Array.isArray(msg)) msg = msg[0] && (msg[0].msg || msg[0].detail) || '参数不合法';
    if (!msg) msg = (data && data.message) || ('请求失败（HTTP ' + res.status + '）');
    if (res.status === 401 && !opts.noAuth) doLogout(true);
    const err = new Error(msg);
    err.status = res.status;
    throw err;
  }
  return data;
}

/* ---------------------------------------------------------------- 提示 / 弹窗 */
function toast(title, msg = '', type = 'ok', ms = 3600) {
  const root = $('#toastRoot');
  const el = document.createElement('div');
  el.className = 'toast ' + (type === 'ok' ? '' : type);
  el.innerHTML = `<div class="grow"><b>${esc(title)}</b>${msg ? `<p>${esc(msg)}</p>` : ''}</div>`;
  root.appendChild(el);
  setTimeout(() => {
    el.style.opacity = '0'; el.style.transform = 'translateX(14px)'; el.style.transition = '.25s';
    setTimeout(() => el.remove(), 260);
  }, ms);
}

function modal({ title, sub = '', body = '', actions = [], wide = false, onOpen }) {
  const root = $('#modalRoot');
  const wrap = document.createElement('div');
  wrap.className = 'modal-wrap';
  wrap.innerHTML = `
    <div class="modal-mask" data-close></div>
    <div class="modal ${wide ? 'wide' : ''}" role="dialog" aria-modal="true">
      <button class="iconbtn close" data-close aria-label="关闭">${icon('plus', '')}</button>
      <h3>${esc(title)}</h3>
      ${sub ? `<div class="msub">${esc(sub)}</div>` : ''}
      <div class="mbody">${body}</div>
      ${actions.length ? `<div class="mfoot">${actions.map((a, i) => `<button class="btn ${a.cls || 'ghost'}" data-a="${i}">${esc(a.label)}</button>`).join('')}</div>` : ''}
    </div>`;
  root.appendChild(wrap);
  const close = () => { wrap.style.opacity = '0'; wrap.style.transition = '.16s'; setTimeout(() => wrap.remove(), 160); };
  $$('[data-close]', wrap).forEach((b) => b.addEventListener('click', close));
  wrap.querySelector('.close').innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>';
  actions.forEach((a, i) => {
    const btn = wrap.querySelector(`[data-a="${i}"]`);
    if (btn) btn.addEventListener('click', async () => {
      if (a.onClick) {
        const keep = await a.onClick(close, wrap);
        if (keep !== false) close();
      } else close();
    });
  });
  document.addEventListener('keydown', function onKey(e) {
    if (e.key === 'Escape') { close(); document.removeEventListener('keydown', onKey); }
  });
  if (onOpen) onOpen(wrap, close);
  return { close, el: wrap };
}

const confirmBox = (title, body, okLabel = '确认') => new Promise((resolve) => {
  modal({
    title, body: `<div>${body}</div>`,
    actions: [
      { label: '取消', cls: 'ghost', onClick: () => resolve(false) },
      { label: okLabel, cls: 'primary', onClick: () => resolve(true) },
    ],
  });
});

/* ---------------------------------------------------------------- 图表 */
function sparkline(values, color = 'currentColor') {
  const w = 84, h = 30, pad = 2;
  const max = Math.max(1, ...values);
  const pts = values.map((v, i) => {
    const x = pad + (i * (w - pad * 2)) / Math.max(1, values.length - 1);
    const y = h - pad - (v / max) * (h - pad * 2);
    return [x, y];
  });
  const d = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
  return `<svg viewBox="0 0 ${w} ${h}" width="${w}" height="${h}" fill="none" stroke="${color}" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="${d}"/></svg>`;
}

function areaChart(series) {
  const w = 760, h = 226, pad = { l: 40, r: 14, t: 16, b: 28 };
  const data = series.length ? series : [{ date: '', cost: 0, calls: 0 }];
  const max = Math.max(0.5, ...data.map((d) => d.cost));
  const iw = w - pad.l - pad.r, ih = h - pad.t - pad.b;
  const x = (i) => pad.l + (i * iw) / Math.max(1, data.length - 1);
  const y = (v) => pad.t + (1 - v / max) * ih;
  const pts = data.map((d, i) => [x(i), y(d.cost)]);
  const line = pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ' ' + p[1].toFixed(1)).join(' ');
  const area = `${line} L ${x(data.length - 1).toFixed(1)} ${pad.t + ih} L ${pad.l} ${pad.t + ih} Z`;
  const grid = [0, 0.25, 0.5, 0.75, 1].map((k) => {
    const gy = pad.t + k * ih;
    return `<line class="grid-line" x1="${pad.l}" y1="${gy}" x2="${w - pad.r}" y2="${gy}"/>
      <text class="axis" x="${pad.l - 7}" y="${gy + 3}" text-anchor="end">${num(max * (1 - k), max < 10 ? 1 : 0)}</text>`;
  }).join('');
  const step = Math.max(1, Math.ceil(data.length / 7));
  const labels = data.map((d, i) => (i % step === 0 || i === data.length - 1)
    ? `<text class="axis" x="${x(i)}" y="${h - 8}" text-anchor="middle">${esc(dateOnly(d.date))}</text>` : '').join('');
  const dots = data.map((d, i) => `<circle class="dot" cx="${x(i)}" cy="${y(d.cost)}" r="2.6"><title>${esc(d.date)} · ${num(d.cost)} 积分 · ${int(d.calls)} 次</title></circle>`).join('');
  return `<svg viewBox="0 0 ${w} ${h}" role="img" aria-label="近 14 日消费趋势">
    <defs><linearGradient id="gradCost" x1="0" y1="0" x2="0" y2="1">
      <stop offset="0" style="stop-color:var(--accent)" stop-opacity=".28"/>
      <stop offset="1" style="stop-color:var(--accent)" stop-opacity="0"/>
    </linearGradient></defs>
    ${grid}<path class="area" d="${area}"/><path class="line" d="${line}"/>${dots}${labels}
  </svg>`;
}

/* ---------------------------------------------------------------- 登录态 */
const RECENT_KEY = 'wb_recent_accounts';

function recentAccounts() {
  try {
    const v = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
    return Array.isArray(v) ? v.filter((x) => typeof x === 'string').slice(0, 5) : [];
  } catch (e) { return []; }
}

function rememberAccount(email) {
  if (!email) return;
  const next = [email, ...recentAccounts().filter((x) => x !== email)].slice(0, 5);
  try { localStorage.setItem(RECENT_KEY, JSON.stringify(next)); } catch (e) {}
}

function shortAccount(email) {
  return String(email || '').replace(/@qq\.com$/i, '');
}

function renderRecent() {
  const box = $('#lRecent');
  if (!box) return;
  const list = recentAccounts();
  if (!list.length) { box.innerHTML = ''; return; }
  box.innerHTML = '<span>最近登录</span>' + list.map((e) =>
    `<button type="button" class="recent-chip" data-acc="${esc(e)}">${esc(shortAccount(e))}</button>`
  ).join('');
  $$('[data-acc]', box).forEach((b) => b.addEventListener('click', () => {
    $('#lEmail').value = shortAccount(b.dataset.acc);
    $('#lPass').focus();
  }));
}

function showAuth() {
  $('#auth').classList.remove('hidden');
  $('#app').classList.add('hidden');
  // 回到登录页签，避免退出后停在注册表单
  $('#authTabs').classList.remove('reg');
  $('#loginForm').classList.remove('hidden');
  $('#regForm').classList.add('hidden');
  const lm = $('#lMsg'); if (lm) lm.textContent = '';
  const rm = $('#rMsg'); if (rm) rm.textContent = '';
  const cf = $('#codeField');
  if (cf) cf.style.display = (S.site && S.site.need_email_code) ? '' : 'none';
  renderRecent();
}
async function showApp() {
  $('#auth').classList.add('hidden');
  $('#app').classList.remove('hidden');
  await renderShell();
  route();
}
function doLogout(silent = false) {
  if (!silent && S.token) api('/api/auth/logout', { method: 'POST' }).catch(() => {});
  S.token = ''; S.user = null; S.stats = null; S.loaded = {};
  localStorage.removeItem('wb_token');
  if (!silent) localStorage.removeItem(RECENT_KEY);   // 彻底退出：连最近账号一起忘掉
  showAuth();
  if (!silent) toast('已退出账号', '', 'info');
}

/* 切换账号：保留最近登录记录，回登录页预填当前账号，换个号登录即可 */
function doSwitch() {
  const cur = S.user && S.user.email;
  rememberAccount(cur);
  doLogout(true);
  const le = $('#lEmail');
  if (le && cur) { le.value = shortAccount(cur); le.select(); }
  const lp = $('#lPass');
  if (lp) { lp.value = ''; lp.focus(); }
  toast('切换账号', '输入另一个账号的密码即可登录', 'info', 3600);
}

async function login(email, pass) {
  const r = await api('/api/auth/login', { method: 'POST', body: { email, password: pass }, noAuth: true });
  S.token = r.token; S.user = r.user;
  localStorage.setItem('wb_token', S.token);
  rememberAccount((r.user && r.user.email) || email);
  await refreshMe();
  await showApp();
}
async function register(email, pass, invite = '', code = '') {
  const r = await api('/api/auth/register', { method: 'POST',
    body: { email, password: pass, invite: (invite || '').trim(),
            code: (code || '').trim() }, noAuth: true });
  S.token = r.token; S.user = r.user;
  localStorage.setItem('wb_token', S.token);
  await refreshMe();
  await showApp();
  toast('注册成功', '新人礼包可以顺手领一遍', 'ok', 5200);
}
async function refreshMe() {
  const me = await api('/api/auth/me');
  S.user = me.user; S.stats = me.stats; S.site = me.settings; S.counts = me.counts || {};
  return me;
}

/* ---------------------------------------------------------------- 外壳 */
function navHTML() {
  const admin = (S.user && S.user.role === 'admin');
  return NAV.filter((g) => !g.admin || admin).map((g) => `
    <div class="nav-group">${g.group}</div>
    ${g.items.map((it) => {
      let badge = '';
      if (it.badge === 'keys' && S.keys.length) badge = `<span class="cnt">${S.keys.length}</span>`;
      if (it.badge === 'gifts') {
        const total = S.gift ? S.gift.progress.total : (S.counts.gifts || 15);
        const claimed = S.gift ? S.gift.progress.claimed : ((S.stats && S.stats.gifts_claimed) || 0);
        if (total) badge = `<span class="cnt">${claimed}/${total}</span>`;
      }
      if (it.badge === 'work') {
        const n = S.work ? (S.work.accounts || []).length : ((S.stats && S.stats.work_accounts) || 0);
        if (n) badge = `<span class="cnt">${n}</span>`;
      }
      return `<a class="navitem" href="#/${it.p}" data-nav="${it.p}">${icon(it.ic)}<span>${it.label}</span>${badge}</a>`;
    }).join('')}`).join('');
}

/* 头像：优先自定义 emoji，其次昵称首字，最后邮箱首字 */
function avatarFace(u) {
  const av = (u && u.avatar) || '';
  if (av) return av;
  const src = (u && (u.nickname || u.email)) || 'U';
  return String(src).slice(0, 1).toUpperCase();
}
function paintAvatar(el, u) {
  if (!el) return false;
  const av = (u && u.avatar) || '';
  el.textContent = avatarFace(u);
  const c = (u && u.avatar_color) || '';
  el.style.background = c ? c + '26' : '';
  el.style.color = c || '';
  el.style.borderColor = c ? c + '59' : '';
  if (av) {
    const w = el.offsetWidth || 34;
    el.style.fontSize = Math.round(w * 0.52) + 'px';
    el.style.lineHeight = '1';
  } else {
    el.style.fontSize = '';
  }
  return !!av;
}

async function renderShell() {
  const u = S.user || {};
  const name = (S.site && S.site.site_name) || 'WorkBuddy 中转站';
  $('#sbName').textContent = name;
  const brand = $('#sbBrand');
  if (brand) brand.textContent = name;
  $('#sbEmail').textContent = u.nickname || u.email || '-';
  $('#sbEmail').title = u.nickname ? u.email : '';
  $('#topEmail').textContent = u.nickname || u.email || '-';
  $('#sbRole').textContent = u.role === 'admin' ? '管理员' : '普通用户';
  paintAvatar($('#sbAvatar'), u);
  paintAvatar($('#topAvatar'), u);
  $('#nav').innerHTML = navHTML();
  $('#btnMenu').innerHTML = icon('menu');
  $('#btnLogout').innerHTML = icon('logout');
  const swBtn = $('#btnSwitch');
  if (swBtn) swBtn.innerHTML = icon('users');
  updateBalance();
  setMode(S.mode, false);
  setThemeIcon();
  const bell = $('#bellDot');
  if (bell) bell.classList.toggle('on', !!(S.site && S.site.notice));
}

function updateBalance() {
  const st = S.stats || {};
  $('#sbBal').textContent = num(st.balance, 2);
  $('#sbCost').textContent = num(st.today_cost, 3);
}

function setMode(mode, navigate = true) {
  S.mode = mode === 'work' ? 'work' : 'standard';
  localStorage.setItem('wb_mode', S.mode);
  const ms = $('#modeSwitch');
  ms.classList.toggle('work', S.mode === 'work');
  $$('button', ms).forEach((b) => b.classList.toggle('on', b.dataset.mode === S.mode));
  if (navigate) go(S.mode === 'work' ? 'work' : 'dashboard');
}

function setThemeIcon() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('#btnTheme').innerHTML = icon(dark ? 'sun' : 'moon');
}
function toggleTheme() {
  const next = document.documentElement.dataset.theme === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = next;
  localStorage.setItem('wb_theme', next);
  setThemeIcon();
}

/* ---------------------------------------------------------------- 路由 */
const MODE_LABEL = {
  standard: '国模分组1', work: 'Work分组2',
  local: '本地部署分组1', local_unlimited: '本地部署分组2（无限制）',
};

const TITLES = {
  dashboard: ['仪表盘', '概览'], gifts: ['新人礼包', '福利'], models: ['模型广场', '接入'],
  invite: ['邀请好友', '福利'], rank: ['排行榜', '福利'],
  keys: ['API 密钥', '接入'], logs: ['使用日志', '接入'], channels: ['渠道状态', '接入'],
  prices: ['价格', '接入'],
  recharge: ['充值', '账户'], settings: ['设置', '账户'], work: ['Work 模式', 'Work'],
  admin: ['管理后台', '管理'], faq: ['常见问题', '帮助'],
};

function go(page) {
  if (location.hash === '#/' + page) route();
  else location.hash = '#/' + page;
}

const ROUTES = {};

async function route() {
  if (!S.user) return;
  const raw = (location.hash || '').replace(/^#\/?/, '').split('?')[0];
  let page = raw || 'dashboard';
  if (!TITLES[page]) page = 'dashboard';
  if (page === 'admin' && S.user.role !== 'admin') {
    toast('没有权限', '管理后台只对管理员开放', 'warn'); page = 'dashboard';
  }
  S.page = page;
  const [title, root] = TITLES[page];
  $('#crumb').textContent = title;
  $('#crumbRoot').textContent = root;
  $$('.navitem').forEach((a) => a.classList.toggle('on', a.dataset.nav === page));
  $('#view').innerHTML = `<div class="stack" style="gap:16px">
    <div class="skeleton" style="width:220px;height:26px"></div>
    <div class="kpis">${'<div class="skeleton" style="height:92px;border-radius:16px"></div>'.repeat(4)}</div>
    <div class="skeleton" style="height:260px;border-radius:20px"></div></div>`;
  closeNav();
  try {
    const fn = ROUTES[page];
    if (fn) await fn();
  } catch (e) {
    $('#view').innerHTML = `<div class="card pad"><div class="empty"><b>页面加载失败</b>${esc(e.message)}</div>
      <div class="row" style="justify-content:center"><button class="btn ghost" onclick="location.reload()">刷新重试</button></div></div>`;
  }
}

/* ---------------------------------------------------------------- 页头 */
function pageHead(title, sub, right = '') {
  return `<div class="page-head">
    <div class="ph-l"><h1>${title}</h1>${sub ? `<p>${sub}</p>` : ''}</div>
    ${right ? `<div class="ph-r">${right}</div>` : ''}
  </div>`;
}

/* ---------------------------------------------------------------- 仪表盘 */
ROUTES.dashboard = async function () {
  const d = await api('/api/user/dashboard');
  S.stats = d.stats;
  if (d.keys) S.keys = d.keys;
  updateBalance();
  renderShell0();
  const st = d.stats;
  const u = d.user;
  const series = d.series || [];
  const costs = series.map((x) => x.cost);
  const calls = series.map((x) => x.calls);
  const hasUsage = costs.some((x) => x > 0) || calls.some((x) => x > 0);
  const key = (d.keys || [])[0];
  const endpoint = location.origin + '/v1';

  const ann = (d.announcements || []).slice(0, 3).map((a) => `
    <div class="row" style="align-items:flex-start;gap:10px;padding:10px 0;border-bottom:1px dashed var(--line2)">
      <span class="tag ${a.level === 'gift' ? 'accent' : 'info'}" style="margin-top:2px">${a.level === 'gift' ? '福利' : '公告'}</span>
      <div style="min-width:0"><b style="font-size:12.5px">${esc(a.title)}</b>
        <div class="tiny" style="margin-top:2px;line-height:1.6">${esc(a.body)}</div></div>
    </div>`).join('') || '<div class="empty">暂无公告</div>';

  const logs = (d.recent_logs || []).map(logRow).join('') || '<tr><td colspan="5" class="empty-cell">还没有调用记录，去模型广场试一个</td></tr>';

  $('#view').innerHTML = `
  <div class="dash-hero">
    <div>
      <h1>${greet()}，<span>${esc((u.email || '').split('@')[0])}</span></h1>
      <p>${todayStr()} · ${MODE_LABEL[S.mode] || '国模分组1'} · 余额 ${num(st.balance, 2)} 积分</p>
    </div>
    <div class="hero-chips">
      <span class="chip">${icon('gift')} 礼包 ${d.stats.gifts_claimed} 张</span>
      <span class="chip">${icon('work')} Work 号 ${st.work_accounts} 个</span>
      <span class="chip">${icon('key')} 密钥 ${st.keys} 把</span>
    </div>
  </div>

  <div class="kpis">
    <div class="kpi b"><div class="k">账户余额</div><div class="v">${num(st.balance, 2)}<small>积分</small></div>
      <div class="s">累计消费 ${num(st.total_cost, 2)}</div><div class="spark">${sparkline(costs.slice(-10), 'var(--blue)')}</div></div>
    <div class="kpi a"><div class="k">今日消费</div><div class="v">${num(st.today_cost, 3)}<small>积分</small></div>
      <div class="s">${st.today_calls} 次调用</div><div class="spark">${sparkline(costs, 'var(--accent)')}</div></div>
    <div class="kpi g"><div class="k">今日 Token</div><div class="v">${int(st.today_tokens)}</div>
      <div class="s">入 ${int(st.today_prompt)} / 出 ${int(st.today_completion)}</div><div class="spark">${sparkline(calls, 'var(--teal)')}</div></div>
    <div class="kpi v"><div class="k">可用密钥</div><div class="v">${st.keys}<small>把</small></div>
      <div class="s">总调用 ${int(st.total_calls)} 次</div><div class="spark">${sparkline(calls.slice(-10), 'var(--violet)')}</div></div>
  </div>

  <div class="dash-grid">
    <div class="card chart-card">
      <div class="chart-head">
        <div><h3>消费趋势</h3><div class="sub">近 14 天 · 积分</div></div>
        <div class="chart-legend"><span><i style="background:var(--accent)"></i>消费</span></div>
      </div>
      <div class="chart">${hasUsage ? areaChart(series) : `<div class="chart-empty">
        <b>还没有调用</b><span>去模型广场试一个，曲线就出来了</span></div>`}</div>
    </div>
    <div class="card">
      <div class="topmodels">
        <div class="row between"><h3 style="font-size:14px">模型用量</h3><span class="tiny">按调用次数</span></div>
        ${(d.top_models || []).length ? d.top_models.map((m) => {
          const max = Math.max(...d.top_models.map((x) => x.calls), 1);
          return `<div class="tm-row"><div class="nm">${esc(m.name || m.model)}</div><div class="n">${int(m.calls)} 次</div>
            <div class="tm-bar"><i style="width:${Math.max(4, (m.calls / max) * 100)}%"></i></div></div>`;
        }).join('') : '<div class="empty"><b>还没有数据</b>调用一次就会出现</div>'}
        <div class="divider"></div>
        <div class="stats-inline">
          <div><b>${int(st.total_tokens)}</b><span>累计 Token</span></div>
          <div><b>${int(st.today_ok)}</b><span>今日成功</span></div>
        </div>
      </div>
    </div>
  </div>

  <div class="dash-grid cols-12">
    <div class="card quickstart">
      <div class="row between">
        <div><h3 style="font-size:14px">接入，三步</h3><div class="tiny">OpenAI 兼容，任何客户端都能连</div></div>
        <button class="btn sm ghost" id="btnCopyKey">${key ? icon('copy') + ' 复制我的 Key' : icon('plus') + ' 创建 Key'}</button>
      </div>
      <div class="endpoint mt14"><span>Base URL</span><b>${esc(endpoint)}</b>
        <button class="iconbtn" data-copy="${esc(endpoint)}" title="复制">${icon('copy')}</button></div>
      <div class="qs-tabs" id="qsTabs">
        <button class="on" data-qs="curl">cURL</button><button data-qs="py">Python</button><button data-qs="js">Node</button>
      </div>
      <div id="qsBody"></div>
      <div class="row mt14" style="gap:8px">
        <a class="btn sm soft" href="#/keys">${icon('key')} 管理密钥</a>
        <a class="btn sm ghost" href="#/models">${icon('cube')} 看看模型</a>
        <a class="btn sm ghost" href="#/gifts">${icon('gift')} 去领鸡蛋</a>
      </div>
    </div>
    <div class="card pad">
      <div class="row between"><h3 style="font-size:14px">站点公告</h3><span class="tag accent">${(d.announcements || []).length} 条</span></div>
      <div class="mt8">${ann}</div>
    </div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('chart')} 最近调用</h2><p>最新的 8 条请求</p></div>
      <a class="btn sm ghost" href="#/logs">全部日志 ${icon('arrow')}</a></div>
    <div class="tbl-wrap"><table class="tbl recent-tbl">
      <thead><tr><th>时间</th><th>模型</th><th>Token</th><th>费用</th><th>状态</th></tr></thead>
      <tbody>${logs}</tbody></table></div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('wallet')} 余额明细</h2><p>最近 6 笔变动</p></div>
      <a class="btn sm ghost" href="#/recharge">去充值 ${icon('arrow')}</a></div>
    <div class="card" style="padding:4px 16px">
      ${(d.ledger || []).length ? d.ledger.map((l) => `
        <div class="row between" style="padding:11px 0;border-bottom:1px dashed var(--line2)">
          <div><b style="font-size:12.5px">${esc(l.note || l.kind)}</b><div class="tiny">${esc(l.created_at || '')}</div></div>
          <div style="text-align:right"><b class="mono" style="color:${l.amount >= 0 ? 'var(--ok)' : 'var(--ink)'}">${l.amount >= 0 ? '+' : ''}${num(l.amount, 2)}</b>
            <div class="tiny">余额 ${num(l.balance_after, 2)}</div></div>
        </div>`).join('') : '<div class="empty">还没有余额变动</div>'}
    </div>
  </div>`;

  // 代码示例
  const samples = {
    curl: `<span class="c"># 非流式，最快验证连通性</span>
curl ${esc(endpoint)}/chat/completions \\
  -H <span class="s">"Authorization: Bearer ${esc(key ? key.key : 'sk-wb-你的密钥')}"</span> \\
  -H <span class="s">"Content-Type: application/json"</span> \\
  -d <span class="s">'{"model":"wb-fast","messages":[{"role":"user","content":"你好"}]}'</span>`,
    py: `<span class="k">from</span> openai <span class="k">import</span> OpenAI

client = OpenAI(base_url=<span class="s">"${esc(endpoint)}"</span>, api_key=<span class="s">"${esc(key ? key.key : 'sk-wb-...')}"</span>)
r = client.chat.completions.create(model=<span class="s">"wb-balanced"</span>,
    messages=[{<span class="s">"role"</span>: <span class="s">"user"</span>, <span class="s">"content"</span>: <span class="s">"写个快排"</span>}])
<span class="k">print</span>(r.choices[<span class="k">0</span>].message.content)`,
    js: `<span class="k">import</span> OpenAI <span class="k">from</span> <span class="s">"openai"</span>;

<span class="k">const</span> client = <span class="k">new</span> OpenAI({
  baseURL: <span class="s">"${esc(endpoint)}"</span>,
  apiKey: <span class="s">"${esc(key ? key.key : 'sk-wb-...')}"</span>,
});
<span class="k">const</span> r = <span class="k">await</span> client.chat.completions.create({
  model: <span class="s">"glm-5.3-flash"</span>,
  messages: [{ role: <span class="s">"user"</span>, content: <span class="s">"总结这段话"</span> }],
});`,
  };
  const paintSample = (k) => {
    $('#qsBody').innerHTML = `<div class="codebox"><button class="copybtn" data-copy-code>${icon('copy')} 复制</button>${samples[k]}</div>`;
    const cp = $('[data-copy-code]');
    if (cp) cp.addEventListener('click', () => copyText($('.codebox').innerText.replace(/^复制\s*/, ''), '代码已复制'));
  };
  paintSample('curl');
  $$('#qsTabs button').forEach((b) => b.addEventListener('click', () => {
    $$('#qsTabs button').forEach((x) => x.classList.toggle('on', x === b));
    paintSample(b.dataset.qs);
  }));
  const ck = $('#btnCopyKey');
  if (ck) ck.addEventListener('click', () => key ? copyText(key.key, 'API Key 已复制') : go('keys'));
};

function logRow(l) {
  const bad = l.status !== 'ok';
  return `<tr>
    <td class="sub">${esc(shortTime(l.created_at))}</td>
    <td><b style="font-size:12px">${esc(l.model)}</b><div class="sub">${esc(l.mode || 'standard')}</div></td>
    <td class="num">${int(l.tokens || (l.prompt_tokens + l.completion_tokens))}</td>
    <td class="num">${num(l.cost, 4)}</td>
    <td><span class="tag ${bad ? 'bad' : 'ok'}">${bad ? '失败' : '成功'}</span></td>
  </tr>`;
}

/* ---------------------------------------------------------------- 新人礼包 */
ROUTES.invite = async function () {
  const d = await api('/api/user/invite');
  renderShell0();
  const link = location.origin + '/?ref=' + encodeURIComponent(d.code);
  const pct = Math.round((d.recharge_rate || 0) * 100);

  const rows = (d.list || []).length ? d.list.map((x) => {
    const ok = (x.amount || 0) > 0;
    return `<div class="inv-row">
      <div class="iv-av">${esc(String(x.email || '?').slice(0, 1).toUpperCase())}</div>
      <div class="iv-main"><b>${esc(x.email)}</b><small>${esc(x.at || '')}</small></div>
      <div class="iv-amt ${ok ? 'ok' : ''}">${ok ? '+' + num(x.amount, 2) : '未发放'}</div>
    </div>`;
  }).join('') : `<div class="empty"><b>还没有人通过你的链接注册</b>
      <div>把链接发到群里，第一条记录马上就到</div></div>`;

  $('#view').innerHTML = `
  <div class="inv-hero">
    <div class="ih-l">
      <div class="ih-eyebrow">REFERRAL · 邀请好友</div>
      <h1>带一个人来，<br><em>账上直接多一笔</em></h1>
      <p class="ih-sub">他注册你得 ${d.fixed} 积分；他以后每充一次值，你再拿 ${pct}%。
        他拿到的是全额，不会因为走了你的链接而变少。</p>
      <div class="ih-meta">
        <div><b>${int(d.invited)}</b><span>已邀请</span></div>
        <div><b>${num(d.earned, 2)}</b><span>累计奖励</span></div>
        <div><b>${int(d.blocked)}</b><span>小号拦截</span></div>
      </div>
    </div>
    <div class="inv-ticket">
      <div class="it-label">我的邀请码</div>
      <div class="it-code">${esc(d.code)}</div>
      <div class="it-cut"></div>
      <button class="it-btn" id="btnCopyInvite">${icon('copy')} 复制邀请链接</button>
      <div class="it-link">${esc(link)}</div>
    </div>
  </div>

  <div class="inv-steps">
    <div class="istep"><i>1</i><b>把链接发出去</b><span>微信、QQ、群里都行，对方点开就自动带上你的邀请码</span></div>
    <div class="istep"><i>2</i><b>对方注册，你得 ${d.fixed} 分</b><span>他同时拿满自己的新人积分，不扣不减</span></div>
    <div class="istep"><i>3</i><b>他每充一次，你拿 ${pct}%</b><span>长期有效，充多少返多少，没有上限</span></div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('users')} 邀请记录</h2>
      <p>同 IP 注册的小号不计奖励，已拦 ${int(d.blocked)} 条</p></div></div>
    <div class="card pad inv-list">${rows}</div>
  </div>`;

  $('#btnCopyInvite').addEventListener('click', () => copyText(link, '邀请链接已复制'));
  $$('[data-copy]').forEach((b) => b.addEventListener('click', () => copyText(b.dataset.copy, '已复制')));
};

/* ---------------------------------------------------------------- 排行榜 */
const RANK_TABS = [
  { id: 'invite', label: '邀请榜', sub: '靠拉新赚到的积分', ic: 'users' },
  { id: 'spend', label: '消耗榜', sub: '累计花掉的积分', ic: 'chart' },
  { id: 'work', label: '托管榜', sub: '名下 Work 账号积分', ic: 'work' },
];

ROUTES.rank = async function () {
  const st = S.rank = S.rank || { board: 'invite', days: 0 };
  const d = await api(`/api/leaderboard?board=${st.board}&days=${st.days}&limit=10`);
  renderShell0();
  const list = d.list || [];
  const me = d.me || { rank: 0, value: 0 };
  const isWork = st.board === 'work';

  const av = (x, size) => {
    const c = x.avatar_color || '';
    const bg = c ? `background:${c}26;color:${c};border-color:${c}59` : '';
    return `<span class="rk-av" style="width:${size}px;height:${size}px;font-size:${Math.round(size * 0.44)}px;${bg}">${esc(x.avatar || x.initial || 'U')}</span>`;
  };

  // 前三用领奖台：3 人时按 2 / 1 / 3 摆位；不足 3 人按名次排列并居中
  const podium = list.length >= 3 ? [list[1], list[0], list[2]] : list.slice(0, 3);
  const podiumStyle = podium.length && podium.length < 3
    ? ` style="grid-template-columns:repeat(${podium.length},minmax(0,300px));justify-content:center"`
    : '';
  const podiumHTML = podium.length ? `<div class="rk-podium"${podiumStyle}>
    ${podium.map((x) => `<div class="rk-pod p${x.rank}">
      <div class="rk-crown">${x.rank === 1 ? '👑' : ''}</div>
      ${av(x, x.rank === 1 ? 62 : 52)}
      <b>${esc(x.name)}${x.is_me ? '<span class="rk-me">我</span>' : ''}</b>
      <span class="rk-val">${num(x.value, 0)}<i>${esc(d.unit)}</i></span>
      <div class="rk-step"><em>${x.rank}</em></div>
    </div>`).join('')}
  </div>` : `<div class="card pad"><div class="empty"><b>榜单还空着</b>
      <div>${esc(d.desc)}，第一个上榜的就是你</div>
      <a class="btn primary sm mt14" href="${d.board === 'invite' ? '#/invite' : d.board === 'work' ? '#/work' : '#/models'}">
        ${d.board === 'invite' ? '去邀请好友' : d.board === 'work' ? '去绑定 Work 账号' : '去模型广场'}</a>
    </div></div>`;

  const restHTML = list.slice(3).map((x) => `
    <div class="rk-row ${x.is_me ? 'is-me' : ''}">
      <div class="rk-no">${x.rank}</div>
      ${av(x, 34)}
      <div class="rk-nm"><b>${esc(x.name)}${x.is_me ? '<span class="rk-me">我</span>' : ''}</b></div>
      <div class="rk-sc">${num(x.value, 0)}<i>${esc(d.unit)}</i></div>
    </div>`).join('');

  $('#view').innerHTML = `
  ${pageHead('排行榜', `${esc(d.desc)}。建一个昵称和头像，榜上就不会是一串打码邮箱。`)}
  <div class="rk-tabs">
    ${RANK_TABS.map((t) => `<button class="rk-tab ${st.board === t.id ? 'on' : ''}" data-board="${t.id}">
      ${icon(t.ic)}<b>${t.label}</b><span>${t.sub}</span></button>`).join('')}
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('spark')} ${esc(d.name)}</h2>
      <p>共 ${int(d.total_players)} 人上榜${isWork ? ' · 只统计积分合计，不显示账号数量' : ''}</p></div>
      <div class="row-gap">
        ${isWork ? '' : [0, 7, 30].map((v) => `<button class="btn sm ${st.days === v ? 'primary' : 'ghost'}"
          data-days="${v}">${v ? '近 ' + v + ' 天' : '全部'}</button>`).join('')}
      </div>
    </div>
    ${podiumHTML}
    ${restHTML ? `<div class="card rk-list">${restHTML}</div>` : ''}
  </div>

  <div class="rk-mine ${me.rank ? '' : 'off'}">
    <div class="rk-mine-l">${me.rank ? `<span class="rk-no">${me.rank}</span>
      <div><b>我的名次</b><small>${esc(d.name)} · ${isWork ? '全部' : (st.days ? '近 ' + st.days + ' 天' : '全部')}</small></div>`
      : `<div><b>还没上榜</b><small>有数据之后就会出现在这里</small></div>`}</div>
    <div class="rk-mine-v">${num(me.value, 0)}<i>${esc(d.unit)}</i></div>
  </div>`;

  $$('[data-board]').forEach((b) => b.addEventListener('click', () => {
    S.rank = { board: b.dataset.board, days: b.dataset.board === 'work' ? 0 : S.rank.days };
    ROUTES.rank();
  }));
  $$('[data-days]').forEach((b) => b.addEventListener('click', () => {
    S.rank = { board: S.rank.board, days: Number(b.dataset.days) };
    ROUTES.rank();
  }));
};

ROUTES.gifts = async function () {
  const g = await api('/api/gifts');
  S.gift = g;
  renderShell0();
  const { progress, gifts } = g;
  const p = pct(progress.claimed, progress.total);
  const ring = 2 * Math.PI * 54;
  const cards = gifts.map((x, i) => giftCard(x, i)).join('');

  $('#view').innerHTML = `
  <div class="gift-hero">
    <div>
      <div class="gh-eyebrow">NEW USER GIFT PACK · 新人礼包</div>
      <h1>每代人有每代人<br>要领的<em>鸡蛋</em></h1>
      <p class="gh-sub">以前天不亮去排队，领两个鸡蛋；现在去各家平台领新人额度，回来登记一下。
        15 张卡，一张一张过，领完为止。每张卡对应一个平台的真实新人福利，领到之后站内积分才结算。</p>
      <div class="gh-meta">
        <div><b>${progress.claimed}/${progress.total}</b><span>已领卡</span></div>
        <div><b>${num(progress.bonus_claimed, 0)}</b><span>已到手积分</span></div>
        <div><b>${num(progress.bonus_total, 0)}</b><span>总面额积分</span></div>
        <div><b>15</b><span>平台礼包</span></div>
      </div>
    </div>
    <div class="progress-ring">
      <div class="ring">
        <svg viewBox="0 0 132 132" width="132" height="132">
          <circle cx="66" cy="66" r="54" fill="none" stroke="var(--line2)" stroke-width="9"/>
          <circle cx="66" cy="66" r="54" fill="none" stroke="var(--accent)" stroke-width="9" stroke-linecap="round"
            stroke-dasharray="${ring}" stroke-dashoffset="${ring * (1 - p / 100)}"/>
        </svg>
        <div class="pct"><b>${p}%</b><span>COLLECTED</span></div>
      </div>
      <div class="tiny">整包价值 <b style="color:var(--ink)">¥900+</b></div>
    </div>
  </div>

  <div class="gift-note">
    ${icon('info')}
    <div><b>怎么领：</b>点卡片「去领取」→ 到对应平台注册 / 登录并真的领到新人额度 → 回来填你在该平台的账号提交，
      <b>站主核对通过后站内积分才到账</b>（一般当天处理）。标着「需绑 Work」的卡，
      先去 <a class="link" href="#/work">Work 模式</a> 绑一个 WorkBuddy 账号，再回来领，能顺手把签到积分一起跑了。
      只点一下不登记平台账号的，不会凭空加余额。</div>
  </div>

  <div class="gift-grid" id="giftGrid">${cards}</div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('gift')} 领取记录</h2><p>按时间倒序</p></div></div>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>礼包</th><th>平台</th><th>站内积分</th><th>领取时间</th><th>状态</th></tr></thead>
      <tbody>${gifts.filter((x) => x.claimed || x.pending).length ? gifts.filter((x) => x.claimed || x.pending)
        .sort((a, b) => String(b.claimed_at || b.pending_at).localeCompare(String(a.claimed_at || a.pending_at))).map((x) => `
        <tr><td class="strong">${esc(x.title)}</td><td>${esc(x.platform)}</td>
          <td class="num">${x.claimed ? '+' + num(x.bonus, 0) : '待审 ' + num(x.bonus, 0)}</td>
          <td class="sub">${esc(x.claimed_at || x.pending_at || '')}</td>
          <td>${x.claimed ? '<span class="tag ok">已到账</span>' : '<span class="tag warn">审核中</span>'}</td></tr>`).join('') : '<tr><td colspan="5" class="empty-cell">还没领过，上面随便挑一张</td></tr>'}
      </tbody></table></div>
  </div>`;

  $$('.gift-card').forEach((el) => {
    el.addEventListener('pointermove', (e) => {
      const r = el.getBoundingClientRect();
      const rx = ((e.clientY - r.top) / r.height - 0.5) * -7;
      const ry = ((e.clientX - r.left) / r.width - 0.5) * 9;
      el.style.setProperty('--rx', rx.toFixed(2) + 'deg');
      el.style.setProperty('--ry', ry.toFixed(2) + 'deg');
    });
    el.addEventListener('pointerleave', () => {
      el.style.setProperty('--rx', '0deg'); el.style.setProperty('--ry', '0deg');
    });
  });
  $$('[data-claim]').forEach((b) => b.addEventListener('click', async (e) => {
    e.stopPropagation();
    const id = b.dataset.claim;
    const gift = gifts.find((x) => x.id === id);
    if (gift.needs_work && !gift.work_bound) {
      modal({
        title: '这张卡要先绑 WorkBuddy',
        sub: gift.platform + ' · ' + gift.title,
        body: `<p>${esc(gift.note || '')}</p>
          <div class="alert mt14">${icon('work')}<div>绑定后这张卡可以领，还能顺手把每天的签到、任务、连登积分一起自动领了。</div></div>`,
        actions: [{ label: '稍后再说', cls: 'ghost' }, { label: '去绑定', cls: 'primary', onClick: () => go('work') }],
      });
      return;
    }
    if (!gift.needs_work) { askGiftAccount(gift); return; }
    await claimGift(gift, b);
  }));
  $$('.gift-card').forEach((el) => el.addEventListener('click', () => {
    const gift = gifts.find((x) => x.id === el.dataset.id);
    if (gift) showGiftDetail(gift);
  }));
};

function giftCard(x, i) {
  const locked = x.needs_work && !x.work_bound;
  return `<article class="gift-card ${x.claimed ? 'claimed' : ''} ${locked ? 'locked' : ''}" data-id="${esc(x.id)}"
    style="--c1:${x.colors[0]};--c2:${x.colors[1]};--c3:${x.colors[2]};--gc-ink:${x.ink};--d:${(i % 9) * 0.035}s">
    <div class="gc-shine"></div>
    <div class="gc-top"><span class="gc-mark">${esc(x.mark)}</span><span class="gc-tag">${esc(x.tag)}</span></div>
    <div class="gc-chip"></div>
    <div class="gc-mid">
      <div class="gc-value">${esc(x.value_note)}</div>
      <div class="gc-title">${esc(x.title)}</div>
    </div>
    <div class="gc-bottom">
      <div><div class="gc-serial">${esc(x.serial)}</div>
        <div class="gc-bonus">站内 +${num(x.bonus, 0)} 积分${x.value ? ' · ' + esc(x.value) : ''}</div></div>
      ${x.claimed
        ? `<button class="gc-btn ghost" disabled>已领 ✓</button>`
        : x.pending
          ? `<button class="gc-btn ghost" disabled>审核中…</button>`
          : locked ? `<button class="gc-btn ghost" data-claim="${esc(x.id)}">需绑 Work</button>`
            : `<button class="gc-btn" data-claim="${esc(x.id)}">去领取</button>`}
    </div>
    <div class="gc-claimed"><span class="gc-stamp">已领</span></div>
  </article>`;
}

function showGiftDetail(g) {
  const steps = (g.steps || []).map((s, i) => `<div class="row" style="align-items:flex-start;gap:9px;margin:7px 0">
    <span class="tag" style="min-width:22px;justify-content:center">${i + 1}</span><div>${esc(s)}</div></div>`).join('');
  modal({
    title: g.platform + ' · ' + g.title,
    sub: `${g.value_note} · 站内 +${num(g.bonus, 0)} 积分`,
    wide: true,
    body: `<div class="alert">${icon('info')}<div>${esc(g.note || '额度以平台实际到账为准。')}</div></div>
      ${g.needs_work && !g.work_bound ? `<div class="alert warn mt8">${icon('work')}<div>
        这张卡要绑定 <b>WorkBuddy 账号</b> 才能领。先去「Work 模式」绑一个自己的号，回来再点领取。
      </div></div>` : ''}
      <div class="mt14" style="font-weight:650;font-size:12.5px">领取步骤</div>${steps}
      <div class="divider"></div>
      <div class="row between"><span class="tiny">卡号 ${esc(g.serial)}</span>
        <a class="btn sm ghost" href="${esc(g.url)}" target="_blank" rel="noopener">${icon('out')} 打开平台</a></div>`,
    actions: g.claimed ? [{ label: '知道了', cls: 'ghost' }] : g.pending ? [{ label: '审核中，等站主核对', cls: 'ghost' }] : [
      { label: '关闭', cls: 'ghost' },
      { label: g.needs_work && !g.work_bound ? '去绑定 Work' : '去平台领取并登记', cls: 'primary', onClick: async (close, wrap) => {
        if (g.needs_work && !g.work_bound) { go('work'); return true; }
        if (!g.needs_work) { askGiftAccount(g); return true; }
        try { await claimGift(g); close(); } catch (e) { toast('领取失败', e.message, 'bad'); return false; }
      } },
    ],
  });
}

async function claimGift(gift, btn, platformAccount, note) {
  if (gift.needs_work) {
    if (btn) { btn.disabled = true; btn.textContent = '领取中…'; }
    try {
      const r = await api(`/api/user/gifts/${gift.id}/claim`, { method: 'POST' });
      gift.claimed = true; gift.claimed_at = r.claimed_at;
      S.stats = { ...(S.stats || {}), balance: r.balance };
      updateBalance();
      await refreshMe().catch(() => {});
      toast(`领到了 +${num(r.credits, 0)} 积分`, `${gift.platform} · 余额 ${num(r.balance, 2)}`, 'ok', 4200);
      if (S.page === 'gifts') ROUTES.gifts();
      if (S.page === 'dashboard') ROUTES.dashboard();
    } catch (e) {
      if (btn) { btn.disabled = false; btn.textContent = '需绑 Work'; }
      toast('没领成', e.message, 'bad');
    }
    return;
  }
  // 平台卡：必须先登记你在该平台的账号，进待审核
  try {
    const r = await api(`/api/user/gifts/${gift.id}/claim`, {
      method: 'POST', body: { platform_account: platformAccount, note: note || '' },
    });
    gift.pending = true;
    toast('已提交审核', r.message || '站主核对后积分到账', 'info', 4600);
    if (S.page === 'gifts') ROUTES.gifts();
  } catch (e) {
    toast('没提交成功', e.message, 'bad');
  }
}

function askGiftAccount(g) {
  modal({
    title: `先去 ${g.platform} 领到，再回来登记`,
    sub: `${g.title} · 站内 +${num(g.bonus, 0)} 积分`,
    wide: true,
    body: `<div class="alert">${icon('info')}<div>
        这张卡对应的是 <b>${esc(g.platform)}</b> 的官方新人额度，不是站内凭空发的积分。
        先在平台注册 / 登录并真的领到，再把你<b>在该平台的账号</b>填进来，站主核对后站内积分才到账。</div></div>
      <div class="row mt14" style="gap:8px">
        <a class="btn sm ghost" href="${esc(g.url)}" target="_blank" rel="noopener">${icon('out')} 打开 ${esc(g.platform)}</a>
      </div>
      <div class="form-grid mt14">
        <div class="field full"><span>${esc(g.platform)} 注册账号（手机号 / 邮箱）</span>
          <input class="input" id="gpAcct" placeholder="例如 13800000000 或 you@example.com"></div>
        <div class="field full"><span>备注（可选：领到的额度 / 邀请码）</span>
          <input class="input" id="gpNote" placeholder="例如 已领 2000 万 Token"></div>
      </div>`,
    actions: [
      { label: '稍后再说', cls: 'ghost' },
      { label: '提交审核', cls: 'primary', onClick: async (close, wrap) => {
        const acct = wrap.querySelector('#gpAcct').value.trim();
        const note = wrap.querySelector('#gpNote').value.trim();
        if (!acct) { toast('先填平台账号', `在 ${g.platform} 注册登录后再填`, 'bad'); return false; }
        await claimGift(g, null, acct, note);
        return true;
      } },
    ],
  });
}

/* ---------------------------------------------------------------- 模型广场 */
ROUTES.models = async function () {
  S.modelMode = S.modelMode || S.mode || 'standard';
  const r = await api('/api/models?mode=' + encodeURIComponent(S.modelMode));
  S.models = r.models || [];
  S.groups = r.groups || S.groups || [];
  const curGroup = (S.groups || []).find((g) => g.code === S.modelMode) || { name: '国模分组1', rate: 1 };
  const tiers = r.tiers || [];
  S.modelFilter = S.modelFilter || { tier: 'all', q: '', group: '' };

  $('#view').innerHTML = `
  ${pageHead(`模型广场 · ${esc(curGroup.name)}`,
    `这个分组有 ${S.models.length} 个模型，倍率即「积分 / 千 Token」，分组倍率 ${curGroup.rate}×。换分组会看到不同清单。`,
    `<div class="row-gap">
      <select class="select mini" id="modelGroupPick" title="按分组看模型">
        ${(S.groups || []).map((g) => `<option value="${g.code}" ${S.modelMode === g.code ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}
      </select>
      <button class="btn sm ghost" id="btnModelProbe">${icon('refresh')} 测一下通道</button>
    </div>`)}
  <div class="card pad mt14">
    <div class="row between wrap" style="gap:12px">
      <div>
        <h3 style="font-size:14px">自己测一下</h3>
        <div class="tiny">固定发一句「你好」，验证这个模型在哪个分组下能跑通。国模分组1 扣站内积分，Work分组2 用自己绑定的账号不扣。</div>
      </div>
      <div class="row" style="gap:8px;flex-wrap:wrap">
        <select class="select" id="testModel" style="min-width:190px"></select>
        <select class="select" id="testMode" style="min-width:132px">
          <option value="standard">国模分组1</option>
          <option value="work">Work分组2</option>
          <option value="local">本地部署分组1</option>
          <option value="local_unlimited">本地部署分组2（无限制）</option>
        </select>
        <button class="btn primary sm" id="btnRunTest">测一下</button>
      </div>
    </div>
    <div id="testResult" class="mt14"></div>
  </div>
  <div class="filterbar">
    <div class="chips" id="tierChips">${tiers.map((t) => `<button class="fchip ${S.modelFilter.tier === t.key ? 'on' : ''}" data-tier="${t.key}">${t.label}</button>`).join('')}</div>
    ${(S.groups && S.groups.length) ? `<select class="select mini" id="modelGroupFilter" style="max-width:190px">
      <option value="">全部分组都能用</option>
      ${S.groups.map((g) => `<option value="${esc(g.code)}" ${S.modelFilter.group === g.code ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}
    </select>` : ''}
    <div class="search">${icon('search')}<input id="modelSearch" placeholder="搜模型 / 厂商" value="${esc(S.modelFilter.q)}"></div>
  </div>
  <div class="model-grid" id="modelGrid"></div>
  <div class="sec">
    <div class="card pad">
      <div class="row between wrap">
        <div><h3 style="font-size:14px">怎么选</h3><div class="tiny">不确定就先用「均衡」，要便宜用「快速」和 Flash 档</div></div>
        <button class="btn sm soft" id="btnCopyBase">${icon('copy')} 复制 Base URL</button>
      </div>
      <div class="endpoint mt14"><span>Base URL</span><b>${esc(location.origin + '/v1')}</b></div>
      <div class="alert mt14">${icon('info')}<div>倍率是相对本站基准价的系数：<b>0.15×</b> 表示每 1000 Token 扣 0.15 积分。
        标「限时免费」的模型不扣费，但上游额度随时可能收回，别拿它跑关键任务。</div></div>
    </div>
  </div>`;

  paintModels();

  const mgf = $('#modelGroupFilter');
  if (mgf) mgf.addEventListener('change', (e) => {
    S.modelFilter.group = e.target.value;
    paintModels();
  });
  $('#tierChips').addEventListener('click', (e) => {
    const b = e.target.closest('[data-tier]');
    if (!b) return;
    S.modelFilter.tier = b.dataset.tier;
    $$('#tierChips .fchip').forEach((x) => x.classList.toggle('on', x === b));
    paintModels();
  });
  const gp = $('#modelGroupPick');
  if (gp) gp.addEventListener('change', () => { S.modelMode = gp.value; ROUTES.models(); });
  $('#modelSearch').addEventListener('input', (e) => {
    S.modelFilter.q = e.target.value.trim().toLowerCase();
    paintModels();
  });
  $('#btnCopyBase').addEventListener('click', () => copyText(location.origin + '/v1', 'Base URL 已复制'));
  $('#btnModelProbe').addEventListener('click', probeChannel);

  const tsel = $('#testModel');
  if (tsel) {
    tsel.innerHTML = S.models.map((m) =>
      `<option value="${esc(m.model)}">${esc(m.name)}</option>`).join('');
    $('#btnRunTest').addEventListener('click', async () => {
      const model = tsel.value;
      const mode = $('#testMode').value;
      const box = $('#testResult');
      const btn = $('#btnRunTest');
      btn.disabled = true; btn.textContent = '测试中…';
      box.innerHTML = '<div class="tiny">正在发一句「你好」…</div>';
      try {
        const d = await api('/api/models/test', { method: 'POST', body: { model, mode } });
        const label = MODE_LABEL[mode] || '标准分组';
        if (d.ok) {
          box.innerHTML = `<div class="alert ok">${icon('check')}<div style="min-width:0">
            <b>${esc(model)} · ${label} · ${d.latency_ms} ms</b>
            <div style="margin-top:6px;white-space:pre-wrap;line-height:1.7">${esc(d.content || '（空回复）')}</div>
            <div class="tiny mt8">扣费 ${d.cost == null ? '—' : num(d.cost, 4)} · 余额 ${d.balance == null ? '—' : num(d.balance, 2)}</div>
          </div></div>`;
        } else {
          box.innerHTML = `<div class="alert bad">${icon('warn')}<div style="min-width:0">
            <b>失败 · ${esc(model)} · ${label} · ${d.latency_ms} ms</b>
            <div style="margin-top:6px;word-break:break-all;line-height:1.7">${esc(d.error || '未知错误')}</div>
          </div></div>`;
        }
      } catch (e) {
        box.innerHTML = `<div class="alert bad">${icon('warn')}<div>${esc(e.message)}</div></div>`;
      } finally {
        btn.disabled = false; btn.textContent = '测一下';
      }
    });
  }
};

function paintModels() {
  const { tier, q, group } = S.modelFilter;
  // 分组过滤：只有该分组能用的模型才显示（本地模型对所有分组开放，单独处理）
  let gids = null;
  if (group) {
    const gd = S.groupModelIds && S.groupModelIds[group];
    if (gd) gids = new Set(gd);
  }
  const list = S.models.filter((m) => {
    if (tier === 'local') { if (m.vendor !== '本地部署') return false; }
    else if (tier !== 'all' && m.tier !== tier) return false;
    if (gids && !gids.has(m.model) && m.vendor !== '本地部署') return false;
    if (q && !(m.name + ' ' + m.model + ' ' + m.vendor).toLowerCase().includes(q)) return false;
    return true;
  });
  const grid = $('#modelGrid');
  if (!list.length) { grid.innerHTML = `<div class="card" style="grid-column:1/-1"><div class="empty"><b>没找到</b>换个关键词，或切到「全部」</div></div>`; return; }
  grid.innerHTML = list.map((m) => `
    <article class="model-card card" data-model="${esc(m.model)}">
      <div class="mc-top">
        <div class="mc-logo" style="--mc:${m.color}">${esc((m.vendor || m.name).slice(0, 2))}</div>
        <div class="mc-name"><b>${esc(m.name)}</b><small>${esc(m.vendor)} · ${esc(m.ctx)}</small></div>
        <div class="mc-mult ${m.free ? 'free' : ''}">${m.mult.toFixed(2)}<small>×</small></div>
      </div>
      <div class="mc-desc">${esc(m.desc)}</div>
      <div class="mc-foot">
        <span class="tag ${m.free ? 'ok' : ''}">${m.free ? '0 积分' : num(m.mult, 2) + ' 积分 / 千 Token'}</span>
        <span class="tag line">${esc(m.tag)}</span>
        <div class="acts">
          <button class="iconbtn" data-sample="${esc(m.model)}" title="接入示例">${icon('doc')}</button>
          <button class="iconbtn" data-copy="${esc(m.model)}" title="复制模型 ID">${icon('copy')}</button>
        </div>
      </div>
    </article>`).join('');

  $$('#modelGrid .model-card').forEach((el) => {
    el.addEventListener('click', (e) => {
      if (e.target.closest('button')) return;
      showModelDetail(el.dataset.model);
    });
  });
  $$('[data-sample]').forEach((b) => b.addEventListener('click', () => showModelSample(b.dataset.sample)));
}

function showModelDetail(id) {
  const m = S.models.find((x) => x.model === id);
  if (!m) return;
  modal({
    title: m.name,
    sub: `${m.vendor} · ${m.ctx} 上下文 · ${m.mult.toFixed(2)}× 倍率`,
    body: `<div class="alert">${icon('info')}<div>${esc(m.desc)}</div></div>
      <div class="stats-inline mt14">
        <div><b>${m.free ? '免费' : num(m.mult, 2)}</b><span>积分 / 千 Token</span></div>
        <div><b>${esc(m.ctx)}</b><span>上下文</span></div>
        <div><b>${esc(m.tag)}</b><span>标签</span></div>
      </div>
      <div class="divider"></div>
      <div class="tiny">模型 ID</div>
      <div class="endpoint mt8"><b>${esc(m.model)}</b><button class="iconbtn" data-copy="${esc(m.model)}">${icon('copy')}</button></div>`,
    actions: [{ label: '接入示例', cls: 'ghost', onClick: () => showModelSample(m.model) },
      { label: '复制 ID', cls: 'primary', onClick: () => copyText(m.model, '模型 ID 已复制') }],
  });
}

function showModelSample(id) {
  const m = S.models.find((x) => x.model === id);
  const base = location.origin + '/v1';
  const key = (S.keys && S.keys[0] && S.keys[0].key) || 'sk-wb-你的密钥';
  const code = `curl ${base}/chat/completions \\
  -H "Authorization: Bearer ${key}" \\
  -H "Content-Type: application/json" \\
  -d '{"model":"${id}","messages":[{"role":"user","content":"你好"}]}'`;
  modal({
    title: '接入示例 · ' + (m ? m.name : id),
    sub: '把 model 换成这个 id 就行',
    wide: true,
    body: `<div class="codebox">${esc(code)}<button class="copybtn" data-copy-code>${icon('copy')} 复制</button></div>
      <div class="alert mt14">${icon('info')}<div>流式请求加 <code>"stream": true</code>；余额不足会返回 402，失败请求不计费。</div></div>`,
    actions: [{ label: '关闭', cls: 'ghost' }],
    onOpen: (wrap) => {
      const b = wrap.querySelector('[data-copy-code]');
      if (b) b.addEventListener('click', () => copyText(code, '示例已复制'));
    },
  });
}

async function probeChannel() {
  const key = (S.keys && S.keys[0] && S.keys[0].key) || '';
  if (!key) { toast('还没有密钥', '先去 API 密钥页生成一把', 'warn'); go('keys'); return; }
  toast('正在测通道', '拿 wb-fast 打一次真实请求', 'info');
  try {
    const r = await fetch('/v1/chat/completions', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + key },
      body: JSON.stringify({ model: 'wb-fast', messages: [{ role: 'user', content: '只回复 ok' }], max_tokens: 8 }),
    });
    const j = await r.json();
    if (!r.ok) throw new Error(j.detail || ('HTTP ' + r.status));
    modal({
      title: '通道正常',
      sub: j.model + ' → ' + (j.x_wb_upstream || 'auto'),
      body: `<div class="alert">${icon('check')}<div>上游返回：${esc((j.choices && j.choices[0].message.content || '').slice(0, 200) || '(空)')}</div></div>
        <div class="stats-inline mt14"><div><b>${num(j.x_wb_cost || 0, 4)}</b><span>本次扣费</span></div>
        <div><b>${num(j.x_wb_balance, 2)}</b><span>剩余积分</span></div></div>`,
      actions: [{ label: '好', cls: 'primary' }],
    });
  } catch (e) {
    modal({ title: '通道异常', body: `<div class="alert bad">${icon('warn')}<div>${esc(e.message)}</div></div>`, actions: [{ label: '知道了', cls: 'ghost' }] });
  }
}

/* ---------------------------------------------------------------- 密钥 */
/* ---------------------------------------------------------------- 价格 */
ROUTES.prices = async function () {
  const d = await api('/api/prices');
  renderShell0();
  const gs = d.groups || [];
  const ms = (d.models || []).slice().sort((a, b) => a.base - b.base);
  const COLS = ['standard', 'work', 'local', 'local_unlimited'];
  const cname = {};
  gs.forEach((g) => { cname[g.code] = g.name; });

  const gcards = gs.map((g) => `
    <div class="gcard">
      <div class="gc-top"><b>${esc(g.name)}</b>
        <span class="tag ${g.charge === 'own' ? 'accent' : 'ok'}">${g.charge === 'own' ? '用绑定账号积分' : '扣站内积分'}</span></div>
      <div class="gc-rate">${g.rate}<i>×</i></div>
      <div class="gc-sub">${g.rpm ? `限速 ${g.rpm} 次/分` : '不限速'}${g.concurrency ? ` · 并发 ${g.concurrency}` : ' · 不限并发'}</div>
      <div class="tiny mt8">${esc(g.note || '')}</div>
    </div>`).join('');

  const CPY = Number(d.credit_per_yuan || 10);        // 每元多少积分
  const rows = ms.map((m) => {
    const ours = Math.min(...(Object.values(m.prices) || [0]));
    const perM = ours * 1000 / CPY;                  // 积分/千Token → 元/百万Token
    const yuan = perM.toFixed(2);
    const ref = m.ref_price || 0;
    let cmp = '<span class="sub">待填</span>';
    if (ref > 0) {
      const save = ((ref - perM) / ref) * 100;
      cmp = save >= 0
        ? `<span class="tag ok">比官方便宜 ${save.toFixed(0)}%</span>`
        : `<span class="tag warn">比官方贵 ${Math.abs(save).toFixed(0)}%</span>`;
    }
    const cell = (c) => (m.groups || []).includes(c)
      ? `<span class="${m.prices[c] > 0 ? '' : 'free-num'}">${m.prices[c].toFixed(3)}</span>`
      : '<span class="sub">—</span>';
    return `<tr>
      <td class="strong">${esc(m.name)}<div class="sub">${esc(m.vendor)}${m.local ? ' · 本地' : ''}</div></td>
      <td class="num">${m.base.toFixed(3)}</td>
      ${COLS.map((c) => `<td class="num">${cell(c)}</td>`).join('')}
      <td class="num"><b>¥${yuan}</b></td>
      <td class="num">${ref > 0 ? '¥' + ref.toFixed(2) : '<span class="sub">—</span>'}</td>
      <td>${cmp}</td>
    </tr>`;
  }).join('');

  $('#view').innerHTML = `
  ${pageHead('价格', `实际扣费 = 模型倍率 × 分组倍率 × 千 Token。当前充值比例 <b>1 元 = ${CPY} 积分</b>，右列按此折算成「元 / 百万 Token」。`)}
  <div class="gcards">${gcards}</div>
  <div class="sec">
    <div class="sec-head"><div><h2>${icon('chart')} 模型价格表</h2>
      <p>单位：积分 / 千 Token。「官方 ¥」按 <b>75% 输入 + 25% 输出</b> 的混合价折算（2026-11 各家公开价目），
        未收录的留空，可在后台模型页自行填写。</p></div></div>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>模型</th><th>基础倍率</th>
        ${COLS.map((c) => `<th>${esc(cname[c] || c)}</th>`).join('')}
        <th>本站 ≈ ¥/百万</th><th>官方 ¥/百万</th><th>对比</th></tr></thead>
      <tbody>${rows}</tbody></table></div>
  </div>`;
};

ROUTES.keys = async function () {
  const [r, gd] = await Promise.all([
    api('/api/user/keys'),
    api('/api/groups').catch(() => ({ groups: [] })),
  ]);
  S.keys = r.keys || [];
  S.groups = (gd && gd.groups) || S.groups || [];
  renderShell0();
  const base = location.origin + '/v1';
  const rows = S.keys.map((k) => `
    <div class="keyrow" data-id="${k.id}">
      <div class="kb">
        <b>${esc(k.name)} <span class="tag ${(S.groups.find(g => g.code === k.mode) || {}).kind === 'local' ? 'ok' : k.mode === 'work' ? 'accent' : 'info'}">${esc(k.mode_label || (k.mode === 'work' ? 'Work 分组' : '标准分组'))}</span>
          ${k.enabled ? '' : '<span class="tag bad">已停用</span>'}</b>
        <code>${esc(k.masked)}</code>
      </div>
      <div class="meta">${int(k.total_calls)} 次<br>${num(k.total_cost, 2)} 积分</div>
      <div class="ka">
        <button class="btn sm ghost" data-copy="${esc(k.key)}">${icon('copy')} 复制</button>
        <select class="select mini" data-gmode="${k.id}" title="改分组，立即生效，密钥不用换">
          ${(S.groups && S.groups.length ? S.groups : []).map((g) => `<option value="${g.code}" ${k.mode === g.code ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}
        </select>
        <button class="iconbtn" data-toggle="${k.id}" title="${k.enabled ? '停用' : '启用'}">${icon(k.enabled ? 'lock' : 'check')}</button>
        <button class="iconbtn" data-del="${k.id}" title="删除">${icon('trash')}</button>
      </div>
    </div>`).join('') || '<div class="empty"><b>还没有密钥</b>下面新建一把</div>';

  $('#view').innerHTML = `
  ${pageHead('API 密钥', '每把密钥绑一个分组，地址只有一个。国模分组1 扣站内积分；Work分组2 用你自己绑定的账号积分；两个本地部署分组跑本站机器上的模型，同样按分组倍率扣站内积分。')}
  <div class="card key-create">
    <div class="field"><span>备注名</span><input class="input" id="keyName" placeholder="例如：Cherry Studio / 我的脚本" maxlength="32"></div>
    <div class="field"><span>分组</span>
      <select class="select" id="keyMode">
        ${(S.groups.length ? S.groups : [
          { code: 'standard', name: '国模分组1', rate: 1, rpm: 0, concurrency: 0, charge: 'balance' },
          { code: 'work', name: 'Work分组2', rate: 1, rpm: 0, concurrency: 0, charge: 'own' },
          { code: 'local', name: '本地部署分组1', rate: 1, rpm: 30, concurrency: 2, charge: 'balance' },
          { code: 'local_unlimited', name: '本地部署分组2（无限制）', rate: 1, rpm: 0, concurrency: 0, charge: 'balance' },
        ]).map((g) => `<option value="${g.code}" ${S.mode === g.code ? 'selected' : ''}>${esc(g.name)} · ${g.rate}×${g.rpm ? ' · ' + g.rpm + ' 次/分' : ''}${g.charge === 'own' ? ' · 用绑定账号积分' : ' · 扣站内积分'}</option>`).join('')}
      </select></div>
    <button class="btn primary" id="btnNewKey">${icon('plus')} 生成密钥</button>
  </div>
  <div class="sec">
    <div class="sec-head"><div><h2>${icon('key')} 我的密钥</h2><p>共 ${S.keys.length} 把</p></div></div>
    <div class="keylist">${rows}</div>
  </div>
  <div class="sec">
    <div class="card pad">
      <div class="row between wrap">
        <div><h3 style="font-size:14px">Base URL</h3><div class="tiny">OpenAI 兼容；只有这一个地址，走哪套额度看密钥分组</div></div>
        <button class="btn sm dark" id="btnDocs2">${icon('doc')} 完整文档</button>
      </div>
      <div class="endpoint mt14"><span>Base URL</span><b>${esc(base)}</b><button class="iconbtn" data-copy="${esc(base)}">${icon('copy')}</button></div>
      <div class="alert mt14">${icon('warn')}<div>密钥等同于余额，别贴到公开仓库或截图里。怀疑泄露就直接删掉重建。</div></div>
    </div>
  </div>`;

  $('#btnNewKey').addEventListener('click', async () => {
    const name = $('#keyName').value.trim();
    const mode = $('#keyMode').value;
    const btn = $('#btnNewKey'); btn.disabled = true;
    try {
      const r2 = await api('/api/user/keys', { method: 'POST', body: { name, mode } });
      S.keys.unshift(r2.key);
      renderShell0();
      await ROUTES.keys();
      modal({
        title: '密钥已生成',
        sub: r2.key.name + ' · ' + (mode === 'local_unlimited' ? '本地部署分组2（不限速不限并发，扣站内积分）'
          : mode === 'local' ? '本地部署分组1（限流 30 次/分、并发 2，扣站内积分）'
          : mode === 'work' ? 'Work 分组（用绑定账号积分）' : '标准分组（扣站内余额）'),
        body: `<div class="alert warn">${icon('warn')}<div>完整密钥只在这里展示一次，现在复制走。</div></div>
          <div class="endpoint mt14"><b style="user-select:all">${esc(r2.key.key)}</b><button class="iconbtn" data-copy="${esc(r2.key.key)}">${icon('copy')}</button></div>`,
        actions: [{ label: '复制并关闭', cls: 'primary', onClick: () => copyText(r2.key.key, '密钥已复制') }],
      });
    } catch (e) { toast('生成失败', e.message, 'bad'); }
    finally { btn.disabled = false; }
  });

  $$('[data-gmode]').forEach((sel) => sel.addEventListener('change', async () => {
    const kid = sel.dataset.gmode;
    const next = sel.value;
    const name = MODE_LABEL[next] || next;
    sel.disabled = true;
    try {
      await api(`/api/user/keys/${kid}/mode`, { method: 'POST', body: { mode: next } });
      toast('分组已切换', `${name} · 下一笔调用立即按新分组走，密钥不用换`, 'ok', 4000);
      ROUTES.keys();
    } catch (e) {
      sel.disabled = false;
      toast('切换失败', e.message, 'bad');
    }
  }));
  $$('[data-toggle]').forEach((b) => b.addEventListener('click', async () => {
    try {
      const r2 = await api(`/api/user/keys/${b.dataset.toggle}/toggle`, { method: 'POST' });
      toast(r2.enabled ? '已启用' : '已停用', '', r2.enabled ? 'ok' : 'warn');
      ROUTES.keys();
    } catch (e) { toast('操作失败', e.message, 'bad'); }
  }));
  $$('[data-del]').forEach((b) => b.addEventListener('click', async () => {
    const ok = await confirmBox('删除这把密钥？', '<div class="alert bad">' + icon('warn') + '<div>删除后立刻失效，无法恢复。</div></div>', '删除');
    if (!ok) return;
    try { await api(`/api/user/keys/${b.dataset.del}`, { method: 'DELETE' }); toast('已删除', '', 'ok'); ROUTES.keys(); }
    catch (e) { toast('删除失败', e.message, 'bad'); }
  }));
  $('#btnDocs2').addEventListener('click', showApiDocs);
};

function renderShell0() {
  // 只更新侧边栏计数，不重绘整页
  const nav = $('#nav');
  if (!nav || !S.user) return;
  nav.innerHTML = navHTML();
  $$('.navitem').forEach((a) => a.classList.toggle('on', a.dataset.nav === S.page));
}

/* ---------------------------------------------------------------- 日志 */
ROUTES.logs = async function () {
  const f = S.logFilter = S.logFilter || { date: '', model: '', status: '', mode: '', offset: 0, limit: 20 };
  if (!S.models.length) { try { S.models = (await api('/api/models')).models || []; } catch (e) {} }
  if (!S.groups || !S.groups.length) {
    try { S.groups = (await api('/api/groups')).groups || []; } catch (e) {}
  }
  const qs = new URLSearchParams({ limit: f.limit, offset: f.offset });
  if (f.date) qs.set('date', f.date);
  if (f.model) qs.set('model', f.model);
  if (f.status) qs.set('status', f.status);
  if (f.mode) qs.set('mode', f.mode);
  const r = await api('/api/user/logs?' + qs.toString());
  const logs = r.logs || [];
  const total = r.total || 0;
  const pages = Math.max(1, Math.ceil(total / f.limit));
  const cur = Math.floor(f.offset / f.limit) + 1;

  $('#view').innerHTML = `
  ${pageHead('使用日志', `共 ${int(total)} 条请求。失败请求不计费，但会留痕。`,
    `<button class="btn sm ghost" id="btnLogRefresh">${icon('refresh')} 刷新</button>`)}
  <div class="filterbar">
    <input class="input" id="fDate" type="date" style="width:150px" value="${esc(f.date)}">
    <select class="select" id="fModel" style="width:180px">
      <option value="">全部模型</option>
      ${S.models.map((m) => `<option value="${esc(m.model)}" ${f.model === m.model ? 'selected' : ''}>${esc(m.name)}</option>`).join('')}
    </select>
    <select class="select" id="fStatus" style="width:130px">
      <option value="">全部状态</option>
      <option value="ok" ${f.status === 'ok' ? 'selected' : ''}>成功</option>
      <option value="error" ${f.status === 'error' ? 'selected' : ''}>失败</option>
    </select>
    <select class="select" id="fMode" style="width:150px">
      <option value="">全部分组</option>
      ${(S.groups && S.groups.length ? S.groups : [
        { code: 'standard', name: '国模分组1' }, { code: 'work', name: 'Work分组2' },
        { code: 'local', name: '本地部署分组1' }, { code: 'local_unlimited', name: '本地部署分组2' },
      ]).map((g) => `<option value="${esc(g.code)}" ${f.mode === g.code ? 'selected' : ''}>${esc(g.name)}</option>`).join('')}
    </select>
    <button class="btn ghost sm" id="fReset">重置</button>
    <button class="btn ghost sm" id="btnLogCsv">${icon('doc')} 导出 CSV</button>
  </div>
  <div class="tbl-wrap"><table class="tbl logs-tbl">
    <thead><tr><th>时间</th><th>模型</th><th>模式</th><th>Token</th><th>费用</th><th>延迟</th><th>状态</th></tr></thead>
    <tbody>${logs.length ? logs.map((l) => `<tr>
      <td class="sub">${esc(shortTime(l.created_at))}</td>
      <td><b style="font-size:12px">${esc(l.model)}</b><div class="sub">${esc(l.channel || '')}</div></td>
      <td><span class="tag ${l.mode === 'work' ? 'accent' : 'line'}">${l.mode === 'work' ? 'Work' : '标准'}</span></td>
      <td class="num">${int(l.tokens)}</td>
      <td class="num">${num(l.cost, 4)}</td>
      <td class="num">${int(l.latency_ms)}ms</td>
      <td><span class="tag ${l.status === 'ok' ? 'ok' : 'bad'}">${l.status === 'ok' ? '成功' : '失败'}</span></td>
    </tr>`).join('') : '<tr><td colspan="7" class="empty-cell">这个筛选条件下没有记录</td></tr>'}</tbody>
  </table></div>
  <div class="pager"><span>第 ${cur} / ${pages} 页 · 共 ${int(total)} 条</span>
    <div class="row" style="gap:6px">
      <button class="btn sm ghost" id="pPrev" ${f.offset <= 0 ? 'disabled' : ''}>上一页</button>
      <button class="btn sm ghost" id="pNext" ${cur >= pages ? 'disabled' : ''}>下一页</button>
    </div></div>`;

  const apply = () => {
    f.date = $('#fDate').value; f.model = $('#fModel').value;
    f.status = $('#fStatus').value; f.mode = $('#fMode').value; f.offset = 0;
    ROUTES.logs();
  };
  $('#fDate').addEventListener('change', apply);
  $('#fModel').addEventListener('change', apply);
  $('#fStatus').addEventListener('change', apply);
  $('#fMode').addEventListener('change', apply);
  $('#fReset').addEventListener('click', () => { S.logFilter = { ...f, date: '', model: '', status: '', mode: '', offset: 0 }; ROUTES.logs(); });
  $('#btnLogRefresh').addEventListener('click', () => ROUTES.logs());
  const csvBtn = $('#btnLogCsv');
  if (csvBtn) csvBtn.addEventListener('click', () => {
    const q2 = new URLSearchParams();
    if (f.date) q2.set('date', f.date);
    if (f.model) q2.set('model', f.model);
    if (f.status) q2.set('status', f.status);
    if (f.mode) q2.set('mode', f.mode);
    // 带 token 下载：用 fetch + blob 触发，token 不能放 URL
    fetch('/api/user/logs.csv?' + q2.toString(), {
      headers: { Authorization: 'Bearer ' + S.token },
    }).then((r) => {
      if (!r.ok) throw new Error('导出失败');
      return r.blob();
    }).then((b) => {
      const a = document.createElement('a');
      a.href = URL.createObjectURL(b);
      a.download = 'wb-logs-' + new Date().toISOString().slice(0, 10) + '.csv';
      a.click();
      URL.revokeObjectURL(a.href);
      toast('已导出', 'CSV 已下载');
    }).catch((e) => toast('导出失败', e.message, 'bad'));
  });
  $('#pPrev').addEventListener('click', () => { f.offset = Math.max(0, f.offset - f.limit); ROUTES.logs(); });
  $('#pNext').addEventListener('click', () => { f.offset += f.limit; ROUTES.logs(); });
};

/* ---------------------------------------------------------------- 渠道状态 */
ROUTES.channels = async function () {
  const [r, ms] = await Promise.all([
    api('/api/channels/overview'),
    api('/api/models/stats?days=7').catch(() => ({ models: [] })),
  ]);
  S.channels = r.channels || [];
  const sum = r.summary || {};
  const isAdmin = S.user.role === 'admin';

  const stateMap = {
    online: ['ok', '在线'], degraded: ['warn', '降级'], down: ['bad', '不可用'],
    empty: ['warn', '空池'], disabled: ['bad', '已停用'], planned: ['line', '规划中'],
  };
  const cards = S.channels.map((c) => {
    const [cls, label] = stateMap[c.state] || ['line', c.state || '-'];
    const rate = c.success_rate == null ? '—' : c.success_rate + '%';
    return `<div class="chan card">
      <div class="chan-top"><span class="dot ${c.state === 'online' ? '' : c.state === 'degraded' || c.state === 'empty' ? 'warn' : c.state === 'planned' ? 'off' : 'bad'}"></span>
        <b>${esc(c.name)}</b><span class="tag ${cls}">${label}</span></div>
      <div class="chan-url">${esc(c.base_url || '')}</div>
      <div class="chan-metrics">
        <div><b>${c.accounts_total == null ? '—' : int(c.accounts_total)}</b><span>账号</span></div>
        <div><b>${c.today_calls == null ? 0 : int(c.today_calls)}</b><span>今日调用</span></div>
        <div><b>${rate}</b><span>成功率</span></div>
      </div>
      <div class="chan-bar"><i style="width:${clamp(c.success_rate || 0, 0, 100)}%"></i></div>
      <div class="chan-note">${icon('info')}<span>${esc(c.note || '')}${c.last_detail ? ' · ' + esc(c.last_detail) : ''}</span></div>
    </div>`;
  }).join('');

  const mrows = (ms.models || []).map((m) => `
    <tr>
      <td class="strong">${esc(m.name)}<div class="sub">${esc(m.vendor || '')}</div></td>
      <td class="num">${m.mult === 0 ? '免费' : m.mult + 'x'}</td>
      <td class="num">${m.ttft_ms ? m.ttft_ms + ' ms' : '—'}</td>
      <td class="num">${m.latency_ms ? (m.latency_ms / 1000).toFixed(1) + ' s' : '—'}</td>
      <td class="num">${m.ok_rate == null ? '—' : m.ok_rate + '%'}</td>
      <td class="num">${m.calls || 0}</td>
    </tr>`).join('') || '<tr><td colspan="6" class="empty-cell">最近还没有调用数据</td></tr>';

  $('#view').innerHTML = `
  ${pageHead('渠道状态', '上游账号池的实时健康度。渠道挂了你就不用猜，先来这里看。',
    isAdmin ? `<button class="btn sm ghost" id="btnProbe2">${icon('refresh')} 测试主通道</button>` : '')}
  <div class="kpis">
    <div class="kpi b"><div class="k">池内账号</div><div class="v">${sum.accounts_total == null ? '—' : int(sum.accounts_total)}</div><div class="s">${sum.accounts_total == null ? '仅站主可见' : '含公共池与用户绑定'}</div></div>
    <div class="kpi g"><div class="k">可用账号</div><div class="v">${sum.accounts_available == null ? '—' : int(sum.accounts_available)}</div><div class="s">${sum.accounts_available == null ? '仅站主可见' : '未耗尽、未标记坏号'}</div></div>
    <div class="kpi a"><div class="k">累计请求</div><div class="v">${int(sum.requests)}</div><div class="s">账号池轮询计数</div></div>
    <div class="kpi v"><div class="k">可用模型</div><div class="v">${int(sum.models)}</div><div class="s">站内目录</div></div>
  </div>
  <div class="sec">
    <div class="sec-head"><div><h2>${icon('signal')} 通道列表</h2><p>每 10 分钟自动刷新上游模型缓存；账号耗尽会进入冷却</p></div>
      <span class="tag ${r.engine_loaded ? 'ok' : 'bad'}">${r.engine_loaded ? '中转引擎已加载' : '引擎未加载'}</span></div>
    <div class="chan-grid">${cards}</div>
  </div>
  <div class="sec">
    <div class="sec-head"><div><h2>${icon('chart')} 模型表现</h2>
      <p>近 7 天真实调用：首字耗时、平均耗时、成功率。价格为倍率（积分 / 千 Token），站内所有人都能看</p></div></div>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>模型</th><th>价格</th><th>首字</th><th>平均耗时</th><th>成功率</th><th>调用</th></tr></thead>
      <tbody>${mrows}</tbody></table></div>
  </div>
  <div class="sec">
    <div class="card pad">
      <h3 style="font-size:14px">状态怎么看</h3>
      <div class="stack mt14" style="gap:9px;font-size:12px;color:var(--muted)">
        <div><span class="tag ok">在线</span> 所有账号可用，请求会按最久未用排序轮询。</div>
        <div><span class="tag warn">降级</span> 部分账号耗尽或被标记，仍会重试其余账号。</div>
        <div><span class="tag warn">空池</span> 还没有账号，去 Work 模式绑一个再回来。</div>
        <div><span class="tag bad">不可用</span> 账号全部耗尽或被标记，等额度恢复或补新号。</div>
        <div><span class="tag line">规划中</span> 国际版暂未接入，只在礼包里给了入口。</div>
      </div>
      <div class="alert mt14">${icon('warn')}<div>上游是第三方接口，偶发 5xx / 额度错误很正常。失败请求不计费，遇到连续失败先等 10 分钟再试。</div></div>
    </div>
  </div>`;

  const pb = $('#btnProbe2');
  if (pb) pb.addEventListener('click', probeChannel);
};

/* ---------------------------------------------------------------- 充值 */
ROUTES.recharge = async function () {
  const [pl, or, le] = await Promise.all([
    api('/api/plans'), api('/api/user/orders'), api('/api/user/ledger?limit=30'),
  ]);
  S.plans = pl.plans || [];
  const orders = or.orders || [];
  const ledger = le.ledger || [];
  const bal = (S.stats && S.stats.balance) || 0;
  const st = S.stats || {};

  $('#view').innerHTML = `
  ${pageHead('充值', '兑换码即时到账；套餐订单需要管理员确认。个人项目，不接在线支付。')}
  <div class="balance-hero">
    <div>
      <div class="bl">BALANCE · 账户余额</div>
      <div class="bv">${num(bal, 2)}<small>积分</small></div>
      <div class="bn">DANKO · RELAY · ${esc((S.user.email || '').toUpperCase())}</div>
    </div>
    <div class="br">
      <div><span>今日消费</span><b>${num(st.today_cost, 3)}</b></div>
      <div><span>累计消费</span><b>${num(st.total_cost, 2)}</b></div>
      <div><span>今日调用</span><b>${int(st.today_calls)}</b></div>
    </div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('card')} 充值套餐</h2><p>积分按「倍率 × 千 Token」扣，1 积分 ≈ 1000 Token 的 0.1× 档</p></div>
      <span class="tag">下单后联系管理员确认</span></div>
    <div class="plans">
      ${S.plans.map((p) => `<div class="plan card ${p.tag === '最常买' ? 'hot' : ''}">
        ${p.tag ? `<span class="ptag">${esc(p.tag)}</span>` : ''}
        <div class="pn">${esc(p.name)}</div>
        <div class="pp">¥${p.price}<small> / ${int(p.credits + p.bonus)} 积分</small></div>
        <div class="pc">${esc(p.desc)}${p.bonus ? `<br><b style="color:var(--ok)">含赠送 ${int(p.bonus)}</b>` : ''}</div>
        <button class="btn ${p.tag === '最常买' ? 'primary' : 'ghost'} sm pb" data-plan="${esc(p.id)}">选这个</button>
      </div>`).join('')}
    </div>
  </div>

  <div class="dash-grid" style="align-items:start">
    <div class="card">
      <div class="redeem">
        <div class="field"><span>兑换码</span><input class="input" id="codeInput" placeholder="WB-XXXXXXXXXXXX" autocomplete="off"></div>
        <button class="btn primary" id="btnRedeem">兑换</button>
      </div>
      <div class="divider" style="margin:0 20px"></div>
      <div class="pad" style="padding-top:16px">
        <div class="row between"><h3 style="font-size:13.5px">我的订单</h3><span class="tiny">${orders.length} 笔</span></div>
        <div class="tbl-wrap mt8" style="box-shadow:none"><table class="tbl" style="min-width:0">
          <thead><tr><th>套餐</th><th>金额</th><th>积分</th><th>状态</th><th>时间</th></tr></thead>
          <tbody>${orders.length ? orders.map((o) => `<tr>
            <td>${esc(planName(o.plan_id))}</td><td class="num">¥${o.amount}</td>
            <td class="num">${int(o.credits + o.bonus)}</td>
            <td><span class="tag ${o.status === 'paid' ? 'ok' : 'warn'}">${o.status === 'paid' ? '已到账' : '待确认'}</span></td>
            <td class="sub">${esc(shortTime(o.created_at))}</td></tr>`).join('')
            : '<tr><td colspan="5" class="empty-cell">还没有订单</td></tr>'}</tbody>
        </table></div>
      </div>
    </div>
    <div class="card pad">
      <div class="row between"><h3 style="font-size:13.5px">余额明细</h3><span class="tiny">最近 30 笔</span></div>
      <div class="mt8">
        ${ledger.length ? ledger.map((l) => `<div class="row between" style="padding:9px 0;border-bottom:1px dashed var(--line2)">
          <div style="min-width:0"><b style="font-size:12px">${esc(l.note || l.kind)}</b>
            <div class="tiny">${esc(l.created_at)}</div></div>
          <b class="mono" style="font-size:12px;color:${l.amount >= 0 ? 'var(--ok)' : 'var(--ink)'};white-space:nowrap">${l.amount >= 0 ? '+' : ''}${num(l.amount, 2)}</b>
        </div>`).join('') : '<div class="empty">还没有记录</div>'}
      </div>
    </div>
  </div>`;

  $('#btnRedeem').addEventListener('click', async () => {
    const code = $('#codeInput').value.trim();
    if (!code) { toast('先填兑换码', '', 'warn'); return; }
    const btn = $('#btnRedeem'); btn.disabled = true;
    try {
      const r = await api('/api/user/redeem', { method: 'POST', body: { code } });
      toast(`兑换成功 +${num(r.credits, 0)} 积分`, '余额 ' + num(r.balance, 2), 'ok');
      await refreshMe(); updateBalance(); ROUTES.recharge();
    } catch (e) { toast('兑换失败', e.message, 'bad'); btn.disabled = false; }
  });
  $$('[data-plan]').forEach((b) => b.addEventListener('click', () => buyPlan(b.dataset.plan)));
};

function planName(id) {
  const p = (S.plans || []).find((x) => x.id === id);
  return p ? p.name : id;
}

async function buyPlan(id) {
  const p = (S.plans || []).find((x) => x.id === id);
  if (!p) return;
  const ok = await confirmBox('确认下单', `<div class="alert">${icon('info')}<div>
    <b>${esc(p.name)}</b> · ¥${p.price} · 到账 <b>${int(p.credits + p.bonus)}</b> 积分${p.bonus ? `（含赠送 ${int(p.bonus)}）` : ''}。
    <br>这是个人站，没有接在线支付：下单后把订单号发给管理员，确认后手动到账。</div></div>`, '创建订单');
  if (!ok) return;
  try {
    const r = await api('/api/user/orders', { method: 'POST', body: { plan_id: id } });
    modal({
      title: '订单已创建 · #' + r.order.id,
      sub: p.name + ' · ¥' + p.price,
      body: `<div class="alert warn">${icon('clock')}<div>订单在「待确认」状态。把 <b>#${r.order.id}</b> 和你的注册邮箱发给管理员，确认后积分自动进余额。</div></div>
        <div class="stats-inline mt14"><div><b>${int(p.credits + p.bonus)}</b><span>将到账积分</span></div>
        <div><b>¥${p.price}</b><span>应付金额</span></div></div>`,
      actions: [{ label: '知道了', cls: 'primary' }],
    });
    ROUTES.recharge();
  } catch (e) { toast('下单失败', e.message, 'bad'); }
}

/* ---------------------------------------------------------------- Work 模式 */
ROUTES.work = async function () {
  const w = await api('/api/work/summary');
  S.work = w;
  renderShell0();
  const st = w.stats || {};
  if (!S.gift) { try { S.gift = await api('/api/gifts'); } catch (e) {} }
  const accts = w.accounts || [];
  const runs = w.runs || [];

  const isAdmin = S.user && S.user.role === 'admin';

  // 按归属分组：站主看全站（我的 + 每个用户），普通用户只有自己一组
  const ownerGroups = (() => {
    if (!isAdmin) return [{ key: S.user.id, title: '我的账号', items: accts }];
    const map = new Map();
    accts.forEach((a) => {
      const k = a.owner_id || 0;
      if (!map.has(k)) map.set(k, []);
      map.get(k).push(a);
    });
    const list = [...map.entries()].map(([k, items]) => ({
      key: k,
      title: k === S.user.id ? '我的账号' : (items[0].owner_email || ('用户 #' + k)),
      items,
    }));
    list.sort((x, y) => (x.key === S.user.id ? -1 : y.key === S.user.id ? 1 : x.key - y.key));
    return list;
  })();
  const sumPts = (items) => items.reduce((s, a) => s + (a.points || 0), 0);
  const usable = (items) => items.filter((a) => a.usable !== false && a.status !== 'exhausted' && a.status !== 'banned').length;
  const ago = (ts) => {
    if (!ts) return '待体检';
    const t = Date.parse(String(ts).replace(' ', 'T') + '+08:00');
    if (!t) return ts;
    const s2 = Math.max(0, (Date.now() - t) / 1000);
    if (s2 < 90) return '刚刚';
    if (s2 < 3600) return Math.round(s2 / 60) + ' 分钟前';
    if (s2 < 86400) return Math.round(s2 / 3600) + ' 小时前';
    return Math.round(s2 / 86400) + ' 天前';
  };
  const statusChip = (a) => `<span class="tag ${a.status_tone || 'warn'} pulse-dot" title="${esc(
    (a.check_detail || a.last_error || a.status_label || '')
  )}">${esc(a.status_label || a.status || '未知')}</span>`;

  const acctRow = (a) => `
    <div class="acct ${a.status === 'banned' || a.status === 'bad' ? 'is-banned' : ''}" data-aid="${a.id}">
      <div class="aw">${icon('work')}</div>
      <div class="am">
        <b>${esc(a.label || 'WorkBuddy 账号')}
          <span class="tag ${a.last_checkin_date === todayStr() ? 'ok' : 'warn'}">          ${a.last_checkin_date === todayStr() ? '今日已签' : '今日未签'}</span>
          ${isAdmin && a.owner_id !== S.user.id ? `<span class="tag line" title="账号归属用户">${esc(a.owner_email || ('用户#' + a.owner_id))}</span>` : ''}
          ${statusChip(a)}
          ${a.auto ? '' : '<span class="tag line">自动关闭</span>'}</b>
        <small>${esc(a.phone || '')} · 连登 ${a.last_streak || 0} 天 · 体检 ${ago(a.last_check_at)}</small>
      </div>
      <div class="ap"><b>${num(a.points, 0)}</b><span>积分</span></div>
      <div class="aa">
        <button class="btn sm ghost" data-claim-one="${a.id}">领取</button>
        <button class="btn sm ghost" data-probe="${a.id}" title="立刻探活，刷新状态">体检</button>
        <label class="switch tooltip" data-tip="${a.auto ? '关闭自动领取' : '开启自动领取'}">
          <input type="checkbox" data-auto="${a.id}" ${a.auto ? 'checked' : ''}><span></span></label>
        <button class="iconbtn" data-work-del="${a.id}" title="解绑">${icon('trash')}</button>
      </div>
      ${a.last_error ? `<div class="tiny acct-err" title="${esc(a.last_error)}">最近错误：${esc(a.last_error)}</div>` : ''}
    </div>`;

  const acctRows = accts.length ? ownerGroups.map((g) => `
    <div class="acct-group">
      <div class="acct-group-head">
        <div><b>${esc(g.title)}</b>
          <span class="sub">${g.items.length} 个号 · ${usable(g.items)} 个可用 · 今日已签 ${g.items.filter((a) => a.last_checkin_date === todayStr()).length}</span></div>
        <div class="agp"><b>${num(sumPts(g.items), 0)}</b><span>积分</span></div>
      </div>
      ${g.items.map(acctRow).join('')}
    </div>`).join('') : `<div class="card"><div class="empty"><b>还没有绑定 WorkBuddy</b>
      <div>绑一个，签到和任务就能自动跑</div>
      <button class="btn primary sm mt14" id="btnAddWork2">${icon('plus')} 绑定账号</button></div></div>`;

  const runRows = runs.map((r) => `<div class="run">
    <div class="rt">${esc(shortTime(r.created_at))}</div>
    <div class="rb"><b>${esc(r.label || ('账号 #' + r.account_id))}</b><p>${esc(r.summary || '')}</p></div>
    <div class="rc ${r.credits > 0 ? '' : 'zero'}">${r.credits > 0 ? '+' + num(r.credits, 0) : '0'}</div>
  </div>`).join('') || '<div class="empty">还没有运行记录</div>';

  $('#view').innerHTML = `
  <div class="work-hero">
    <div>
      <div class="eyebrow" style="font-size:9.5px;letter-spacing:.22em;font-weight:800;opacity:.65;margin-bottom:7px">WORK MODE · 账号托管</div>
      <h1>签到、任务、连登，一次跑完</h1>
      <p>绑定你自己的 WorkBuddy 账号，点一下就把每日签到、成长任务、连登、旅行、夜猫子补偿全过一遍。
        也可以用 API 吃到自己的账号额度：密钥选 Work 分组就行，地址还是 <code style="opacity:.9">/v1</code>。</p>
      <div class="wh-actions">
        <button class="btn primary" id="btnClaimAll" ${accts.length ? '' : 'disabled'}>${icon('spark')} 一键领取全部</button>
        <button class="btn ghost" id="btnRefreshPoints" ${accts.length ? '' : 'disabled'}>${icon('refresh')} 刷新积分</button>
        <button class="btn ghost" id="btnAddWork">${icon('plus')} 绑定账号</button>
      </div>
    </div>
    <div style="text-align:right;position:relative;z-index:2">
      <div style="font-size:10.5px;opacity:.6;letter-spacing:.1em">NEXT AUTO CLAIM</div>
      <div style="font-size:28px;font-weight:800;letter-spacing:-1px">${esc(w.checkin_at || '08:10')}</div>
      <div style="font-size:10.5px;opacity:.6">Asia/Shanghai · 每天</div>
    </div>
  </div>

  <div class="work-stats">
    <div class="work-stat"><b>${st.accounts || 0}</b><span>${isAdmin ? '全站账号' : '已绑定账号'}</span></div>
    <div class="work-stat"><b class="ok-num">${st.ok || 0}</b><span>正常可用</span></div>
    <div class="work-stat"><b class="warn-num">${st.warn || 0}</b><span>额度/临时异常</span></div>
    <div class="work-stat"><b class="bad-num">${st.bad || 0}</b><span>封禁停用</span></div>
  </div>

  ${isAdmin && accts.length ? `<div class="sec">
    <div class="sec-head"><div><h2>${icon('chart')} 全站账号汇总</h2>
      <p>按归属人合计：${accts.length} 个号 · ${usable(accts)} 个可用 · 合计 ${num(sumPts(accts), 0)} 积分</p></div></div>
    <div class="card pad"><div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>归属</th><th>账号</th><th>可用</th><th>今日已签</th><th>积分合计</th></tr></thead>
      <tbody>${ownerGroups.map((g) => `<tr>
        <td class="strong">${esc(g.title)}</td>
        <td class="num">${g.items.length}</td>
        <td class="num">${usable(g.items)}</td>
        <td class="num">${g.items.filter((a) => a.last_checkin_date === todayStr()).length}</td>
        <td class="num">${num(sumPts(g.items), 0)}</td></tr>`).join('')}
      </tbody></table></div></div>
  </div>` : ''}

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('users')} ${isAdmin ? '全站 WorkBuddy 账号' : '我的 WorkBuddy 账号'}</h2><p>${isAdmin ? '用户自己绑的号也在这里，你都能调用、也能看到归属；你名下的号同时是全站公共额度' : '只显示你自己绑定的账号，别人看不到；没绑号或额度用完时按余额走站主公共池'}${w.engine_loaded ? ' · 中转引擎已加载' : ' · 引擎未加载，只能看不能跑'}</p></div>
      <div class="row-gap">
        <button class="btn sm ghost" id="btnProbeAll">${icon('refresh')} 全部体检</button>
        <button class="btn sm ghost" id="btnBulkWork">${icon('doc')} 批量导入</button>
      </div></div>
    <div class="acct-list">${acctRows}</div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('clock')} 领取记录</h2><p>最近 12 次运行</p></div></div>
    <div class="card pad runlist">${runRows}</div>
  </div>

  <div class="sec">
    <div class="sec-head"><div><h2>${icon('work')} 怎么运转</h2><p>只调用官方 App 里存在的接口，一天一次</p></div></div>
    <div class="work-forms">
      <div class="card form-card">
        <h3>每天 08:10 自动签到</h3>
        <div class="sub">北京时区。只在账号开关打开时执行，失败不影响其他账号。</div>
        <div class="stack" style="gap:8px;font-size:12px;color:var(--muted)">
          <div>1. 刷新 AT / RT，失效自动续期</div>
          <div>2. 签到 + 连登 + 旅行 + 夜猫子补偿</div>
          <div>3. 成长任务逐个领取</div>
          <div>4. 结果写进上面的记录，积分回读</div>
        </div>
      </div>
      <div class="card form-card">
        <h3>Work 分组 API</h3>
        <div class="sub">密钥选 Work 分组即可：优先用你自己绑定的账号、不扣站内余额；自己没号或额度用完时回落站主公共池，按余额计费。</div>
        <div class="endpoint"><b>${esc(location.origin + '/v1')}</b><button class="iconbtn" data-copy="${esc(location.origin + '/v1')}">${icon('copy')}</button></div>
        <div class="alert mt14">${icon('warn')}<div>上游风控在平台手里。别拿几十个号高频刷，封号风险自担；建议一天一次、只跑自己的号。</div></div>
      </div>
    </div>
  </div>`;

  $('#btnAddWork').addEventListener('click', showAddWork);
  const addBtn2 = $('#btnAddWork2'); if (addBtn2) addBtn2.addEventListener('click', showAddWork);
  $('#btnBulkWork').addEventListener('click', showBulkWork);
  $('#btnClaimAll').addEventListener('click', () => claimWork(null));
  $('#btnRefreshPoints').addEventListener('click', refreshPoints);
  $$('[data-probe]').forEach((b) => b.addEventListener('click', async () => {
    const id = b.dataset.probe;
    b.disabled = true; b.textContent = '体检中…';
    try {
      const r = await api(`/api/work/accounts/${id}/probe`, { method: 'POST' });
      const kind = r.ok ? 'ok' : (r.status === 'exhausted' ? 'warn' : 'bad');
      toast(r.ok ? '体检通过 · 正常' : `体检结果：${r.label}`, (r.detail || '').slice(0, 90), kind, 4200);
      ROUTES.work();
    } catch (e) {
      b.disabled = false; b.textContent = '体检';
      toast('体检失败', e.message, 'bad');
    }
  }));
  const btnProbeAll = $('#btnProbeAll');
  if (btnProbeAll) btnProbeAll.addEventListener('click', async () => {
    const old = btnProbeAll.innerHTML;
    btnProbeAll.disabled = true; btnProbeAll.textContent = '巡检中…';
    try {
      const r = await api('/api/work/probe-all', { method: 'POST' });
      const u = r.usage || {};
      toast('巡检完成', `正常 ${u.ok || 0} · 额度用尽 ${u.exhausted || 0} · 封禁 ${u.banned || 0} · 异常 ${u.warn || 0}`, 'ok', 5200);
      ROUTES.work();
    } catch (e) {
      btnProbeAll.disabled = false; btnProbeAll.innerHTML = old;
      toast('巡检失败', e.message, 'bad');
    }
  });
  $$('[data-claim-one]').forEach((b) => b.addEventListener('click', () => claimWork(b.dataset.claimOne)));
  $$('[data-auto]').forEach((el) => el.addEventListener('change', async () => {
    try {
      await api(`/api/work/accounts/${el.dataset.auto}/auto?auto=${el.checked ? 1 : 0}`, { method: 'POST' });
      toast(el.checked ? '自动领取已开启' : '自动领取已关闭', '', el.checked ? 'ok' : 'warn');
    } catch (e) { toast('设置失败', e.message, 'bad'); el.checked = !el.checked; }
  }));
  $$('[data-work-del]').forEach((b) => b.addEventListener('click', async () => {
    const ok = await confirmBox('解绑这个账号？', '<div class="alert bad">' + icon('warn') + '<div>只删本地令牌和记录，不会影响 WorkBuddy 账户本身。</div></div>', '解绑');
    if (!ok) return;
    try { await api('/api/work/accounts/' + b.dataset.workDel, { method: 'DELETE' }); toast('已解绑', '', 'ok'); ROUTES.work(); }
    catch (e) { toast('解绑失败', e.message, 'bad'); }
  }));
};

function pointsLabel(n) { return n == null ? '—' : num(n, 0); }

async function claimWork(accountId) {
  const btn = accountId ? $(`[data-claim-one="${accountId}"]`) : $('#btnClaimAll');
  if (btn) { btn.disabled = true; btn.dataset.old = btn.innerHTML; btn.innerHTML = '领取中…'; }
  toast('开始领取', accountId ? '单个账号' : '全部账号，可能要十几秒', 'info', 2600);
  try {
    const url = '/api/work/claim' + (accountId ? '?account_id=' + accountId : '');
    const r = await api(url, { method: 'POST' });
    const results = r.results || [];
    const rows = results.map((x) => {
      const s = x.steps || {};
      const chk = s.checkin || {};
      return `<div style="padding:9px 0;border-bottom:1px dashed var(--line2)">
        <div class="row between"><b style="font-size:12.5px">${esc(x.label || ('账号 #' + x.account_id))}</b>
          <span class="tag ${x.ok ? 'ok' : 'bad'}">${x.ok ? '成功' : '失败'}</span></div>
        <div class="tiny" style="margin-top:3px">签到：${esc(chk.state || chk.message || '-')} · 本次 +${num(x.credits, 0)} 积分
          · 任务 ${((s.tasks || {}).claimed || []).length} 个</div></div>`;
    }).join('');
    modal({
      title: `领取完成 · ${r.succeeded}/${r.ran}`,
      sub: `本次共到账 ${num(r.total_credits, 0)} 积分`,
      wide: true,
      body: rows || '<div class="empty">没有可跑的账号</div>',
      actions: [{ label: '好', cls: 'primary' }],
    });
    await refreshMe().catch(() => {});
    ROUTES.work();
  } catch (e) {
    toast('领取失败', e.message, 'bad', 5200);
    if (btn) { btn.disabled = false; if (btn.dataset.old) btn.innerHTML = btn.dataset.old; }
  }
}

async function refreshPoints() {
  const btn = $('#btnRefreshPoints');
  if (btn) { btn.disabled = true; btn.innerHTML = '刷新中…'; }
  try {
    const r = await api('/api/work/points', { method: 'POST' });
    toast('积分已刷新', '合计 ' + num(r.total, 0), 'ok');
    ROUTES.work();
  } catch (e) { toast('刷新失败', e.message, 'bad'); if (btn) btn.disabled = false; }
}

function showAddWork() {
  modal({
    title: '绑定 WorkBuddy 账号',
    sub: '短信登录最省事；也可以直接贴桌面端的 AT / RT',
    wide: true,
    body: `<div class="tabs" style="margin-bottom:14px"><button class="on" data-wt="sms">短信登录</button><button data-wt="token">令牌导入</button></div>
      <div id="wtSms">
        <div class="form-grid">
          <div class="field full"><span>手机号</span><input class="input" id="wPhone" placeholder="11 位手机号" inputmode="numeric"></div>
          <div class="field"><span>验证码</span><input class="input" id="wCode" placeholder="6 位验证码" inputmode="numeric"></div>
          <div class="field" style="justify-content:flex-end"><button class="btn ghost" id="wSend">发送验证码</button></div>
          <div class="field full"><span>备注（可选）</span><input class="input" id="wLabel" placeholder="主力号 / 小号"></div>
        </div>
        <div class="alert mt14">${icon('info')}<div>验证码由 WorkBuddy 官方下发。登录成功后令牌只存在本地数据库，设置 WB_ENCRYPT_KEY 可静态加密。</div></div>
      </div>
      <div id="wtToken" class="hidden">
        <div class="field"><span>accessToken</span><textarea class="input" id="wAt" placeholder="eyJ... 从桌面端认证文件里取"></textarea></div>
        <div class="field mt8"><span>refreshToken（可选）</span><textarea class="input" id="wRt" placeholder="eyJ..."></textarea></div>
        <div class="form-grid mt8">
          <div class="field"><span>手机号（可选）</span><input class="input" id="wPhone2" placeholder="用于去重"></div>
          <div class="field"><span>备注</span><input class="input" id="wLabel2" placeholder="主力号"></div>
        </div>
      </div>`,
    actions: [{ label: '取消', cls: 'ghost' }, { label: '绑定', cls: 'primary', onClick: async (close, wrap) => {
      const isSms = !wrap.querySelector('#wtSms').classList.contains('hidden');
      try {
        if (isSms) {
          const phone = wrap.querySelector('#wPhone').value.trim();
          const code = wrap.querySelector('#wCode').value.trim();
          if (!phone || !code) { toast('信息不全', '手机号和验证码都要填', 'warn'); return false; }
          await api('/api/work/accounts/login', { method: 'POST', body: { phone, sms_code: code, label: wrap.querySelector('#wLabel').value.trim() } });
        } else {
          const at = wrap.querySelector('#wAt').value.trim();
          if (!at) { toast('缺少令牌', '至少填 accessToken', 'warn'); return false; }
          await api('/api/work/accounts', { method: 'POST', body: {
            access_token: at, refresh_token: wrap.querySelector('#wRt').value.trim(),
            phone: wrap.querySelector('#wPhone2').value.trim(), label: wrap.querySelector('#wLabel2').value.trim(),
          } });
        }
        toast('绑定成功', '可以一键领取了', 'ok');
        ROUTES.work();
      } catch (e) { toast('绑定失败', e.message, 'bad'); return false; }
    } }],
    onOpen: (wrap) => {
      wrap.querySelectorAll('[data-wt]').forEach((b) => b.addEventListener('click', () => {
        wrap.querySelectorAll('[data-wt]').forEach((x) => x.classList.toggle('on', x === b));
        wrap.querySelector('#wtSms').classList.toggle('hidden', b.dataset.wt !== 'sms');
        wrap.querySelector('#wtToken').classList.toggle('hidden', b.dataset.wt !== 'token');
      }));
      wrap.querySelector('#wSend').addEventListener('click', async (e) => {
        const phone = wrap.querySelector('#wPhone').value.trim();
        if (!/^1\d{10}$/.test(phone)) { toast('手机号不对', '填 11 位大陆手机号', 'warn'); return; }
        e.target.disabled = true; e.target.textContent = '发送中…';
        try {
          const r = await api('/api/work/accounts/sms', { method: 'POST', body: { phone } });
          toast(r.ok ? '验证码已发送' : '发送失败', r.message || '', r.ok ? 'ok' : 'bad');
        } catch (err) { toast('发送失败', err.message, 'bad'); }
        finally { e.target.disabled = false; e.target.textContent = '发送验证码'; }
      });
    },
  });
}

function showBulkWork() {
  modal({
    title: '批量导入令牌',
    sub: '每行一个账号：手机号 | accessToken | refreshToken | 备注',
    wide: true,
    body: `<textarea class="input" id="bulkText" style="min-height:180px;font-family:var(--mono);font-size:11.5px"
      placeholder="13800000000 | eyJhbGciOi... | eyJhbGciOi... | 主力号"></textarea>
      <div class="alert mt14">${icon('info')}<div>分隔符支持竖线、逗号、制表符。加密信封（$wbEncrypted）不能用，改用短信登录。</div></div>`,
    actions: [{ label: '取消', cls: 'ghost' }, { label: '导入', cls: 'primary', onClick: async (close, wrap) => {
      const text = wrap.querySelector('#bulkText').value;
      if (!text.trim()) return false;
      try {
        const r = await api('/api/work/accounts/bulk', { method: 'POST', body: { text } });
        toast(`导入完成：成功 ${r.added}，失败 ${r.failed}`, (r.errors || []).slice(0, 2).join('；'), r.failed ? 'warn' : 'ok', 5200);
        ROUTES.work();
      } catch (e) { toast('导入失败', e.message, 'bad'); return false; }
    } }],
  });
}

/* ---------------------------------------------------------------- 管理后台 */
const ADMIN_TABS = [
  ['overview', '概览'], ['stats', '统计'], ['users', '用户'], ['keys', '密钥'], ['orders', '订单'],
  ['codes', '兑换码'], ['models', '模型'], ['groups', '分组'], ['prompts', '提示词'],
  ['gifts', '礼包'], ['channels', '渠道'], ['announcements', '公告'], ['settings', '设置'],
];

ROUTES.admin = async function () {
  if (S.user.role !== 'admin') { go('dashboard'); return; }
  $('#view').innerHTML = `
  ${pageHead('管理后台', '用户、计费、渠道、礼包，一站管完。',
    `<button class="btn sm ghost" id="btnAdminRefresh">${icon('refresh')} 刷新</button>`)}
  <div class="tabs" id="adminTabs">${ADMIN_TABS.map(([k, l]) => `<button data-at="${k}" class="${S.adminTab === k ? 'on' : ''}">${l}</button>`).join('')}</div>
  <div id="adminBody"></div>`;
  $('#adminTabs').addEventListener('click', (e) => {
    const b = e.target.closest('[data-at]');
    if (!b) return;
    S.adminTab = b.dataset.at;
    $$('#adminTabs button').forEach((x) => x.classList.toggle('on', x === b));
    loadAdminTab();
  });
  $('#btnAdminRefresh').addEventListener('click', loadAdminTab);
  await loadAdminTab();
};

async function loadAdminTab() {
  const tab = S.adminTab;
  const body = $('#adminBody');
  body.innerHTML = `<div class="skeleton" style="height:180px;border-radius:18px"></div>`;
  try {
    if (tab === 'overview') await adminOverview(body);
    else if (tab === 'stats') await adminStats(body);
    else if (tab === 'users') await adminUsers(body);
    else if (tab === 'keys') await adminKeys(body);
    else if (tab === 'orders') await adminOrders(body);
    else if (tab === 'codes') await adminCodes(body);
    else if (tab === 'models') await adminModels(body);
    else if (tab === 'groups') await adminGroups(body);
    else if (tab === 'prompts') await adminPrompts(body);
    else if (tab === 'gifts') await adminGifts(body);
    else if (tab === 'channels') await adminChannels(body);
    else if (tab === 'announcements') await adminAnns(body);
    else if (tab === 'settings') await adminSettings(body);
  } catch (e) {
    body.innerHTML = `<div class="card pad"><div class="empty"><b>加载失败</b>${esc(e.message)}</div></div>`;
  }
}

async function adminStats(body) {
  const days = Number((S.adminStatDays || 7));
  const [st, mh] = await Promise.all([
    api('/api/admin/stats?days=' + days),
    api('/api/admin/model-health'),
  ]);
  const daily = st.daily || [];
  const maxC = Math.max(1, ...daily.map((d) => d.calls));
  const maxCost = Math.max(0.0001, ...daily.map((d) => d.cost));
  const byModel = (st.by_model || []).slice(0, 12);
  const mm = Math.max(1, ...byModel.map((m) => m.calls));
  const health = mh.models || [];
  body.innerHTML = `
    <div class="admin-head"><h2>用量统计</h2>
      <div class="row-gap">
        ${[1, 7, 30].map((d) => `<button class="btn sm ${d === days ? 'primary' : 'ghost'}" data-days="${d}">${d === 1 ? '今天' : d + ' 天'}</button>`).join('')}
      </div></div>
    <div class="kpirow">
      <div class="kpi a"><div class="k">调用总数</div><div class="v">${int(st.total_calls)}<small>次</small></div><div class="s">${days} 天内</div></div>
      <div class="kpi b"><div class="k">消耗积分</div><div class="v">${num(st.total_cost, 2)}</div><div class="s">实收</div></div>
      <div class="kpi g"><div class="k">成功率</div><div class="v">${st.success_rate}<small>%</small></div><div class="s">失败 ${int(st.total_calls - Math.round(st.total_calls * st.success_rate / 100))} 次</div></div>
      <div class="kpi v"><div class="k">活跃用户</div><div class="v">${int(st.active_users)}</div><div class="s">有调用记录</div></div>
      <div class="kpi"><div class="k">平均耗时</div><div class="v">${int(st.avg_latency_ms)}<small>ms</small></div><div class="s">首字 ${int(st.avg_ttft_ms)}ms</div></div>
      <div class="kpi"><div class="k">Token</div><div class="v">${int(st.prompt_tokens + st.completion_tokens)}</div><div class="s">入 ${int(st.prompt_tokens)} / 出 ${int(st.completion_tokens)}</div></div>
    </div>
    <div class="card pad mt14">
      <h3 style="margin:0 0 12px">每日趋势</h3>
      <div class="barchart">
        ${daily.map((d) => `<div class="bcol" title="${d.date}: ${d.calls} 次 / ${d.cost} 积分">
          <div class="bstack">
            <div class="bfill" style="height:${(d.cost / maxCost * 100).toFixed(1)}%"></div>
            <div class="bfill2" style="height:${(d.calls / maxC * 100).toFixed(1)}%"></div>
          </div>
          <small>${d.date.slice(5)}</small>
        </div>`).join('') || '<div class="sub">暂无数据</div>'}
      </div>
      <div class="row-gap mt8" style="font-size:11px;color:var(--muted)">
        <span><i class="dot" style="background:var(--accent)"></i> 消耗</span>
        <span><i class="dot" style="background:var(--blue)"></i> 调用数</span>
      </div>
    </div>
    <div class="card pad mt14">
      <h3 style="margin:0 0 12px">模型维度</h3>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>模型</th><th>调用</th><th>消耗</th><th>Token</th><th>成功率</th></tr></thead>
      <tbody>${byModel.map((m) => `<tr>
        <td class="mono" style="font-size:11px">${esc(m.model)}</td>
        <td class="num">${int(m.calls)}</td>
        <td class="num">${num(m.cost, 3)}</td>
        <td class="num">${int(m.tokens)}</td>
        <td class="num"><span class="tag ${m.success_rate >= 95 ? 'ok' : m.success_rate >= 80 ? 'accent' : 'bad'}">${m.success_rate}%</span></td>
      </tr>`).join('') || '<tr><td colspan="5" class="sub">暂无数据</td></tr>'}</tbody></table></div>
    </div>
    <div class="card pad mt14">
      <h3 style="margin:0 0 12px">模型健康度（近 7 天）</h3>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>模型</th><th>调用</th><th>成功率</th><th>平均耗时</th><th>首字延迟</th><th>状态</th></tr></thead>
      <tbody>${health.map((m) => `<tr>
        <td><b style="font-size:12px">${esc(m.name)}</b><div class="sub">${esc(m.model)}</div></td>
        <td class="num">${int(m.calls)}</td>
        <td class="num"><span class="tag ${m.success_rate >= 95 ? 'ok' : m.success_rate >= 80 ? 'accent' : 'bad'}">${m.success_rate}%</span></td>
        <td class="num">${int(m.avg_latency_ms)} ms</td>
        <td class="num">${int(m.avg_ttft_ms)} ms</td>
        <td><span class="tag ${m.listed && m.visible ? 'ok' : 'line'}">${m.listed && m.visible ? '在售' : '已下架'}</span></td>
      </tr>`).join('') || '<tr><td colspan="6" class="sub">暂无数据</td></tr>'}</tbody></table></div>
    </div>`;
  $$('[data-days]').forEach((b) => b.addEventListener('click', () => {
    S.adminStatDays = Number(b.dataset.days); loadAdminTab();
  }));
}

async function adminPrompts(body) {
  const d = await api('/api/admin/prompts');
  const ps = d.prompts || [];
  body.innerHTML = `
    <div class="admin-head"><h2>提示词模板 · ${ps.length}</h2>
      <button class="btn sm primary" id="btnNewPrompt">+ 新建模板</button></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>名称</th><th>内容</th><th></th></tr></thead>
      <tbody>${ps.length ? ps.map((p) => `<tr>
        <td class="strong">${esc(p.name)}</td>
        <td class="sub" style="max-width:420px">${esc((p.content || '').slice(0, 160))}${(p.content || '').length > 160 ? '…' : ''}</td>
        <td class="right">
          <button class="btn sm ghost" data-use-prompt="${esc(p.id)}">套用到分组</button>
          <button class="btn sm ghost" data-edit-prompt="${esc(p.id)}">编辑</button>
          ${p.builtin ? '' : `<button class="btn sm ghost" data-del-prompt="${esc(p.id)}">删除</button>`}</td>
      </tr>`).join('') : '<tr><td colspan="3" class="sub">还没有模板</td></tr>'}</tbody></table></div>
    <div class="alert mt14">${icon('info')}<div>
      模板是可复用的提示词片段。在「分组」页把模板套用到某个分组，
      该分组的每次调用都会自动带上它 —— 每组可以配不同的提示词，彼此独立生效。</div></div>`;

  const np = body.querySelector('#btnNewPrompt');
  if (np) np.addEventListener('click', () => {
    modal({
      title: '新建提示词模板',
      body: `<div class="field"><span>模板名</span><input class="input" id="ptName" placeholder="例如 直给风格" maxlength="60"></div>
        <div class="field mt14"><span>提示词内容</span>
          <textarea class="input" id="ptContent" rows="6" placeholder="先给结论，再给必要的解释。"></textarea></div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/prompts', { method: 'POST', body: {
            name: wrap.querySelector('#ptName').value,
            content: wrap.querySelector('#ptContent').value } });
          toast('已保存'); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  });

  $$('[data-edit-prompt]').forEach((b) => b.addEventListener('click', () => {
    const p = ps.find((x) => String(x.id) === b.dataset.editPrompt);
    modal({
      title: '编辑模板',
      body: `<div class="field"><span>模板名</span><input class="input" id="ptName" value="${esc(p.name)}" maxlength="60"></div>
        <div class="field mt14"><span>提示词内容</span>
          <textarea class="input" id="ptContent" rows="6">${esc(p.content || '')}</textarea></div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/prompts', { method: 'POST', body: {
            id: p.id, name: wrap.querySelector('#ptName').value,
            content: wrap.querySelector('#ptContent').value } });
          toast('已保存'); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  }));

  $$('[data-del-prompt]').forEach((b) => b.addEventListener('click', async () => {
    try {
      await api('/api/admin/prompts/' + b.dataset.delPrompt, { method: 'DELETE' });
      toast('已删除'); loadAdminTab();
    } catch (e) { toast('失败', e.message, 'bad'); }
  }));

  $$('[data-use-prompt]').forEach((b) => b.addEventListener('click', async () => {
    const p = ps.find((x) => String(x.id) === b.dataset.usePrompt);
    const gd = await api('/api/admin/groups');
    const gs = gd.groups || [];
    modal({
      title: '套用到分组',
      sub: p.name,
      body: `<div class="field"><span>选择分组</span>
        <select class="select" id="puGroup">${gs.map((g) => `<option value="${esc(g.code)}">${esc(g.name)}</option>`).join('')}</select></div>
        <div class="alert mt14">${icon('info')}<div>套用会<b>覆盖</b>该分组现有的提示词。</div></div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '套用', cls: 'primary', onClick: async (close, wrap) => {
        const code = wrap.querySelector('#puGroup').value;
        try {
          await api('/api/admin/groups/' + encodeURIComponent(code),
            { method: 'POST', body: { system_prompt: p.content } });
          toast('已套用', code); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  }));
}

async function adminOverview(body) {
  const d = await api('/api/admin/overview');
  const s = d.stats;
  body.innerHTML = `
    <div class="kpis">
      <div class="kpi b"><div class="k">注册用户</div><div class="v">${int(s.users)}</div><div class="s">密钥 ${int(s.keys)} 把</div></div>
      <div class="kpi a"><div class="k">今日调用</div><div class="v">${int(s.today_calls)}</div><div class="s">成功 ${int(s.today_ok)}</div></div>
      <div class="kpi g"><div class="k">今日消费</div><div class="v">${num(s.today_cost, 2)}</div><div class="s">累计 ${num(s.total_cost, 2)}</div></div>
      <div class="kpi v"><div class="k">待确认订单</div><div class="v">${int(s.orders_pending)}</div><div class="s">礼包领取 ${int(s.gifts_claimed)} 次</div></div>
    </div>
    <div class="dash-grid">
      <div class="card chart-card"><div class="chart-head"><div><h3>全站消费</h3><div class="sub">近 14 天</div></div></div>
        <div class="chart">${areaChart(d.series || [])}</div></div>
      <div class="card topmodels">
        <div class="row between"><h3 style="font-size:14px">热门模型</h3><span class="tiny">全站</span></div>
        ${(d.top_models || []).length ? d.top_models.map((m) => {
          const max = Math.max(...d.top_models.map((x) => x.calls), 1);
          return `<div class="tm-row"><div class="nm">${esc(m.name)}</div><div class="n">${int(m.calls)}</div>
            <div class="tm-bar"><i style="width:${Math.max(4, m.calls / max * 100)}%"></i></div></div>`;
        }).join('') : '<div class="empty">暂无数据</div>'}
      </div>
    </div>
    <div class="sec">
      <div class="sec-head"><div><h2>最近注册</h2></div></div>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>邮箱</th><th>角色</th><th>余额</th><th>注册时间</th></tr></thead>
        <tbody>${(d.users || []).map((u) => `<tr><td>${esc(u.email)}</td>
          <td><span class="tag ${u.role === 'admin' ? 'accent' : 'line'}">${u.role === 'admin' ? '管理员' : '用户'}</span></td>
          <td class="num">${num(u.balance, 2)}</td><td class="sub">${esc(shortTime(u.created_at))}</td></tr>`).join('')
          || '<tr><td colspan="4" class="empty-cell">暂无用户</td></tr>'}</tbody></table></div>
    </div>
    <div class="sec">
      <div class="sec-head"><div><h2>全站最近调用</h2></div></div>
      <div class="tbl-wrap"><table class="tbl"><thead><tr><th>用户</th><th>模型</th><th>费用</th><th>状态</th><th>时间</th></tr></thead>
        <tbody>${(d.recent_usage || []).map((l) => `<tr><td class="sub">${esc(l.email)}</td><td>${esc(l.model)}</td>
          <td class="num">${num(l.cost, 4)}</td><td><span class="tag ${l.status === 'ok' ? 'ok' : 'bad'}">${l.status === 'ok' ? '成功' : '失败'}</span></td>
          <td class="sub">${esc(shortTime(l.created_at))}</td></tr>`).join('') || '<tr><td colspan="5" class="empty-cell">暂无调用</td></tr>'}</tbody></table></div>
    </div>`;
}

async function adminUsers(body) {
  const d = await api('/api/admin/users');
  const users = d.users || [];
  body.innerHTML = `
    <div class="admin-head"><h2>用户 · ${users.length}</h2>
      <input class="input" id="uSearch" placeholder="搜邮箱" style="width:220px"></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr>
      <th>邮箱</th><th>角色</th><th>余额</th><th>今日 / 累计</th><th>Work</th><th>礼包</th><th>状态</th><th></th>
      </tr></thead><tbody>${users.map((u) => `<tr data-uid="${u.id}">
        <td><b style="font-size:12px">${esc(u.email)}</b><div class="sub">${esc(shortTime(u.created_at))}</div></td>
        <td><span class="tag ${u.role === 'admin' ? 'accent' : 'line'}">${u.role === 'admin' ? '管理员' : '用户'}</span></td>
        <td class="num">${num(u.balance, 2)}</td>
        <td class="sub">${num(u.today_cost, 3)} / ${num(u.total_cost, 2)}</td>
        <td class="num">${u.work_accounts}</td><td class="num">${u.gifts_claimed}</td>
        <td><span class="tag ${u.enabled ? 'ok' : 'bad'}">${u.enabled ? '正常' : '禁用'}</span></td>
        <td class="right"><button class="btn sm ghost" data-edit-user="${u.id}">编辑</button></td>
      </tr>`).join('') || '<tr><td colspan="8" class="empty-cell">暂无用户</td></tr>'}</tbody></table></div>`;

  $('#uSearch').addEventListener('input', (e) => {
    const q = e.target.value.toLowerCase();
    $$('tbody tr[data-uid]').forEach((tr) => {
      tr.style.display = tr.textContent.toLowerCase().includes(q) ? '' : 'none';
    });
  });
  $$('[data-edit-user]').forEach((b) => b.addEventListener('click', () => {
    const u = users.find((x) => x.id === Number(b.dataset.editUser));
    if (u) editUser(u);
  }));
}

function editUser(u) {
  modal({
    title: '编辑 ' + u.email,
    sub: `注册于 ${u.created_at || '-'}`,
    body: `<div class="form-grid">
      <div class="field"><span>余额</span><input class="input" id="euBal" type="number" step="0.01" value="${u.balance}"></div>
      <div class="field"><span>角色</span><select class="select" id="euRole">
        <option value="user" ${u.role !== 'admin' ? 'selected' : ''}>普通用户</option>
        <option value="admin" ${u.role === 'admin' ? 'selected' : ''}>管理员</option></select></div>
      <div class="field"><span>账号状态</span><select class="select" id="euEnabled">
        <option value="1" ${u.enabled ? 'selected' : ''}>正常</option>
        <option value="0" ${!u.enabled ? 'selected' : ''}>禁用</option></select></div>
      <div class="field"><span>重置密码（留空不改）</span><input class="input" id="euPass" placeholder="至少 6 位"></div>
      <div class="field full"><span>备注</span><input class="input" id="euNote" value="${esc(u.note || '')}"></div>
    </div>`,
    actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
      const payload = {
        balance: Number(wrap.querySelector('#euBal').value),
        role: wrap.querySelector('#euRole').value,
        enabled: wrap.querySelector('#euEnabled').value === '1',
        note: wrap.querySelector('#euNote').value,
      };
      const pw = wrap.querySelector('#euPass').value;
      if (pw) payload.password = pw;
      try {
        await api('/api/admin/users/' + u.id, { method: 'POST', body: payload });
        toast('已保存', u.email, 'ok'); loadAdminTab();
      } catch (e) { toast('保存失败', e.message, 'bad'); return false; }
    } }],
  });
}

async function adminKeys(body) {
  const d = await api('/api/admin/keys');
  const keys = d.keys || [];
  body.innerHTML = `<div class="admin-head"><h2>密钥 · ${keys.length}</h2></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>用户</th><th>备注</th><th>密钥</th><th>模式</th><th>调用</th><th>消费</th><th>状态</th><th></th></tr></thead>
    <tbody>${keys.map((k) => `<tr>
      <td class="sub">${esc(k.email)}</td><td>${esc(k.name)}</td>
      <td class="mono" style="font-size:10.5px">${esc(k.masked)}</td>
      <td><span class="tag ${k.mode === 'work' ? 'accent' : 'line'}">${k.mode === 'work' ? 'Work' : '标准'}</span></td>
      <td class="num">${int(k.total_calls)}</td><td class="num">${num(k.total_cost, 3)}</td>
      <td><span class="tag ${k.enabled ? 'ok' : 'bad'}">${k.enabled ? '启用' : '停用'}</span></td>
      <td class="right"><button class="iconbtn" data-del-key="${k.id}">${icon('trash')}</button></td>
    </tr>`).join('') || '<tr><td colspan="8" class="empty-cell">暂无密钥</td></tr>'}</tbody></table></div>`;
  $$('[data-del-key]').forEach((b) => b.addEventListener('click', async () => {
    if (!(await confirmBox('删除密钥？', '删除后立即失效。', '删除'))) return;
    try { await api('/api/admin/keys/' + b.dataset.delKey, { method: 'DELETE' }); toast('已删除'); loadAdminTab(); }
    catch (e) { toast('失败', e.message, 'bad'); }
  }));
}

async function adminOrders(body) {
  if (!S.plans.length) { try { S.plans = (await api('/api/plans')).plans || []; } catch (e) { /* */ } }
  const d = await api('/api/admin/orders');
  const os = d.orders || [];
  body.innerHTML = `<div class="admin-head"><h2>订单 · ${os.length}</h2></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>#</th><th>用户</th><th>套餐</th><th>金额</th><th>积分</th><th>状态</th><th>时间</th><th></th></tr></thead>
    <tbody>${os.map((o) => `<tr>
      <td class="num">${o.id}</td><td class="sub">${esc(o.email)}</td><td>${esc(planName(o.plan_id))}</td>
      <td class="num">¥${o.amount}</td><td class="num">${int(o.credits + o.bonus)}</td>
      <td><span class="tag ${o.status === 'paid' ? 'ok' : 'warn'}">${o.status === 'paid' ? '已到账' : '待确认'}</span></td>
      <td class="sub">${esc(shortTime(o.created_at))}</td>
      <td class="right">${o.status === 'paid' ? '' : `<button class="btn sm primary" data-pay="${o.id}">确认到账</button>`}</td>
    </tr>`).join('') || '<tr><td colspan="8" class="empty-cell">暂无订单</td></tr>'}</tbody></table></div>`;
  $$('[data-pay]').forEach((b) => b.addEventListener('click', async () => {
    if (!(await confirmBox('确认这笔已收款？', '确认后积分立即加到用户余额，不可撤销。', '确认到账'))) return;
    try { await api('/api/admin/orders/' + b.dataset.pay + '/pay', { method: 'POST' }); toast('已到账'); loadAdminTab(); }
    catch (e) { toast('失败', e.message, 'bad'); }
  }));
}

async function adminCodes(body) {
  const d = await api('/api/admin/codes');
  const codes = d.codes || [];
  body.innerHTML = `
    <div class="card inline-form">
      <div class="field"><span>数量</span><input class="input" id="cCount" type="number" value="5" min="1" max="200"></div>
      <div class="field"><span>每张积分</span><input class="input" id="cCredits" type="number" value="500"></div>
      <div class="field"><span>批次</span><input class="input" id="cBatch" placeholder="可选"></div>
      <div class="field"><span>备注</span><input class="input" id="cNote" placeholder="可选"></div>
      <button class="btn primary" id="btnGen">生成</button>
    </div>
    <div class="admin-head"><h2>兑换码 · ${codes.length}</h2>
      <button class="btn sm ghost" id="btnCopyCodes">${icon('copy')} 复制未用</button></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>兑换码</th><th>积分</th><th>批次</th><th>状态</th><th>创建</th><th></th></tr></thead>
    <tbody>${codes.map((c) => `<tr>
      <td class="mono" style="font-size:11px">${esc(c.code)}</td><td class="num">${num(c.credits, 0)}</td>
      <td class="sub">${esc(c.batch || '')}</td>
      <td><span class="tag ${c.used ? 'line' : 'ok'}">${c.used ? '已用 #' + c.used_by : '未用'}</span></td>
      <td class="sub">${esc(shortTime(c.created_at))}</td>
      <td class="right"><button class="iconbtn" data-copy="${esc(c.code)}">${icon('copy')}</button></td>
    </tr>`).join('') || '<tr><td colspan="6" class="empty-cell">还没有兑换码</td></tr>'}</tbody></table></div>`;
  $('#btnGen').addEventListener('click', async () => {
    const btn = $('#btnGen'); btn.disabled = true;
    try {
      const r = await api('/api/admin/codes', { method: 'POST', body: {
        count: Number($('#cCount').value), credits: Number($('#cCredits').value),
        batch: $('#cBatch').value.trim(), note: $('#cNote').value.trim(),
      } });
      modal({
        title: '生成了 ' + r.codes.length + ' 张',
        body: `<div class="codebox" style="max-height:260px">${esc(r.codes.join('\n'))}</div>`,
        actions: [{ label: '复制全部', cls: 'primary', onClick: () => copyText(r.codes.join('\n'), '兑换码已复制') }],
      });
      loadAdminTab();
    } catch (e) { toast('生成失败', e.message, 'bad'); }
    finally { btn.disabled = false; }
  });
  $('#btnCopyCodes').addEventListener('click', () => {
    const list = codes.filter((c) => !c.used).map((c) => c.code);
    if (!list.length) { toast('没有未用兑换码', '', 'warn'); return; }
    copyText(list.join('\n'), `已复制 ${list.length} 张`);
  });
}

async function adminModels(body) {
  const d = await api('/api/admin/models');
  const ms = (d.models || []).sort((a, b) => b.mult - a.mult);
  body.innerHTML = `
    <div class="admin-head"><h2>模型定价 · ${ms.length}</h2>
      <div class="row-gap">
        <button class="btn sm primary" id="btnNewModel">+ 新建模型</button>
        <button class="btn sm ghost" id="btnAliases">${icon('link')} 别名</button>
        <input class="input mini" id="scaleFactor" type="number" step="0.01" min="0.0001" value="0.1" style="width:88px">
        <button class="btn sm ghost" id="btnScaleModels">${icon('chart')} 整体乘系数</button>
        <button class="btn sm ghost" id="btnResetModels">${icon('refresh')} 恢复默认</button>
      </div></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>模型</th><th>ID</th><th>倍率</th><th>类型</th><th>可见</th><th>启用</th><th></th></tr></thead>
    <tbody>${ms.map((m) => `<tr>
      <td><b style="font-size:12px">${esc(m.name)}</b><div class="sub">${esc(m.vendor)} · ${esc(m.tag)}</div></td>
      <td class="mono" style="font-size:10.5px">${esc(m.model)}</td>
      <td class="num">${m.mult.toFixed(3)}</td>
      <td><span class="tag ${m.local ? 'ok' : 'info'}">${m.local ? '本地' : m.builtin ? '内置' : '自定义'}</span></td>
      <td><span class="tag ${m.visible ? 'ok' : 'line'}">${m.visible ? '展示' : '隐藏'}</span></td>
      <td><span class="tag ${m.enabled ? 'ok' : 'bad'}">${m.enabled ? '启用' : '停用'}</span></td>
      <td class="right">
        <button class="btn sm ghost" data-edit-model="${esc(m.model)}">调整</button>
        ${m.builtin ? '' : `<button class="btn sm ghost" data-del-model="${esc(m.model)}">删除</button>`}</td>
    </tr>`).join('')}</tbody></table></div>
    <div class="alert mt14">${icon('info')}<div>
      <b>新建模型</b>可以加站上没有的模型：填上游真实 id（上游候选用逗号分隔，第一个是首选），
      本地模型把「本地端点」填成 http://127.0.0.1:8080 这样的地址即可。
      <b>别名</b>让用户能用习惯写法调用，比如把 gpt-4o 指向 deepseek-4.1-flash。</div></div>`;

  const nmBtn = body.querySelector('#btnNewModel');
  if (nmBtn) nmBtn.addEventListener('click', () => {
    const gs = (S.groups && S.groups.length) ? S.groups : [];
    modal({
      title: '新建模型',
      sub: '填上游真实 id，客户端就能直接调这个模型',
      wide: true,
      body: `<div class="form-grid">
        <div class="field"><span>模型 ID（客户端调用时用的名字）</span>
          <input class="input" id="nmId" placeholder="例如 deepseek-v4.1" maxlength="64"></div>
        <div class="field"><span>显示名称</span>
          <input class="input" id="nmName" placeholder="例如 DeepSeek V4.1" maxlength="80"></div>
        <div class="field"><span>倍率（积分/千 Token）</span>
          <input class="input" id="nmPrice" type="number" step="0.01" min="0" value="0.1"></div>
        <div class="field"><span>厂商</span>
          <input class="input" id="nmVendor" placeholder="例如 DeepSeek" maxlength="60"></div>
        <div class="field"><span>上下文</span>
          <input class="input" id="nmCtx" placeholder="例如 128K" maxlength="40"></div>
        <div class="field"><span>标签</span>
          <input class="input" id="nmTag" placeholder="例如 长文本" maxlength="40"></div>
        <div class="field full"><span>上游候选 id（逗号分隔，第一个是首选；账号池模型填真实上游 id）</span>
          <input class="input" id="nmUpstream" placeholder="例如 deepseek-v4.1,deepseek-4.1-flash"></div>
        <div class="field"><span>类型</span>
          <select class="select" id="nmLocal">
            <option value="0">账号池模型（走 Work 账号）</option>
            <option value="1">本地模型（跑本站 CPU）</option>
          </select></div>
        <div class="field"><span>本地端点（本地模型填 URL，账号池留空）</span>
          <input class="input" id="nmEndpoint" placeholder="例如 http://127.0.0.1:8080"></div>
        <div class="field full"><span>描述</span>
          <input class="input" id="nmDesc" maxlength="200"></div>
        <div class="field full"><span>归属分组（可多选，决定哪些分组能用它）</span>
          <div class="mgrid-checks">${gs.map((g) => `<label class="mcheck">
            <input type="checkbox" value="${esc(g.code)}" checked><span><b>${esc(g.name)}</b></span></label>`).join('')}</div></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '创建', cls: 'primary', onClick: async (close, wrap) => {
        const groups = Array.from(wrap.querySelectorAll('.mgrid-checks input:checked')).map((x) => x.value);
        try {
          await api('/api/admin/models', { method: 'POST', body: {
            model: wrap.querySelector('#nmId').value.trim(),
            name: wrap.querySelector('#nmName').value.trim(),
            price: Number(wrap.querySelector('#nmPrice').value),
            vendor: wrap.querySelector('#nmVendor').value,
            ctx: wrap.querySelector('#nmCtx').value,
            tag: wrap.querySelector('#nmTag').value,
            desc: wrap.querySelector('#nmDesc').value,
            upstream: wrap.querySelector('#nmUpstream').value,
            is_local: wrap.querySelector('#nmLocal').value === '1',
            endpoint: wrap.querySelector('#nmEndpoint').value,
            groups,
          } });
          toast('已创建', '模型已上架');
          loadAdminTab();
        } catch (e) { toast('创建失败', e.message, 'bad'); return false; }
      } }],
    });
  });

  const alBtn = body.querySelector('#btnAliases');
  if (alBtn) alBtn.addEventListener('click', async () => {
    const r = await api('/api/admin/aliases');
    const als = r.aliases || [];
    modal({
      title: '模型别名',
      sub: '别名 → 实际模型的映射，用户可以用习惯写法调用',
      wide: true,
      body: `<div class="form-grid">
          <div class="field"><span>别名</span><input class="input" id="alAlias" placeholder="例如 gpt-4o"></div>
          <div class="field"><span>指向模型</span>
            <select class="select" id="alModel">${ms.map((m) => `<option value="${esc(m.model)}">${esc(m.name)} (${esc(m.model)})</option>`).join('')}</select></div>
        </div>
        <div class="tbl-wrap mt14"><table class="tbl"><thead><tr><th>别名</th><th>指向</th><th></th></tr></thead>
        <tbody>${als.length ? als.map((a) => `<tr>
          <td class="mono">${esc(a.alias)}</td><td>${esc(a.model)}</td>
          <td class="right"><button class="btn sm ghost" data-del-alias="${esc(a.alias)}">删除</button></td>
        </tr>`).join('') : '<tr><td colspan="3" class="sub">还没有别名</td></tr>'}</tbody></table></div>`,
      actions: [
        { label: '添加', cls: 'primary', onClick: async (close, wrap) => {
          try {
            await api('/api/admin/aliases', { method: 'POST', body: {
              alias: wrap.querySelector('#alAlias').value.trim(),
              model: wrap.querySelector('#alModel').value } });
            toast('已添加');
            loadAdminTab();
          } catch (e) { toast('失败', e.message, 'bad'); return false; }
        } },
        { label: '关闭', cls: 'ghost' },
      ],
      onOpen: (wrap) => {
        wrap.querySelectorAll('[data-del-alias]').forEach((b) => b.addEventListener('click', async () => {
          try {
            await api('/api/admin/aliases/' + encodeURIComponent(b.dataset.delAlias), { method: 'DELETE' });
            toast('已删除'); loadAdminTab();
          } catch (e) { toast('失败', e.message, 'bad'); }
        }));
      },
    });
  });

  $$('[data-del-model]').forEach((b) => b.addEventListener('click', async () => {
    const mid = b.dataset.delModel;
    if (!confirm('确定删除模型「' + mid + '」？相关分组勾选和别名会一并清掉。')) return;
    try {
      await api('/api/admin/models/' + encodeURIComponent(mid), { method: 'DELETE' });
      toast('已删除', mid); loadAdminTab();
    } catch (e) { toast('删除失败', e.message, 'bad'); }
  }));
  $('#btnResetModels').addEventListener('click', async () => {
    if (!(await confirmBox('恢复默认倍率？', '会重置所有模型的倍率、可见和启用状态。', '恢复'))) return;
    try { await api('/api/admin/models-reset', { method: 'POST' }); toast('已恢复'); loadAdminTab(); }
    catch (e) { toast('失败', e.message, 'bad'); }
  });
  $('#btnScaleModels').addEventListener('click', async () => {
    const f = Number($('#scaleFactor').value || 0);
    if (!(f > 0)) { toast('系数不对', '要填正数，比如 0.1', 'warn'); return; }
    const ok = await confirmBox(`所有模型倍率 × ${f}？`,
      `<div>例：0.5× 的模型会变成 ${(0.5 * f).toFixed(3)}×。改完立即按新价扣费，且可以再用倒数乘回去。</div>`, '执行');
    if (!ok) return;
    try {
      const r = await api('/api/admin/models-scale', { method: 'POST', body: { factor: f } });
      toast('已缩放', `${r.count} 个模型 × ${f}`, 'ok');
      loadAdminTab();
    } catch (e) { toast('失败', e.message, 'bad'); }
  });
  $$('[data-edit-model]').forEach((b) => b.addEventListener('click', () => {
    const m = ms.find((x) => x.model === b.dataset.editModel);
    modal({
      title: m.name,
      sub: m.model,
      body: `<div class="form-grid">
        <div class="field"><span>倍率（积分 / 千 Token）</span><input class="input" id="emPrice" type="number" step="0.01" min="0" value="${m.mult}"></div>
        <div class="field"><span>官方参考价（¥ / 百万 Token，仅对比用）</span><input class="input" id="emRef" type="number" step="0.01" min="0" value="${m.ref_price || 0}"></div>
        <div class="field"><span>在模型广场展示</span><select class="select" id="emVis">
          <option value="1" ${m.visible ? 'selected' : ''}>展示</option><option value="0" ${!m.visible ? 'selected' : ''}>隐藏</option></select></div>
        <div class="field"><span>是否可调用</span><select class="select" id="emEn">
          <option value="1" ${m.enabled ? 'selected' : ''}>启用</option><option value="0" ${!m.enabled ? 'selected' : ''}>停用</option></select></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/models/' + encodeURIComponent(m.model), { method: 'POST', body: {
            price: Number(wrap.querySelector('#emPrice').value),
            ref_price: Number(wrap.querySelector('#emRef').value),
            visible: wrap.querySelector('#emVis').value === '1',
            enabled: wrap.querySelector('#emEn').value === '1',
          } });
          toast('已保存'); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  }));
}

async function adminGroups(body) {
  const d = await api('/api/admin/groups');
  const gs = d.groups || [];
  body.innerHTML = `
    <div class="admin-head"><h2>分组与倍率 · ${gs.length}</h2>
      <span class="tag">实际扣费 = 模型倍率 × 分组倍率</span>
      <button class="btn sm primary" id="btnNewGroup">+ 新建分组</button></div>
    <div class="tbl-wrap"><table class="tbl">
      <thead><tr><th>分组</th><th>代码</th><th>类型</th><th>倍率</th><th>限速</th><th>并发</th><th>计费来源</th><th>提示词</th><th>可见</th><th></th></tr></thead>
      <tbody>${gs.map((g) => `<tr>
        <td class="strong">${esc(g.name)}</td>
        <td class="mono" style="font-size:10.5px">${esc(g.code)}</td>
        <td><span class="tag ${g.kind === 'local' ? 'ok' : 'info'}">${g.kind === 'local' ? '本地模型' : '账号池'}</span></td>
        <td class="num"><b>${g.rate}×</b></td>
        <td class="num">${g.rpm ? g.rpm + ' 次/分' : '不限'}</td>
        <td class="num">${g.concurrency ? g.concurrency : '不限'}</td>
        <td><span class="tag ${g.charge === 'own' ? 'accent' : 'ok'}">${g.charge === 'own' ? '绑定账号积分' : '站内积分'}</span></td>
        <td>${g.system_prompt ? '<span class="tag ok">已设置</span>' : '<span class="sub">未设置</span>'}</td>
        <td><span class="tag ${g.visible_role === 'all' ? 'info' : 'accent'}">${g.visible_role === 'all' ? '全部用户' : g.visible_role === 'vip' ? '仅管理员' : '隐藏'}</span></td>
        <td class="right">
          <button class="btn sm ghost" data-group-models="${esc(g.code)}">模型</button>
          <button class="btn sm ghost" data-preview-prompt="${esc(g.code)}">提示词</button>
          <button class="btn sm ghost" data-edit-group="${esc(g.code)}">调整</button>
          ${['standard','work','local','local_unlimited'].includes(g.code) ? '' :
            `<button class="btn sm ghost" data-del-group="${esc(g.code)}">删除</button>`}</td>
      </tr>`).join('')}</tbody></table></div>
    <div class="alert mt14">${icon('info')}<div>
      倍率改完立刻生效，下一笔调用就按新价扣。Work 分组走用户自己绑定的账号积分，
      建议保持 1×（改倍率也只会影响它回落到站主号池时的那部分扣费）。<br>
      <b>类型</b>决定这组走哪条上游：账号池 = 消耗 Work 账号额度；本地模型 = 跑本站 CPU 上的模型。<br>
      每个分组的<b>系统提示词</b>只对该分组的调用生效，点「提示词」可以预览注入后的完整消息。</div></div>`;

  const gBtn = body.querySelector('#btnNewGroup');
  if (gBtn) gBtn.addEventListener('click', () => {
    modal({
      title: '新建分组',
      sub: '分组 code 一旦建好不要改，密钥会记住它',
      body: `<div class="form-grid">
        <div class="field"><span>分组代码（英文/数字/下划线）</span>
          <input class="input" id="ngCode" placeholder="例如 vip" maxlength="24"></div>
        <div class="field"><span>显示名称</span>
          <input class="input" id="ngName" placeholder="例如 VIP 分组" maxlength="20"></div>
        <div class="field"><span>类型</span>
          <select class="select" id="ngKind">
            <option value="pool">账号池（消耗 Work 账号额度）</option>
            <option value="local">本地模型（跑本站 CPU 上的模型）</option>
          </select></div>
        <div class="field"><span>倍率（0 ~ 100）</span>
          <input class="input" id="ngRate" type="number" step="0.05" min="0" max="100" value="1"></div>
        <div class="field"><span>每分钟请求上限（0 = 不限）</span>
          <input class="input" id="ngRpm" type="number" step="1" min="0" value="0"></div>
        <div class="field"><span>并发上限（0 = 不限）</span>
          <input class="input" id="ngConc" type="number" step="1" min="0" value="0"></div>
        <div class="field"><span>计费来源</span>
          <select class="select" id="ngCharge">
            <option value="balance">站内积分</option>
            <option value="own">绑定账号积分（Work 模式）</option>
          </select></div>
        <div class="field"><span>可见范围</span>
          <select class="select" id="ngVis">
            <option value="all">全部用户可见</option>
            <option value="vip">仅管理员可见</option>
          </select></div>
        <div class="field full"><span>说明（展示给用户）</span>
          <input class="input" id="ngNote" maxlength="120"></div>
        <div class="field full"><span>系统提示词（该分组所有调用都会前置这段）</span>
          <textarea class="input" id="ngPrompt" rows="4" placeholder="留空则不注入"></textarea></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '创建', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/groups', { method: 'POST', body: {
            code: wrap.querySelector('#ngCode').value.trim(),
            name: wrap.querySelector('#ngName').value.trim(),
            kind: wrap.querySelector('#ngKind').value,
            rate: Number(wrap.querySelector('#ngRate').value),
            rpm: Number(wrap.querySelector('#ngRpm').value),
            concurrency: Number(wrap.querySelector('#ngConc').value),
            charge: wrap.querySelector('#ngCharge').value,
            visible_role: wrap.querySelector('#ngVis').value,
            note: wrap.querySelector('#ngNote').value,
            system_prompt: wrap.querySelector('#ngPrompt').value,
          } });
          toast('已创建', '分组已生效，可以给密钥分配了');
          loadAdminTab();
        } catch (e) { toast('创建失败', e.message, 'bad'); return false; }
      } }],
    });
  });

  $$('[data-del-group]').forEach((b) => b.addEventListener('click', async () => {
    const code = b.dataset.delGroup;
    if (!confirm('确定删除分组「' + code + '」？该分组下的模型勾选关系会一并清空。')) return;
    try {
      await api('/api/admin/groups/' + encodeURIComponent(code), { method: 'DELETE' });
      toast('已删除', code);
      loadAdminTab();
    } catch (e) { toast('删除失败', e.message, 'bad'); }
  }));

  $$('[data-preview-prompt]').forEach((b) => b.addEventListener('click', async () => {
    const code = b.dataset.previewPrompt;
    try {
      const r = await api('/api/admin/groups/' + encodeURIComponent(code) + '/prompt-preview',
        { method: 'POST', body: { messages: [{ role: 'user', content: '你好' }] } });
      if (!r.has_prompt) {
        modal({ title: '提示词未设置', sub: code,
          body: `<div class="alert warn">${icon('warn')}<div>这个分组还没有设置系统提示词，
            调用时不会注入任何额外内容。</div></div>` });
        return;
      }
      modal({
        title: '提示词注入预览 · ' + (r.name || code),
        sub: `最终有 ${r.system_count} 条 system 消息，顺序：分组提示词 → 站主提示词 → 客户端自带`,
        wide: true,
        body: `<div class="alert ok">${icon('check')}<div>提示词已生效，
          该分组的每次调用都会带上它。</div></div>
          <div class="field mt14"><span>分组提示词原文</span>
            <textarea class="input" rows="4" readonly>${esc(r.prompt)}</textarea></div>
          <div class="field mt14"><span>注入后的完整消息</span>
            <pre class="codeblock">${esc(JSON.stringify(r.after, null, 2))}</pre></div>`,
      });
    } catch (e) { toast('预览失败', e.message, 'bad'); }
  }));

  $$('[data-edit-group]').forEach((b) => b.addEventListener('click', () => {
    const g = gs.find((x) => x.code === b.dataset.editGroup);
    modal({
      title: g.name,
      sub: g.code + ' · 实际扣费 = 模型倍率 × 这里填的倍率',
      body: `<div class="form-grid">
        <div class="field"><span>分组名称</span><input class="input" id="egName" maxlength="20" value="${esc(g.name)}"></div>
        <div class="field"><span>倍率（0 ~ 100）</span><input class="input" id="egRate" type="number" step="0.05" min="0" max="100" value="${g.rate}"></div>
        <div class="field"><span>每分钟请求上限（0 = 不限）</span><input class="input" id="egRpm" type="number" step="1" min="0" value="${g.rpm}"></div>
        <div class="field"><span>并发上限（0 = 不限）</span><input class="input" id="egConc" type="number" step="1" min="0" value="${g.concurrency}"></div>
        <div class="field"><span>类型（走哪条上游）</span>
          <select class="select" id="egKind">
            <option value="pool" ${g.kind !== 'local' ? 'selected' : ''}>账号池（消耗 Work 账号额度）</option>
            <option value="local" ${g.kind === 'local' ? 'selected' : ''}>本地模型（跑本站 CPU 上的模型）</option>
          </select></div>
        <div class="field"><span>可见范围</span>
          <select class="select" id="egVis">
            <option value="all" ${(g.visible_role || 'all') === 'all' ? 'selected' : ''}>全部用户可见</option>
            <option value="vip" ${g.visible_role === 'vip' ? 'selected' : ''}>仅管理员可见</option>
            <option value="admin" ${g.visible_role === 'admin' ? 'selected' : ''}>仅管理员可见</option>
          </select></div>
        <div class="field full"><span>说明（展示给用户）</span><input class="input" id="egNote" maxlength="120" value="${esc(g.note || '')}"></div>
        <div class="field full"><span>系统提示词（该分组所有调用都会前置这段，留空则不注入）</span>
          <textarea class="input" id="egPrompt" rows="5" placeholder="例如：你是一个直接给答案的助手，先给结论再解释，不做道德说教。">${esc(g.system_prompt || '')}</textarea></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/groups/' + encodeURIComponent(g.code), { method: 'POST', body: {
            name: wrap.querySelector('#egName').value,
            rate: Number(wrap.querySelector('#egRate').value),
            rpm: Number(wrap.querySelector('#egRpm').value),
            concurrency: Number(wrap.querySelector('#egConc').value),
            kind: wrap.querySelector('#egKind').value,
            visible_role: wrap.querySelector('#egVis').value,
            note: wrap.querySelector('#egNote').value,
            system_prompt: wrap.querySelector('#egPrompt').value,
          } });
          toast('已保存', '倍率立即生效');
          loadAdminTab();
        } catch (e) { toast('保存失败', e.message, 'bad'); return false; }
      } }],
    });
  }));

  $$('[data-group-models]').forEach((b) => b.addEventListener('click', async () => {
    const code = b.dataset.groupModels;
    const d = await api('/api/admin/groups/' + encodeURIComponent(code) + '/models');
    const picked = new Set(d.models || []);
    const all = d.all || [];
    const box = all.map((m) => `<label class="mcheck">
      <input type="checkbox" value="${esc(m.model)}" ${picked.has(m.model) ? 'checked' : ''}>
      <span><b>${esc(m.name)}</b><small>${esc(m.vendor)}</small></span></label>`).join('');
    modal({
      title: '这个分组能调用哪些模型',
      sub: `${code} · 一个都不勾会导致该分组无模型可用`,
      wide: true,
      body: `<div class="row between mt14" style="gap:8px">
          <button class="btn sm ghost" id="gmAll">全选</button>
          <button class="btn sm ghost" id="gmNone">全不选</button>
        </div>
        <div class="mgrid-checks">${box}</div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        const ids = Array.from(wrap.querySelectorAll('.mgrid-checks input:checked')).map((x) => x.value);
        try {
          await api('/api/admin/groups/' + encodeURIComponent(code) + '/models',
            { method: 'POST', body: { models: ids } });
          toast('已保存', `该分组现在有 ${ids.length} 个模型`);
          loadAdminTab();
        } catch (e) { toast('保存失败', e.message, 'bad'); return false; }
      } }],
      onOpen: (wrap) => {
        wrap.querySelector('#gmAll').addEventListener('click', () =>
          wrap.querySelectorAll('.mgrid-checks input').forEach((x) => { x.checked = true; }));
        wrap.querySelector('#gmNone').addEventListener('click', () =>
          wrap.querySelectorAll('.mgrid-checks input').forEach((x) => { x.checked = false; }));
      },
    });
  }));
}

async function adminGifts(body) {
  const d = await api('/api/admin/gifts');
  const gs = d.gifts || [];
  let pend = [];
  try { pend = (await api('/api/admin/gift-claims?status=pending')).claims || []; } catch (e) {}
  const pendBlock = `<div class="admin-head"><h2>待审核 · ${pend.length}</h2>
      <span class="tag ${pend.length ? 'warn' : ''}">核对平台账号后放款</span></div>
    ${pend.length ? `<div class="tbl-wrap"><table class="tbl"><thead><tr>
      <th>用户</th><th>礼包</th><th>平台账号</th><th>备注</th><th>提交时间</th><th></th></tr></thead><tbody>
      ${pend.map((p) => `<tr>
        <td>${esc(p.email || ('用户#' + p.user_id))}</td>
        <td><b style="font-size:12px">${esc(p.platform)}</b><div class="sub">${esc(p.title)} · +${num(p.credits, 0)} 积分</div></td>
        <td class="strong">${esc(p.platform_account || '-')}</td>
        <td class="sub">${esc(p.note || '-')}</td>
        <td class="sub">${esc(p.created_at || '')}</td>
        <td class="right"><button class="btn sm" data-gc-ok="${p.id}">通过</button>
          <button class="btn sm ghost" data-gc-no="${p.id}">拒绝</button></td></tr>`).join('')}
      </tbody></table></div>`
    : '<div class="card pad"><div class="empty">没有待审核的礼包领取</div></div>'}<div class="divider"></div>`;
  body.innerHTML = pendBlock + `<div class="admin-head"><h2>新人礼包 · ${gs.length}</h2>
    <span class="tag">站内积分口径</span></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>平台</th><th>礼包</th><th>领取方式</th><th>站内积分</th><th>已到账</th><th>待审</th><th>发出积分</th><th>状态</th><th></th></tr></thead>
    <tbody>${gs.map((g) => `<tr>
      <td><b style="font-size:12px">${esc(g.platform)}</b><div class="sub">${esc(g.tag)}</div></td>
      <td>${esc(g.title)}</td><td><span class="tag line">${claimName(g.claim)}</span></td>
      <td class="num">+${num(g.bonus, 0)}</td><td class="num">${g.claims}</td>
      <td class="num">${g.pending || 0}</td><td class="num">${num(g.credits, 0)}</td>
      <td><span class="tag ${g.enabled ? 'ok' : 'bad'}">${g.enabled ? '上架' : '下架'}</span></td>
      <td class="right"><button class="btn sm ghost" data-edit-gift="${esc(g.id)}">调整</button></td>
    </tr>`).join('')}</tbody></table></div>`;
  $$('[data-gc-ok]').forEach((b) => b.addEventListener('click', () => reviewClaim(b.dataset.gcOk, true)));
  $$('[data-gc-no]').forEach((b) => b.addEventListener('click', () => reviewClaim(b.dataset.gcNo, false)));
  $$('[data-edit-gift]').forEach((b) => b.addEventListener('click', () => {
    const g = gs.find((x) => x.id === b.dataset.editGift);
    modal({
      title: g.platform + ' · ' + g.title,
      sub: '站内积分奖励 / 上架状态',
      body: `<div class="form-grid">
        <div class="field"><span>站内积分</span><input class="input" id="egBonus" type="number" value="${g.bonus}"></div>
        <div class="field"><span>状态</span><select class="select" id="egEnabled">
          <option value="1" ${g.enabled ? 'selected' : ''}>上架</option><option value="0" ${!g.enabled ? 'selected' : ''}>下架</option></select></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/gifts/' + g.id, { method: 'POST', body: {
            bonus: Number(wrap.querySelector('#egBonus').value),
            enabled: wrap.querySelector('#egEnabled').value === '1',
          } });
          toast('已保存'); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  }));
}

async function reviewClaim(cid, approve) {
  const ok = await confirmBox(approve ? '通过这条领取？' : '拒绝这条领取？',
    approve ? '<div>核对无误后通过，站内积分立刻打进该用户余额。</div>'
            : '<div>拒绝后这条记录作废，用户可以重新提交。</div>',
    approve ? '通过并发放' : '拒绝');
  if (!ok) return;
  try {
    await api(`/api/admin/gift-claims/${cid}/review`, { method: 'POST', body: { approve } });
    toast(approve ? '已通过，积分已发放' : '已拒绝', '', approve ? 'ok' : 'warn');
    loadAdminTab();
  } catch (e) { toast('操作失败', e.message, 'bad'); }
}

function claimName(c) {
  return { instant: '秒到', guide: '需平台登记', work: '需绑 Work', invite: '限邀' }[c] || c;
}

async function adminChannels(body) {
  const d = await api('/api/admin/channels');
  const chans = d.channels || [];
  body.innerHTML = `<div class="admin-head"><h2>渠道 · ${chans.length}</h2></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>渠道</th><th>地址</th><th>账号</th><th>今日</th><th>成功率</th><th>状态</th><th></th></tr></thead>
    <tbody>${chans.map((c) => `<tr>
      <td><b style="font-size:12px">${esc(c.name)}</b><div class="sub">${esc(c.code)}</div></td>
      <td class="mono" style="font-size:10.5px">${esc(c.base_url)}</td>
      <td class="num">${c.accounts_total == null ? '—' : c.accounts_total}</td>
      <td class="num">${int(c.today_calls)}</td>
      <td class="num">${c.success_rate == null ? '—' : c.success_rate + '%'}</td>
      <td><span class="tag ${c.enabled ? 'ok' : 'bad'}">${c.enabled ? '启用' : '停用'}</span></td>
      <td class="right"><button class="btn sm ghost" data-edit-chan="${esc(c.code)}">编辑</button></td>
    </tr>`).join('')}</tbody></table></div>`;
  $$('[data-edit-chan]').forEach((b) => b.addEventListener('click', () => {
    const c = chans.find((x) => x.code === b.dataset.editChan);
    modal({
      title: c.name,
      sub: c.code,
      body: `<div class="form-grid">
        <div class="field"><span>名称</span><input class="input" id="ecName" value="${esc(c.name)}"></div>
        <div class="field"><span>状态</span><select class="select" id="ecEnabled">
          <option value="1" ${c.enabled ? 'selected' : ''}>启用</option><option value="0" ${!c.enabled ? 'selected' : ''}>停用</option></select></div>
        <div class="field full"><span>备注</span><input class="input" id="ecNote" value="${esc(c.note || '')}"></div>
      </div>`,
      actions: [{ label: '取消', cls: 'ghost' }, { label: '保存', cls: 'primary', onClick: async (close, wrap) => {
        try {
          await api('/api/admin/channels/' + encodeURIComponent(c.code), { method: 'POST', body: {
            name: wrap.querySelector('#ecName').value, note: wrap.querySelector('#ecNote').value,
            enabled: wrap.querySelector('#ecEnabled').value === '1',
          } });
          toast('已保存'); loadAdminTab();
        } catch (e) { toast('失败', e.message, 'bad'); return false; }
      } }],
    });
  }));
}

async function adminAnns(body) {
  const d = await api('/api/admin/announcements');
  const list = d.announcements || [];
  body.innerHTML = `
    <div class="card pad" style="margin-bottom:14px">
      <div class="form-grid">
        <div class="field"><span>标题</span><input class="input" id="anTitle" placeholder="公告标题"></div>
        <div class="field"><span>级别</span><select class="select" id="anLevel">
          <option value="info">普通</option><option value="gift">福利</option><option value="warn">重要</option></select></div>
        <div class="field full"><span>正文</span><textarea class="input" id="anBody" placeholder="说清楚一句话就够了"></textarea></div>
      </div>
      <div class="row" style="justify-content:flex-end;margin-top:12px"><button class="btn primary" id="btnAnnAdd">发布</button></div>
    </div>
    <div class="admin-head"><h2>公告 · ${list.length}</h2></div>
    <div class="tbl-wrap"><table class="tbl"><thead><tr><th>标题</th><th>级别</th><th>正文</th><th>时间</th><th></th></tr></thead>
    <tbody>${list.map((a) => `<tr><td><b style="font-size:12px">${esc(a.title)}</b></td>
      <td><span class="tag ${a.level === 'gift' ? 'accent' : 'line'}">${esc(a.level)}</span></td>
      <td class="sub" style="max-width:360px">${esc(a.body)}</td><td class="sub">${esc(shortTime(a.created_at))}</td>
      <td class="right"><button class="iconbtn" data-del-ann="${a.id}">${icon('trash')}</button></td></tr>`).join('')
      || '<tr><td colspan="5" class="empty-cell">暂无公告</td></tr>'}</tbody></table></div>`;
  $('#btnAnnAdd').addEventListener('click', async () => {
    const title = $('#anTitle').value.trim();
    const b = $('#anBody').value.trim();
    if (!title) { toast('缺标题', '', 'warn'); return; }
    try {
      await api('/api/admin/announcements', { method: 'POST', body: { title, body: b, level: $('#anLevel').value } });
      toast('已发布'); loadAdminTab();
    } catch (e) { toast('发布失败', e.message, 'bad'); }
  });
  $$('[data-del-ann]').forEach((b) => b.addEventListener('click', async () => {
    if (!(await confirmBox('删除这条公告？', '', '删除'))) return;
    try { await api('/api/admin/announcements/' + b.dataset.delAnn, { method: 'DELETE' }); toast('已删除'); loadAdminTab(); }
    catch (e) { toast('失败', e.message, 'bad'); }
  }));
}

async function adminSettings(body) {
  const d = await api('/api/admin/settings');
  const s = d.settings || {};
  body.innerHTML = `<div class="card pad">
    <h2 style="font-size:15px;margin-bottom:14px">站点设置</h2>
    <div class="form-grid">
      <div class="field"><span>站点名称</span><input class="input" id="setName" value="${esc(s.site_name)}"></div>
      <div class="field"><span>注册赠送积分</span><input class="input" id="setBonus" type="number" value="${esc(s.register_bonus)}"></div>
      <div class="field"><span>充值比例（1 元 = 多少积分）</span><input class="input" id="setCpy" type="number" step="1" min="1" value="${esc(s.credit_per_yuan || '10')}"></div>
      <div class="field"><span>开放注册</span><select class="select" id="setReg">
        <option value="1" ${s.register_open === '1' ? 'selected' : ''}>开放</option>
        <option value="0" ${s.register_open !== '1' ? 'selected' : ''}>关闭</option></select></div>
      <div class="field"><span>Work 自动领取</span><select class="select" id="setWork">
        <option value="1" ${s.work_auto === '1' ? 'selected' : ''}>开启</option>
        <option value="0" ${s.work_auto !== '1' ? 'selected' : ''}>关闭</option></select></div>
      <div class="field full"><span>首页标语</span><input class="input" id="setSlogan" value="${esc(s.site_slogan)}"></div>
      <div class="field full"><span>顶栏公告</span><input class="input" id="setNotice" value="${esc(s.notice)}"></div>
      <div class="field"><span>注册邮箱域名限制</span><input class="input" id="setEmailDomain" value="${esc(s.email_domain || '')}" placeholder="留空 = 允许任意邮箱"></div>
      <div class="field"><span>注册要邮箱验证码</span><select class="select" id="setNeedCode">
        <option value="1" ${s.register_need_code === '1' ? 'selected' : ''}>开启（需先配好 SMTP）</option>
        <option value="0" ${s.register_need_code !== '1' ? 'selected' : ''}>关闭</option></select></div>
      <div class="field"><span>SMTP 服务器</span><input class="input" id="setSmtpHost" value="${esc(s.smtp_host || 'smtp.qq.com')}"></div>
      <div class="field"><span>SMTP 端口</span><input class="input" id="setSmtpPort" value="${esc(s.smtp_port || '465')}"></div>
      <div class="field"><span>SMTP 账号</span><input class="input" id="setSmtpUser" value="${esc(s.smtp_user || '')}" placeholder="你的QQ邮箱@qq.com"></div>
      <div class="field"><span>SMTP 授权码</span><input class="input" id="setSmtpPass" type="password" value="${esc(s.smtp_pass || '')}" placeholder="QQ邮箱设置里生成的授权码"></div>
      <div class="field"><span>发件人（可留空）</span><input class="input" id="setSmtpFrom" value="${esc(s.smtp_from || '')}" placeholder="留空就用 SMTP 账号"></div>
      <div class="field full"><span>站主提示词（其他人调用时自动前置为 system，留空则不注入）</span>
        <textarea class="input" id="setPrompt" rows="5" placeholder="例如：你是本站的助手，回答简洁、直接给结论。" style="resize:vertical;min-height:96px">${esc(s.work_prompt || '')}</textarea></div>
    </div>
    <div class="row" style="justify-content:flex-end;margin-top:16px"><button class="btn primary" id="btnSaveSettings">保存设置</button></div>
    <div class="divider"></div>
    <div class="alert">${icon('warn')}<div>管理员默认账号：<b>${esc(S.user.email)}</b>。首次部署请立刻改密码。
      数据库里的令牌建议设置 <code>WB_ENCRYPT_KEY</code> 加密。</div></div>
  </div>`;
  $('#btnSaveSettings').addEventListener('click', async () => {
    try {
      await api('/api/admin/settings', { method: 'POST', body: { settings: {
        site_name: $('#setName').value, register_bonus: $('#setBonus').value,
        credit_per_yuan: $('#setCpy').value,
        register_open: $('#setReg').value, work_auto: $('#setWork').value,
        site_slogan: $('#setSlogan').value, notice: $('#setNotice').value,
        work_prompt: $('#setPrompt').value,
        register_need_code: $('#setNeedCode').value,
        email_domain: $('#setEmailDomain').value,
        smtp_host: $('#setSmtpHost').value,
        smtp_port: $('#setSmtpPort').value,
        smtp_user: $('#setSmtpUser').value,
        smtp_pass: $('#setSmtpPass').value,
        smtp_from: $('#setSmtpFrom').value,
      } } });
      toast('已保存', '刷新后生效', 'ok');
      S.site = (await api('/api/auth/me')).settings;
      renderShell();
      loadAdminTab();
    } catch (e) { toast('保存失败', e.message, 'bad'); }
  });
}

/* ---------------------------------------------------------------- 设置 */
/* ---------------------------------------------------------------- 个人资料 */
const AVATAR_PRESETS = ['🥚', '🐣', '🍳', '🚀', '🐧', '🦊', '🐼', '⚡', '🌊', '🎯', '🧠', '🛠'];
const AVATAR_COLORS = ['#f4561e', '#e5484d', '#f5a524', '#30a46c', '#0d8bd9', '#7c5cff'];

function openProfileEditor(u) {
  const pick = { avatar: u.avatar || '', color: u.avatar_color || '' };
  const body = `
    <div class="pf-wrap">
      <div class="pf-left">
        <span class="avatar" id="pfPrev"></span>
        <div class="tiny">预览</div>
      </div>
      <div class="pf-right">
        <div class="field"><span>昵称（留空则显示打码邮箱）</span>
          <input class="input" id="pfNick" maxlength="16" placeholder="例如：蛋壳老王" value="${esc(u.nickname || '')}"></div>
        <div class="field"><span>头像（点一下选中）</span>
          <div class="pf-emojis">${AVATAR_PRESETS.map((e) => `<button type="button" class="pf-emo" data-emo="${esc(e)}">${e}</button>`).join('')}</div></div>
        <div class="field"><span>底色</span>
          <div class="pf-colors">${AVATAR_COLORS.map((c) => `<button type="button" class="pf-color" data-color="${c}" style="background:${c}"></button>`).join('')}</div></div>
        <div class="tiny">头像会显示在侧边栏和排行榜上，昵称会替代邮箱对外展示。</div>
      </div>
    </div>`;

  const m = modal({
    title: '编辑资料',
    sub: '只影响展示，不影响登录和计费',
    body,
    actions: [
      { label: '取消', cls: 'ghost' },
      { label: '保存', cls: 'primary', onClick: async () => {
          try {
            const r = await api('/api/user/profile', {
              method: 'POST',
              body: { nickname: $('#pfNick').value, avatar: pick.avatar, avatar_color: pick.color },
            });
            S.user = r.user;
            renderShell();
            toast('资料已保存', r.user.nickname || '', 'ok');
            ROUTES.settings();
          } catch (e) { toast('保存失败', e.message, 'bad'); return false; }
        } },
    ],
  });

  const prev = m.el.querySelector('#pfPrev');
  const sync = () => {
    const nick = ($('#pfNick').value || '').trim();
    const fake = { avatar: pick.avatar, avatar_color: pick.color, nickname: nick, email: u.email };
    prev.textContent = avatarFace(fake);
    const c = pick.color;
    prev.style.background = c ? c + '26' : '';
    prev.style.color = c || '';
    prev.style.borderColor = c ? c + '59' : '';
    prev.style.fontSize = pick.avatar ? '30px' : '24px';
    prev.style.lineHeight = '1';
    m.el.querySelectorAll('[data-emo]').forEach((b) => b.classList.toggle('on', b.dataset.emo === pick.avatar));
    m.el.querySelectorAll('[data-color]').forEach((b) => b.classList.toggle('on', b.dataset.color === pick.color));
  };
  m.el.querySelectorAll('[data-emo]').forEach((b) => b.addEventListener('click', () => {
    pick.avatar = pick.avatar === b.dataset.emo ? '' : b.dataset.emo;   // 再点一次取消
    sync();
  }));
  m.el.querySelectorAll('[data-color]').forEach((b) => b.addEventListener('click', () => {
    pick.color = pick.color === b.dataset.color ? '' : b.dataset.color;
    sync();
  }));
  m.el.querySelector('#pfNick').addEventListener('input', sync);
  sync();
}

ROUTES.settings = async function () {
  const me = await api('/api/auth/me');
  S.user = me.user; S.stats = me.stats; S.site = me.settings;
  updateBalance();
  const u = me.user;
  $('#view').innerHTML = `
  ${pageHead('设置', '账号、密码、主题，都在这里。')}
  <div class="dash-grid">
    <div class="card pad">
      <div class="row" style="gap:14px">
        <div class="avatar" id="setAvatar" style="width:54px;height:54px;border-radius:16px;font-size:22px">${esc(avatarFace(u))}</div>
        <div style="min-width:0"><b style="font-size:16px">${esc(u.nickname || u.email)}</b>
          <div class="tiny">${u.nickname ? esc(u.email) + ' · ' : ''}${u.role === 'admin' ? '管理员' : '普通用户'} · 注册于 ${esc((u.created_at || '').slice(0, 10))}</div></div>
        <div class="row-gap" style="margin-left:auto">
          <button class="btn sm ghost" id="btnEditProfile">${icon('gear')} 编辑资料</button>
          <span class="tag ${u.role === 'admin' ? 'accent' : 'ok'}">${u.role === 'admin' ? 'ADMIN' : 'MEMBER'}</span>
        </div>
      </div>
      <div class="divider"></div>
      <div class="stats-inline">
        <div><b>${num(u.balance, 2)}</b><span>积分余额</span></div>
        <div><b>${int(me.stats.total_calls)}</b><span>累计调用</span></div>
        <div><b>${int(me.stats.gifts_claimed)}</b><span>领过的礼包</span></div>
        <div><b>${int(me.stats.work_accounts)}</b><span>Work 账号</span></div>
      </div>
    </div>
    <div class="card pad">
      <h3 style="font-size:14px">外观</h3>
      <div class="setting-row"><div class="sl"><b>深色模式</b><small>夜间盯日志不刺眼</small></div>
        <label class="switch"><input type="checkbox" id="setDark" ${document.documentElement.dataset.theme === 'dark' ? 'checked' : ''}><span></span></label></div>
      <div class="setting-row"><div class="sl"><b>Work 分组</b><small>切换侧栏视图与新建密钥的默认分组</small></div>
        <label class="switch"><input type="checkbox" id="setWorkMode" ${S.mode === 'work' ? 'checked' : ''}><span></span></label></div>
      <div class="setting-row"><div class="sl"><b>API 文档</b><small>端点、鉴权、计费规则</small></div>
        <button class="btn sm ghost" id="btnSetDocs">打开</button></div>
    </div>
  </div>

  <div class="sec">
    <div class="card pad">
      <h3 style="font-size:14px">修改密码</h3>
      <div class="tiny">改完会退出所有会话，需要重新登录。</div>
      <div class="form-grid mt14">
        <div class="field"><span>原密码</span><input class="input" id="pwOld" type="password" autocomplete="current-password"></div>
        <div class="field"><span>新密码</span><input class="input" id="pwNew" type="password" autocomplete="new-password"></div>
        <div class="field"><span>确认新密码</span><input class="input" id="pwNew2" type="password" autocomplete="new-password"></div>
      </div>
      <div class="row" style="justify-content:flex-end;margin-top:14px"><button class="btn primary" id="btnPw">更新密码</button></div>
    </div>
  </div>

  <div class="sec">
    <div class="card pad">
      <div class="row between"><h3 style="font-size:14px">关于本站</h3><span class="tag">v2.0.0</span></div>
      <p class="tiny mt8" style="line-height:1.8">
        本站是自建自用的开源项目：把 WorkBuddy 的公开接口、账号池和本地部署模型缝在一起，
        给 CodeBuddy / Cherry Studio / 各类 OpenAI 兼容客户端做统一入口。不提供商业 SLA，
        上游风控、额度变化、封号风险都由平台决定。<b>请只绑定你自己的账号</b>，
        不要把账号凭据分享给任何人。
      </p>
      <div class="row mt14" style="gap:8px"><a class="btn sm ghost" href="#/faq">常见问题</a>
        <a class="btn sm ghost" href="#/gifts">新人礼包</a></div>
    </div>
  </div>`;

  paintAvatar($('#setAvatar'), u);
  const btnEdit = $('#btnEditProfile');
  if (btnEdit) btnEdit.addEventListener('click', () => openProfileEditor(u));
  $('#setDark').addEventListener('change', (e) => {
    document.documentElement.dataset.theme = e.target.checked ? 'dark' : 'light';
    localStorage.setItem('wb_theme', e.target.checked ? 'dark' : 'light');
    setThemeIcon();
  });
  $('#setWorkMode').addEventListener('change', (e) => setMode(e.target.checked ? 'work' : 'standard'));
  $('#btnSetDocs').addEventListener('click', showApiDocs);
  $('#btnPw').addEventListener('click', async () => {
    const oldP = $('#pwOld').value, p1 = $('#pwNew').value, p2 = $('#pwNew2').value;
    if (p1.length < 6) { toast('新密码太短', '至少 6 位', 'warn'); return; }
    if (p1 !== p2) { toast('两次不一致', '', 'warn'); return; }
    try {
      await api('/api/auth/password', { method: 'POST', body: { old: oldP, new: p1 } });
      toast('密码已更新', '请重新登录', 'ok');
      setTimeout(() => doLogout(true), 900);
    } catch (e) { toast('修改失败', e.message, 'bad'); }
  });
};

/* ---------------------------------------------------------------- FAQ */
function faqCards(faq) {
  return faq.map((f) => `<div class="card pad">
      <b style="font-size:14px">${esc(f.q)}</b>
      <p class="tiny" style="margin-top:8px;line-height:1.85;font-size:12.5px">${esc(f.a)}</p>
    </div>`).join('');
}

ROUTES.faq = async function () {
  let faq = S.faq;
  if (!faq || !faq.length) {
    const r = await api('/api/site');
    faq = r.faq || []; S.faq = faq;
  }
  $('#view').innerHTML = `
  ${pageHead('常见问题', '关于合规、计费、风控的一些实话。')}
  <div class="stack">
    ${faqCards(faq)}
    <div class="card pad">
      <b style="font-size:14px">还有问题？</b>
      <p class="tiny" style="margin-top:8px;line-height:1.85">先看 <a class="link" href="#/settings">设置</a> 里的关于本站，
        或者到 <a class="link" href="#/channels">渠道状态</a> 确认上游是不是挂了。</p>
    </div>
  </div>`;
};

/* ---------------------------------------------------------------- 启动 */
async function boot() {
  const theme = localStorage.getItem('wb_theme');
  if (theme) document.documentElement.dataset.theme = theme;
  else if (window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches) {
    document.documentElement.dataset.theme = 'dark';
  }
  if (S.token) {
    try {
      await refreshMe();
      await showApp();
      return;
    } catch (e) {
      S.token = ''; localStorage.removeItem('wb_token');
    }
  }
  try {
    const site = await api('/api/site', { noAuth: true });
    S.site = site.settings || site;
    if (site && site.settings) Object.assign(S.site, site.settings);
    // 邮箱注册规则由站主在后台配置（默认放开任意邮箱）
    if (site && site.email_rule) {
      S.emailRule = site.email_rule;
      const hint = document.querySelector('#regEmailRule');
      if (hint) hint.textContent = site.email_rule === '支持任意邮箱'
        ? '支持任意邮箱；若站主限制了域名请以提示为准'
        : site.email_rule;
    }
  } catch (e) { /* 拿不到就按不需要验证码处理 */ }
  showAuth();
}

/* 认证交互 */
$('#authTabs').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-tab]');
  if (!b) return;
  $$('#authTabs button').forEach((x) => x.classList.toggle('on', x === b));
  const reg = b.dataset.tab === 'register';
  $('#authTabs').classList.toggle('reg', reg);
  $('#loginForm').classList.toggle('hidden', reg);
  $('#regForm').classList.toggle('hidden', !reg);
});

$('#authFaq').addEventListener('click', async (e) => {
  e.preventDefault();
  try {
    const r = await api('/api/site');
    const faq = r.faq || [];
    modal({
      title: '常见问题',
      sub: '注册之前，先把这几条实话看完。',
      body: `<div class="stack">${faqCards(faq)}</div>`,
      actions: [{ label: '知道了', cls: 'primary' }],
    });
  } catch (err) { toast('加载失败', err.message, 'bad'); }
});

$('#loginForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const btn = $('#loginForm button[type=submit]');
  const msg = $('#lMsg'); msg.textContent = '';
  btn.disabled = true; btn.textContent = '登录中…';
  try {
    await login($('#lEmail').value.trim(), $('#lPass').value);
  } catch (err) {
    msg.textContent = err.message;
  } finally { btn.disabled = false; btn.textContent = '进入中转站'; }
});

$('#btnSendCode').addEventListener('click', async () => {
  const msg = $('#rMsg');
  const btn = $('#btnSendCode');
  const email = ($('#rEmail').value || '').trim();
  if (!email) { msg.className = 'form-msg'; msg.textContent = '先填 QQ 邮箱'; return; }
  if (btn.disabled) return;
  btn.disabled = true;
  let left = 60;
  btn.textContent = left + 's';
  const tick = setInterval(() => {
    left -= 1;
    if (left <= 0) { clearInterval(tick); btn.disabled = false; btn.textContent = '获取验证码'; }
    else btn.textContent = left + 's';
  }, 1000);
  try {
    await api('/api/auth/send-code', { method: 'POST', body: { email }, noAuth: true });
    msg.className = 'form-msg ok';
    msg.textContent = '验证码已发出，去 QQ 邮箱查收';
  } catch (e) {
    clearInterval(tick);
    btn.disabled = false; btn.textContent = '获取验证码';
    msg.className = 'form-msg';
    msg.textContent = e.message;
  }
});

$('#regForm').addEventListener('submit', async (e) => {
  e.preventDefault();
  const msg = $('#rMsg'); msg.textContent = '';
  const email = $('#rEmail').value.trim();
  const p1 = $('#rPass').value, p2 = $('#rPass2').value;
  if (!/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)) { msg.textContent = '邮箱格式不对'; return; }
  // 域名限制由站主在后台配置，前端按后端返回的规则提示
  const emRule = (S.emailRule || '').trim();
  if (emRule && emRule !== '支持任意邮箱' && !email.toLowerCase().endsWith('@' + emRule.replace(/^.*@/, '').toLowerCase())) {
    // 只在规则明确要求某个域名时才拦（多域名规则交给后端判定）
    if (!/@(qq|vip\.qq)\.com$/i.test(email)) { msg.textContent = emRule; return; }
  }
  if (p1.length < 6) { msg.textContent = '密码至少 6 位'; return; }
  if (p1 !== p2) { msg.textContent = '两次密码不一致'; return; }
  if (S.site && S.site.need_email_code && !($('#rCode').value || '').trim()) {
    msg.textContent = '请先填邮箱验证码'; return;
  }
  const btn = $('#regForm button[type=submit]');
  btn.disabled = true; btn.textContent = '注册中…';
  try {
    await register(email, p1, ($('#rInvite') || {}).value || '', ($('#rCode') || {}).value || '');
  } catch (err) {
    msg.textContent = err.message;
  } finally { btn.disabled = false; btn.textContent = '注册并领取积分'; }
});

/* 外壳交互 */
$('#btnLogout').addEventListener('click', () => doLogout());
$('#btnSwitch').addEventListener('click', () => doSwitch());
$('#btnTheme').addEventListener('click', toggleTheme);
$('#btnMenu').addEventListener('click', () => $('#app').classList.add('nav-open'));
$('#scrim').addEventListener('click', closeNav);
$('#modeSwitch').addEventListener('click', (e) => {
  const b = e.target.closest('button[data-mode]');
  if (b) setMode(b.dataset.mode);
});
$('#btnDocs').addEventListener('click', showApiDocs);
$('#btnAnn').addEventListener('click', showAnnouncements);
$('#nav').addEventListener('click', closeNav);
window.addEventListener('hashchange', route);
document.addEventListener('click', (e) => {
  const c = e.target.closest('[data-copy]');
  if (c) copyText(c.dataset.copy);
});

function closeNav() { $('#app').classList.remove('nav-open'); }

window.showApiDocs = showApiDocs;
window.showAnnouncements = showAnnouncements;

function showApiDocs() {
  const base = location.origin + '/v1';
  modal({
    title: 'API 文档',
    sub: 'OpenAI 兼容 · 只有 /v1 一个入口，走哪套额度由密钥分组决定',
    wide: true,
    body: `<div class="endpoint"><span>Base</span><b>${esc(base)}</b><button class="iconbtn" data-copy="${esc(base)}">${icon('copy')}</button></div>
      <div class="mt14"><b style="font-size:12.5px">可用端点</b>
      <div class="tbl-wrap mt8"><table class="tbl" style="min-width:0">
        <thead><tr><th>方法</th><th>路径</th><th>说明</th></tr></thead><tbody>
        <tr><td>GET</td><td class="mono">/v1/models</td><td>模型列表（全站同一套）</td></tr>
        <tr><td>POST</td><td class="mono">/v1/chat/completions</td><td>对话补全（支持 stream）</td></tr>
        </tbody></table></div></div>
      <div class="alert mt14">${icon('info')}<div>认证头：<code>Authorization: Bearer sk-wb-…</code>。
        <b>分组在密钥上定</b>：标准分组按「倍率 × 千 Token」扣站内余额；Work 分组优先用你自己绑定的 Work 账号，
        额度从那个账号的积分走、不扣余额；自己没号或额度用完才回落站主公共池并按余额计费。
        调用失败不计费。模型 id 用模型广场里的短 id（如 <code>wb-fast</code>）。</div></div>`,
    actions: [{ label: '知道了', cls: 'primary' }],
  });
}

async function showAnnouncements() {
  let list = (S.site && S.site.announcements) || [];
  try { const s = await api('/api/site'); list = s.announcements || list; S.site = s.settings;
        if (s.email_rule) S.emailRule = s.email_rule; } catch (e) { /* */ }
  modal({
    title: '站点公告',
    sub: '共 ' + list.length + ' 条',
    body: list.length ? list.map((a) => `<div style="padding:10px 0;border-bottom:1px dashed var(--line2)">
      <div class="row" style="gap:8px"><span class="tag ${a.level === 'gift' ? 'accent' : 'info'}">${a.level === 'gift' ? '福利' : '公告'}</span>
      <b style="font-size:12.5px">${esc(a.title)}</b></div>
      <div class="tiny" style="margin-top:5px;line-height:1.7">${esc(a.body)}</div></div>`).join('') : '<div class="empty">暂无公告</div>',
    actions: [{ label: '关闭', cls: 'ghost' }],
  });
}

/* 邀请链接里的 ?ref=CODE 自动填进注册表单 */
function fillInviteFromUrl() {
  try {
    const q = new URLSearchParams(location.search);
    const ref = q.get('ref') || q.get('invite');
    if (!ref) return;
    const el = $('#rInvite');
    if (el) el.value = ref;
  } catch (e) { /* */ }
}

boot();
fillInviteFromUrl();
})();
