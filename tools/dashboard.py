"""
tools/dashboard.py

Lightweight local Organizer Dashboard for Bid2Build AI.
Uses Python's built-in ThreadingHTTPServer bound to 127.0.0.1 only.
Mutating endpoints require X-Organizer-Token authentication.
"""

from __future__ import annotations

import json
import os
import secrets
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from tools.human_review import approve_submission, override_score, request_reevaluation
from tools.resource_manager import get_system_metrics


def _load_team_states(output_dir: Path) -> list[dict[str, Any]]:
    teams_dir = output_dir / "teams"
    if not teams_dir.is_dir():
        return []
    states = []
    for f in sorted(teams_dir.glob("*.json")):
        if f.name.endswith("_report.json"):
            continue
        try:
            states.append(json.loads(f.read_text(encoding="utf-8")))
        except (json.JSONDecodeError, OSError):
            continue
    return states


def _load_audit_log(output_dir: Path, limit: int = 100) -> list[dict[str, Any]]:
    log_file = output_dir / "audit_log.jsonl"
    if not log_file.is_file():
        return []
    entries = []
    for line in log_file.read_text(encoding="utf-8", errors="replace").splitlines():
        if line.strip():
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries[-limit:]


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <title>Bid2Build AI — Organizer Dashboard</title>
  <style>
    body { font-family: system-ui, -apple-system, sans-serif; margin: 0; background: #f5f7fb; color: #1e293b; }
    header { background: #0f172a; color: #fff; padding: 16px 24px; display: flex; justify-content: space-between; align-items: center; }
    main { max-width: 1200px; margin: 24px auto; padding: 0 16px; display: grid; gap: 20px; }
    .card { background: #fff; border-radius: 10px; padding: 18px; box-shadow: 0 1px 4px rgba(0,0,0,.08); }
    .grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 12px; }
    .stat { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 12px; }
    .stat .val { font-size: 1.5rem; font-weight: 700; }
    table { width: 100%; border-collapse: collapse; font-size: 0.92rem; }
    th, td { text-align: left; padding: 8px 10px; border-bottom: 1px solid #e2e8f0; }
    th { background: #f8fafc; }
    .badge { padding: 2px 8px; border-radius: 999px; font-size: 0.78rem; font-weight: 600; }
    .ok { background: #dcfce7; color: #166534; }
    .warn { background: #fef3c7; color: #92400e; }
    .err { background: #fee2e2; color: #991b1b; }
    button { background: #2563eb; color: #fff; border: 0; border-radius: 6px; padding: 6px 10px; cursor: pointer; font-size: 0.85rem; }
    button.sec { background: #475569; }
    input { padding: 6px 8px; border: 1px solid #cbd5e1; border-radius: 6px; }
  </style>
</head>
<body>
  <header>
    <div><strong>Bid2Build AI</strong> — Organizer Dashboard</div>
    <div>
      Token: <input id="token" type="password" placeholder="Organizer Token" />
      <button onclick="refreshAll()">Refresh</button>
    </div>
  </header>
  <main>
    <section class="card">
      <h2>Competition &amp; System Resources</h2>
      <div class="grid" id="stats"></div>
    </section>
    <section class="card">
      <h2>Team Evaluations &amp; Manual Review Queue</h2>
      <table>
        <thead><tr><th>Eval ID</th><th>Level</th><th>Status</th><th>Final Score</th><th>Review Flag</th><th>Actions</th></tr></thead>
        <tbody id="teams"></tbody>
      </table>
    </section>
    <section class="card">
      <h2>Audit Log (Recent)</h2>
      <pre id="audit" style="max-height:220px;overflow:auto;background:#0f172a;color:#e2e8f0;padding:12px;border-radius:8px;font-size:0.82rem;"></pre>
    </section>
  </main>
  <script>
    async function refreshAll() {
      const ov = await (await fetch('/api/overview')).json();
      const res = await (await fetch('/api/resources')).json();
      const aud = await (await fetch('/api/audit')).json();
      document.getElementById('stats').innerHTML = `
        <div class="stat"><div>Teams Evaluated</div><div class="val">${ov.total_teams}</div></div>
        <div class="stat"><div>Needs Human Review</div><div class="val">${ov.needs_review_count}</div></div>
        <div class="stat"><div>RAM Used</div><div class="val">${res.ram.used_percent}%</div></div>
        <div class="stat"><div>CPU Used</div><div class="val">${res.cpu.percent}%</div></div>
        <div class="stat"><div>GPU VRAM Free</div><div class="val">${res.gpu.available ? res.gpu.vram_free_mb + ' MB' : 'N/A'}</div></div>
      `;
      document.getElementById('teams').innerHTML = ov.teams.map(t => `
        <tr>
          <td><a href="/reports/teams/${t.eval_id}_report.html" target="_blank">${t.eval_id}</a></td>
          <td>${t.level}</td>
          <td><span class="badge ${t.overall_status==='success'?'ok':(t.overall_status==='partial'?'warn':'err')}">${t.overall_status}</span></td>
          <td>${t.final_score ?? 'incomplete'}</td>
          <td>${t.needs_human_review ? '<span class="badge warn">REVIEW</span>' : 'OK'} (${t.human_review_status || 'pending'})</td>
          <td>
            <button onclick="approve('${t.eval_id}')">Approve</button>
            <button class="sec" onclick="overridePrompt('${t.eval_id}')">Override</button>
          </td>
        </tr>
      `).join('');
      document.getElementById('audit').textContent = JSON.stringify(aud, null, 2);
    }
    async function postAction(url, body) {
      const token = document.getElementById('token').value;
      const r = await fetch(url, {
        method: 'POST',
        headers: {'Content-Type': 'application/json', 'X-Organizer-Token': token},
        body: JSON.stringify(body)
      });
      const data = await r.json();
      if (!r.ok) alert(data.error || 'Action failed');
      refreshAll();
    }
    function approve(evalId) {
      const reviewer = prompt('Reviewer name:', 'organizer') || 'organizer';
      postAction('/api/review/approve', {eval_id: evalId, reviewer, note: 'Approved via dashboard'});
    }
    function overridePrompt(evalId) {
      const category = prompt('Category (design_approach, functionality, topic_specific, innovation, code_readme):');
      if (!category) return;
      const new_score = parseFloat(prompt('New score:'));
      const reason = prompt('Reason for override:');
      const reviewer = prompt('Reviewer name:', 'organizer') || 'organizer';
      if (!reason || Number.isNaN(new_score)) return;
      postAction('/api/review/override', {eval_id: evalId, category, new_score, reason, reviewer});
    }
    refreshAll();
  </script>
</body>
</html>
"""


def create_dashboard_server(
    output_dir: str | Path = "reports",
    host: str = "127.0.0.1",
    port: int = 8765,
    token: str | None = None,
) -> tuple[ThreadingHTTPServer, str]:
    """Create the local Organizer Dashboard HTTP server and return (server, auth_token)."""
    out_path = Path(output_dir).resolve()
    auth_token = token or os.environ.get("BID2BUILD_ORGANIZER_TOKEN") or secrets.token_urlsafe(16)

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format: str, *args: Any) -> None:
            return

        def _send_json(self, code: int, payload: Any) -> None:
            body = json.dumps(payload, indent=2, default=str).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def _read_json(self) -> dict[str, Any]:
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length) if length > 0 else b"{}"
            return json.loads(raw.decode("utf-8"))

        def _is_authorized(self) -> bool:
            supplied = self.headers.get("X-Organizer-Token", "")
            return secrets.compare_digest(supplied, auth_token)

        def do_GET(self) -> None:
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = DASHBOARD_HTML.encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
                return

            if parsed.path == "/api/resources":
                self._send_json(200, get_system_metrics(out_path))
                return

            if parsed.path == "/api/audit":
                self._send_json(200, _load_audit_log(out_path))
                return

            if parsed.path == "/api/overview":
                states = _load_team_states(out_path)
                teams = []
                review_count = 0
                for s in states:
                    ai = s.get("stages", {}).get("ai_judge", {}).get("result", {})
                    needs_rev = bool(ai.get("needs_human_review", False)) if isinstance(ai, dict) else False
                    if needs_rev:
                        review_count += 1
                    final_block = (s.get("scores") or {}).get("final_score") or {}
                    teams.append({
                        "eval_id": s.get("eval_id"),
                        "level": s.get("submission", {}).get("level"),
                        "overall_status": s.get("overall_status"),
                        "final_score": final_block.get("final_score"),
                        "needs_human_review": needs_rev,
                        "human_review_status": (s.get("human_review") or {}).get("status"),
                    })
                self._send_json(200, {
                    "total_teams": len(teams),
                    "needs_review_count": review_count,
                    "teams": teams,
                })
                return

            if parsed.path.startswith("/reports/"):
                rel = parsed.path[len("/reports/"):].lstrip("/")
                target = (out_path / rel).resolve()
                if target.is_relative_to(out_path) and target.is_file():
                    ctype = "text/html; charset=utf-8" if target.suffix == ".html" else "application/json; charset=utf-8"
                    data = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", ctype)
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return

            self._send_json(404, {"error": "Not found"})

        def do_POST(self) -> None:
            if not self._is_authorized():
                self._send_json(401, {"error": "Unauthorized: invalid X-Organizer-Token"})
                return

            parsed = urlparse(self.path)
            try:
                body = self._read_json()
                if parsed.path == "/api/review/approve":
                    res = approve_submission(
                        out_path,
                        body["eval_id"],
                        body["reviewer"],
                        body.get("note", ""),
                    )
                    self._send_json(200, {"status": "ok", "human_review": res.get("human_review")})
                    return

                if parsed.path == "/api/review/override":
                    res = override_score(
                        out_path,
                        body["eval_id"],
                        body["category"],
                        body["new_score"],
                        body["reason"],
                        body["reviewer"],
                    )
                    self._send_json(200, {"status": "ok", "scores": res.get("scores"), "human_review": res.get("human_review")})
                    return

                if parsed.path == "/api/review/reevaluate":
                    res = request_reevaluation(
                        out_path,
                        body["eval_id"],
                        body.get("stage", "all"),
                        body["reason"],
                        body["reviewer"],
                    )
                    self._send_json(200, {"status": "ok", "overall_status": res.get("overall_status")})
                    return

                self._send_json(404, {"error": "Unknown endpoint"})
            except Exception as exc:
                self._send_json(400, {"error": str(exc)})

    server = ThreadingHTTPServer((host, port), Handler)
    return server, auth_token
