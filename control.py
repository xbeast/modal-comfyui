"""ComfyUI control panel on Modal.

Password-protected web page that edits the GitHub repo (models.py, plugins.py)
and triggers the existing GitHub Actions workflows (deploy.yml, stop.yml).

Needs Modal secret "comfy-control-secret" with keys:
  GITHUB_TOKEN    fine-grained token, repo Contents + Actions read/write
  PANEL_PASSWORD  password for the panel (username: anything)
and Modal secret "venice-secret" with key:
  VENICE_API_KEY  Venice inference key, for the "Venice" entries on the Create tab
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
# PANEL_BRANCH / PANEL_GPU_URL let a test copy (modal serve) read a branch and talk to a
# test ComfyUI; they are baked into the image so the container sees the same values.
BRANCH = os.getenv("PANEL_BRANCH", "main")
_GPU_URL_DEFAULT = "https://sunil-dasm--modal-comfyui-comfygpu-ui.modal.run"
image = (
    modal.Image.debian_slim(python_version="3.12")
    .apt_install("ffmpeg")
    .pip_install("fastapi[standard]", "httpx", "websockets")
    .env({"PANEL_BRANCH": BRANCH, "PANEL_GPU_URL": os.getenv("PANEL_GPU_URL", _GPU_URL_DEFAULT)})
)

REPO = "xbeast/modal-comfyui"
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
.row-label { flex: 0 1 auto; min-width: 76px; max-width: 58%; font-size: 16px; }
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
  .row-label { min-width: 64px; }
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
  background: var(--fill); padding: 6px 4px; text-align: center; font-size: 16px; }
.lora-row .select-wrap select { font-size: 16px; }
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
.progress { height: 6px; border-radius: 999px; background: var(--fill); overflow: hidden; margin-top: 14px; }
.progress-fill { height: 100%; width: 0; border-radius: 999px; background: var(--blue);
  transition: width .6s ease; }
.job .status { align-items: flex-start; }
.job .status .dot { margin-top: 6px; }
#job-sub { margin-top: 2px; }
.sheet { position: fixed; left: 0; right: 0; bottom: 0; z-index: 25; display: flex; justify-content: center;
  padding: 0 12px calc(12px + env(safe-area-inset-bottom)); pointer-events: none; }
.sheet-card { pointer-events: auto; width: min(460px, 100%); display: grid;
  grid-template-columns: 64px 1fr; gap: 12px 14px; align-items: center; padding: 14px;
  border-radius: 20px; background: color-mix(in srgb, var(--card) 94%, transparent);
  -webkit-backdrop-filter: saturate(180%) blur(24px); backdrop-filter: saturate(180%) blur(24px);
  box-shadow: 0 12px 40px rgba(0,0,0,.25); animation: rise .35s cubic-bezier(.2,.9,.3,1.15); }
.sheet-thumb { width: 64px; height: 64px; border-radius: 12px; overflow: hidden; background: var(--fill); }
.sheet-thumb img, .sheet-thumb video { width: 100%; height: 100%; object-fit: cover; display: block; }
.sheet-title { font-weight: 600; font-size: 17px; }
.sheet-actions { grid-column: 1 / -1; display: flex; gap: 10px; }
.sheet-actions .btn { flex: 1; margin: 0; min-height: 44px; }
.btn.secondary { background: var(--fill); color: var(--text); }
@keyframes rise { from { transform: translateY(40px); opacity: 0; } }
@media (prefers-reduced-motion: reduce) { .sheet-card { animation: none; } .progress-fill { transition: none; } }
.title-row { display: flex; align-items: baseline; justify-content: space-between; gap: 12px; margin: 0 4px 8px; }
.title-row .group-title { margin: 0; }
.btn.plain.toggle-link { margin: 0; font-size: 15px; }
.slide-left { animation: slideL .28s cubic-bezier(.2,.8,.3,1); }
.slide-right { animation: slideR .28s cubic-bezier(.2,.8,.3,1); }
@keyframes slideL { from { transform: translateX(28px); opacity: .4; } }
@keyframes slideR { from { transform: translateX(-28px); opacity: .4; } }
@media (prefers-reduced-motion: reduce) { .slide-left, .slide-right { animation: none; } }
main { overflow-x: hidden; }
.ref-row { gap: 12px; padding-top: 8px; padding-bottom: 8px; }
.ref-row.off .ref-thumb, .ref-row.off .ref-main { opacity: .45; }
.ref-thumb { flex: none; width: 48px; height: 48px; border-radius: 10px; overflow: hidden;
  background: var(--fill); display: grid; place-items: center; }
.ref-thumb img, .ref-thumb video { width: 100%; height: 100%; object-fit: cover; display: block; }
.ref-icon { font-size: 20px; color: var(--secondary); }
.ref-main { flex: 1; min-width: 0; }
.ref-label { font-size: 16px; }
.ref-file { font-size: 13px; color: var(--secondary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.ref-row .btn.small { flex: none; margin: 0; }
.btn.plain.cancel-link { color: var(--red); margin: 12px 0 0; font-size: 15px; }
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
  if (document.hidden) systemNotify(text);
}

function systemNotify(text, tag) {
  if (!('Notification' in window) || Notification.permission !== 'granted') return;
  const opts = { body: text, icon: '/icon-192.png', badge: '/icon-192.png', tag: tag || 'comfyui' };
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.getRegistration().then((reg) => {
      if (reg) reg.showNotification('ComfyUI', opts);
      else { try { new Notification('ComfyUI', opts); } catch (e) { /* not allowed here */ } }
    });
  } else {
    try { new Notification('ComfyUI', opts); } catch (e) { /* not allowed here */ }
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
  if (window.comfyStateSet) window.comfyStateSet(state, s.gpu);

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
    if (r.status === 401) { location.href = '/login'; return; }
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

function setupNotifyButtons() {
  const ids = ['notify-btn', 'notify-btn-create'];
  const show = 'Notification' in window && Notification.permission === 'default';
  for (const id of ids) {
    const b = $(id);
    if (!b) continue;
    b.hidden = !show;
    b.onclick = () => Notification.requestPermission().then(setupNotifyButtons);
  }
}
setupNotifyButtons();
document.addEventListener('visibilitychange', () => { if (!document.hidden) poll(); });
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(() => {});
if (location.search) history.replaceState(null, '', '/' + location.hash);
poll();
"""


CREATE_JS = r"""
let spec = null, wfName = '', refs = [], watching = null, comfyState = 'unknown';
const ACTIVE = ['starting', 'waking', 'queued', 'running', 'saving'];
const STEP_TEXT = { starting: 'Starting', waking: 'Starting GPU', queued: 'Preparing',
                    running: 'Generating', saving: 'Saving results' };
const isVideo = (f) => /\.(mp4|webm|mov|mkv)$/i.test(f);
let comfyGpu = '';
const GPU_MEM = { 'L4': 24, 'A10': 24, 'L40S': 48, 'A100-40GB': 40, 'A100-80GB': 80, 'RTX-PRO-6000': 96, 'H100': 80, 'H200': 141, 'B200': 180 };
window.comfyStateSet = (st, gpu) => { comfyState = st; comfyGpu = gpu || ''; updateGenerate(); };

async function api(path, opts) {
  const r = await fetch(path, Object.assign({ cache: 'no-store' }, opts || {}));
  let j = {};
  try { j = await r.json(); } catch (e) { /* not json */ }
  if (r.status === 401) { location.href = '/login'; throw new Error('Signed out'); }
  if (!r.ok) throw new Error(j.error || j.detail || ('HTTP ' + r.status));
  return j;
}

/* ---------- tabs ---------- */
let currentTab = 'create';
function showTab(name, dir) {
  const changed = name !== currentTab;
  currentTab = name;
  if (changed && dir) {
    const panel = $('tab-' + name);
    panel.classList.remove('slide-left', 'slide-right');
    void panel.offsetWidth;
    panel.classList.add(dir === 'left' ? 'slide-left' : 'slide-right');
  }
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


function refRowEl(f, prev) {
  const isAudio = f.type === 'audio', isVid = f.type === 'video';
  let state = Object.assign({ mode: f.current ? 'keep' : 'off', id: '', name: '' }, prev || {});
  const row = el('div', 'row ref-row');
  const thumb = el('div', 'ref-thumb');
  const main = el('div', 'ref-main');
  const title = el('div', 'ref-label', f.label);
  const sub = el('div', 'ref-file');
  main.append(title, sub);
  const pick = el('button', 'btn small secondary', 'Choose');
  pick.type = 'button';
  const input = el('input');
  input.type = 'file'; input.hidden = true;
  input.accept = isAudio ? 'audio/*,.wav,.mp3,.flac,.ogg,.m4a'
               : isVid ? 'video/*,.mp4,.mov,.webm,.mkv,.m4v' : 'image/*';
  const use = switchEl(state.mode !== 'off');
  use.setAttribute('aria-label', 'Use ' + f.label);

  function paint() {
    thumb.replaceChildren();
    row.classList.toggle('off', state.mode === 'off');
    if (state.mode === 'upload' && state.id) {
      if (isAudio) thumb.appendChild(el('span', 'ref-icon', '\u266A'));
      else if (isVid) {
        const v = el('video'); v.src = '/input/' + state.id + '#t=0.1'; v.muted = true;
        v.playsInline = true; v.preload = 'metadata'; thumb.appendChild(v);
      }
      else { const i = el('img'); i.src = '/input/' + state.id; i.alt = ''; thumb.appendChild(i); }
      sub.textContent = state.name || state.id;
    } else {
      thumb.appendChild(el('span', 'ref-icon', isAudio ? '\u266A' : isVid ? '\u25B6' : '\u25A1'));
      sub.textContent = state.mode === 'off' ? 'Not used' : (f.current ? 'Saved: ' + f.current : 'No file');
    }
  }
  pick.onclick = () => input.click();
  input.onchange = async () => {
    const file = input.files && input.files[0];
    if (!file) return;
    sub.textContent = 'Uploading\u2026';
    const fd = new FormData();
    fd.append('file', file); fd.append('kind', f.type);
    try {
      const r = await api('/upload', { method: 'POST', body: fd });
      state = { mode: 'upload', id: r.id, name: file.name };
      use.checked = true;
    } catch (e) {
      toast('Upload failed. ' + e.message, true);
    }
    input.value = '';
    paint();
  };
  use.onchange = () => {
    if (!use.checked) state = Object.assign({}, state, { mode: 'off' });
    else state = Object.assign({}, state, { mode: state.id ? 'upload' : 'keep' });
    paint();
  };
  row.append(thumb, main, pick, use, input);
  row._get = () => state;
  paint();
  return row;
}

function renderForm(saved) {
  const form = $('create-form');
  form.replaceChildren();
  refs = [];
  const texts = spec.fields.filter(f => f.type === 'textarea');
  const rank = { number: 0, text: 0, switch: 0, seed: 1, choice: 2 };
  const settings = spec.fields.filter(f => f.type in rank && !f.top)
    .map((f, i) => [f, i]).sort((a, b) => (rank[a[0].type] - rank[b[0].type]) || (a[1] - b[1])).map(x => x[0]);
  const refFields = spec.fields.filter(f => ['image', 'audio', 'video'].includes(f.type));
  const loraFields = spec.fields.filter(f => f.type === 'loras' || f.type === 'lora');

  const optionIds = (f) => f.options.map(o => typeof o === 'string' ? o : o.id);
  const tops = spec.fields.filter(f => f.top);
  if (tops.length) {
    const card = el('div', 'card group');
    for (const f of tops) {
      const key = f.node + '.' + f.input;
      const [wrap, s] = selectEl(f.options, optionIds(f).includes(saved[key]) ? saved[key] : f.value);
      card.appendChild(inlineRow(f.label, wrap));
      refs.push({ key, get: () => s.value });
      if (f.reload) s.onchange = () => {   // other models have other settings: rebuild the form
        localStorage.setItem('vals:' + wfName, JSON.stringify(collect().values));
        loadSpec();
      };
    }
    form.appendChild(card);
    if (spec.note) form.appendChild(el('p', 'group-note', spec.note));
  }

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
      const [wrap, s] = selectEl(f.options, optionIds(f).includes(saved[key]) ? saved[key] : f.value);
      setCard.appendChild(inlineRow(f.label, wrap));
      refs.push({ key, get: () => s.value });
    } else if (f.type === 'number') {
      const i = el('input', 'num');
      i.type = 'number'; i.step = f.step ? String(f.step) : f.integer ? '1' : 'any'; i.value = saved[key] ?? f.value;
      if (f.max != null) { i.max = String(f.max); if (Number(i.value) > f.max) i.value = f.max; }
      if (f.min != null) { i.min = String(f.min); if (Number(i.value) < f.min) i.value = f.min; }
      if (f.step) i.addEventListener('change', () => {
        const n = Number(i.value);
        if (Number.isFinite(n)) i.value = Math.max(f.step, Math.round(n / f.step) * f.step);
      });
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
    }
  }
  if (setCard.childElementCount) form.appendChild(setCard);

  if (refFields.length) {
    const hasVideo = refFields.some(f => f.type === 'video');
    const head = el('h3', 'sub-title', hasVideo ? 'Video' : spec.venice ? 'Picture' : 'References');
    const card = el('div', 'card group');
    for (const f of refFields) {
      const key = f.node + '.' + f.input;
      const row = refRowEl(f, saved[key]);
      card.appendChild(row);
      refs.push({ key, get: () => row._get() });
    }
    const note = el('p', 'group-note', hasVideo && spec.venice
      ? 'Choose the video to work from (MP4, MOV or WebM, up to 100 MB). It is sent to Venice.'
      : hasVideo ? 'Choose the video to upscale (up to 300 MB). Its sound is kept as it is.'
      : spec.venice ? 'Choose the picture to work from (up to 25 MB). It is sent to Venice.'
      : 'Switch a reference off to leave it out. Kept files must still exist on the ComfyUI side; choose a new one if a run says a file is missing.');
    if (hasVideo && setCard.childElementCount) form.insertBefore(head, setCard);
    else form.appendChild(head);
    form.insertBefore(card, head.nextSibling);
    form.insertBefore(note, card.nextSibling);
  }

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
  const name = wfName;
  let saved = {};
  try { saved = JSON.parse(localStorage.getItem('vals:' + name) || '{}') || {}; } catch (e) { saved = {}; }
  try {
    let url = '/workflow/' + encodeURIComponent(name);
    if (name.startsWith('venice:') && saved['v.model']) url += '?model=' + encodeURIComponent(saved['v.model']);
    const got = await api(url);
    if ($('wf').value !== name) return;   // another workflow was picked meanwhile
    spec = got;
    renderForm(saved);
  } catch (e) {
    spec = null;
    $('create-form').replaceChildren(el('p', 'group-note error', e.message));
    updateGenerate();
  }
}

async function loadWorkflows() {
  try {
    const { workflows, venice = [] } = await api('/workflows');
    const s = $('wf');
    s.replaceChildren();
    if (!workflows.length && !venice.length) {
      $('create-form').replaceChildren(el('p', 'group-note',
        'No workflows yet. Add an API-format export to the workflows folder in the repo.'));
      return;
    }
    for (const w of workflows) {
      const o = el('option', '', w.replace(/\.json$/i, '')); o.value = w; s.appendChild(o);
    }
    if (venice.length) {
      const group = el('optgroup'); group.label = 'Venice (no GPU needed)';
      for (const v of venice) { const o = el('option', '', v.label); o.value = v.id; group.appendChild(o); }
      s.appendChild(group);
    }
    const last = localStorage.getItem('wf:last');
    if (last && (workflows.includes(last) || venice.some(v => v.id === last))) s.value = last;
    await loadSpec();
  } catch (e) {
    $('create-form').replaceChildren(el('p', 'group-note error', e.message));
  }
}

function updateGenerate() {
  const btn = $('gen-btn'), note = $('gen-note');
  const busy = watching !== null;
  const ready = comfyState === 'running' || !!(spec && spec.venice);
  btn.disabled = !spec || busy || !ready || !!spec.blocked;
  btn.textContent = busy ? 'Generating\u2026' : 'Generate';
  note.replaceChildren();
  if (spec && spec.blocked) note.append(spec.blocked);
  if (ready && !busy && spec && spec.blackwell && comfyGpu && !['RTX-PRO-6000', 'B200'].includes(comfyGpu)) {
    note.append('This workflow uses nvfp4 model files, which are made for Blackwell GPUs (RTX-PRO-6000, B200). On ' +
                comfyGpu + ' it may crash or run out of memory. ');
    const b = el('button', 'btn plain inline-link', 'Switch GPU in Control');
    b.type = 'button'; b.onclick = () => showTab('control', 'left');
    note.appendChild(b);
  } else if (ready && !busy && spec && spec.min_vram && comfyGpu && (GPU_MEM[comfyGpu] || 999) < spec.min_vram) {
    note.append('This workflow usually needs ' + spec.min_vram + ' GB or more. ComfyUI is running on ' +
                comfyGpu + ' (' + GPU_MEM[comfyGpu] + ' GB), so it may run out of memory. ');
    const b = el('button', 'btn plain inline-link', 'Switch GPU in Control');
    b.type = 'button'; b.onclick = () => showTab('control', 'left');
    note.appendChild(b);
  }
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
  const sub = $('job-sub'), bar = $('job-bar'), fill = $('job-bar-fill');
  const secs = Math.max(0, Math.round((Date.now() / 1000) - (j.created || Date.now() / 1000)));
  const clock = Math.floor(secs / 60) + ':' + String(secs % 60).padStart(2, '0');
  $('job-cancel').hidden = !ACTIVE.includes(j.status) || !j.job;
  if (ACTIVE.includes(j.status)) {
    st.className = 'status busy';
    if (j.cancel) { txt.textContent = 'Cancelling'; }
    const stage = j.status === 'running' ? (j.stage || 'Generating') : (j.text || STEP_TEXT[j.status] || 'Working');
    if (!j.cancel) txt.textContent = stage;
    const bits = [];
    if (j.step != null && j.steps) bits.push('Step ' + j.step + ' of ' + j.steps);
    if (j.node && j.node !== stage) bits.push(j.node);
    if (j.nodes_total) bits.push('Node ' + Math.min(j.nodes_done || 0, j.nodes_total) + ' of ' + j.nodes_total);
    bits.push(clock);
    sub.textContent = bits.join('  \u00b7  ');
    sub.hidden = false;
    let pct = null;
    if (j.nodes_total) {
      const base = Math.min(j.nodes_done || 0, j.nodes_total) - (j.step != null && j.steps ? 1 : 0);
      const part = j.step != null && j.steps ? j.step / j.steps : 0;
      pct = Math.max(0, Math.min(1, (Math.max(0, base) + part) / j.nodes_total));
    } else if (j.step != null && j.steps) {
      pct = j.step / j.steps;
    }
    bar.hidden = pct === null;
    if (pct !== null) fill.style.width = Math.round(pct * 100) + '%';
    res.replaceChildren();
  } else if (j.status === 'done') {
    st.className = 'status running';
    txt.textContent = 'Done';
    sub.textContent = 'Finished in ' + (j.seconds ? Math.floor(j.seconds / 60) + ':' +
                      String(j.seconds % 60).padStart(2, '0') : clock);
    sub.hidden = false;
    bar.hidden = true;
    res.replaceChildren();
    for (const f of j.files || []) {
      const m = mediaEl(j.job, f, true);
      m.onclick = () => openViewer(j.job, f, j.files);
      res.appendChild(m);
    }
  } else if (j.status === 'cancelled') {
    st.className = 'status stopped';
    txt.textContent = 'Cancelled';
    sub.textContent = j.text && j.text !== 'Cancelled.' ? j.text : 'Stopped on request.';
    sub.hidden = false;
    bar.hidden = true;
    res.replaceChildren();
  } else if (j.status === 'failed') {
    st.className = 'status failed';
    txt.textContent = 'Failed';
    sub.textContent = j.text || 'Something went wrong.';
    sub.hidden = false;
    bar.hidden = true;
    res.replaceChildren();
  }
}

function showReady(j) {
  const sheet = $('ready');
  const kind = (j.files || []).some(isVideo) ? 'video' : 'image';
  $('ready-title').textContent = 'Your ' + kind + ' is ready';
  $('ready-sub').textContent = j.seconds ? 'Finished in ' + Math.floor(j.seconds / 60) + ':' +
                               String(j.seconds % 60).padStart(2, '0') : '';
  const thumb = $('ready-thumb');
  thumb.replaceChildren();
  if (j.files && j.files.length) thumb.appendChild(mediaEl(j.job, j.files[0], false));
  $('ready-view').onclick = () => { sheet.hidden = true; openViewer(j.job, j.files[0], j.files); };
  $('ready-close').onclick = () => { sheet.hidden = true; };
  sheet.hidden = false;
  if (navigator.vibrate) navigator.vibrate([60, 40, 60]);
  if (document.hidden) systemNotify('Your ' + kind + ' is ready. Tap to view.', 'comfyui-ready');
}

async function cancelJob() {
  if (!watching || !confirm('Cancel this generation?')) return;
  const id = watching;
  try {
    const j = await api('/job/' + id + '/cancel', { method: 'POST' });
    renderJob(Object.assign({}, j, { job: id }));
  } catch (e) { toast('Could not cancel. ' + e.message, true); }
}

function watchJob(id) {
  watching = id;
  updateGenerate();
  const tick = async () => {
    let j;
    try { j = await api('/job/' + id); } catch (e) { setTimeout(tick, 5000); return; }
    renderJob(j);
    if (ACTIVE.includes(j.status)) { setTimeout(tick, document.hidden ? 5000 : 1500); return; }
    watching = null;
    updateGenerate();
    if (j.status === 'done') {
      showReady(j);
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
  if (spec.quote) {   // Venice videos cost real money per second: show the price first
    let q;
    try {
      q = await api('/venice/quote', { method: 'POST', headers: { 'Content-Type': 'application/json' },
                                       body: JSON.stringify({ workflow: wfName, values }) });
    } catch (e) { toast(e.message, true); updateGenerate(); return; }
    const ask = q.usd != null
      ? 'Venice will charge about $' + q.usd.toFixed(2) + ' for this video. Generate it?'
      : 'Venice gave no price for this video. ' + (q.error || '') + ' Generate it anyway?';
    if (!confirm(ask)) { updateGenerate(); return; }
  }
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
function galleryHidden() { return localStorage.getItem('gallery:hidden') === '1'; }
function applyGalleryVisibility() {
  const hidden = galleryHidden();
  $('gallery').hidden = hidden;
  $('gallery-hidden').hidden = !hidden;
  const b = $('gallery-toggle');
  b.textContent = hidden ? 'Show' : 'Hide';
  b.setAttribute('aria-expanded', hidden ? 'false' : 'true');
  if (hidden) $('gallery').replaceChildren();
}
function toggleGallery() {
  localStorage.setItem('gallery:hidden', galleryHidden() ? '0' : '1');
  applyGalleryVisibility();
  if (!galleryHidden()) loadGallery();
}

async function loadGallery() {
  const g = $('gallery');
  if (galleryHidden()) return;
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
$('seg-create').onclick = () => showTab('create', 'right');
$('seg-control').onclick = () => showTab('control', 'left');
/* ---------- swipe between tabs ---------- */
(function () {
  let sx = 0, sy = 0, st = 0, tracking = false;
  const EDGE = 24;
  const blocked = (t) => t.closest('input, textarea, select, pre, video, .viewer, .sheet, .lora-row, button');
  document.addEventListener('touchstart', (e) => {
    if (e.touches.length !== 1) { tracking = false; return; }
    const t = e.touches[0];
    tracking = !blocked(e.target) && t.clientX > EDGE && t.clientX < window.innerWidth - EDGE
               && $('viewer').hidden;
    sx = t.clientX; sy = t.clientY; st = Date.now();
  }, { passive: true });
  document.addEventListener('touchend', (e) => {
    if (!tracking) return;
    tracking = false;
    const t = e.changedTouches[0];
    const dx = t.clientX - sx, dy = t.clientY - sy;
    if (Date.now() - st > 700) return;
    if (Math.abs(dx) < 70 || Math.abs(dx) < Math.abs(dy) * 1.8) return;
    if (dx < 0 && currentTab === 'create') showTab('control', 'left');
    else if (dx > 0 && currentTab === 'control') showTab('create', 'right');
  }, { passive: true });
})();

$('wf').onchange = loadSpec;
$('gen-btn').onclick = generate;
$('job-cancel').onclick = cancelJob;
$('gallery-toggle').onclick = toggleGallery;
applyGalleryVisibility();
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


ICONS = {
    180: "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",
    192: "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",
    512: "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",
}

LOGIN_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#F2F2F7" media="(prefers-color-scheme: light)">
<meta name="theme-color" content="#000000" media="(prefers-color-scheme: dark)">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="ComfyUI">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" type="image/png" href="/icon-192.png">
<title>Sign in</title><style>__CSS__
.login { min-height: 100vh; min-height: 100dvh; display: grid; place-items: center; padding: 24px; }
.login-card { width: min(360px, 100%); text-align: center; }
.login-card img { width: 84px; height: 84px; border-radius: 20px; box-shadow: 0 8px 24px rgba(0,0,0,.18); }
.login-card h1 { font-size: 28px; margin: 18px 0 6px; }
.login-card p { color: var(--secondary); margin: 0 0 22px; font-size: 15px; }
.login-card input { width: 100%; font: inherit; font-size: 17px; border: 0; border-radius: 12px;
  padding: 14px 16px; background: var(--card); color: var(--text); box-shadow: var(--shadow); }
.login-card .btn { width: 100%; margin-top: 12px; }
.login-error { color: var(--red) !important; }
</style></head>
<body><main class="login"><form class="login-card" method="post" action="/login">
<img src="/icon-192.png" alt="">
<h1>ComfyUI</h1>
<p class="__ERRCLASS__">__MESSAGE__</p>
<input type="password" name="password" placeholder="Password" autocomplete="current-password"
       aria-label="Password" required autofocus>
<button class="btn primary" type="submit">Sign in</button>
</form></main></body></html>"""

MANIFEST = {
    "name": "ComfyUI",
    "short_name": "ComfyUI",
    "start_url": "/",
    "scope": "/",
    "display": "standalone",
    "background_color": "#F2F2F7",
    "theme_color": "#007AFF",
    "icons": [
        {"src": "/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any"},
        {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any"},
        {"src": "/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}

SERVICE_WORKER = """
self.addEventListener('install', () => self.skipWaiting());
self.addEventListener('activate', (e) => e.waitUntil(self.clients.claim()));
self.addEventListener('fetch', () => {});
self.addEventListener('notificationclick', (e) => {
  e.notification.close();
  e.waitUntil(self.clients.matchAll({ type: 'window', includeUncontrolled: true }).then((cs) => {
    for (const c of cs) { if ('focus' in c) return c.focus(); }
    return self.clients.openWindow('/');
  }));
});
"""
SESSION_COOKIE = "cc_session"
SESSION_DAYS = 90


# ---------------------------------------------------------------------------
# Create screen: workflow templates, jobs and outputs
# ---------------------------------------------------------------------------
GPU_URL = os.getenv("PANEL_GPU_URL", _GPU_URL_DEFAULT)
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
SAFE_INPUT = re.compile(r"^[a-f0-9]{16}\.(png|jpg|jpeg|webp|wav|mp3|flac|ogg|m4a|mp4|mov|webm|mkv|m4v)$")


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
        name = (e.get("local_name") or e["filename"]).split("/")[-1]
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


SEED_KEYS = ("seed", "noise_seed")
HEAVY_PREFIXES = ("MiniMaxH3", "WanSCAIL")  # workflows that need a 48 GB+ GPU
SIZE_STEP_PREFIXES = ("MiniMaxH3",)  # width/height must be multiples of 32
INPUT_EXTS = {"image": (".png", ".jpg", ".jpeg", ".webp"),
              "audio": (".wav", ".mp3", ".flac", ".ogg", ".m4a"),
              "video": (".mp4", ".mov", ".webm", ".mkv", ".m4v")}
UPLOAD_LIMIT_MB = {"image": 60, "audio": 60, "video": 300}
INPUT_LOADERS = {"LoadImage": ("image", "image"), "LoadAudio": ("audio", "audio"),
                 "LoadVideo": ("video", "file")}  # class_type -> (kind, input key)
REF_TYPES = ("image", "audio", "video")
TITLE_OPTIONS = re.compile(r"^(.*?)\s*\[([^\]]+)\]\s*$")  # "@Resolution [720p=720|4K=2160]"
# Segmented video jobs ($Segment / $Trim nodes): each part is upscaled as its own prompt,
# sized so a part holds about this many output pixel-frames (RAM/VRAM stay bounded).
SEGMENT_PIXEL_FRAMES = 500_000_000
SEGMENT_CONTEXT = 4          # extra frames on each side of a part, trimmed after upscaling
MAX_VIDEO_SECONDS = 180
# Chained video jobs ($Chunk / $Sample / $Decode / $Join nodes, SCAIL-2): the model makes a
# video in chunks of CHAIN_FRAMES, each continuing from the last CHAIN_OVERLAP frames of the
# one before. All chunks run in one prompt; the app adds a copy of the chunk nodes per chunk.
CHAIN_FRAMES = 81
CHAIN_OVERLAP = 5
CHAIN_MAX_CHUNKS = 12   # 917 frames: about 30 s at 30 fps


def pretty_label(raw: str) -> str:
    """'@MMVideoVae' -> 'Video Vae', '@MMImage1' -> 'Image 1', '@Prompt' -> 'Prompt'."""
    t = raw.strip()
    m = TITLE_OPTIONS.match(t)
    if m:
        t = m.group(1)                                       # drop a "[a=1|b=2]" option list
    t = re.sub(r"^[A-Z]{2,}(?=[A-Z][a-z])", "", t)         # drop short caps prefix like MM
    t = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", t)              # camelCase -> words
    t = re.sub(r"(?<=[A-Za-z])(?=[0-9])", " ", t)           # Image1 -> Image 1
    t = t.replace("_", " ").strip()
    return t or raw


def build_spec(graph, lists):
    fields = []
    for nid, node in _sorted_nodes(graph):
        title = _title(node)
        if not title.startswith("@"):
            continue
        ct, ins = node.get("class_type", ""), node.get("inputs", {})
        choices = None
        m = TITLE_OPTIONS.match(title[1:])
        if m:  # "@Label [Shown=value|...]" -> dropdown for the node's one setting
            title = "@" + m.group(1)
            choices = []
            for part in m.group(2).split("|"):
                shown, _, value = part.partition("=")
                choices.append({"id": (value or shown).strip(), "label": shown.strip()})
        label = pretty_label(title[1:]) or ct
        low = label.lower()
        scalar_keys = [k for k, v in ins.items() if not isinstance(v, (list, dict))]
        if choices and len(scalar_keys) == 1:
            key = scalar_keys[0]
            current = str(ins[key])
            if current not in {c["id"] for c in choices}:
                current = choices[0]["id"]
            fields.append({"node": nid, "input": key, "label": label, "type": "choice",
                           "value": current, "options": choices})
            continue
        if ct.startswith("Power Lora Loader"):
            rows = [{"key": k, "on": bool(v.get("on")), "lora": v.get("lora", ""),
                     "strength": v.get("strength", 1)}
                    for k, v in ins.items() if k.startswith("lora_") and isinstance(v, dict)]
            fields.append({"node": nid, "type": "loras", "label": label, "rows": rows})
        elif ct in LORA_LOADERS:
            fields.append({"node": nid, "type": "lora", "label": label, "lora": ins.get("lora_name", ""),
                           "strength": ins.get("strength_model", 1), "on": True})
        elif ct in INPUT_LOADERS:
            kind, key = INPUT_LOADERS[ct]
            fields.append({"node": nid, "type": kind, "input": key, "label": label,
                           "current": ins.get(key, "")})
        elif "seed" in low or ct.startswith("Seed") or any(isinstance(ins.get(k), int) for k in SEED_KEYS) \
                and len([v for v in ins.values() if not isinstance(v, (list, dict))]) == 1:
            key = next((k for k in SEED_KEYS if k in ins), None) or \
                next((k for k, v in ins.items() if isinstance(v, int)), None)
            if key:
                fields.append({"node": nid, "type": "seed", "label": label, "input": key,
                               "value": ins[key] if isinstance(ins[key], int) and ins[key] >= 0 else 0})
        else:
            name_keys = [k for k in ins if k in NAME_INPUT_FOLDERS and isinstance(ins[k], str)]
            scalars = [k for k, v in ins.items() if not isinstance(v, (list, dict))]
            for key, v in ins.items():
                if isinstance(v, list) or isinstance(v, dict):
                    continue
                if name_keys and key not in name_keys:
                    continue  # model loaders: show only the file choice
                words = key.replace(".", " ").replace("_", " ")
                if (name_keys and len(name_keys) == 1) or len(scalars) == 1 or words.lower() in low:
                    flabel = label
                else:
                    flabel = f"{label}: {words}"
                f = {"node": nid, "input": key, "label": flabel}
                if isinstance(v, bool):
                    f.update(type="switch", value=v)
                elif isinstance(v, (int, float)):
                    f.update(type="number", value=v, integer=isinstance(v, int))
                    if ct.startswith(SIZE_STEP_PREFIXES) and key in ("width", "height"):
                        f["step"] = 32  # 16x VAE + 2x2 patches: other sizes crash the sampler
                elif key in NAME_INPUT_FOLDERS:
                    opts = list(lists.get(NAME_INPUT_FOLDERS[key], []))
                    if v and v not in opts:
                        opts.insert(0, v)
                    f.update(type="choice", value=v, options=opts)
                else:
                    long = "multiline" in ct.lower() or key in ("text", "prompt", "positive", "negative") \
                        or "prompt" in low or "negative" in low
                    f.update(type="textarea" if long else "text", value=v)
                fields.append(f)
    def natural(f):
        m = re.search(r"(\d+)$", f["label"])
        return ({"video": 0, "image": 1}.get(f["type"], 2), int(m.group(1)) if m else 0, f["label"])
    refs = sorted([f for f in fields if f["type"] in REF_TYPES], key=natural)
    others = [f for f in fields if f["type"] not in REF_TYPES]
    heavy = any(n.get("class_type", "").startswith(HEAVY_PREFIXES) for n in graph.values())
    fp4 = any(isinstance(v, str) and "fp4" in v.lower()
              for n in graph.values() for v in n.get("inputs", {}).values())
    return {"fields": others + refs, "sizes": latent_presets(graph),
            "loras": lists.get("loras", []), "min_vram": 48 if heavy else 0,
            "blackwell": fp4, "segmented": find_titled(graph, "$Segment") is not None,
            "chained": find_titled(graph, "$Chunk") is not None}


def find_titled(graph, title: str):
    """Id of the first node whose title is exactly `title`, or None."""
    return next((nid for nid, n in _sorted_nodes(graph) if _title(n) == title), None)


def apply_values(graph, spec, values, size, job_id, rng):
    """Return a new graph with the app's values filled in."""
    g = json.loads(json.dumps(graph))
    tagged_seed_nodes = set()
    remove_nodes: set = set()
    uploads: list = []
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
        elif t in REF_TYPES:
            mode = (val or {}).get("mode", "keep") if isinstance(val, dict) else "keep"
            if mode == "off" or (mode == "keep" and not f.get("current")):
                remove_nodes.add(f["node"])  # off, or nothing saved to keep
            elif mode == "upload" and SAFE_INPUT.match(str(val.get("id", ""))):
                uploads.append({"node": f["node"], "input": f["input"], "id": val["id"], "kind": t})
        elif val is not None and "input" in f:
            old = ins.get(f["input"])
            try:
                if isinstance(old, bool):
                    ins[f["input"]] = bool(val)
                elif isinstance(old, int):
                    n = int(float(val))
                    if f.get("step"):
                        n = max(f["step"], round(n / f["step"]) * f["step"])
                    ins[f["input"]] = n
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
    # switched-off reference inputs: drop the loader and its links
    for nid in remove_nodes:
        g.pop(nid, None)
        for node in g.values():
            for k in [k for k, v in node.get("inputs", {}).items()
                      if isinstance(v, list) and len(v) == 2 and str(v[0]) == nid]:
                del node["inputs"][k]
    return g, uploads



def friendly_stage(class_type: str, title: str) -> str:
    ct = class_type.lower()
    if "sampler" in ct or "ksampler" in ct:
        return "Sampling"
    if "vaedecode" in ct.replace(" ", "") or "decode" in ct:
        return "Decoding"
    if "textencode" in ct or ct.startswith("cliptext"):
        return "Reading the prompt"
    if "upscale" in ct:
        return "Upscaling"
    if "save" in ct or "videocombine" in ct or "createvideo" in ct:
        return "Saving"
    if "load" in ct:
        return "Loading models"
    if title.startswith("@"):
        return pretty_label(title[1:])
    if title.startswith("$"):
        return "Preparing frames"  # internal marker nodes ($Segment, $Trim)
    return title or class_type


def nodes_to_run(graph) -> set:
    """Nodes that feed an output node (anything with filename_prefix)."""
    outputs = [nid for nid, n in graph.items() if "filename_prefix" in n.get("inputs", {})]
    seen, stack = set(), list(outputs)
    while stack:
        nid = stack.pop()
        if nid in seen or nid not in graph:
            continue
        seen.add(nid)
        for v in graph[nid].get("inputs", {}).values():
            if isinstance(v, list) and len(v) == 2 and isinstance(v[0], str):
                stack.append(v[0])
    return seen


def _ffmpeg(args: list, timeout: int = 1800) -> str:
    """Run ffmpeg/ffprobe; return stdout, raise RuntimeError with the tail of stderr."""
    import subprocess
    r = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
    if r.returncode != 0:
        raise RuntimeError((r.stderr or r.stdout or "ffmpeg failed").strip()[-400:])
    return r.stdout


def probe_video(path: str) -> dict:
    """Width, height, frame rate (as text), duration and audio presence of a video file."""
    out = json.loads(_ffmpeg(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path]))
    streams = out.get("streams") or []
    v = next((s for s in streams if s.get("codec_type") == "video"), None)
    if not v:
        raise RuntimeError("The file has no video stream.")
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    rot = 0
    for sd in v.get("side_data_list") or []:
        if "rotation" in sd:
            rot = abs(int(sd["rotation"]))
    if rot in (90, 270):
        w, h = h, w
    rate = v.get("avg_frame_rate") or v.get("r_frame_rate") or "30/1"
    try:
        num, _, den = rate.partition("/")
        fps = float(num) / float(den or 1)
    except (ValueError, ZeroDivisionError):
        fps = 0.0
    if not 1 <= fps <= 120:
        rate, fps = "30/1", 30.0
    dur = float((out.get("format") or {}).get("duration") or v.get("duration") or 0)
    return {"w": w, "h": h, "rate": rate, "fps": fps, "duration": dur,
            "audio": any(s.get("codec_type") == "audio" for s in streams)}


def count_frames(path: str) -> int:
    out = json.loads(_ffmpeg(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
                              "-show_entries", "stream=nb_read_frames", "-of", "json", path]))
    return int(((out.get("streams") or [{}])[0]).get("nb_read_frames") or 0)


def plan_segments(frames: int, out_pixels: float) -> list:
    """Split `frames` into parts; each part is (load_start, load_len, keep_offset, keep_len)."""
    size = int(SEGMENT_PIXEL_FRAMES / max(out_pixels, 1))
    size = max(17, min(1001, size))
    parts = []
    for a in range(0, frames, size):
        b = min(frames, a + size)
        lo, hi = max(0, a - SEGMENT_CONTEXT), min(frames, b + SEGMENT_CONTEXT)
        parts.append((lo, hi - lo, a - lo, b - a))
    if len(parts) > 1 and parts[-1][3] < 9:  # fold a tiny tail into the previous part
        lo, _, off, keep = parts[-2]
        parts[-2] = (lo, frames - lo, off, frames - lo - off)
        parts.pop()
    return parts


def output_height(w: int, h: int, shorter: int) -> int:
    """Output height that makes the shorter side `shorter` ($Height nodes), nudged so the
    height and the width derived from it (round(w * height / h)) are both even for h264."""
    height = round(shorter * h / max(1, min(w, h)))
    height += height % 2
    for _ in range(8):
        if round(w * height / h) % 2 == 0:
            break
        height += 2
    return height


def plan_chunks(frames: int) -> list:
    """Split `frames` into chunks for a chained job: a list of (frame_offset, length).

    Lengths are 4n+1 (the video VAE packs 4 frames per latent). Every chunk after the first
    starts with CHAIN_OVERLAP frames repeated from the one before, which are cut off again
    when the chunks are joined. Up to 3 frames at the very end may be dropped.
    """
    def fit(n):
        return (min(n, CHAIN_FRAMES) - 1) // 4 * 4 + 1
    if frames < 5:
        raise ValueError("The video is too short. It needs at least 5 frames.")
    chunks = [(0, fit(frames))]
    done = chunks[0][1]
    while frames - done >= 4:
        start = done - CHAIN_OVERLAP
        length = fit(frames - start)
        chunks.append((done, length))  # the node itself steps back by the overlap
        done = start + length
    if len(chunks) > CHAIN_MAX_CHUNKS:
        limit = CHAIN_FRAMES + (CHAIN_MAX_CHUNKS - 1) * (CHAIN_FRAMES - CHAIN_OVERLAP)
        raise ValueError(f"The video has {frames} frames. The limit is {limit}; trim it first.")
    return chunks


def chain_size(w: int, h: int, shorter: int) -> tuple:
    """Output width and height: the shorter side close to `shorter`, both multiples of 32."""
    scale = shorter / max(1, min(w, h))
    return tuple(max(64, round(n * scale / 32) * 32) for n in (w, h))


def expand_chain(graph: dict, frames: int, w: int, h: int, shorter: int) -> tuple:
    """Fill in a chained workflow for one video: frame size, chunk lengths and, for every
    chunk after the first, copies of the $Chunk / $Sample / $Decode nodes that continue
    from the chunk before. Returns (graph, number of chunks)."""
    ids = {t: find_titled(graph, "$" + t) for t in ("Chunk", "Sample", "Decode", "Join")}
    missing = [t for t, nid in ids.items() if nid is None]
    if missing:
        raise ValueError("The workflow has no $" + ", $".join(missing) + " node.")
    g = json.loads(json.dumps(graph))
    chunks = plan_chunks(frames)
    width, height = chain_size(w, h, shorter)
    size = find_titled(g, "$Size")
    if size:
        g[size]["inputs"].update(width=width, height=height)
    first = g[ids["Chunk"]]["inputs"]
    first.update(width=width, height=height, length=chunks[0][1], video_frame_offset=0)
    first.pop("previous_frames", None)
    total = len(chunks)
    for t in ("Chunk", "Sample", "Decode"):
        g[ids[t]]["_meta"]["title"] = f"$Part 1 of {total}"
    out = [ids["Decode"], 0]      # frames made so far by the newest chunk
    joined = out                  # all frames so far
    for k, (offset, length) in enumerate(chunks[1:], start=2):
        def copy(t, **changes):
            node = json.loads(json.dumps(graph[ids[t]]))
            node["_meta"] = {"title": f"$Part {k} of {total}"}
            node["inputs"].update(changes)
            g[f"{ids[t]}_{k}"] = node
            return f"{ids[t]}_{k}"
        chunk = copy("Chunk", width=width, height=height, length=length, video_frame_offset=offset,
                     previous_frames=out)
        sample = copy("Sample", positive=[chunk, 0], negative=[chunk, 1], latent_image=[chunk, 2])
        decode = copy("Decode", samples=[sample, graph[ids["Decode"]]["inputs"]["samples"][1]])

        def add(name, class_type, **inputs):
            g[f"{name}_{k}"] = {"class_type": class_type, "_meta": {"title": f"$Part {k} of {total}"},
                                "inputs": inputs}
            return [f"{name}_{k}", 0]
        # drop the repeated frames, then match colours to the last frame before them
        fresh = add("fresh", "ImageFromBatch", image=[decode, 0], batch_index=CHAIN_OVERLAP, length=4096)
        last = add("last", "ImageFromBatch", image=out, batch_index=-1, length=1)
        out = add("colour", "ColorTransfer", image_target=fresh, image_ref=last, method="reinhard_lab",
                  source_stats="per_frame", strength=1.0)
        joined = add("join", "ImageBatch", image1=joined, image2=out)
    g[ids["Join"]]["inputs"]["images"] = joined
    return g, total


# ---------------------------------------------------------------------------
# Venice: hosted models over their API. No GPU and no ComfyUI are involved; the
# model list and each model's limits are read live from Venice's public /models.
# ---------------------------------------------------------------------------
VENICE_URL = "https://api.venice.ai/api/v1"
VENICE_PREFIX = "venice:"
VENICE_KINDS = {  # entry in the Workflow list -> Venice model type (and video sub-type)
    "image": {"label": "Venice Image", "type": "image"},
    "edit": {"label": "Venice Image Edit", "type": "inpaint"},
    "video": {"label": "Venice Video", "type": "video", "model_type": "text-to-video"},
    "i2v": {"label": "Venice Image to Video", "type": "video", "model_type": "image-to-video"},
    "v2v": {"label": "Venice Video Edit and Extend", "type": "video", "model_type": "video"},
}
VENICE_IMAGE_MB = 25
VENICE_VIDEO_MB = 100
VENICE_VIDEO_MIME = {"mp4": "video/mp4", "m4v": "video/mp4", "mov": "video/quicktime", "webm": "video/webm"}
# Topaz settings Venice lists per model under constraints.topaz: param -> (label, unit, blank choice)
VENICE_SELECTS = {"target_fps": ("Frame rate", " fps", "Same as source"),
                  "slowdown_factor": ("Slow motion", "x", "Off"),
                  "output_format": ("Output file", "", "Default")}
VENICE_SLIDERS = {"softness": "Softness", "creativity": "Creativity", "realism": "Realism",
                  "sharp": "Sharpness", "compression": "Compression cleanup", "noise": "Noise reduction",
                  "halo": "Halo reduction", "grain": "Film grain", "recover_detail": "Recover detail"}
VENICE_SECRET = modal.Secret.from_name("venice-secret")
VENICE_KEY_HELP = ('Put a key named VENICE_API_KEY in the Modal secret "venice-secret", '
                   "then deploy the panel again.")
VENICE_HINTS = {
    401: "Venice did not accept the API key, or this model needs a Pro account.",
    402: "Your Venice API balance is too low for this.",
    413: "The file is too large for Venice.",
    422: "Venice turned this request down.",
    429: "Venice is rate limiting, or the model is overloaded. Try again shortly.",
    503: "This model is offline or at capacity. Try again, or pick another model.",
}


def venice_kind(name: str):
    kind = name[len(VENICE_PREFIX):] if name.startswith(VENICE_PREFIX) else ""
    return kind if kind in VENICE_KINDS else None


def _usd(v) -> str:
    s = f"{float(v):.3f}".rstrip("0")
    return "$" + (s + "00" if s.endswith(".") else s + "0" if len(s.split(".")[1]) == 1 else s)


def venice_v2v(model: dict) -> dict:
    """How a model that takes a video as input wants its request built."""
    c = (model.get("model_spec") or {}).get("constraints") or {}
    mid = str(model.get("id", ""))
    topaz = c.get("topaz") if isinstance(c.get("topaz"), dict) else {}
    enhance = bool(topaz) or mid.startswith("topaz-")  # upscale, denoise, interpolate...: no prompt
    motion = "motion-control" in mid                    # moves a character picture like the video
    refs = "reference_image_min_short_side_pixels" in c and not enhance
    return {"topaz": topaz, "enhance": enhance, "motion": motion,
            "factors": [str(r) for r in c.get("resolutions") or [] if re.fullmatch(r"\d+x", str(r))],
            "prompt": ("optional" if topaz.get("prompt") else "") if enhance
                      else ("optional" if motion else "required"),
            "pictures": "required" if motion else ("optional" if refs else "")}


def venice_data_url(path: str) -> str:
    ext = path.rsplit(".", 1)[-1].lower()
    mime = VENICE_VIDEO_MIME.get(ext) or \
        {"jpg": "image/jpeg", "jpeg": "image/jpeg", "webp": "image/webp"}.get(ext, "image/png")
    with open(path, "rb") as fh:
        return f"data:{mime};base64," + base64.b64encode(fh.read()).decode()


def venice_usable(kind: str, models: list) -> list:
    want = VENICE_KINDS[kind].get("model_type")
    out = []
    for m in models:
        ms = m.get("model_spec") or {}
        if not m.get("id") or ms.get("offline"):
            continue
        if want and (ms.get("constraints") or {}).get("model_type") != want:
            continue
        out.append(m)
    return sorted(out, key=lambda m: (str((m.get("model_spec") or {}).get("name") or m["id"]).lower(), m["id"]))


def venice_price(kind: str, ms: dict, resolution: str = "", quality: str = ""):
    """USD for one result, or None when Venice lists no price (video is quoted per request)."""
    p = ms.get("pricing") or {}
    try:
        if quality and resolution and quality in ((p.get("quality") or {}).get(resolution) or {}):
            return float(p["quality"][resolution][quality]["usd"])
        if resolution and resolution in (p.get("resolutions") or {}):
            return float(p["resolutions"][resolution]["usd"])
        flat = p.get("inpaint" if kind == "edit" else "generation")
        if flat:
            return float(flat["usd"])
        tiers = [float(v["usd"]) for v in (p.get("resolutions") or {}).values()]
        return min(tiers) if tiers else None
    except (KeyError, TypeError, ValueError):
        return None


def venice_spec(kind: str, models: list, model_id: str = "") -> dict:
    """Form for one Venice model, in the same shape build_spec() gives for a workflow."""
    usable = venice_usable(kind, models)
    if not usable:
        raise ValueError("Venice lists no models for this right now.")
    by_id = {m["id"]: m for m in usable}
    cur = by_id.get(model_id) or next(
        (m for m in usable if "default" in (m["model_spec"].get("traits") or [])), None) or next(
        (m for m in usable if kind == "v2v" and "extend" in m["id"]), usable[0])
    ms = cur["model_spec"]
    c = ms.get("constraints") or {}
    seen: dict = {}
    for m in usable:
        n = m["model_spec"].get("name") or m["id"]
        seen[n] = seen.get(n, 0) + 1

    def model_label(m):
        s = m["model_spec"]
        n = s.get("name") or m["id"]
        label = f"{n} ({m['id']})" if seen[n] > 1 else n
        price = venice_price(kind, s)
        if price is not None:
            tiered = len((s.get("pricing") or {}).get("resolutions") or {}) > 1
            label += f" \u00b7 {'from ' if tiered else ''}{_usd(price)}"
        return label

    def field(key, label, **kw):
        return dict({"node": "v", "input": key, "label": label}, **kw)

    def choice(key, label, values, default, labels=None):
        values = [str(v) for v in values]
        opts = [{"id": v, "label": (labels or {}).get(v, v)} for v in values]
        return field(key, label, type="choice", options=opts,
                     value=default if default in values else values[0])

    fields = [field("model", "Model", type="choice", value=cur["id"], reload=True, top=True,
                    options=[{"id": m["id"], "label": model_label(m)} for m in usable])]
    v2v = venice_v2v(cur) if kind == "v2v" else {}
    if kind != "v2v" or v2v["prompt"]:
        fields.append(field("prompt", "Prompt", type="textarea", value=""))
    steps = c.get("steps") or {}
    if kind == "image" and (steps.get("max") or 0) > 0:
        fields.append(field("negative_prompt", "Negative", type="textarea", value=""))

    if kind in ("image", "edit"):
        if c.get("aspectRatios"):
            fields.append(choice("aspect_ratio", "Aspect ratio", c["aspectRatios"],
                                 str(c.get("defaultAspectRatio") or ("auto" if kind == "edit" else "1:1"))))
        elif kind == "image":
            step = int(c.get("widthHeightDivisor") or 8)
            for key in ("width", "height"):
                fields.append(field(key, key.capitalize(), type="number", value=1024, integer=True,
                                    step=step, max=1280))
        if c.get("resolutions"):
            tiers = (ms.get("pricing") or {}).get("resolutions") or {}
            labels = {r: f"{r} \u00b7 {_usd(t['usd'])}" for r, t in tiers.items()
                      if isinstance(t, dict) and "usd" in t}
            fields.append(choice("resolution", "Resolution", c["resolutions"],
                                 str(c.get("defaultResolution") or ""), labels))
    if kind == "image":
        if c.get("qualities"):
            fields.append(choice("quality", "Quality", c["qualities"], str(c.get("defaultQuality") or "")))
        if (steps.get("max") or 0) > 0:
            fields.append(field("steps", "Steps", type="number", integer=True, max=int(steps["max"]),
                                value=int(steps.get("default") or steps["max"])))
        fields.append(field("seed", "Seed", type="seed", value=0))
        fields.append(choice("format", "Format", ["png", "jpeg", "webp"], "png",
                             {"png": "PNG", "jpeg": "JPEG", "webp": "WebP"}))
    if kind in ("video", "i2v", "v2v"):
        durations = [str(d) for d in c.get("durations") or []]
        if kind == "v2v":  # "Auto" means the result follows the source video: nothing to choose
            durations = [d for d in durations if d.lower() != "auto"]
        if durations or kind != "v2v":
            fields.append(choice("duration", "Length to add" if "extend" in cur["id"] else "Length",
                                 durations or ["5s"], "5s"))
        if v2v.get("factors"):
            fields.append(choice("upscale_factor", "Size", v2v["factors"], "2x",
                                 {"1x": "Same size", "2x": "2x larger", "4x": "4x larger"}))
        elif c.get("resolutions"):
            fields.append(choice("resolution", "Resolution", c["resolutions"], "720p"))
        if c.get("aspect_ratios"):
            ratios = [str(a) for a in c["aspect_ratios"]]
            fields.append(choice("aspect_ratio", "Aspect ratio", ratios, next(
                (a for a in ("auto", "adaptive") if kind == "v2v" and a in ratios), "16:9")))
        if c.get("audio_configurable"):
            fields.append(field("audio", "Sound", type="switch", value=True))
        topaz = v2v.get("topaz") or {}
        methods = [m for m in topaz.get("models") or [] if isinstance(m, dict) and m.get("value")]
        if methods:
            fields.append(choice("enhancement_model", "Method", [m["value"] for m in methods], "",
                                 {str(m["value"]): str(m.get("display") or m["value"]) for m in methods}))
        for sel in topaz.get("selects") or []:
            opts = [str(o) for o in sel.get("options") or []]
            if sel.get("param") in VENICE_SELECTS and opts:
                label, unit, blank = VENICE_SELECTS[sel["param"]]
                fields.append(choice(sel["param"], label, opts, str(sel.get("default") or ""),
                                     {o: (o + unit if o else blank) for o in opts}))
        for sl in topaz.get("sliders") or []:
            if sl.get("param") in VENICE_SLIDERS:
                fields.append(field(sl["param"], VENICE_SLIDERS[sl["param"]], type="number", integer=False,
                                    value=sl.get("default", 0), min=sl.get("min", 0), max=sl.get("max", 1)))
    else:
        fields.append(field("safe_mode", "Blur adult content", type="switch", value=False))
    if kind == "v2v":
        fields.append(field("video", "Video", type="video", current=""))
        if v2v["pictures"]:
            fields.append(field("image", "Picture" if v2v["pictures"] == "required" else "Reference picture",
                                type="image", current=""))
    elif kind in ("edit", "i2v"):
        fields.append(field("image", "Picture", type="image", current=""))

    bits = [str(ms.get("description") or "").strip()]
    if ms.get("uncensored"):
        bits.append("Uncensored.")
    if ms.get("privacy"):
        bits.append("Venice privacy: " + str(ms["privacy"]) + ".")
    if kind in ("video", "i2v", "v2v"):
        bits.append("You are shown the price before a video starts.")
    return {"fields": fields, "sizes": None, "loras": [], "min_vram": 0, "blackwell": False,
            "segmented": False, "venice": kind, "quote": kind in ("video", "i2v", "v2v"),
            "note": " ".join(b for b in bits if b)}


def venice_body(kind: str, model: dict, values: dict, rng):
    """Check the form values against the model's limits.

    Returns (request body, files). Each file is {"id", "field", "form"}: an uploaded input and
    how run_venice() puts it into the body ("base64", "url" or "urls" for a one-item list).
    """
    c = (model.get("model_spec") or {}).get("constraints") or {}
    v2v = venice_v2v(model) if kind == "v2v" else {}

    def val(key, default=None):
        return values.get(f"v.{key}", default)

    def pick(key, allowed, default=None):
        allowed = [str(a) for a in allowed or []]
        v = str(val(key) if val(key) is not None else "")
        return v if v in allowed else (default if default in allowed else (allowed[0] if allowed else None))

    def number(key, default, low, high, step=1):
        try:
            n = int(float(val(key, default)))
        except (TypeError, ValueError):
            n = default
        return max(low, min(high, round(n / step) * step))

    def upload(key, filetype, needed, what):
        ref = val(key)
        if not isinstance(ref, dict) or ref.get("mode") != "upload" or not SAFE_INPUT.match(str(ref.get("id", ""))):
            if needed:
                raise ValueError(f"Choose a {what} first.")
            return ""
        if not ref["id"].lower().endswith(INPUT_EXTS[filetype]):
            raise ValueError(f"That file is not a {what}.")
        return ref["id"]

    video = kind in ("video", "i2v", "v2v")
    wants = v2v["prompt"] if kind == "v2v" else "required"
    prompt = str(val("prompt") or "").strip() if wants else ""
    if wants == "required" and not prompt:
        raise ValueError("Write a prompt first.")
    limit = int(c.get("promptCharacterLimit") or c.get("prompt_character_limit") or (2500 if video else 7500))
    if len(prompt) > limit:
        raise ValueError(f"This model takes prompts of up to {limit} characters. Yours has {len(prompt)}.")
    body = {"model": model["id"]}
    if prompt:
        body["prompt"] = prompt
    files = []
    if kind == "edit":
        files.append({"id": upload("image", "image", True, "picture"), "field": "image", "form": "base64"})
    elif kind == "i2v":
        files.append({"id": upload("image", "image", True, "picture"), "field": "image_url", "form": "url"})
    elif kind == "v2v":
        clip = upload("video", "video", True, "video")
        if clip.rsplit(".", 1)[-1].lower() not in VENICE_VIDEO_MIME:
            raise ValueError("Venice takes MP4, MOV or WebM videos.")
        direct = c.get("video_input", True)  # Seedance edit takes its source as a reference clip
        files.append({"id": clip, "field": "video_url" if direct else "reference_video_urls",
                      "form": "url" if direct else "urls"})
        if v2v["pictures"]:
            pic = upload("image", "image", v2v["pictures"] == "required", "picture")
            if pic:
                files.append({"id": pic, "field": "image_url" if v2v["motion"] else "reference_image_urls",
                              "form": "url" if v2v["motion"] else "urls"})

    if kind in ("image", "edit"):
        if c.get("aspectRatios"):
            body["aspect_ratio"] = pick("aspect_ratio", c["aspectRatios"], str(c.get("defaultAspectRatio") or ""))
        elif kind == "image":
            step = int(c.get("widthHeightDivisor") or 8)
            body["width"] = number("width", 1024, 256, 1280, step)
            body["height"] = number("height", 1024, 256, 1280, step)
        if c.get("resolutions"):
            body["resolution"] = pick("resolution", c["resolutions"], str(c.get("defaultResolution") or ""))
        body["safe_mode"] = bool(val("safe_mode", False))
    if kind == "image":
        steps = c.get("steps") or {}
        if c.get("qualities"):
            body["quality"] = pick("quality", c["qualities"], str(c.get("defaultQuality") or ""))
        if (steps.get("max") or 0) > 0:
            body["steps"] = number("steps", int(steps.get("default") or steps["max"]), 1, int(steps["max"]))
            negative = str(val("negative_prompt") or "").strip()
            if negative:
                body["negative_prompt"] = negative[:limit]
        seed = val("seed")
        if isinstance(seed, dict) and not seed.get("random", True):
            try:
                body["seed"] = max(-999_999_999, min(999_999_999, int(seed.get("value") or 0)))
            except (TypeError, ValueError):
                body["seed"] = 0
        else:
            body["seed"] = rng.randint(1, 999_999_999)
        body["format"] = pick("format", ["png", "jpeg", "webp"], "png")
        body["hide_watermark"] = True
        body["return_binary"] = False
    if video:
        durations = [str(d) for d in c.get("durations") or []]
        fixed = [d for d in durations if d.lower() != "auto"]
        if kind != "v2v" or fixed:
            body["duration"] = pick("duration", fixed if kind == "v2v" else durations, "5s")
            if not body["duration"]:
                raise ValueError("Venice lists no lengths for this model.")
        elif not v2v["enhance"]:
            body["duration"] = durations[0] if durations else "Auto"  # follows the source video
        if v2v.get("factors"):
            body["upscale_factor"] = int(pick("upscale_factor", v2v["factors"], "2x")[:-1])
        elif c.get("resolutions"):
            body["resolution"] = pick("resolution", c["resolutions"], "720p")
        if c.get("aspect_ratios"):
            ratios = [str(a) for a in c["aspect_ratios"]]
            body["aspect_ratio"] = pick("aspect_ratio", ratios, next(
                (a for a in ("auto", "adaptive") if kind == "v2v" and a in ratios), "16:9"))
        if c.get("audio_configurable"):
            body["audio"] = bool(val("audio", True))
        topaz = v2v.get("topaz") or {}
        methods = [m["value"] for m in topaz.get("models") or [] if isinstance(m, dict) and m.get("value")]
        if methods:
            body["enhancement_model"] = pick("enhancement_model", methods)
        for sel in topaz.get("selects") or []:
            param, opts = sel.get("param"), [str(o) for o in sel.get("options") or []]
            if param in VENICE_SELECTS and opts:
                chosen = pick(param, opts, str(sel.get("default") or ""))
                if chosen:
                    body[param] = chosen if param == "output_format" else int(chosen)
        for sl in topaz.get("sliders") or []:
            param, only = sl.get("param"), sl.get("only_for_models")
            if param not in VENICE_SLIDERS or (only and body.get("enhancement_model") not in only):
                continue
            base = float(sl.get("default", 0))
            try:
                x = float(val(param, base))
            except (TypeError, ValueError):
                x = base
            x = max(float(sl.get("min", 0)), min(float(sl.get("max", 1)), x))
            if abs(x - base) > 1e-9:
                body[param] = x  # Venice's own default is used when left alone
        if topaz.get("h264_output"):
            body["h264_output"] = True  # the default H.265 does not play in most browsers
    return body, files


def browser_playable(video: bytes, job_id: str) -> bytes:
    """Some Venice models return H.265, which most browsers cannot play: re-encode those to
    H.264 at near-lossless quality. HDR and anything that fails to convert is returned as it is."""
    import shutil
    work = f"/tmp/venice-{job_id}"
    try:
        os.makedirs(work, exist_ok=True)
        with open(f"{work}/in.mp4", "wb") as fh:
            fh.write(video)
        info = json.loads(_ffmpeg(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                                   "stream=codec_name,color_transfer", "-of", "json", f"{work}/in.mp4"]))
        stream = (info.get("streams") or [{}])[0]
        if stream.get("codec_name") != "hevc" or stream.get("color_transfer") in ("smpte2084", "arib-std-b67"):
            return video
        _ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", f"{work}/in.mp4", "-c:v", "libx264", "-crf", "15",
                 "-preset", "medium", "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart",
                 f"{work}/out.mp4"], timeout=3000)
        with open(f"{work}/out.mp4", "rb") as fh:
            return fh.read()
    except Exception:
        return video
    finally:
        shutil.rmtree(work, ignore_errors=True)


def venice_error(status: int, text: str) -> str:
    """Plain words for a failed Venice call."""
    msg = (text or "").strip()[:300]
    try:
        j = json.loads(text)
        err = j.get("error", j) if isinstance(j, dict) else j
        if isinstance(err, dict):
            err = err.get("message") or err.get("type") or err.get("code") or json.dumps(err)
        msg = str(err)[:300]
        details = j.get("details") if isinstance(j, dict) else None
        if isinstance(details, dict):
            bad = [k for k in details if k != "_errors"]
            if bad:
                msg += " (check: " + ", ".join(bad[:6]) + ")"
    except (ValueError, AttributeError):
        pass
    hint = VENICE_HINTS.get(status)
    return f"{hint} Venice said: {msg}" if hint else f"Venice error {status}: {msg}"


@app.function(image=image, secrets=[VENICE_SECRET], volumes={"/outputs": outputs_vol}, timeout=3900)
def run_venice(job_id: str, kind: str, body: dict, meta: dict, files: list | None = None):
    import httpx

    def update(**kw):
        d = jobs.get(job_id) or {}
        if d.get("status") == "cancelled":
            raise SystemExit(0)  # job was ended from the app
        d.update(kw)
        d["updated"] = time.time()
        jobs[job_id] = d

    start = time.time()
    key = os.environ.get("VENICE_API_KEY", "").strip()
    if not key:
        update(status="failed", text="No Venice API key. " + VENICE_KEY_HELP)
        return
    c = httpx.Client(base_url=VENICE_URL, headers={"Authorization": f"Bearer {key}"},
                     timeout=httpx.Timeout(600, connect=30), follow_redirects=True)

    def post(path: str, payload: dict):
        """POST, retrying only when Venice refused before doing any work."""
        for attempt in range(3):
            r = c.post(path, json=payload)
            if r.status_code in (429, 503) and attempt < 2:
                time.sleep(8 * (attempt + 1))
                continue
            return r

    update(status="queued", text="Sending to Venice")
    if files:
        try:
            outputs_vol.reload()
        except Exception:
            pass
    for f in files or []:
        try:
            url = venice_data_url(f"/outputs/_inputs/{f['id']}")
        except OSError:
            update(status="failed", text="An input file is missing. Choose it again.")
            return
        body[f["field"]] = url.split(",", 1)[1] if f["form"] == "base64" else [url] if f["form"] == "urls" else url

    results: list = []  # (file name, bytes)
    try:
        if kind == "image":
            update(status="running", text="Generating on Venice", stage="Generating on Venice")
            r = post("/image/generate", body)
            if r.status_code != 200:
                update(status="failed", text=venice_error(r.status_code, r.text))
                return
            ext = {"jpeg": "jpg"}.get(body.get("format", "png"), body.get("format", "png"))
            for i, b64 in enumerate(r.json().get("images") or [], start=1):
                results.append((f"venice_{i}.{ext}", base64.b64decode(b64)))
            if not results:
                update(status="failed", text="Venice returned no image. It may have been held back "
                                             "under its content rules.")
                return
        elif kind == "edit":
            update(status="running", text="Editing on Venice", stage="Editing on Venice")
            r = post("/image/edit", body)
            ctype = r.headers.get("content-type", "")
            if r.status_code != 200 or not ctype.startswith("image/"):
                update(status="failed", text=venice_error(r.status_code, r.text))
                return
            ext = {"image/jpeg": "jpg", "image/webp": "webp"}.get(ctype.split(";")[0].strip(), "png")
            results.append((f"venice_edit.{ext}", r.content))
        else:
            r = post("/video/queue", body)
            if r.status_code != 200:
                update(status="failed", text=venice_error(r.status_code, r.text))
                return
            queued = r.json()
            queue_id, link = queued.get("queue_id"), queued.get("download_url")
            if not queue_id:
                update(status="failed", text="Venice did not return a job id for the video.")
                return
            ticket = {"model": body["model"], "queue_id": queue_id}
            update(status="running", text="Rendering on Venice", stage="Rendering on Venice",
                   venice_queue=queue_id)
            video, vtype, fails = None, "", 0
            while video is None:
                if time.time() - start > 3300:
                    update(status="failed", text="Stopped waiting for Venice after 55 minutes.")
                    return
                time.sleep(5)
                try:
                    r = c.post("/video/retrieve", json=ticket)
                except httpx.HTTPError:
                    fails += 1
                    if fails > 12:
                        raise
                    continue
                ctype = r.headers.get("content-type", "")
                if r.status_code == 200 and ctype.startswith("video/"):
                    video, vtype = r.content, ctype
                    break
                if r.status_code in (429, 500, 502, 503, 504) and fails < 12:
                    fails += 1
                    continue
                if r.status_code != 200:
                    update(status="failed", text=venice_error(r.status_code, r.text))
                    return
                fails = 0
                state = r.json()
                status = str(state.get("status", "")).upper()
                if status == "COMPLETED":
                    link = state.get("download_url") or link
                    if not link:
                        update(status="failed", text="Venice finished the video but gave no download link.")
                        return
                    update(status="saving", text="Downloading the video")
                    got = httpx.get(link, timeout=600, follow_redirects=True)
                    if got.status_code != 200:
                        update(status="failed", text=f"Could not download the video from Venice ({got.status_code}).")
                        return
                    video, vtype = got.content, got.headers.get("content-type", "")
                elif status in ("", "PROCESSING", "QUEUED", "PENDING", "IN_PROGRESS"):
                    left = (state.get("average_execution_time") or 0) - (state.get("execution_duration") or 0)
                    eta = f"About {int(left // 60000)}:{int(left // 1000 % 60):02d} left" if left > 0 else ""
                    update(status="running", text="Rendering on Venice", stage="Rendering on Venice", node=eta)
                else:
                    update(status="failed", text=f"Venice stopped the video ({status}). "
                                                 + str(state.get("error") or "")[:200])
                    return
            ext = {"video/quicktime": "mov", "video/webm": "webm"}.get(vtype.split(";")[0].strip(), "mp4")
            if ext == "mp4":
                update(status="saving", text="Saving results")
                video = browser_playable(video, job_id)
            results.append((f"venice_video.{ext}", video))
            try:  # tell Venice it can delete its copy
                c.post("/video/complete", json=ticket, timeout=30)
            except Exception:
                pass
    except httpx.HTTPError as exc:
        update(status="failed", text=f"Could not reach Venice ({exc.__class__.__name__}).")
        return

    update(status="saving", text="Saving results")
    folder = f"/outputs/{job_id}"
    os.makedirs(folder, exist_ok=True)
    files = []
    for name, data in results:
        with open(f"{folder}/{name}", "wb") as fh:
            fh.write(data)
        files.append(name)
    meta = dict(meta, files=files, seconds=round(time.time() - start))
    if "seed" in body:
        meta["seed"] = body["seed"]
    with open(f"{folder}/meta.json", "w") as fh:
        json.dump(meta, fh)
    outputs_vol.commit()
    update(status="done", text="Done", files=files, seconds=meta["seconds"])


@app.function(image=image, volumes={"/outputs": outputs_vol}, timeout=6 * 3600)
def run_job(job_id: str, graph: dict, meta: dict, uploads: list | None = None):
    import shutil
    import time
    import httpx

    def update(**kw):
        d = jobs.get(job_id) or {}
        if d.get("status") == "cancelled":
            raise SystemExit(0)  # job was ended from the app
        d.update(kw)
        d["updated"] = time.time()
        jobs[job_id] = d

    start = time.time()
    c = httpx.Client(base_url=GPU_URL, timeout=httpx.Timeout(60, connect=30), follow_redirects=True)

    def cancelled() -> bool:
        return bool((jobs.get(job_id) or {}).get("cancel"))

    update(status="waking", text="Starting GPU")
    while True:
        if cancelled():
            update(status="failed", text="Cancelled.")
            return
        try:
            if c.get("/api/system_stats", timeout=170).status_code == 200:
                break
        except httpx.HTTPError:
            pass
        if time.time() - start > 1200:
            update(status="failed", text="The GPU did not start within 20 minutes. Check that ComfyUI is deployed.")
            return
        time.sleep(5)

    # live progress over ComfyUI's websocket (falls back to polling if it fails)
    from websockets.sync.client import connect as ws_connect
    ws = None
    try:
        ws = ws_connect(GPU_URL.replace("https://", "wss://") + f"/ws?clientId={job_id}",
                        open_timeout=60, max_size=None)
    except Exception:
        ws = None

    def send_file(path: str, name: str) -> str:
        """Upload a file to ComfyUI's input folder; returns the name ComfyUI stored it under."""
        with open(path, "rb") as fh:
            data = fh.read()
        up = c.post("/api/upload/image", files={"image": (name, data)},
                    data={"overwrite": "true", "type": "input"}, timeout=600)
        up.raise_for_status()
        info = up.json()
        stored = info.get("name", name)
        return f"{info['subfolder']}/{stored}" if info.get("subfolder") else stored

    seg_node, trim_node = find_titled(graph, "$Segment"), find_titled(graph, "$Trim")
    segmented = seg_node is not None and trim_node is not None
    uploads = list(uploads or [])
    chained = not segmented and find_titled(graph, "$Chunk") is not None
    video_up = next((u for u in uploads if u.get("kind") == "video"), None) if segmented or chained else None
    if chained and not video_up:
        update(status="failed", text="Choose a video first.")
        return
    if segmented and not video_up:
        update(status="failed", text="Choose a video to upscale first.")
        return

    if uploads:
        update(status="queued", text="Uploading references")
        try:
            outputs_vol.reload()
        except Exception:
            pass
        for u in uploads:
            if u is video_up:
                continue  # sent after it is normalised below
            try:
                graph[u["node"]]["inputs"][u["input"]] = send_file(f"/outputs/_inputs/{u['id']}", u["id"])
            except Exception as exc:
                update(status="failed", text=f"Could not send a reference file to ComfyUI ({exc}).")
                return

    def execute(g: dict, part=None):
        """Queue one prompt and follow it. Returns its history entry, or None after reporting why."""
        nonlocal ws
        prefix = f"Part {part[0]} of {part[1]} \u00b7 " if part else ""
        update(status="queued", text=prefix + "Sending to ComfyUI")
        r = c.post("/api/prompt", json={"prompt": g, "client_id": job_id})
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
            return None
        prompt_id = r.json().get("prompt_id")
        update(status="running", text=prefix + "Waiting in queue", prompt_id=prompt_id,
               stage=prefix + "Waiting in queue")
        begun = time.time()

        to_run = nodes_to_run(g)
        total = len(to_run) or None
        done_nodes: set = set()
        prog = {"stage": "Waiting in queue", "node": "", "step": None, "steps": None}
        last_push, last_history = 0.0, time.time()
        state = {"fails": 0, "missing": 0}

        def push(force=False):
            nonlocal last_push
            if force or time.time() - last_push > 1.0:
                done, all_ = (len(done_nodes & to_run), total) if total else (None, None)
                if part and total:  # progress across all parts of a segmented job
                    done, all_ = (part[0] - 1) * total + done, part[1] * total
                update(status="running", text=prefix + prog["stage"], stage=prefix + prog["stage"],
                       node=prog["node"], step=prog["step"], steps=prog["steps"],
                       nodes_done=done, nodes_total=all_)
                last_push = time.time()

        def check_history():
            try:
                resp = c.get(f"/api/history/{prompt_id}", timeout=30)
            except Exception:
                state["fails"] += 1
                return None
            if resp.status_code != 200:
                state["fails"] += 1
                return None
            state["fails"] = 0
            try:
                return resp.json().get(prompt_id)
            except ValueError:
                return None

        def still_queued() -> bool:
            try:
                q = c.get("/api/queue", timeout=30).json()
            except Exception:
                return True  # unknown: don't give up on this alone
            items = (q.get("queue_running") or []) + (q.get("queue_pending") or [])
            return any(len(it) > 1 and str(it[1]) == prompt_id for it in items)

        while True:
            if time.time() - begun > 3300:
                update(status="failed", text=prefix + "Stopped waiting after 55 minutes.")
                return None
            if cancelled():
                for path, body in (("/api/interrupt", None), ("/api/queue", {"delete": [prompt_id]})):
                    try:
                        c.post(path, json=body, timeout=20)
                    except Exception:
                        pass
                update(status="failed", text="Cancelled. ComfyUI was told to stop this job.")
                return None
            if state["fails"] >= 8:
                update(status="failed", text="ComfyUI stopped responding mid-run. It most likely ran out of "
                       "memory (GPU or RAM). Try a bigger GPU, or a shorter duration / smaller resolution.")
                return None
            if state["missing"] >= 3:
                update(status="failed", text="ComfyUI restarted and lost this job, most likely because it ran "
                       "out of memory. Try a bigger GPU, or a shorter duration / smaller resolution.")
                return None
            msg = None
            if ws is not None:
                try:
                    msg = ws.recv(timeout=5)
                except TimeoutError:
                    msg = None
                except Exception:
                    ws = None
            else:
                time.sleep(3)

            if isinstance(msg, str):
                try:
                    ev = json.loads(msg)
                except ValueError:
                    ev = {}
                kind, data = ev.get("type"), ev.get("data") or {}
                if data.get("prompt_id") not in (None, prompt_id):
                    continue
                if kind == "execution_start":
                    prog.update(stage="Starting", step=None, steps=None)
                    push(True)
                elif kind == "execution_cached":
                    done_nodes.update(str(n) for n in data.get("nodes") or [])
                    push()
                elif kind == "executing":
                    node = data.get("node")
                    if node is None:
                        entry = check_history()
                        if entry:
                            return entry
                        continue
                    node = str(node)
                    n = g.get(node, {})
                    title = (n.get("_meta") or {}).get("title", "")
                    shown = pretty_label(title[1:]) if title.startswith(("@", "$")) else title
                    prog.update(stage=friendly_stage(n.get("class_type", ""), title),
                                node=shown or n.get("class_type", ""), step=None, steps=None)
                    done_nodes.add(node)
                    push(True)
                elif kind == "progress":
                    prog.update(step=data.get("value"), steps=data.get("max"))
                    push()
                elif kind == "execution_error":
                    text = f"{data.get('node_type', '')}: {data.get('exception_message', '')}".strip(": ")
                    update(status="failed", text=(prefix + (text or "Generation failed."))[:600])
                    return None
                elif kind == "execution_success":
                    entry = check_history()
                    if entry:
                        return entry

            # fallback / safety net: check history every 10 s
            if ws is None or time.time() - last_history > 10:
                last_history = time.time()
                e = check_history()
                if e is None and state["fails"] == 0 and ws is None:
                    state["missing"] = 0 if still_queued() else state["missing"] + 1
                if e:
                    st = e.get("status") or {}
                    if st.get("status_str") == "error":
                        text = "Generation failed."
                        for ev_name, d in st.get("messages", []):
                            if ev_name == "execution_error":
                                text = f"{d.get('node_type', '')}: {d.get('exception_message', '')}".strip(": ")
                        update(status="failed", text=(prefix + text)[:600])
                        return None
                    if st.get("completed") or e.get("outputs"):
                        return e

    def output_items(entry):
        for out in (entry.get("outputs") or {}).values():
            for items in out.values():
                if not isinstance(items, list):
                    continue
                for it in items:
                    if isinstance(it, dict) and "filename" in it and it.get("type", "output") == "output":
                        yield it

    def fetch(it) -> bytes | None:
        resp = c.get("/api/view", params={"filename": it["filename"], "subfolder": it.get("subfolder", ""),
                                          "type": "output"}, timeout=600)
        return resp.content if resp.status_code == 200 else None

    folder = f"/outputs/{job_id}"
    files = []
    if segmented:
        work = f"/tmp/{job_id}"
        os.makedirs(work, exist_ok=True)
        try:
            src = f"/outputs/_inputs/{video_up['id']}"
            update(status="queued", text="Preparing video")
            info = probe_video(src)
            if info["duration"] > MAX_VIDEO_SECONDS:
                update(status="failed", text=f"The video is {info['duration']:.0f} s long. "
                       f"The limit is {MAX_VIDEO_SECONDS} s; trim it first.")
                return
            # constant frame rate, no audio: frame numbers then map exactly onto time
            norm = f"{work}/{video_up['id'].rsplit('.', 1)[0]}_cfr.mp4"
            _ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-an",
                     "-vf", f"fps={info['rate']}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10",
                     "-pix_fmt", "yuv420p", norm])
            frames = count_frames(norm)
            if frames < 1:
                raise RuntimeError("No frames could be read from the video.")
            graph[video_up["node"]]["inputs"][video_up["input"]] = send_file(norm, os.path.basename(norm))
        except Exception as exc:
            update(status="failed", text=f"Could not prepare the video ({exc}).")
            return

        res_node = next((nid for nid, n in graph.items() if _title(n).startswith("@Resolution")), None)
        target = int(graph[res_node]["inputs"].get("value", 1080)) if res_node else 1080
        scale = target / max(1, min(info["w"], info["h"]))
        height_node = find_titled(graph, "$Height")
        if height_node:  # upscalers that are told an output height rather than fed resized frames
            graph[height_node]["inputs"]["value"] = output_height(info["w"], info["h"], target)
        parts = plan_segments(frames, info["w"] * info["h"] * scale * scale)
        part_files = []
        for i, (lo, n_load, off, n_keep) in enumerate(parts, start=1):
            if cancelled():
                update(status="failed", text="Cancelled.")
                return
            g = json.loads(json.dumps(graph))
            g[seg_node]["inputs"].update(batch_index=lo, length=n_load)
            g[trim_node]["inputs"].update(batch_index=off, length=n_keep)
            for node in g.values():
                if "filename_prefix" in node.get("inputs", {}):
                    node["inputs"]["filename_prefix"] = f"app/{job_id}_part{i:03d}"
            entry = execute(g, (i, len(parts)))
            if entry is None:
                return
            vid = next((it for it in output_items(entry)
                        if it["filename"].lower().endswith((".mp4", ".mov", ".webm", ".mkv"))), None)
            data = fetch(vid) if vid else None
            if not data:
                update(status="failed", text=f"Part {i} of {len(parts)} finished but saved no video.")
                return
            path = f"{work}/part{i:03d}{os.path.splitext(vid['filename'])[1]}"
            with open(path, "wb") as fh:
                fh.write(data)
            part_files.append(path)

        update(status="saving", text="Joining parts and adding the original audio")
        os.makedirs(folder, exist_ok=True)
        label = "4k" if target >= 2160 else f"{target}p"
        name = f"upscaled_{label}.mp4"
        with open(f"{work}/parts.txt", "w") as fh:
            fh.writelines(f"file '{p}'\n" for p in part_files)
        joined = f"{work}/{name}"
        base = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", f"{work}/parts.txt",
                "-i", src, "-map", "0:v:0", "-map", "1:a:0?"]
        tail = ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", joined]
        try:
            try:
                _ffmpeg(base + ["-c:v", "copy"] + tail)
            except RuntimeError:  # parts not stream-compatible: re-encode once
                _ffmpeg(base + ["-c:v", "libx264", "-preset", "medium", "-crf", "16",
                                "-pix_fmt", "yuv420p"] + tail, timeout=4 * 3600)
            shutil.copyfile(joined, f"{folder}/{name}")
            files.append(name)
        except Exception as exc:
            update(status="failed", text=f"Could not join the upscaled parts ({exc}).")
            return
        finally:
            shutil.rmtree(work, ignore_errors=True)
        meta = dict(meta, parts=len(parts), frames=frames)
    elif chained:
        work = f"/tmp/{job_id}"
        os.makedirs(work, exist_ok=True)
        try:
            try:
                src = f"/outputs/_inputs/{video_up['id']}"
                update(status="queued", text="Preparing video")
                info = probe_video(src)
                # constant frame rate, no audio: frame numbers then map exactly onto time
                norm = f"{work}/{video_up['id'].rsplit('.', 1)[0]}_cfr.mp4"
                _ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0", "-an",
                         "-vf", f"fps={info['rate']}", "-c:v", "libx264", "-preset", "veryfast", "-crf", "10",
                         "-pix_fmt", "yuv420p", norm])
                frames = count_frames(norm)
                res_node = next((nid for nid, n in graph.items() if _title(n).startswith("@Resolution")), None)
                target = int(graph[res_node]["inputs"].get("value", 480)) if res_node else 480
                g, total = expand_chain(graph, frames, info["w"], info["h"], target)
                g[video_up["node"]]["inputs"][video_up["input"]] = send_file(norm, os.path.basename(norm))
            except ValueError as exc:
                update(status="failed", text=str(exc))
                return
            except Exception as exc:
                update(status="failed", text=f"Could not prepare the video ({exc}).")
                return
            entry = execute(g)
            if entry is None:
                return
            vid = next((it for it in output_items(entry)
                        if it["filename"].lower().endswith((".mp4", ".mov", ".webm", ".mkv"))), None)
            data = fetch(vid) if vid else None
            if not data:
                update(status="failed", text="Finished, but the workflow saved no video.")
                return
            update(status="saving", text="Adding the original audio")
            os.makedirs(folder, exist_ok=True)
            name = os.path.basename(vid["filename"])
            silent = f"{work}/silent{os.path.splitext(name)[1]}"
            with open(silent, "wb") as fh:
                fh.write(data)
            try:
                if not info["audio"]:
                    raise RuntimeError("no audio")
                _ffmpeg(["ffmpeg", "-y", "-v", "error", "-i", silent, "-i", src, "-map", "0:v:0", "-map", "1:a:0",
                         "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
                         f"{work}/{name}"])
                shutil.copyfile(f"{work}/{name}", f"{folder}/{name}")
            except Exception:  # no sound in the source, or it could not be added: keep the picture
                shutil.copyfile(silent, f"{folder}/{name}")
            files.append(name)
            meta = dict(meta, parts=total, frames=frames)
        finally:
            shutil.rmtree(work, ignore_errors=True)
    else:
        entry = execute(graph)
        if entry is None:
            return
        update(status="saving", text="Saving results")
        os.makedirs(folder, exist_ok=True)
        for it in output_items(entry):
            data = fetch(it)
            if data is not None:
                name = os.path.basename(it["filename"])
                with open(f"{folder}/{name}", "wb") as fh:
                    fh.write(data)
                files.append(name)
    try:
        if ws is not None:
            ws.close()
    except Exception:
        pass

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
    secrets=[modal.Secret.from_name("comfy-control-secret"), VENICE_SECRET],
    volumes={"/outputs": outputs_vol},
    scaledown_window=120,
)
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def web():
    import httpx
    import hashlib
    import hmac
    from fastapi import Depends, FastAPI, Form, HTTPException, Request
    from fastapi.responses import HTMLResponse, RedirectResponse, Response
    from starlette.exceptions import HTTPException as StarletteHTTPException

    api = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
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
    def session_token() -> str:
        return hmac.new(os.environ["PANEL_PASSWORD"].encode(), b"comfy-control-session-v1",
                        hashlib.sha256).hexdigest()

    def password_ok(pw: str) -> bool:
        return pysecrets.compare_digest(pw.encode(), os.environ["PANEL_PASSWORD"].encode())

    def auth(request: Request):
        cookie = request.cookies.get(SESSION_COOKIE, "")
        if cookie and pysecrets.compare_digest(cookie, session_token()):
            return
        header = request.headers.get("authorization", "")
        if header.lower().startswith("basic "):
            try:
                _, _, pw = base64.b64decode(header[6:]).decode().partition(":")
                if password_ok(pw):
                    return
            except Exception:
                pass
        raise HTTPException(status_code=401, detail="Sign in first")

    @api.exception_handler(StarletteHTTPException)
    async def http_error(request: Request, exc: StarletteHTTPException):
        from fastapi.responses import JSONResponse as _J
        if exc.status_code == 401:
            if request.method == "POST" and request.url.path in ("/deploy", "/stop", "/lora", "/node") \
                    or request.url.path == "/":
                return RedirectResponse("/login", status_code=303)
            return _J({"error": "Signed out. Sign in again."}, status_code=401)
        return _J({"error": str(exc.detail)}, status_code=exc.status_code)

    def login_page(message: str, error: bool = False):
        page = (LOGIN_HTML.replace("__CSS__", CSS)
                .replace("__MESSAGE__", html.escape(message))
                .replace("__ERRCLASS__", "login-error" if error else ""))
        return HTMLResponse(page, status_code=401 if error else 200)

    @api.get("/login", response_class=HTMLResponse)
    def login_form():
        return login_page("Sign in to control ComfyUI.")

    @api.post("/login")
    def login(password: str = Form("")):
        if not password_ok(password):
            time.sleep(1.5)
            return login_page("Wrong password. Try again.", error=True)
        resp = RedirectResponse("/", status_code=303)
        resp.set_cookie(SESSION_COOKIE, session_token(), max_age=SESSION_DAYS * 86400,
                        httponly=True, secure=True, samesite="lax")
        return resp

    @api.get("/logout")
    def logout():
        resp = RedirectResponse("/login", status_code=303)
        resp.delete_cookie(SESSION_COOKIE)
        return resp

    @api.get("/manifest.webmanifest")
    def manifest():
        return Response(json.dumps(MANIFEST), media_type="application/manifest+json")

    def icon_response(size: int):
        return Response(base64.b64decode(ICONS[size]), media_type="image/png",
                        headers={"Cache-Control": "public, max-age=604800"})

    @api.get("/icon-192.png")
    def icon192():
        return icon_response(192)

    @api.get("/icon-512.png")
    def icon512():
        return icon_response(512)

    @api.get("/apple-touch-icon.png")
    def icon180():
        return icon_response(180)

    @api.get("/sw.js")
    def service_worker():
        return Response(SERVICE_WORKER, media_type="application/javascript",
                        headers={"Cache-Control": "no-cache"})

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
    ACTIVE_STATES = ("starting", "waking", "queued", "running", "saving")
    state_cache = {"state": "unknown", "at": 0.0}

    from fastapi import Body, File, UploadFile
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

    # ---------- Venice ----------
    vc = httpx.Client(base_url=VENICE_URL, timeout=30)
    venice_cache: dict = {}  # model type -> (fetched at, models)

    def venice_key() -> str:
        return os.environ.get("VENICE_API_KEY", "").strip()

    def venice_models(kind: str) -> list:
        mtype = VENICE_KINDS[kind]["type"]
        hit = venice_cache.get(mtype)
        if hit and time.time() - hit[0] < 600:
            return hit[1]
        try:
            r = vc.get("/models", params={"type": mtype})
            data = r.json().get("data") if r.status_code == 200 else None
        except (httpx.HTTPError, ValueError):
            data = None
        if not isinstance(data, list):
            if hit:
                return hit[1]  # Venice is unreachable: keep using the last list
            raise HTTPException(status_code=502, detail="Could not load the model list from Venice. Try again.")
        venice_cache[mtype] = (time.time(), data)
        return data

    def venice_request(kind: str, values: dict):
        """(model, request body, input files) for a filled-in Venice form, or a 400."""
        model_id = str(values.get("v.model", ""))
        model = next((m for m in venice_usable(kind, venice_models(kind)) if m["id"] == model_id), None)
        if model is None:
            raise HTTPException(status_code=400, detail="Venice no longer offers this model. Pick another.")
        try:
            body, files = venice_body(kind, model, values, random.SystemRandom())
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
        for f in files:  # the uploads must still be on the volume, and small enough for Venice
            path = f"/outputs/_inputs/{f['id']}"
            if not os.path.isfile(path):
                try:
                    outputs_vol.reload()
                except Exception:
                    pass
            if not os.path.isfile(path):
                raise HTTPException(status_code=400, detail="An input file is missing. Choose it again.")
            is_video = f["id"].rsplit(".", 1)[-1].lower() in VENICE_VIDEO_MIME
            cap = VENICE_VIDEO_MB if is_video else VENICE_IMAGE_MB
            if os.path.getsize(path) > cap * 1024 * 1024:
                raise HTTPException(status_code=400, detail=(
                    f"Venice jobs take {'videos' if is_video else 'pictures'} up to {cap} MB here."))
        return model, body, files

    def venice_generate(kind: str, name: str, values: dict):
        if not venice_key():
            return JSONResponse({"error": "No Venice API key. " + VENICE_KEY_HELP}, status_code=400)
        model, body, files = venice_request(kind, values)
        label = VENICE_KINDS[kind]["label"]
        job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + pysecrets.token_hex(3)
        meta = {"job": job_id, "workflow": label, "prompt": body.get("prompt", "")[:300], "created": time.time(),
                "model": (model["model_spec"].get("name") or model["id"])}
        jobs[job_id] = {"status": "starting", "text": "Starting", "workflow": label,
                        "created": time.time(), "venice": True}
        jobs["latest"] = job_id
        call = run_venice.spawn(job_id, kind, body, meta, files)
        d = jobs.get(job_id) or {}
        d["call_id"] = getattr(call, "object_id", "")
        jobs[job_id] = d
        return {"job": job_id}

    @api.post("/venice/quote", dependencies=[Depends(auth)])
    def venice_quote(payload: dict = Body(...)):
        """Price of a video before it is queued. usd is null when Venice gives no price."""
        kind = venice_kind(str(payload.get("workflow", "")))
        if kind not in ("video", "i2v", "v2v"):
            raise HTTPException(status_code=400, detail="Prices are only quoted for videos.")
        if not venice_key():
            raise HTTPException(status_code=400, detail="No Venice API key. " + VENICE_KEY_HELP)
        model, body, files = venice_request(kind, payload.get("values") or {})
        ask = {k: body[k] for k in ("model", "duration", "resolution", "aspect_ratio", "audio", "upscale_factor",
                                    "enhancement_model", "target_fps", "slowdown_factor") if k in body}
        clip = next((f for f in files if f["field"] in ("video_url", "reference_video_urls")), None)
        if clip:  # priced by the source video: Venice reads its length from the file, or is told it
            path = f"/outputs/_inputs/{clip['id']}"
            if clip["field"] == "video_url":
                ask["video_url"] = venice_data_url(path)
            else:
                try:
                    ask["reference_video_total_duration"] = round(probe_video(path)["duration"], 2)
                except Exception:
                    pass
        tries = [ask]
        error = "Venice did not answer."
        for attempt in tries:
            try:
                r = vc.post("/video/quote", json=attempt, timeout=180,
                            headers={"Authorization": f"Bearer {venice_key()}"})
                if r.status_code == 200:
                    return {"usd": float(r.json()["quote"])}
                error = venice_error(r.status_code, r.text)
            except (httpx.HTTPError, ValueError, KeyError, TypeError):
                pass
        return {"usd": None, "error": error}

    @api.get("/workflows", dependencies=[Depends(auth)])
    def workflows():
        venice = [{"id": VENICE_PREFIX + k, "label": v["label"]} for k, v in VENICE_KINDS.items()]
        r = gh.get(f"/repos/{REPO}/contents/{WORKFLOW_DIR}", params={"ref": BRANCH})
        if r.status_code == 404:
            return {"workflows": [], "venice": venice}
        r.raise_for_status()
        names = sorted((f["name"] for f in r.json() if f.get("name", "").endswith(".json")), key=str.lower)
        return {"workflows": names, "venice": venice}

    @api.get("/workflow/{name}", dependencies=[Depends(auth)])
    def workflow(name: str, model: str = ""):
        kind = venice_kind(name)
        if kind:
            try:
                spec = venice_spec(kind, venice_models(kind), model)
            except ValueError as exc:
                raise HTTPException(status_code=502, detail=str(exc))
            if not venice_key():
                spec["blocked"] = "No Venice API key yet. " + VENICE_KEY_HELP
            return spec
        return build_spec(load_template(name), current_lists())

    @api.post("/generate", dependencies=[Depends(auth)])
    def generate(payload: dict = Body(...)):
        name = str(payload.get("workflow", ""))
        kind = venice_kind(name)
        if kind:
            return venice_generate(kind, name, payload.get("values") or {})
        state = summarize()["state"]
        if state != "running":
            return JSONResponse({"error": "ComfyUI is not running. Deploy it in the Control tab first."},
                                status_code=409)
        graph = load_template(name)
        spec = build_spec(graph, current_lists())
        job_id = time.strftime("%Y%m%d-%H%M%S") + "-" + pysecrets.token_hex(3)
        final, uploads = apply_values(graph, spec, payload.get("values") or {}, payload.get("size"),
                                      job_id, random.SystemRandom())
        if spec.get("segmented") and not any(u.get("kind") == "video" for u in uploads):
            return JSONResponse({"error": "Choose a video to upscale first."}, status_code=400)
        if spec.get("chained"):
            for kind, what in (("video", "a video"), ("image", "a picture of the new character")):
                if not any(u.get("kind") == kind for u in uploads):
                    return JSONResponse({"error": f"Choose {what} first."}, status_code=400)
        for u in uploads:
            if not os.path.isfile(f"/outputs/_inputs/{u['id']}"):
                try:
                    outputs_vol.reload()
                except Exception:
                    pass
            if not os.path.isfile(f"/outputs/_inputs/{u['id']}"):
                return JSONResponse({"error": "A reference file is missing. Choose it again."}, status_code=400)
        prompt_text = next((str(v) for f in spec["fields"] if f["type"] == "textarea"
                            for v in [(payload.get("values") or {}).get(f"{f['node']}.{f['input']}")]
                            if isinstance(v, str) and v.strip()), "")
        meta = {"job": job_id, "workflow": name, "prompt": prompt_text[:300], "created": time.time()}
        jobs[job_id] = {"status": "starting", "text": "Starting", "workflow": name, "created": time.time()}
        jobs["latest"] = job_id
        call = run_job.spawn(job_id, final, meta, uploads)
        d = jobs.get(job_id) or {}
        d["call_id"] = getattr(call, "object_id", "")
        jobs[job_id] = d
        return {"job": job_id}

    @api.get("/job/{job_id}", dependencies=[Depends(auth)])
    def job(job_id: str):
        if job_id == "latest":
            job_id = jobs.get("latest") or ""
        if not SAFE_JOB.match(job_id):
            return {"status": "none"}
        d = jobs.get(job_id) or {"status": "none"}
        # a job left running while ComfyUI is stopped can never finish: close it
        if d.get("status") in ACTIVE_STATES and not d.get("venice") \
                and time.time() - d.get("updated", d.get("created", 0)) > 120:
            now = time.time()
            if now - state_cache["at"] > 30:
                try:
                    state_cache.update(state=summarize()["state"], at=now)
                except Exception:
                    state_cache.update(state="unknown", at=now)
            if state_cache["state"] == "stopped":
                end_job(job_id, "Cancelled because ComfyUI is stopped.")
                d = jobs.get(job_id) or d
        return dict(d, job=job_id)

    @api.post("/upload", dependencies=[Depends(auth)])
    async def upload(file: UploadFile = File(...), kind: str = Form("image")):
        exts = INPUT_EXTS.get(kind)
        if not exts:
            return JSONResponse({"error": "Unknown file kind."}, status_code=400)
        ext = os.path.splitext(file.filename or "")[1].lower()
        if ext not in exts:
            return JSONResponse({"error": f"Use one of: {', '.join(exts)}"}, status_code=400)
        data = await file.read()
        limit = UPLOAD_LIMIT_MB.get(kind, 60)
        if len(data) > limit * 1024 * 1024:
            return JSONResponse({"error": f"File is larger than {limit} MB."}, status_code=400)
        name = hashlib.sha256(data).hexdigest()[:16] + ext
        os.makedirs("/outputs/_inputs", exist_ok=True)
        path = f"/outputs/_inputs/{name}"
        if not os.path.isfile(path):
            with open(path, "wb") as fh:
                fh.write(data)
            outputs_vol.commit()
        return {"id": name, "name": file.filename}

    @api.get("/input/{name}", dependencies=[Depends(auth)])
    def input_file(name: str):
        if not SAFE_INPUT.match(name):
            raise HTTPException(status_code=404)
        path = f"/outputs/_inputs/{name}"
        if not os.path.isfile(path):
            try:
                outputs_vol.reload()
            except Exception:
                pass
        if not os.path.isfile(path):
            raise HTTPException(status_code=404)
        return FileResponse(path, headers={"Cache-Control": "private, max-age=604800"})

    def end_job(job_id: str, text: str) -> bool:
        """Stop a job right away: kill its worker and tell ComfyUI to drop it."""
        d = jobs.get(job_id)
        if not d or d.get("status") not in ACTIVE_STATES:
            return False
        if d.get("call_id"):
            try:
                modal.FunctionCall.from_id(d["call_id"]).cancel()
            except Exception:
                pass
        if d.get("status") in ("queued", "running", "saving") and d.get("prompt_id"):
            try:
                with httpx.Client(base_url=GPU_URL, timeout=8) as gc:
                    gc.post("/api/queue", json={"delete": [d["prompt_id"]]})
                    gc.post("/api/interrupt", json={"prompt_id": d["prompt_id"]})
            except Exception:
                pass
        d.update(cancel=True, status="cancelled", text=text, updated=time.time())
        jobs[job_id] = d
        return True

    @api.post("/job/{job_id}/cancel", dependencies=[Depends(auth)])
    def cancel_job(job_id: str):
        if not SAFE_JOB.match(job_id) or not jobs.get(job_id):
            raise HTTPException(status_code=404)
        end_job(job_id, "Cancelled.")
        return dict(jobs.get(job_id) or {}, job=job_id)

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
<meta name="mobile-web-app-capable" content="yes">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="icon" type="image/png" href="/icon-192.png">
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
  <button id="notify-btn-create" type="button" class="btn plain" hidden>Turn on notifications for finished results</button>
  <section id="job" class="card job" hidden aria-live="polite">
    <div id="job-state" class="status busy"><span class="dot"></span>
      <div><div id="job-text" class="status-text">Starting</div>
        <div id="job-sub" class="status-caption" hidden></div></div></div>
    <div id="job-bar" class="progress" hidden><div id="job-bar-fill" class="progress-fill"></div></div>
    <button id="job-cancel" class="btn plain cancel-link" type="button" hidden>Cancel</button>
    <div id="job-results" class="results"></div>
  </section>
  <div class="title-row">
    <h2 class="group-title">Gallery</h2>
    <button id="gallery-toggle" class="btn plain toggle-link" type="button" aria-controls="gallery"
            aria-expanded="true">Hide</button>
  </div>
  <div id="gallery" class="gallery"><p class="group-note">Loading\u2026</p></div>
  <p id="gallery-hidden" class="group-note" hidden>Gallery hidden. Tap Show to see past results.</p>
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
<p class="group-note" style="margin-top:28px"><a href="/logout">Sign out</a></p>
</div>
</main>
<div id="toasts" aria-live="polite"></div>
<div id="ready" class="sheet" hidden role="dialog" aria-live="assertive" aria-label="Result ready">
  <div class="sheet-card">
    <div id="ready-thumb" class="sheet-thumb"></div>
    <div class="sheet-text"><div id="ready-title" class="sheet-title">Your image is ready</div>
      <div id="ready-sub" class="status-caption"></div></div>
    <div class="sheet-actions">
      <button id="ready-close" class="btn secondary" type="button">Later</button>
      <button id="ready-view" class="btn primary" type="button">View</button>
    </div>
  </div>
</div>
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
        latest = jobs.get("latest") or ""
        if SAFE_JOB.match(latest):
            end_job(latest, "Cancelled because ComfyUI was stopped.")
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
