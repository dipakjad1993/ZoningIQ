const form = document.getElementById('analyze-form');
const errorBox = document.getElementById('error');
const results = document.getElementById('results');
const panels = document.getElementById('panels');
const statusBox = document.getElementById('status');
const elapsedEl = document.getElementById('elapsed');
const phaseEl = document.getElementById('phase');
const statusEl = document.getElementById('progress-status');
const fillEl = document.getElementById('progress-fill');
const statusLog = document.getElementById('status-log');
const runBtn = document.getElementById('run-btn');
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
const scrollBehavior = reducedMotion ? 'auto' : 'smooth';

const numberFields = ['proposed_sf','stories','height_ft','lot_area_sf','lot_width_ft','lot_depth_ft','front_setback_ft','side_setback_ft','rear_setback_ft','existing_primary_sf'];
const scopeFields = ['proposed_structure', ...numberFields];
const stepEls = [...document.querySelectorAll('[data-step]')];
const stepIndicators = [...document.querySelectorAll('[data-step-indicator]')];
const backBtn = document.getElementById('back-btn');
const nextBtn = document.getElementById('next-btn');
const stepCount = document.getElementById('step-count');
const STORAGE_KEY = 'zoningiq.form.v1';

let current = null;
let lastPayload = null;
let activeStep = 0;
let timerHandle = null;
let citationIndex = [];
let paletteOpen = false;
let paletteIndex = 0;

function esc(value) {
  return String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function slug(value) {
  return String(value ?? '').toLowerCase().normalize('NFKD').replace(/[^a-z0-9]+/g, '-').replace(/^-|-$/g, '') || 'unknown';
}
function icon(id, cls) {
  return `<svg class="icon ${cls || ''}" aria-hidden="true"><use href="/static/icons.svg#i-${id}"/></svg>`;
}
function showError(message) {
  errorBox.textContent = message;
  errorBox.hidden = false;
}
function clearError() {
  errorBox.hidden = true;
  errorBox.textContent = '';
}

function setStep(index) {
  activeStep = Math.max(0, Math.min(stepEls.length - 1, index));
  stepEls.forEach((el, i) => { el.hidden = i !== activeStep; });
  stepIndicators.forEach((el, i) => {
    el.toggleAttribute('data-active', i === activeStep);
    if (i < activeStep) el.setAttribute('data-complete', '');
    else el.removeAttribute('data-complete');
  });
  backBtn.hidden = activeStep === 0;
  nextBtn.hidden = activeStep === stepEls.length - 1;
  runBtn.hidden = activeStep !== stepEls.length - 1;
  stepCount.textContent = `Step ${activeStep + 1} of ${stepEls.length}`;
}
function stepValid() {
  const required = [...stepEls[activeStep].querySelectorAll('[required]')];
  for (const el of required) {
    if (!String(el.value || '').trim()) {
      el.focus();
      const label = el.closest('label')?.querySelector('span')?.textContent?.trim() || 'field';
      showError(`Please enter ${label.replace(' *', '')} before continuing.`);
      return false;
    }
  }
  clearError();
  return true;
}
nextBtn.addEventListener('click', () => { if (stepValid()) setStep(activeStep + 1); });
backBtn.addEventListener('click', () => setStep(activeStep - 1));
setStep(0);

function saveForm() {
  const data = new FormData(form);
  const values = {};
  for (const [key, value] of data.entries()) values[key] = value;
  try { sessionStorage.setItem(STORAGE_KEY, JSON.stringify(values)); } catch (_) { /* storage unavailable */ }
}
function restoreForm() {
  try {
    const raw = sessionStorage.getItem(STORAGE_KEY);
    if (!raw) return;
    const values = JSON.parse(raw);
    for (const [key, value] of Object.entries(values)) {
      const el = form.elements[key];
      if (el && typeof value === 'string') el.value = value;
    }
  } catch (_) { /* ignore malformed storage */ }
}
form.addEventListener('input', saveForm);
form.addEventListener('change', saveForm);
restoreForm();

document.getElementById('claim-preset').addEventListener('change', (event) => {
  const value = event.target.value;
  if (!value) return;
  const area = form.elements['agent_claims'];
  const lines = area.value.split('\n').map(s => s.trim()).filter(Boolean);
  if (!lines.includes(value)) lines.push(value);
  area.value = lines.join('\n');
  saveForm();
  event.target.value = '';
});

const DEMO_VALUES = { address:'200 N Spring St', city:'Los Angeles', state:'CA', apn:'DEMO-LA-001', jurisdiction:'Los Angeles', as_of:'2026-11-29', intended_use:'ADU', proposed_structure:'detached_adu', proposed_sf:900, stories:1, height_ft:16, lot_area_sf:5200, lot_width_ft:50, lot_depth_ft:104, side_setback_ft:4, rear_setback_ft:4, front_setback_ft:20, existing_primary_sf:1600, agent_claims:'You can definitely add an ADU and rent it on Airbnb.' };
function loadDemo() {
  for (const [key, value] of Object.entries(DEMO_VALUES)) {
    const el = form.elements[key];
    if (el) el.value = value;
  }
  saveForm();
  clearError();
  setStep(0);
  document.getElementById('workspace').scrollIntoView({ behavior: scrollBehavior, block: 'start' });
}
document.getElementById('demo-btn').addEventListener('click', loadDemo);

function buildPayload() {
  const data = new FormData(form);
  const payload = {};
  for (const [key, value] of data.entries()) {
    if (typeof value === 'string' && value.trim() !== '') payload[key] = value.trim();
  }
  const scope = {};
  for (const key of scopeFields) {
    if (Object.prototype.hasOwnProperty.call(payload, key)) {
      if (numberFields.includes(key)) {
        const parsed = Number(payload[key]);
        if (!Number.isFinite(parsed)) throw new Error(`${key} must be a number`);
        scope[key] = parsed;
      } else {
        scope[key] = payload[key];
      }
      delete payload[key];
    }
  }
  if (Object.keys(scope).length) payload.proposed_scope = scope;
  return payload;
}

function startStatus() {
  clearError();
  results.hidden = true;
  statusBox.hidden = false;
  statusLog.innerHTML = '';
  addStatus('Requesting analysis from the server…', 'active', icon('activity'));
  const started = performance.now();
  phaseEl.textContent = 'Analysis running';
  elapsedEl.textContent = '0.00s';
  statusEl.textContent = 'Running. Stage timings appear when the server responds.';
  fillEl.style.width = '12%';
  fillEl.classList.add('waiting');
  timerHandle = setInterval(() => {
    elapsedEl.textContent = ((performance.now() - started) / 1000).toFixed(2) + 's';
  }, 100);
  return started;
}
function addStatus(text, state, glyph) {
  const li = document.createElement('li');
  if (state) li.className = state;
  li.innerHTML = `${glyph || ''}<span>${esc(text)}</span>`;
  statusLog.appendChild(li);
  return li;
}
function startStage(name) {
  const li = addStatus(`${name} — running…`, 'active', icon('activity'));
  li.dataset.stage = name;
}
function finishStage(name, ms) {
  const li = [...statusLog.querySelectorAll('li')].find(item => item.dataset.stage === name);
  const text = `${name} — ${Number(ms).toFixed(2)} ms`;
  if (li) {
    li.className = 'done';
    li.dataset.stage = '';
    li.innerHTML = `${icon('check')}<span>${esc(text)}</span>`;
  } else {
    addStatus(text, 'done', icon('check'));
  }
}
function stopStatus(started, ok) {
  if (timerHandle) clearInterval(timerHandle);
  timerHandle = null;
  fillEl.classList.remove('waiting');
  statusLog.querySelectorAll('li').forEach(li => li.classList.remove('active'));
  phaseEl.textContent = ok ? 'Analysis complete' : 'Analysis failed';
  if (!ok) addStatus('Request failed. No result was produced.', 'failed', icon('x'));
  fillEl.style.width = ok ? '100%' : '0%';
  statusEl.textContent = ok
    ? `Completed in ${((performance.now() - started) / 1000).toFixed(2)}s wall clock. Stage timings measured server-side.`
    : 'Failed';
  elapsedEl.textContent = `${((performance.now() - started) / 1000).toFixed(2)}s`;
  return (performance.now() - started) / 1000;
}

async function postAnalysis(payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30000);
  try {
    const response = await fetch('/api/analyze', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify(payload), signal: controller.signal
    });
    if (!response.ok) {
      const text = await response.text();
      let detail = text.slice(0, 300) || response.statusText;
      try { detail = JSON.parse(text).detail || detail; } catch (_) { /* plain text */ }
      throw new Error(detail);
    }
    return await response.json();
  } finally {
    clearTimeout(timeout);
  }
}

async function streamAnalysis(payload) {
  const controller = new AbortController();
  const timeout = setTimeout(() => controller.abort(), 30000);
  try {
    const response = await fetch('/api/analyze/stream', {
      method: 'POST', headers: {'Content-Type':'application/json'},
      body: JSON.stringify(payload), signal: controller.signal
    });
    if (!response.ok || !response.body) throw new Error(`Stream unavailable (${response.status})`);
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = '';
    let result = null;
    let failure = null;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      buffer += decoder.decode(value, { stream: true });
      const blocks = buffer.split('\n\n');
      buffer = blocks.pop() || '';
      for (const block of blocks) {
        let event = 'message';
        let data = '';
        for (const line of block.split('\n')) {
          if (line.startsWith('event:')) event = line.slice(6).trim();
          else if (line.startsWith('data:')) data += line.slice(5).trim();
        }
        if (!data) continue;
        let parsed;
        try { parsed = JSON.parse(data); } catch (_) { continue; }
        if (event === 'stage') {
          if (parsed.state === 'start') startStage(parsed.name);
          else if (parsed.state === 'done') finishStage(parsed.name, parsed.ms);
        } else if (event === 'result') result = parsed.result;
        else if (event === 'error') failure = parsed.detail;
      }
    }
    if (failure) throw new Error(failure);
    if (!result) throw new Error('Stream returned no result');
    return result;
  } catch (err) {
    return postAnalysis(payload);
  } finally {
    clearTimeout(timeout);
  }
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  if (!stepValid()) return;
  let payload;
  try { payload = buildPayload(); } catch (err) { showError(err.message); return; }
  lastPayload = payload;
  const started = startStatus();
  runBtn.disabled = true;
  try {
    current = await streamAnalysis(payload);
    const wall = stopStatus(started, true);
    render(current, wall);
  } catch (err) {
    stopStatus(started, false);
    showError('Analysis failed: ' + err.message);
  } finally {
    runBtn.disabled = false;
  }
});

function safeUrl(value) {
  const raw = String(value ?? '');
  return /^https?:\/\//i.test(raw) ? raw : null;
}
function pill(value) {
  if (value === true) return `<span class="pill pass">${icon('check')} pass</span>`;
  if (value === false) return `<span class="pill fail">${icon('x')} review</span>`;
  const token = String(value ?? 'unknown');
  const glyph = ['fits','permitted','pass','verified','live'].includes(token) ? 'check'
    : ['needs_variance','conditional','snapshot','review'].includes(token) ? 'alert'
    : ['does_not_fit','prohibited','stale_pending_review','contradicted'].includes(token) ? 'x' : 'info';
  return `<span class="pill ${esc(token)}">${icon(glyph)} ${esc(token.replaceAll('_', ' '))}</span>`;
}
function table(head, rows) {
  if (!rows.length) return '<p class="muted">No data available for this section.</p>';
  return `<div class="table-wrap"><table><thead><tr>${head.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table></div>`;
}
function citationLine(c) {
  const index = citationIndex.findIndex(item => item === c);
  const url = safeUrl(c.source_url);
  const link = url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">source</a>` : '';
  const copy = index >= 0 ? ` <button type="button" class="ghost small-btn copy-citation" data-cite="${index}">${icon('copy')} copy</button>` : '';
  return `${esc(c.label)}${link}${c.section ? ' · '+esc(c.section) : ''}${c.effective_date ? ' · eff. '+esc(c.effective_date) : ''}${c.checked_at ? ' · checked '+esc(String(c.checked_at).slice(0,10)) : ''} <span class="pill ${esc(c.verification)}">${esc(c.verification)}</span>${copy}`;
}

function backendPanel(r, wall) {
  const timing = r.timing || {};
  const total = timing.total || 0;
  const rows = Object.entries(timing)
    .filter(([name]) => name !== 'total')
    .map(([name, ms]) => `<tr><td>${esc(name)}</td><td>${Number(ms).toFixed(2)} ms</td><td class="num">${total ? Math.round((ms / total) * 100) : 0}%</td></tr>`);
  return `<div class="callout"><strong>Server total:</strong> ${total.toFixed(2)} ms · <strong>Client wall clock:</strong> ${wall.toFixed(2)} s · ${r.provenance.citation_count} cited atoms · ${r.provenance.stale_count} stale</div>` +
    `<p class="muted">Measured with <code>time.perf_counter()</code> in <code>app/services/analysis.py</code> on every request. Network and rendering are not included.</p>` +
    table(['Function','Time','Share'], rows);
}

function buildPanels(r, wall) {
  citationIndex = [...(r.sources || [])];
  const use = table(['Use','Status','Code section','Citation'], r.use_matrix.rows.map(x=>`<tr><td>${esc(x.use)}</td><td>${pill(x.status)}</td><td class="mono">${esc(x.code_section)}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const geom = table(['Dimension','Limit','Proposed','Result','Margin','Source'], r.geometry.checks.map(x=>`<tr><td>${esc(x.dimension)}</td><td>${esc(x.limit)}</td><td>${esc(x.proposed)}</td><td>${pill(x.verdict)}</td><td>${esc(x.margin)}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const adu = table(['Rule','Requirement','Observed','Result','Source'], r.adu.checks.map(x=>`<tr><td>${esc(x.rule)}</td><td>${esc(x.requirement)}</td><td>${esc(x.observed)}</td><td>${pill(x.passed)}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const killers = r.adu.application_killers.length ? `<h3>Application conditions</h3>` + table(['Condition','Assessment','Detail'], r.adu.application_killers.map(k=>`<tr><td>${esc(k.label)}</td><td>${pill(k.assessment)}</td><td>${esc(k.detail)}</td></tr>`)) : '';
  const prec = `<div class="callout"><strong>Band:</strong> ${r.precedent.approval_low!==null?Math.round(r.precedent.approval_low*100)+'–'+Math.round(r.precedent.approval_high*100)+'%':'not reported'} · n=${r.precedent.sample_size} · ${esc(r.precedent.confidence_label)}</div><p>${esc(r.precedent.brief)}</p>` + table(['Case','Type','Use','Outcome','Year','Similarity','Verification'], r.precedent.cases.map(c=>`<tr><td>${esc(c.case_number)}</td><td>${esc(c.case_type)}</td><td>${esc(c.requested_use)}</td><td>${esc(c.outcome)}</td><td>${esc(c.decision_year)}</td><td class="num">${c.similarity.toFixed(2)}</td><td>${pill(c.verification)}</td></tr>`));
  const permits = `<p>${esc(r.permit_history.note)}</p>` + table(['Permit','Type','Status','Issued','Closed','Description'], r.permit_history.permits.map(p=>`<tr><td class="mono">${esc(p.permit_number)}</td><td>${esc(p.permit_type)}</td><td>${esc(p.status)}</td><td>${esc(p.issued_date)}</td><td>${esc(p.closed_date)}</td><td>${esc(p.description)}</td></tr>`));
  const changes = r.change_watcher.changes.length ? `<p class="muted">${r.change_watcher.future_effective_count} of ${r.change_watcher.flagged_count} change(s) take effect after ${esc(r.as_of)}.</p>` + table(['Ordinance','Bill','Status','Effective','In effect','Relevance','Summary'], r.change_watcher.changes.map(c=>`<tr><td>${esc(c.title)}</td><td class="mono">${esc(c.bill_number||'—')}</td><td>${esc(c.status)}</td><td>${esc(c.effective_on||c.changed_on)}</td><td>${c.in_effect_on_as_of?'yes':'no'}</td><td>${esc(c.relevance)}</td><td>${esc(c.summary)}</td></tr>`)) : '<p class="muted">No watch items matched this parcel.</p>';
  const claims = r.claim_checks.length ? table(['Claim','Assessment','Evidence'], r.claim_checks.map(c=>`<tr><td>${esc(c.claim)}</td><td>${esc(c.assessment)}</td><td>${esc(c.evidence)}</td></tr>`)) : '<p class="muted">No agent claims supplied.</p>';
  const sources = `<div class="callout warn">${r.provenance.citation_count} cited atom(s) · ${r.provenance.stale_count} stale · ${r.provenance.illustrative_count} illustrative · oldest checked ${esc(r.provenance.oldest_checked_at||'unknown')}. Not real-time.</div>` + table(['Source','Section','Effective','Checked','Verification'], r.sources.map(c=>`<tr><td>${citationLine(c)}</td><td>${esc(c.section)}</td><td>${esc(c.effective_date)}</td><td class="small">${esc(c.checked_at)}</td><td>${pill(c.verification)}</td></tr>`));
  const overlays = r.overlays.overlays.length ? table(['Overlay','Status','Note'], r.overlays.overlays.map(o=>`<tr><td>${esc(o.overlay)}</td><td>${esc(o.status)}</td><td>${esc(o.note)}</td></tr>`)) : '<p class="muted">No overlays flagged.</p>';
  const fees = `<p>${esc(r.fees.note)}</p><p class="small">${esc(r.fees.method)}</p>`;
  const combos = `<p>${esc(r.adu_combinations.note)}</p>` + table(['Configuration','Units','Available'], r.adu_combinations.configurations.map(c=>`<tr><td>${esc(c.name)}</td><td class="num">${c.units}</td><td>${c.available?'yes':'not yet in effect'}</td></tr>`));
  const str = r.short_term_rental || {};
  const strPanel = `<p>${esc(str.note || 'No STR rule module loaded.')}</p>` + table(['Requirement','Detail','Source'], (str.rules||[]).map(x=>`<tr><td>${esc(x.requirement)}</td><td>${esc(x.detail)}</td><td>${x.source_url?`<a href="${esc(x.source_url)}" target="_blank" rel="noopener noreferrer">official guidance</a>`:'—'}</td></tr>`));
  return { use, geometry:geom+`<p class="small">${esc(r.geometry.plain_language)}</p>`+overlays, adu:adu+killers+fees+combos+`<h3>Short-term rental rules</h3>`+strPanel, precedent:prec, permits, changes, claims, sources, backend:backendPanel(r, wall) };
}

function point(angle) {
  const rad = angle * Math.PI / 180;
  return `${(66 + 52 * Math.cos(rad)).toFixed(2)} ${(66 - 52 * Math.sin(rad)).toFixed(2)}`;
}
function drawGauge(r) {
  const low = Math.max(0, Math.min(100, Number(r.scoring.band_low) || 0));
  const high = Math.max(0, Math.min(100, Number(r.scoring.band_high) || 0));
  const score = Math.max(0, Math.min(100, Number(r.scoring.score) || 0));
  const a1 = 180 - (low / 100) * 180;
  const a2 = 180 - (high / 100) * 180;
  const a3 = 180 - (score / 100) * 180;
  const gauge = document.getElementById('gauge');
  gauge.innerHTML = `
    <path class="track" d="M ${point(180)} A 52 52 0 0 1 ${point(0)}"/>
    ${high > low ? `<path class="band-arc" d="M ${point(a1)} A 52 52 0 0 1 ${point(a2)}"/>` : ''}
    <path class="value" d="M ${point(180)} A 52 52 0 0 1 ${point(a3)}"/>
    <text x="66" y="62" text-anchor="middle" font-size="26" font-weight="700" fill="var(--accent)">${Math.round(score)}</text>
    <text x="66" y="75" text-anchor="middle" font-size="9" fill="var(--text-muted)">of 100</text>`;
  gauge.setAttribute('aria-label', `Feasibility score ${Math.round(score)} of 100, screening band ${Math.round(low)} to ${Math.round(high)}, heuristic, not a probability`);
}

function drawEnvelope(r) {
  const svg = document.getElementById('envelope-diagram');
  const scope = lastPayload?.proposed_scope || {};
  const width = Number(scope.lot_width_ft) || 50;
  const depth = Number(scope.lot_depth_ft) || 100;
  const front = Number(scope.front_setback_ft) || 0;
  const side = Number(scope.side_setback_ft) || 0;
  const rear = Number(scope.rear_setback_ft) || 0;
  const sx = 180 / width;
  const sy = 100 / depth;
  const x = 30 + side * sx;
  const y = 20 + front * sy;
  const w = Math.max(4, 180 - (side * 2 + 0) * sx);
  const h = Math.max(4, 100 - (front + rear) * sy);
  svg.innerHTML = `
    <rect x="30" y="20" width="180" height="100" fill="var(--surface-2)" stroke="var(--border-strong)" stroke-dasharray="4 3"/>
    <rect x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${w.toFixed(1)}" height="${h.toFixed(1)}" fill="var(--accent-soft)" stroke="var(--accent)" stroke-width="2"/>
    <text x="32" y="15">LOT ${esc(width)}′ × ${esc(depth)}′</text>
    <text x="${(30 + 180 / 2).toFixed(1)}" y="${(20 + 100 / 2).toFixed(1)}" text-anchor="middle" fill="var(--accent)">buildable</text>
    <text x="32" y="134">front ${esc(front)}′ · side ${esc(side)}′ · rear ${esc(rear)}′</text>`;
}

function shareUrl(r) {
  const parts = [slug(r.code_resolver?.jurisdiction), slug(r.code_resolver?.zone_code), slug(r.request?.intended_use), r.id];
  return `${location.origin}/analysis/${parts.join('-')}`;
}
async function copyText(text, message) {
  try {
    await navigator.clipboard.writeText(text);
    statusEl.textContent = message;
  } catch (_) {
    const area = document.createElement('textarea');
    area.value = text;
    document.body.appendChild(area);
    area.select();
    document.execCommand('copy');
    area.remove();
    statusEl.textContent = message;
  }
}

function activateTab(button, focus) {
  document.querySelectorAll('#tabs button').forEach(btn => {
    const selected = btn === button;
    btn.classList.toggle('active', selected);
    btn.setAttribute('aria-selected', String(selected));
    btn.tabIndex = selected ? 0 : -1;
  });
  document.querySelectorAll('.panel').forEach(panel => {
    panel.hidden = panel.dataset.panel !== button.dataset.tab;
  });
  button.scrollIntoView({ behavior: scrollBehavior, block: 'nearest', inline: 'nearest' });
  if (focus !== false) button.focus();
}
document.getElementById('tabs').addEventListener('click', (event) => {
  const button = event.target.closest('button[data-tab]');
  if (button) activateTab(button, false);
});
document.getElementById('tabs').addEventListener('keydown', (event) => {
  const buttons = [...document.querySelectorAll('#tabs button')];
  const index = buttons.indexOf(document.activeElement);
  if (index < 0) return;
  let next = index;
  if (event.key === 'ArrowRight') next = (index + 1) % buttons.length;
  else if (event.key === 'ArrowLeft') next = (index - 1 + buttons.length) % buttons.length;
  else if (event.key === 'Home') next = 0;
  else if (event.key === 'End') next = buttons.length - 1;
  else return;
  event.preventDefault();
  activateTab(buttons[next]);
});

function render(r, wall) {
  drawGauge(r);
  drawEnvelope(r);
  document.getElementById('score').textContent = r.scoring.score.toFixed(0);
  document.getElementById('score-label').textContent = r.scoring.label + ' · ' + r.scoring.method;
  document.getElementById('band').textContent = `${r.scoring.band_low.toFixed(0)}–${r.scoring.band_high.toFixed(0)}`;
  document.getElementById('total-time').textContent = `${(r.timing?.total || 0).toFixed(2)} ms`;
  document.getElementById('client-time').textContent = `(client wall clock ${wall.toFixed(2)} s)`;
  const c = r.code_resolver;
  document.getElementById('parcel-line').textContent = `${c.jurisdiction||'Jurisdiction not resolved'} · ${c.zone_code||'zone unknown'}${c.geocoding&&c.geocoding.matched_address?' · geocoded: '+c.geocoding.matched_address:''}${c.geocoding&&c.geocoding.cache_hit?' · cached geocode':''}`;
  document.getElementById('envelope').textContent = r.buildable_envelope_summary;
  const gaps = document.getElementById('gaps');
  gaps.hidden = !c.data_gaps.length;
  gaps.textContent = c.data_gaps.join(' ');
  document.getElementById('report-link').href = `/api/report/${r.id}`;
  document.getElementById('print-btn').onclick = () => {
    const w = window.open(`/api/report/${r.id}`, '_blank');
    if (w) w.onload = () => w.print();
  };
  document.getElementById('share-btn').onclick = () => copyText(shareUrl(r), 'Shareable link copied to clipboard.');
  document.getElementById('app-version').textContent = r.version || '2.1.0';
  document.getElementById('disclaimers').innerHTML = r.disclaimers.map(d=>`<li>${esc(d)}</li>`).join('');
  const content = buildPanels(r, wall);
  panels.innerHTML = '';
  const fragment = document.createDocumentFragment();
  for (const [key, html] of Object.entries(content)) {
    const panel = document.createElement('div');
    panel.className = 'panel';
    panel.dataset.panel = key;
    panel.id = `panel-${key}`;
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', `tab-${key}`);
    panel.hidden = key !== 'use';
    panel.innerHTML = html;
    fragment.appendChild(panel);
  }
  panels.appendChild(fragment);
  panels.addEventListener('click', (event) => {
    const button = event.target.closest('.copy-citation');
    if (!button) return;
    const cite = citationIndex[Number(button.dataset.cite)];
    if (!cite) return;
    const text = [cite.label, cite.section, cite.effective_date ? `effective ${cite.effective_date}` : '', cite.checked_at ? `checked ${cite.checked_at}` : '', cite.source_url].filter(Boolean).join(' · ');
    copyText(text, 'Citation copied to clipboard.');
  });
  activateTab(document.getElementById('tab-use'), false);
  results.hidden = false;
  results.scrollIntoView({ behavior: scrollBehavior, block: 'start' });
}

document.getElementById('compare-btn').addEventListener('click', async () => {
  const asOf = document.getElementById('compare-asof').value.trim();
  if (!asOf || !lastPayload) {
    document.getElementById('compare-result').textContent = 'Enter an as-of date and run an analysis first.';
    return;
  }
  const target = document.getElementById('compare-result');
  target.textContent = 'Running comparison…';
  try {
    const other = await postAnalysis({ ...lastPayload, as_of: asOf });
    const rows = [
      ['Feasibility score', current.scoring.score.toFixed(0), other.scoring.score.toFixed(0)],
      ['Screening band', `${current.scoring.band_low.toFixed(0)}–${current.scoring.band_high.toFixed(0)}`, `${other.scoring.band_low.toFixed(0)}–${other.scoring.band_high.toFixed(0)}`],
      ['Intended use status', current.use_matrix.intended_use_status, other.use_matrix.intended_use_status],
      ['Geometry checks', String(current.geometry.checks.length), String(other.geometry.checks.length)],
      ['Future-effective changes', String(current.change_watcher.future_effective_count), String(other.change_watcher.future_effective_count)],
      ['Cited atoms', String(current.provenance.citation_count), String(other.provenance.citation_count)]
    ];
    target.innerHTML = table(['Metric', `As of ${esc(current.as_of)}`, `As of ${esc(other.as_of)}`], rows.map(row=>`<tr>${row.map(cell=>`<td>${esc(cell)}</td>`).join('')}</tr>`));
  } catch (err) {
    target.textContent = 'Comparison failed: ' + err.message;
  }
});

const COMMANDS = [
  { label: 'New analysis', icon: 'file', run: () => { document.getElementById('workspace').scrollIntoView({ behavior: scrollBehavior }); form.elements['address'].focus(); } },
  { label: 'Load demo data', icon: 'file', run: loadDemo },
  { label: 'Copy shareable link', icon: 'link', run: () => current && copyText(shareUrl(current), 'Shareable link copied.') },
  { label: 'Compare another as-of date', icon: 'clock', run: () => { document.getElementById('compare-box').open = true; document.getElementById('compare-asof').focus(); } },
  { label: 'Print / save PDF', icon: 'file', run: () => document.getElementById('print-btn').click() },
  { label: 'Open law change register', icon: 'file', run: () => location.href = '/law/changes' },
  { label: 'Open enterprise console', icon: 'shield', run: () => location.href = '/console' },
  { label: 'Open API docs', icon: 'external', run: () => location.href = '/docs' },
  ...[...document.querySelectorAll('#tabs button')].map(btn => ({ label: `Go to ${btn.textContent.trim()}`, icon: 'chevron', run: () => { if (current) { results.hidden = false; activateTab(btn, false); results.scrollIntoView({ behavior: scrollBehavior }); } } }))
];
const palette = document.getElementById('palette');
const paletteInput = document.getElementById('palette-input');
const paletteResults = document.getElementById('palette-results');
function renderPalette() {
  const query = paletteInput.value.trim().toLowerCase();
  const matches = COMMANDS.filter(c => c.label.toLowerCase().includes(query)).slice(0, 9);
  paletteIndex = Math.max(0, Math.min(paletteIndex, Math.max(0, matches.length - 1)));
  paletteResults.innerHTML = matches.map((c, i) => `<li role="option" aria-selected="${i === paletteIndex}"><button type="button" data-command="${i}">${icon(c.icon)} ${esc(c.label)}<kbd>${i === paletteIndex ? '↵' : ''}</kbd></button></li>`).join('');
}
function openPalette() {
  palette.hidden = false;
  paletteOpen = true;
  paletteInput.value = '';
  paletteIndex = 0;
  renderPalette();
  paletteInput.focus();
}
function closePalette() {
  palette.hidden = true;
  paletteOpen = false;
}
document.getElementById('palette-btn').addEventListener('click', openPalette);
palette.addEventListener('click', (event) => {
  if (event.target.hasAttribute('data-close-palette')) closePalette();
  const button = event.target.closest('[data-command]');
  if (button) {
    const query = paletteInput.value.trim().toLowerCase();
    const matches = COMMANDS.filter(c => c.label.toLowerCase().includes(query)).slice(0, 9);
    const command = matches[Number(button.dataset.command)];
    closePalette();
    command?.run();
  }
});
paletteInput.addEventListener('input', () => { paletteIndex = 0; renderPalette(); });
paletteInput.addEventListener('keydown', (event) => {
  const query = paletteInput.value.trim().toLowerCase();
  const matches = COMMANDS.filter(c => c.label.toLowerCase().includes(query)).slice(0, 9);
  if (event.key === 'ArrowDown') { paletteIndex = Math.min(matches.length - 1, paletteIndex + 1); renderPalette(); event.preventDefault(); }
  else if (event.key === 'ArrowUp') { paletteIndex = Math.max(0, paletteIndex - 1); renderPalette(); event.preventDefault(); }
  else if (event.key === 'Enter') { const command = matches[paletteIndex]; if (command) { closePalette(); command.run(); } event.preventDefault(); }
});
document.addEventListener('keydown', (event) => {
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') { event.preventDefault(); paletteOpen ? closePalette() : openPalette(); }
  else if (event.key === 'Escape' && paletteOpen) closePalette();
});
