"""ComfyUI control panel on Modal.

Password-protected web page that edits the GitHub repo (models.py, plugins.py)
and triggers the existing GitHub Actions workflows (deploy.yml, stop.yml).

Needs Modal secret "comfy-control-secret" with keys:
  GITHUB_TOKEN    fine-grained token, repo Contents + Actions read/write
  PANEL_PASSWORD  password for the panel (username: anything)
"""

import base64
import html
import json
import os
import re
import secrets as pysecrets
import urllib.parse

import modal

app = modal.App("comfy-control")
image = modal.Image.debian_slim(python_version="3.12").pip_install(
    "fastapi[standard]", "httpx"
)

REPO = "xbeast/modal-comfyui"
BRANCH = "main"
GPUS = ["L4", "A10", "L40S", "A100-40GB", "A100-80GB", "RTX-PRO-6000", "H100", "H200", "B200"]
DEFAULT_GPU = "L40S"
CANVAS = "https://sunil-dasm--modal-comfyui-comfymix-ui.modal.run"
DASHBOARD = "https://modal.com/apps/sunil-dasm/main/deployed/modal-comfyui"

SAFE_NAME = re.compile(r"^[A-Za-z0-9 _.\-()+]+$")
SAFE_FOLDER = re.compile(r"^[A-Za-z0-9_\-]+(/[A-Za-z0-9_\-]+)*$")
GITHUB_REPO_URL = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+?)(\.git)?$"
)

CSS = """
:root {
  --paper: #E9EEF1; --panel: #FFFFFF; --ink: #1C2A33; --muted: #5B6B75;
  --line: #C9D3D9; --go: #2450C8; --stop: #A8321E; --ok: #2E6B3A;
}
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink);
  font: 16px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
main { max-width: 760px; margin: 0 auto; padding: 24px 16px 64px; }
h1 { font-size: 1.6rem; margin: 0 0 4px; letter-spacing: -0.01em; }
.sub { color: var(--muted); margin: 0 0 20px; }
.sub a { color: var(--go); }
section { background: var(--panel); border: 1px solid var(--line);
  border-left: 4px solid var(--ink); padding: 16px 18px; margin: 0 0 16px; }
section.run { border-left-color: var(--go); }
h2 { font-size: 1.05rem; margin: 0 0 10px; }
label { display: block; font-weight: 600; font-size: .92rem; margin: 10px 0 4px; }
.hint { color: var(--muted); font-size: .85rem; font-weight: 400; }
input[type=text], input[type=url], select { width: 100%; padding: 9px 10px;
  border: 1px solid var(--line); background: #fff; color: var(--ink); font: inherit; }
.row { display: flex; gap: 10px; align-items: flex-end; flex-wrap: wrap; }
.row > * { flex: 1 1 160px; }
button { margin-top: 12px; padding: 10px 16px; border: 0; font: inherit;
  font-weight: 600; color: #fff; background: var(--go); cursor: pointer; }
button.stop { background: var(--stop); }
button:focus-visible, input:focus-visible, select:focus-visible, a:focus-visible {
  outline: 3px solid #F2B705; outline-offset: 2px; }
.msg { padding: 10px 14px; margin: 0 0 16px; background: #FFF6D6;
  border: 1px solid #E6CF7A; }
table { width: 100%; border-collapse: collapse; font-size: .9rem; }
td, th { text-align: left; padding: 6px 4px; border-bottom: 1px solid var(--line); }
td.success { color: var(--ok); font-weight: 600; }
td.failure, td.cancelled { color: var(--stop); font-weight: 600; }
pre { background: #F4F7F9; border: 1px solid var(--line); padding: 10px;
  overflow-x: auto; font-size: .8rem; margin: 0; }
.check { display: flex; gap: 8px; align-items: center; font-weight: 400; }
.state { display: flex; align-items: center; gap: 10px; margin: 0 0 6px; font-weight: 600; }
.dot { width: 12px; height: 12px; border-radius: 50%; background: var(--muted); flex: none; }
.state.running .dot { background: var(--ok); }
.state.stopped .dot { background: #8A969D; }
.state.busy .dot { background: #F2B705; animation: pulse 1.2s ease-in-out infinite; }
@keyframes pulse { 50% { opacity: .35; } }
@media (prefers-reduced-motion: reduce) { .state.busy .dot { animation: none; } }
.buttons { display: flex; gap: 10px; flex-wrap: wrap; }
.buttons form { margin: 0; }
button[disabled] { background: #9AA7AF; cursor: not-allowed; }
.link-btn { background: none; color: var(--go); padding: 0; margin: 8px 0 0;
  font-weight: 600; text-decoration: underline; }
#toasts { position: fixed; right: 16px; bottom: 16px; display: flex;
  flex-direction: column; gap: 8px; max-width: min(360px, calc(100vw - 32px)); z-index: 10; }
.toast { background: var(--ink); color: #fff; padding: 12px 14px;
  border-left: 5px solid var(--ok); box-shadow: 0 6px 18px rgba(28,42,51,.25); }
.toast.bad { border-left-color: #E4553B; }
.toast a { color: #CFE0FF; }
.toast button { margin: 8px 0 0; padding: 4px 10px; background: #33444F; font-size: .85rem; }
"""


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("comfy-control-secret")],
    scaledown_window=120,
)
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def web():
    import httpx
    from fastapi import Depends, FastAPI, Form, HTTPException
    from fastapi.responses import HTMLResponse, RedirectResponse
    from fastapi.security import HTTPBasic, HTTPBasicCredentials

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    security = HTTPBasic()
    gh = httpx.Client(
        base_url="https://api.github.com",
        headers={
            "Authorization": f"Bearer {os.environ['GITHUB_TOKEN']}",
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
        },
        timeout=30,
    )

    # ---------- helpers ----------
    def auth(creds: HTTPBasicCredentials = Depends(security)):
        ok = pysecrets.compare_digest(
            creds.password.encode(), os.environ["PANEL_PASSWORD"].encode()
        )
        if not ok:
            raise HTTPException(
                status_code=401,
                detail="Wrong password",
                headers={"WWW-Authenticate": "Basic"},
            )

    def back(msg: str):
        return RedirectResponse("/?msg=" + urllib.parse.quote(msg), status_code=303)

    def get_file(path: str):
        r = gh.get(f"/repos/{REPO}/contents/{path}", params={"ref": BRANCH})
        r.raise_for_status()
        d = r.json()
        return base64.b64decode(d["content"]).decode("utf-8"), d["sha"]

    def put_file(path: str, text: str, sha: str, message: str):
        r = gh.put(
            f"/repos/{REPO}/contents/{path}",
            json={
                "message": message,
                "branch": BRANCH,
                "sha": sha,
                "content": base64.b64encode(text.encode("utf-8")).decode(),
            },
        )
        r.raise_for_status()

    def dispatch(workflow: str, inputs=None):
        body = {"ref": BRANCH}
        if inputs:
            body["inputs"] = inputs
        r = gh.post(f"/repos/{REPO}/actions/workflows/{workflow}/dispatches", json=body)
        r.raise_for_status()

    @api.exception_handler(httpx.HTTPStatusError)
    async def github_error(request, exc: httpx.HTTPStatusError):
        code = exc.response.status_code
        hint = {
            401: "GitHub token is invalid or expired. Update GITHUB_TOKEN in the Modal secret.",
            403: "GitHub token lacks permission. It needs Contents and Actions read/write.",
            404: "Repo, file or workflow not found. Check deploy.yml and stop.yml exist.",
            409: "The file changed on GitHub at the same time. Try again.",
            422: "GitHub rejected the request. Check the workflow file names and GPU input.",
        }.get(code, exc.response.text[:200])
        return back(f"GitHub error {code}: {hint}")

    # ---------- state ----------
    def workflow_file(run) -> str:
        return (run.get("path") or "").split("/")[-1].split("@")[0]

    def gpu_of(run):
        m = re.search(r"\bon ([A-Za-z0-9\-]+)\s*$", run.get("display_title") or "")
        return m.group(1) if m and m.group(1) in GPUS else ""

    def summarize():
        runs = gh.get(
            f"/repos/{REPO}/actions/runs", params={"per_page": 20}
        ).json().get("workflow_runs", [])
        items, busy, last_ok = [], None, None
        for r in runs:
            wf = workflow_file(r)
            kind = {"deploy.yml": "deploy", "stop.yml": "stop"}.get(wf, "other")
            item = {
                "id": r.get("id"),
                "kind": kind,
                "title": r.get("display_title") or r.get("name", ""),
                "status": r.get("status", ""),
                "conclusion": r.get("conclusion") or "",
                "created_at": r.get("created_at", ""),
                "url": r.get("html_url", ""),
                "gpu": gpu_of(r) if kind == "deploy" else "",
            }
            items.append(item)
            if kind == "other":
                continue
            if busy is None and item["status"] != "completed":
                busy = item
            if last_ok is None and item["status"] == "completed" and item["conclusion"] == "success":
                last_ok = item

        if busy:
            state = "deploying" if busy["kind"] == "deploy" else "stopping"
            gpu = busy["gpu"]
        elif last_ok:
            state = "running" if last_ok["kind"] == "deploy" else "stopped"
            gpu = last_ok["gpu"] if state == "running" else ""
        else:
            state, gpu = "unknown", ""
        return {"state": state, "gpu": gpu, "runs": items[:8]}

    # ---------- page ----------
    @api.get("/status", dependencies=[Depends(auth)])
    def status():
        try:
            return summarize()
        except httpx.HTTPStatusError as exc:
            return {"state": "error", "error": f"GitHub error {exc.response.status_code}", "runs": []}

    @api.get("/", response_class=HTMLResponse, dependencies=[Depends(auth)])
    def index(msg: str = "", pending: str = ""):
        try:
            src, _ = get_file("models.py")
            tail = "\n".join(src.rstrip().splitlines()[-10:])
        except Exception as e:  # noqa: BLE001
            tail = f"Could not read models.py: {e}"

        gpu_options = "".join(
            f"<option{' selected' if g == DEFAULT_GPU else ''}>{g}</option>" for g in GPUS
        )
        note = f"<div class='msg' role='status'>{html.escape(msg)}</div>" if msg else ""
        pending_js = json.dumps(pending if pending in ("deploy", "stop") else "")

        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ComfyUI control</title><style>{CSS}</style></head>
<body><main>
<h1>ComfyUI control</h1>
<p class="sub"><a href="{CANVAS}" target="_blank" rel="noopener">Open canvas</a>
 &nbsp;|&nbsp; <a href="{DASHBOARD}" target="_blank" rel="noopener">Modal dashboard</a></p>
{note}

<section class="run">
  <h2>Run ComfyUI</h2>
  <p id="state" class="state"><span class="dot"></span><span id="state-text">Checking status</span></p>
  <form id="deploy-form" method="post" action="/deploy">
    <label for="gpu">GPU</label>
    <select id="gpu" name="gpu">{gpu_options}</select>
    <div class="buttons">
      <button id="deploy-btn" type="submit">Deploy</button>
    </div>
  </form>
  <form id="stop-form" method="post" action="/stop"
        onsubmit="return confirm('Stop ComfyUI? Running generations will be cut off.')">
    <button id="stop-btn" type="submit" class="stop" hidden>Stop ComfyUI</button>
  </form>
  <button id="notify-btn" type="button" class="link-btn" hidden>Turn on desktop alerts</button>
</section>

<section>
  <h2>Add LoRA or model</h2>
  <form method="post" action="/lora">
    <label for="lurl">Download link
      <span class="hint">Hugging Face file link, or Civitai /api/download/models/ link</span></label>
    <input id="lurl" name="url" type="url" required>
    <div class="row">
      <div><label for="lname">Name <span class="hint">Civitai only</span></label>
        <input id="lname" name="name" type="text" placeholder="MMH3_style_v1"></div>
      <div><label for="lfolder">Folder <span class="hint">inside models/</span></label>
        <input id="lfolder" name="folder" type="text" value="loras"></div>
    </div>
    <button type="submit">Add LoRA</button>
  </form>
</section>

<section>
  <h2>Add custom node</h2>
  <form method="post" action="/node">
    <label for="nurl">GitHub repo link</label>
    <input id="nurl" name="url" type="url" placeholder="https://github.com/user/Repo" required>
    <label class="check"><input type="checkbox" name="req" value="1">
      Install its requirements.txt</label>
    <button type="submit">Add node</button>
  </form>
</section>

<section>
  <h2>Recent runs <span class="hint">updates automatically</span></h2>
  <table><thead><tr><th>Run</th><th>Result</th><th>Started</th><th></th></tr></thead>
  <tbody id="runs"><tr><td colspan="4">Loading</td></tr></tbody></table>
</section>

<section>
  <h2>Last lines of models.py</h2>
  <pre>{html.escape(tail)}</pre>
</section>
</main>
<div id="toasts" aria-live="polite"></div>
<script>
const CANVAS = {json.dumps(CANVAS)};
let pending = {pending_js};
const pendingSince = Date.now();
const seen = new Map();
let first = true, timer = null;

const $ = (id) => document.getElementById(id);

function toast(text, bad, link) {{
  const t = document.createElement('div');
  t.className = 'toast' + (bad ? ' bad' : '');
  t.setAttribute('role', 'status');
  const p = document.createElement('div');
  p.textContent = text + ' ';
  if (link) {{
    const a = document.createElement('a');
    a.href = link.href; a.target = '_blank'; a.rel = 'noopener'; a.textContent = link.text;
    p.appendChild(a);
  }}
  const close = document.createElement('button');
  close.type = 'button'; close.textContent = 'Dismiss';
  close.onclick = () => t.remove();
  t.append(p, close);
  $('toasts').appendChild(t);
  if (!bad) setTimeout(() => t.remove(), 30000);
  if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {{
    new Notification('ComfyUI control', {{ body: text }});
  }}
}}

function announce(run) {{
  const ok = run.conclusion === 'success';
  if (run.kind === 'deploy') {{
    if (ok) toast('ComfyUI is ready' + (run.gpu ? ' on ' + run.gpu : '') + '.', false,
                  {{ href: CANVAS, text: 'Open canvas' }});
    else toast('Deploy ' + (run.conclusion || 'ended') + '.', true, {{ href: run.url, text: 'Open log' }});
  }} else if (run.kind === 'stop') {{
    if (ok) toast('ComfyUI is stopped.', false);
    else toast('Stop ' + (run.conclusion || 'ended') + '.', true, {{ href: run.url, text: 'Open log' }});
  }}
}}

function render(s) {{
  let state = s.state;
  const waiting = pending && state !== 'deploying' && state !== 'stopping'
                  && Date.now() - pendingSince < 90000;
  if (waiting) state = pending === 'deploy' ? 'deploying' : 'stopping';
  if (state === 'deploying' || state === 'stopping') pending = '';

  const labels = {{
    running: 'Running' + (s.gpu ? ' on ' + s.gpu : ''),
    stopped: 'Stopped',
    deploying: 'Deploying' + (s.gpu ? ' on ' + s.gpu : '') + '. This can take a few minutes.',
    stopping: 'Stopping',
    unknown: 'No deploy yet',
    error: s.error || 'Status unavailable',
  }};
  const busy = state === 'deploying' || state === 'stopping';
  const el = $('state');
  el.className = 'state ' + (busy ? 'busy' : state);
  $('state-text').textContent = labels[state] || state;

  $('deploy-btn').disabled = busy;
  $('deploy-btn').textContent = state === 'running' ? 'Redeploy' : 'Deploy';
  $('stop-btn').hidden = state !== 'running';

  const body = $('runs');
  body.replaceChildren();
  for (const r of s.runs) {{
    const tr = document.createElement('tr');
    const result = r.status === 'completed' ? r.conclusion : r.status.replace('_', ' ');
    const cells = [r.title, result, new Date(r.created_at).toLocaleString()];
    cells.forEach((v, i) => {{
      const td = document.createElement('td');
      td.textContent = v;
      if (i === 1 && r.status === 'completed') td.className = r.conclusion;
      tr.appendChild(td);
    }});
    const td = document.createElement('td');
    const a = document.createElement('a');
    a.href = r.url; a.target = '_blank'; a.rel = 'noopener'; a.textContent = 'Log';
    td.appendChild(a); tr.appendChild(td);
    body.appendChild(tr);
  }}
  if (!s.runs.length) body.innerHTML = '<tr><td colspan="4">No runs yet.</td></tr>';
  return busy;
}}

async function poll() {{
  clearTimeout(timer);
  let busy = false;
  try {{
    const r = await fetch('/status', {{ cache: 'no-store' }});
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const s = await r.json();
    busy = render(s);
    for (const run of s.runs) {{
      const prev = seen.get(run.id);
      if (!first && run.status === 'completed' && prev !== 'completed') announce(run);
      seen.set(run.id, run.status);
    }}
    first = false;
  }} catch (e) {{
    $('state-text').textContent = 'Status check failed (' + e.message + '). Retrying.';
  }}
  timer = setTimeout(poll, busy || pending ? 8000 : 30000);
}}

if ('Notification' in window && Notification.permission === 'default') {{
  const b = $('notify-btn');
  b.hidden = false;
  b.onclick = () => Notification.requestPermission().then(() => {{ b.hidden = true; }});
}}
document.addEventListener('visibilitychange', () => {{ if (!document.hidden) poll(); }});
if (location.search) history.replaceState(null, '', '/');
poll();
</script>
</body></html>"""

    # ---------- actions ----------
    def back_pending(msg: str, kind: str):
        return RedirectResponse(
            "/?msg=" + urllib.parse.quote(msg) + "&pending=" + kind, status_code=303
        )

    @api.post("/deploy", dependencies=[Depends(auth)])
    def deploy(gpu: str = Form(DEFAULT_GPU)):
        if gpu not in GPUS:
            return back("Unknown GPU. Pick one from the list.")
        if summarize()["state"] in ("deploying", "stopping"):
            return back("A deploy or stop is already running. Wait for it to finish.")
        dispatch("deploy.yml", {"gpu": gpu})
        return back_pending(f"Deploy started on {gpu}. You will get a message when it is ready.", "deploy")

    @api.post("/stop", dependencies=[Depends(auth)])
    def stop():
        state = summarize()["state"]
        if state == "stopped":
            return back("ComfyUI is already stopped.")
        if state in ("deploying", "stopping"):
            return back("A deploy or stop is already running. Wait for it to finish.")
        dispatch("stop.yml")
        return back_pending("Stop started. You will get a message when it is done.", "stop")

    @api.post("/lora", dependencies=[Depends(auth)])
    def add_lora(url: str = Form(...), name: str = Form(""), folder: str = Form("loras")):
        url, name = url.strip(), name.strip()
        folder = folder.strip().strip("/")
        if folder.startswith("models/"):
            folder = folder[len("models/"):]
        if not SAFE_FOLDER.match(folder):
            return back("Folder can only use letters, numbers, _ - and /. Example: loras/h3")

        parsed = urllib.parse.urlparse(url)
        src, sha = get_file("models.py")

        if parsed.netloc.endswith("huggingface.co"):
            parts = parsed.path.strip("/").split("/")
            if len(parts) < 5 or parts[2] not in ("resolve", "blob"):
                return back("Hugging Face link must point to a file: .../resolve/main/file.safetensors")
            repo_id = f"{parts[0]}/{parts[1]}"
            filename = urllib.parse.unquote("/".join(parts[4:]))
            entry = {"repo_id": repo_id, "filename": filename, "model_dir": folder}
            line = f"models += [{json.dumps(entry)}]"
            duplicate = json.dumps(repo_id) in src and json.dumps(filename) in src
            label = filename
        elif "civitai" in parsed.netloc and "/api/download/models/" in parsed.path:
            if not name:
                return back("Civitai links need a name.")
            if name.lower().endswith(".safetensors"):
                name = name[: -len(".safetensors")]
            if not SAFE_NAME.match(name):
                return back("Name can only use letters, numbers, spaces and _ . - ( ) +")
            filename = f"{name}.safetensors"
            entry = {"url": url, "filename": filename, "model_dir": folder}
            line = f"models_ext += [{json.dumps(entry)}]"
            duplicate = json.dumps(url) in src or json.dumps(filename) in src
            label = filename
        else:
            return back("Use a Hugging Face file link or a Civitai /api/download/models/ link.")

        if duplicate:
            return back(f"Already in models.py: {label}. Nothing changed.")

        new_src = (src if src.endswith("\n") else src + "\n") + line + "\n"
        put_file("models.py", new_src, sha, f"Add {label} via control panel")
        return back(f"Added {label} to models/{folder}. Press Deploy to load it.")

    @api.post("/node", dependencies=[Depends(auth)])
    def add_node(url: str = Form(...), req: str = Form("")):
        m = GITHUB_REPO_URL.match(url.strip().rstrip("/"))
        if not m:
            return back("Node link must look like https://github.com/user/Repo")
        owner, repo = m.group(1), m.group(2)
        clean_url = f"https://github.com/{owner}/{repo}.git"

        src, sha = get_file("plugins.py")
        if f"github.com/{owner}/{repo}".lower() in src.lower():
            return back(f"{repo} is already in plugins.py. Nothing changed.")

        lines = src.splitlines(keepends=True)
        try:
            start = next(i for i, l in enumerate(lines) if l.strip().startswith("comfy_plugins_ext"))
            end = next(i for i in range(start + 1, len(lines)) if lines[i].strip() == "]")
        except StopIteration:
            return back("Could not find the comfy_plugins_ext list in plugins.py.")

        entry = {"url": clean_url}
        if req:
            entry["requirements"] = ["requirements.txt"]
        lines.insert(end, f"    {json.dumps(entry)},\n")
        put_file("plugins.py", "".join(lines), sha, f"Add node {repo} via control panel")
        return back(f"Added node {repo}. Press Deploy to install it (about 7-10 min).")

    return api
