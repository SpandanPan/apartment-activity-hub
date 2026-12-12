/* Apartment Activity Hub – demo web app for parents and coaches.
   Plain JS, no build step. Talks to the FastAPI backend on the same origin. */

const API = '/api/v1';
const app = document.getElementById('app');
const S = { token: localStorage.getItem('aah_token'), me: null, mode: null, cache: {}, loginRole: null, chat: { parent: [], coach: [] } };

// ------------------------------------------------------------------ helpers
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const inr = (v) => '₹' + Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 });
const fmtDate = (d) => d ? new Date(d + (d.length === 10 ? 'T00:00:00' : '')).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '';
const fmtDay = (d) => new Date(d + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
const iso = (d) => d.toISOString().slice(0, 10);
const addDays = (n) => { const d = new Date(); d.setDate(d.getDate() + n); return d; };
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const initials = (n) => (n || '?').split(' ').map((x) => x[0]).slice(0, 2).join('').toUpperCase();
const first = (n) => (n || '').split(' ')[0];
const hhmm = (t) => (t ? t.slice(0, 5) : '');
const ampm = (t) => { if (!t) return ''; let [h, m] = t.split(':').map(Number); const s = h >= 12 ? 'pm' : 'am'; h = h % 12 || 12; return m ? `${h}:${String(m).padStart(2, '0')} ${s}` : `${h} ${s}`; };
const days = (list) => (list || []).map((i) => DAYS[i]).join(', ');
const CAT = { sports: 'sports', arts: 'arts', music: 'music', mind: 'mind' };
const actAvatar = (name, cat) => `<span class="act ${CAT[cat] || (/(dance|art|paint|draw)/i.test(name) ? 'arts' : /(music|piano|guitar|sing)/i.test(name) ? 'music' : /(chess|abacus|math|code)/i.test(name) ? 'mind' : 'sports')}">${esc((name || '?')[0])}</span>`;
const CITY_ORDER = ['Bengaluru', 'Pune', 'Hyderabad'];
const cityRank = (c) => { const i = CITY_ORDER.indexOf(c); return i < 0 ? 99 : i; };
const citiesOf = (comms) => [...new Set(comms.map((c) => c.city).filter(Boolean))].sort((a, b) => cityRank(a) - cityRank(b) || a.localeCompare(b));
const cityToggle = (cities, cur, attr = 'data-city') => `<div class="toggle" role="group" aria-label="City">${cities.map((c) => `<button type="button" ${attr}="${esc(c)}" class="${c === cur ? 'on' : ''}" aria-pressed="${c === cur}">${esc(c)}</button>`).join('')}</div>`;
const digits = (p) => String(p || '').replace(/\D/g, '');
const waNum = (p) => { const d = digits(p); return d.length === 10 ? '91' + d : d; };
const contact = (phone, name = '', text = '') => phone ? `<span class="contact">
  <a class="cbtn" href="tel:${esc(digits(phone))}" aria-label="Call ${esc(name)}">${icon('phone', 16)}<span>Call</span></a>
  <a class="cbtn wa" href="https://wa.me/${waNum(phone)}${text ? '?text=' + encodeURIComponent(text) : ''}" target="_blank" rel="noopener" aria-label="WhatsApp ${esc(name)}">${icon('wa', 16)}<span>WhatsApp</span></a></span>` : '';
const contactIcons = (phone, name = '', text = '') => phone ? `<span class="contact">
  <a class="cbtn round" href="tel:${esc(digits(phone))}" aria-label="Call ${esc(name)}" title="Call">${icon('phone', 16)}</a>
  <a class="cbtn round wa" href="https://wa.me/${waNum(phone)}${text ? '?text=' + encodeURIComponent(text) : ''}" target="_blank" rel="noopener" aria-label="WhatsApp ${esc(name)}" title="WhatsApp">${icon('wa', 16)}</a></span>` : '';
const stars = (r, n) => r ? `<span class="stars" aria-label="Rated ${r} out of 5 from ${n} parents">${'★'.repeat(Math.round(r))}<span class="dim">${'★'.repeat(5 - Math.round(r))}</span> <b>${r}</b> <span class="muted">(${n})</span></span>` : '<span class="xs muted">No ratings yet</span>';
const X_ICON = '<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" aria-hidden="true"><path d="M6 6l12 12M18 6 6 18"/></svg>';

const ICON = {
  home: '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/>',
  card: '<rect x="2" y="6" width="20" height="13" rx="2"/><path d="M2 10h20M6 15h4"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  check: '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
  up: '<path d="M12 16V4"/><path d="m6 10 6-6 6 6"/><path d="M4 20h16"/>',
  send: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
  out: '<path d="M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4"/><path d="M10 17l5-5-5-5M15 12H3"/>',
  chev: '<path d="m9 6 6 6-6 6"/>',
  down: '<path d="m6 9 6 6 6-6"/>',
  back: '<path d="m15 18-6-6 6-6"/>',
  plus: '<path d="M12 5v14M5 12h14"/>',
  pin: '<path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21Z"/><circle cx="12" cy="9.5" r="2.5"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/>',
  mega: '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1Z"/><path d="M15 9a4 4 0 0 1 0 6"/>',
  family: '<circle cx="8" cy="7" r="3"/><circle cx="17" cy="9" r="2.5"/><path d="M2.5 20a5.5 5.5 0 0 1 11 0M13.5 20a4 4 0 0 1 8 0"/>',
  whistle: '<circle cx="9" cy="14" r="6"/><path d="M13 10 21 5v5l-6 2"/><path d="M9 14h.01"/>',
  grid: '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  phone: '<path d="M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a2 2 0 0 1-2 2A16 16 0 0 1 3 6a2 2 0 0 1 2-2"/>',
  wa: '<path d="M3.5 20.5 5 16a8.5 8.5 0 1 1 3.2 3.1Z"/><path d="M9 9.5c.3 2 2.5 4.2 4.5 4.5l1-1.3 1.8.8c-.3 1.2-1.2 1.8-2.3 1.7C10.8 15 8.9 13 8.6 10.8c-.1-1.1.5-2 1.7-2.3l.8 1.8Z"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  cal: '<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M3 10h18M8 3v4M16 3v4"/>',
  chart: '<path d="M4 20V10M10 20V4M16 20v-7M22 20H2"/>',
  star: '<path d="m12 3 2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1-4.4-4.3 6.1-.9Z"/>',
  shield: '<path d="M12 3 4 6v6c0 4.5 3.4 8.3 8 9 4.6-.7 8-4.5 8-9V6Z"/><path d="m9 12 2 2 4-4"/>',
  book: '<path d="M4 5a2 2 0 0 1 2-2h13v16H6a2 2 0 0 0-2 2Z"/><path d="M4 19V5"/>',
};
const icon = (name, size = 22, color = 'currentColor') =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;

function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove('show'), 3600);
}

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (S.token) headers.Authorization = 'Bearer ' + S.token;
  if (opts.json !== undefined) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(opts.json); }
  const res = await fetch(API + path, { method: opts.method || (opts.body ? 'POST' : 'GET'), headers, body: opts.body });
  if (res.status === 401 && S.me) { logout(); throw new Error('Please sign in again'); }
  if (opts.raw) return res;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    const err = new Error(Array.isArray(d) ? d.map((x) => `${x.loc ? x.loc.slice(-1)[0] + ': ' : ''}${x.msg}`).join('; ') : d || res.statusText);
    err.status = res.status;
    throw err;
  }
  return data;
}

function sheet(html, onMount) {
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="sheet" role="dialog" aria-modal="true">${html}</div>`;
  document.body.appendChild(bg);
  const close = () => bg.remove();
  bg.onclick = (e) => { if (e.target === bg) close(); };
  bg.querySelectorAll('[data-close]').forEach((b) => b.onclick = close);
  const f = bg.querySelector('input:not([type=checkbox]),select'); if (f) setTimeout(() => f.focus(), 50);
  if (onMount) onMount(bg.querySelector('.sheet'), close);
  return close;
}
const sheetHead = (title, sub = '') => `<div class="row" style="align-items:flex-start"><div><h2 style="font-size:20px">${title}</h2>${sub ? `<div class="small muted" style="margin-top:4px;line-height:1.45">${sub}</div>` : ''}</div>
  <button class="iconbtn" data-close aria-label="Close" style="width:38px;height:38px">${X_ICON}</button></div>`;

const loading = () => { app.innerHTML = '<div class="loading"><div class="spinner" aria-label="Loading"></div></div>'; };
const fail = (e) => { app.innerHTML = `<div class="screen"><div class="empty">Something went wrong: ${esc(e.message)}</div></div>` + tabs(); };

// ------------------------------------------------------------------ routing
const PARENT_TABS = [['home', 'Home', 'home'], ['classes', 'Classes', 'search'], ['payments', 'Payments', 'card'], ['ask', 'Ask', 'chat'], ['updates', 'Updates', 'bell']];
const COACH_TABS = [['home', 'Home', 'home'], ['batches', 'Batches', 'grid'], ['attendance', 'Attendance', 'check'], ['payments', 'Payments', 'card'], ['ask', 'Ask', 'chat']];
const ADMIN_TABS = [['home', 'Society', 'home'], ['coaches', 'Coaches', 'whistle'], ['members', 'Residents', 'family'], ['activities', 'Activities', 'grid']];
const page = () => (location.hash.slice(2) || 'home').split('/');

function tabs() {
  const list = S.mode === 'coach' ? COACH_TABS : S.mode === 'admin' ? ADMIN_TABS : PARENT_TABS;
  const cur = page()[0];
  return `<nav class="tabs" aria-label="Main" style="grid-template-columns:repeat(${list.length},minmax(0,1fr))">${list.map(([id, label, ic]) => {
    const n = id === 'updates' ? S.cache.unread : id === 'payments' && S.mode === 'coach' ? S.cache.toVerify : id === 'batches' ? S.cache.trials : id === 'coaches' ? S.cache.pendingCoaches : 0;
    return `<a href="#/${id}" class="${cur === id ? 'on' : ''}" ${cur === id ? 'aria-current="page"' : ''}>${icon(ic)}${label}${n ? `<span class="dot">${n}</span>` : ''}</a>`;
  }).join('')}</nav>`;
}

async function route() {
  document.querySelectorAll('.modal-bg').forEach((m) => m.remove());
  const [p0, a0] = page();
  if (p0 === 'join' && a0) return joinPage(a0);
  if (p0 === 'settings' && S.token) { if (!S.me) { try { S.me = await api('/auth/me'); const pref = localStorage.getItem('aah_role'); S.mode = pref && hasRole(S.me, pref) ? pref : S.me.roles.includes('coach') ? 'coach' : 'parent'; } catch (e) { S.token = null; return renderLogin(); } } app.dataset.mode = S.mode; document.body.dataset.mode = S.mode; return settingsPage(); }
  if (p0 === 'help') { if (S.token && !S.me) { try { S.me = await api('/auth/me'); } catch (e) { /* signed out */ } } if (S.mode) { app.dataset.mode = S.mode; document.body.dataset.mode = S.mode; } return helpPage(); }
  if (!S.token) return renderLogin();
  if (!S.me) {
    try {
      S.me = await api('/auth/me');
      const pref = localStorage.getItem('aah_role');
      S.mode = pref && hasRole(S.me, pref) ? pref : S.me.roles.includes('coach') ? 'coach' : 'parent';
    } catch (e) { S.token = null; return renderLogin(); }
  }
  app.dataset.mode = S.mode; document.body.dataset.mode = S.mode;
  const [p, arg] = page();
  loading();
  try {
    if (S.mode === 'coach') {
      const pages = { home: coachHome, batches: () => (arg ? coachBatch(arg) : coachBatches()), attendance: coachAttendance, payments: coachPayments,
        ask: () => renderChat('coach'), reports: coachReports, profile: coachProfile };
      await (pages[p] || coachHome)();
    } else if (S.mode === 'admin') {
      const pages = { home: adminHome, coaches: adminCoaches, members: adminMembers, activities: adminActivities };
      await (pages[p] || adminHome)();
    } else {
      const pages = { home: parentHome, classes: parentClasses, payments: parentPayments, ask: () => renderChat('parent'), updates: parentUpdates,
        schedule: parentSchedule, child: () => childPage(arg), profile: parentProfile };
      await (pages[p] || parentHome)();
    }
  } catch (e) {
    if (S.mode === 'coach' && e.status === 403) return coachPending(e.message);
    fail(e);
  }
  window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);
// Tapping the tab or link for the screen you're already on refreshes it, so new data shows.
document.addEventListener('click', (e) => {
  const a = e.target.closest && e.target.closest('a[href^="#/"]');
  if (a && a.getAttribute('href') === location.hash) { e.preventDefault(); S.cache.fresh = true; route(); }
});

const hasRole = (me, role) => role === 'admin' ? me.roles.some((r) => r === 'community_admin' || r === 'platform_admin') : me.roles.includes(role);

function logout() {
  S.token = null; S.me = null; S.cache = {}; S.loginRole = null; S.chat = { parent: [], coach: [] };
  localStorage.removeItem('aah_token'); localStorage.removeItem('aah_role');
  location.hash = '';
  delete app.dataset.mode; delete document.body.dataset.mode;
  renderLogin();
}

// ------------------------------------------------------------------ login & sign-up
const PERSONAS = {
  parent: [
    ['puneet@demo.in', 'Puneet Sharma', 'Aarav and Diya', '9800000010'],
    ['vikram@demo.in', 'Vikram Iyer', 'Kabir', '9800000011'],
  ],
  coach: [
    ['rahul@demo.in', 'Rahul Menon', 'Football', '9800000001'],
    ['meera@demo.in', 'Meera Rao', 'Swimming', '9800000003'],
    ['sneha@demo.in', 'Sneha Kapoor', 'Art and chess', '9800000004'],
  ],
};
PERSONAS.admin = [
  ['society@demo.in', 'Society Office', 'Prestige Lakeside', '9800000020'],
  ['admin@demo.in', 'Platform Admin', 'All societies', '9800000021'],
];
const ROLE_INFO = {
  admin: { title: 'Society admin', blurb: 'Approve coaches, manage residents and activities in your society.', icon: 'shield', tint: 'var(--violet-bg)', ink: '#5B3FA8' },
  parent: { title: 'Parent', blurb: 'Track classes, attendance, progress and fees for your children.', icon: 'family', tint: 'var(--mint-bg)', ink: '#1D6B47' },
  coach: { title: 'Coach / Trainer', blurb: 'Run batches, one-tap attendance, payments and parent updates.', icon: 'whistle', tint: 'var(--blue-bg)', ink: '#1E3A8A' },
};

const loginHero = (title, sub) => `<div class="login-hero">
  <div class="row"><div class="brand"><span class="logo">A</span>Activity Hub</div><div style="display:flex;gap:6px;align-items:center">${langPicker()}<button type="button" class="hbtn" aria-label="Switch light or dark" title="Light / dark" onclick="setTheme(THEME === 'dark' ? 'light' : 'dark')"><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M21 12.8A9 9 0 1 1 11.2 3a7 7 0 0 0 9.8 9.8z"/></svg></button><a class="hbtn" href="#/help" aria-label="Help" title="Help &amp; FAQ" style="font:700 18px var(--head);text-decoration:none">?</a></div></div>
  <div><h1>${title}</h1></div><p>${sub}</p></div>`;

function renderLogin(role = S.loginRole) {
  S.loginRole = role;
  if (!role) {
    app.innerHTML = `<div class="login">
      ${loginHero('Every class, payment and milestone in your society', 'For parents, coaches and trainers in apartment communities.')}
      <div class="login-body">
        <div class="small muted" style="font-weight:500">How are you using Activity Hub?</div>
        ${['parent', 'coach'].map((r) => { const i = ROLE_INFO[r]; return `
          <button class="persona" data-role="${r}" style="padding:18px">
            <span class="ico" style="width:52px;height:52px;border-radius:18px;background:${i.tint}">${icon(i.icon, 26, i.ink)}</span>
            <span style="flex:1"><b style="display:block;font-size:17px">I'm a ${i.title.toLowerCase()}</b><span class="small muted">${i.blurb}</span></span>
            ${icon('chev', 18)}</button>`; }).join('')}
        <button class="chip" data-role="admin" style="align-self:center;margin-top:6px">${icon('shield', 16)}Society admin? Sign in here</button>
        <p class="xs muted" style="margin-top:auto">Live demo with sample data. One account can be both a parent and a coach.</p>
      </div></div>`;
    app.querySelectorAll('[data-role]').forEach((b) => b.onclick = () => renderLogin(b.dataset.role));
    return;
  }
  const i = ROLE_INFO[role];
  const useEmail = S.loginEmail === true;
  app.innerHTML = `<div class="login">
    ${loginHero(`Sign in as a ${i.title.toLowerCase()}`, i.blurb)}
    <div class="login-body">
      <button class="chip" id="backRole" style="align-self:flex-start">${icon('back', 16)}Not a ${i.title.toLowerCase()}?</button>
      ${useEmail ? `<form id="loginForm" class="stack">
        <label class="field">Email<input name="email" type="email" autocomplete="username" required placeholder="you@example.com"></label>
        <label class="field">Password<input name="password" type="password" autocomplete="current-password" required></label>
        <button class="btn full">Sign in</button>
      </form>
      <button class="btn ghost full" id="usePhone">Use my mobile number instead</button>` : `<form id="phoneForm" class="stack">
        <label class="field">Mobile number<span class="phonefield"><span class="cc">+91</span><input id="phoneIn" name="phone" type="tel" inputmode="numeric" autocomplete="tel" required maxlength="20" placeholder="98450 12345" value="${esc(S.otpPhone || '')}"></span></label>
        <button class="btn full" id="sendOtp">Send OTP</button>
        <div class="xs muted" style="text-align:center">New here? Same steps. We'll set up your account after the code.</div>
      </form>
      <button class="chip" id="useEmail" style="align-self:center">Use email and password instead</button>`}
      <div class="divider">or try a demo ${i.title.toLowerCase()}</div>
      ${PERSONAS[role].map(([email, name, desc, phone]) => `
        <button class="persona" data-email="${email}" data-phone="${phone || ''}">
          <span class="avatar" style="background:${i.tint};color:${i.ink}">${initials(name)}</span>
          <span style="flex:1"><b style="display:block">${name}</b><span class="xs muted">${desc}${phone ? ` · ${phone}` : ''}</span></span>${icon('chev', 18)}</button>`).join('')}
      <p class="xs muted">${useEmail ? 'Demo accounts use the password <b>password123</b>.' : 'Tap a demo person to fill in their number, then Send OTP. Demo mode shows the code on screen.'}</p>
    </div></div>`;
  app.querySelector('#backRole').onclick = () => { S.loginEmail = false; renderLogin(null); };
  if (useEmail) {
    app.querySelector('#usePhone').onclick = () => { S.loginEmail = false; renderLogin(role); };
    app.querySelectorAll('.persona[data-email]').forEach((b) => b.onclick = () => login(b.dataset.email, 'password123', role));
    app.querySelector('#loginForm').onsubmit = (e) => { e.preventDefault(); const f = new FormData(e.target); login(f.get('email'), f.get('password'), role); };
  } else {
    app.querySelector('#useEmail').onclick = () => { S.loginEmail = true; renderLogin(role); };
    app.querySelectorAll('.persona[data-email]').forEach((b) => b.onclick = () => {
      if (!b.dataset.phone) return login(b.dataset.email, 'password123', role);
      const inp = app.querySelector('#phoneIn'); inp.value = b.dataset.phone; inp.focus(); toast('Number filled in. Tap Send OTP.');
    });
    app.querySelector('#phoneForm').onsubmit = (e) => { e.preventDefault(); sendOtp(role, app.querySelector('#phoneIn').value); };
  }
}

const maskPhone = (p) => `+91 ${p.slice(0, 5)} ${p.slice(5)}`;

async function sendOtp(role, raw) {
  const btn = app.querySelector('#sendOtp, #resendOtp'); if (btn) btn.disabled = true;
  try {
    const r = await api('/auth/otp/request', { json: { phone: raw } });
    S.otpPhone = r.phone;
    renderOtp(role, r);
  } catch (e) { toast(e.message); if (btn) btn.disabled = false; }
}

function renderOtp(role, info) {
  const i = ROLE_INFO[role];
  app.innerHTML = `<div class="login">
    ${loginHero('Enter the code', `We sent a 6-digit code to ${maskPhone(info.phone)}${info.channel === 'whatsapp' ? ' on WhatsApp' : ''}.`)}
    <div class="login-body">
      <button class="chip" id="chgNum" style="align-self:flex-start">${icon('back', 16)}Change number</button>
      ${info.demo_code ? `<button type="button" class="demo-otp" id="demoOtp"><span class="xs">Demo mode: nothing is sent.</span> Your code is <b>${info.demo_code}</b> <span class="xs">(tap to fill)</span></button>` : ''}
      <form id="otpForm" class="stack">
        <label class="field">6-digit code<input id="otpIn" class="otp-in" name="code" type="text" inputmode="numeric" autocomplete="one-time-code" pattern="[0-9]{6}" maxlength="6" required placeholder="••••••"></label>
        <button class="btn full" id="verifyOtp">Verify and continue</button>
      </form>
      <button class="chip" id="resendOtp" style="align-self:center" disabled>Resend code in <span id="rs">30</span>s</button>
      <div class="xs muted" style="text-align:center">Signing in as a ${i.title.toLowerCase()}. The code works for ${Math.round(info.expires_in_seconds / 60)} minutes.</div>
    </div></div>`;
  const inp = app.querySelector('#otpIn'); inp.focus();
  app.querySelector('#chgNum').onclick = () => renderLogin(role);
  const demo = app.querySelector('#demoOtp'); if (demo) demo.onclick = () => { inp.value = info.demo_code; verify(); };
  let left = 30; const rs = app.querySelector('#resendOtp');
  clearInterval(S._rsTimer);
  S._rsTimer = setInterval(() => { left -= 1; const el = app.querySelector('#rs'); if (!el) return clearInterval(S._rsTimer);
    if (left <= 0) { clearInterval(S._rsTimer); rs.disabled = false; rs.textContent = 'Resend code'; } else el.textContent = left; }, 1000);
  rs.onclick = () => sendOtp(role, info.phone);
  let busy = false;
  const verify = async () => {
    if (busy || !/^\d{6}$/.test(inp.value)) return;
    busy = true; app.querySelector('#verifyOtp').disabled = true;
    try {
      const r = await api('/auth/otp/verify', { json: { phone: info.phone, code: inp.value } });
      clearInterval(S._rsTimer);
      if (r.new_user && role === 'admin') { toast('No society admin account uses this number. Ask the Activity Hub team.'); return renderLogin(role); }
      if (r.new_user) return renderSignup(role, { signupToken: r.signup_token, phone: info.phone, name: r.full_name });
      S.token = r.access_token;
      await finishLogin(role);
    } catch (e) { S.token = null; toast(e.message); inp.value = ''; inp.focus(); }
    busy = false; const vb = app.querySelector('#verifyOtp'); if (vb) vb.disabled = false;
  };
  inp.oninput = () => { inp.value = inp.value.replace(/\D/g, '').slice(0, 6); if (inp.value.length === 6) verify(); };
  app.querySelector('#otpForm').onsubmit = (e) => { e.preventDefault(); verify(); };
}

async function renderSignup(role, otp) {
  if (!otp) return renderLogin(role); // sign-up always starts with verifying the mobile number
  const comms = await api('/auth/communities');
  const i = ROLE_INFO[role];
  app.innerHTML = `<div class="login">
    ${loginHero(`Create your ${i.title.toLowerCase()} account`, role === 'coach' ? 'Your society admin approves new coaches before you can take bookings.' : 'Your number is verified. A few details and you are in.')}
    <form id="signupForm" class="login-body">
      <button type="button" class="chip" id="backLogin" style="align-self:flex-start">${icon('back', 16)}Start again</button>
      <div class="field">Your city${cityToggle(citiesOf(comms), citiesOf(comms)[0])}</div>
      <label class="field">${role === 'coach' ? 'Society where you will run classes' : 'Your society'}
        <select name="community_id" id="socSel" required></select></label>
      ${role === 'coach' ? '<div class="xs muted" style="margin-top:-6px">You can add more societies later from Batches → My societies.</div>' : ''}
      <label class="field">Full name<input name="full_name" required autocomplete="name" value="${esc(otp.name || '')}"></label>
      ${role === 'coach' ? '<label class="field">Academy or business name<input name="display_name" required placeholder="e.g. Rahul Football Academy"></label>' : ''}
      <div class="kv" style="border:0;padding:0"><span>Mobile</span><b>${maskPhone(otp.phone)} <span class="pill g">verified</span></b></div>
      <label class="field">Email (optional, for receipts)<input name="email" type="email" autocomplete="email"></label>
      <label class="small" style="display:flex;gap:10px;align-items:center"><input type="checkbox" name="wa" checked style="width:20px;height:20px"> Send me class and fee reminders on WhatsApp</label>
      <button class="btn full">Create account</button>
    </form></div>`;
  app.querySelector('#backLogin').onclick = () => renderLogin(role);
  if (otp.name) toast(`Welcome ${first(otp.name)}! Your coach already added you. Check your details.`);
  const fillSoc = (city) => {
    app.querySelector('#socSel').innerHTML = comms.filter((c) => c.city === city).map((c) => `<option value="${c.id}">${esc(c.name)}</option>`).join('');
    app.querySelectorAll('[data-city]').forEach((b) => { b.classList.toggle('on', b.dataset.city === city); b.setAttribute('aria-pressed', b.dataset.city === city); });
  };
  app.querySelectorAll('[data-city]').forEach((b) => b.onclick = () => fillSoc(b.dataset.city));
  const invComm = comms.find((c) => c.id === localStorage.getItem('aah_invite_comm'));
  fillSoc(invComm ? invComm.city : citiesOf(comms)[0]);
  if (invComm) app.querySelector('#socSel').value = invComm.id;
  app.querySelector('#signupForm').onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    try {
      const r = await api('/auth/otp/register', { json: { signup_token: otp.signupToken, email: f.email || null, full_name: f.full_name, roles: [role], community_id: f.community_id, whatsapp_opt_in: !!f.wa } });
      S.token = r.access_token;
      localStorage.setItem('aah_society', f.community_id);
      if (role === 'coach') await api('/coaches', { json: { display_name: f.display_name, community_ids: [f.community_id], upi_payee_names: [f.full_name, f.display_name] } });
      await finishLogin(role);
      toast(role === 'coach' ? 'Account created. Waiting for society approval.' : 'Welcome! Add your children to get started.');
    } catch (err) { toast(err.message); }
  };
}

async function login(email, password, role) {
  try {
    const r = await api('/auth/login', { json: { email, password } });
    S.token = r.access_token;
    await finishLogin(role);
  } catch (e) { S.token = null; toast(e.status === 401 ? 'Wrong email or password. For demo users, run "python -m app.seed --reset".' : e.message); }
}

async function finishLogin(role) {
  const me = await api('/auth/me');
  if (!hasRole(me, role)) {
    S.token = null;
    return toast(`${me.full_name} doesn't have a ${ROLE_INFO[role].title.toLowerCase()} account. Go back and choose ${role === 'coach' ? 'Parent' : 'Coach / Trainer'}.`);
  }
  S.me = me; S.mode = role; S.cache = {}; app.dataset.mode = role; document.body.dataset.mode = role;
  localStorage.setItem('aah_token', S.token);
  localStorage.setItem('aah_role', role);
  const pendingInvite = localStorage.getItem('aah_invite');
  if (pendingInvite && role === 'parent') {
    localStorage.removeItem('aah_invite');
    const target = '#/join/' + pendingInvite;
    if (location.hash === target) route(); else location.hash = target;
    return;
  }
  if (location.hash === '#/home') route(); else location.hash = '#/home';
}

const greet = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'; };
function header(sub, title, opts = {}) {
  const back = opts.back ? `<a href="${opts.back}" class="hbtn" aria-label="Back" style="margin-left:-8px">${icon('back', 22)}</a>` : '';
  return `<div class="top band">
    <div style="display:flex;gap:4px;align-items:flex-start;min-width:0">${back}<div style="min-width:0">${opts.society ? `<button class="society" id="socBtn" aria-label="Change society">${icon('pin', 15)}${esc(sub)}${icon('down', 14)}</button>` : `<div class="sub">${sub}</div>`}<h1>${title}</h1>${opts.extra || ''}</div></div>
    <div style="display:flex;gap:8px"><a class="hbtn" href="#/help" aria-label="Help" title="Help &amp; FAQ" style="font:700 18px var(--head)">?</a>${S.me ? `<a class="hbtn" href="#/settings" aria-label="Settings" title="Settings">${GEAR}</a>` : ''}${S.me && S.mode !== 'admin' ? `<a class="hbtn avatar-btn" href="#/profile" aria-label="Profile" title="Profile">${initials(S.me && S.me.full_name)}</a>` : ''}
    ${S.me ? `<button class="hbtn" id="logoutBtn" aria-label="Sign out" title="Sign out">${icon('out', 20)}</button>` : ''}</div>
  </div>`;
}
const GEAR = '<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg>';
async function settingsPage() {
  const back = S.mode === 'admin' ? '#/home' : '#/profile';
  app.innerHTML = `<div class="screen">
    ${header(S.me.full_name, 'Settings', { back })}
    <div class="pad stack">
      <div class="daylabel" style="margin-top:22px">Notifications</div>
      <div class="card stack" id="waBox"><div class="empty">Loading…</div></div>
      <div class="daylabel">App</div>
      ${settingsCard()}
      <div class="xs muted" style="text-align:center">Apartment Activity Hub · demo build</div>
    </div>
  </div>${tabs()}`;
  bindHeader();
  await whatsappCard('waBox');
}
const settingsCard = () => `<div class="card" style="padding:4px 16px">
  <div class="setrow"><b>Language</b>${langPicker()}</div>
  <div class="setrow"><b>Appearance</b>${themePicker()}</div>
  <a class="setrow" href="#/help" style="text-decoration:none;color:inherit"><b>Help &amp; FAQ</b><span class="small muted" style="display:inline-flex;align-items:center;gap:4px">Questions, email us ${icon('chev', 16)}</span></a></div>`;
function bindHeader(onSociety) {
  const b = document.getElementById('logoutBtn'); if (b) b.onclick = logout;
  const s = document.getElementById('socBtn'); if (s) s.onclick = () => societySheet(onSociety);
}

// ================================================================== societies (parent)
async function myCommunities() {
  S.cache.comms = await api('/family/communities');
  const mine = S.cache.comms.filter((c) => c.member);
  let cur = localStorage.getItem('aah_society');
  if (!mine.some((c) => c.id === cur)) cur = mine[0] ? mine[0].id : null;
  S.cache.society = cur;
  return { all: S.cache.comms, mine, current: mine.find((c) => c.id === cur) };
}

function societySheet(after, city) {
  const comms = S.cache.comms || [];
  const cur = comms.find((c) => c.id === S.cache.society);
  city = city || (cur && cur.city) || citiesOf(comms)[0];
  const all = comms.filter((c) => c.city === city).sort((a, b) => b.member - a.member || a.name.localeCompare(b.name));
  sheet(`${sheetHead('Choose your society', 'Classes are shown for the society you pick. Join nearby societies to see their classes too.')}
    ${cityToggle(citiesOf(comms), city)}
    <div class="stack">${all.map((c) => `
      <div class="card row" style="padding:12px 14px">
        <div class="row" style="gap:12px;justify-content:flex-start"><span class="ico" style="background:var(--mint-bg)">${icon('pin', 20, '#1D6B47')}</span>
          <div><b>${esc(c.name)}</b><div class="xs muted">${esc(c.city || '')}${c.member ? ' · Member' : ''}</div></div></div>
        ${c.member ? `<button class="btn sm ${c.id === S.cache.society ? '' : 'ghost'}" data-pick="${c.id}">${c.id === S.cache.society ? 'Selected' : 'Select'}</button>`
          : `<button class="btn sm ghost" data-join="${c.id}">Join</button>`}
      </div>`).join('')}</div>`, (el, close) => {
    el.querySelectorAll('[data-city]').forEach((b) => b.onclick = () => { close(); societySheet(after, b.dataset.city); });
    el.querySelectorAll('[data-pick]').forEach((b) => b.onclick = () => { localStorage.setItem('aah_society', b.dataset.pick); close(); after && after(); });
    el.querySelectorAll('[data-join]').forEach((b) => b.onclick = async () => {
      await api(`/family/communities/${b.dataset.join}/join`, { method: 'POST' });
      localStorage.setItem('aah_society', b.dataset.join);
      toast('Joined. Showing classes there.');
      close(); after && after();
    });
  });
}

// ================================================================== PARENT
async function parentHome() {
  const [d, notes, soc, kids] = await Promise.all([api('/family/dashboard'), api('/notifications?unread_only=true'), myCommunities(), api('/children')]);
  S.cache.dash = d; S.cache.unread = notes.length; S.cache.kids = kids;
  const filter = kids.some((k) => k.id === S.cache.childFilter) ? S.cache.childFilter : 'all';
  const kidName = (kids.find((k) => k.id === filter) || {}).full_name;
  const kidDash = d.children.find((c) => c.id === filter);
  const T = kidDash ? kidDash.totals : d.totals;   // tiles follow the selected child
  const next = kidDash ? kidDash.next_due : d.next_due;
  const who = kidDash ? first(kidDash.name) + "'s" : 'Family';
  const acts = d.children.flatMap((c) => c.activities.map((a) => ({ ...a, child: c.name, childId: c.id })))
    .filter((a) => filter === 'all' || a.childId === filter);

  app.innerHTML = `<div class="screen">
    ${header(soc.current ? soc.current.name : 'Choose society', `${greet()}, ${esc(first(S.me.full_name))}`, { society: true })}
    <div class="kids" role="group" aria-label="Your children">
      <button class="kid ${filter === 'all' ? 'on' : ''}" data-child="all"><span class="face">${icon('family', 22)}</span>All</button>
      ${kids.map((c) => `<button class="kid ${filter === c.id ? 'on' : ''}" data-child="${c.id}"><span class="face">${initials(c.full_name)}</span>${esc(first(c.full_name))}</button>`).join('')}
      <button class="kid add" id="addKid"><span class="face">${icon('plus', 22)}</span>Add child</button>
    </div>
    ${!kids.length ? `<div class="pad" style="margin-top:10px"><div class="card empty-card">
        <span class="ico" style="background:var(--mint-bg);width:56px;height:56px;border-radius:18px">${icon('family', 28, '#1D6B47')}</span>
        <b>Add your first child</b><span class="small muted">Then find classes in your society and book a free trial.</span>
        <button class="btn" id="addKid2">${icon('plus', 18, '#fff')} Add child</button></div></div>` : `
    <div class="pad grid2" style="margin-top:12px">
      <div class="tiles-cap">${esc(who)} snapshot</div>
      <div class="card stat t1"><div class="num">${T.attended_this_month}</div><div class="lbl">Classes attended this month</div></div>
      <div class="card stat t2"><div class="num">${T.remaining}</div><div class="lbl">Classes remaining</div></div>
      <a class="card stat t3" href="#/payments" style="text-decoration:none;color:inherit"><div class="num ${Number(T.pending_amount) ? 'warn' : ''}">${inr(T.pending_amount)}</div><div class="lbl">Pending payments</div></a>
      <a class="card stat t4" href="#/schedule" style="text-decoration:none;color:inherit"><div class="num">${T.upcoming_7_days}</div><div class="lbl">Classes in the next 7 days</div></a>
    </div>
    ${next ? `<div class="pad" style="margin-top:14px"><div class="hero">
      <div class="row"><span class="cap">Next payment due</span><span class="xs" style="color:#F3C58A;font-weight:600">${next.is_overdue ? 'Overdue · ' : 'Due '}${fmtDate(next.due_date)}</span></div>
      <div><div class="big">${inr(next.balance)}</div><div class="dim">${esc(first(next.child_name))} · ${esc(next.activity)} · ${esc(next.description)}</div></div>
      <div style="display:flex;gap:8px"><button class="btn mint" style="flex:1" data-pay="${next.id}">${icon('card', 18, '#082015')} Pay by UPI</button>
        <a class="btn ghost" style="flex:1;background:rgba(255,255,255,.1);color:#fff;border-color:rgba(255,255,255,.25)" href="#/payments">${icon('up', 18, '#fff')} Upload proof</a></div>
    </div></div>` : `<div class="pad" style="margin-top:14px"><div class="card row"><b>${kidDash ? esc(first(kidDash.name)) + "'s fees are" : 'All fees are'} paid</b><span class="pill g">Up to date</span></div></div>`}
    <div class="section"><h2>Activities</h2><a class="small" href="#/classes" style="font-weight:600;text-decoration:none">+ Find classes</a></div>
    <div class="pad stack">${acts.map(activityCard).join('') || `<div class="card empty-card"><b>No classes yet${kidName ? ' for ' + esc(first(kidName)) : ''}</b><span class="small muted">Browse classes in your society and book a free trial.</span><a class="btn" href="#/classes">${icon('search', 18, '#fff')} Find classes</a></div>`}</div>
    <div id="explore"></div>
    ${d.upcoming_classes.length ? `<div class="section"><h2>Coming up</h2><a class="small" href="#/schedule" style="font-weight:600;text-decoration:none">Full schedule ›</a></div>
    <div class="pad"><div class="card" style="padding:4px 16px">${d.upcoming_classes.filter((u) => filter === 'all' || u.child_id === filter).slice(0, 4).map((u) => `
      <a class="kv" href="#/schedule" style="text-decoration:none;color:inherit"><span>${fmtDay(u.date)}${u.start_time ? ' · ' + ampm(u.start_time) : ''}</span><b>${esc(first(u.child))} · ${esc(u.activity)}</b></a>`).join('') || '<div class="kv"><span>Nothing in the next 7 days</span></div>'}</div>
      <div class="xs muted" style="margin-top:6px">Child can't make it? Open the schedule and tap “Won't attend”.</div></div>` : ''}
    ${d.announcements.length ? `<div class="section"><h2>From coaches</h2></div><div class="pad stack">${d.announcements.slice(0, 2).map((a) => `
      <div class="card" style="display:flex;gap:12px">
        <span class="ico" style="background:var(--amber-bg)">${icon('mega', 20, '#9A3412')}</span>
        <div><b class="small">${esc(a.title)}</b><div class="small" style="color:var(--soft);margin-top:2px">${esc(a.body)}</div></div>
      </div>`).join('')}</div>` : ''}`}
  </div>${tabs()}`;
  bindHeader(parentHome);
  bindRate(parentHome);
  bindPay();
  app.querySelectorAll('[data-child]').forEach((b) => b.onclick = () => { S.cache.childFilter = b.dataset.child; parentHome(); });
  if (soc.current && kids.length) {
    api(`/batches/discover?community_id=${soc.current.id}`).then((list) => {
      const box = document.getElementById('explore');
      const fresh = list.filter((c) => !c.enrolled_children.length).slice(0, 3);
      if (!box || !fresh.length) return;
      box.innerHTML = `<div class="section"><h2>Activities in ${esc(soc.current.name)}</h2><a class="small" href="#/classes" style="font-weight:600;text-decoration:none">See all ›</a></div>
        <div class="hscroll">${fresh.map((c) => `<a class="card mini-class" href="#/classes">${actAvatar(c.activity, c.category)}<b>${esc(c.activity)}</b>
          <span class="xs muted">${days(c.days_of_week)}${c.start_time ? ' · ' + ampm(c.start_time) : ''}</span>
          <span class="small"><b>${c.fee ? inr(c.fee) : ''}</b> <span class="muted xs">${c.fee_type === 'package' ? `/ ${c.classes_included} classes` : '/ month'}</span></span>
          ${c.coach_rating ? `<span class="xs">★ ${c.coach_rating}</span>` : ''}</a>`).join('')}</div>`;
    }).catch(() => {});
  }
  ['addKid', 'addKid2'].forEach((id) => { const b = app.querySelector('#' + id); if (b) b.onclick = () => addChildSheet(parentHome); });
}

function addChildSheet(after) {
  sheet(`${sheetHead('Add a child', 'Only you, other guardians you add, and their coaches can see this.')}
    <form id="kidForm" class="stack">
      <label class="field">Child's full name<input name="full_name" required placeholder="e.g. Aarav Sharma"></label>
      <div class="fields2">
        <label class="field">Date of birth<input name="date_of_birth" type="date"></label>
        <label class="field">School grade<input name="school_grade" placeholder="e.g. 3"></label>
      </div>
      <label class="field">Notes for coaches (optional)<input name="notes" placeholder="Allergies, nervous in water…"></label>
      <label class="small" style="display:flex;gap:10px;align-items:center"><input type="checkbox" name="photo_consent" style="width:20px;height:20px"> Coaches may share photos of my child with me</label>
      <button class="btn full">Add child</button>
    </form>`, (el, close) => {
    el.querySelector('#kidForm').onsubmit = async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(e.target));
      try {
        const c = await api('/children', { json: { full_name: f.full_name, date_of_birth: f.date_of_birth || null, school_grade: f.school_grade || null, notes: f.notes || null, photo_consent: !!f.photo_consent } });
        close(); toast(`${first(c.full_name)} added. Now find a class!`); after && after();
      } catch (err) { toast(err.message); }
    };
  });
}

function activityCard(a) {
  const pkg = a.remaining_basis === 'package';
  const contactRow = `<div class="row" style="flex-wrap:wrap;gap:8px">${contact(a.coach_phone, a.coach, `Hi, this is ${S.me.full_name}, ${first(a.child)}'s parent (${a.activity}).`)}
    <button class="cbtn" data-rate="${a.coach_id}" data-coach="${esc(a.coach)}">${icon('star', 16)}<span>Rate</span></button></div>`;
  const used = pkg ? a.completed : a.attended_this_month;
  const of = pkg ? a.of : (a.attended_this_month + a.missed_this_month) || 0;
  const pct = of ? Math.min(100, Math.round(100 * used / of)) : 0;
  return `<div class="card stack">
    <div class="row" style="align-items:flex-start;justify-content:flex-start;gap:12px">
      ${actAvatar(a.activity)}
      <div style="flex:1"><b>${esc(a.activity)}</b> <span class="muted">· ${esc(first(a.child))}</span>
        <div class="small muted">${esc(a.coach)}${a.days_of_week && a.days_of_week.length ? ' · ' + days(a.days_of_week) : ''}</div></div>
      ${a.status === 'trial' ? '<span class="pill a">Trial requested</span>' : `<span class="pill ${pkg ? 'b' : 'g'}">${pkg ? 'Package' : 'Monthly'}</span>`}
    </div>
    <div class="row small"><span>${pkg ? `${used} of ${of} classes used` : `${a.attended_this_month} attended this month`}</span>
      <b>${pkg ? `${a.remaining} left` : a.missed_this_month ? `${a.missed_this_month} missed` : `${a.remaining} more this month`}</b></div>
    ${pkg || of ? `<div class="bar"><i style="width:${pct}%"></i></div>` : ''}
    <div class="row" style="border-top:1px solid var(--line2);padding-top:10px;flex-wrap:wrap">${contactRow}<a class="small" href="#/child/${a.childId}" style="font-weight:600;text-decoration:none">History ›</a></div>
  </div>`;
}

async function rateSheet(coachId, coachName, after) {
  const rv = await api(`/coaches/${coachId}/reviews`);
  let val = rv.my_review ? rv.my_review.rating : 0;
  sheet(`${sheetHead(`Rate ${esc(coachName)}`, rv.can_review ? 'Only parents whose child attends this coach can rate. Your first name and initial are shown.' : 'You can rate this coach once your child joins their class.')}
    <div class="row">${stars(rv.rating, rv.rating_count)}</div>
    ${rv.can_review ? `<div class="starpick" role="radiogroup" aria-label="Your rating">${[1, 2, 3, 4, 5].map((n) => `<button type="button" role="radio" aria-checked="${n === val}" aria-label="${n} star${n > 1 ? 's' : ''}" data-star="${n}" class="${n <= val ? 'on' : ''}">★</button>`).join('')}</div>
    <label class="field">Comment (optional)<textarea id="rvComment" rows="3" placeholder="What went well? What could be better?">${esc(rv.my_review ? rv.my_review.comment || '' : '')}</textarea></label>
    <button class="btn full" id="rvSave">${rv.my_review ? 'Update rating' : 'Submit rating'}</button>` : ''}
    ${rv.reviews.length ? `<div class="stack">${rv.reviews.slice(0, 5).map((r) => `<div class="card" style="padding:12px 14px"><div class="row"><span class="stars">${'★'.repeat(r.rating)}<span class="dim">${'★'.repeat(5 - r.rating)}</span></span><span class="xs muted">${esc(r.by)} · ${fmtDate(r.date)}</span></div>${r.comment ? `<div class="small" style="margin-top:6px">${esc(r.comment)}</div>` : ''}</div>`).join('')}</div>` : ''}`,
  (el, close) => {
    el.querySelectorAll('[data-star]').forEach((b) => b.onclick = () => {
      val = +b.dataset.star;
      el.querySelectorAll('[data-star]').forEach((x) => { x.classList.toggle('on', +x.dataset.star <= val); x.setAttribute('aria-checked', +x.dataset.star === val); });
    });
    const save = el.querySelector('#rvSave');
    if (save) save.onclick = async () => {
      if (!val) return toast('Tap the stars to rate');
      try { await api(`/coaches/${coachId}/reviews`, { json: { rating: val, comment: el.querySelector('#rvComment').value || null } }); close(); toast('Thanks for rating!'); after && after(); }
      catch (e) { toast(e.message); }
    };
  });
}
const bindRate = (after) => app.querySelectorAll('[data-rate]').forEach((b) => b.onclick = () => rateSheet(b.dataset.rate, b.dataset.coach, after));

// ---------- find classes
async function parentClasses() {
  const soc = await myCommunities();
  const kids = await api('/children');
  S.cache.kids = kids;
  if (!soc.current) {
    app.innerHTML = `<div class="screen">${header('Classes', 'Find classes')}<div class="pad"><div class="card empty-card"><b>Choose your society first</b><button class="btn" id="pickSoc">${icon('pin', 18, '#fff')} Choose society</button></div></div></div>${tabs()}`;
    bindHeader(parentClasses);
    app.querySelector('#pickSoc').onclick = () => societySheet(parentClasses);
    return;
  }
  const list = await api(`/batches/discover?community_id=${soc.current.id}`);
  const cats = ['All', ...new Set(list.map((c) => c.activity))];
  const cat = cats.includes(S.cache.cat) ? S.cache.cat : 'All';
  const shown = list.filter((c) => cat === 'All' || c.activity === cat);
  app.innerHTML = `<div class="screen">
    ${header(soc.current.name, 'Find classes', { society: true })}
    <div class="pad"><div class="chips scroll">${cats.map((c) => `<button class="chip ${c === cat ? 'on' : ''}" data-cat="${esc(c)}">${esc(c)}</button>`).join('')}</div></div>
    <div class="pad stack" style="margin-top:14px">${shown.map((c) => `
      <div class="card stack">
        <div class="row" style="align-items:flex-start;justify-content:flex-start;gap:12px">
          ${actAvatar(c.activity, c.category)}
          <div style="flex:1;min-width:0"><b>${esc(c.activity)}</b> <span class="muted">· ${esc(c.name)}</span>
            <div class="small muted">${esc(c.coach)}</div>
            <button class="linkbtn" data-reviews="${c.coach_id}" data-coach="${esc(c.coach)}">${stars(c.coach_rating, c.coach_rating_count)}</button></div>
          ${c.fee ? `<div style="text-align:right"><b>${inr(c.fee)}</b><div class="xs muted">${c.fee_type === 'package' ? `${c.classes_included} classes` : 'per month'}</div></div>` : ''}
        </div>
        <div class="chips">
          <span class="pill n">${days(c.days_of_week)}${c.start_time ? ' · ' + ampm(c.start_time) : ''}</span>
          ${c.min_age || c.max_age ? `<span class="pill n">Ages ${c.min_age || ''}–${c.max_age || ''}</span>` : ''}
          ${c.venue ? `<span class="pill n">${esc(c.venue)}</span>` : ''}
          ${c.seats_left !== null ? `<span class="pill ${c.seats_left ? 'g' : 'r'}">${c.seats_left ? `${c.seats_left} seats left` : 'Full'}</span>` : ''}
        </div>
        ${c.coach_phone ? `<div>${contact(c.coach_phone, c.coach, `Hi, I saw your ${c.activity} class (${c.name}) on Activity Hub.`)}</div>` : ''}
        ${c.enrolled_children.length ? `<div class="chips">${c.enrolled_children.map((k) => `<span class="pill ${k.status === 'trial' ? 'a' : 'g'}">${esc(first(k.name))}: ${k.status === 'trial' ? 'trial requested' : 'enrolled'}</span>`).join(' ')}</div>` : ''}
        ${c.seats_left === 0 ? '' : `<button class="btn ${c.enrolled_children.length ? 'ghost' : 'soft'} full" data-book="${c.id}">Book a free trial</button>`}
      </div>`).join('') || '<div class="card empty-card"><b>No classes here yet</b><span class="small muted">Try another society, or ask a coach to list their classes.</span></div>'}</div>
  </div>${tabs()}`;
  bindHeader(parentClasses);
  app.querySelectorAll('[data-cat]').forEach((b) => b.onclick = () => { S.cache.cat = b.dataset.cat; parentClasses(); });
  app.querySelectorAll('[data-book]').forEach((b) => b.onclick = () => bookTrial(list.find((c) => c.id === b.dataset.book), kids));
  app.querySelectorAll('[data-reviews]').forEach((b) => b.onclick = () => rateSheet(b.dataset.reviews, b.dataset.coach, parentClasses));
}

function bookTrial(cls, kids) {
  if (!kids.length) return addChildSheet(parentClasses);
  const taken = new Set(cls.enrolled_children.map((k) => k.child_id));
  const free = kids.filter((k) => !taken.has(k.id));
  sheet(`${sheetHead(`Book a trial: ${esc(cls.activity)}`, `${esc(cls.name)} · ${days(cls.days_of_week)}${cls.start_time ? ' · ' + ampm(cls.start_time) : ''} · ${esc(cls.coach)}`)}
    ${free.length ? `<div class="small muted" style="font-weight:500">Who is it for?</div>
    <label class="field">Note for the coach (optional)<input id="trialNote" placeholder="e.g. First time in a pool"></label>
    <div class="stack">${free.map((k) => `<button class="persona" data-kid="${k.id}"><span class="avatar">${initials(k.full_name)}</span><b style="flex:1">${esc(k.full_name)}</b>${icon('chev', 18)}</button>`).join('')}</div>`
    : '<div class="card empty">All your children are already in this class.</div>'}
    <button class="chip" id="addAnother" style="align-self:flex-start">${icon('plus', 16)}Add another child</button>`, (el, close) => {
    el.querySelectorAll('[data-kid]').forEach((b) => b.onclick = async () => {
      try {
        await api(`/batches/${cls.id}/join`, { json: { child_id: b.dataset.kid, note: el.querySelector('#trialNote').value || null } });
        close(); toast(`Trial requested. ${cls.coach} will confirm.`); parentClasses();
      } catch (err) { toast(err.message); }
    });
    el.querySelector('#addAnother').onclick = () => { close(); addChildSheet(parentClasses); };
  });
}

// ---------- parent payments + screenshot upload
async function parentPayments() {
  const [invoices, payments, dash] = await Promise.all([api('/invoices'), api('/payments'), S.cache.dash || api('/family/dashboard')]);
  S.cache.dash = dash;
  const pending = invoices.filter((i) => Number(i.balance) > 0 && i.status !== 'void').sort((a, b) => a.due_date.localeCompare(b.due_date));
  app.innerHTML = `<div class="screen">
    ${header('Payments', 'Fees and receipts')}
    <div class="pad" style="margin-top:6px">
      <div class="drop" id="drop">
        <span class="ico" style="background:var(--mint-bg)">${icon('up', 20, '#1D6B47')}</span>
        <b>Paid by UPI? Upload the screenshot</b>
        <span class="small muted">AI reads the amount, UTR, date and payee and matches it to the right fee.</span>
        <div class="chips" style="justify-content:center">
          <label class="btn" style="cursor:pointer">Choose screenshot<input id="file" type="file" accept="image/png,image/jpeg,image/webp" hidden></label>
          ${pending.length ? '<button class="btn ghost" id="sample">Try a sample</button>' : ''}
        </div>
      </div>
      <div id="result"></div>
    </div>
    <div class="section"><h2>Pending</h2>${pending.length ? `<b class="warn">${inr(pending.reduce((s, i) => s + Number(i.balance), 0))}</b>` : ''}</div>
    <div class="pad stack">${pending.map((i) => `
      <div class="card row">
        <div class="row" style="justify-content:flex-start;gap:12px">${actAvatar(i.activity || '?')}<div><b class="small">${esc(first(i.child_name))} · ${esc(i.activity)}</b><div class="small muted">${esc(i.description)} · due ${fmtDate(i.due_date)}</div>
        ${Number(i.pending_verification) ? `<div class="xs" style="color:var(--blue);margin-top:4px">${inr(i.pending_verification)} sent, waiting for coach</div>` : ''}</div></div>
        <div style="text-align:right"><b>${inr(i.balance)}</b><div style="margin-top:4px">${i.is_overdue ? '<span class="pill r">Overdue</span>' : '<span class="pill a">Due</span>'}</div>
          <button class="btn sm soft" style="margin-top:6px" data-pay="${i.id}">Pay</button></div>
      </div>`).join('') || '<div class="card empty">Nothing pending.</div>'}</div>
    <div class="section"><h2>History</h2></div>
    <div class="pad stack">${payments.map(paymentRow).join('') || '<div class="card empty">No payments yet.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();

  const drop = app.querySelector('#drop');
  const fileInput = app.querySelector('#file');
  fileInput.onchange = () => fileInput.files[0] && uploadEvidence(fileInput.files[0]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add('over'); };
  drop.ondragleave = () => drop.classList.remove('over');
  drop.ondrop = (e) => { e.preventDefault(); drop.classList.remove('over'); e.dataTransfer.files[0] && uploadEvidence(e.dataTransfer.files[0]); };
  const sample = app.querySelector('#sample');
  if (sample) sample.onclick = () => {
    const inv = pending[0];
    const act = dash.children.flatMap((c) => c.activities).find((a) => a.activity === inv.activity);
    const utr = '4345' + String(Math.floor(Math.random() * 1e8)).padStart(8, '0');
    const today = new Date().toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric' });
    const text = `₹${Number(inv.balance).toLocaleString('en-IN')}\nPaid to\n${act ? act.coach : ''}\nCompleted\n${today}, 6:42 pm\nUPI transaction ID\n${utr}\nFrom: ${S.me.full_name} (HDFC Bank)`;
    uploadEvidence(null, text, { amount: inv.balance, payee: act ? act.coach : '', utr, date: today });
  };
  app.querySelectorAll('[data-receipt]').forEach((b) => b.onclick = () => showReceipt(b.dataset.receipt));
  bindPay();
}

const isPhone = () => /iPhone|iPad|Android/i.test(navigator.userAgent);
const bindPay = () => app.querySelectorAll('[data-pay]').forEach((b) => b.onclick = () => payByUpi(b.dataset.pay));
async function payByUpi(invoiceId) {
  let r;
  try { r = await api(`/invoices/${invoiceId}/pay`); } catch (e) { return toast(e.message); }
  sheet(`${sheetHead(`Pay ${inr(r.amount)}`, `To ${esc(r.payee)} · ${esc(r.note)}`)}
    ${isPhone() ? `<a class="btn full" href="${esc(r.upi_url)}">${icon('card', 18, '#fff')} Open GPay / PhonePe / Paytm</a>
      <div class="xs muted" style="text-align:center">Amount and UPI ID are filled in for you.</div>` : ''}
    <div class="card" style="display:flex;flex-direction:column;align-items:center;gap:8px">
      <div class="qr" aria-label="UPI QR code">${r.qr_svg}</div>
      <div class="small">${isPhone() ? 'Or scan from another phone' : 'Scan with any UPI app on your phone'}</div>
      <div class="row" style="gap:8px"><code class="small">${esc(r.vpa)}</code><button class="chip" id="copyVpa">Copy UPI ID</button></div>
    </div>
    <div class="small muted">After paying, upload the screenshot so your coach can confirm it and you get a receipt.</div>
    <a class="btn ghost full" href="#/payments" data-close>${icon('up', 18)} I've paid: upload screenshot</a>`, (el) => {
    el.querySelector('#copyVpa').onclick = () => navigator.clipboard.writeText(r.vpa).then(() => toast('UPI ID copied'));
  });
}

function paymentRow(p) {
  const st = { verified: ['g', 'Confirmed'], reported: ['b', 'Waiting for coach'], rejected: ['r', 'Not confirmed'] }[p.status];
  return `<div class="card">
    <div class="row"><div><b class="small">${inr(p.amount)} · ${p.method.toUpperCase()}</b>
      <div class="small muted">${fmtDate(p.paid_on)}${p.allocations.length ? ' · ' + esc(p.allocations.map((a) => a.description).join(', ')) : ''}</div></div>
      <span class="pill ${st[0]}">${st[1]}</span></div>
    ${p.status === 'verified' ? `<button class="btn ghost sm full" style="margin-top:10px" data-receipt="${p.id}">View receipt ${esc(p.receipt_number)}</button>` : ''}
    ${p.status === 'rejected' && p.rejection_reason ? `<div class="xs" style="color:var(--red);margin-top:6px">${esc(p.rejection_reason)}</div>` : ''}
  </div>`;
}

async function uploadEvidence(file, ocrText, fake) {
  const box = app.querySelector('#result');
  const preview = file ? `<img class="thumb" src="${URL.createObjectURL(file)}" alt="Your screenshot">`
    : `<div role="img" aria-label="Sample UPI screenshot" style="align-self:center;width:190px;border:1px solid var(--line);border-radius:18px;padding:16px 12px;display:flex;flex-direction:column;align-items:center;gap:6px;box-shadow:var(--shadow)">
      <span class="avatar" style="width:36px;height:36px">${initials(fake.payee)}</span><b class="small" style="text-align:center">${esc(fake.payee)}</b>
      <span class="num">${inr(fake.amount)}</span><span class="xs" style="color:var(--green);font-weight:600">● Completed</span>
      <span style="width:100%;height:1px;background:var(--line2)"></span>
      <span class="xs muted" style="text-align:center;line-height:1.5">${esc(fake.date)}, 6:42 pm<br>UPI transaction ID<br>${esc(fake.utr)}</span>
      <span class="xs muted">Sample screenshot</span></div>`;
  box.innerHTML = `<div class="card stack" style="margin-top:12px">${preview}<div class="row small"><div class="spinner"></div><span style="flex:1">Reading your screenshot…</span></div></div>`;
  const fd = new FormData();
  if (file) fd.append('file', file); else fd.append('ocr_text', ocrText);
  try {
    const r = await api('/payments/evidence', { body: fd });
    const ex = r.extracted;
    const created = !!r.payment;
    const field = (label, v, conf) => `<div class="kv"><span>${label}</span><span style="display:flex;gap:8px"><b>${v ? esc(v) : '<span class="warn">Not found</span>'}</b>${v && conf >= 0.7 ? '<span class="ok">✓</span>' : ''}</span></div>`;
    box.innerHTML = `<div class="card stack" style="margin-top:12px">
      ${preview}
      <div class="row"><b>What the AI found</b><span class="pill b">${esc(r.ocr_engine === 'provided_text' ? 'sample' : r.ocr_engine)}</span></div>
      <div>
        ${field('Amount', ex.amount != null ? inr(ex.amount) : null, ex.confidence.amount)}
        ${field('UTR / reference', ex.reference, ex.confidence.reference)}
        ${field('Date', ex.paid_on ? fmtDate(ex.paid_on) : null, ex.confidence.paid_on)}
        ${field('Paid to', r.matched_coach_name || ex.payee, r.matched_coach_name ? 1 : ex.confidence.payee)}
        <div class="kv"><span>Status on screenshot</span><b style="color:${ex.screenshot_indicates_success === false ? 'var(--red)' : 'var(--green)'}">${ex.screenshot_indicates_success === true ? 'Successful' : ex.screenshot_indicates_success === false ? 'Failed' : 'Unclear'}</b></div>
      </div>
      ${created && r.payment.allocations.length ? `<div style="background:#F1F8F4;border:1px solid #CFE7DA;border-radius:14px;padding:12px">
        <div class="xs muted">Matched to</div>${r.payment.allocations.map((a) => `<div class="row small"><b>${esc(a.description)}</b><b>${inr(a.amount)}</b></div>`).join('')}</div>` : ''}
      ${r.warnings.length ? `<div class="stack">${r.warnings.map((w) => `<div class="small" style="color:var(--amber)">⚠ ${esc(w)}</div>`).join('')}</div>`
        : '<div class="small"><span class="ok">✓</span> UTR not used before · <span class="ok">✓</span> Payee is your coach</div>'}
      ${steps(created ? 2 : 1)}
      <div class="small muted">${created ? 'Sent to your coach. Your dues update once they confirm, and you get a receipt.' : 'We could not create the payment automatically. Check the details above.'}</div>
      ${created ? '<button class="btn full" id="doneBtn">Done</button>' : ''}
    </div>`;
    const done = box.querySelector('#doneBtn');
    if (done) done.onclick = () => { toast('Sent to coach for confirmation'); parentPayments(); };
  } catch (e) {
    box.innerHTML = `<div class="card" style="margin-top:12px;color:var(--red)">${esc(e.message)}</div>`;
  }
}

const steps = (n) => `<div class="steps">${['Uploaded', 'AI checked', 'Coach confirms', 'Receipt'].map((l, i) =>
  `${i ? `<span class="ln ${i < n ? 'done' : ''}"></span>` : ''}<span class="s ${i < n ? 'done' : ''}"><b>${i + 1}</b>${l}</span>`).join('')}</div>`;

async function showReceipt(id) {
  const r = await api(`/payments/${id}/receipt`);
  sheet(`<div style="display:flex;gap:12px;align-items:center">
      <span class="ico" style="background:var(--mint-bg)">${icon('check', 20, '#1D6B47')}</span>
      <div style="flex:1"><h2>Payment confirmed</h2><div class="small muted">by ${esc(r.coach_name)}</div></div>
      <button class="iconbtn" data-close aria-label="Close" style="width:38px;height:38px">${X_ICON}</button></div>
    <div><div class="kv"><span>Receipt no.</span><b>${esc(r.receipt_number)}</b></div>
    <div class="kv"><span>Amount</span><b>${inr(r.amount)}</b></div>
    <div class="kv"><span>Paid on</span><b>${fmtDate(r.paid_on)} · ${esc(r.method.toUpperCase())}</b></div>
    ${r.reference ? `<div class="kv"><span>Reference</span><b>${esc(r.reference)}</b></div>` : ''}
    ${r.lines.map((l) => `<div class="kv"><span>Applied to</span><b>${esc(l.description)} · ${inr(l.amount)}</b></div>`).join('')}</div>
    <div class="chips"><button class="btn ghost" id="printR">Print / save PDF</button><button class="btn" data-close>Close</button></div>`,
    (el) => { el.querySelector('#printR').onclick = () => window.print(); });
}

async function parentUpdates() {
  const notes = await api('/notifications?limit=40');
  S.cache.unread = 0;
  const colors = { payment_verified: 'g', payment_rejected: 'r', class_cancelled: 'a', low_balance: 'a', invoice_issued: 'b', level_up: 'g' };
  app.innerHTML = `<div class="screen">
    ${header('Updates', 'Notifications')}
    <div class="pad stack" style="margin-top:6px">${notes.map((n) => `
      <div class="card" style="${n.is_read ? '' : 'border-color:#CFE7DA;background:#FBFDFB'}">
        <div class="row" style="align-items:flex-start"><b class="small">${esc(n.title)}</b><span class="pill ${colors[n.type] || 'n'}">${esc(n.type.replace(/_/g, ' '))}</span></div>
        ${n.body ? `<div class="small muted" style="margin-top:4px">${esc(n.body)}</div>` : ''}
      </div>`).join('') || '<div class="card empty">No notifications yet.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();
  notes.filter((n) => !n.is_read).forEach((n) => api(`/notifications/${n.id}/read`, { method: 'POST' }).catch(() => {}));
}

// ================================================================== CHAT (both roles)
const SUGGEST = {
  parent: ['How many football classes did Aarav attend this month?', 'What payments are pending?', 'How many swimming classes are remaining?',
    'When is the next class?', 'How much did we spend in the last 3 months?', 'Which classes were cancelled this month?', 'Give me a monthly summary'],
  coach: ["Which parents haven't paid?", 'Draft a payment reminder for parents', 'Which students have missed three consecutive classes?',
    'How much revenue did I generate this month?', 'How many students attended this week?', "Prepare tomorrow's attendance sheet"],
};
const COLS = {
  attendance_summary: [['child', 'Child'], ['activity', 'Activity'], ['present', 'Present'], ['conducted', 'Held'], ['cancelled', 'Cancelled']],
  remaining_classes: [['child', 'Child'], ['activity', 'Activity'], ['remaining', 'Left']],
  pending_payments: [['child', 'Child'], ['description', 'For'], ['balance', '₹'], ['due_date', 'Due']],
  upcoming_classes: [['date', 'Date'], ['start_time', 'Time'], ['child', 'Child'], ['activity', 'Activity']],
  cancelled_classes: [['date', 'Date'], ['activity', 'Activity'], ['reason', 'Reason']],
  progress: [['date', 'Date'], ['activity', 'Activity'], ['level', 'Level'], ['score', 'Score']],
  unpaid: [['child', 'Child'], ['description', 'For'], ['balance', '₹'], ['due_date', 'Due']],
  absence_streaks: [['child', 'Child'], ['batch', 'Batch'], ['consecutive_missed', 'Missed']],
};

function renderChat(role) {
  const msgs = S.chat[role];
  app.innerHTML = `<div class="screen">
    ${header(role === 'coach' ? 'Assistant' : 'Ask about your kids', 'Ask anything')}
    <div class="pad small muted">Answers come from your ${role === 'coach' ? 'batches, attendance and payment' : 'class and payment'} records.</div>
    <div class="chat" id="chat">${msgs.map(renderMsg).join('')}</div>
    <div class="composer">
      <div class="chips">${SUGGEST[role].filter((q) => !msgs.some((m) => m.q === q)).map((q) => `<button class="chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
      <form id="askForm"><label for="q" class="sr">Your question</label>
        <input id="q" placeholder="Ask about classes, fees, attendance…" autocomplete="off">
        <button class="send" aria-label="Send">${icon('send', 20, '#fff')}</button></form>
    </div>
  </div>${tabs()}`;
  bindHeader();
  const ask = async (q) => {
    if (!q.trim()) return;
    msgs.push({ q, pending: true });
    renderChat(role);
    try {
      const r = await api(`/ai/${role}/query`, { json: { question: q } });
      Object.assign(msgs[msgs.length - 1], { pending: false, r });
    } catch (e) {
      Object.assign(msgs[msgs.length - 1], { pending: false, r: { answer: 'Sorry, I could not answer that: ' + e.message, data: {}, source: '' } });
    }
    renderChat(role);
  };
  app.querySelector('#askForm').onsubmit = (e) => { e.preventDefault(); ask(app.querySelector('#q').value); };
  app.querySelectorAll('[data-q]').forEach((b) => b.onclick = () => ask(b.dataset.q));
  const c = document.getElementById('chat'); if (c.lastElementChild) c.lastElementChild.scrollIntoView({ block: 'end' });
}

function renderMsg(m) {
  const out = `<div class="me">${esc(m.q)}</div>`;
  if (m.pending) return out + '<div class="ai"><span class="typing">Looking at your records…</span></div>';
  const r = m.r;
  const rows = (r.data && r.data.rows) || [];
  const cols = COLS[r.intent];
  let extra = '';
  if (cols && rows.length) {
    extra = `<table class="mini"><thead><tr>${cols.map(([, h]) => `<th>${h}</th>`).join('')}</tr></thead><tbody>${rows.slice(0, 6).map((row) =>
      `<tr>${cols.map(([k]) => `<td>${esc(k === 'balance' ? Number(row[k]).toLocaleString('en-IN') : k === 'child' ? first(row[k]) : k.endsWith('date') && row[k] ? fmtDate(row[k]) : row[k] ?? '–')}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
  }
  if (r.intent === 'reminder_draft' && r.data.drafts) {
    extra = r.data.drafts.slice(0, 4).map((d) => `<div class="draft"><div class="xs muted">To ${esc(d.to.join(', '))}</div>${esc(d.message)}</div>`).join('');
  }
  if (r.intent === 'attendance_sheet' && r.data.sessions) {
    extra = r.data.sessions.map((s) => `<div class="draft"><b>${esc(s.batch)} ${esc(hhmm(s.start_time))}</b><div class="xs">${s.students.map((x) => esc(x.name)).join(', ')}</div></div>`).join('');
  }
  return out + `<div class="ai"><div>${esc(r.answer)}</div>${extra}${r.source ? `<div class="src">Source: ${esc(r.source.replace('tool:', '').replace(/_/g, ' '))} records</div>` : ''}</div>`;
}

// ================================================================== COACH
function coachPending(msg) {
  app.innerHTML = `<div class="screen">
    ${header('Coach account', `Hi ${esc(first(S.me.full_name))}`)}
    <div class="pad"><div class="card empty-card">
      <span class="ico" style="background:var(--amber-bg);width:56px;height:56px;border-radius:18px">${icon('clock', 28, '#9A3412')}</span>
      <b>Waiting for society approval</b>
      <span class="small muted">${esc(msg.includes('approval') ? 'Your society admin will verify you before you can create batches and take bookings.' : msg)}</span>
      <span class="xs muted">Demo tip: approve coaches from the API page (/docs) as society@demo.in.</span>
    </div></div></div>`;
  bindHeader();
}

async function coachContext() {
  if (!S.cache.coachComms) S.cache.coachComms = await api('/coaches/me/communities');
  if (!S.cache.activities) S.cache.activities = await api('/activities');
  return { comms: S.cache.coachComms, acts: Object.fromEntries(S.cache.activities.map((a) => [a.id, a])) };
}

async function coachHome() {
  const d = await api('/coaches/me/dashboard');
  const unpaid = await api('/ai/coach/query', { json: { question: "Which parents haven't paid?" } });
  S.cache.toVerify = d.payments_to_verify; S.cache.trials = d.trial_enrollments; S.cache.coachName = d.coach;
  app.innerHTML = `<div class="screen">
    ${header(esc(d.coach), `Hi ${esc(first(S.me.full_name))}`, { extra: `<button class="linkbtn on-band" id="myReviews">${d.rating ? `★ ${d.rating} · ${d.rating_count} parent rating${d.rating_count > 1 ? 's' : ''}` : 'No ratings yet'}</button>` })}
    <div class="pad grid2" style="margin-top:6px">
      <a class="card stat t1" href="#/batches" style="text-decoration:none;color:inherit"><div class="num">${d.total_students}</div><div class="lbl">Active students</div></a>
      <a class="card stat t2" href="#/batches" style="text-decoration:none;color:inherit"><div class="num">${d.active_batches}</div><div class="lbl">Batches</div></a>
      <a class="card stat t4" href="#/reports" style="text-decoration:none;color:inherit"><div class="num">${inr(d.revenue_this_month)}</div><div class="lbl">Confirmed this month</div></a>
      <a class="card stat t3" href="#/payments" style="text-decoration:none;color:inherit"><div class="num ${Number(d.outstanding_dues) ? 'warn' : ''}">${inr(d.outstanding_dues)}</div><div class="lbl">Outstanding dues</div></a>
    </div>
    <div class="section"><h2>Needs your attention</h2></div>
    <div class="pad stack">
      ${d.payments_to_verify ? `<a href="#/payments" class="card link-card" style="border-color:var(--amber-line, #F1D3AE);background:var(--amber-soft)">
        <span class="ico" style="background:var(--amber-bg)">${icon('card', 20, '#9A3412')}</span>
        <span style="flex:1"><b style="display:block">${d.payments_to_verify} payment${d.payments_to_verify === 1 ? '' : 's'} to confirm</b><span class="small muted">Screenshots already read and matched</span></span>${icon('chev', 18)}</a>` : ''}
      ${d.trial_enrollments ? `<a href="#/batches" class="card link-card" style="border-color:#C9D6F5;background:#F6F8FE">
        <span class="ico" style="background:var(--blue-bg)">${icon('family', 20, '#1E3A8A')}</span>
        <span style="flex:1"><b style="display:block">${d.trial_enrollments} trial request${d.trial_enrollments === 1 ? '' : 's'}</b><span class="small muted">Parents booked a trial. Approve to enroll.</span></span>${icon('chev', 18)}</a>` : ''}
      <a href="#/attendance" class="card link-card">
        <span class="ico" style="background:var(--mint-bg)">${icon('check', 20, '#1D6B47')}</span>
        <span style="flex:1"><b style="display:block">Mark attendance</b><span class="small muted">${d.todays_classes.length ? `${d.todays_classes.length} class${d.todays_classes.length > 1 ? 'es' : ''} today` : 'No classes today'}${d.sessions_needing_attendance ? ` · ${d.sessions_needing_attendance} past class(es) unmarked` : ''}</span></span>${icon('chev', 18)}</a>
      <button class="card link-card" id="announceAll">
        <span class="ico" style="background:var(--amber-bg)">${icon('mega', 20, '#9A3412')}</span>
        <span style="flex:1"><b style="display:block">Send an announcement</b><span class="small muted">Rain cancellation, holidays, events: parents get notified</span></span>${icon('chev', 18)}</button>
      <a href="#/reports" class="card link-card">
        <span class="ico" style="background:var(--blue-bg)">${icon('chart', 20, '#1E3A8A')}</span>
        <span style="flex:1"><b style="display:block">Revenue and attendance reports</b><span class="small muted">Month by month, batch by batch</span></span>${icon('chev', 18)}</a>
      <a href="#/batches" class="card link-card">
        <span class="ico" style="background:var(--violet-bg)">${icon('plus', 20, '#5B3FA8')}</span>
        <span style="flex:1"><b style="display:block">Add a batch or student</b><span class="small muted">Set days, timings and fees; add students by parent's mobile</span></span>${icon('chev', 18)}</a>
    </div>
    <div class="pad" style="margin-top:16px"><div class="hero">
      <span class="cap">Your assistant says</span>
      <div style="font-weight:600">“Which parents haven't paid?”</div>
      <div class="dim" style="line-height:1.5">${esc(unpaid.answer)}</div>
      <div class="chips"><a class="btn mint sm" href="#/ask">Ask something else</a></div>
    </div></div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelector('#announceAll').onclick = () => announceSheet(null);
  app.querySelector('#myReviews').onclick = async () => { const me = await api('/coaches/me'); rateSheet(me.id, d.coach); };
}

// ---------- batches
async function coachBatches() {
  const [{ comms, acts }, batches, me] = await Promise.all([coachContext(), api('/batches'), api('/coaches/me')]);
  const commName = Object.fromEntries(comms.map((c) => [c.community_id, c.name]));
  const own = batches.filter((b) => b.coach_id === me.id);
  const trialCounts = await Promise.all(own.map((b) => api(`/batches/${b.id}/students`).then((s) => s.filter((x) => x.status === 'trial').length)));
  S.cache.trials = trialCounts.reduce((a, b) => a + b, 0);
  app.innerHTML = `<div class="screen">
    ${header('Batches', 'Your classes')}
    <div class="pad" style="display:flex;gap:8px"><button class="btn" style="flex:2" id="newBatch">${icon('plus', 18, '#fff')} New batch</button>
      <button class="btn ghost" style="flex:1" id="mySoc">${icon('pin', 18)} Societies</button></div>
    <div class="pad chips" style="margin-top:10px">${comms.map((c) => `<span class="pill ${c.approval_status === 'approved' ? 'g' : 'a'}">${esc(c.name)}${c.approval_status === 'approved' ? '' : ' · pending'}</span>`).join('')}</div>
    <div class="pad stack" style="margin-top:14px">${own.map((b, i) => {
      const a = acts[b.activity_id] || {};
      return `<a class="card link-card" href="#/batches/${b.id}" style="align-items:flex-start">
        ${actAvatar(a.name, a.category)}
        <span style="flex:1;min-width:0"><b style="display:block">${esc(b.name)}</b>
          <span class="small muted">${esc(a.name || '')} · ${days(b.days_of_week)}${b.start_time ? ' · ' + ampm(b.start_time) : ''}</span>
          <span class="chips" style="margin-top:8px">
            <span class="pill n">${esc(commName[b.community_id] || '')}</span>
            <span class="pill g">${b.enrolled_count}${b.capacity ? '/' + b.capacity : ''} students</span>
            ${trialCounts[i] ? `<span class="pill b">${trialCounts[i]} trial request${trialCounts[i] > 1 ? 's' : ''}</span>` : ''}
          </span></span>${icon('chev', 18)}</a>`;
    }).join('') || '<div class="card empty-card"><b>No batches yet</b><span class="small muted">Create your first batch to start taking students.</span></div>'}</div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelector('#newBatch').onclick = () => newBatchSheet(comms);
  app.querySelector('#mySoc').onclick = () => coachSocietySheet();
}

async function coachSocietySheet(city) {
  const [all, mine] = await Promise.all([api('/auth/communities'), api('/coaches/me/communities')]);
  S.cache.coachComms = mine;
  const status = Object.fromEntries(mine.map((c) => [c.community_id, c.approval_status]));
  city = city || (mine[0] && mine[0].city) || citiesOf(all)[0];
  const list = all.filter((c) => c.city === city).sort((a, b) => (status[b.id] ? 1 : 0) - (status[a.id] ? 1 : 0) || a.name.localeCompare(b.name));
  sheet(`${sheetHead('My societies', 'Run classes in more societies. Each society admin approves you before your batches go live there.')}
    ${cityToggle(citiesOf(all), city)}
    <div class="stack">${list.map((c) => `
      <div class="card row" style="padding:12px 14px">
        <div class="row" style="gap:12px;justify-content:flex-start"><span class="ico" style="background:var(--mint-bg)">${icon('pin', 20, '#1D6B47')}</span>
          <div><b>${esc(c.name)}</b><div class="xs muted">${esc(c.city)}</div></div></div>
        ${status[c.id] === 'approved' ? '<span class="pill g">Approved</span>' : status[c.id] ? '<span class="pill a">Pending</span>'
          : `<button class="btn sm ghost" data-req="${c.id}">Request</button>`}
      </div>`).join('')}</div>`, (el, close) => {
    el.querySelectorAll('[data-city]').forEach((b) => b.onclick = () => { close(); coachSocietySheet(b.dataset.city); });
    el.querySelectorAll('[data-req]').forEach((b) => b.onclick = async () => {
      try {
        const r = await api(`/coaches/me/communities/${b.dataset.req}`, { method: 'POST' });
        toast(`Request sent to ${r.name}. You'll be notified once approved.`);
        S.cache.coachComms = null; close(); route();
      } catch (e) { toast(e.message); }
    });
  });
}

function newBatchSheet(comms) {
  const approved = comms.filter((c) => c.approval_status === 'approved');
  const sel = new Set();
  sheet(`${sheetHead('New batch', 'Parents in the society will see it in Find classes.')}
    <form id="batchForm" class="stack">
      <label class="field">Society
        <select name="community_id" required>${citiesOf(approved).map((city) => `<optgroup label="${esc(city)}">${approved.filter((c) => c.city === city).map((c) => `<option value="${c.community_id}">${esc(c.name)}</option>`).join('')}</optgroup>`).join('')}</select></label>
      <button type="button" class="chip" id="moreSoc" style="align-self:flex-start;margin-top:-4px">${icon('plus', 16)}Run classes in another society</button>
      <div class="fields2">
        <label class="field">Activity<input name="activity_name" list="actList" required placeholder="Football"></label>
        <label class="field">Level<input name="level" placeholder="Beginner"></label>
      </div>
      <datalist id="actList">${(S.cache.activities || []).map((a) => `<option value="${esc(a.name)}">`).join('')}</datalist>
      <label class="field">Batch name<input name="name" required placeholder="e.g. Juniors (6-9)"></label>
      <div class="field">Days<div class="daypick">${DAYS.map((d, i) => `<button type="button" data-day="${i}" aria-pressed="false">${d}</button>`).join('')}</div></div>
      <div class="fields2">
        <label class="field">Starts<input name="start_time" type="time" value="17:00" required></label>
        <label class="field">Ends<input name="end_time" type="time" value="18:00" required></label>
      </div>
      <div class="fields2">
        <label class="field">Ages from<input name="min_age" type="number" min="2" max="18" placeholder="6"></label>
        <label class="field">to<input name="max_age" type="number" min="2" max="18" placeholder="9"></label>
      </div>
      <div class="fields2">
        <label class="field">Capacity<input name="capacity" type="number" min="1" value="12"></label>
        <label class="field">Venue<input name="venue" placeholder="Clubhouse"></label>
      </div>
      <div class="field">Fee<div class="toggle"><button type="button" class="on" data-ft="monthly">Monthly</button><button type="button" data-ft="package">Class pack</button></div></div>
      <div class="fields2">
        <label class="field">Amount (₹)<input name="amount" type="number" min="1" required placeholder="2000"></label>
        <label class="field" id="packField" style="visibility:hidden">Classes in pack<input name="classes" type="number" min="1" value="12"></label>
      </div>
      <button class="btn full">Create batch</button>
      <div class="xs muted" style="text-align:center">We'll schedule the next 4 weeks of classes for you.</div>
    </form>`, (el, close) => {
    let ft = 'monthly';
    el.querySelector('#moreSoc').onclick = () => { close(); coachSocietySheet(); };
    el.querySelectorAll('[data-day]').forEach((b) => b.onclick = () => {
      const d = +b.dataset.day; sel.has(d) ? sel.delete(d) : sel.add(d);
      b.classList.toggle('on', sel.has(d)); b.setAttribute('aria-pressed', sel.has(d));
    });
    el.querySelectorAll('[data-ft]').forEach((b) => b.onclick = () => {
      ft = b.dataset.ft; el.querySelectorAll('[data-ft]').forEach((x) => x.classList.toggle('on', x === b));
      el.querySelector('#packField').style.visibility = ft === 'package' ? 'visible' : 'hidden';
    });
    el.querySelector('#batchForm').onsubmit = async (e) => {
      e.preventDefault();
      if (!sel.size) return toast('Pick at least one day');
      const f = Object.fromEntries(new FormData(e.target));
      try {
        const plan = await api('/coaches/me/fee-plans', { json: { name: ft === 'package' ? `${f.classes}-class pack` : 'Monthly', plan_type: ft, amount: Number(f.amount), classes_included: ft === 'package' ? Number(f.classes) : null } });
        const b = await api('/batches', { json: {
          name: f.name, activity_name: f.activity_name, community_id: f.community_id, default_fee_plan_id: plan.id, level: f.level || null,
          days_of_week: [...sel].sort(), start_time: f.start_time, end_time: f.end_time, min_age: f.min_age ? +f.min_age : null,
          max_age: f.max_age ? +f.max_age : null, capacity: f.capacity ? +f.capacity : null, venue: f.venue || null } });
        await api('/classes/generate', { json: { batch_id: b.id, from_date: iso(new Date()), to_date: iso(addDays(27)) } });
        S.cache.activities = null;
        close(); toast('Batch created and classes scheduled'); location.hash = `#/batches/${b.id}`;
      } catch (err) { toast(err.message); }
    };
  });
}

async function coachBatch(id) {
  const [{ comms, acts }, batches, students] = await Promise.all([coachContext(), api('/batches'), api(`/batches/${id}/students`)]);
  const b = batches.find((x) => x.id === id);
  if (!b) { location.hash = '#/batches'; return; }
  const a = acts[b.activity_id] || {};
  const comm = (comms.find((c) => c.community_id === b.community_id) || {}).name;
  const order = { trial: 0, active: 1, paused: 2, ended: 3 };
  const list = [...students].sort((x, y) => order[x.status] - order[y.status] || x.name.localeCompare(y.name));
  app.innerHTML = `<div class="screen">
    ${header(`${esc(a.name || '')} · ${esc(comm || '')}`, esc(b.name), { back: '#/batches' })}
    <div class="pad"><div class="card" style="padding:6px 16px">
      <div class="kv"><span>Schedule</span><b>${days(b.days_of_week)}${b.start_time ? ' · ' + ampm(b.start_time) + '–' + ampm(b.end_time) : ''}</b></div>
      ${b.venue ? `<div class="kv"><span>Venue</span><b>${esc(b.venue)}</b></div>` : ''}
      ${b.min_age || b.max_age ? `<div class="kv"><span>Ages</span><b>${b.min_age || ''}–${b.max_age || ''}</b></div>` : ''}
      <div class="kv"><span>Students</span><b>${b.enrolled_count}${b.capacity ? ' of ' + b.capacity : ''}</b></div>
    </div></div>
    <div class="pad" style="margin-top:10px;display:flex;gap:8px">
      <button class="btn" style="flex:1" id="inviteBatch">${icon('wa', 18, '#fff')} Invite parents</button>
      <button class="btn ghost" style="flex:1" id="announceBatch">${icon('mega', 18)} Announce</button></div>
    <div class="section"><h2>Students</h2><button class="btn sm" id="addStu">${icon('plus', 16, '#fff')} Add student</button></div>
    <div class="pad"><div class="card" style="padding:2px 14px">${list.map((s) => `
      <div class="stu" style="${s.status === 'ended' ? 'opacity:.55' : ''}">
        <span class="av">${initials(s.name)}</span>
        <span style="flex:1;min-width:0"><b class="small" style="display:block">${esc(s.name)}${s.status === 'trial' ? ' <span class="pill b">Trial request</span>' : ''}</b>
          <span class="xs muted">${esc(s.parents.map((p) => p.name + (p.phone ? ' · ' + p.phone : '')).join(', ') || 'No parent linked')}</span></span>
        ${s.parents[0] && s.parents[0].phone ? contactIcons(s.parents[0].phone, s.parents[0].name) : ''}
        ${s.status === 'trial' ? `<span class="chips" style="flex-wrap:nowrap"><button class="btn sm ghost" data-decline="${s.enrollment_id}" aria-label="Decline ${esc(s.name)}">${X_ICON}</button><button class="btn sm" data-approve="${s.enrollment_id}">Approve</button></span>`
          : s.status === 'active' ? `<button class="btn sm ghost" data-fee="${s.enrollment_id}" data-name="${esc(s.name)}">Fee</button>`
          : `<span class="pill n">${s.status}</span>`}
      </div>`).join('') || '<div class="empty">No students yet. Add your first one.</div>'}</div></div>
    <div class="section"><h2>Upcoming classes</h2><div class="chips"><button class="btn sm ghost" id="extraCls">${icon('plus', 16)} Extra class</button></div></div>
    <div class="pad"><div class="card" style="padding:2px 14px" id="schedBox"><div class="empty">Loading…</div></div>
      <button class="btn ghost full" id="moreWeeks" style="margin-top:10px">${icon('cal', 18)} Schedule 4 more weeks</button></div>
  </div>${tabs()}`;
  app.querySelector('#addStu').onclick = () => addStudentSheet(b);
  app.querySelector('#announceBatch').onclick = () => announceSheet(b.id);
  app.querySelector('#inviteBatch').onclick = async () => {
    const inv = await api(`/batches/${b.id}/invite`, { method: 'POST' });
    const url = location.origin + location.pathname + '#/join/' + inv.code;
    const msg = `Join ${b.name} (${a.name || 'class'}) on Activity Hub: see the schedule, attendance and fees, and pay by UPI. Tap to join: ${url}`;
    sheet(`${sheetHead('Invite parents', 'Share this link in your WhatsApp group. Parents who tap it sign up and are added to this batch directly.')}
      <div class="card row" style="gap:8px"><code class="small" style="word-break:break-all">${esc(url)}</code></div>
      <div style="display:flex;gap:8px"><a class="btn" style="flex:1" target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent(msg)}">${icon('wa', 18, '#fff')} Share on WhatsApp</a>
        <button class="btn ghost" style="flex:1" id="copyInv">Copy link</button></div>`, (el) => {
      el.querySelector('#copyInv').onclick = () => navigator.clipboard.writeText(url).then(() => toast('Link copied'));
    });
  };
  loadBatchSchedule(b);
  const setStatus = async (eid, status, msg) => {
    try { await api(`/batches/${b.id}/enrollments/${eid}?status=${status}`, { method: 'PATCH' }); toast(msg); coachBatch(id); } catch (e) { toast(e.message); }
  };
  bindHeader();
  app.querySelectorAll('[data-approve]').forEach((x) => x.onclick = () => setStatus(x.dataset.approve, 'active', 'Enrolled. The parent can now see the class.'));
  app.querySelectorAll('[data-decline]').forEach((x) => x.onclick = () => setStatus(x.dataset.decline, 'ended', 'Trial declined'));
  app.querySelectorAll('[data-fee]').forEach((x) => x.onclick = async () => {
    const month = new Date().toLocaleDateString('en-IN', { month: 'long', year: 'numeric' });
    try {
      const inv = await api('/invoices', { json: { enrollment_id: x.dataset.fee, description: `${month} fee`, due_date: iso(addDays(7)) } });
      toast(`${inr(inv.amount)} fee request sent for ${first(x.dataset.name)}`);
    } catch (e) { toast(e.message); }
  });
}

function addStudentSheet(b) {
  sheet(`${sheetHead('Add a student', `To ${esc(b.name)}. If the parent isn't on Activity Hub yet, they can sign up later with this mobile or email and everything will be there.`)}
    <form id="stuForm" class="stack">
      <label class="field">Child's full name<input name="child_name" required></label>
      <label class="field">Parent's name<input name="parent_name" required></label>
      <div class="fields2">
        <label class="field">Parent's mobile<input name="parent_phone" inputmode="tel" placeholder="98xxxxxxxx"></label>
        <label class="field">or email<input name="parent_email" type="email"></label>
      </div>
      <div class="field">Status<div class="toggle"><button type="button" class="on" data-st="active">Enrolled</button><button type="button" data-st="trial">Trial</button></div></div>
      <button class="btn full">Add student</button>
    </form>`, (el, close) => {
    let st = 'active';
    el.querySelectorAll('[data-st]').forEach((x) => x.onclick = () => { st = x.dataset.st; el.querySelectorAll('[data-st]').forEach((y) => y.classList.toggle('on', y === x)); });
    el.querySelector('#stuForm').onsubmit = async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(e.target));
      if (!f.parent_phone && !f.parent_email) return toast("Add the parent's mobile or email");
      try {
        const r = await api(`/batches/${b.id}/students`, { json: { ...f, parent_phone: f.parent_phone || null, parent_email: f.parent_email || null, status: st } });
        close(); toast(r.message); coachBatch(b.id);
      } catch (err) { toast(err.message); }
    };
  });
}

// ---------- attendance
async function coachAttendance() {
  const today = new Date();
  const from = new Date(today); from.setDate(from.getDate() - 10);
  const [sessions, batches, me] = await Promise.all([api(`/classes?from_date=${iso(from)}&to_date=${iso(today)}`), api('/batches'), api('/coaches/me')]);
  const bname = Object.fromEntries(batches.filter((b) => b.coach_id === me.id).map((b) => [b.id, b.name]));
  const list = sessions.filter((s) => s.status !== 'cancelled' && bname[s.batch_id]).sort((a, b) => (b.session_date + (b.start_time || '')).localeCompare(a.session_date + (a.start_time || '')));
  if (!list.length) {
    app.innerHTML = `<div class="screen">${header('Attendance', 'No recent classes')}<div class="pad"><div class="card empty">No classes in the last 10 days.</div></div></div>${tabs()}`;
    return bindHeader();
  }
  const sel = list.find((s) => s.id === S.cache.session) || list.find((s) => s.status === 'scheduled') || list[0];
  S.cache.session = sel.id;
  const [students, existing] = await Promise.all([api(`/batches/${sel.batch_id}/students`), api(`/classes/${sel.id}/attendance`)]);
  const active = students.filter((s) => ['active', 'trial'].includes(s.status));
  const marks = S.cache.marks && S.cache.marksFor === sel.id ? S.cache.marks
    : Object.fromEntries(active.map((s) => [s.enrollment_id, (existing.find((a) => a.enrollment_id === s.enrollment_id) || {}).status || null]));
  S.cache.marks = marks; S.cache.marksFor = sel.id;
  const count = (st) => Object.values(marks).filter((v) => v === st).length;
  const unmarked = Object.values(marks).filter((v) => !v).length;
  const informed = Object.fromEntries(existing.filter((a) => (a.remark || '').startsWith('Parent')).map((a) => [a.enrollment_id, a.remark.replace(/^Parent:?\s*/, '') || 'informed']));

  app.innerHTML = `<div class="screen">
    ${header('Attendance', esc(bname[sel.batch_id]))}
    <div class="pad stack">
      <label class="field">Class
        <select id="sessSel">${list.map((s) => `<option value="${s.id}" ${s.id === sel.id ? 'selected' : ''}>${fmtDay(s.session_date)}${s.start_time ? ' ' + ampm(s.start_time) : ''} · ${esc(bname[s.batch_id])}${s.status === 'conducted' ? ' (marked)' : ''}</option>`).join('')}</select>
      </label>
      <button class="btn full" id="allP">${icon('check', 20, '#fff')} Mark everyone present</button>
      <div class="small muted" style="text-align:center">Then tap only the exceptions. Parents are notified automatically.</div>
      <div style="display:flex;gap:8px">
        <div style="flex:1;background:var(--mint-bg);border-radius:14px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('present')}</b><div class="xs" style="color:var(--green);font-weight:600">Present</div></div>
        <div style="flex:1;background:var(--red-bg);border-radius:14px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('absent')}</b><div class="xs" style="color:var(--red);font-weight:600">Absent</div></div>
        <div style="flex:1;background:var(--blue-bg);border-radius:14px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('excused')}</b><div class="xs" style="color:var(--blue);font-weight:600">Excused</div></div>
      </div>
      <div class="card" style="padding:4px 14px">
        <div class="row xs muted" style="padding:10px 0 6px"><span>${active.length} students</span><span>Present · Absent · Excused</span></div>
        ${active.map((s) => `<div class="stu"><span class="av">${initials(s.name)}</span>
          <span style="flex:1;min-width:0"><b class="small" style="display:block">${esc(s.name)}</b><span class="xs ${informed[s.enrollment_id] ? '' : 'muted'}" style="${informed[s.enrollment_id] ? 'color:var(--blue);font-weight:600' : ''}">${informed[s.enrollment_id] ? 'Parent informed: ' + esc(informed[s.enrollment_id]) : s.status === 'trial' ? 'Trial class' : esc(s.parents.map((p) => p.name).join(', '))}</span></span>
          <div class="seg" role="group" aria-label="Attendance for ${esc(s.name)}">${[['present', 'P', 'p'], ['absent', 'A', 'a'], ['excused', 'E', 'e']].map(([st, l, c]) =>
            `<button data-e="${s.enrollment_id}" data-st="${st}" class="${marks[s.enrollment_id] === st ? c : ''}" aria-pressed="${marks[s.enrollment_id] === st}" aria-label="${st}">${l}</button>`).join('')}</div>
        </div>`).join('') || '<div class="empty">No students enrolled.</div>'}
      </div>
      <div class="card small" style="color:var(--soft);line-height:1.5"><b style="color:var(--ink)">Fair to parents:</b> absent uses a class from a package, excused doesn't, and classes you cancel are never charged.</div>
      <button class="btn darkb full" id="saveAtt" ${unmarked || !active.length ? 'disabled' : ''}>${unmarked ? `${unmarked} student(s) not marked yet` : `Save attendance (${active.length})`}</button>
    </div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelector('#sessSel').onchange = (e) => { S.cache.session = e.target.value; S.cache.marks = null; coachAttendance(); };
  app.querySelector('#allP').onclick = () => { active.forEach((s) => { if (!informed[s.enrollment_id]) marks[s.enrollment_id] = 'present'; }); coachAttendance(); };
  app.querySelectorAll('[data-e]').forEach((b) => b.onclick = () => { marks[b.dataset.e] = b.dataset.st; coachAttendance(); });
  app.querySelector('#saveAtt').onclick = async () => {
    try {
      await api(`/classes/${sel.id}/attendance`, { json: { records: Object.entries(marks).map(([enrollment_id, status]) => ({ enrollment_id, status })) } });
      S.cache.marks = null;
      toast(`Saved. ${active.length} parents notified.`);
      coachAttendance();
    } catch (e) { toast(e.message); }
  };
}

// ---------- payments
async function coachPayments() {
  const [reported, all] = await Promise.all([api('/payments?status=reported'), api('/payments?status=verified')]);
  S.cache.toVerify = reported.length;
  app.innerHTML = `<div class="screen">
    ${header('Payments', 'To confirm')}
    <div class="pad small muted">Check your bank or UPI app, then confirm. Parents get a receipt instantly.</div>
    <div class="pad stack" style="margin-top:12px">${reported.map((p) => `
      <div class="card stack" style="border-color:#CFE7DA" data-pay="${p.id}">
        <div class="row" style="align-items:flex-start"><div><b>${esc(p.payer_name || 'Parent')}</b><div class="small muted">reported ${fmtDate(p.paid_on)} · ${esc(p.method.toUpperCase())}</div></div>
          <b class="num" style="font-size:22px">${inr(p.amount)}</b></div>
        <div class="shot" data-ev="${p.evidence_ids[0] || ''}"></div>
        <div>
          ${p.reference ? `<div class="kv"><span>UTR</span><b>${esc(p.reference)}</b></div>` : ''}
          ${p.allocations.map((a) => `<div class="kv"><span>For</span><b>${esc(a.description)} · ${inr(a.amount)}</b></div>`).join('') || '<div class="kv"><span>For</span><b class="warn">Not matched to a fee</b></div>'}
        </div>
        <div style="display:flex;gap:8px"><button class="btn danger" style="flex:1" data-reject="${p.id}">Not received</button><button class="btn" style="flex:2" data-ok="${p.id}">Confirm received</button></div>
      </div>`).join('') || '<div class="card row"><b>All caught up</b><span class="pill g">Nothing to confirm</span></div>'}</div>
    <div class="section"><h2>Unpaid fees</h2><b class="warn" id="unpaidTotal"></b></div>
    <div class="pad stack" id="unpaidBox"><div class="card empty">Loading…</div></div>
    <div class="section"><h2>Recently confirmed</h2></div>
    <div class="pad stack">${all.slice(0, 6).map((p) => `<div class="card row"><div><b class="small">${esc(p.payer_name || 'Cash / manual')}</b><div class="xs muted">${fmtDate(p.paid_on)} · ${esc(p.receipt_number)}</div></div><b>${inr(p.amount)}</b></div>`).join('') || '<div class="card empty">None yet.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();
  api('/invoices?open_only=true').then((inv) => {
    const box = document.getElementById('unpaidBox'); if (!box) return;
    const open = inv.filter((i) => Number(i.balance) > Number(i.pending_verification)).sort((a, b) => a.due_date.localeCompare(b.due_date));
    document.getElementById('unpaidTotal').textContent = open.length ? inr(open.reduce((s2, i) => s2 + Number(i.balance), 0)) : '';
    box.innerHTML = open.map((i) => `<div class="card stack">
      <div class="row"><div><b class="small">${esc(i.child_name)}</b><div class="xs muted">${esc(i.description)} · due ${fmtDate(i.due_date)}${i.parent_name ? ' · ' + esc(i.parent_name) : ''}</div></div>
        <div style="text-align:right"><b>${inr(i.balance)}</b><div>${i.is_overdue ? '<span class="pill r">Overdue</span>' : '<span class="pill a">Due</span>'}</div></div></div>
      ${contact(i.parent_phone, i.parent_name, `Hi ${first(i.parent_name)}, a gentle reminder that ${inr(i.balance)} for ${first(i.child_name)}'s ${i.description} is due on ${fmtDate(i.due_date)}. You can pay by UPI and upload the screenshot in Activity Hub. Thank you!`)}
    </div>`).join('') || '<div class="card row"><b>Everyone has paid</b><span class="pill g">All clear</span></div>';
  });
  app.querySelectorAll('.shot[data-ev]').forEach(async (el) => {
    if (!el.dataset.ev) return;
    try {
      const res = await api(`/payments/evidence/${el.dataset.ev}/file`, { raw: true });
      if (res.ok) el.innerHTML = `<img class="thumb" alt="Parent's screenshot" src="${URL.createObjectURL(await res.blob())}">`;
    } catch (e) { /* text-only evidence has no image */ }
  });
  app.querySelectorAll('[data-ok]').forEach((b) => b.onclick = async () => {
    b.disabled = true;
    try {
      const r = await api(`/payments/${b.dataset.ok}/verify`, { json: { approve: true } });
      toast(`Confirmed. Receipt ${r.receipt_number} sent to the parent.`);
      coachPayments();
    } catch (e) { toast(e.message); b.disabled = false; }
  });
  app.querySelectorAll('[data-reject]').forEach((b) => b.onclick = async () => {
    const card = b.closest('[data-pay]');
    if (!card.querySelector('.reason')) {
      card.insertAdjacentHTML('beforeend', '<label class="field reason">Reason (sent to the parent)<input value="Not received in my account"></label>');
      b.textContent = 'Send rejection';
      return;
    }
    try {
      await api(`/payments/${b.dataset.reject}/verify`, { json: { approve: false, rejection_reason: card.querySelector('.reason input').value } });
      toast('Parent notified');
      coachPayments();
    } catch (e) { toast(e.message); }
  });
}

// ================================================================== more PARENT screens
async function parentSchedule() {
  const [rows, kids] = await Promise.all([api('/family/schedule?days=14'), api('/children')]);
  const f = kids.some((k) => k.id === S.cache.schedKid) ? S.cache.schedKid : kids.some((k) => k.id === S.cache.childFilter) ? S.cache.childFilter : 'all';
  const shown = rows.filter((r) => f === 'all' || r.child_id === f);
  const byDay = {};
  shown.forEach((r) => { (byDay[r.date] = byDay[r.date] || []).push(r); });
  app.innerHTML = `<div class="screen">
    ${header('Next 14 days', 'Class schedule', { back: '#/home' })}
    <div class="pad"><div class="chips scroll">${[['all', 'Everyone'], ...kids.map((k) => [k.id, first(k.full_name)])].map(([id, l]) => `<button class="chip ${f === id ? 'on' : ''}" data-sk="${id}">${esc(l)}</button>`).join('')}</div></div>
    <div class="pad stack" style="margin-top:12px">${Object.entries(byDay).map(([d, list]) => `
      <div><div class="daylabel">${fmtDay(d)}${d === iso(new Date()) ? ' · Today' : ''}</div>
      <div class="card" style="padding:2px 14px">${list.map((r) => `<div class="stu" style="${r.status === 'cancelled' ? 'opacity:.6' : ''}">
        ${actAvatar(r.activity)}
        <span style="flex:1;min-width:0"><b class="small" style="display:block;${r.status === 'cancelled' ? 'text-decoration:line-through' : ''}">${esc(first(r.child))} · ${esc(r.activity)}</b>
          <span class="xs muted">${r.start_time ? ampm(r.start_time) + (r.end_time ? '–' + ampm(r.end_time) : '') : ''}${r.venue ? ' · ' + esc(r.venue) : ''} · ${esc(r.coach)}</span>
          ${r.status === 'cancelled' ? `<span class="xs" style="display:block;color:var(--red)">Cancelled${r.cancellation_reason ? ': ' + esc(r.cancellation_reason) : ''} · not charged</span>` : ''}</span>
        ${r.is_makeup ? '<span class="pill b">Make-up</span>' : ''}
        ${r.status === 'scheduled' ? (r.absence ? `<span style="text-align:right"><span class="pill a">Coach informed</span><button class="linkbtn xs" style="display:block;margin-top:4px" data-undo="${r.session_id}" data-kid="${r.child_id}">Undo</button></span>`
          : `<button class="btn sm ghost" data-absent="${r.session_id}" data-kid="${r.child_id}" data-name="${esc(first(r.child))}" data-what="${esc(r.activity)} · ${fmtDay(r.date)}">Won't attend</button>`) : ''}</div>`).join('')}</div></div>`).join('') || '<div class="card empty">No classes in the next 14 days.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelectorAll('[data-sk]').forEach((b) => b.onclick = () => { S.cache.schedKid = b.dataset.sk; parentSchedule(); });
  app.querySelectorAll('[data-undo]').forEach((b) => b.onclick = async () => {
    await api(`/children/${b.dataset.kid}/absence/${b.dataset.undo}`, { method: 'DELETE' }); toast('Coach told the child will attend'); parentSchedule();
  });
  app.querySelectorAll('[data-absent]').forEach((b) => b.onclick = () => sheet(`${sheetHead(`${esc(b.dataset.name)} won't attend`, esc(b.dataset.what))}
    <div class="chips">${['Unwell', 'Travelling', 'School event', 'Exams'].map((r) => `<button type="button" class="chip" data-reason="${r}">${r}</button>`).join('')}</div>
    <label class="field">Reason (optional)<input id="absReason" placeholder="Shown to the coach"></label>
    <div class="small muted">The coach is notified. Informed absences are not counted against your package.</div>
    <button class="btn full" id="absGo">Tell the coach</button>`, (el, close) => {
    el.querySelectorAll('[data-reason]').forEach((x) => x.onclick = () => { el.querySelector('#absReason').value = x.dataset.reason; });
    el.querySelector('#absGo').onclick = async () => {
      try { await api(`/children/${b.dataset.kid}/absence`, { json: { session_id: b.dataset.absent, reason: el.querySelector('#absReason').value || null } }); close(); toast('Coach informed'); parentSchedule(); }
      catch (e) { toast(e.message); }
    };
  }));
}

async function childPage(id) {
  const tab = S.cache.childTab || 'attendance';
  const now = new Date();
  const ym = S.cache.reportMonth || [now.getFullYear(), now.getMonth() + 1];
  const [child, att, prog] = await Promise.all([api(`/children/${id}`), api(`/children/${id}/attendance`), api(`/children/${id}/progress`)]);
  const sessions = att.filter((r) => !r.summary && r.session_status !== 'scheduled').reverse();
  const sums = att.filter((r) => r.summary);
  let body = '';
  if (tab === 'attendance') {
    body = `<div class="grid2">${sums.map((x) => `<div class="card stat t${x.activity.length % 4 + 1}"><div class="row"><b>${esc(x.activity)}</b>${actAvatar(x.activity)}</div>
        <div class="num" style="margin-top:6px">${x.attendance_pct ?? '–'}${x.attendance_pct != null ? '%' : ''}</div>
        <div class="lbl">${x.present} present · ${x.absent} absent · ${x.excused} excused · ${x.cancelled} cancelled</div></div>`).join('')}</div>
      <div class="card" style="padding:2px 14px;margin-top:12px">${sessions.slice(0, 40).map((r) => {
        const st = r.session_status === 'cancelled' ? ['n', 'Cancelled'] : { present: ['g', 'Present'], absent: ['r', 'Absent'], excused: ['b', 'Excused'] }[r.attendance] || ['a', 'Not marked'];
        return `<div class="stu"><span style="flex:1"><b class="small">${fmtDay(r.date)}</b><span class="xs muted" style="display:block">${esc(r.activity)}${r.cancellation_reason ? ' · ' + esc(r.cancellation_reason) : ''}</span></span>
          <span class="pill ${st[0]}">${st[1]}</span>${r.attendance_id && r.attendance !== 'present' && r.session_status !== 'cancelled' ? `<button class="linkbtn xs" data-fix="${r.attendance_id}">Wrong?</button>` : ''}</div>`;
      }).join('') || '<div class="empty">No classes yet.</div>'}</div>`;
  } else if (tab === 'progress') {
    body = prog.length ? `<div class="stack">${prog.slice().reverse().map((p) => `<div class="card stack">
        <div class="row"><b>${esc(p.activity)}${p.level_name ? ' · ' + esc(p.level_name) : ''}</b><span class="xs muted">${fmtDate(p.assessed_on)}</span></div>
        ${p.score != null ? `<div class="bar"><i style="width:${p.score}%"></i></div><div class="xs muted">Assessment score ${p.score}/100</div>` : ''}
        ${p.skills_achieved.length ? `<div class="chips">${p.skills_achieved.map((x) => `<span class="pill g">✓ ${esc(x)}</span>`).join('')}</div>` : ''}
        ${p.skills_pending.length ? `<div class="chips">${p.skills_pending.map((x) => `<span class="pill n">${esc(x)}</span>`).join('')}</div>` : ''}
        ${p.coach_comment ? `<div class="small" style="color:var(--soft)">“${esc(p.coach_comment)}”</div>` : ''}
        ${p.next_assessment_on ? `<div class="xs muted">Next assessment ${fmtDate(p.next_assessment_on)}</div>` : ''}</div>`).join('')}</div>`
      : '<div class="card empty">No assessments yet. Coaches add levels and skills here.</div>';
  } else {
    body = '<div class="card empty" id="reportBox">Preparing the summary…</div>';
  }
  app.innerHTML = `<div class="screen">
    ${header('Child profile', esc(child.full_name), { back: '#/home' })}
    <div class="pad"><div class="toggle">${[['attendance', 'Attendance'], ['progress', 'Progress'], ['report', 'Monthly summary']].map(([k, l]) => `<button class="${tab === k ? 'on' : ''}" data-ctab="${k}">${l}</button>`).join('')}</div></div>
    <div class="pad" style="margin-top:14px">${body}</div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelectorAll('[data-ctab]').forEach((b) => b.onclick = () => { S.cache.childTab = b.dataset.ctab; childPage(id); });
  app.querySelectorAll('[data-fix]').forEach((b) => b.onclick = () => correctionSheet(b.dataset.fix, () => childPage(id)));
  if (tab === 'report') {
    const r = await api(`/children/${id}/reports/monthly?year=${ym[0]}&month=${ym[1]}`);
    const box = document.getElementById('reportBox');
    box.className = 'stack';
    box.innerHTML = `<div class="row"><button class="iconbtn" id="prevM" aria-label="Previous month">${icon('back', 18)}</button><b>${esc(r.month)}</b>
        <button class="iconbtn" id="nextM" aria-label="Next month" ${ym[0] === now.getFullYear() && ym[1] === now.getMonth() + 1 ? 'disabled' : ''}>${icon('chev', 18)}</button></div>
      <div class="hero"><span class="cap">AI summary</span><div style="line-height:1.55">${esc(r.narrative)}</div></div>
      <div class="grid2">
        <div class="card stat t1"><div class="num">${r.totals.present}</div><div class="lbl">Classes attended</div></div>
        <div class="card stat t2"><div class="num">${r.totals.participation_pct ?? '–'}${r.totals.participation_pct != null ? '%' : ''}</div><div class="lbl">Participation</div></div>
        <div class="card stat t3"><div class="num">${r.totals.missed}</div><div class="lbl">Missed</div></div>
        <div class="card stat t4"><div class="num">${inr(r.paid_this_month)}</div><div class="lbl">Paid this month</div></div>
      </div>
      ${r.activities.map((a) => `<div class="card"><div class="row"><b>${esc(a.activity)}</b><span class="small">${a.attended}/${a.conducted} attended</span></div>
        ${a.skills_achieved.length ? `<div class="small" style="margin-top:6px">New skills: ${esc(a.skills_achieved.join(', '))}</div>` : ''}
        ${a.current_level ? `<div class="xs muted">Level: ${esc(a.current_level)}</div>` : ''}</div>`).join('')}
      <div class="xs muted">Every number comes from attendance and payment records.</div>`;
    const shift = (d) => { let [y, m] = ym; m += d; if (m < 1) { m = 12; y--; } if (m > 12) { m = 1; y++; } S.cache.reportMonth = [y, m]; childPage(id); };
    box.querySelector('#prevM').onclick = () => shift(-1);
    box.querySelector('#nextM').onclick = () => shift(1);
  }
}

function correctionSheet(attendanceId, after) {
  sheet(`${sheetHead('Report a wrong attendance mark', 'The coach reviews it. Every change is recorded.')}
    <div class="toggle">${[['present', 'Was present'], ['excused', 'Informed absence']].map(([k, l], i) => `<button type="button" data-req="${k}" class="${i ? '' : 'on'}">${l}</button>`).join('')}</div>
    <label class="field">What happened?<input id="corrReason" placeholder="e.g. I dropped him at 5 pm" required></label>
    <button class="btn full" id="corrSend">Send to coach</button>`, (el, close) => {
    let st = 'present';
    el.querySelectorAll('[data-req]').forEach((b) => b.onclick = () => { st = b.dataset.req; el.querySelectorAll('[data-req]').forEach((x) => x.classList.toggle('on', x === b)); });
    el.querySelector('#corrSend').onclick = async () => {
      const reason = el.querySelector('#corrReason').value.trim();
      if (reason.length < 3) return toast('Add a short reason');
      try { await api(`/attendance/${attendanceId}/corrections`, { json: { requested_status: st, reason } }); close(); toast('Sent to the coach'); after && after(); }
      catch (e) { toast(e.message); }
    };
  });
}

async function parentProfile() {
  const [kids, soc] = await Promise.all([api('/children'), myCommunities()]);
  app.innerHTML = `<div class="screen">
    ${header('Family profile', esc(S.me.full_name))}
    <div class="pad stack">
      <form class="card stack" id="meForm">
        <b>Your details</b>
        <label class="field">Name<input name="full_name" value="${esc(S.me.full_name)}" required></label>
        <div class="fields2"><label class="field">Mobile<input name="phone" value="${esc(S.me.phone || '')}" inputmode="tel"></label>
        <label class="field">Email<input value="${esc(S.me.email || '')}" placeholder="Not added" disabled></label></div>
        <button class="btn sm" style="align-self:flex-start">Save</button>
      </form>
      <div class="card stack">
        <div class="row"><b>Children</b><button class="btn sm ghost" id="addKidP">${icon('plus', 16)} Add</button></div>
        ${kids.map((k) => `<div class="stu"><span class="av">${initials(k.full_name)}</span>
          <a href="#/child/${k.id}" style="flex:1;color:inherit;text-decoration:none"><b class="small" style="display:block">${esc(k.full_name)}</b><span class="xs muted">${k.school_grade ? 'Grade ' + esc(k.school_grade) : ''}${k.date_of_birth ? ' · born ' + fmtDate(k.date_of_birth) : ''}</span></a>
          <button class="btn sm ghost" data-guard="${k.id}" data-name="${esc(first(k.full_name))}">+ Guardian</button></div>`).join('') || '<div class="small muted">No children added yet.</div>'}
      </div>

      <div class="card stack">
        <div class="row"><b>Your societies</b><button class="btn sm ghost" id="socP">${icon('pin', 16)} Manage</button></div>
        <div class="chips">${soc.mine.map((c) => `<span class="pill ${c.id === S.cache.society ? 'g' : 'n'}">${esc(c.name)} · ${esc(c.city || '')}</span>`).join('')}</div>
      </div>
      <a class="card link-card" href="#/settings"><span class="avatar" style="background:var(--line2);color:var(--ink)">${GEAR}</span><span style="flex:1"><b style="display:block">Settings</b><span class="small muted">WhatsApp reminders, language, theme, help</span></span>${icon('chev', 18)}</a>
      <button class="btn danger full" id="signOut">${icon('out', 18)} Sign out</button>
    </div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelector('#meForm').onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    try { S.me = await api('/auth/me', { method: 'PATCH', json: { full_name: f.full_name, phone: f.phone || null } }); toast('Saved'); parentProfile(); } catch (err) { toast(err.message); }
  };
  app.querySelector('#addKidP').onclick = () => addChildSheet(parentProfile);
  app.querySelector('#socP').onclick = () => societySheet(parentProfile);
  app.querySelector('#signOut').onclick = logout;
  app.querySelectorAll('[data-guard]').forEach((b) => b.onclick = () => sheet(`${sheetHead(`Add a guardian for ${b.dataset.name}`, 'They must already have an Activity Hub account. They will see classes, attendance and fees.')}
    <label class="field">Their email<input id="gEmail" type="email" required></label>
    <label class="field">Relationship<input id="gRel" value="parent"></label>
    <button class="btn full" id="gSave">Add guardian</button>`, (el, close) => {
    el.querySelector('#gSave').onclick = async () => {
      try { await api(`/children/${b.dataset.guard}/guardians`, { json: { email: el.querySelector('#gEmail').value, relationship_label: el.querySelector('#gRel').value || 'guardian' } }); close(); toast('Guardian added'); }
      catch (e) { toast(e.message); }
    };
  }));
}

// ================================================================== invite link (public)
async function joinPage(code) {
  let info;
  try { info = await fetch(`${API}/invites/${code}`).then((r) => (r.ok ? r.json() : Promise.reject(new Error('This invite link is not valid any more.')))); }
  catch (e) { app.innerHTML = `<div class="login">${loginHero('Invite not found', esc(e.message))}<div class="login-body"><a class="btn" href="#/">Go to Activity Hub</a></div></div>`; return; }
  const card = `<div class="card stack">
    <div class="row" style="justify-content:flex-start;gap:12px">${actAvatar(info.activity, info.category)}
      <div style="flex:1"><b>${esc(info.activity)}</b> <span class="muted">· ${esc(info.batch)}</span><div class="small muted">${esc(info.coach)}</div>
      ${info.rating ? stars(info.rating, info.rating_count) : ''}</div>
      ${info.fee ? `<div style="text-align:right"><b>${inr(info.fee)}</b><div class="xs muted">${info.fee_type === 'package' ? `${info.classes_included} classes` : 'per month'}</div></div>` : ''}</div>
    <div class="chips"><span class="pill n">${days(info.days_of_week)}${info.start_time ? ' · ' + ampm(info.start_time) : ''}</span>
      ${info.venue ? `<span class="pill n">${esc(info.venue)}</span>` : ''}<span class="pill n">${esc(info.community)}, ${esc(info.city || '')}</span>
      ${info.min_age || info.max_age ? `<span class="pill n">Ages ${info.min_age || ''}–${info.max_age || ''}</span>` : ''}</div></div>`;
  if (!S.token) {
    localStorage.setItem('aah_invite', code);
    localStorage.setItem('aah_invite_comm', info.community_id);
    app.innerHTML = `<div class="login">${loginHero(`${esc(info.coach)} invited you`, 'Join to see the schedule, attendance and fees, and pay by UPI.')}
      <div class="login-body">${card}
        <button class="btn full" id="joinSignup">Continue with my mobile number</button>
        </div></div>`;
    app.querySelector('#joinSignup').onclick = () => renderLogin('parent');
    return;
  }
  if (!S.me) { S.me = await api('/auth/me'); }
  S.mode = 'parent'; app.dataset.mode = 'parent'; document.body.dataset.mode = 'parent';
  localStorage.setItem('aah_role', 'parent');
  const kids = await api('/children');
  app.innerHTML = `<div class="screen">
    ${header(`Invite from ${esc(info.coach)}`, 'Join this class', { back: '#/home' })}
    <div class="pad stack">${card}
      <div class="small muted" style="font-weight:500">Who is joining?</div>
      ${kids.map((k) => `<button class="persona" data-kid="${k.id}"><span class="avatar">${initials(k.full_name)}</span><b style="flex:1">${esc(k.full_name)}</b>${icon('chev', 18)}</button>`).join('')}
      <button class="btn ghost full" id="joinAddKid">${icon('plus', 18)} Add a child</button>
    </div></div>${tabs()}`;
  bindHeader();
  app.querySelector('#joinAddKid').onclick = () => addChildSheet(() => joinPage(code));
  app.querySelectorAll('[data-kid]').forEach((b) => b.onclick = async () => {
    try {
      await api(`/invites/${code}/join`, { json: { child_id: b.dataset.kid } });
      localStorage.setItem('aah_society', info.community_id);
      toast(`Joined ${info.batch}`); location.hash = '#/home';
    } catch (e) { toast(e.message); }
  });
}

// ================================================================== WhatsApp preview + settings
async function whatsappCard(boxId) {
  const box = document.getElementById(boxId);
  if (!box) return;
  const msgs = await api('/me/whatsapp?limit=8');
  box.innerHTML = `<div class="row"><b>WhatsApp reminders</b>
      <label class="switch"><input type="checkbox" id="waToggle" ${S.me.whatsapp_opt_in ? 'checked' : ''}><span></span><span class="sr">WhatsApp reminders</span></label></div>
    <div class="xs muted">Class today, fee due, cancellations and announcements on ${esc(S.me.phone || 'your mobile')}.</div>
    ${msgs.length ? `<div class="wa-chat">${msgs.map((m) => `<div class="wa-bubble ${m.status === 'skipped' ? 'skipped' : ''}">${esc(m.body)}<span class="wa-meta">${fmtDate(m.created_at.slice(0, 10))} · ${m.status === 'sent' ? '✓✓' : esc(m.status)}</span></div>`).join('')}</div>
      <div class="xs muted">Demo mode: messages are kept in the app, not sent to WhatsApp.</div>` : '<div class="xs muted">No WhatsApp messages yet.</div>'}`;
  box.querySelector('#waToggle').onchange = async (e) => {
    S.me = await api('/auth/me', { method: 'PATCH', json: { whatsapp_opt_in: e.target.checked } });
    toast(e.target.checked ? 'WhatsApp reminders on' : 'WhatsApp reminders off');
  };
}

// ================================================================== more COACH screens
async function announceSheet(batchId) {
  const me = await api('/coaches/me');
  const batches = (await api('/batches')).filter((b) => b.coach_id === me.id);
  sheet(`${sheetHead('Send an announcement', 'Every parent in the chosen batch gets a notification.')}
    <label class="field">To<select id="anBatch"><option value="">All my batches</option>${batches.map((b) => `<option value="${b.id}" ${b.id === batchId ? 'selected' : ''}>${esc(b.name)}</option>`).join('')}</select></label>
    <div class="chips">${['No class today due to rain', 'Holiday on Friday', 'Tournament this Sunday'].map((t) => `<button type="button" class="chip" data-tpl="${esc(t)}">${esc(t)}</button>`).join('')}</div>
    <label class="field">Title<input id="anTitle" required maxlength="160"></label>
    <label class="field">Message<textarea id="anBody" rows="4" required></textarea></label>
    <button class="btn full" id="anSend">${icon('send', 18, '#fff')} Send</button>`, (el, close) => {
    el.querySelectorAll('[data-tpl]').forEach((b) => b.onclick = () => { el.querySelector('#anTitle').value = b.dataset.tpl; el.querySelector('#anBody').focus(); });
    el.querySelector('#anSend').onclick = async () => {
      const title = el.querySelector('#anTitle').value.trim(), body = el.querySelector('#anBody').value.trim();
      if (!title || !body) return toast('Add a title and message');
      try { await api('/announcements', { json: { batch_id: el.querySelector('#anBatch').value || null, title, body } }); close(); toast('Sent to parents'); }
      catch (e) { toast(e.message); }
    };
  });
}

async function loadBatchSchedule(b) {
  const box = document.getElementById('schedBox');
  const list = await api(`/classes?batch_id=${b.id}&from_date=${iso(new Date())}&to_date=${iso(addDays(28))}`);
  if (!box) return;
  box.innerHTML = list.slice(0, 12).map((s) => `<div class="stu" style="${s.status === 'cancelled' ? 'opacity:.6' : ''}">
    <span style="flex:1"><b class="small" style="${s.status === 'cancelled' ? 'text-decoration:line-through' : ''}">${fmtDay(s.session_date)}</b>
      <span class="xs muted" style="display:block">${s.start_time ? ampm(s.start_time) : ''}${s.is_makeup ? ' · make-up' : ''}${s.cancellation_reason ? ' · ' + esc(s.cancellation_reason) : ''}</span></span>
    ${s.status === 'scheduled' ? `<button class="btn sm danger" data-cancel="${s.id}" data-day="${fmtDay(s.session_date)}">Cancel</button>` : `<span class="pill ${s.status === 'cancelled' ? 'r' : 'g'}">${s.status}</span>`}
  </div>`).join('') || '<div class="empty">No upcoming classes. Schedule some below.</div>';
  box.querySelectorAll('[data-cancel]').forEach((x) => x.onclick = () => sheet(`${sheetHead(`Cancel ${x.dataset.day}?`, "Parents are notified and it won't count against anyone's package.")}
    <div class="chips">${['Rain', 'Coach unwell', 'Facility unavailable', 'Holiday'].map((t) => `<button type="button" class="chip" data-r="${t}">${t}</button>`).join('')}</div>
    <label class="field">Reason<input id="cReason" placeholder="Shown to parents"></label>
    <button class="btn danger full" id="cGo">Cancel class</button>`, (el, close) => {
    el.querySelectorAll('[data-r]').forEach((r) => r.onclick = () => { el.querySelector('#cReason').value = r.dataset.r; });
    el.querySelector('#cGo').onclick = async () => {
      try { await api(`/classes/${x.dataset.cancel}`, { method: 'PATCH', json: { cancel: true, cancellation_reason: el.querySelector('#cReason').value || null } }); close(); toast('Cancelled. Parents notified.'); loadBatchSchedule(b); }
      catch (e) { toast(e.message); }
    };
  }));
  document.getElementById('moreWeeks').onclick = async () => {
    const last = list.length ? new Date(list[list.length - 1].session_date + 'T00:00:00') : new Date();
    const from = new Date(last); from.setDate(from.getDate() + 1);
    const to = new Date(from); to.setDate(to.getDate() + 27);
    try { const r = await api('/classes/generate', { json: { batch_id: b.id, from_date: iso(from), to_date: iso(to) } }); toast(`${r.length} classes scheduled`); loadBatchSchedule(b); }
    catch (e) { toast(e.message); }
  };
  document.getElementById('extraCls').onclick = () => sheet(`${sheetHead('Add an extra or make-up class', 'Parents in this batch are notified.')}
    <div class="fields2"><label class="field">Date<input id="xDate" type="date" min="${iso(new Date())}" value="${iso(addDays(1))}"></label>
    <label class="field">Starts<input id="xTime" type="time" value="${hhmm(b.start_time) || '17:00'}"></label></div>
    <label class="small" style="display:flex;gap:10px;align-items:center"><input type="checkbox" id="xMake" checked style="width:20px;height:20px"> Make-up for a cancelled class</label>
    <button class="btn full" id="xGo">Add class</button>`, (el, close) => {
    el.querySelector('#xGo').onclick = async () => {
      try { await api('/classes', { json: { batch_id: b.id, session_date: el.querySelector('#xDate').value, start_time: el.querySelector('#xTime').value, is_makeup: el.querySelector('#xMake').checked } }); close(); toast('Class added'); loadBatchSchedule(b); }
      catch (e) { toast(e.message); }
    };
  });
}

async function coachReports() {
  const r = await api('/coaches/me/reports');
  const max = Math.max(1, ...r.months.map((m) => Math.max(Number(m.received), Number(m.billed))));
  app.innerHTML = `<div class="screen">
    ${header('Reports', 'Revenue and attendance', { back: '#/home' })}
    <div class="pad stack">
      <div class="card stack">
        <div class="row"><b>Money received</b><span class="xs muted"><span class="key k1"></span>Received <span class="key k2"></span>Billed</span></div>
        <div class="bars">${r.months.map((m) => `<div class="barcol" title="${esc(m.month)}: received ${inr(m.received)}, billed ${inr(m.billed)}">
          <div class="barpair"><i class="b2" style="height:${Math.round(100 * Number(m.billed) / max)}%"></i><i class="b1" style="height:${Math.round(100 * Number(m.received) / max)}%"></i></div>
          <span class="xs">${esc(m.month.split(' ')[0])}</span><span class="xs muted">${Number(m.received) ? inr(m.received) : '–'}</span></div>`).join('')}</div>
      </div>
      <div class="grid2">
        <div class="card stat t4"><div class="num">${inr(r.months[r.months.length - 1].received)}</div><div class="lbl">Received this month</div></div>
        <div class="card stat t3"><div class="num warn">${inr(r.outstanding)}</div><div class="lbl">Outstanding</div></div>
      </div>
      <div class="card" style="padding:4px 14px">
        <div class="row xs muted" style="padding:10px 0 6px"><span>Attendance by batch</span><span>This month · Last month</span></div>
        ${r.batches.map((b) => `<div class="stu"><span style="flex:1"><b class="small" style="display:block">${esc(b.batch)}</b><span class="xs muted">${b.students} students · ${b.this_month.classes_held} classes held</span></span>
          <b>${b.this_month.attendance_pct ?? '–'}${b.this_month.attendance_pct != null ? '%' : ''}</b><span class="xs muted" style="width:44px;text-align:right">${b.last_month.attendance_pct ?? '–'}${b.last_month.attendance_pct != null ? '%' : ''}</span></div>`).join('') || '<div class="empty">No batches yet.</div>'}
      </div>
    </div>
  </div>${tabs()}`;
  bindHeader();
}

async function coachProfile() {
  const [p, comms] = await Promise.all([api('/coaches/me/full'), api('/coaches/me/communities')]);
  const ver = (k, label) => { const v = p[k]; const c = v === 'verified' ? 'g' : v === 'pending' ? 'a' : v === 'failed' ? 'r' : 'n'; return `<div class="kv"><span>${label}</span><span class="pill ${c}">${esc(v.replace('_', ' '))}</span></div>`; };
  app.innerHTML = `<div class="screen">
    ${header('Coach profile', esc(p.display_name))}
    <div class="pad stack">
      <form class="card stack" id="cpForm">
        <b>Public profile</b><span class="xs muted">Parents see this in Find classes.</span>
        <label class="field">Academy or business name<input name="display_name" value="${esc(p.display_name)}" required></label>
        <label class="field">About you<textarea name="bio" rows="3" placeholder="Coaching style, achievements…">${esc(p.bio || '')}</textarea></label>
        <div class="fields2"><label class="field">Years of experience<input name="experience_years" type="number" min="0" value="${p.experience_years ?? ''}"></label>
        <label class="field">Your mobile<input name="phone" value="${esc(S.me.phone || '')}" inputmode="tel"></label></div>
        <label class="field">Qualifications<input name="qualifications" value="${esc(p.qualifications || '')}" placeholder="e.g. AIFF D licence, first aid"></label>
        <b style="margin-top:6px">Payments</b><span class="xs muted">Used to match parents' UPI screenshots to you.</span>
        <label class="field">UPI ID<input name="upi_vpa" value="${esc(p.upi_vpa || '')}" placeholder="name@okaxis"></label>
        <label class="field">Name shown on UPI (comma separated)<input name="upi_payee_names" value="${esc(p.upi_payee_names.join(', '))}"></label>
        <button class="btn" style="align-self:flex-start">Save profile</button>
      </form>

      <div class="card"><b>Verification</b><div class="xs muted" style="margin:2px 0 6px">Done by your society admin. Each check is separate.</div>
        ${ver('identity_verification', 'Identity')}${ver('qualification_verification', 'Qualifications')}${ver('background_check', 'Background check')}</div>
      <div class="card stack"><div class="row"><b>Societies</b><a class="btn sm ghost" href="#/batches">Manage</a></div>
        <div class="chips">${comms.map((c) => `<span class="pill ${c.approval_status === 'approved' ? 'g' : 'a'}">${esc(c.name)}${c.approval_status === 'approved' ? '' : ' · pending'}</span>`).join('')}</div></div>
      <a class="card link-card" href="#/settings"><span class="avatar" style="background:var(--line2);color:var(--ink)">${GEAR}</span><span style="flex:1"><b style="display:block">Settings</b><span class="small muted">WhatsApp reminders, language, theme, help</span></span>${icon('chev', 18)}</a>
      <button class="btn danger full" id="signOut">${icon('out', 18)} Sign out</button>
    </div>
  </div>${tabs()}`;
  bindHeader();
  app.querySelector('#signOut').onclick = logout;
  app.querySelector('#cpForm').onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    try {
      await api('/coaches/me', { method: 'PATCH', json: { display_name: f.display_name, bio: f.bio || null, qualifications: f.qualifications || null,
        experience_years: f.experience_years ? +f.experience_years : null, upi_vpa: f.upi_vpa || null, upi_payee_names: f.upi_payee_names.split(',').map((x) => x.trim()).filter(Boolean) } });
      if ((f.phone || null) !== (S.me.phone || null)) S.me = await api('/auth/me', { method: 'PATCH', json: { phone: f.phone || null } });
      toast('Profile saved');
    } catch (err) { toast(err.message); }
  };
}

// ================================================================== SOCIETY ADMIN
async function adminContext() {
  if (!S.cache.adminComms) S.cache.adminComms = await api('/admin/communities');
  const comms = S.cache.adminComms;
  let cur = localStorage.getItem('aah_admin_soc');
  if (!comms.some((c) => c.id === cur)) cur = comms[0] ? comms[0].id : null;
  return { comms, cur: comms.find((c) => c.id === cur), platform: S.me.roles.includes('platform_admin') };
}

function adminHeader(ctx, title) {
  return header(ctx.cur ? `${ctx.cur.name} · ${ctx.cur.city || ''}` : 'No society', title, { society: ctx.comms.length > 1 });
}
function bindAdminHeader(ctx, again) {
  bindHeader();
  const s = document.getElementById('socBtn');
  if (s) s.onclick = () => {
    let city = ctx.cur ? ctx.cur.city : citiesOf(ctx.comms)[0];
    const draw = (el, close) => {
      el.querySelector('#admSocList').innerHTML = ctx.comms.filter((c) => c.city === city).map((c) => `<button class="persona" data-asoc="${c.id}">${icon('pin', 20)}<b style="flex:1">${esc(c.name)}</b>${ctx.cur && c.id === ctx.cur.id ? '<span class="pill g">Selected</span>' : ''}</button>`).join('');
      el.querySelectorAll('[data-asoc]').forEach((b) => b.onclick = () => { localStorage.setItem('aah_admin_soc', b.dataset.asoc); close(); again(); });
    };
    sheet(`${sheetHead('Choose society')}${cityToggle(citiesOf(ctx.comms), city)}<div class="stack" id="admSocList"></div>`, (el, close) => {
      draw(el, close);
      el.querySelectorAll('[data-city]').forEach((b) => b.onclick = () => { city = b.dataset.city; el.querySelectorAll('[data-city]').forEach((x) => x.classList.toggle('on', x === b)); draw(el, close); });
    });
  };
}

async function adminHome() {
  const ctx = await adminContext();
  if (!ctx.cur) { app.innerHTML = `<div class="screen">${header('Admin', 'No societies yet')}<div class="pad"><div class="card empty">Ask the Activity Hub team to link you to your society.</div></div></div>`; return bindHeader(); }
  const [ov, coaches] = await Promise.all([api(`/communities/${ctx.cur.id}/overview`), api(`/communities/${ctx.cur.id}/coaches`)]);
  const pending = coaches.filter((c) => c.status === 'pending');
  S.cache.pendingCoaches = pending.length;
  app.innerHTML = `<div class="screen">
    ${adminHeader(ctx, 'Society overview')}
    <div class="pad grid2" style="margin-top:6px">
      <a class="card stat t1" href="#/members" style="text-decoration:none;color:inherit"><div class="num">${ov.members}</div><div class="lbl">Residents on the app</div></a>
      <a class="card stat t2" href="#/coaches" style="text-decoration:none;color:inherit"><div class="num">${ov.coaches_approved}</div><div class="lbl">Approved coaches</div></a>
      <div class="card stat t4"><div class="num">${ov.batches}</div><div class="lbl">Active batches</div></div>
      <div class="card stat t3"><div class="num">${ov.children_enrolled}</div><div class="lbl">Children enrolled</div></div>
    </div>
    <div class="section"><h2>Coaches waiting for approval</h2></div>
    <div class="pad stack">${pending.map((c) => `<button class="card link-card" data-coach="${c.id}" style="border-color:var(--amber-line, #F1D3AE);background:var(--amber-soft)">
        <span class="avatar" style="background:var(--amber-bg);color:var(--amber)">${initials(c.display_name)}</span>
        <span style="flex:1"><b style="display:block">${esc(c.display_name)}</b><span class="small muted">${esc(c.name)}${c.phone ? ' · ' + esc(c.phone) : ''}</span></span>${icon('chev', 18)}</button>`).join('') || '<div class="card row"><b>No pending coaches</b><span class="pill g">All clear</span></div>'}</div>
    <div class="section"><h2>What runs here</h2><a class="small" href="#/activities" style="font-weight:600;text-decoration:none">Activities ›</a></div>
    <div class="pad"><div class="chips">${ov.activities.map((a) => `<span class="pill n">${esc(a.name)} · ${a.batches} batch${a.batches > 1 ? 'es' : ''}</span>`).join('') || '<span class="small muted">No batches yet.</span>'}</div></div>
    <div class="section"><h2>WhatsApp reminders</h2><button class="btn sm ghost" id="runRem">Run now</button></div>
    <div class="pad"><div class="card" style="padding:4px 14px" id="outbox"><div class="empty">Loading…</div></div>
      <div class="xs muted" style="margin-top:6px">Sent automatically every 15 minutes: class today, fee due tomorrow, overdue fees, cancellations, announcements. Demo mode keeps them here instead of sending.</div></div>
    ${ctx.platform ? `<div class="section"><h2>Platform</h2></div><div class="pad"><button class="btn ghost full" id="newSoc">${icon('plus', 18)} Add a society</button></div>` : ''}
  </div>${tabs()}`;
  bindAdminHeader(ctx, adminHome);
  const loadOutbox = async () => {
    const rows = await api(`/admin/outbox?community_id=${ctx.cur.id}&limit=8`);
    const box = document.getElementById('outbox'); if (!box) return;
    const label = { class_today: 'Class today', fee_due: 'Fee due', fee_overdue: 'Overdue', class_cancelled: 'Cancelled', announcement: 'Announcement', absence: 'Absence' };
    box.innerHTML = rows.map((m) => `<div class="stu"><span style="flex:1;min-width:0"><b class="small">${esc(m.to)}</b> <span class="pill ${m.status === 'sent' ? 'g' : m.status === 'failed' ? 'r' : 'n'}">${esc(label[m.kind] || m.kind)} · ${esc(m.status)}</span>
      <span class="xs muted" style="display:block;margin-top:4px">${esc(m.body.slice(0, 120))}${m.body.length > 120 ? '…' : ''}</span></span></div>`).join('') || '<div class="empty">Nothing sent yet. Tap Run now.</div>';
  };
  loadOutbox();
  app.querySelector('#runRem').onclick = async () => { const r = await api('/admin/reminders/run', { method: 'POST' }); toast(`${r.sent} message(s) sent`); loadOutbox(); };
  app.querySelectorAll('[data-coach]').forEach((b) => b.onclick = () => coachApprovalSheet(ctx, coaches.find((c) => c.id === b.dataset.coach), adminHome));
  const ns = app.querySelector('#newSoc');
  if (ns) ns.onclick = () => sheet(`${sheetHead('Add a society', 'Residents and coaches can then choose it when they sign up.')}
    <label class="field">City<input id="sCity" list="cityList" required placeholder="Bengaluru"></label><datalist id="cityList">${citiesOf(ctx.comms).map((c) => `<option value="${esc(c)}">`).join('')}</datalist>
    <label class="field">Society name<input id="sName" required></label>
    <label class="field">Pincode<input id="sPin" inputmode="numeric"></label>
    <button class="btn full" id="sGo">Create society</button>`, (el, close) => {
    el.querySelector('#sGo').onclick = async () => {
      try { const c = await api('/communities', { json: { name: el.querySelector('#sName').value, city: el.querySelector('#sCity').value, pincode: el.querySelector('#sPin').value || null } });
        S.cache.adminComms = null; localStorage.setItem('aah_admin_soc', c.id); close(); toast('Society created'); adminHome(); }
      catch (e) { toast(e.message); }
    };
  });
}

function coachApprovalSheet(ctx, c, after) {
  const opts = (k) => `<select data-ver="${k}">${['not_started', 'pending', 'verified', 'failed'].map((v) => `<option value="${v}" ${c[k] === v ? 'selected' : ''}>${v.replace('_', ' ')}</option>`).join('')}</select>`;
  sheet(`${sheetHead(esc(c.display_name), `${esc(c.name)} · ${c.experience_years != null ? c.experience_years + ' yrs experience' : 'experience not given'}`)}
    ${contact(c.phone, c.name)}
    ${c.qualifications ? `<div class="small"><b>Qualifications:</b> ${esc(c.qualifications)}</div>` : ''}
    ${c.bio ? `<div class="small muted">${esc(c.bio)}</div>` : ''}
    <div class="card" style="padding:6px 14px"><div class="xs muted" style="padding-top:8px">Record each check separately. Approval alone does not mark anything as verified.</div>
      <div class="kv"><span>Identity</span>${opts('identity_verification')}</div>
      <div class="kv"><span>Qualifications</span>${opts('qualification_verification')}</div>
      <div class="kv"><span>Background check</span>${opts('background_check')}</div></div>
    <div style="display:flex;gap:8px"><button class="btn danger" style="flex:1" data-dec="rejected">Reject</button><button class="btn" style="flex:2" data-dec="approved">${c.status === 'approved' ? 'Save' : 'Approve coach'}</button></div>`, (el, close) => {
    el.querySelectorAll('[data-dec]').forEach((b) => b.onclick = async () => {
      const body = { approval_status: b.dataset.dec };
      el.querySelectorAll('[data-ver]').forEach((sel) => { body[sel.dataset.ver] = sel.value; });
      try { await api(`/communities/${ctx.cur.id}/coaches/${c.id}/approval`, { json: body }); close(); toast(b.dataset.dec === 'approved' ? `${c.display_name} approved` : 'Coach rejected'); after(); }
      catch (e) { toast(e.message); }
    });
  });
}

async function adminCoaches() {
  const ctx = await adminContext();
  const coaches = await api(`/communities/${ctx.cur.id}/coaches`);
  const pill = (v) => v === 'verified' ? 'g' : v === 'failed' ? 'r' : v === 'pending' ? 'a' : 'n';
  app.innerHTML = `<div class="screen">
    ${adminHeader(ctx, 'Coaches')}
    <div class="pad"><button class="btn full" id="addCoach">${icon('plus', 18, '#fff')} Add a coach to this society</button></div>
    <div class="pad stack" style="margin-top:12px">${coaches.map((c) => `<button class="card link-card" data-coach="${c.id}" style="align-items:flex-start">
      <span class="avatar">${initials(c.display_name)}</span>
      <span style="flex:1;min-width:0"><b style="display:block">${esc(c.display_name)}</b><span class="small muted">${esc(c.name)} · ${c.batches} batch${c.batches === 1 ? '' : 'es'}</span>
        <span class="chips" style="margin-top:8px"><span class="pill ${c.status === 'approved' ? 'g' : c.status === 'pending' ? 'a' : 'r'}">${c.status}</span>
          <span class="pill ${pill(c.identity_verification)}">ID</span><span class="pill ${pill(c.qualification_verification)}">Qualif.</span><span class="pill ${pill(c.background_check)}">Background</span></span></span>${icon('chev', 18)}</button>`).join('') || '<div class="card empty">No coaches yet.</div>'}</div>
  </div>${tabs()}`;
  bindAdminHeader(ctx, adminCoaches);
  app.querySelectorAll('[data-coach]').forEach((b) => b.onclick = () => coachApprovalSheet(ctx, coaches.find((c) => c.id === b.dataset.coach), adminCoaches));
  app.querySelector('#addCoach').onclick = () => memberSheet(ctx, 'coach', adminCoaches);
}

function memberSheet(ctx, role, after) {
  sheet(`${sheetHead(role === 'coach' ? 'Add a coach' : 'Add a resident', role === 'coach' ? 'For coaches already on Activity Hub. They are approved for this society straight away.' : `They'll be linked to ${esc(ctx.cur.name)}. If they're not on the app yet, they can sign up later with this mobile or email.`)}
    <label class="field">Name<input id="mName" placeholder="Needed if they're new"></label>
    <div class="fields2"><label class="field">Mobile<input id="mPhone" inputmode="tel"></label><label class="field">Email<input id="mEmail" type="email"></label></div>
    ${role === 'coach' ? '' : `<div class="fields2"><label class="field">Flat / unit<input id="mUnit" placeholder="B-1204"></label>
      <label class="field">Role<select id="mRole"><option value="parent">Parent</option><option value="coach">Coach</option><option value="community_admin">Society admin</option></select></label></div>`}
    <button class="btn full" id="mGo">Add</button>`, (el, close) => {
    el.querySelector('#mGo').onclick = async () => {
      const v = (id) => (el.querySelector(id) ? el.querySelector(id).value.trim() : '') || null;
      if (!v('#mPhone') && !v('#mEmail')) return toast('Add a mobile or email');
      try {
        const r = await api(`/communities/${ctx.cur.id}/members`, { json: { full_name: v('#mName'), phone: v('#mPhone'), email: v('#mEmail'), unit_number: v('#mUnit'), role: role === 'coach' ? 'coach' : v('#mRole') } });
        close(); toast(r.invited ? 'Added. They can sign up with this mobile or email.' : 'Added'); after();
      } catch (e) { toast(e.message); }
    };
  });
}

async function adminMembers() {
  const ctx = await adminContext();
  const members = await api(`/communities/${ctx.cur.id}/members`);
  const q = (S.cache.memberQ || '').toLowerCase();
  const shown = members.filter((m) => !q || `${m.full_name} ${m.phone || ''} ${m.unit_number || ''}`.toLowerCase().includes(q));
  const roleName = { parent: 'Parent', coach: 'Coach', community_admin: 'Admin', platform_admin: 'Platform' };
  app.innerHTML = `<div class="screen">
    ${adminHeader(ctx, 'Residents')}
    <div class="pad stack">
      <button class="btn full" id="addMem">${icon('plus', 18, '#fff')} Add resident</button>
      <label class="field"><span class="sr">Search</span><input id="memQ" placeholder="Search name, mobile or flat" value="${esc(S.cache.memberQ || '')}"></label>
      <div class="card" style="padding:2px 14px">${shown.map((m) => `<div class="stu"><span class="av">${initials(m.full_name)}</span>
        <span style="flex:1;min-width:0"><b class="small" style="display:block">${esc(m.full_name)}${m.invited ? ' <span class="pill a">Invited</span>' : ''}</b>
          <span class="xs muted">${m.unit_number ? esc(m.unit_number) + ' · ' : ''}${esc(m.phone || m.email || '')}${m.children ? ` · ${m.children} child${m.children > 1 ? 'ren' : ''}` : ''}</span>
          <span class="chips" style="margin-top:4px">${m.roles.map((r) => `<span class="pill ${r === 'coach' ? 'b' : r === 'parent' ? 'g' : 'n'}">${roleName[r] || r}</span>`).join('')}</span></span>
        ${m.phone ? `<a class="cbtn" href="tel:${esc(digits(m.phone))}" aria-label="Call ${esc(m.full_name)}">${icon('phone', 16)}</a>` : ''}</div>`).join('') || '<div class="empty">No residents found.</div>'}</div>
    </div>
  </div>${tabs()}`;
  bindAdminHeader(ctx, adminMembers);
  app.querySelector('#addMem').onclick = () => memberSheet(ctx, 'member', adminMembers);
  const inp = app.querySelector('#memQ');
  inp.oninput = () => { clearTimeout(S._mq); S._mq = setTimeout(() => { S.cache.memberQ = inp.value; adminMembers().then(() => { const i = app.querySelector('#memQ'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }); }, 250); };
}

async function adminActivities() {
  const ctx = await adminContext();
  const [acts, ov] = await Promise.all([api('/activities'), api(`/communities/${ctx.cur.id}/overview`)]);
  const counts = Object.fromEntries(ov.activities.map((a) => [a.name, a.batches]));
  app.innerHTML = `<div class="screen">
    ${adminHeader(ctx, 'Activities')}
    <div class="pad stack">
      <form class="card stack" id="actForm"><b>Add an activity</b>
        <div class="fields2"><label class="field">Name<input name="name" required placeholder="e.g. Skating"></label>
        <label class="field">Type<select name="category"><option value="sports">Sports</option><option value="arts">Arts</option><option value="music">Music</option><option value="mind">Mind</option></select></label></div>
        <button class="btn sm" style="align-self:flex-start">Add</button></form>
      <div class="card" style="padding:2px 14px">${acts.map((a) => `<div class="stu">${actAvatar(a.name, a.category)}<span style="flex:1"><b class="small" style="display:block">${esc(a.name)}</b><span class="xs muted">${esc(a.category)}</span></span>
        ${counts[a.name] ? `<span class="pill g">${counts[a.name]} here</span>` : '<span class="pill n">Not offered here</span>'}</div>`).join('')}</div>
      <div class="xs muted">Coaches can also add a new activity when they create a batch.</div>
    </div>
  </div>${tabs()}`;
  bindAdminHeader(ctx, adminActivities);
  app.querySelector('#actForm').onsubmit = async (e) => {
    e.preventDefault();
    const f = Object.fromEntries(new FormData(e.target));
    try { await api('/activities', { json: f }); toast('Activity added'); adminActivities(); } catch (err) { toast(err.message); }
  };
}


route();
