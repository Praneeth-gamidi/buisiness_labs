from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel

from api.scope import router as scope_router
from db.repository import scope_repo


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    await scope_repo.init()
    yield


app = FastAPI(
    title="Scope API",
    version="1.0.0",
    description="Task 3 Meeting-to-Scope Multi-Agent API with Task 1 Brain checks, follow-up diffs, and human approval gate.",
    lifespan=lifespan,
)
app.include_router(scope_router, prefix="/api", tags=["scope"])


class HealthResponse(BaseModel):
    status: str


@app.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    """Health check endpoint."""
    return HealthResponse(status="ok")


@app.get("/")
async def root() -> dict[str, str]:
    """Root endpoint."""
    return {"message": "Scope API - Task 3", "ui": "/ui", "docs": "/docs"}


@app.get("/ui", response_class=HTMLResponse)
async def scope_ui() -> str:
    return """<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <title>Meeting to Scope of Work (Task 3)</title>
  <style>
    body { font-family: system-ui, sans-serif; max-width: 1120px; margin: 24px auto; padding: 0 16px; color: #111; }
    .grid { display: grid; grid-template-columns: 1fr 1fr; gap: 16px; }
    .card { border: 1px solid #ddd; border-radius: 8px; padding: 16px; margin-bottom: 16px; background: #fff; }
    textarea, input, select { width: 100%; padding: 8px; margin: 6px 0 12px; box-sizing: border-box; }
    button { padding: 8px 14px; border: none; border-radius: 6px; cursor: pointer; background: #111; color: #fff; }
    button.approve { background: #2b8a3e; }
    button.secondary { background: #495057; }
    pre { white-space: pre-wrap; background: #f8f9fa; padding: 12px; border-radius: 6px; }
    .badge { display: inline-block; padding: 2px 8px; border-radius: 4px; font-size: 12px; background: #e9ecef; margin-right: 6px; }
    .builtin { background: #d3f9d8; }
    .custom { background: #fff3bf; }
  </style>
</head>
<body>
  <h1>Meeting to Scope of Work (Task 3)</h1>
  <p>Multi-agent scoping pipeline connected to Task 1 Knowledge Brain. Nothing exports until a human approves.</p>
  <div class="grid">
    <div class="card">
      <h2>1. Load or Paste Meeting Transcript</h2>
      <label>Bundled Sample Transcripts:</label>
      <select id="samples" onchange="loadSample()"><option value="">-- Choose sample --</option></select>
      <label>Meeting ID (reuse same ID for follow-up meeting diff):</label>
      <input id="meetingId" value="client-oakwood-01" />
      <label>Client Name:</label>
      <input id="clientName" value="Oakwood Local Directory" />
      <label>Transcript:</label>
      <textarea id="transcript" rows="12" placeholder="Paste meeting transcript..."></textarea>
      <div style="display:flex; gap:8px;">
        <button onclick="processMeeting()">Process Initial Meeting</button>
        <button class="secondary" onclick="processFollowup()">Process Follow-Up (Diff)</button>
      </div>
    </div>
    <div class="card">
      <h2>2. Scopes & Approval Queue</h2>
      <button class="secondary" onclick="refreshScopes()">Refresh</button>
      <div id="scopeList" style="margin-top:12px;"></div>
    </div>
  </div>
  <div id="detail" class="card" style="display:none;"></div>
  <script>
    let samples = [];
    async function init() {
      const r = await fetch('/api/sample-transcripts');
      samples = await r.json();
      const sel = document.getElementById('samples');
      samples.forEach((s, idx) => {
        const opt = document.createElement('option');
        opt.value = idx; opt.textContent = s.filename;
        sel.appendChild(opt);
      });
      await refreshScopes();
    }
    function loadSample() {
      const idx = document.getElementById('samples').value;
      if (idx !== '') document.getElementById('transcript').value = samples[idx].transcript;
    }
    async function processMeeting() {
      const r = await fetch('/api/process-meeting', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({
          meeting_id: document.getElementById('meetingId').value,
          client_name: document.getElementById('clientName').value,
          transcript: document.getElementById('transcript').value
        })
      });
      const data = await r.json();
      if (!r.ok) return alert(data.detail || 'Error');
      showDetail(data.scope, data.diff);
      await refreshScopes();
    }
    async function processFollowup() {
      const mid = document.getElementById('meetingId').value;
      const r = await fetch('/api/meetings/' + encodeURIComponent(mid) + '/diff', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({ transcript: document.getElementById('transcript').value })
      });
      const data = await r.json();
      if (!r.ok) return alert(data.detail || 'Error');
      showDetail(data.scope, data.diff);
      await refreshScopes();
    }
    async function refreshScopes() {
      const r = await fetch('/api/scopes');
      const scopes = await r.json();
      const box = document.getElementById('scopeList');
      box.innerHTML = scopes.map(s => `
        <div style="border-bottom:1px solid #eee;padding:8px 0;">
          <b>#${s.id} ${s.meeting_id} (v${s.version})</b> —
          ${s.total_hours_low}-${s.total_hours_high}h ($${s.total_price_low}-$${s.total_price_high})
          <span class="badge">${s.is_approved ? 'APPROVED' : 'PENDING APPROVAL'}</span>
          <button class="secondary" onclick="viewScope(${s.id})">Inspect</button>
        </div>`).join('') || '<p>No scopes yet.</p>';
    }
    async function viewScope(id) {
      const s = await (await fetch('/api/scopes/' + id)).json();
      const dRes = await fetch('/api/scopes/' + id + '/diff');
      const d = dRes.ok ? await dRes.json() : null;
      showDetail(s, d);
    }
    async function approveScope(id) {
      const s = await (await fetch('/api/scopes/' + id + '/approve', {method:'POST'})).json();
      showDetail(s, null);
      await refreshScopes();
    }
    async function exportScope(id) {
      const r = await fetch('/api/scopes/' + id + '/export');
      const data = await r.json();
      if (!r.ok) return alert(data.detail);
      alert('Exported approved proposal for ' + data.meeting_id + ' v' + data.version);
    }
    function showDetail(s, diff) {
      const el = document.getElementById('detail');
      el.style.display = 'block';
      const itemsHtml = s.scope_items.map(i => `
        <li><span class="badge ${i.implementation_type === 'built_in_config' ? 'builtin' : 'custom'}">${i.implementation_type}</span>
        <b>${i.title}</b>: ${i.hours_low}-${i.hours_high}h ($${i.price_low}-$${i.price_high}) — ${i.description}</li>`).join('');
      const qHtml = (s.clarifying_questions || []).map(q => `<li><b>[${q.requirement_id}]</b> ${q.question}</li>`).join('');
      const diffHtml = diff ? `
        <h3>Follow-Up Meeting Diff (Extra Quote: $${diff.extra_quote})</h3>
        <pre>${JSON.stringify(diff, null, 2)}</pre>` : '';
      el.innerHTML = `
        <h2>Scope #${s.id} — ${s.meeting_id} v${s.version} (${s.is_approved ? 'APPROVED' : 'PENDING HUMAN APPROVAL'})</h2>
        <div style="display:flex;gap:8px;margin-bottom:12px;">
          ${s.is_approved ? '' : `<button class="approve" onclick="approveScope(${s.id})">Approve Scope</button>`}
          <button onclick="exportScope(${s.id})">Export Client Proposal</button>
        </div>
        <h3>Scope Items</h3><ul>${itemsHtml}</ul>
        <h3>Clarifying Questions</h3><ul>${qHtml || '<li>None</li>'}</ul>
        ${diffHtml}
        <h3>Proposal Preview</h3><pre>${s.proposal_markdown}</pre>`;
    }
    init();
  </script>
</body>
</html>"""


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8002)
