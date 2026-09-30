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
import random
import re
import time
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

[hidden] { display: none !important; }
:root { --seg: #FFFFFF; }
@media (prefers-color-scheme: dark) { :root { --seg: #636366; } }
.segmented { display: flex; background: var(--fill); border-radius: 10px; padding: 2px; margin: 0 0 22px; }
.segmented button { flex: 1; border: 0; background: none; font: inherit; font-size: 15px; font-weight: 600;
  color: var(--text); padding: 7px 0; border-radius: 8px; cursor: pointer; }
.segmented button[aria-selected=true] { background: var(--seg); box-shadow: 0 1px 3px rgba(0,0,0,.12); }
.row.stack { flex-direction: column; align-items: stretch; gap: 2px; padding: 10px 16px; }
.row.stack .field-caption { margin: 0; }
textarea { font: inherit; font-size: 16px; color: var(--text); background: none; border: 0; resize: none;
  padding: 4px 0; width: 100%; min-height: 44px; line-height: 1.4; }
textarea::placeholder { color: var(--tertiary); }
.row input[type=number] { flex: 1; min-width: 0; border: 0; background: none; padding: 10px 0;
  text-align: right; font: inherit; font-size: 16px; color: var(--text); }
.row input[type=number]:disabled { color: var(--tertiary); }
.select-wrap.inline { flex: 1; min-width: 0; }
.select-wrap.inline select { background: none; text-align: right; text-align-last: right;
  padding: 10px 24px 10px 0; min-height: 44px; font-size: 16px; }
.select-wrap.inline::after { right: 4px; }
.lora-row { gap: 10px; }
.lora-row .select-wrap select { text-align: left; text-align-last: left; }
.row.lora-row input.strength { flex: none; width: 58px; border: 0; border-radius: 8px;
  background: var(--fill); padding: 6px 4px; text-align: center; font-size: 15px; }
.lora-row .select-wrap select { font-size: 15px; }
.icon-btn { flex: none; width: 28px; height: 28px; border-radius: 50%; border: 0; cursor: pointer;
  background: color-mix(in srgb, var(--red) 14%, transparent); color: var(--red); font-size: 18px; line-height: 1; }
.sub-title { font-size: 15px; font-weight: 600; color: var(--secondary); margin: 18px 4px 8px; }
.row-footer.left { justify-content: flex-start; }
.btn.plain.add-row { margin: 0; }
.btn.wide { width: 100%; margin-top: 20px; }
.btn.plain.inline-link { margin: 0; font-size: 13px; }
.group-note.error { color: var(--red); }
#gen-note { margin-top: 8px; }
.job { padding: 16px 20px; margin: 12px 0 28px; }
.job .status { margin: 0; }
.job .status-text { font-size: 17px; }
.status.failed .dot { background: var(--red);
  box-shadow: 0 0 0 5px color-mix(in srgb, var(--red) 22%, transparent); }
.results { display: grid; gap: 10px; margin-top: 14px; }
.results:empty { display: none; }
.results img, .results video { width: 100%; border-radius: 12px; display: block;
  background: var(--fill); cursor: zoom-in; }
.gallery { display: grid; grid-template-columns: repeat(3, 1fr); gap: 3px; border-radius: 14px; overflow: hidden; }
@media (min-width: 600px) { .gallery { grid-template-columns: repeat(4, 1fr); } }
.gallery > p { grid-column: 1 / -1; }
.tile { position: relative; border: 0; padding: 0; aspect-ratio: 1; background: var(--fill);
  cursor: pointer; overflow: hidden; border-radius: 0; }
.tile img, .tile video { width: 100%; height: 100%; object-fit: cover; display: block; }
.tile-badge { position: absolute; right: 6px; bottom: 6px; font-size: 10px; color: #fff;
  background: rgba(0,0,0,.55); border-radius: 999px; padding: 3px 7px; }
.viewer { position: fixed; inset: 0; z-index: 30; background: rgba(0,0,0,.94); display: flex;
  flex-direction: column; padding: calc(12px + env(safe-area-inset-top)) 12px calc(14px + env(safe-area-inset-bottom)); }
.viewer-bar { display: flex; justify-content: space-between; align-items: center; gap: 10px; }
.viewer-actions { display: flex; gap: 8px; }
.viewer-stage { flex: 1; display: flex; align-items: center; justify-content: center; min-height: 0; margin: 12px 0; }
.viewer-stage img, .viewer-stage video { max-width: 100%; max-height: 100%; border-radius: 10px; }
.viewer-caption { color: #D1D1D6; font-size: 14px; text-align: center; max-width: 640px; margin: 0 auto; }
.viewer .btn { min-height: 36px; font-size: 15px; background: rgba(255,255,255,.16); color: #fff;
  padding: 0 16px; display: inline-flex; align-items: center; margin: 0; }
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
  if (window.comfyStateSet) window.comfyStateSet(state);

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
if (location.search) history.replaceState(null, '', '/' + location.hash);
poll();
"""


CREATE_JS = r"""
let spec = null, wfName = '', refs = [], watching = null, comfyState = 'unknown';
const ACTIVE = ['starting', 'waking', 'queued', 'running', 'saving'];
const STEP_TEXT = { starting: 'Starting', waking: 'Starting GPU', queued: 'Sending to ComfyUI',
                    running: 'Generating', saving: 'Saving results' };
const isVideo = (f) => /\.(mp4|webm|mov|mkv)$/i.test(f);
window.comfyStateSet = (st) => { comfyState = st; updateGenerate(); };

async function api(path, opts) {
  const r = await fetch(path, Object.assign({ cache: 'no-store' }, opts || {}));
  let j = {};
  try { j = await r.json(); } catch (e) { /* not json */ }
  if (!r.ok) throw new Error(j.error || j.detail || ('HTTP ' + r.status));
  return j;
}

/* ---------- tabs ---------- */
function showTab(name) {
  for (const t of ['create', 'control']) {
    $('tab-' + t).hidden = t !== name;
    const b = $('seg-' + t);
    b.setAttribute('aria-selected', t === name ? 'true' : 'false');
  }
  $('page-title').textContent = name === 'control' ? 'Control' : 'Create';
  history.replaceState(null, '', name === 'control' ? '#control' : '#create');
}

/* ---------- form ---------- */
function stackRow(labelText, control) {
  const row = el('label', 'row stack');
  row.append(el('span', 'field-caption', labelText), control);
  return row;
}
function inlineRow(labelText, control) {
  const row = el('label', 'row');
  row.append(el('span', 'row-label', labelText), control);
  return row;
}
const shortName = (n) => String(n).split('/').pop().replace(/\.(safetensors|ckpt|pt|pth|gguf)$/i, '');
function selectEl(options, value) {
  const wrap = el('div', 'select-wrap inline');
  const s = el('select');
  for (const o of options) {
    const opt = el('option', '', typeof o === 'string' ? shortName(o) : o.label);
    if (typeof o === 'string') opt.title = o;
    opt.value = typeof o === 'string' ? o : o.id;
    s.appendChild(opt);
  }
  if (value !== undefined && value !== null) s.value = value;
  wrap.appendChild(s);
  return [wrap, s];
}
function switchEl(checked) {
  const i = el('input', 'switch');
  i.type = 'checkbox'; i.checked = !!checked;
  return i;
}
function autosize(t) { t.style.height = 'auto'; t.style.height = (t.scrollHeight + 2) + 'px'; }

function loraRowEl(field, r, optionList, container) {
  const row = el('div', 'row lora-row');
  const on = switchEl(r.on);
  on.setAttribute('aria-label', 'Use this LoRA');
  const opts = optionList.slice();
  if (r.lora && !opts.includes(r.lora)) opts.unshift(r.lora);
  const [wrap, sel] = selectEl(opts, r.lora);
  const str = el('input', 'strength');
  str.type = 'number'; str.step = '0.05'; str.min = '-2'; str.max = '2';
  str.value = r.strength; str.setAttribute('aria-label', 'Strength');
  const del = el('button', 'icon-btn', '\u2212');
  del.type = 'button'; del.setAttribute('aria-label', 'Remove LoRA');
  del.onclick = () => { row.remove(); };
  row.append(on, wrap, str, del);
  row._get = () => ({ on: on.checked, lora: sel.value, strength: parseFloat(str.value || '1') });
  return row;
}

function renderForm(saved) {
  const form = $('create-form');
  form.replaceChildren();
  refs = [];
  const texts = spec.fields.filter(f => f.type === 'textarea');
  const settings = spec.fields.filter(f => ['text', 'number', 'choice', 'switch', 'seed', 'image'].includes(f.type));
  const loraFields = spec.fields.filter(f => f.type === 'loras' || f.type === 'lora');

  if (texts.length) {
    const card = el('div', 'card group');
    for (const f of texts) {
      const t = el('textarea');
      t.rows = f.label.toLowerCase() === 'prompt' ? 4 : 2;
      t.placeholder = f.label.toLowerCase() === 'negative' ? 'What to avoid (optional)' : 'Describe what you want';
      t.value = saved[f.node + '.' + f.input] ?? f.value ?? '';
      t.addEventListener('input', () => autosize(t));
      card.appendChild(stackRow(f.label, t));
      refs.push({ key: f.node + '.' + f.input, get: () => t.value });
      requestAnimationFrame(() => autosize(t));
    }
    form.appendChild(card);
  }

  const setCard = el('div', 'card group');
  if (spec.sizes) {
    const [wrap, s] = selectEl(spec.sizes.options, saved.__size || spec.sizes.current);
    setCard.appendChild(inlineRow('Size', wrap));
    refs.push({ key: '__size', get: () => s.value });
  }
  for (const f of settings) {
    const key = f.node + '.' + (f.input || f.type);
    if (f.type === 'choice') {
      const [wrap, s] = selectEl(f.options, saved[key] ?? f.value);
      setCard.appendChild(inlineRow(f.label, wrap));
      refs.push({ key, get: () => s.value });
    } else if (f.type === 'number') {
      const i = el('input', 'num');
      i.type = 'number'; i.step = f.integer ? '1' : 'any'; i.value = saved[key] ?? f.value;
      setCard.appendChild(inlineRow(f.label, i));
      refs.push({ key, get: () => i.value });
    } else if (f.type === 'text') {
      const i = el('input'); i.type = 'text'; i.value = saved[key] ?? f.value;
      setCard.appendChild(inlineRow(f.label, i));
      refs.push({ key, get: () => i.value });
    } else if (f.type === 'switch') {
      const i = switchEl(saved[key] ?? f.value);
      const row = el('label', 'row'); row.append(el('span', 'row-wide', f.label), i);
      setCard.appendChild(row);
      refs.push({ key, get: () => i.checked });
    } else if (f.type === 'seed') {
      const prev = saved[key] || { random: true, value: f.value };
      const rnd = switchEl(prev.random);
      const num = el('input', 'num'); num.type = 'number'; num.step = '1'; num.value = prev.value;
      num.disabled = rnd.checked;
      rnd.onchange = () => { num.disabled = rnd.checked; };
      const r1 = el('label', 'row'); r1.append(el('span', 'row-wide', 'Random seed'), rnd);
      setCard.append(r1, inlineRow(f.label, num));
      refs.push({ key, get: () => ({ random: rnd.checked, value: parseInt(num.value || '0', 10) }) });
    } else if (f.type === 'image') {
      setCard.appendChild(el('div', 'row empty', f.label + ': photo inputs are coming in the H3 update.'));
    }
  }
  if (setCard.childElementCount) form.appendChild(setCard);

  for (const f of loraFields) {
    const key = f.node + '.' + (f.type === 'loras' ? 'loras' : 'lora');
    form.appendChild(el('h3', 'sub-title', f.label));
    const card = el('div', 'card group');
    const list = el('div');
    const optionList = spec.loras || [];
    if (f.type === 'loras') {
      const rows = saved[key] || f.rows;
      for (const r of rows) list.appendChild(loraRowEl(f, r, optionList, list));
      const add = el('button', 'btn plain add-row', '+ Add LoRA');
      add.type = 'button';
      add.onclick = () => list.appendChild(loraRowEl(f, { on: true, lora: optionList[0] || '', strength: 1 }, optionList, list));
      const foot = el('div', 'row-footer left'); foot.appendChild(add);
      card.append(list, foot);
      refs.push({ key, get: () => [...list.children].map(r => r._get()) });
    } else {
      const r = saved[key] || { on: true, lora: f.lora, strength: f.strength };
      const row = loraRowEl(f, r, optionList, list);
      row.querySelector('.icon-btn').remove();
      card.appendChild(row);
      refs.push({ key, get: () => row._get() });
    }
    form.appendChild(card);
  }
  if (!form.childElementCount) {
    form.appendChild(el('p', 'group-note',
      'This workflow has no @ tagged nodes, so there is nothing to fill in. It runs as saved.'));
  }
  updateGenerate();
}

function collect() {
  const values = {}; let size = null;
  for (const r of refs) {
    if (r.key === '__size') size = r.get(); else values[r.key] = r.get();
  }
  return { values, size };
}

async function loadSpec() {
  wfName = $('wf').value;
  localStorage.setItem('wf:last', wfName);
  $('create-form').replaceChildren(el('p', 'group-note', 'Loading workflow\u2026'));
  try {
    spec = await api('/workflow/' + encodeURIComponent(wfName));
    let saved = {};
    try { saved = JSON.parse(localStorage.getItem('vals:' + wfName) || '{}'); } catch (e) { saved = {}; }
    renderForm(saved);
  } catch (e) {
    spec = null;
    $('create-form').replaceChildren(el('p', 'group-note error', e.message));
    updateGenerate();
  }
}

async function loadWorkflows() {
  try {
    const { workflows } = await api('/workflows');
    const s = $('wf');
    s.replaceChildren();
    if (!workflows.length) {
      $('create-form').replaceChildren(el('p', 'group-note',
        'No workflows yet. Add an API-format export to the workflows folder in the repo.'));
      return;
    }
    for (const w of workflows) {
      const o = el('option', '', w.replace(/\.json$/i, '')); o.value = w; s.appendChild(o);
    }
    const last = localStorage.getItem('wf:last');
    if (last && workflows.includes(last)) s.value = last;
    await loadSpec();
  } catch (e) {
    $('create-form').replaceChildren(el('p', 'group-note error', e.message));
  }
}

function updateGenerate() {
  const btn = $('gen-btn'), note = $('gen-note');
  const busy = watching !== null;
  const ready = comfyState === 'running';
  btn.disabled = !spec || busy || !ready;
  btn.textContent = busy ? 'Generating\u2026' : 'Generate';
  note.replaceChildren();
  if (!ready && !busy) {
    const msg = comfyState === 'deploying' ? 'ComfyUI is deploying. Generate unlocks when it is ready. '
                                           : 'ComfyUI is not running. ';
    note.append(msg);
    if (comfyState !== 'deploying') {
      const b = el('button', 'btn plain inline-link', 'Deploy it in Control');
      b.type = 'button'; b.onclick = () => showTab('control');
      note.appendChild(b);
    }
  }
}

/* ---------- jobs ---------- */
function mediaEl(job, file, controls) {
  const src = '/media/' + job + '/' + encodeURIComponent(file);
  if (isVideo(file)) {
    const v = el('video'); v.src = src; v.playsInline = true; v.loop = true; v.muted = !controls;
    v.controls = !!controls; v.preload = 'metadata';
    return v;
  }
  const i = el('img'); i.src = src; i.alt = file; i.loading = 'lazy';
  return i;
}

function renderJob(j) {
  const card = $('job');
  card.hidden = false;
  const st = $('job-state'), txt = $('job-text'), res = $('job-results');
  const secs = Math.max(0, Math.round((Date.now() / 1000) - (j.created || Date.now() / 1000)));
  const clock = Math.floor(secs / 60) + ':' + String(secs % 60).padStart(2, '0');
  if (ACTIVE.includes(j.status)) {
    st.className = 'status busy';
    txt.textContent = (STEP_TEXT[j.status] || j.text || 'Working') + '  \u00b7  ' + clock;
    res.replaceChildren();
  } else if (j.status === 'done') {
    st.className = 'status running';
    txt.textContent = 'Done in ' + (j.seconds ? Math.floor(j.seconds / 60) + ':' +
                      String(j.seconds % 60).padStart(2, '0') : clock);
    res.replaceChildren();
    for (const f of j.files || []) {
      const m = mediaEl(j.job, f, true);
      m.onclick = () => openViewer(j.job, f, j.files);
      res.appendChild(m);
    }
  } else if (j.status === 'failed') {
    st.className = 'status failed';
    txt.textContent = j.text || 'Failed';
    res.replaceChildren();
  }
}

function watchJob(id) {
  watching = id;
  updateGenerate();
  const tick = async () => {
    let j;
    try { j = await api('/job/' + id); } catch (e) { setTimeout(tick, 5000); return; }
    renderJob(j);
    if (ACTIVE.includes(j.status)) { setTimeout(tick, 2500); return; }
    watching = null;
    updateGenerate();
    if (j.status === 'done') {
      toast('Your ' + (j.files && j.files.some(isVideo) ? 'video' : 'image') + ' is ready.', false);
      loadGallery();
    } else if (j.status === 'failed') {
      toast('Generation failed. ' + (j.text || ''), true);
    }
  };
  tick();
}

async function generate() {
  if (!spec) return;
  const { values, size } = collect();
  const saved = Object.assign({}, values); if (size) saved.__size = size;
  localStorage.setItem('vals:' + wfName, JSON.stringify(saved));
  $('gen-btn').disabled = true;
  renderJob({ status: 'starting', created: Date.now() / 1000 });
  try {
    const j = await api('/generate', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                       body: JSON.stringify({ workflow: wfName, values, size }) });
    watchJob(j.job);
  } catch (e) {
    renderJob({ status: 'failed', text: e.message });
    updateGenerate();
  }
}

/* ---------- gallery & viewer ---------- */
async function loadGallery() {
  const g = $('gallery');
  try {
    const { items } = await api('/gallery');
    g.replaceChildren();
    if (!items.length) { g.appendChild(el('p', 'group-note', 'Nothing here yet. Your results will appear here.')); return; }
    for (const it of items) {
      const tile = el('button', 'tile');
      tile.type = 'button';
      tile.setAttribute('aria-label', (it.prompt || it.workflow || 'Result'));
      tile.appendChild(mediaEl(it.job, it.files[0], false));
      if (it.files.some(isVideo)) tile.appendChild(el('span', 'tile-badge', '\u25B6'));
      tile.onclick = () => openViewer(it.job, it.files[0], it.files, it.prompt);
      g.appendChild(tile);
    }
  } catch (e) {
    g.replaceChildren(el('p', 'group-note error', e.message));
  }
}

function openViewer(job, file, files, caption) {
  const v = $('viewer');
  const stage = $('viewer-stage');
  stage.replaceChildren(mediaEl(job, file, true));
  const src = '/media/' + job + '/' + encodeURIComponent(file);
  const save = $('viewer-save'); save.href = src; save.download = file;
  $('viewer-caption').textContent = caption || '';
  const share = $('viewer-share');
  share.hidden = !(navigator.share && navigator.canShare);
  share.onclick = async () => {
    try {
      const blob = await (await fetch(src)).blob();
      const f = new File([blob], file, { type: blob.type });
      if (navigator.canShare({ files: [f] })) await navigator.share({ files: [f] });
    } catch (e) { /* cancelled */ }
  };
  v.hidden = false;
  $('viewer-close').focus();
}
function closeViewer() {
  $('viewer').hidden = true;
  $('viewer-stage').replaceChildren();
}

/* ---------- start ---------- */
$('seg-create').onclick = () => showTab('create');
$('seg-control').onclick = () => showTab('control');
$('wf').onchange = loadSpec;
$('gen-btn').onclick = generate;
$('viewer-close').onclick = closeViewer;
$('viewer').addEventListener('click', (e) => { if (e.target.id === 'viewer') closeViewer(); });
document.addEventListener('keydown', (e) => { if (e.key === 'Escape') closeViewer(); });
showTab(START_TAB === 'control' || location.hash === '#control' ? 'control' : 'create');
loadWorkflows();
loadGallery();
api('/job/latest').then(j => {
  if (ACTIVE.includes(j.status)) watchJob(j.job);
}).catch(() => {});
"""


# ---------------------------------------------------------------------------
# Create screen: workflow templates, jobs and outputs
# ---------------------------------------------------------------------------
GPU_URL = "https://sunil-dasm--modal-comfyui-comfygpu-ui.modal.run"
WORKFLOW_DIR = "workflows"
jobs = modal.Dict.from_name("comfy-control-jobs", create_if_missing=True)
outputs_vol = modal.Volume.from_name("comfy-control-outputs", create_if_missing=True)

NAME_INPUT_FOLDERS = {
    "unet_name": "diffusion_models", "ckpt_name": "checkpoints", "lora_name": "loras",
    "vae_name": "vae", "clip_name": "text_encoders", "clip_name1": "text_encoders",
    "clip_name2": "text_encoders", "model_name": "diffusion_models",
}
LORA_LOADERS = {"LoraLoader", "LoraLoaderModelOnly"}
LATENT_TYPES = {"EmptyLatentImage", "EmptySD3LatentImage", "EmptyHunyuanLatentVideo"}
SAFE_JOB = re.compile(r"^[0-9]{8}-[0-9]{6}-[a-f0-9]{6}$")
SAFE_FILE = re.compile(r"^[A-Za-z0-9 _.\-()+]+$")


def model_lists(models_src: str) -> dict:
    """Names ComfyUI shows per folder, derived from models.py."""
    ns: dict = {}
    try:
        exec(models_src, {"__builtins__": {}}, ns)  # plain data file
    except Exception:
        ns = {}
    entries = list(ns.get("models", [])) + list(ns.get("models_ext", []))
    if not entries:  # fallback: regex scan
        for m in re.finditer(r'"filename":\s*"([^"]+)"[^}]*?"model_dir":\s*"([^"]+)"', models_src):
            entries.append({"filename": m.group(1), "model_dir": m.group(2)})
    out: dict = {}
    for e in entries:
        if not isinstance(e, dict) or "filename" not in e or "model_dir" not in e:
            continue
        top, _, sub = e["model_dir"].partition("/")
        name = e["filename"].split("/")[-1]
        out.setdefault(top, set()).add(f"{sub}/{name}" if sub else name)
    return {k: sorted(v, key=str.lower) for k, v in out.items()}


def _title(node) -> str:
    return (node.get("_meta") or {}).get("title", "")


def _sorted_nodes(graph):
    return sorted(graph.items(), key=lambda kv: int(kv[0]) if str(kv[0]).isdigit() else 0)


def latent_presets(graph):
    """If several latent size nodes exist and one is wired in, offer them as presets."""
    latents = {nid: n for nid, n in graph.items() if n.get("class_type") in LATENT_TYPES
               and not _title(n).startswith("@")}
    if len(latents) < 2:
        return None
    used = set()
    for n in graph.values():
        for v in n.get("inputs", {}).values():
            if isinstance(v, list) and len(v) == 2 and str(v[0]) in latents:
                used.add(str(v[0]))
    if len(used) != 1:
        return None
    current = used.pop()
    opts = []
    for nid, n in latents.items():
        w, h = n["inputs"].get("width"), n["inputs"].get("height")
        if not isinstance(w, int) or not isinstance(h, int):
            continue
        shape = "square" if w == h else ("portrait" if h > w else "landscape")
        opts.append({"id": nid, "label": f"{w} \u00d7 {h} {shape}", "w": w, "h": h})
    opts.sort(key=lambda o: (0 if o["w"] == o["h"] else 1 if o["h"] > o["w"] else 2, o["w"] * o["h"]))
    return {"current": current, "options": opts}


def build_spec(graph, lists):
    fields = []
    for nid, node in _sorted_nodes(graph):
        title = _title(node)
        if not title.startswith("@"):
            continue
        label = title[1:].strip() or node.get("class_type", "")
        ct, ins = node.get("class_type", ""), node.get("inputs", {})
        if ct.startswith("Power Lora Loader"):
            rows = [{"key": k, "on": bool(v.get("on")), "lora": v.get("lora", ""),
                     "strength": v.get("strength", 1)}
                    for k, v in ins.items() if k.startswith("lora_") and isinstance(v, dict)]
            fields.append({"node": nid, "type": "loras", "label": label, "rows": rows})
        elif ct in LORA_LOADERS:
            fields.append({"node": nid, "type": "lora", "label": label, "lora": ins.get("lora_name", ""),
                           "strength": ins.get("strength_model", 1), "on": True})
        elif ct == "LoadImage":
            fields.append({"node": nid, "type": "image", "label": label})
        elif label.lower() == "seed" or ct.startswith("Seed"):
            key = "seed" if "seed" in ins else next((k for k, v in ins.items() if isinstance(v, int)), None)
            if key:
                fields.append({"node": nid, "type": "seed", "label": label, "input": key,
                               "value": ins[key] if isinstance(ins[key], int) and ins[key] >= 0 else 0})
        else:
            name_keys = [k for k in ins if k in NAME_INPUT_FOLDERS and isinstance(ins[k], str)]
            for key, v in ins.items():
                if isinstance(v, list) or isinstance(v, dict):
                    continue
                if name_keys and key not in name_keys:
                    continue  # model loaders: show only the file choice
                f = {"node": nid, "input": key,
                     "label": label if (name_keys and len(name_keys) == 1) or
                     len([x for x in ins.values() if not isinstance(x, (list, dict))]) == 1
                     else f"{label} {key.replace('_', ' ')}"}
                if isinstance(v, bool):
                    f.update(type="switch", value=v)
                elif isinstance(v, (int, float)):
                    f.update(type="number", value=v, integer=isinstance(v, int))
                elif key in NAME_INPUT_FOLDERS:
                    opts = list(lists.get(NAME_INPUT_FOLDERS[key], []))
                    if v and v not in opts:
                        opts.insert(0, v)
                    f.update(type="choice", value=v, options=opts)
                else:
                    long = ct.startswith("PrimitiveStringMultiline") or key in ("text", "prompt") \
                        or label.lower() in ("prompt", "negative")
                    f.update(type="textarea" if long else "text", value=v)
                fields.append(f)
    return {"fields": fields, "sizes": latent_presets(graph),
            "loras": lists.get("loras", [])}


def apply_values(graph, spec, values, size, job_id, rng):
    """Return a new graph with the app's values filled in."""
    g = json.loads(json.dumps(graph))
    tagged_seed_nodes = set()
    for f in spec["fields"]:
        node = g.get(f["node"])
        if node is None:
            continue
        ins = node["inputs"]
        key = f"{f['node']}.{f.get('input', f['type'])}"
        val = values.get(key)
        t = f["type"]
        if t == "loras":
            rows = val if isinstance(val, list) else f["rows"]
            for k in [k for k in ins if k.startswith("lora_")]:
                del ins[k]
            for i, r in enumerate(rows, start=1):
                if not r.get("lora"):
                    continue
                ins[f"lora_{i}"] = {"on": bool(r.get("on")), "lora": str(r["lora"]),
                                    "strength": float(r.get("strength", 1))}
        elif t == "lora":
            if isinstance(val, dict):
                ins["lora_name"] = str(val.get("lora") or ins.get("lora_name"))
                s = float(val.get("strength", 1)) if val.get("on", True) else 0.0
                ins["strength_model"] = s
                if "strength_clip" in ins:
                    ins["strength_clip"] = s
        elif t == "seed":
            tagged_seed_nodes.add(f["node"])
            if isinstance(val, dict) and not val.get("random", True):
                ins[f["input"]] = int(val.get("value", 0))
            else:
                ins[f["input"]] = rng.randint(0, 2**48)
        elif t == "image":
            if val:
                ins["image"] = str(val)
        elif val is not None and "input" in f:
            old = ins.get(f["input"])
            try:
                if isinstance(old, bool):
                    ins[f["input"]] = bool(val)
                elif isinstance(old, int):
                    ins[f["input"]] = int(float(val))
                elif isinstance(old, float):
                    ins[f["input"]] = float(val)
                else:
                    ins[f["input"]] = str(val)
            except (TypeError, ValueError):
                pass
    # randomise untagged literal seeds
    for nid, node in g.items():
        if nid in tagged_seed_nodes:
            continue
        for k in ("seed", "noise_seed"):
            if isinstance(node.get("inputs", {}).get(k), int):
                node["inputs"][k] = rng.randint(0, 2**48)
    # size preset: rewire
    presets = spec.get("sizes")
    if presets and size and size != presets["current"] and size in {o["id"] for o in presets["options"]}:
        for node in g.values():
            for k, v in node.get("inputs", {}).items():
                if isinstance(v, list) and len(v) == 2 and str(v[0]) == presets["current"]:
                    node["inputs"][k] = [size, v[1]]
    # output names
    for node in g.values():
        if "filename_prefix" in node.get("inputs", {}):
            node["inputs"]["filename_prefix"] = f"app/{job_id}"
    return g


@app.function(image=image, volumes={"/outputs": outputs_vol}, timeout=3600)
def run_job(job_id: str, graph: dict, meta: dict):
    import time
    import httpx

    def update(**kw):
        d = jobs.get(job_id) or {}
        d.update(kw)
        d["updated"] = time.time()
        jobs[job_id] = d

    start = time.time()
    c = httpx.Client(base_url=GPU_URL, timeout=httpx.Timeout(60, connect=30), follow_redirects=True)
    update(status="waking", text="Starting GPU")
    while True:
        try:
            if c.get("/api/system_stats", timeout=170).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        if time.time() - start > 1200:
            update(status="failed", text="The GPU did not start within 20 minutes. Check that ComfyUI is deployed.")
            return
        time.sleep(5)

    update(status="queued", text="Sending to ComfyUI")
    r = c.post("/api/prompt", json={"prompt": graph, "client_id": job_id})
    if r.status_code != 200:
        detail = r.text[:600]
        try:
            j = r.json()
            errs = [f"{v.get('class_type', '')}: {e.get('message', '')} {e.get('details', '')}"
                    for v in (j.get("node_errors") or {}).values() for e in v.get("errors", [])]
            detail = "; ".join(errs) or (j.get("error") or {}).get("message", detail)
        except Exception:
            pass
        update(status="failed", text=f"ComfyUI rejected the workflow. {detail}")
        return
    prompt_id = r.json().get("prompt_id")
    update(status="running", text="Generating", prompt_id=prompt_id)

    entry = None
    while True:
        time.sleep(3)
        if time.time() - start > 3300:
            update(status="failed", text="Stopped waiting after 55 minutes.")
            return
        try:
            h = c.get(f"/api/history/{prompt_id}").json()
        except Exception:
            continue
        if prompt_id not in h:
            continue
        entry = h[prompt_id]
        st = entry.get("status") or {}
        if st.get("status_str") == "error":
            msg = "Generation failed."
            for ev, data in st.get("messages", []):
                if ev == "execution_error":
                    msg = f"{data.get('node_type', '')}: {data.get('exception_message', '')}".strip(": ")
            update(status="failed", text=msg[:600])
            return
        if st.get("completed") or entry.get("outputs"):
            break

    update(status="saving", text="Saving results")
    folder = f"/outputs/{job_id}"
    os.makedirs(folder, exist_ok=True)
    files = []
    for out in (entry.get("outputs") or {}).values():
        for items in out.values():
            if not isinstance(items, list):
                continue
            for it in items:
                if not isinstance(it, dict) or "filename" not in it or it.get("type", "output") != "output":
                    continue
                resp = c.get("/api/view", params={"filename": it["filename"],
                                                  "subfolder": it.get("subfolder", ""),
                                                  "type": "output"}, timeout=600)
                if resp.status_code == 200:
                    name = os.path.basename(it["filename"])
                    with open(f"{folder}/{name}", "wb") as fh:
                        fh.write(resp.content)
                    files.append(name)
    meta = dict(meta, files=files, seconds=round(time.time() - start))
    with open(f"{folder}/meta.json", "w") as fh:
        json.dump(meta, fh)
    outputs_vol.commit()
    if not files:
        update(status="failed", text="Finished, but the workflow saved no output files.", files=[])
        return
    update(status="done", text="Done", files=files, seconds=meta["seconds"])


@app.function(
    image=image,
    secrets=[modal.Secret.from_name("comfy-control-secret")],
    volumes={"/outputs": outputs_vol},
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
        if request.url.path != "/" and request.method == "GET" or request.url.path == "/generate":
            from fastapi.responses import JSONResponse as _J
            return _J({"error": f"GitHub error {code}: {hint}"}, status_code=502)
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

    # ---------- create ----------
    from fastapi import Body
    from fastapi.responses import FileResponse, JSONResponse

    def load_template(name: str):
        if not re.match(r"^[A-Za-z0-9 _.\-()+]+\.json$", name):
            raise HTTPException(status_code=400, detail="Bad workflow name")
        text, _ = get_file(f"{WORKFLOW_DIR}/{name}")
        graph = json.loads(text)
        if not isinstance(graph, dict) or not all(isinstance(v, dict) and "class_type" in v
                                                  for v in graph.values()):
            raise HTTPException(status_code=400,
                                detail="This file is not in API format. Export it with Workflow > Export (API).")
        return graph

    def current_lists():
        try:
            src, _ = get_file("models.py")
            return model_lists(src)
        except Exception:
            return {}

    @api.get("/workflows", dependencies=[Depends(auth)])
    def workflows():
        r = gh.get(f"/repos/{REPO}/contents/{WORKFLOW_DIR}", params={"ref": BRANCH})
        if r.status_code == 404:
            return {"workflows": []}
        r.raise_for_status()
        names = sorted((f["name"] for f in r.json() if f.get("name", "").endswith(".json")), key=str.lower)
        return {"workflows": names}

    @api.get("/workflow/{name}", dependencies=[Depends(auth)])
    def workflow(name: str):
        return build_spec(load_template(name), current_lists())

    @api.post("/generate", dependencies=[Depends(auth)])
    def generate(payload: dict = Body(...)):
        name = str(payload.get("workflow", ""))
        state = summarize()["state"]
        if state != "running":
            return JSONResponse({"error": "ComfyUI is not running. Deploy it in the Control tab first."},
                                status_code=409)
        graph = load_template(name)
        spec = build_spec(graph, current_lists())
        job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + pysecrets.token_hex(3)
        final = apply_values(graph, spec, payload.get("values") or {}, payload.get("size"),
                             job_id, random.SystemRandom())
        prompt_text = next((str(v) for k, v in (payload.get("values") or {}).items()
                            if isinstance(v, str) and len(v) > 0), "")
        meta = {"job": job_id, "workflow": name, "prompt": prompt_text[:300], "created": time.time()}
        jobs[job_id] = {"status": "starting", "text": "Starting", "workflow": name, "created": time.time()}
        jobs["latest"] = job_id
        run_job.spawn(job_id, final, meta)
        return {"job": job_id}

    @api.get("/job/{job_id}", dependencies=[Depends(auth)])
    def job(job_id: str):
        if job_id == "latest":
            job_id = jobs.get("latest") or ""
        if not SAFE_JOB.match(job_id):
            return {"status": "none"}
        return dict(jobs.get(job_id) or {"status": "none"}, job=job_id)

    @api.get("/gallery", dependencies=[Depends(auth)])
    def gallery():
        try:
            outputs_vol.reload()
        except Exception:
            pass
        items = []
        if os.path.isdir("/outputs"):
            for d in sorted(os.listdir("/outputs"), reverse=True)[:40]:
                try:
                    with open(f"/outputs/{d}/meta.json") as fh:
                        meta = json.load(fh)
                except Exception:
                    continue
                if meta.get("files"):
                    items.append(meta)
        return {"items": items}

    @api.get("/media/{job_id}/{filename}", dependencies=[Depends(auth)])
    def media(job_id: str, filename: str):
        if not SAFE_JOB.match(job_id) or not SAFE_FILE.match(filename):
            raise HTTPException(status_code=404)
        path = f"/outputs/{job_id}/{filename}"
        if not os.path.isfile(path):
            try:
                outputs_vol.reload()
            except Exception:
                pass
        if not os.path.isfile(path):
            raise HTTPException(status_code=404)
        return FileResponse(path, headers={"Cache-Control": "private, max-age=86400"})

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
<h1 id="page-title">Create</h1>
<div class="segmented" role="tablist">
  <button id="seg-create" type="button" role="tab" aria-selected="true">Create</button>
  <button id="seg-control" type="button" role="tab" aria-selected="false">Control</button>
</div>
{note}

<div id="tab-create" role="tabpanel">
  <div class="card group">
    <label class="row"><span class="row-label">Workflow</span>
      <div class="select-wrap inline"><select id="wf"></select></div></label>
  </div>
  <p class="group-note">Fields come from nodes titled with @ in each workflow.</p>
  <div id="create-form"></div>
  <button id="gen-btn" class="btn primary wide" type="button" disabled>Generate</button>
  <p id="gen-note" class="group-note"></p>
  <section id="job" class="card job" hidden aria-live="polite">
    <div id="job-state" class="status busy"><span class="dot"></span>
      <div id="job-text" class="status-text">Starting</div></div>
    <div id="job-results" class="results"></div>
  </section>
  <h2 class="group-title">Gallery</h2>
  <div id="gallery" class="gallery"><p class="group-note">Loading\u2026</p></div>
</div>

<div id="tab-control" role="tabpanel" hidden>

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
</div>
</main>
<div id="toasts" aria-live="polite"></div>
<div id="viewer" class="viewer" hidden role="dialog" aria-modal="true" aria-label="Result">
  <div class="viewer-bar">
    <button id="viewer-close" class="btn" type="button">Done</button>
    <div class="viewer-actions">
      <button id="viewer-share" class="btn" type="button" hidden>Share</button>
      <a id="viewer-save" class="btn" href="#" download>Save</a>
    </div>
  </div>
  <div id="viewer-stage" class="viewer-stage"></div>
  <p id="viewer-caption" class="viewer-caption"></p>
</div>
<script>const CANVAS = {json.dumps(CANVAS)}; let pending = {pending_js}; const START_TAB = {json.dumps("control" if msg else "create")};</script>
<script>{PAGE_JS}</script>
<script>{CREATE_JS}</script>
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
