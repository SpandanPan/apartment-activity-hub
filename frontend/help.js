/* Help & FAQ. Questions per role; the "Email us" button pre-fills account details. */
const FAQ = {
  parent: [
    ['Getting started', 'How do I add my child?', 'Home → “Add child” (the + circle next to your children), or Profile → Children → Add. Only you, guardians you add and your child\'s coaches can see the details.'],
    ['Getting started', 'How do I join a class?', 'Open Classes, pick an activity and tap “Book a free trial”. The coach confirms it. If your coach sent you an invite link on WhatsApp, just tap it: your child is added straight away.'],
    ['Getting started', 'My coach already added my child. Why don\'t I see them?', 'Sign up with the same mobile number or email the coach used. Everything they entered will be waiting for you.'],
    ['Getting started', 'How do I see classes in another society?', 'Tap the society name at the top of Home or Classes, pick the city and tap Join next to the society.'],
    ['Payments', 'How do I pay a fee?', 'Tap “Pay by UPI” on Home or Payments. On your phone it opens GPay / PhonePe / Paytm with the amount filled in; on a computer, scan the QR code. Then upload the payment screenshot.'],
    ['Payments', 'Why does my payment still show as pending?', 'A screenshot is proof you paid, not that the coach received it. The fee is marked paid once the coach confirms it in their bank or UPI app. You get a receipt then.'],
    ['Payments', 'The AI read my screenshot wrongly. What now?', 'You can try a clearer screenshot. If something is still wrong, the coach sees your screenshot and can correct the amount or reject it with a reason.'],
    ['Payments', 'Where are my receipts?', 'Payments → History → “View receipt”. You can print or save it as PDF.'],
    ['Classes & attendance', 'My child can\'t attend a class. How do I tell the coach?', 'Open the schedule (Home → Full schedule) and tap “Won\'t attend” on that class. The coach is notified and the class is not counted against your package.'],
    ['Classes & attendance', 'Will cancelled classes be deducted?', 'No. Classes the coach cancels are never counted. Informed absences aren\'t counted either; only “absent” without notice uses up a class from a package.'],
    ['Classes & attendance', 'Attendance looks wrong. Can I fix it?', 'Open your child\'s History, tap “Wrong?” next to the class and explain. The coach reviews it and every change is recorded.'],
    ['Account & privacy', 'Who can see my phone number?', 'Coaches of your children and the admin of your society. Other parents cannot.'],
    ['Account & privacy', 'How do I stop WhatsApp reminders?', 'Profile → WhatsApp reminders → switch off.'],
    ['Account & privacy', 'Can my spouse see the same information?', 'Yes. Profile → Children → “+ Guardian” and enter their email (they need an account first).'],
  ],
  coach: [
    ['Getting started', 'How do I start taking students?', 'Batches → New batch: choose the society, activity, days, time and fee. The next 4 weeks of classes are scheduled for you.'],
    ['Getting started', 'How do I bring my existing WhatsApp group over?', 'Open the batch → “Invite parents” → Share on WhatsApp. Parents who tap the link sign up and are added to the batch directly.'],
    ['Getting started', 'Can I add a student myself?', 'Yes: open the batch → Add student, with the parent\'s mobile or email. If the parent isn\'t on the app yet, they can sign up later and everything will be there.'],
    ['Getting started', 'Why can\'t I create a batch?', 'Your society admin must approve you first. You can request more societies from Batches → Societies.'],
    ['Payments', 'How do I confirm a payment?', 'Payments → check your bank or UPI app → “Confirm received”. The parent gets a receipt. If it didn\'t arrive, tap “Not received” and add a reason.'],
    ['Payments', 'How do I ask for fees?', 'Open the batch → “Fee” next to a student. Unpaid fees are listed under Payments with a ready-written WhatsApp reminder.'],
    ['Payments', 'Why don\'t parents see a “Pay by UPI” button?', 'Add your UPI ID in Profile → Payments. It\'s also used to match parents\' screenshots to you.'],
    ['Classes', 'How do I cancel a class because of rain?', 'Open the batch → Upcoming classes → Cancel and pick a reason. Parents are notified and nobody is charged for it.'],
    ['Classes', 'How do I take attendance quickly?', 'Attendance → “Mark everyone present”, then tap only the absentees and Save. Children whose parents informed you are already marked.'],
  ],
  admin: [
    ['Coaches', 'How do I approve a coach?', 'Coaches → tap the coach → set the identity, qualification and background checks → Approve. Approval alone does not mark anything as verified.'],
    ['Coaches', 'A coach already uses the app elsewhere. How do I add them?', 'Coaches → “Add a coach to this society” with their mobile or email.'],
    ['Residents', 'How do I add residents?', 'Residents → Add resident with name, mobile and flat. They can sign up later with the same number.'],
    ['Reminders', 'When are WhatsApp reminders sent?', 'Every 15 minutes the app checks for classes starting in the next 2 hours, fees due tomorrow and fees 3 days overdue. Each reminder goes out once.'],
  ],
};

async function helpPage() {
  const role = S.me ? (S.mode || 'parent') : (S.loginRole || 'parent');
  if (!S.cache.meta) S.cache.meta = await fetch(`${API}/meta`).then((r) => r.json()).catch(() => ({ support_email: 'support@example.com' }));
  const q = (S.cache.helpQ || '').toLowerCase();
  const list = FAQ[role] || FAQ.parent;
  const shown = list.filter(([, qq, a]) => !q || (qq + ' ' + a).toLowerCase().includes(q));
  const cats = [...new Set(shown.map((x) => x[0]))];
  const back = !S.me ? '#/' : (history.length > 1 ? 'javascript:history.back()' : '#/settings');
  const subject = `Activity Hub help (${role})`;
  const body = `Hi Activity Hub team,\n\n[Describe your question here]\n\n---\nName: ${S.me ? S.me.full_name : ''}\nEmail: ${S.me && S.me.email ? S.me.email : ''}\nMobile: ${S.me && S.me.phone ? S.me.phone : ''}\nRole: ${role}\nPage: ${location.hash}\nDevice: ${navigator.userAgent}`;
  app.innerHTML = `<div class="screen">
    ${header('Help', 'How can we help?', { back })}
    <div class="pad stack">
      <label class="field"><span class="sr">Search help</span><input id="helpQ" placeholder="Search, e.g. receipt, cancel, invite" value="${esc(S.cache.helpQ || '')}"></label>
      ${cats.map((c) => `<div><div class="daylabel">${esc(c)}</div><div class="card" style="padding:2px 14px">${shown.filter((x) => x[0] === c).map(([, qq, a]) =>
        `<details class="faq"><summary>${esc(qq)}</summary><p>${esc(a)}</p></details>`).join('')}</div></div>`).join('') || '<div class="card empty">No answers matched. Try other words, or email us below.</div>'}
      <div class="card stack" style="align-items:flex-start">
        <b>Still need help?</b>
        <span class="small muted">Email us and we'll reply within one working day. Your account details are added to the email so we can help faster.</span>
        <a class="btn" href="mailto:${esc(S.cache.meta.support_email)}?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(body)}">${icon('send', 18, '#fff')} Email us</a>
        <span class="xs muted">${esc(S.cache.meta.support_email)}</span>
      </div>
    </div>
  </div>${S.me ? tabs() : ''}`;
  bindHeader();
  if (!S.me) app.querySelectorAll('.tabs').forEach((t) => t.remove());
  const inp = app.querySelector('#helpQ');
  inp.oninput = () => { clearTimeout(S._hq); S._hq = setTimeout(() => { S.cache.helpQ = inp.value; helpPage().then(() => { const i = app.querySelector('#helpQ'); i.focus(); i.setSelectionRange(i.value.length, i.value.length); }); }, 250); };
}

/* Theme */
let THEME = localStorage.getItem('aah_theme') || 'light';
document.documentElement.dataset.theme = THEME;
function setTheme(t) { THEME = t; localStorage.setItem('aah_theme', t); document.documentElement.dataset.theme = t;
  document.querySelector('meta[name=theme-color]')?.setAttribute('content', t === 'dark' ? '#10171F' : '#1D6B47');
  document.querySelectorAll('.themepick button').forEach((b) => { b.classList.toggle('on', b.dataset.t === t); b.setAttribute('aria-pressed', b.dataset.t === t); }); }
const themePicker = () => `<div class="langpick themepick" role="group" aria-label="Theme" data-no-i18n>
  <button type="button" data-t="light" class="${THEME === 'light' ? 'on' : ''}" aria-pressed="${THEME === 'light'}" onclick="setTheme('light')">☀ Light</button>
  <button type="button" data-t="dark" class="${THEME === 'dark' ? 'on' : ''}" aria-pressed="${THEME === 'dark'}" onclick="setTheme('dark')">☾ Dark</button></div>`;
