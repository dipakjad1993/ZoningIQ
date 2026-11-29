const keyInput = document.getElementById('api-key');
const messageBox = document.getElementById('console-message');
const KEY_STORE = 'zoningiq.api.key';

function esc(value) {
  return String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function message(text, kind) {
  messageBox.hidden = false;
  messageBox.className = kind === 'error' ? 'callout danger' : 'callout';
  messageBox.textContent = text;
}
async function api(path, options = {}) {
  const key = keyInput.value.trim();
  const headers = { 'Content-Type': 'application/json', ...(options.headers || {}) };
  if (key) headers['X-API-Key'] = key;
  const response = await fetch(path, { ...options, headers });
  const text = await response.text();
  let data;
  try { data = JSON.parse(text); } catch (_) { data = text; }
  if (!response.ok) throw new Error((data && data.detail) || `${response.status} ${response.statusText}`);
  return data;
}
function table(head, rows) {
  if (!rows.length) return '<p class="muted">No records.</p>';
  return `<div class="table-wrap"><table><thead><tr>${head.map(h => `<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
}
function jsonView(value) {
  return `<pre class="json-view">${esc(JSON.stringify(value, null, 2))}</pre>`;
}
function formObject(form) {
  const data = new FormData(form);
  const out = {};
  for (const [key, value] of data.entries()) {
    const trimmed = String(value).trim();
    if (trimmed !== '') out[key] = trimmed;
  }
  return out;
}
try { keyInput.value = sessionStorage.getItem(KEY_STORE) || ''; } catch (_) { /* no storage */ }
keyInput.addEventListener('change', () => {
  try { sessionStorage.setItem(KEY_STORE, keyInput.value.trim()); } catch (_) { /* no storage */ }
});

document.getElementById('check-health').addEventListener('click', async () => {
  try {
    const health = await api('/api/health');
    message(`Connected · ZoningIQ v${health.version} · real-time: ${health.law_freshness.real_time}`, 'ok');
  } catch (err) { message('Connection failed: ' + err.message, 'error'); }
});

document.getElementById('load-freshness').addEventListener('click', async () => {
  const view = document.getElementById('freshness-view');
  try {
    const data = await api('/api/health/law-freshness');
    view.innerHTML = `<p class="muted">${data.rules.length} rules · max age ${data.max_age_days} days · ${data.unresolved_changes.length} unresolved changes</p>` +
      table(['Rule', 'Effective', 'Checked', 'Stale'], data.rules.map(r => `<tr><td class="mono">${esc(r.rule_key)}</td><td>${esc(r.effective_date)}</td><td class="small">${esc(r.checked_at)}</td><td>${r.is_stale ? 'yes' : 'no'}</td></tr>`));
  } catch (err) { view.textContent = 'Failed: ' + err.message; }
});
document.getElementById('run-refresh').addEventListener('click', async () => {
  try {
    const data = await api('/api/jobs/law-refresh', { method: 'POST', body: JSON.stringify({ allow_network: true }) });
    message(`Law refresh completed: ${data.events.length} event(s).`, 'ok');
    document.getElementById('load-freshness').click();
  } catch (err) { message('Refresh failed: ' + err.message, 'error'); }
});

document.getElementById('load-queue').addEventListener('click', async () => {
  const view = document.getElementById('queue-view');
  try {
    const items = await api('/api/verification-queue');
    view.innerHTML = items.length ? items.map(item => `
      <div class="card mb-0 mt-2">
        <p class="small mono">#${item.id} · ${esc(item.rule_key || item.law_change_event_id || 'general')} · zone ${esc(item.zone_code || '—')}</p>
        <div class="grid">
          <label><span>Decision</span><select data-review-decision="${item.id}"><option>verified</option><option>snapshot</option><option>stale_pending_review</option><option>illustrative</option></select></label>
          <label><span>Reviewer</span><input data-reviewer="${item.id}" placeholder="name"></label>
          <label><span>Notes</span><input data-notes="${item.id}" placeholder="optional"></label>
        </div>
        <button type="button" class="small-btn mt-2" data-review="${item.id}">Submit review</button>
      </div>`).join('') : '<p class="muted">Queue is empty.</p>';
  } catch (err) { view.textContent = 'Failed: ' + err.message; }
});
document.getElementById('queue-view').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-review]');
  if (!button) return;
  const id = button.dataset.review;
  const body = {
    decision: document.querySelector(`[data-review-decision="${id}"]`).value,
    reviewer: document.querySelector(`[data-reviewer="${id}"]`).value || 'console-user',
    notes: document.querySelector(`[data-notes="${id}"]`).value
  };
  try {
    await api(`/api/verification-queue/${id}/review`, { method: 'POST', body: JSON.stringify(body) });
    message(`Review submitted for item ${id}.`, 'ok');
    document.getElementById('load-queue').click();
  } catch (err) { message('Review failed: ' + err.message, 'error'); }
});

document.getElementById('load-keys').addEventListener('click', async () => {
  const view = document.getElementById('keys-view');
  try {
    const keys = await api('/api/keys');
    view.innerHTML = table(['Name', 'Scopes', 'Rate', 'Expires', 'Active', ''], keys.map(k => `<tr><td>${esc(k.name)}</td><td class="mono">${esc((k.scopes || []).join(', '))}</td><td class="num">${k.rate_limit_per_minute}</td><td>${esc(k.expires_at || 'never')}</td><td>${k.active ? 'yes' : 'no'}</td><td>${k.active ? `<button type="button" class="ghost small-btn" data-revoke="${k.id}">Revoke</button>` : ''}</td></tr>`));
  } catch (err) { view.textContent = 'Failed: ' + err.message; }
});
document.getElementById('keys-view').addEventListener('click', async (event) => {
  const button = event.target.closest('[data-revoke]');
  if (!button) return;
  try {
    await api(`/api/keys/${button.dataset.revoke}`, { method: 'DELETE' });
    message('Key revoked.', 'ok');
    document.getElementById('load-keys').click();
  } catch (err) { message('Revoke failed: ' + err.message, 'error'); }
});
document.getElementById('key-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const body = formObject(event.target);
  body.rate_limit = Number(body.rate_limit || 60);
  body.scopes = (body.scopes || 'analyze,read').split(',').map(s => s.trim()).filter(Boolean);
  if (body.expires_in_days) body.expires_in_days = Number(body.expires_in_days);
  else delete body.expires_in_days;
  try {
    const result = await api('/api/keys', { method: 'POST', body: JSON.stringify(body) });
    message('New key: ' + result.key, 'ok');
    event.target.reset();
    document.getElementById('load-keys').click();
  } catch (err) { message('Issue failed: ' + err.message, 'error'); }
});

document.getElementById('watch-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const body = formObject(event.target);
  if (body.jurisdiction_id) body.jurisdiction_id = Number(body.jurisdiction_id);
  try {
    const result = await api('/api/watchlists', { method: 'POST', body: JSON.stringify(body) });
    document.getElementById('watch-view').innerHTML = `<p class="muted">Created watchlist ${result.id} — ${esc(result.name)}</p>`;
    event.target.reset();
  } catch (err) { document.getElementById('watch-view').textContent = 'Failed: ' + err.message; }
});

document.getElementById('load-audit').addEventListener('click', async () => {
  const view = document.getElementById('audit-view');
  try {
    const rows = await api('/api/audit?limit=50');
    view.innerHTML = table(['Time', 'Event', 'Principal', 'Analysis', 'Hash'], rows.map(r => `<tr><td class="small">${esc(r.created_at)}</td><td>${esc(r.event)}</td><td>${esc(r.principal)}</td><td>${esc(r.analysis_id ?? '—')}</td><td class="mono small">${esc(String(r.entry_hash).slice(0, 12))}</td></tr>`));
  } catch (err) { view.textContent = 'Failed: ' + err.message; }
});
document.getElementById('audit-export').addEventListener('click', async (event) => {
  const key = keyInput.value.trim();
  if (!key) return;
  event.preventDefault();
  try {
    const response = await fetch('/api/audit/export', { headers: { 'X-API-Key': key } });
    const blob = await response.blob();
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'zoningiq-audit.json';
    link.click();
    URL.revokeObjectURL(link.href);
  } catch (err) { message('Export failed: ' + err.message, 'error'); }
});

document.getElementById('batch-form').addEventListener('submit', async (event) => {
  event.preventDefault();
  const body = formObject(event.target);
  try {
    const parsed = JSON.parse(body.analyses);
    const result = await api('/api/analyze/batch', { method: 'POST', body: JSON.stringify({ analyses: parsed }) });
    document.getElementById('job-id').value = result.job_id;
    document.getElementById('job-view').innerHTML = jsonView(result);
  } catch (err) { document.getElementById('job-view').textContent = 'Failed: ' + err.message; }
});
document.getElementById('load-job').addEventListener('click', async () => {
  const view = document.getElementById('job-view');
  const id = document.getElementById('job-id').value.trim();
  if (!id) { view.textContent = 'Enter a job ID.'; return; }
  try {
    view.innerHTML = jsonView(await api(`/api/analyze/batch/${encodeURIComponent(id)}`));
  } catch (err) { view.textContent = 'Failed: ' + err.message; }
});
