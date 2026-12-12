/* Apartment Activity Hub – demo web app (parent + coach).
   Plain JS, no build step. Talks to the FastAPI backend on the same origin. */

const API = '/api/v1';
const app = document.getElementById('app');
const S = { token: localStorage.getItem('aah_token'), me: null, mode: null, cache: {} };

// ------------------------------------------------------------------ helpers
const esc = (v) => String(v ?? '').replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const inr = (v) => '₹' + Number(v || 0).toLocaleString('en-IN', { maximumFractionDigits: 0 });
const fmtDate = (d) => d ? new Date(d + (d.length === 10 ? 'T00:00:00' : '')).toLocaleDateString('en-IN', { day: 'numeric', month: 'short' }) : '';
const fmtDay = (d) => new Date(d + 'T00:00:00').toLocaleDateString('en-IN', { weekday: 'short', day: 'numeric', month: 'short' });
const iso = (d) => d.toISOString().slice(0, 10);
const DAYS = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'];
const initials = (n) => (n || '?').split(' ').map((x) => x[0]).slice(0, 2).join('').toUpperCase();
const first = (n) => (n || '').split(' ')[0];

const ICON = {
  home: '<path d="M3 11 12 4l9 7"/><path d="M5 10v10h14V10"/>',
  card: '<rect x="2" y="6" width="20" height="13" rx="2"/><path d="M2 10h20M6 15h4"/>',
  chat: '<path d="M21 12a8 8 0 0 1-11.6 7.1L4 20l1-4.6A8 8 0 1 1 21 12Z"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.9 1.9 0 0 0 3.4 0"/>',
  check: '<path d="M9 11l3 3 8-8"/><path d="M20 12v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2h9"/>',
  up: '<path d="M12 16V4"/><path d="m6 10 6-6 6 6"/><path d="M4 20h16"/>',
  send: '<path d="M5 12h14"/><path d="m13 6 6 6-6 6"/>',
  out: '<path d="M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4"/><path d="M10 17l5-5-5-5M15 12H3"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  chev: '<path d="m9 6 6 6-6 6"/>',
  mega: '<path d="M3 11v2a1 1 0 0 0 1 1h2l5 4V6L6 10H4a1 1 0 0 0-1 1Z"/><path d="M15 9a4 4 0 0 1 0 6"/>',
};
const icon = (name, size = 22, color = 'currentColor') =>
  `<svg width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="${color}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICON[name]}</svg>`;

function toast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.classList.add('show');
  clearTimeout(toast._t);
  toast._t = setTimeout(() => t.classList.remove('show'), 3200);
}

async function api(path, opts = {}) {
  const headers = { ...(opts.headers || {}) };
  if (S.token) headers.Authorization = 'Bearer ' + S.token;
  if (opts.json !== undefined) { headers['Content-Type'] = 'application/json'; opts.body = JSON.stringify(opts.json); }
  const res = await fetch(API + path, { method: opts.method || (opts.body ? 'POST' : 'GET'), headers, body: opts.body });
  if (res.status === 401) { logout(); throw new Error('Please log in again'); }
  if (opts.raw) return res;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    const d = data.detail;
    throw new Error(Array.isArray(d) ? d.map((x) => x.msg).join('; ') : d || res.statusText);
  }
  return data;
}

const loading = () => { app.innerHTML = '<div class="loading"><div class="spinner" aria-label="Loading"></div></div>'; };
const fail = (e) => { app.innerHTML = `<div class="screen"><div class="empty">Something went wrong: ${esc(e.message)}</div></div>` + tabs(); };

// ------------------------------------------------------------------ routing
const PARENT_TABS = [['home', 'Home', 'home'], ['payments', 'Payments', 'card'], ['ask', 'Ask', 'chat'], ['updates', 'Updates', 'bell']];
const COACH_TABS = [['home', 'Home', 'home'], ['attendance', 'Attendance', 'check'], ['payments', 'Payments', 'card'], ['ask', 'Ask', 'chat']];

function tabs() {
  const list = S.mode === 'coach' ? COACH_TABS : PARENT_TABS;
  const cur = (location.hash.slice(2) || 'home').split('/')[0];
  return `<nav class="tabs" aria-label="Main">${list.map(([id, label, ic]) => {
    const badge = id === 'updates' && S.cache.unread ? `<span class="dot">${S.cache.unread}</span>`
      : id === 'payments' && S.mode === 'coach' && S.cache.toVerify ? `<span class="dot">${S.cache.toVerify}</span>` : '';
    return `<a href="#/${id}" class="${cur === id ? 'on' : ''}">${icon(ic)}${label}${badge}</a>`;
  }).join('')}</nav>`;
}

async function route() {
  if (!S.token) return renderLogin();
  if (!S.me) {
    try {
      S.me = await api('/auth/me');
      S.mode = S.me.roles.includes('coach') ? 'coach' : 'parent';
    } catch (e) { return renderLogin(); }
  }
  const page = (location.hash.slice(2) || 'home').split('/')[0];
  loading();
  try {
    if (S.mode === 'coach') {
      await ({ home: coachHome, attendance: coachAttendance, payments: coachPayments, ask: () => renderChat('coach') }[page] || coachHome)();
    } else {
      await ({ home: parentHome, payments: parentPayments, ask: () => renderChat('parent'), updates: parentUpdates }[page] || parentHome)();
    }
  } catch (e) { fail(e); }
  app.scrollTop = 0; window.scrollTo(0, 0);
}
window.addEventListener('hashchange', route);

function logout() {
  S.token = null; S.me = null; S.cache = {};
  localStorage.removeItem('aah_token');
  location.hash = '';
  renderLogin();
}

// ------------------------------------------------------------------ login
const PERSONAS = [
  ['puneet@demo.in', 'Puneet Sharma', 'Parent · Aarav (football, swimming) and Diya (dance)'],
  ['rahul@demo.in', 'Rahul Menon', 'Coach · Rahul Football Academy'],
  ['meera@demo.in', 'Meera Rao', 'Coach · Meera Swim School'],
  ['vikram@demo.in', 'Vikram Iyer', 'Parent · Kabir (football)'],
];

function renderLogin() {
  app.innerHTML = `
  <div class="login">
    <div class="brand"><span class="logo">A</span>Activity Hub</div>
    <div>
      <h1>Welcome to Prestige Lakeside</h1>
      <p class="muted small" style="margin:6px 0 0">Choose a demo account to continue.</p>
    </div>
    <div class="stack">
      ${PERSONAS.map(([email, name, role]) => `
        <button class="persona" data-email="${email}">
          <span class="avatar">${initials(name)}</span>
          <span style="flex:1"><b style="display:block">${name}</b><span class="xs muted">${role}</span></span>
          ${icon('chev', 18)}
        </button>`).join('')}
    </div>
    <details>
      <summary class="small muted" style="cursor:pointer">Sign in with email</summary>
      <form id="loginForm" class="stack" style="margin-top:12px">
        <label class="field">Email<input name="email" type="email" autocomplete="username" required></label>
        <label class="field">Password<input name="password" type="password" autocomplete="current-password" required></label>
        <button class="btn full">Sign in</button>
      </form>
    </details>
    <p class="xs muted" style="margin-top:auto">Demo accounts use the password <b>password123</b>.</p>
  </div>`;
  app.querySelectorAll('.persona').forEach((b) => b.onclick = () => login(b.dataset.email, 'password123'));
  app.querySelector('#loginForm').onsubmit = (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    login(f.get('email'), f.get('password'));
  };
}

async function login(email, password) {
  try {
    const r = await api('/auth/login', { json: { email, password } });
    S.token = r.access_token; S.me = null; S.cache = {};
    localStorage.setItem('aah_token', S.token);
    location.hash = '#/home';
    route();
  } catch (e) { toast(e.message.includes('Incorrect') ? 'Login failed. Run "python -m app.seed --reset" to load demo users.' : e.message); }
}

const header = (sub, title, extra = '') => `
  <div class="top">
    <div><div class="sub">${sub}</div><h1>${title}</h1></div>
    <div style="display:flex;gap:8px">${extra}<button class="iconbtn" id="logoutBtn" aria-label="Switch user" title="Switch user">${icon('out', 20)}</button></div>
  </div>`;
const bindHeader = () => { const b = document.getElementById('logoutBtn'); if (b) b.onclick = logout; };
const greet = () => { const h = new Date().getHours(); return h < 12 ? 'Good morning' : h < 17 ? 'Good afternoon' : 'Good evening'; };

// ================================================================== PARENT
async function parentHome() {
  const [d, notes] = await Promise.all([api('/family/dashboard'), api('/notifications?unread_only=true')]);
  S.cache.dash = d; S.cache.unread = notes.length;
  const filter = S.cache.childFilter || 'all';
  const next = d.next_due;
  const acts = d.children.flatMap((c) => c.activities.map((a) => ({ ...a, child: c.name, childId: c.id })))
    .filter((a) => filter === 'all' || a.childId === filter);

  app.innerHTML = `<div class="screen">
    ${header('Prestige Lakeside', `${greet()}, ${esc(first(S.me.full_name))}`)}
    <div class="pad grid2" style="margin-top:10px">
      <div class="card"><div class="num">${d.totals.attended_this_month}</div><div class="lbl">Classes attended this month</div></div>
      <div class="card"><div class="num">${d.totals.remaining}</div><div class="lbl">Classes remaining</div></div>
      <div class="card"><div class="num ${Number(d.totals.pending_amount) ? 'warn' : ''}">${inr(d.totals.pending_amount)}</div><div class="lbl">Pending payments</div></div>
      <div class="card"><div class="num">${d.totals.upcoming_7_days}</div><div class="lbl">Classes in the next 7 days</div></div>
    </div>
    ${next ? `<div class="pad" style="margin-top:14px"><div class="hero">
      <div class="row"><span class="cap">Next payment due</span><span class="xs" style="color:#F3C58A;font-weight:600">${next.is_overdue ? 'Overdue · ' : 'Due '}${fmtDate(next.due_date)}</span></div>
      <div><div class="big">${inr(next.balance)}</div><div class="dim">${esc(first(next.child_name))} · ${esc(next.activity)} · ${esc(next.description)}</div></div>
      <a class="btn mint full" href="#/payments">${icon('up', 18, '#0B1F15')} Upload UPI screenshot</a>
    </div></div>` : `<div class="pad" style="margin-top:14px"><div class="card row"><b>All fees are paid</b><span class="pill g">Up to date</span></div></div>`}
    <div class="section"><h2>Activities</h2>
      <div class="chips">${[['all', 'All'], ...d.children.map((c) => [c.id, first(c.name)])].map(([id, label]) =>
        `<button class="chip ${filter === id ? 'on' : ''}" data-child="${id}">${esc(label)}</button>`).join('')}</div>
    </div>
    <div class="pad stack">${acts.map(activityCard).join('') || '<div class="empty">No activities yet.</div>'}</div>
    ${d.upcoming_classes.length ? `<div class="section"><h2>Coming up</h2></div>
    <div class="pad"><div class="card" style="padding:4px 16px">${d.upcoming_classes.slice(0, 4).map((u) => `
      <div class="kv"><span>${fmtDay(u.date)}${u.start_time ? ' · ' + u.start_time : ''}</span><b>${esc(first(u.child))} · ${esc(u.activity)}</b></div>`).join('')}</div></div>` : ''}
    ${d.announcements.length ? `<div class="section"><h2>From coaches</h2></div><div class="pad stack">${d.announcements.slice(0, 2).map((a) => `
      <div class="card" style="display:flex;gap:12px">
        <span class="ico" style="background:#FDF0DF;width:36px;height:36px">${icon('mega', 18, '#9A3412')}</span>
        <div><b class="small">${esc(a.title)}</b><div class="small" style="color:var(--soft);margin-top:2px">${esc(a.body)}</div></div>
      </div>`).join('')}</div>` : ''}
  </div>${tabs()}`;
  bindHeader();
  app.querySelectorAll('[data-child]').forEach((b) => b.onclick = () => { S.cache.childFilter = b.dataset.child; parentHome(); });
}

function activityCard(a) {
  const pkg = a.remaining_basis === 'package';
  const used = pkg ? a.completed : a.attended_this_month;
  const of = pkg ? a.of : (a.attended_this_month + a.missed_this_month) || 0;
  const pct = of ? Math.min(100, Math.round(100 * used / of)) : 0;
  const days = (a.days_of_week || []).map((i) => DAYS[i]).join(', ');
  return `<div class="card stack">
    <div class="row" style="align-items:flex-start">
      <div><b>${esc(a.activity)}</b> <span class="muted">· ${esc(first(a.child))}</span>
        <div class="small muted">${esc(a.coach)}${days ? ' · ' + days : ''}</div></div>
      <span class="pill ${pkg ? 'b' : 'g'}">${pkg ? 'Package' : 'Monthly'}</span>
    </div>
    <div class="row small"><span>${pkg ? `${used} of ${of} classes used` : `${a.attended_this_month} attended this month`}</span>
      <b>${pkg ? `${a.remaining} left` : a.missed_this_month ? `${a.missed_this_month} missed` : `${a.remaining} more this month`}</b></div>
    ${pkg || of ? `<div class="bar"><i style="width:${pct}%"></i></div>` : ''}
  </div>`;
}

// ---------- parent payments + screenshot upload
async function parentPayments() {
  const [invoices, payments, dash] = await Promise.all([api('/invoices'), api('/payments'), S.cache.dash ? S.cache.dash : api('/family/dashboard')]);
  S.cache.dash = dash;
  const pending = invoices.filter((i) => Number(i.balance) > 0 && i.status !== 'void').sort((a, b) => a.due_date.localeCompare(b.due_date));
  app.innerHTML = `<div class="screen">
    ${header('Payments', 'Fees and receipts')}
    <div class="pad" style="margin-top:10px">
      <div class="drop" id="drop">
        <span class="ico" style="background:var(--mint-bg)">${icon('up', 20, '#1F6F4A')}</span>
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
        <div><b class="small">${esc(first(i.child_name))} · ${esc(i.activity)}</b><div class="small muted">${esc(i.description)} · due ${fmtDate(i.due_date)}</div>
        ${Number(i.pending_verification) ? `<div class="xs" style="color:var(--blue);margin-top:4px">${inr(i.pending_verification)} sent, waiting for coach</div>` : ''}</div>
        <div style="text-align:right"><b>${inr(i.balance)}</b><div style="margin-top:4px">${i.is_overdue ? '<span class="pill r">Overdue</span>' : '<span class="pill a">Due</span>'}</div></div>
      </div>`).join('') || '<div class="empty">Nothing pending.</div>'}</div>
    <div class="section"><h2>History</h2></div>
    <div class="pad stack">${payments.map(paymentRow).join('') || '<div class="empty">No payments yet.</div>'}</div>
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
}

function paymentRow(p) {
  const st = { verified: ['g', 'Confirmed'], reported: ['b', 'Waiting for coach'], rejected: ['r', 'Not confirmed'] }[p.status];
  return `<div class="card">
    <div class="row"><div><b class="small">${inr(p.amount)} · ${p.method.toUpperCase()}</b>
      <div class="small muted">${fmtDate(p.paid_on)}${p.allocations.length ? ' · ' + esc(p.allocations.map((a) => a.description).join(', ')) : ''}</div></div>
      <span class="pill ${st[0]}">${st[1]}</span></div>
    ${p.status === 'verified' ? `<button class="btn ghost full" style="margin-top:10px;min-height:40px" data-receipt="${p.id}">View receipt ${esc(p.receipt_number)}</button>` : ''}
    ${p.status === 'rejected' && p.rejection_reason ? `<div class="xs" style="color:var(--red);margin-top:6px">${esc(p.rejection_reason)}</div>` : ''}
  </div>`;
}

async function uploadEvidence(file, ocrText, fake) {
  const box = app.querySelector('#result');
  let preview = '';
  if (file) preview = `<img class="thumb" src="${URL.createObjectURL(file)}" alt="Your screenshot">`;
  else preview = `<div role="img" aria-label="Sample UPI screenshot" style="align-self:center;width:190px;border:1px solid var(--line);border-radius:16px;padding:16px 12px;display:flex;flex-direction:column;align-items:center;gap:6px;box-shadow:0 6px 18px rgba(22,32,27,.08)">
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
      ${created && r.payment.allocations.length ? `<div style="background:#F1F8F4;border:1px solid #CFE7DA;border-radius:12px;padding:12px">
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
  const bg = document.createElement('div');
  bg.className = 'modal-bg';
  bg.innerHTML = `<div class="sheet" role="dialog" aria-label="Receipt">
    <div style="display:flex;gap:10px;align-items:center;margin-bottom:12px">
      <span class="ico" style="background:var(--mint-bg)">${icon('check', 20, '#1F6F4A')}</span>
      <div><b>Payment confirmed</b><div class="small muted">by ${esc(r.coach_name)}</div></div></div>
    <div class="kv"><span>Receipt no.</span><b>${esc(r.receipt_number)}</b></div>
    <div class="kv"><span>Amount</span><b>${inr(r.amount)}</b></div>
    <div class="kv"><span>Paid on</span><b>${fmtDate(r.paid_on)} · ${esc(r.method.toUpperCase())}</b></div>
    ${r.reference ? `<div class="kv"><span>Reference</span><b>${esc(r.reference)}</b></div>` : ''}
    ${r.lines.map((l) => `<div class="kv"><span>Applied to</span><b>${esc(l.description)} · ${inr(l.amount)}</b></div>`).join('')}
    <div class="chips" style="margin-top:14px"><button class="btn ghost" id="printR">Print / save PDF</button><button class="btn" id="closeR">Close</button></div>
  </div>`;
  app.appendChild(bg);
  bg.onclick = (e) => { if (e.target === bg) bg.remove(); };
  bg.querySelector('#closeR').onclick = () => bg.remove();
  bg.querySelector('#printR').onclick = () => window.print();
}

async function parentUpdates() {
  const notes = await api('/notifications?limit=40');
  S.cache.unread = 0;
  const colors = { payment_verified: 'g', payment_rejected: 'r', class_cancelled: 'a', low_balance: 'a', invoice_issued: 'b', level_up: 'g' };
  app.innerHTML = `<div class="screen">
    ${header('Updates', 'Notifications')}
    <div class="pad stack" style="margin-top:10px">${notes.map((n) => `
      <div class="card" style="${n.is_read ? '' : 'border-color:#CFE7DA;background:#FBFDFB'}">
        <div class="row" style="align-items:flex-start"><b class="small">${esc(n.title)}</b><span class="pill ${colors[n.type] || 'n'}">${esc(n.type.replace(/_/g, ' '))}</span></div>
        ${n.body ? `<div class="small muted" style="margin-top:4px">${esc(n.body)}</div>` : ''}
      </div>`).join('') || '<div class="empty">No notifications yet.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();
  notes.filter((n) => !n.is_read).forEach((n) => api(`/notifications/${n.id}/read`, { method: 'POST' }).catch(() => {}));
}

// ================================================================== CHAT (both roles)
const SUGGEST = {
  parent: ['How many football classes did Aarav attend this month?', 'What payments are pending?', 'How many swimming classes are remaining?',
    'When is the next class?', 'How much did we spend in the last 3 months?', 'Which classes were cancelled this month?', 'Give me a monthly summary'],
  coach: ["Which parents haven't paid?", 'How many students attended this week?', 'Which students have missed three consecutive classes?',
    'How much revenue did I generate this month?', "Prepare tomorrow's attendance sheet", 'Draft a payment reminder for parents'],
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
S.chat = { parent: [], coach: [] };

function renderChat(role) {
  const msgs = S.chat[role];
  app.innerHTML = `<div class="screen">
    ${header(role === 'coach' ? 'Assistant' : 'Ask about your kids', 'Ask anything')}
    <div class="pad small muted">Answers come from your ${role === 'coach' ? 'batches, attendance and payment' : 'class and payment'} records.</div>
    <div class="chat" id="chat">${msgs.map(renderMsg).join('') || ''}</div>
    <div class="composer">
      <div class="chips">${SUGGEST[role].filter((q) => !msgs.some((m) => m.q === q)).slice(0, 3).map((q) => `<button class="chip" data-q="${esc(q)}">${esc(q)}</button>`).join('')}</div>
      <form id="askForm"><label for="q" style="position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0)">Your question</label>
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
    const c = document.getElementById('chat'); c.lastElementChild && c.lastElementChild.scrollIntoView({ block: 'end' });
  };
  app.querySelector('#askForm').onsubmit = (e) => { e.preventDefault(); ask(app.querySelector('#q').value); };
  app.querySelectorAll('[data-q]').forEach((b) => b.onclick = () => ask(b.dataset.q));
  const c = document.getElementById('chat'); c.lastElementChild && c.lastElementChild.scrollIntoView({ block: 'end' });
}

function renderMsg(m) {
  let out = `<div class="me">${esc(m.q)}</div>`;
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
    extra = r.data.drafts.map((d) => `<div class="draft"><div class="xs muted">To ${esc(d.to.join(', '))}</div>${esc(d.message)}</div>`).join('');
  }
  if (r.intent === 'attendance_sheet' && r.data.sessions) {
    extra = r.data.sessions.map((s) => `<div class="draft"><b>${esc(s.batch)} ${esc(s.start_time || '')}</b><div class="xs">${s.students.map((x) => esc(x.name)).join(', ')}</div></div>`).join('');
  }
  return out + `<div class="ai"><div>${esc(r.answer)}</div>${extra}${r.source ? `<div class="src">Source: ${esc(r.source.replace('tool:', '').replace(/_/g, ' '))} records</div>` : ''}</div>`;
}

// ================================================================== COACH
async function coachHome() {
  const [d, unpaid] = await Promise.all([api('/coaches/me/dashboard'), api('/ai/coach/query', { json: { question: "Which parents haven't paid?" } })]);
  S.cache.toVerify = d.payments_to_verify;
  app.innerHTML = `<div class="screen">
    ${header(esc(d.coach), `Hi ${esc(first(S.me.full_name))}`)}
    <div class="pad grid2" style="margin-top:10px">
      <div class="card"><div class="num">${d.total_students}</div><div class="lbl">Active students</div></div>
      <div class="card"><div class="num">${d.active_batches}</div><div class="lbl">Batches</div></div>
      <div class="card"><div class="num">${inr(d.revenue_this_month)}</div><div class="lbl">Confirmed this month</div></div>
      <div class="card"><div class="num ${Number(d.outstanding_dues) ? 'warn' : ''}">${inr(d.outstanding_dues)}</div><div class="lbl">Outstanding dues</div></div>
    </div>
    <div class="section"><h2>Needs your attention</h2></div>
    <div class="pad stack">
      <a href="#/payments" class="card link-card" style="${d.payments_to_verify ? 'border-color:#F1D3AE;background:var(--amber-soft)' : ''}">
        <span class="ico" style="background:var(--amber-bg)">${icon('card', 20, '#9A3412')}</span>
        <span style="flex:1"><b style="display:block">${d.payments_to_verify} payment${d.payments_to_verify === 1 ? '' : 's'} to confirm</b><span class="small muted">Screenshots already read and matched</span></span>${icon('chev', 18)}</a>
      <a href="#/attendance" class="card link-card">
        <span class="ico" style="background:var(--mint-bg)">${icon('check', 20, '#1F6F4A')}</span>
        <span style="flex:1"><b style="display:block">Mark attendance</b><span class="small muted">${d.todays_classes.length ? `${d.todays_classes.length} class${d.todays_classes.length > 1 ? 'es' : ''} today` : 'No classes today'}${d.sessions_needing_attendance ? ` · ${d.sessions_needing_attendance} past class(es) unmarked` : ''}</span></span>${icon('chev', 18)}</a>
    </div>
    <div class="pad" style="margin-top:16px"><div class="hero">
      <span class="cap">Your assistant says</span>
      <div style="font-weight:600">“Which parents haven't paid?”</div>
      <div class="dim" style="line-height:1.5">${esc(unpaid.answer)}</div>
      <div class="chips"><a class="btn mint" href="#/ask">Ask something else</a></div>
    </div></div>
  </div>${tabs()}`;
  bindHeader();
}

async function coachAttendance() {
  const today = new Date();
  const from = new Date(today); from.setDate(from.getDate() - 10);
  const [sessions, batches] = await Promise.all([api(`/classes?from_date=${iso(from)}&to_date=${iso(today)}`), api('/batches')]);
  const bname = Object.fromEntries(batches.map((b) => [b.id, b.name]));
  const list = sessions.filter((s) => s.status !== 'cancelled' && bname[s.batch_id]).sort((a, b) => (b.session_date + (b.start_time || '')).localeCompare(a.session_date + (a.start_time || '')));
  if (!list.length) {
    app.innerHTML = `<div class="screen">${header('Attendance', 'No recent classes')}<div class="empty">No classes in the last 10 days.</div></div>${tabs()}`;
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

  app.innerHTML = `<div class="screen">
    ${header('Attendance', esc(bname[sel.batch_id]))}
    <div class="pad stack" style="margin-top:6px">
      <label class="field">Class
        <select id="sessSel">${list.map((s) => `<option value="${s.id}" ${s.id === sel.id ? 'selected' : ''}>${fmtDay(s.session_date)}${s.start_time ? ' ' + s.start_time.slice(0, 5) : ''} · ${esc(bname[s.batch_id])}${s.status === 'conducted' ? ' (marked)' : ''}</option>`).join('')}</select>
      </label>
      <button class="btn full" id="allP">${icon('check', 20, '#fff')} Mark everyone present</button>
      <div class="small muted" style="text-align:center">Then tap only the exceptions. Parents are notified automatically.</div>
      <div style="display:flex;gap:8px">
        <div style="flex:1;background:var(--mint-bg);border-radius:12px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('present')}</b><div class="xs" style="color:var(--green);font-weight:600">Present</div></div>
        <div style="flex:1;background:var(--red-bg);border-radius:12px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('absent')}</b><div class="xs" style="color:var(--red);font-weight:600">Absent</div></div>
        <div style="flex:1;background:var(--blue-bg);border-radius:12px;padding:10px;text-align:center"><b class="num" style="font-size:20px">${count('excused')}</b><div class="xs" style="color:var(--blue);font-weight:600">Excused</div></div>
      </div>
      <div class="card" style="padding:4px 14px">
        <div class="row xs muted" style="padding:10px 0 6px"><span>${active.length} students</span><span>Present · Absent · Excused</span></div>
        ${active.map((s) => `<div class="stu"><span class="av">${initials(s.name)}</span>
          <span style="flex:1"><b class="small" style="display:block">${esc(s.name)}</b><span class="xs muted">${s.status === 'trial' ? 'Trial class' : esc(s.parents.map((p) => p.name).join(', '))}</span></span>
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
  app.querySelector('#allP').onclick = () => { active.forEach((s) => { marks[s.enrollment_id] = 'present'; }); coachAttendance(); };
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
    <div class="section"><h2>Recently confirmed</h2></div>
    <div class="pad stack">${all.slice(0, 6).map((p) => `<div class="card row"><div><b class="small">${esc(p.payer_name || 'Cash / manual')}</b><div class="xs muted">${fmtDate(p.paid_on)} · ${esc(p.receipt_number)}</div></div><b>${inr(p.amount)}</b></div>`).join('') || '<div class="empty">None yet.</div>'}</div>
  </div>${tabs()}`;
  bindHeader();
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

route();
