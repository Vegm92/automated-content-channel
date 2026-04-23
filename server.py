"""
Minimal command center - no Flask needed.
Run: python server.py
Open: http://localhost:8000
"""

import http.server
import json
import os
import socketserver
import subprocess
from pathlib import Path
from urllib.parse import urlparse, parse_qs
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parent
load_dotenv(BASE / ".env")

PORT = 8000


def get_runs():
    """List run directories, newest first."""
    runs_dir = BASE / "runs"
    if not runs_dir.exists():
        return []
    runs = []
    for d in runs_dir.iterdir():
        if d.is_dir() and d.name != ".gitkeep":
            runs.append(d.name)
    runs.sort(reverse=True)
    return runs


def load_json(path):
    """Load JSON file."""
    if not path.exists():
        return {}
    with open(path) as f:
        return json.load(f)


def get_latest_run():
    """Get the most recent run's data."""
    runs = get_runs()
    if not runs:
        return None, {}
    latest = runs[0]
    run_dir = BASE / "runs" / latest
    return latest, {
        "production_pack": load_json(run_dir / "production_pack.json"),
        "top_brief": load_json(run_dir / "top_brief.json"),
    }


def get_latest_run_dir():
    """Get path to latest run directory."""
    runs = get_runs()
    if not runs:
        return None
    return BASE / "runs" / runs[0]


AGENT_NAMES = {
    "agent1": "Trend Scout",
    "agent2": "Script Strategy",
    "agent3": "Visual Production",
}


def run_single_agent_section(agent_id, name, topic, detail=False):
    """Run a single agent and return structured data."""
    cmd = ["python", "run_pipeline.py", agent_id]
    if topic:
        cmd.extend(["--topic", topic])
    
    env = os.environ.copy()
    result = subprocess.run(cmd, cwd=BASE, capture_output=True, text=True, env=env)
    
    run_dir = get_latest_run_dir()
    if not run_dir:
        return {"agent": name, "status": "error", "summary": "No run directory found", "details": None}
    
    if agent_id == "agent1":
        brief = load_json(run_dir / "top_brief.json")
        all_briefs = load_json(run_dir / "trend_briefs.json")
        return {
            "agent": name,
            "status": "ok",
            "summary": f"Topic: {brief.get('topic', 'N/A')} (score: {brief.get('score', 'N/A')})",
            "details": brief if detail else None,
            "all_briefs": all_briefs if detail else None
        }
    elif agent_id == "agent2":
        prod_brief = load_json(run_dir / "production_brief.json")
        shots = prod_brief.get("shots", [])
        return {
            "agent": name,
            "status": "ok",
            "summary": f"Hook: {prod_brief.get('hook', '')[:60]}... ({len(shots)} shots)",
            "details": prod_brief if detail else None
        }
    elif agent_id == "agent3":
        prod_pack = load_json(run_dir / "production_pack.json")
        return {
            "agent": name,
            "status": "ok",
            "summary": f"{len(prod_pack.get('shots', []))} shots → {prod_pack.get('title', 'N/A')}",
            "details": prod_pack if detail else None
        }
    return {"agent": name, "status": "unknown", "summary": "", "details": None}


def run_pipeline_json(topic=""):
    """Run full pipeline and return structured JSON."""
    sections = []
    for agent_id, name in AGENT_NAMES.items():
        section = run_single_agent_section(agent_id, name, topic, detail=True)
        sections.append(section)
    return {"sections": sections}


def run_agent_json(agent, topic=""):
    """Run single agent and return structured JSON."""
    name = AGENT_NAMES.get(agent, agent)
    section = run_single_agent_section(agent, name, topic, detail=True)
    return {"sections": [section]}


HTML = """<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Content Pipeline</title>
    <style>
        * { box-sizing: border-box; margin: 0; padding: 0; }
        body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #0d1117; color: #e6edf3; line-height: 1.6; padding: 20px; }
        h1 { font-size: 24px; margin-bottom: 20px; }
        .card { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 20px; margin-bottom: 20px; }
        h2 { font-size: 18px; color: #58a6ff; margin-bottom: 15px; }
        .btn { display: inline-block; padding: 10px 20px; border-radius: 6px; text-decoration: none; font-weight: 500; cursor: pointer; border: none; margin-right: 10px; margin-bottom: 10px; }
        .btn-primary { background: #238636; color: #fff; }
        .btn-primary:hover { background: #2ea043; }
        .btn-secondary { background: #21262d; color: #c9d1d9; border: 1px solid #30363d; }
        .btn-secondary:hover { background: #30363d; }
        input, select { background: #0d1117; color: #e6edf3; border: 1px solid #30363d; padding: 10px; border-radius: 6px; }
        .row { display: flex; gap: 10px; flex-wrap: wrap; align-items: center; margin-bottom: 15px; }
        #output { background: #161b22; border: 1px solid #30363d; border-radius: 6px; padding: 15px; font-family: monospace; font-size: 13px; max-height: 400px; overflow-y: auto; white-space: pre-wrap; display: none; }
        .shot-card { background: #21262d; border-radius: 6px; padding: 15px; margin-bottom: 15px; }
        .shot-header { display: flex; justify-content: space-between; margin-bottom: 10px; color: #58a6ff; }
        .run-date { font-weight: 600; }
        table { width: 100%; border-collapse: collapse; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid #30363d; }
        th { color: #8b949e; font-weight: 500; }
    </style>
</head>
<body>
    <h1>Content Pipeline</h1>
    
    <div class="card">
        <h2>Run Pipeline</h2>
        <p style="color:#8b949e;margin-bottom:15px;">
            Run agents: Trend Scout (finds topics) → Script Strategy (creates script) → Visual Production (generates media)
        </p>
        <div class="row">
            <button class="btn btn-primary" onclick="runPipeline('')">Run Full Pipeline</button>
            <button class="btn btn-secondary" onclick="runPipeline('agent1')">1. Trend Scout</button>
            <button class="btn btn-secondary" onclick="runPipeline('agent2')">2. Script Strategy</button>
            <button class="btn btn-secondary" onclick="runPipeline('agent3')">3. Visual Production</button>
        </div>
        <div class="row">
            <select id="topic">
                <option value="">-- Select Topic --</option>
                <option value="AI">AI / Tech</option>
                <option value="gaming">Gaming</option>
                <option value="sports">Sports</option>
                <option value="music">Music</option>
                <option value="food">Food</option>
                <option value="fashion">Fashion</option>
                <option value="movies">Movies</option>
                <option value="science">Science</option>
            </select>
            <input type="text" id="customTopic" placeholder="Or custom topic..." style="flex:1;min-width:200px;">
            <button class="btn btn-primary" onclick="runWithTopic()">Run with Topic</button>
        </div>
        <div id="output"></div>
    </div>

    <div class="card">
        <h2>Latest Run: """ + (get_runs()[0] if get_runs() else "None") + """</h2>
        <div id="latestContent"></div>
    </div>

    <script>
        async function runPipeline(agent) {
            var topic = document.getElementById('customTopic').value || document.getElementById('topic').value;
            var url = '/run';
            if (agent) url += '?agent=' + agent;
            if (topic) url += (url.includes('?') ? '&' : '?') + 'topic=' + encodeURIComponent(topic);
            
            document.getElementById('output').innerHTML = '<p style="color:#58a6ff;">Running...</p>';
            
            try {
                var resp = await fetch(url);
                var data = await resp.json();
                addSections(data);
                loadLatest();
            } catch(e) {
                document.getElementById('output').innerHTML = '<p style="color:#f85149;">Error: ' + e.message + '</p>';
            }
        }

        function runWithTopic() {
            runPipeline('');
        }

        function addSections(data) {
            var container = document.getElementById('output');
            container.style.display = 'block';
            container.innerHTML = '';
            
            console.log('addSections called with', data.sections.length, 'sections');
            
            data.sections.forEach(function(section, i) {
                console.log('Rendering section:', section.agent, section.status);
                var id = 'section-' + Date.now() + '-' + i;
                var html = `<div class="agent-section" style="margin-bottom:15px;border:1px solid #30363d;border-radius:6px;overflow:hidden;">
                    <div class="agent-header" onclick="toggleSection('${id}')" style="background:#161b22;padding:12px;cursor:pointer;display:flex;justify-content:space-between;align-items:center;" data-expanded="true">
                        <span><strong style="color:#58a6ff;">${section.agent}</strong></span>
                        <span style="color:#8b949e;font-size:12px;">${section.summary} <span style="color:#484f58;">▼</span></span>
                    </div>
                    <div class="agent-body" id="${id}" style="padding:12px;background:#0d1117;display:block;">`;
                
                if (section.status === 'ok' && section.details) {
                    if (section.agent === 'Trend Scout') {
                        html += renderTrendScout(section.details, section.all_briefs);
                    } else if (section.agent === 'Script Strategy') {
                        html += renderScriptStrategy(section.details);
                    } else if (section.agent === 'Visual Production') {
                        html += renderVisualProduction(section.details);
                    }
                } else {
                    html += `<p style="color:#f85149;">Status: ${section.status || 'error'}</p>
                           <p style="color:#8b949e;">${section.summary}</p>`;
                }
                
                html += '</div></div>';
                container.innerHTML += html;
            });
        }

        function toggleSection(id) {
            var el = document.getElementById(id);
            if (!el) return;
            var header = el.previousElementSibling;
            var arrow = header.querySelector('span:last-child span');
            if (el.style.display === 'none') {
                el.style.display = 'block';
                header.setAttribute('data-expanded', 'true');
                arrow.textContent = '▼';
            } else {
                el.style.display = 'none';
                header.setAttribute('data-expanded', 'false');
                arrow.textContent = '▶';
            }
        }

        function renderTrendScout(details, allBriefs) {
            var html = '<table style="width:100%;">';
            html += '<tr><th style="text-align:left;width:80px;">Topic</th><td style="color:#e6edf3;">' + (details.topic || '') + '</td></tr>';
            html += '<tr><th>Score</th><td style="color:#7ee787;">' + (details.score || '') + '</td></tr>';
            html += '<tr><th>Angle</th><td style="color:#8b949e;">' + (details.angle || '') + '</td></tr>';
            html += '<tr><th>Emotion</th><td>' + (details.target_emotion || '') + '</td></tr>';
            html += '<tr><th>Skill</th><td>' + (details.skill_name || '') + '</td></tr>';
            html += '</table>';
            
            if (allBriefs && allBriefs.length > 0) {
                html += '<p style="margin-top:15px;color:#8b949e;font-weight:500;">All Topics (' + allBriefs.length + '):</p>';
                html += '<div style="max-height:200px;overflow-y:auto;">';
                allBriefs.forEach(function(b, i) {
                    html += '<div style="padding:8px;border-bottom:1px solid #21262d;font-size:13px;">';
                    html += '<span style="color:#58a6ff;">' + (i+1) + '.</span> ';
                    html += '<strong>' + b.topic + '</strong>';
                    html += '<span style="color:#484f58;"> (score: ' + b.score + ')</span>';
                    html += '</div>';
                });
                html += '</div>';
            } else {
                html += '<p style="margin-top:15px;color:#8b949e;">No additional topics found.</p>';
            }
            return html;
        }

        function renderScriptStrategy(details) {
            var html = '<p style="margin-bottom:10px;"><strong>Hook:</strong> ' + (details.hook || '') + '</p>';
            html += '<p style="margin-bottom:10px;"><strong>Title:</strong> ' + (details.title || '') + '</p>';
            html += '<p style="color:#8b949e;margin-bottom:10px;">' + (details.description || '') + '</p>';
            html += '<p style="margin-bottom:10px;"><strong>Tags:</strong> ' + ((details.tags || []).join(', ')) + '</p>';
            
            var shots = details.shots || [];
            html += '<p style="margin-top:15px;margin-bottom:10px;"><strong>Shots (' + shots.length + '):</p>';
            shots.forEach(function(s, i) {
                html += '<div style="padding:10px;margin-bottom:8px;background:#161b22;border-radius:4px;">';
                html += '<div style="color:#58a6ff;font-size:12px;margin-bottom:5px;">Shot ' + (i+1) + ' - ' + s.duration_seconds + 's</div>';
                html += '<div><strong>Subject:</strong> ' + s.subject + '</div>';
                html += '<div style="color:#8b949e;font-size:12px;"><strong>Camera:</strong> ' + s.camera_preset + '</div>';
                html += '<div style="color:#8b949e;font-size:12px;"><strong>Prompt:</strong> ' + s.image_prompt + '</div>';
                html += '</div>';
            });
            return html;
        }

        function renderVisualProduction(details) {
            return renderScriptStrategy(details);
        }

        async function loadLatest() {
            try {
                var resp = await fetch('/latest');
                var data = await resp.json();
                var html = '';
                var pack = data.production_pack;
                if (pack && pack.shots) {
                    html += '<p style="margin-bottom:10px;"><strong>' + (pack.title || '') + '</strong></p>';
                    html += '<p style="color:#8b949e;margin-bottom:15px;">' + (pack.hook || '') + '</p>';
                    html += '<p style="color:#8b949e;margin-bottom:10px;">' + pack.shots.length + ' shots</p>';
                    for (var i = 0; i < pack.shots.length; i++) {
                        var s = pack.shots[i];
                        html += '<div class="shot-card"><div class="shot-header"><span>Shot ' + (i+1) + '/' + pack.shots.length + '</span><span>' + s.duration_seconds + 's</span></div><p><strong>Subject:</strong> ' + s.subject + '</p><p style="color:#8b949e;font-size:13px;"><strong>Prompt:</strong> ' + s.image_prompt + '</p></div>';
                    }
                }

                document.getElementById('latestContent').innerHTML = html;
            } catch(e) {
                console.log(e);
            }
        }

        loadLatest();
    </script>
</body>
</html>"""


class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        
        if parsed.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(HTML.encode())
        
        elif parsed.path == "/latest":
            latest, data = get_latest_run()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(data).encode())
        
        elif parsed.path == "/run":
            params = parse_qs(parsed.query)
            agent = params.get("agent", [""])[0]
            topic = params.get("topic", [""])[0]
            
            output = run_agent_json(agent, topic) if agent else run_pipeline_json(topic)
            
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(output).encode())
        
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        print(f"{self.address_string()} - {format % args}")


print(f"Server at http://localhost:{PORT}")
print("Press Ctrl+C to stop")

with socketserver.TCPServer(("", PORT), Handler) as httpd:
    httpd.serve_forever()