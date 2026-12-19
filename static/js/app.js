/* SmartMandi AI - frontend logic (vanilla JS + Chart.js) */
const $ = (s, r = document) => r.querySelector(s);
const rs = n => 'Rs ' + Math.round(n).toLocaleString('en-IN');
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let last = null, charts = [];

/* ---------- Navigation between views ---------- */
function go(view) {
  document.querySelectorAll('.view').forEach(v => v.classList.toggle('active', v.id === view));
  window.scrollTo({ top: 0 });
}
document.addEventListener('click', e => { const t = e.target.closest('[data-go]'); if (t) { e.preventDefault(); go(t.dataset.go); } });

/* ---------- Home price board ---------- */
fetch('/api/market?crop=Tomato').then(r => r.json()).then(list => {
  const top = Math.max(...list.map(m => m.current_price));
  $('#board').innerHTML = list.map(m =>
    `<li class="${m.current_price === top ? 'top' : ''}"><span>${esc(m.name)}</span><b>${m.current_price.toFixed(1)}</b></li>`).join('');
}).catch(() => { $('#board').innerHTML = '<li class="muted">Prices unavailable</li>'; });

/* ---------- Form: client-side validation + submit ---------- */
const form = $('#farmForm');
form.harvest_date.valueAsDate = new Date();

$('#demoFill').onclick = () => {
  Object.entries({ farmer_name: 'Ramesh Goud', crop: 'Tomato', quantity: 2000, quality: 'A', location: 'Medpalli, Telangana',
    max_storage_days: 2, transport_cost: 3000, storage_cost: 600, spoilage_pct: 6 }).forEach(([k, v]) => form[k].value = v);
};

function validate() {
  let ok = true;
  [...form.elements].filter(el => el.name).forEach(el => {
    const msg = el.validity.valid && el.value.trim() !== '' ? '' : (el.value.trim() === '' ? 'This field is required' : 'Please enter a valid value');
    el.classList.toggle('bad', !!msg);
    const err = el.parentElement.querySelector('.err'); if (err) err.textContent = msg;
    if (msg) ok = false;
  });
  return ok;
}

form.addEventListener('submit', async e => {
  e.preventDefault();
  if (!validate()) return;
  const payload = Object.fromEntries(new FormData(form)); payload.language = $('#language').value;
  go('results'); $('#loader').hidden = false; $('#output').hidden = true;
  try {
    const res = await fetch('/api/analyze', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(payload) });
    const data = await res.json();
    if (!res.ok) { go('form'); Object.entries(data.errors || {}).forEach(([k, m]) => { form[k].classList.add('bad'); form[k].parentElement.querySelector('.err').textContent = m; }); return; }
    last = data; render(data);
  } catch { alert('Could not reach the server. Is app.py running?'); go('form'); }
  $('#loader').hidden = true;
});

/* ---------- Render results ---------- */
function render(d) {
  const c = d.chosen, a = d.alt = d.alternative, ai = d.ai;
  $('#output').hidden = false;
  const note = $('#srcNote');
  note.hidden = d.ai_source === 'gemini';
  if (!note.hidden) note.textContent = 'Gemini was not reachable, so this is a basic estimate. Add your key in .env to enable AI analysis. (' + d.ai_error + ')';

  $('#stats').innerHTML = [
    ['Revenue', rs(d.summary.revenue)], ['Expenses', rs(d.summary.expenses)], ['Net profit', rs(d.summary.net_profit), 'net'],
    ['Best market', c.market], ['Best selling day', c.day_label]
  ].map(([l, v, cls]) => `<div class="stat ${cls || ''}"><span>${l}</span><b>${esc(v)}</b></div>`).join('');

  $('#reco').innerHTML = `
    <div>
      <p class="muted" style="margin:0">Best market and day</p>
      <h2>${esc(c.market)}, ${esc(c.day_label.toLowerCase())}</h2>
      <div class="big-num">${rs(c.net_profit)} <small style="font-size:1rem;font-weight:400;color:var(--muted)">expected profit</small></div>
      <p>${esc(ai.summary)}</p>
      <div class="breakdown">
        <div>Price<b>Rs ${c.price}/kg</b></div><div>Transport<b>${rs(c.transport)}</b></div>
        <div>Storage<b>${rs(c.storage)}</b></div><div>Spoilage<b>${rs(c.spoilage_loss)}</b></div>
        <div>Weather risk<b>${esc(c.weather_risk)}</b></div>
      </div>
    </div>
    <div class="gauge" style="--p:0" id="gauge"><div><span><b>${ai.confidence}%</b>confidence</span></div></div>`;
  requestAnimationFrame(() => $('#gauge').style.setProperty('--p', ai.confidence));

  $('#reasoning').textContent = ai.reasoning;
  $('#risks').innerHTML = (ai.risks || []).map(r => `<li>${esc(r)}</li>`).join('');
  $('#tips').innerHTML = (ai.negotiation_tips || []).map(r => `<li>${esc(r)}</li>`).join('');
  $('#alt').innerHTML = `<b>${esc(a.market)}, ${esc(a.day_label.toLowerCase())}</b>: ${rs(a.net_profit)}. ${esc(ai.alternative?.why || '')}`;
  $('#cmp tbody').innerHTML = (ai.comparison || []).map(r =>
    `<tr class="${r.option.startsWith(c.market) && r.option.includes(c.day_label) ? 'pick' : ''}"><td>${esc(r.option)}</td><td>${rs(r.net_profit)}</td><td>${esc(r.verdict)}</td></tr>`).join('');

  drawCharts(d);
  $('#chatLog').innerHTML = '';
}

/* ---------- Charts (Chart.js) ---------- */
function drawCharts(d) {
  charts.forEach(c => c.destroy()); charts = [];
  const names = d.markets.map(m => m.name.replace(/ (Market|Mandi|Fruit Market)/, ''));
  const green = ['#1e5b34', '#3e8e4f', '#a9d3a0'];
  const series = ['Today', 'Tomorrow', 'In 2 days'].map((lbl, day) => ({
    label: lbl, backgroundColor: green[day],
    data: d.markets.map(m => (d.options.find(o => o.market === m.name && o.day === day) || {}).net_profit ?? null)
  }));
  const opt = { responsive: true, maintainAspectRatio: false };
  charts.push(new Chart($('#cProfit'), { type: 'bar', data: { labels: names, datasets: series },
    options: { ...opt, scales: { y: { ticks: { callback: v => 'Rs ' + v.toLocaleString('en-IN') } } } } }));

  const c = d.chosen;
  charts.push(new Chart($('#cSplit'), { type: 'doughnut',
    data: { labels: ['Net profit', 'Transport', 'Storage', 'Spoilage'],
      datasets: [{ data: [c.net_profit, c.transport, c.storage, c.spoilage_loss], backgroundColor: ['#1e5b34', '#d9a21b', '#8a9a86', '#b5402a'] }] },
    options: { ...opt, plugins: { legend: { position: 'bottom' } } } }));

  const palette = ['#1e5b34', '#3e8e4f', '#d9a21b', '#b5402a', '#5d6b5a', '#7aa6c2'];
  charts.push(new Chart($('#cPrice'), { type: 'line',
    data: { labels: ['Today', 'Tomorrow', 'In 2 days'],
      datasets: d.markets.map((m, i) => ({ label: names[i], data: [m.current_price, m.tomorrow_price, m.day2_price],
        borderColor: palette[i], backgroundColor: palette[i], tension: .3 })) }, options: opt }));
}

/* ---------- AI chat assistant ---------- */
function addMsg(text, who) { const m = document.createElement('div'); m.className = 'msg ' + who; m.textContent = text; $('#chatLog').append(m); m.scrollIntoView({ block: 'nearest' }); return m; }
async function ask(q) {
  if (!q.trim() || !last) return;
  addMsg(q, 'me'); const wait = addMsg('Thinking...', 'ai');
  try {
    const r = await fetch('/api/chat', { method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question: q, context: last.chat_context, language: $('#language').value }) });
    wait.textContent = (await r.json()).answer || 'No answer received.';
  } catch { wait.textContent = 'Could not reach the server.'; }
}
$('#chatForm').onsubmit = e => { e.preventDefault(); const i = $('#chatInput'); ask(i.value); i.value = ''; };
document.querySelectorAll('.chips button').forEach(b => b.onclick = () => ask(b.textContent));

/* ---------- PDF: opens the print dialog; choose "Save as PDF" ---------- */
$('#pdfBtn').onclick = () => window.print();
