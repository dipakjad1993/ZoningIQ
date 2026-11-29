const form = document.getElementById('analyze-form');
const errorBox = document.getElementById('error');
const results = document.getElementById('results');
const panels = document.getElementById('panels');
const progress = document.getElementById('progress');
const elapsedEl = document.getElementById('elapsed');
const statusEl = document.getElementById('progress-status');
const fillEl = document.getElementById('progress-fill');
const stageList = document.getElementById('stage-list');
const runBtn = document.getElementById('run-btn');
let current = null;
let timerHandle = null;
let stageHandle = null;

const numberFields = ['proposed_sf','stories','height_ft','lot_area_sf','lot_width_ft','lot_depth_ft','front_setback_ft','side_setback_ft','rear_setback_ft','existing_primary_sf'];
const scopeFields = ['proposed_structure', ...numberFields];

const STAGES = [
  ['CodeResolver.resolve', 'Geocode (cached), match jurisdiction, join parcel, resolve district'],
  ['UseMatrix.build', 'Build permitted / conditional / prohibited use rows with citations'],
  ['Geometry.evaluate', 'Test setbacks, FAR, coverage, height; compute buildable envelope'],
  ['Adu.build', 'Apply CA state-law floors and ceilings, JADU, conversions, AB 956'],
  ['Precedent.build', 'Rank similar local cases and compute Wilson band'],
  ['PermitHistory.build', 'Join permits by parcel and check close-out status'],
  ['ChangeWatcher.build', 'Flag ordinances affecting the district or use at as-of date'],
  ['Overlays.build', 'Screen historic, coastal, flood, wildfire and airport overlays'],
  ['Fees.build', 'Apply 750 sf exemption and SB 1117 marginal fee basis'],
  ['AdUCombinations.build', 'Enumerate section 66323 three-unit configurations'],
  ['Scoring.score', 'Role-weighted composite and heuristic confidence band'],
  ['Report.variance_brief', 'Assemble variance brief, claim checks and disclaimers'],
  ['Calibration.report', 'Check held-out band coverage'],
  ['_provenance', 'Summarise citation freshness and verification classes'],
  ['persistence', 'Persist analysis, fact atoms and audit record']
];

document.getElementById('claim-preset').addEventListener('change', (event) => {
  const value = event.target.value;
  if (!value) return;
  const area = form.elements['agent_claims'];
  const lines = area.value.split('\n').map(s => s.trim()).filter(Boolean);
  if (!lines.includes(value)) lines.push(value);
  area.value = lines.join('\n');
  event.target.value = '';
});

document.getElementById('demo-btn').addEventListener('click', () => {
  const values = { address:'200 N Spring St', city:'Los Angeles', state:'CA', apn:'DEMO-LA-001', jurisdiction:'Los Angeles', zone_code_override:'R1', as_of:'2026-11-29', intended_use:'ADU', proposed_structure:'detached_adu', proposed_sf:900, stories:1, height_ft:16, lot_area_sf:5200, lot_width_ft:50, lot_depth_ft:104, side_setback_ft:4, rear_setback_ft:4, front_setback_ft:20, existing_primary_sf:1600, agent_claims:'You can definitely add an ADU and rent it on Airbnb.' };
  for (const [key, value] of Object.entries(values)) {
    const el = form.elements[key];
    if (el) el.value = value;
  }
});

function startProgress() {
  errorBox.hidden = true;
  results.hidden = true;
  progress.hidden = false;
  stageList.innerHTML = STAGES.map(([name, detail], i) =>
    `<li data-stage="${i}"><span class="stage-name">${esc(name)}</span><span class="muted"> — ${esc(detail)}</span><span class="stage-state">queued</span></li>`
  ).join('');
  const started = performance.now();
  elapsedEl.textContent = '0.00s';
  statusEl.textContent = 'Waiting for the server. Backend stage timings appear after completion.';
  fillEl.style.width = '12%';
  fillEl.classList.add('indeterminate');
  timerHandle = setInterval(() => {
    elapsedEl.textContent = ((performance.now() - started) / 1000).toFixed(2) + 's';
  }, 50);
  return started;
}

function stopProgress(started, ok, timing) {
  if (timerHandle) clearInterval(timerHandle);
  if (stageHandle) clearInterval(stageHandle);
  timerHandle = stageHandle = null;
  const elapsed = (performance.now() - started) / 1000;
  fillEl.classList.remove('indeterminate');
  stageList.querySelectorAll('li').forEach((node, i) => {
    const name = STAGES[i][0];
    const ms = timing && typeof timing[name] === 'number' ? timing[name] : null;
    const persisted = name === 'persistence' && timing && typeof timing.persistence === 'number';
    const measured = ms !== null || persisted;
    node.className = ok ? (measured ? 'done' : 'queued') : 'failed';
    node.querySelector('.stage-state').textContent = ok
      ? (measured ? `${ms === null ? timing.persistence : ms} ms` : 'not run')
      : 'stopped';
  });
  fillEl.style.width = '100%';
  statusEl.textContent = ok
    ? `Completed in ${elapsed.toFixed(2)}s (wall clock). Stage timings are measured server-side.`
    : 'Failed';
  elapsedEl.textContent = `${elapsed.toFixed(2)}s`;
  return elapsed;
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const started = startProgress();
  runBtn.disabled = true;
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
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 30000);
    let response;
    try {
      response = await fetch('/api/analyze', {
        method:'POST', headers:{'Content-Type':'application/json'},
        body:JSON.stringify(payload), signal: controller.signal
      });
    } finally {
      clearTimeout(timeout);
    }
    if (!response.ok) {
      const text = await response.text();
      let detail = text.slice(0, 300) || response.statusText;
      try { detail = JSON.parse(text).detail || detail; } catch (_) { detail = detail || response.statusText; }
      throw new Error(detail);
    }
    current = await response.json();
    const wall = stopProgress(started, true, current.timing);
    render(current, wall);
  } catch (err) {
    stopProgress(started, false);
    errorBox.textContent = 'Analysis failed: ' + err.message;
    errorBox.hidden = false;
  } finally {
    runBtn.disabled = false;
  }
});

function esc(value) {
  return String(value ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
function pill(value) { return `<span class="pill ${esc(value)}">${esc(String(value).replaceAll('_',' '))}</span>`; }
function safeUrl(value) {
  const raw = String(value ?? '');
  return /^https?:\/\//i.test(raw) ? raw : null;
}
function table(head, rows) {
  if (!rows.length) return '<p class="muted">No data available for this section.</p>';
  return `<table><thead><tr>${head.map(h=>`<th>${esc(h)}</th>`).join('')}</tr></thead><tbody>${rows.join('')}</tbody></table>`;
}
function citationLine(c) {
  const url = safeUrl(c.source_url);
  const link = url ? ` <a href="${esc(url)}" target="_blank" rel="noopener">source</a>` : '';
  return `${esc(c.label)}${link}${c.section ? ' · '+esc(c.section) : ''}${c.effective_date ? ' · eff. '+esc(c.effective_date) : ''}${c.checked_at ? ' · checked '+esc(c.checked_at.slice(0,10)) : ''} <span class="pill ${esc(c.verification)}">${esc(c.verification)}</span>`;
}

function backendPanel(r, wall) {
  const timing = r.timing || {};
  const total = timing['total'] || 0;
  const rows = STAGES.map(([name, detail]) => {
    const ms = timing[name];
    const share = (typeof ms === 'number' && total) ? Math.round((ms / total) * 100) : 0;
    return `<tr><td>${esc(name)}</td><td class="small">${esc(detail)}</td><td>${ms === undefined ? '—' : Number(ms).toFixed(2) + ' ms'}</td><td>${ms === undefined ? '—' : share + '%'}</td></tr>`;
  });
  return `<div class="callout"><strong>Server total:</strong> ${total.toFixed(2)} ms &middot; <strong>Client wall clock:</strong> ${wall.toFixed(2)} s &middot; ${r.provenance.citation_count} cited atoms &middot; ${r.provenance.stale_count} stale</div>` +
    `<p class="muted">These are measured with <code>time.perf_counter()</code> inside <code>app/services/analysis.py</code> on every request. Network time and UI rendering are not included.</p>` +
    table(['Function','What it does','Time','Share'], rows);
}

function buildPanels(r, wall) {
  const use = table(['Use','Status','Code section','Citation'], r.use_matrix.rows.map(x=>`<tr><td>${esc(x.use)}</td><td>${pill(x.status)}</td><td>${esc(x.code_section)}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const geom = table(['Dimension','Limit','Proposed','Result','Margin','Source'], r.geometry.checks.map(x=>`<tr><td>${esc(x.dimension)}</td><td>${esc(x.limit)}</td><td>${esc(x.proposed)}</td><td>${pill(x.verdict)}</td><td>${esc(x.margin)}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const adu = table(['Rule','Requirement','Observed','Result','Source'], r.adu.checks.map(x=>`<tr><td>${esc(x.rule)}</td><td>${esc(x.requirement)}</td><td>${esc(x.observed)}</td><td>${pill(String(x.passed))}</td><td class="small">${x.citation?citationLine(x.citation):''}</td></tr>`));
  const killers = r.adu.application_killers.length ? `<h3>Application conditions</h3>` + table(['Condition','Assessment','Detail'], r.adu.application_killers.map(k=>`<tr><td>${esc(k.label)}</td><td>${pill(k.assessment)}</td><td>${esc(k.detail)}</td></tr>`)) : '';
  const prec = `<div class="callout"><strong>Band:</strong> ${r.precedent.approval_low!==null?Math.round(r.precedent.approval_low*100)+'–'+Math.round(r.precedent.approval_high*100)+'%':'not reported'} &middot; n=${r.precedent.sample_size} &middot; ${esc(r.precedent.confidence_label)}</div><p>${esc(r.precedent.brief)}</p>` + table(['Case','Type','Use','Outcome','Year','Similarity','Verification'], r.precedent.cases.map(c=>`<tr><td>${esc(c.case_number)}</td><td>${esc(c.case_type)}</td><td>${esc(c.requested_use)}</td><td>${esc(c.outcome)}</td><td>${esc(c.decision_year)}</td><td>${c.similarity.toFixed(2)}</td><td><span class="pill ${esc(c.verification)}">${esc(c.verification)}</span></td></tr>`));
  const permits = `<p>${esc(r.permit_history.note)}</p>` + table(['Permit','Type','Status','Issued','Closed','Description'], r.permit_history.permits.map(p=>`<tr><td>${esc(p.permit_number)}</td><td>${esc(p.permit_type)}</td><td>${esc(p.status)}</td><td>${esc(p.issued_date)}</td><td>${esc(p.closed_date)}</td><td>${esc(p.description)}</td></tr>`));
  const changes = r.change_watcher.changes.length ? `<p class="muted">${r.change_watcher.future_effective_count} of ${r.change_watcher.flagged_count} change(s) take effect after ${esc(r.as_of)}.</p>` + table(['Ordinance','Bill','Status','Effective','In effect','Relevance','Summary'], r.change_watcher.changes.map(c=>`<tr><td>${esc(c.title)}</td><td>${esc(c.bill_number||'—')}</td><td>${esc(c.status)}</td><td>${esc(c.effective_on||c.changed_on)}</td><td>${c.in_effect_on_as_of?'yes':'no'}</td><td>${esc(c.relevance)}</td><td>${esc(c.summary)}</td></tr>`)) : '<p class="muted">No watch items matched this parcel.</p>';
  const claims = r.claim_checks.length ? table(['Claim','Assessment','Evidence'], r.claim_checks.map(c=>`<tr><td>${esc(c.claim)}</td><td>${esc(c.assessment)}</td><td>${esc(c.evidence)}</td></tr>`)) : '<p class="muted">No agent claims supplied.</p>';
  const sources = `<div class="callout warn">${r.provenance.citation_count} cited atom(s) · ${r.provenance.stale_count} stale · ${r.provenance.illustrative_count} illustrative · oldest checked ${esc(r.provenance.oldest_checked_at||'unknown')}. Not real-time.</div>` + table(['Source','Section','Effective','Checked','Verification'], r.sources.map(c=>`<tr><td>${citationLine(c)}</td><td>${esc(c.section)}</td><td>${esc(c.effective_date)}</td><td class="small">${esc(c.checked_at)}</td><td><span class="pill ${esc(c.verification)}">${esc(c.verification)}</span></td></tr>`));
  const overlays = r.overlays.overlays.length ? table(['Overlay','Status','Note'], r.overlays.overlays.map(o=>`<tr><td>${esc(o.overlay)}</td><td>${esc(o.status)}</td><td>${esc(o.note)}</td></tr>`)) : '<p class="muted">No overlays flagged.</p>';
  const fees = `<p>${esc(r.fees.note)}</p><p class="small">${esc(r.fees.method)}</p>`;
  const combos = `<p>${esc(r.adu_combinations.note)}</p>` + table(['Configuration','Units','Available'], r.adu_combinations.configurations.map(c=>`<tr><td>${esc(c.name)}</td><td>${c.units}</td><td>${c.available?'yes':'not yet in effect'}</td></tr>`));
  const str = r.short_term_rental || {};
  const strPanel = `<p>${esc(str.note || 'No STR rule module loaded.')}</p>` + table(['Requirement','Detail','Source'], (str.rules||[]).map(x=>`<tr><td>${esc(x.requirement)}</td><td>${esc(x.detail)}</td><td>${x.source_url?`<a href="${esc(x.source_url)}" target="_blank" rel="noopener noreferrer">official guidance</a>`:'—'}</td></tr>`));
  return { use, geometry:geom+`<p class="small">${esc(r.geometry.plain_language)}</p>`+overlays, adu:adu+killers+fees+combos+`<h3>Short-term rental rules</h3>`+strPanel, precedent:prec, permits, changes, claims, sources, backend:backendPanel(r, wall) };
}

function render(r, wall) {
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
  document.getElementById('disclaimers').innerHTML = r.disclaimers.map(d=>`<li>${esc(d)}</li>`).join('');
  const content = buildPanels(r, wall);
  panels.innerHTML = '';
  for (const [key, html] of Object.entries(content)) {
    const panel = document.createElement('div');
    panel.className = 'panel';
    panel.dataset.panel = key;
    panel.id = `panel-${key}`;
    panel.setAttribute('role', 'tabpanel');
    panel.setAttribute('aria-labelledby', `tab-${key}`);
    panel.hidden = key !== 'use';
    panel.innerHTML = html;
    panels.appendChild(panel);
  }
  for (const btn of document.querySelectorAll('#tabs button')) {
    btn.onclick = () => {
      document.querySelectorAll('#tabs button').forEach(b=>{
        b.classList.remove('active');
        b.setAttribute('aria-selected', 'false');
      });
      btn.classList.add('active');
      btn.setAttribute('aria-selected', 'true');
      document.querySelectorAll('.panel').forEach(p=>p.hidden = p.dataset.panel!==btn.dataset.tab);
      btn.focus();
    };
  }
  results.hidden = false;
  results.scrollIntoView({ behavior:'smooth', block:'start' });
  document.getElementById('tab-use').focus();
}
