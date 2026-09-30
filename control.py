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
GPU_VRAM = {"L4": 24, "A10": 24, "L40S": 48, "A100-40GB": 40, "A100-80GB": 80,
            "RTX-PRO-6000": 96, "H100": 80, "H200": 141, "B200": 180}
CANVAS = "https://sunil-dasm--modal-comfyui-comfymix-ui.modal.run"
DASHBOARD = "https://modal.com/apps/sunil-dasm/main/deployed/modal-comfyui"

SAFE_NAME = re.compile(r"^[A-Za-z0-9 _.\-()+]+$")
SAFE_FOLDER = re.compile(r"^[A-Za-z0-9_\-]+(/[A-Za-z0-9_\-]+)*$")
GITHUB_REPO_URL = re.compile(
    r"^https://github\.com/([A-Za-z0-9_.\-]+)/([A-Za-z0-9_.\-]+?)(\.git)?$"
)

CSS = """
:root {
  --bg: #F2F2F7; --card: rgba(255,255,255,.86); --text: #1C1C1E;
  --secondary: #6C6C70; --tertiary: #AEAEB2; --sep: rgba(60,60,67,.16);
  --fill: rgba(118,118,128,.12); --blue: #007AFF; --red: #FF3B30;
  --green: #34C759; --orange: #FF9F0A;
  --shadow: 0 1px 2px rgba(0,0,0,.04), 0 10px 30px rgba(0,0,0,.06);
  --menu-bg: #FFFFFF; --menu-text: #1C1C1E;
  color-scheme: light dark;
}
@media (prefers-color-scheme: dark) {
  :root {
    --bg: #000000; --card: rgba(28,28,30,.9); --text: #F2F2F7;
    --secondary: #98989F; --tertiary: #636366; --sep: rgba(84,84,88,.55);
    --fill: rgba(118,118,128,.24); --blue: #0A84FF; --red: #FF453A;
    --green: #30D158; --orange: #FFD60A; --shadow: none;
    --menu-bg: #2C2C2E; --menu-text: #F2F2F7;
  }
}
* { box-sizing: border-box; -webkit-tap-highlight-color: transparent; }
html { background: var(--bg); }
body { margin: 0; color: var(--text); background: var(--bg);
  font: 17px/1.35 -apple-system, BlinkMacSystemFont, "SF Pro Text", "Segoe UI Variable Text",
        "Segoe UI", Roboto, "Helvetica Neue", sans-serif;
  -webkit-font-smoothing: antialiased; letter-spacing: -0.01em; }
a { color: var(--blue); text-decoration: none; }

.topbar { position: sticky; top: 0; z-index: 5;
  padding: calc(10px + env(safe-area-inset-top)) 20px 10px;
  background: color-mix(in srgb, var(--bg) 72%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(20px); backdrop-filter: saturate(180%) blur(20px);
  border-bottom: .5px solid var(--sep); }
.topbar-inner { max-width: 680px; margin: 0 auto; display: flex;
  align-items: center; justify-content: space-between; gap: 12px; }
.topbar-title { font-weight: 600; font-size: 17px; }
.chips { display: flex; gap: 8px; }
.chip { font-size: 15px; font-weight: 500; padding: 6px 12px; border-radius: 999px;
  background: var(--fill); color: var(--blue); white-space: nowrap; }

main { max-width: 680px; margin: 0 auto;
  padding: 8px 20px calc(48px + env(safe-area-inset-bottom)); }
h1 { font-size: 34px; line-height: 1.15; font-weight: 700; letter-spacing: -0.02em;
  margin: 18px 4px 16px; }

.card { background: var(--card); border-radius: 14px; box-shadow: var(--shadow);
  -webkit-backdrop-filter: blur(20px); backdrop-filter: blur(20px); }
.notice { padding: 12px 16px; margin: 0 0 20px; border-radius: 14px;
  background: color-mix(in srgb, var(--blue) 12%, var(--card)); font-size: 15px; }

.hero { padding: 20px; margin-bottom: 28px; }
.status { display: flex; align-items: center; gap: 14px; margin: 0 0 18px; }
.dot { width: 14px; height: 14px; border-radius: 50%; flex: none; background: var(--tertiary);
  box-shadow: 0 0 0 5px color-mix(in srgb, var(--tertiary) 22%, transparent); }
.status.running .dot { background: var(--green);
  box-shadow: 0 0 0 5px color-mix(in srgb, var(--green) 22%, transparent); }
.status.busy .dot { background: var(--orange);
  box-shadow: 0 0 0 5px color-mix(in srgb, var(--orange) 25%, transparent);
  animation: breathe 1.4s ease-in-out infinite; }
@keyframes breathe { 50% { transform: scale(.8); opacity: .6; } }
.status-caption { font-size: 13px; color: var(--secondary); }
.status-text { font-size: 22px; font-weight: 600; letter-spacing: -0.015em; }

.field-caption { display: block; font-size: 13px; color: var(--secondary); margin: 0 0 6px 4px; }
.select-wrap { position: relative; }
.select-wrap::after { content: ""; position: absolute; right: 16px; top: 50%; width: 8px; height: 8px;
  border-right: 2px solid var(--secondary); border-bottom: 2px solid var(--secondary);
  transform: translateY(-70%) rotate(45deg); pointer-events: none; }
select, input[type=text], input[type=url] { font: inherit; color: var(--text); }
select { width: 100%; appearance: none; -webkit-appearance: none; border: 0; border-radius: 12px;
  padding: 12px 40px 12px 14px; background: var(--fill); min-height: 46px; }
select option { background: var(--menu-bg); color: var(--menu-text); }

.actions { display: flex; gap: 10px; margin-top: 14px; flex-wrap: wrap; }
.btn { font: inherit; font-weight: 600; border: 0; border-radius: 12px; cursor: pointer;
  min-height: 46px; padding: 0 20px; transition: transform .12s ease, opacity .12s ease; }
.btn:active { transform: scale(.97); }
.btn.primary { background: var(--blue); color: #fff; flex: 1 1 160px; }
.btn.destructive { background: color-mix(in srgb, var(--red) 14%, transparent); color: var(--red);
  flex: 1 1 160px; }
.btn.small { min-height: 38px; padding: 0 16px; font-size: 15px; }
.btn.plain { background: none; color: var(--blue); padding: 0; min-height: 0; margin-top: 14px;
  font-weight: 500; font-size: 15px; }
.btn[disabled] { opacity: .4; cursor: default; transform: none; }

.group-title { font-size: 20px; font-weight: 600; letter-spacing: -0.015em; margin: 0 4px 8px; }
.group { margin-bottom: 8px; overflow: hidden; }
.group-note { font-size: 13px; color: var(--secondary); margin: 0 16px 28px; }
.row { display: flex; align-items: center; gap: 12px; min-height: 48px; padding: 4px 16px;
  position: relative; }
.row + .row::before, .row + .row-footer::before { content: ""; position: absolute; top: 0; left: 16px;
  right: 0; border-top: .5px solid var(--sep); }
.row-label { flex: 0 0 76px; font-size: 16px; }
.row input[type=text], .row input[type=url] { flex: 1; min-width: 0; border: 0; background: none;
  padding: 10px 0; text-align: right; font-size: 16px; }
.row input::placeholder { color: var(--tertiary); }
.row-wide { flex: 1; }
.row-footer { position: relative; display: flex; justify-content: flex-end; padding: 10px 16px; }
.row-footer .btn { flex: none; }

.switch { appearance: none; -webkit-appearance: none; flex: none; width: 51px; height: 31px;
  border-radius: 999px; background: var(--fill); position: relative; cursor: pointer; margin: 0;
  transition: background .2s ease; }
.switch::before { content: ""; position: absolute; top: 2px; left: 2px; width: 27px; height: 27px;
  border-radius: 50%; background: #fff; box-shadow: 0 2px 6px rgba(0,0,0,.2);
  transition: transform .2s ease; }
.switch:checked { background: var(--green); }
.switch:checked::before { transform: translateX(20px); }

.run { color: var(--text); }
.run-main { flex: 1; min-width: 0; padding: 6px 0; }
.run-title { font-size: 16px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.run-time { font-size: 13px; color: var(--secondary); }
.badge { font-size: 13px; font-weight: 600; padding: 3px 10px; border-radius: 999px; white-space: nowrap; }
.badge.ok { color: var(--green); background: color-mix(in srgb, var(--green) 14%, transparent); }
.badge.bad { color: var(--red); background: color-mix(in srgb, var(--red) 14%, transparent); }
.badge.busy { color: var(--orange); background: color-mix(in srgb, var(--orange) 16%, transparent); }
.badge.idle { color: var(--secondary); background: var(--fill); }
.chev { color: var(--tertiary); font-size: 22px; line-height: 1; margin-left: 2px; }
.empty { padding: 14px 16px; color: var(--secondary); font-size: 15px; }

pre { margin: 0; padding: 14px 16px; overflow-x: auto; font-size: 12px; line-height: 1.5;
  font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; color: var(--secondary); }

#toasts { position: fixed; top: calc(12px + env(safe-area-inset-top)); left: 50%;
  transform: translateX(-50%); z-index: 20; display: flex; flex-direction: column; gap: 10px;
  width: min(420px, calc(100vw - 24px)); }
.toast { display: flex; align-items: center; gap: 12px; padding: 14px 16px; border-radius: 18px;
  background: color-mix(in srgb, var(--card) 92%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(24px); backdrop-filter: saturate(180%) blur(24px);
  box-shadow: 0 10px 40px rgba(0,0,0,.18); animation: drop .35s cubic-bezier(.2,.9,.3,1.2); }
.toast-icon { flex: none; width: 30px; height: 30px; border-radius: 8px; display: grid;
  place-items: center; color: #fff; font-weight: 700; background: var(--green); }
.toast.bad .toast-icon { background: var(--red); }
.toast-body { flex: 1; font-size: 15px; }
.toast-body a { font-weight: 600; }
.toast-close { border: 0; background: var(--fill); color: var(--secondary); width: 26px; height: 26px;
  border-radius: 50%; cursor: pointer; font-size: 14px; }
@keyframes drop { from { transform: translateY(-24px); opacity: 0; } }

:focus-visible { outline: 3px solid color-mix(in srgb, var(--blue) 60%, transparent);
  outline-offset: 2px; border-radius: 10px; }
@media (prefers-reduced-motion: reduce) {
  .status.busy .dot, .toast { animation: none; }
  .btn, .switch, .switch::before { transition: none; }
}
@media (max-width: 480px) {
  h1 { font-size: 30px; }
  .row-label { flex-basis: 64px; }
}
"""

PAGE_JS = r"""
const seen = new Map();
const pendingSince = Date.now();
let first = true, timer = null;
const $ = (id) => document.getElementById(id);

function el(tag, cls, text) {
  const e = document.createElement(tag);
  if (cls) e.className = cls;
  if (text !== undefined) e.textContent = text;
  return e;
}

function toast(text, bad, link) {
  const t = el('div', 'toast' + (bad ? ' bad' : ''));
  t.setAttribute('role', 'status');
  const body = el('div', 'toast-body', text + ' ');
  if (link) {
    const a = el('a', '', link.text);
    a.href = link.href; a.target = '_blank'; a.rel = 'noopener';
    body.appendChild(a);
  }
  const close = el('button', 'toast-close', '\u2715');
  close.type = 'button'; close.setAttribute('aria-label', 'Dismiss');
  close.onclick = () => t.remove();
  t.append(el('div', 'toast-icon', bad ? '!' : '\u2713'), body, close);
  $('toasts').appendChild(t);
  if (!bad) setTimeout(() => t.remove(), 20000);
  if ('Notification' in window && Notification.permission === 'granted' && document.hidden) {
    new Notification('ComfyUI', { body: text });
  }
}

function announce(run) {
  const ok = run.conclusion === 'success';
  if (run.kind === 'deploy') {
    if (ok) toast('ComfyUI is ready' + (run.gpu ? ' on ' + run.gpu : '') + '.', false,
                  { href: CANVAS, text: 'Open canvas' });
    else toast('Deploy ' + (run.conclusion || 'ended') + '.', true, { href: run.url, text: 'Open log' });
  } else if (run.kind === 'stop') {
    if (ok) toast('ComfyUI is stopped.', false);
    else toast('Stop ' + (run.conclusion || 'ended') + '.', true, { href: run.url, text: 'Open log' });
  }
}

function badge(r) {
  if (r.status !== 'completed') return ['busy', r.status === 'queued' ? 'Queued' : 'Running'];
  if (r.conclusion === 'success') return ['ok', 'Done'];
  if (r.conclusion === 'failure') return ['bad', 'Failed'];
  return ['idle', r.conclusion ? r.conclusion[0].toUpperCase() + r.conclusion.slice(1) : 'Ended'];
}

function when(iso) {
  const d = new Date(iso);
  const mins = Math.round((Date.now() - d) / 60000);
  if (mins < 1) return 'Just now';
  if (mins < 60) return mins + ' min ago';
  const sameDay = d.toDateString() === new Date().toDateString();
  return sameDay ? 'Today, ' + d.toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })
                 : d.toLocaleString([], { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
}

function render(s) {
  let state = s.state;
  const waiting = pending && state !== 'deploying' && state !== 'stopping'
                  && Date.now() - pendingSince < 90000;
  if (waiting) state = pending === 'deploy' ? 'deploying' : 'stopping';
  if (s.state === 'deploying' || s.state === 'stopping') pending = '';

  const labels = {
    running: 'Running' + (s.gpu ? ' on ' + s.gpu : ''),
    stopped: 'Stopped',
    deploying: 'Deploying' + (s.gpu ? ' on ' + s.gpu : '') + '\u2026',
    stopping: 'Stopping\u2026',
    unknown: 'Not deployed yet',
    error: s.error || 'Status unavailable',
  };
  const busy = state === 'deploying' || state === 'stopping';
  $('state').className = 'status ' + (busy ? 'busy' : state);
  $('state-text').textContent = labels[state] || state;
  $('state-caption').textContent = busy ? 'This can take a few minutes' : 'ComfyUI';

  $('deploy-btn').disabled = busy;
  $('deploy-btn').textContent = state === 'running' ? 'Redeploy' : 'Deploy';
  $('stop-btn').hidden = state !== 'running';

  const list = $('runs');
  list.replaceChildren();
  for (const r of s.runs) {
    const a = el('a', 'row run');
    a.href = r.url; a.target = '_blank'; a.rel = 'noopener';
    const main = el('div', 'run-main');
    main.append(el('div', 'run-title', r.title), el('div', 'run-time', when(r.created_at)));
    const [cls, label] = badge(r);
    a.append(main, el('span', 'badge ' + cls, label), el('span', 'chev', '\u203A'));
    list.appendChild(a);
  }
  if (!s.runs.length) list.appendChild(el('div', 'empty', 'No activity yet.'));
  return busy;
}

async function poll() {
  clearTimeout(timer);
  let busy = false;
  try {
    const r = await fetch('/status', { cache: 'no-store' });
    if (!r.ok) throw new Error('HTTP ' + r.status);
    const s = await r.json();
    busy = render(s);
    for (const run of s.runs) {
      if (!first && run.status === 'completed' && seen.get(run.id) !== 'completed') announce(run);
      seen.set(run.id, run.status);
    }
    first = false;
  } catch (e) {
    $('state-text').textContent = 'Status check failed. Retrying\u2026';
  }
  timer = setTimeout(poll, busy || pending ? 8000 : 30000);
}

if ('Notification' in window && Notification.permission === 'default') {
  const b = $('notify-btn');
  b.hidden = false;
  b.onclick = () => Notification.requestPermission().then(() => { b.hidden = true; });
}
document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
if (location.search) history.replaceState(null, '', '/');
poll();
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
            f"<option value='{g}'{' selected' if g == DEFAULT_GPU else ''}>{g} ({GPU_VRAM[g]} GB)</option>"
            for g in GPUS
        )
        note = f"<div class='notice' role='status'>{html.escape(msg)}</div>" if msg else ""
        pending_js = json.dumps(pending if pending in ("deploy", "stop") else "")

        return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#F2F2F7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="ComfyUI">
<meta name="apple-mobile-web-app-status-bar-style" content="default">
<title>ComfyUI</title><style>{CSS}</style></head>
<body>
<header class="topbar"><div class="topbar-inner">
  <span class="topbar-title">ComfyUI</span>
  <nav class="chips">
    <a class="chip" href="{CANVAS}" target="_blank" rel="noopener">Canvas</a>
    <a class="chip" href="{DASHBOARD}" target="_blank" rel="noopener">Modal</a>
  </nav>
</div></header>
<main>
<h1>Control</h1>
{note}

<section class="card hero">
  <div id="state" class="status"><span class="dot"></span>
    <div><div id="state-caption" class="status-caption">ComfyUI</div>
      <div id="state-text" class="status-text">Checking\u2026</div></div></div>
  <form id="deploy-form" method="post" action="/deploy">
    <label class="field-caption" for="gpu">GPU</label>
    <div class="select-wrap"><select id="gpu" name="gpu">{gpu_options}</select></div>
    <div class="actions">
      <button id="deploy-btn" class="btn primary" type="submit">Deploy</button>
      <button id="stop-btn" class="btn destructive" type="submit" form="stop-form" hidden>Stop</button>
    </div>
  </form>
  <form id="stop-form" method="post" action="/stop"
        onsubmit="return confirm('Stop ComfyUI? Running generations will be cut off.')"></form>
  <button id="notify-btn" type="button" class="btn plain" hidden>Turn on notifications</button>
</section>

<h2 class="group-title">Add LoRA or model</h2>
<form class="card group" method="post" action="/lora">
  <label class="row"><span class="row-label">Link</span>
    <input name="url" type="url" required placeholder="Hugging Face or Civitai"></label>
  <label class="row"><span class="row-label">Name</span>
    <input name="name" type="text" placeholder="Civitai only"></label>
  <label class="row"><span class="row-label">Folder</span>
    <input name="folder" type="text" value="loras"></label>
  <div class="row-footer"><button class="btn primary small" type="submit">Add LoRA</button></div>
</form>
<p class="group-note">Hugging Face files keep their own name. Folder is inside models/. Deploy afterwards to load it.</p>

<h2 class="group-title">Add custom node</h2>
<form class="card group" method="post" action="/node">
  <label class="row"><span class="row-label">GitHub</span>
    <input name="url" type="url" required placeholder="github.com/user/Repo"></label>
  <label class="row"><span class="row-wide">Install requirements.txt</span>
    <input class="switch" type="checkbox" name="req" value="1"></label>
  <div class="row-footer"><button class="btn primary small" type="submit">Add node</button></div>
</form>
<p class="group-note">New nodes need a full rebuild on the next deploy, about 7 to 10 minutes.</p>

<h2 class="group-title">Recent activity</h2>
<div id="runs" class="card group"><div class="empty">Loading\u2026</div></div>
<p class="group-note">Updates automatically.</p>

<h2 class="group-title">Latest in models.py</h2>
<div class="card"><pre>{html.escape(tail)}</pre></div>
</main>
<div id="toasts" aria-live="polite"></div>
<script>const CANVAS = {json.dumps(CANVAS)}; let pending = {pending_js};</script>
<script>{PAGE_JS}</script>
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
