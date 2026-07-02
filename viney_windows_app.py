from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse


ROOT = Path(__file__).resolve().parent
DEFAULT_WORKSPACE = ROOT / "api_batch_workspace"
WORKSPACE = DEFAULT_WORKSPACE
INPUT_DIR = WORKSPACE / "01_input_jeans"
RAW_DIR = WORKSPACE / "02_raw_api_first"
FINAL_DIR = WORKSPACE / "03_final_color_sku"
LOG_DIR = WORKSPACE / "04_logs"
URL_MAP = LOG_DIR / "imgbb_image_urls.json"
PIPELINE = ROOT / "api_batch_pipeline.py"
SKINNY_SKUS_FILE = ROOT / "skinny_fit_skus.txt"
PYTHON_EXE = ROOT / ".venv" / "Scripts" / "python.exe"
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}

CONFIG_DIR = Path(os.environ.get("LOCALAPPDATA", str(ROOT))) / "VineyBatch"
CONFIG_FILE = CONFIG_DIR / "config.json"
CONFIG_NANO_KEY_FILE = CONFIG_DIR / "nanobanana_api_key.txt"
CONFIG_IMGBB_KEY_FILE = CONFIG_DIR / "imgbb_api_key.txt"


INDEX_HTML = r"""<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>基于 Nano Banana V2 模型 + ImgBB 图床 + Python 本地后处理技术批量换装 - 抖音@这个怎么做的？（31062496172）</title>
  <style>
    :root {
      color-scheme: light;
      --bg: #f5f7fb;
      --panel: #ffffff;
      --text: #172033;
      --muted: #667085;
      --line: #d7deea;
      --blue: #2578d4;
      --blue-dark: #175ca8;
      --green: #16835f;
      --amber: #a76200;
      --red: #b42318;
    }
    * { box-sizing: border-box; }
    body {
      margin: 0;
      font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
      background: var(--bg);
      color: var(--text);
    }
    header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 16px;
      padding: 18px 22px;
      border-bottom: 1px solid var(--line);
      background: var(--panel);
      position: sticky;
      top: 0;
      z-index: 5;
    }
    h1 {
      margin: 0;
      font-size: 20px;
      line-height: 1.2;
      letter-spacing: 0;
    }
    .subtitle {
      margin-top: 4px;
      color: var(--muted);
      font-size: 12px;
    }
    .status {
      display: flex;
      gap: 8px;
      flex-wrap: wrap;
      justify-content: flex-end;
    }
    .pill {
      border: 1px solid var(--line);
      border-radius: 999px;
      padding: 6px 10px;
      background: #f8fafc;
      color: var(--muted);
      font-size: 12px;
      white-space: nowrap;
    }
    .pill.ok { color: var(--green); border-color: #b9e2d4; background: #f0faf6; }
    .pill.warn { color: var(--amber); border-color: #f0d19a; background: #fff8e8; }
    .pill.bad { color: var(--red); border-color: #f2b8b5; background: #fff1f0; }
    .toolbar {
      display: flex;
      gap: 8px;
      padding: 12px 22px;
      align-items: center;
      flex-wrap: wrap;
      border-bottom: 1px solid var(--line);
      background: #fbfcff;
    }
    button, select, input {
      height: 34px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #fff;
      color: var(--text);
      padding: 0 10px;
      font: inherit;
      font-size: 13px;
    }
    button {
      cursor: pointer;
      font-weight: 600;
    }
    button.primary {
      background: var(--blue);
      border-color: var(--blue);
      color: #fff;
    }
    button.primary:hover { background: var(--blue-dark); }
    button.danger {
      border-color: #f2b8b5;
      color: var(--red);
      background: #fff8f7;
    }
    button:disabled {
      cursor: not-allowed;
      opacity: .55;
    }
    label.switch {
      display: inline-flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      color: var(--muted);
    }
    label.switch input { width: 16px; height: 16px; }
    main {
      display: grid;
      grid-template-columns: minmax(540px, 1.1fr) minmax(420px, .9fr);
      gap: 14px;
      padding: 14px 22px 22px;
    }
    section {
      background: var(--panel);
      border: 1px solid var(--line);
      border-radius: 8px;
      min-width: 0;
    }
    .section-head {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 12px;
      padding: 12px;
      border-bottom: 1px solid var(--line);
    }
    .section-title {
      font-weight: 700;
      font-size: 14px;
    }
    .search {
      width: 180px;
    }
    .table-wrap {
      max-height: calc(100vh - 252px);
      overflow: auto;
    }
    table {
      border-collapse: collapse;
      width: 100%;
      font-size: 13px;
    }
    th, td {
      border-bottom: 1px solid #edf1f7;
      padding: 8px 10px;
      text-align: left;
      vertical-align: middle;
      white-space: nowrap;
    }
    th {
      position: sticky;
      top: 0;
      z-index: 2;
      background: #f8fafc;
      color: var(--muted);
      font-size: 12px;
    }
    tr:hover td { background: #f7fbff; }
    tr.active td { background: #eef6ff; }
    .sku {
      font-weight: 700;
      color: var(--blue);
    }
    .tag {
      display: inline-flex;
      align-items: center;
      height: 22px;
      padding: 0 7px;
      border-radius: 999px;
      border: 1px solid var(--line);
      color: var(--muted);
      background: #fff;
      font-size: 12px;
    }
    .tag.ok { color: var(--green); border-color: #b9e2d4; background: #f0faf6; }
    .tag.warn { color: var(--amber); border-color: #f0d19a; background: #fff8e8; }
    .tag.bad { color: var(--red); border-color: #f2b8b5; background: #fff1f0; }
    .preview-body {
      padding: 12px;
      display: grid;
      gap: 12px;
    }
    .preview-grid {
      display: grid;
      grid-template-columns: repeat(3, minmax(0, 1fr));
      gap: 8px;
    }
    .preview-card {
      border: 1px solid var(--line);
      border-radius: 7px;
      overflow: hidden;
      background: #f8fafc;
      min-width: 0;
    }
    .preview-card img {
      display: block;
      width: 100%;
      aspect-ratio: 1 / 1;
      object-fit: contain;
      background: #fff;
    }
    .preview-card .cap {
      padding: 6px 8px;
      color: var(--muted);
      font-size: 12px;
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .result-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
    }
    .result-grid img {
      aspect-ratio: 3 / 4;
    }
    .details {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 8px;
      font-size: 13px;
      color: var(--muted);
    }
    .details code {
      display: block;
      padding: 7px;
      border: 1px solid var(--line);
      border-radius: 6px;
      background: #f8fafc;
      color: var(--text);
      overflow: hidden;
      text-overflow: ellipsis;
      white-space: nowrap;
    }
    .log-panel {
      grid-column: 1 / -1;
    }
    pre {
      margin: 0;
      padding: 12px;
      height: 260px;
      overflow: auto;
      background: #0f172a;
      color: #dbeafe;
      border-radius: 0 0 8px 8px;
      font-family: Consolas, "Cascadia Mono", monospace;
      font-size: 12px;
      line-height: 1.55;
      white-space: pre-wrap;
    }
    .empty {
      padding: 24px;
      color: var(--muted);
      text-align: center;
      border: 1px dashed var(--line);
      border-radius: 8px;
      background: #fbfcff;
    }
    .modal-backdrop {
      display: none;
      position: fixed;
      inset: 0;
      z-index: 20;
      align-items: center;
      justify-content: center;
      padding: 24px;
      background: rgba(15, 23, 42, .52);
    }
    .modal-backdrop.show { display: flex; }
    .settings-modal {
      width: min(760px, 100%);
      max-height: calc(100vh - 48px);
      overflow: auto;
      background: #fff;
      border: 1px solid var(--line);
      border-radius: 8px;
      box-shadow: 0 24px 70px rgba(15, 23, 42, .25);
    }
    .settings-body { padding: 16px; }
    .form-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 12px;
    }
    .field { min-width: 0; }
    .field.wide { grid-column: 1 / -1; }
    .field label {
      display: block;
      margin-bottom: 6px;
      color: var(--muted);
      font-size: 12px;
      font-weight: 600;
    }
    .field input { width: 100%; }
    .settings-note {
      margin: 0 0 14px;
      padding: 10px;
      border: 1px solid #b9e2d4;
      border-radius: 6px;
      background: #f0faf6;
      color: #176b50;
      font-size: 12px;
      line-height: 1.6;
    }
    .settings-actions {
      display: flex;
      justify-content: flex-end;
      gap: 8px;
      margin-top: 16px;
    }
    @media (max-width: 980px) {
      main { grid-template-columns: 1fr; }
      .table-wrap { max-height: none; }
      .form-grid { grid-template-columns: 1fr; }
      .field.wide { grid-column: auto; }
    }
  </style>
</head>
<body>
  <header>
    <div>
      <h1>基于 Nano Banana V2 模型 + ImgBB 图床 + Python 本地后处理技术批量换装 - 抖音@这个怎么做的？（31062496172）</h1>
      <div class="subtitle">Windows 本地网页控制台，默认只处理新增款号，已有 raw 首图不会重复扣费</div>
    </div>
    <div class="status" id="statusPills"></div>
  </header>

  <div class="toolbar">
    <button id="refreshBtn">刷新</button>
    <button id="creditsBtn">检查积分</button>
    <button id="dryRunBtn">预览检查</button>
    <button class="primary" id="generateBtn">生成新增款号</button>
    <button id="postBtn">只后处理</button>
    <button class="danger" id="rerunBtn">重跑选中</button>
    <button class="danger" id="stopBtn">停止任务</button>
    <button id="openInputBtn">打开输入</button>
    <button id="openFinalBtn">打开成品</button>
    <button id="settingsBtn">设置</button>
    <select id="resolution">
      <option value="2K">2K</option>
      <option value="1K">1K</option>
      <option value="4K">4K</option>
    </select>
    <label class="switch"><input type="checkbox" id="reupload"> 重新上传 ImgBB</label>
  </div>

  <main>
    <section class="log-panel">
      <div class="section-head">
        <div class="section-title">运行日志</div>
        <div class="pill" id="jobState">空闲</div>
      </div>
      <pre id="logBox">等待操作...</pre>
    </section>

    <section>
      <div class="section-head">
        <div class="section-title">款号列表</div>
        <input class="search" id="search" placeholder="搜索款号">
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th><input type="checkbox" id="selectAll"></th>
              <th>款号</th>
              <th>源图</th>
              <th>Raw</th>
              <th>Final</th>
              <th>规则</th>
            </tr>
          </thead>
          <tbody id="skuRows"></tbody>
        </table>
      </div>
    </section>

    <section>
      <div class="section-head">
        <div class="section-title" id="previewTitle">预览</div>
        <button id="openSkuBtn">打开款号文件夹</button>
      </div>
      <div class="preview-body" id="previewBody">
        <div class="empty">点击左侧款号查看 front / back / detail、raw、final。</div>
      </div>
    </section>

  </main>

  <div class="modal-backdrop" id="settingsBackdrop">
    <div class="settings-modal">
      <div class="section-head">
        <div>
          <div class="section-title">首次设置 / 本地配置</div>
          <div class="subtitle" id="configLocation"></div>
        </div>
        <button id="closeSettingsBtn">关闭</button>
      </div>
      <div class="settings-body">
        <p class="settings-note">API key 只保存在当前 Windows 用户的 AppData 目录，不写入项目源码，也不会在页面中回显。分享 GitHub 仓库时不会包含这里的配置。</p>
        <div class="form-grid">
          <div class="field">
            <label for="nanoKeyInput">NanoBananaAPI.ai key</label>
            <input type="password" id="nanoKeyInput" autocomplete="new-password" placeholder="已保存则留空不修改">
          </div>
          <div class="field">
            <label for="imgbbKeyInput">ImgBB key</label>
            <input type="password" id="imgbbKeyInput" autocomplete="new-password" placeholder="已保存则留空不修改">
          </div>
          <div class="field wide">
            <label for="inputDirInput">款号输入目录</label>
            <input id="inputDirInput">
          </div>
          <div class="field wide">
            <label for="rawDirInput">第一次 API 原图目录</label>
            <input id="rawDirInput">
          </div>
          <div class="field wide">
            <label for="finalDirInput">最终成品目录</label>
            <input id="finalDirInput">
          </div>
          <div class="field wide">
            <label for="logsDirInput">日志目录</label>
            <input id="logsDirInput">
          </div>
          <div class="field wide">
            <label for="urlMapInput">ImgBB URL 缓存文件</label>
            <input id="urlMapInput">
          </div>
        </div>
        <div class="settings-actions">
          <button id="openConfigBtn">打开配置目录</button>
          <button class="primary" id="saveSettingsBtn">保存设置</button>
        </div>
      </div>
    </div>
  </div>

  <script>
    let state = null;
    let activeSku = null;
    let selected = new Set();
    let settingsForced = false;

    const $ = id => document.getElementById(id);

    function esc(text) {
      return String(text ?? '').replace(/[&<>"']/g, ch => ({
        '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;'
      }[ch]));
    }

    async function api(path, options = {}) {
      const res = await fetch(path, {
        headers: {'Content-Type': 'application/json'},
        ...options
      });
      const data = await res.json();
      if (!res.ok || data.ok === false) throw new Error(data.error || res.statusText);
      return data;
    }

    function pill(text, kind = '') {
      return `<span class="pill ${kind}">${esc(text)}</span>`;
    }

    function tag(text, kind = '') {
      return `<span class="tag ${kind}">${esc(text)}</span>`;
    }

    function updateStatusPills(data) {
      const items = [];
      items.push(pill(`款号 ${data.summary.total}`, ''));
      items.push(pill(`Raw ${data.summary.raw}`, data.summary.raw ? 'ok' : 'warn'));
      items.push(pill(`Final ${data.summary.final}`, data.summary.final ? 'ok' : 'warn'));
      items.push(pill(data.keys.nanobanana ? 'Nano key 已检测' : '缺 Nano key', data.keys.nanobanana ? 'ok' : 'bad'));
      items.push(pill(data.keys.imgbb ? 'ImgBB key 已检测' : '缺 ImgBB key', data.keys.imgbb ? 'ok' : 'bad'));
      items.push(pill(data.job.running ? '任务运行中' : '空闲', data.job.running ? 'warn' : 'ok'));
      $('statusPills').innerHTML = items.join('');
    }

    function showSettings(force = false) {
      if (!state || !state.config) return;
      settingsForced = force;
      $('nanoKeyInput').value = '';
      $('imgbbKeyInput').value = '';
      $('inputDirInput').value = state.config.input_dir || '';
      $('rawDirInput').value = state.config.raw_dir || '';
      $('finalDirInput').value = state.config.final_dir || '';
      $('logsDirInput').value = state.config.logs_dir || '';
      $('urlMapInput').value = state.config.url_map || '';
      $('configLocation').textContent = `配置目录：${state.config.config_dir || ''}`;
      $('closeSettingsBtn').style.display = force ? 'none' : '';
      $('settingsBackdrop').classList.add('show');
    }

    function hideSettings() {
      if (settingsForced && state && state.setup_required) return;
      settingsForced = false;
      $('settingsBackdrop').classList.remove('show');
    }

    async function saveSettings() {
      const body = {
        nanobanana_key: $('nanoKeyInput').value.trim(),
        imgbb_key: $('imgbbKeyInput').value.trim(),
        input_dir: $('inputDirInput').value.trim(),
        raw_dir: $('rawDirInput').value.trim(),
        final_dir: $('finalDirInput').value.trim(),
        logs_dir: $('logsDirInput').value.trim(),
        url_map: $('urlMapInput').value.trim()
      };
      try {
        const data = await api('/api/config', {method: 'POST', body: JSON.stringify(body)});
        state = data.status;
        settingsForced = false;
        $('settingsBackdrop').classList.remove('show');
        await refresh();
      } catch (err) {
        alert(err.message);
      }
    }

    function renderRows() {
      const q = $('search').value.trim().toLowerCase();
      const rows = state.skus.filter(item => !q || item.sku.toLowerCase().includes(q));
      $('skuRows').innerHTML = rows.map(item => {
        const sourceKind = item.missing.length ? 'bad' : 'ok';
        const rawKind = item.raw_exists ? 'ok' : 'warn';
        const finalKind = item.final_exists ? 'ok' : 'warn';
        const active = activeSku === item.sku ? ' class="active"' : '';
        return `
          <tr${active} data-sku="${esc(item.sku)}">
            <td><input type="checkbox" data-select="${esc(item.sku)}" ${selected.has(item.sku) ? 'checked' : ''}></td>
            <td class="sku">${esc(item.sku)}</td>
            <td>${tag(item.source_count + ' 张', sourceKind)} ${item.missing.length ? tag('缺 ' + item.missing.join('/'), 'bad') : ''}</td>
            <td>${tag(item.raw_exists ? '已保存' : '无', rawKind)}</td>
            <td>${tag(item.final_exists ? '已生成' : '无', finalKind)}</td>
            <td>${item.skinny ? tag('skinny fit', 'warn') : tag('普通')}</td>
          </tr>`;
      }).join('');

      document.querySelectorAll('tr[data-sku]').forEach(row => {
        row.addEventListener('click', event => {
          if (event.target.matches('input')) return;
          activeSku = row.dataset.sku;
          renderRows();
          renderPreview();
        });
      });
      document.querySelectorAll('input[data-select]').forEach(box => {
        box.addEventListener('change', event => {
          const sku = event.currentTarget.dataset.select;
          if (event.currentTarget.checked) selected.add(sku);
          else selected.delete(sku);
        });
      });
    }

    function imageCard(label, src) {
      return `<div class="preview-card"><img src="${src}" alt="${esc(label)}" onerror="this.style.display='none'"><div class="cap">${esc(label)}</div></div>`;
    }

    function renderPreview() {
      const item = state.skus.find(x => x.sku === activeSku);
      if (!item) {
        $('previewTitle').textContent = '预览';
        $('previewBody').innerHTML = '<div class="empty">点击左侧款号查看 front / back / detail、raw、final。</div>';
        return;
      }
      $('previewTitle').textContent = `预览：${item.sku}`;
      const sourceCards = item.files.map(file => imageCard(file.name, `/image/source/${encodeURIComponent(item.sku)}/${encodeURIComponent(file.name)}?t=${Date.now()}`)).join('');
      const rawCard = item.raw_exists ? imageCard('raw 首图', `/image/raw/${encodeURIComponent(item.sku)}?t=${Date.now()}`) : '<div class="empty">暂无 raw</div>';
      const finalCard = item.final_exists ? imageCard('final 成品', `/image/final/${encodeURIComponent(item.sku)}?t=${Date.now()}`) : '<div class="empty">暂无 final</div>';
      $('previewBody').innerHTML = `
        <div class="preview-grid">${sourceCards || '<div class="empty">暂无源图</div>'}</div>
        <div class="result-grid">${rawCard}${finalCard}</div>
        <div class="details">
          <code>输入：${esc(item.source_dir)}</code>
          <code>规则：${item.skinny ? '窄脚裤贴身少皱' : '普通裤型'}</code>
          <code>Raw：${esc(item.raw_path || '无')}</code>
          <code>Final：${esc(item.final_path || '无')}</code>
        </div>`;
    }

    async function refresh() {
      state = await api('/api/status');
      updateStatusPills(state);
      if (!activeSku && state.skus.length) activeSku = state.skus[0].sku;
      renderRows();
      renderPreview();
      updateJob(state.job);
      if (state.setup_required) showSettings(true);
    }

    function selectedSkus() {
      return Array.from(selected);
    }

    async function runAction(action) {
      if (state && state.setup_required && ['credits', 'generate', 'rerun'].includes(action)) {
        showSettings(true);
        return;
      }
      const body = {
        action,
        skus: selectedSkus(),
        resolution: $('resolution').value,
        reupload: $('reupload').checked
      };
      if (action === 'rerun' && body.skus.length === 0) {
        alert('请先勾选要重跑的款号。');
        return;
      }
      if (action === 'rerun' && !confirm(`确认重跑 ${body.skus.join(', ')}？旧 raw 会备份，但会重新扣 API 积分。`)) {
        return;
      }
      try {
        const data = await api('/api/run', {method: 'POST', body: JSON.stringify(body)});
        $('logBox').textContent = data.message || '任务已启动';
        await refreshJobLoop();
      } catch (err) {
        alert(err.message);
      }
    }

    async function openFolder(kind) {
      if (kind === 'sku' && !activeSku) {
        alert('请先在左侧点击一个款号。');
        return;
      }
      try {
        await api('/api/open', {method: 'POST', body: JSON.stringify({kind, sku: activeSku})});
      } catch (err) {
        alert(err.message);
      }
    }

    async function stopJob() {
      if (!confirm('确认停止当前任务？')) return;
      try {
        await api('/api/stop', {method: 'POST', body: '{}'});
        await refreshJobLoop();
      } catch (err) {
        alert(err.message);
      }
    }

    function updateJob(job) {
      $('jobState').textContent = job.running ? '运行中' : (job.returncode === null ? '空闲' : `结束 ${job.returncode}`);
      $('jobState').className = `pill ${job.running ? 'warn' : (job.returncode === 0 ? 'ok' : (job.returncode ? 'bad' : ''))}`;
      const text = job.lines && job.lines.length ? job.lines.join('\n') : '等待操作...';
      $('logBox').textContent = text;
      $('logBox').scrollTop = $('logBox').scrollHeight;
    }

    async function refreshJobLoop() {
      const data = await api('/api/job');
      updateJob(data.job);
      await refresh();
      if (data.job.running) setTimeout(refreshJobLoop, 1600);
    }

    $('refreshBtn').addEventListener('click', refresh);
    $('creditsBtn').addEventListener('click', () => runAction('credits'));
    $('dryRunBtn').addEventListener('click', () => runAction('dry_run'));
    $('generateBtn').addEventListener('click', () => runAction('generate'));
    $('postBtn').addEventListener('click', () => runAction('postprocess'));
    $('rerunBtn').addEventListener('click', () => runAction('rerun'));
    $('stopBtn').addEventListener('click', stopJob);
    $('openInputBtn').addEventListener('click', () => openFolder('input'));
    $('openFinalBtn').addEventListener('click', () => openFolder('final'));
    $('openSkuBtn').addEventListener('click', () => openFolder('sku'));
    $('settingsBtn').addEventListener('click', () => showSettings(false));
    $('closeSettingsBtn').addEventListener('click', hideSettings);
    $('saveSettingsBtn').addEventListener('click', saveSettings);
    $('openConfigBtn').addEventListener('click', () => openFolder('config'));
    $('search').addEventListener('input', renderRows);
    $('selectAll').addEventListener('change', event => {
      const q = $('search').value.trim().toLowerCase();
      state.skus.filter(item => !q || item.sku.toLowerCase().includes(q)).forEach(item => {
        if (event.currentTarget.checked) selected.add(item.sku);
        else selected.delete(item.sku);
      });
      renderRows();
    });

    refresh().then(refreshJobLoop);
  </script>
</body>
</html>
"""


class JobState:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.process: subprocess.Popen[str] | None = None
        self.lines: list[str] = []
        self.command: list[str] = []
        self.started_at: str | None = None
        self.finished_at: str | None = None
        self.returncode: int | None = None

    def snapshot(self) -> dict:
        with self.lock:
            return {
                "running": self.process is not None and self.process.poll() is None,
                "command": self.command,
                "started_at": self.started_at,
                "finished_at": self.finished_at,
                "returncode": self.returncode,
                "lines": self.lines[-500:],
            }

    def append(self, line: str) -> None:
        line = line.rstrip("\r\n")
        with self.lock:
            self.lines.append(line)
            if len(self.lines) > 1200:
                self.lines = self.lines[-900:]

    def start(self, command: list[str]) -> None:
        with self.lock:
            if self.process is not None and self.process.poll() is None:
                raise RuntimeError("已有任务正在运行")
            self.command = command
            self.lines = [f"$ {' '.join(command)}"]
            self.started_at = datetime.now().isoformat(timespec="seconds")
            self.finished_at = None
            self.returncode = None

        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "utf-8"
        process = subprocess.Popen(
            command,
            cwd=str(ROOT),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            encoding="utf-8",
            errors="replace",
            env=env,
            bufsize=1,
        )
        with self.lock:
            self.process = process

        thread = threading.Thread(target=self._reader, args=(process,), daemon=True)
        thread.start()

    def _reader(self, process: subprocess.Popen[str]) -> None:
        assert process.stdout is not None
        for line in process.stdout:
            self.append(line)
        code = process.wait()
        with self.lock:
            self.returncode = code
            self.finished_at = datetime.now().isoformat(timespec="seconds")
            self.lines.append(f"任务结束，退出码 {code}")

    def stop(self) -> None:
        with self.lock:
            process = self.process
        if process is None or process.poll() is not None:
            return
        process.terminate()
        self.append("已请求停止任务")


JOB = JobState()


def json_response(handler: BaseHTTPRequestHandler, payload: dict, status: int = 200) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    handler.send_response(status)
    handler.send_header("Content-Type", "application/json; charset=utf-8")
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def text_response(handler: BaseHTTPRequestHandler, text: str, content_type: str = "text/html; charset=utf-8") -> None:
    body = text.encode("utf-8")
    handler.send_response(200)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Content-Length", str(len(body)))
    handler.end_headers()
    handler.wfile.write(body)


def file_response(handler: BaseHTTPRequestHandler, path: Path) -> None:
    if not path.exists() or not path.is_file():
        handler.send_error(HTTPStatus.NOT_FOUND)
        return
    suffix = path.suffix.lower()
    content_type = {
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".png": "image/png",
        ".webp": "image/webp",
    }.get(suffix, "application/octet-stream")
    data = path.read_bytes()
    handler.send_response(200)
    handler.send_header("Content-Type", content_type)
    handler.send_header("Cache-Control", "no-store")
    handler.send_header("Content-Length", str(len(data)))
    handler.end_headers()
    handler.wfile.write(data)


def read_json_body(handler: BaseHTTPRequestHandler) -> dict:
    length = int(handler.headers.get("Content-Length") or "0")
    if length <= 0:
        return {}
    raw = handler.rfile.read(length)
    return json.loads(raw.decode("utf-8"))


def default_config() -> dict:
    return {
        "input_dir": str(DEFAULT_WORKSPACE / "01_input_jeans"),
        "raw_dir": str(DEFAULT_WORKSPACE / "02_raw_api_first"),
        "final_dir": str(DEFAULT_WORKSPACE / "03_final_color_sku"),
        "logs_dir": str(DEFAULT_WORKSPACE / "04_logs"),
        "url_map": str(DEFAULT_WORKSPACE / "04_logs" / "imgbb_image_urls.json"),
    }


def normalize_path(value: str | None, fallback: Path) -> Path:
    text = (value or "").strip()
    if not text:
        return fallback
    return Path(os.path.expandvars(text)).expanduser().resolve()


def load_config() -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    config = default_config()
    if CONFIG_FILE.exists():
        try:
            data = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                config.update({key: str(value) for key, value in data.items() if value is not None})
        except json.JSONDecodeError:
            pass
    return config


def save_config(data: dict) -> dict:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    current = load_config()
    for key in ("input_dir", "raw_dir", "final_dir", "logs_dir", "url_map"):
        value = str(data.get(key) or "").strip()
        if value:
            current[key] = str(normalize_path(value, Path(current[key])))

    CONFIG_FILE.write_text(json.dumps(current, ensure_ascii=False, indent=2), encoding="utf-8")

    nano_key = str(data.get("nanobanana_key") or "").strip()
    imgbb_key = str(data.get("imgbb_key") or "").strip()
    if nano_key:
        CONFIG_NANO_KEY_FILE.write_text(nano_key, encoding="utf-8")
    if imgbb_key:
        CONFIG_IMGBB_KEY_FILE.write_text(imgbb_key, encoding="utf-8")

    refresh_runtime_paths()
    ensure_dirs()
    return current


def key_file_has_value(path: Path) -> bool:
    return path.exists() and bool(path.read_text(encoding="utf-8", errors="ignore").strip())


def migrate_legacy_config() -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    if not CONFIG_FILE.exists():
        CONFIG_FILE.write_text(json.dumps(default_config(), ensure_ascii=False, indent=2), encoding="utf-8")

    legacy_nano = ROOT / "nanobanana_api_key.txt"
    legacy_imgbb = ROOT / "imgbb_api_key.txt"
    if not key_file_has_value(CONFIG_NANO_KEY_FILE) and key_file_has_value(legacy_nano):
        CONFIG_NANO_KEY_FILE.write_text(legacy_nano.read_text(encoding="utf-8").strip(), encoding="utf-8")
    if not key_file_has_value(CONFIG_IMGBB_KEY_FILE) and key_file_has_value(legacy_imgbb):
        CONFIG_IMGBB_KEY_FILE.write_text(legacy_imgbb.read_text(encoding="utf-8").strip(), encoding="utf-8")


def refresh_runtime_paths() -> dict:
    global WORKSPACE, INPUT_DIR, RAW_DIR, FINAL_DIR, LOG_DIR, URL_MAP

    config = load_config()
    INPUT_DIR = normalize_path(config.get("input_dir"), DEFAULT_WORKSPACE / "01_input_jeans")
    RAW_DIR = normalize_path(config.get("raw_dir"), DEFAULT_WORKSPACE / "02_raw_api_first")
    FINAL_DIR = normalize_path(config.get("final_dir"), DEFAULT_WORKSPACE / "03_final_color_sku")
    LOG_DIR = normalize_path(config.get("logs_dir"), DEFAULT_WORKSPACE / "04_logs")
    URL_MAP = normalize_path(config.get("url_map"), LOG_DIR / "imgbb_image_urls.json")
    WORKSPACE = INPUT_DIR.parent
    return config


def setup_required() -> bool:
    return not (key_file_has_value(CONFIG_NANO_KEY_FILE) and key_file_has_value(CONFIG_IMGBB_KEY_FILE))


def ensure_dirs() -> None:
    refresh_runtime_paths()
    for path in (INPUT_DIR, RAW_DIR, FINAL_DIR, LOG_DIR):
        path.mkdir(parents=True, exist_ok=True)


def key_exists(name: str) -> bool:
    if name == "nanobanana_api_key.txt":
        return key_file_has_value(CONFIG_NANO_KEY_FILE)
    if name == "imgbb_api_key.txt":
        return key_file_has_value(CONFIG_IMGBB_KEY_FILE)
    return False


def skinny_skus() -> set[str]:
    if not SKINNY_SKUS_FILE.exists():
        return set()
    return {
        line.strip().upper()
        for line in SKINNY_SKUS_FILE.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }


def source_sort_key(path: Path) -> tuple[int, str]:
    name = path.stem.lower()
    if "front" in name or "qian" in name or "zheng" in name:
        return (0, name)
    if "back" in name or "hou" in name:
        return (1, name)
    if "detail" in name or "texture" in name or "xijie" in name:
        return (2, name)
    return (3, name)


def source_files(sku_dir: Path) -> list[Path]:
    files = [
        path
        for path in sku_dir.iterdir()
        if path.is_file()
        and path.suffix.lower() in IMAGE_EXTS
        and any(word in path.stem.lower() for word in ("front", "back", "detail", "texture", "qian", "zheng", "hou", "xijie"))
    ]
    return sorted(files, key=source_sort_key)


def find_by_stem(sku_dir: Path, stem: str) -> Path | None:
    for ext in IMAGE_EXTS:
        path = sku_dir / f"{stem}{ext}"
        if path.exists():
            return path
    return None


def find_raw(sku: str) -> Path | None:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        path = RAW_DIR / f"{sku}{ext}"
        if path.exists():
            return path
    return None


def find_final(sku: str) -> Path | None:
    for ext in (".png", ".jpg", ".jpeg", ".webp"):
        path = FINAL_DIR / f"{sku}{ext}"
        if path.exists():
            return path
    return None


def sku_list() -> list[dict]:
    ensure_dirs()
    skinny = skinny_skus()
    rows = []
    for sku_dir in sorted([path for path in INPUT_DIR.iterdir() if path.is_dir()], key=lambda p: p.name):
        sku = sku_dir.name
        files = source_files(sku_dir)
        missing = []
        for stem in ("front", "back", "detail"):
            if find_by_stem(sku_dir, stem) is None:
                missing.append(stem)
        raw_path = find_raw(sku)
        final_path = find_final(sku)
        rows.append(
            {
                "sku": sku,
                "source_dir": str(sku_dir),
                "source_count": len(files),
                "files": [{"name": path.name, "size": path.stat().st_size} for path in files],
                "missing": missing,
                "raw_exists": raw_path is not None,
                "raw_path": str(raw_path) if raw_path else "",
                "final_exists": final_path is not None,
                "final_path": str(final_path) if final_path else "",
                "skinny": sku.upper() in skinny,
            }
        )
    return rows


def status_payload() -> dict:
    config = refresh_runtime_paths()
    skus = sku_list()
    return {
        "ok": True,
        "setup_required": setup_required(),
        "root": str(ROOT),
        "workspace": str(WORKSPACE),
        "config": {
            "config_dir": str(CONFIG_DIR),
            "config_file": str(CONFIG_FILE),
            "input_dir": str(INPUT_DIR),
            "raw_dir": str(RAW_DIR),
            "final_dir": str(FINAL_DIR),
            "logs_dir": str(LOG_DIR),
            "url_map": str(URL_MAP),
        },
        "keys": {
            "nanobanana": key_exists("nanobanana_api_key.txt"),
            "imgbb": key_exists("imgbb_api_key.txt"),
        },
        "paths": {
            "input": str(INPUT_DIR),
            "raw": str(RAW_DIR),
            "final": str(FINAL_DIR),
            "logs": str(LOG_DIR),
            "url_map": str(URL_MAP),
        },
        "summary": {
            "total": len(skus),
            "raw": sum(1 for item in skus if item["raw_exists"]),
            "final": sum(1 for item in skus if item["final_exists"]),
            "missing": sum(1 for item in skus if item["missing"]),
        },
        "skus": skus,
        "job": JOB.snapshot(),
    }


def python_command() -> str:
    return str(PYTHON_EXE if PYTHON_EXE.exists() else Path(sys.executable))


def build_pipeline_command(body: dict) -> list[str]:
    refresh_runtime_paths()
    action = body.get("action")
    skus = [str(item).strip() for item in body.get("skus") or [] if str(item).strip()]
    resolution = str(body.get("resolution") or "2K")
    command = [
        python_command(),
        str(PIPELINE),
        "--input",
        str(INPUT_DIR),
        "--raw",
        str(RAW_DIR),
        "--final",
        str(FINAL_DIR),
        "--logs",
        str(LOG_DIR),
        "--url-map",
        str(URL_MAP),
        "--api-key-file",
        str(CONFIG_NANO_KEY_FILE),
        "--imgbb-api-key-file",
        str(CONFIG_IMGBB_KEY_FILE),
    ]

    if action == "credits":
        command.append("--check-credits")
    elif action == "dry_run":
        command.append("--dry-run")
    elif action == "generate":
        pass
    elif action == "postprocess":
        command.append("--postprocess-only")
    elif action == "rerun":
        if not skus:
            raise RuntimeError("重跑前请先勾选款号")
        command.append("--overwrite-api")
    else:
        raise RuntimeError(f"未知操作：{action}")

    if skus:
        command.extend(["--sku", ",".join(skus)])
    if action in {"generate", "rerun"}:
        command.extend(["--resolution", resolution])
        if body.get("reupload"):
            command.append("--reupload-images")
    return command


def safe_source_path(sku: str, filename: str) -> Path:
    path = (INPUT_DIR / sku / filename).resolve()
    if INPUT_DIR.resolve() not in path.parents:
        raise RuntimeError("非法路径")
    return path


def safe_kind_path(kind: str, sku: str | None) -> Path:
    if kind == "input":
        return INPUT_DIR
    if kind == "final":
        return FINAL_DIR
    if kind == "logs":
        return LOG_DIR
    if kind == "config":
        return CONFIG_DIR
    if kind == "sku":
        if not sku:
            return INPUT_DIR
        path = (INPUT_DIR / sku).resolve()
        if INPUT_DIR.resolve() not in path.parents:
            raise RuntimeError("非法路径")
        return path
    raise RuntimeError("未知文件夹")


def open_folder_in_explorer(folder: Path) -> None:
    folder = folder.resolve()
    if not folder.exists():
        raise RuntimeError(f"文件夹不存在：{folder}")
    if sys.platform.startswith("win"):
        subprocess.Popen(["explorer.exe", str(folder)])
        return
    webbrowser.open(folder.as_uri())


class AppHandler(BaseHTTPRequestHandler):
    server_version = "VineyWindowsApp/1.0"

    def log_message(self, fmt: str, *args) -> None:
        return

    def do_GET(self) -> None:
        try:
            parsed = urlparse(self.path)
            path = parsed.path
            if path == "/":
                text_response(self, INDEX_HTML)
                return
            if path == "/api/status":
                json_response(self, status_payload())
                return
            if path == "/api/job":
                json_response(self, {"ok": True, "job": JOB.snapshot()})
                return
            if path.startswith("/image/"):
                self.handle_image(path)
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except Exception as exc:
            json_response(self, {"ok": False, "error": str(exc), "trace": traceback.format_exc()}, 500)

    def do_POST(self) -> None:
        try:
            parsed = urlparse(self.path)
            body = read_json_body(self)
            if parsed.path == "/api/run":
                command = build_pipeline_command(body)
                JOB.start(command)
                json_response(self, {"ok": True, "message": "任务已启动", "command": command})
                return
            if parsed.path == "/api/stop":
                JOB.stop()
                json_response(self, {"ok": True, "job": JOB.snapshot()})
                return
            if parsed.path == "/api/open":
                folder = safe_kind_path(str(body.get("kind") or ""), body.get("sku"))
                open_folder_in_explorer(folder)
                json_response(self, {"ok": True, "path": str(folder)})
                return
            if parsed.path == "/api/config":
                config = save_config(body)
                if setup_required():
                    raise RuntimeError("请填写 NanoBananaAPI.ai 和 ImgBB 的 API key")
                json_response(self, {"ok": True, "config": config, "status": status_payload()})
                return
            self.send_error(HTTPStatus.NOT_FOUND)
        except Exception as exc:
            json_response(self, {"ok": False, "error": str(exc), "trace": traceback.format_exc()}, 500)

    def handle_image(self, path: str) -> None:
        parts = [unquote(part) for part in path.split("/") if part]
        if len(parts) < 3:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        _, kind, sku, *rest = parts
        if kind == "source":
            if not rest:
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            file_response(self, safe_source_path(sku, rest[0]))
            return
        if kind == "raw":
            raw = find_raw(sku)
            if raw:
                file_response(self, raw)
                return
        if kind == "final":
            final = find_final(sku)
            if final:
                file_response(self, final)
                return
        self.send_error(HTTPStatus.NOT_FOUND)


def run_server(port: int, open_browser: bool) -> None:
    migrate_legacy_config()
    refresh_runtime_paths()
    ensure_dirs()
    server = None
    actual_port = port
    for candidate in range(port, port + 20):
        try:
            server = ThreadingHTTPServer(("127.0.0.1", candidate), AppHandler)
            actual_port = candidate
            break
        except OSError:
            continue
    if server is None:
        raise SystemExit(f"No available local port from {port} to {port + 19}")

    url = f"http://127.0.0.1:{actual_port}/"
    print(f"Viney Windows Batch is running: {url}")
    print("Close this window to stop the local app.")
    if open_browser:
        threading.Timer(0.7, lambda: webbrowser.open(url)).start()
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="Viney Windows local batch UI.")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()
    run_server(args.port, open_browser=not args.no_browser)


if __name__ == "__main__":
    main()
