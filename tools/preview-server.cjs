// Self-contained interactive REDMI Watch 5 (432x514) web preview server for AIR RW5 v0.2.0.
// Listens on http://127.0.0.1:43150/ (auto-increments port if occupied); zero writes outside workspace.
const http = require('http');
const fs = require('fs');
const path = require('path');

const ROOT = path.resolve(__dirname, '..');
const SRC = path.join(ROOT, 'src');
const START_PORT = Number(process.env.AIR_PREVIEW_PORT || 43150);

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.txt': 'application/json; charset=utf-8',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.ttf': 'font/ttf',
  '.opus': 'audio/ogg; codecs=opus',
};

const HTML = `<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8" />
<title>AIR · REDMI Watch 5 预览</title>
<style>
  @font-face { font-family: airfont; src: url('/common/air-text.ttf'); }
  * { box-sizing: border-box; user-select: none; }
  body {
    margin: 0; min-height: 100vh; background: #0f1724; color: #e2eeff;
    font-family: airfont, system-ui, sans-serif;
    display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 14px; padding: 20px;
  }
  .header { font-size: 15px; color: #9fc5f5; display: flex; gap: 12px; align-items: center; }
  .bezel {
    width: 472px; height: 554px; padding: 20px; border-radius: 46px;
    background: linear-gradient(145deg, #242d3d, #111622);
    box-shadow: 0 24px 60px rgba(0,0,0,0.65), inset 0 0 0 2px rgba(140,196,255,0.22);
  }
  .watch {
    width: 432px; height: 514px; border-radius: 34px; overflow: hidden;
    position: relative; background: #f4f9ff; color: #1f2e42;
    font-family: airfont, sans-serif;
  }
  .art { position: absolute; left: 0; top: 0; width: 432px; height: 243px; background: #000; overflow: hidden; cursor: pointer; }
  .art img.bg { position: absolute; left: 0; top: 0; width: 432px; height: 243px; object-fit: contain; }
  .art img.sp { position: absolute; pointer-events: none; }
  .dlg { position: absolute; left: 0; top: 243px; width: 432px; height: 271px; background: url('/common/ui/dialogue-bg.png') no-repeat center/432px 271px; }
  .sp-row { height: 40px; padding: 0 32px; display: flex; align-items: center; justify-content: space-between; }
  .sp-name { font-size: 19px; font-weight: bold; color: #1c5ba6; }
  .ch-name { font-size: 13px; color: #567aa6; }
  .dlg-scroll { width: 368px; height: 148px; margin: 6px 32px 0; overflow-y: auto; cursor: pointer; }
  .dlg-text { white-space: pre-wrap; line-height: 1.55; color: #1f2e42; }
  .auto-slot { width: 432px; height: 20px; display: flex; justify-content: center; align-items: center; }
  .auto-badge { width: 64px; height: 18px; line-height: 18px; text-align: center; font-size: 12px; font-weight: bold; color: #fff; background: #3a86d6; border-radius: 9px; cursor: pointer; }
  .toolbar { width: 432px; height: 40px; padding: 0 32px; margin-top: 2px; display: flex; justify-content: space-between; align-items: center; }
  .btn-sm { font-size: 14px; color: #1e569b; background: #fff; border: 1px solid #6ea9e6; border-radius: 10px; padding: 6px 12px; cursor: pointer; font-family: airfont, sans-serif; }
  .btn-sm.on { background: #3a86d6; color: #fff; border-color: #286cb8; }
  .title-lower { position: absolute; left: 0; top: 243px; width: 432px; height: 271px; background: url('/common/ui/title-lower-bg.jpg') no-repeat center/432px 271px; padding: 12px 32px 24px; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 10px; }
  .title-btn { width: 240px; height: 32px; background: transparent; border: none; display: flex; align-items: center; justify-content: center; cursor: pointer; }
  .title-btn img { width: 220px; height: 28px; display: block; }
  .panel { position: absolute; inset: 0; background: url('/common/ui/panel-bg.jpg') no-repeat center/432px 514px; padding: 26px 32px 24px; display: flex; flex-direction: column; align-items: center; }
  .ptitle { font-size: 21px; font-weight: bold; color: #1e4b85; margin-bottom: 6px; }
  .divider { width: 368px; height: 1px; background: #bfd8f2; margin-bottom: 8px; }
  .psub { font-size: 13px; color: #537499; margin-bottom: 8px; }
  .list { width: 360px; flex: 1; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; align-items: center; }
  .mbtn { width: 344px; min-height: 36px; display: flex; align-items: center; justify-content: center; background: #fff; border: 2px solid #5a9ce0; border-radius: 10px; font-size: 15px; color: #20497a; cursor: pointer; padding: 5px 12px; text-align: center; }
  .mbtn.pri { background: #3a86d6; border-color: #286cb8; color: #fff; font-weight: bold; }
  .mbtn.mut { background: #eef5fd; border-color: #b7cee6; color: #466282; }
  .dir-card { width: 344px; min-height: 44px; display: flex; align-items: center; justify-content: center; background: rgba(255,255,255,0.92); border: 2px solid #5a9ce0; border-radius: 10px; cursor: pointer; padding: 4px 10px; }
  .dir-card img { width: 220px; height: 32px; display: block; }
  .scenario-list { width: 344px; flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 18px; }
  .scenario-btn { width: 240px; height: 36px; background: transparent; border: none; display: flex; align-items: center; justify-content: center; cursor: pointer; }
  .scenario-btn img { width: 220px; height: 32px; display: block; }
  .pager { width: 360px; height: 42px; display: flex; justify-content: space-between; align-items: center; margin-top: 6px; }
  .pbtn { padding: 7px 14px; font-size: 14px; color: #1f5394; background: #edf5ff; border: 1px solid #79b0ea; border-radius: 8px; cursor: pointer; font-family: airfont, sans-serif; }
  .tabs { width: 368px; display: flex; justify-content: space-between; margin-bottom: 6px; }
  .tab { padding: 4px 8px; font-size: 13px; border-radius: 6px; cursor: pointer; background: #edf4fc; color: #3d5878; }
  .tab.act { background: #3a86d6; color: #fff; }
  .ggrid { width: 364px; flex: 1; display: grid; grid-template-columns: 1fr 1fr; gap: 8px; align-content: start; }
  .gcard { height: 128px; background: #f7fbff; border: 2px solid #9dc2ea; border-radius: 8px; padding: 4px; display: flex; flex-direction: column; align-items: center; cursor: pointer; }
  .gcard img { width: 164px; height: 92px; object-fit: cover; border-radius: 4px; }
  .gcard span { font-size: 12px; color: #2f5178; margin-top: 4px; }
  .choice-bar { width: 360px; height: 54px; background: url('/common/ui/choice-bar.png') no-repeat center/360px 54px; display: flex; align-items: center; justify-content: center; color: #fff; font-size: 18px; font-weight: bold; cursor: pointer; }
  .op-screen { position: absolute; inset: 0; background: #000; display: flex; flex-direction: column; align-items: center; justify-content: center; cursor: pointer; }
  .op-viewport { width: 432px; height: 243px; position: relative; overflow: hidden; background: #000; }
  .op-viewport img { width: 432px; height: 243px; position: absolute; left: 0; top: 0; display: block; }
  .status-bar { font-size: 12px; color: #8fb8eb; }
</style>
</head>
<body>
  <div class="header">
    <span>《AIR》REDMI Watch 5 移植版 (432×514 · v0.2.1)</span>
    <span id="audioBadge">screenState=TITLE | BGM=title-bgm.opus</span>
  </div>
  <div class="bezel"><div class="watch" id="app"></div></div>
  <div class="status-bar" id="infoBar">点击界面交互 · 原版标题按键 / 《夏影》BGM / 抽帧同步 OP / 自动播放 / 文字速度可调</div>
<script type="module">
import { graph } from '/common/graph.js';
import {
  create,
  restore,
  locate,
  advance,
  choose,
  skipChapter,
  previous,
  checkpoint,
  hasAllDreamHeroines,
  isRouteUnlocked,
  routeUnlockHint,
  resolveTitleStage,
} from '/common/engine.js';
import { decodeChunk } from '/common/chunk-codec.js';
import { SCREEN_STATE, resolveScreenState } from '/common/title-music.js';
import { makeOpeningClock } from '/common/opening.js';
import { autoSpeeds, autoWait } from '/common/auto-reader.js';

const PREFIX = 'air_rw5_preview_';
const TEXT_SPEEDS = [0, 18, 35, 60];
const TEXT_SPEED_NAMES = { 0: '即时显示', 18: '快速逐字', 35: '标准逐字', 60: '慢速逐字' };
const ROUTE_ICONS = { Dream: 'dream', Summer: 'summer', Air: 'air', 初空之章: 'hatsukoi' };

let progress = JSON.parse(localStorage.getItem(PREFIX + 'progress') || '{}');
progress.dreamClear = hasAllDreamHeroines(progress);
let settings = Object.assign(
  { sound: true, fontSize: 24, textSpeed: 35, autoSpeed: 1 },
  JSON.parse(localStorage.getItem(PREFIX + 'settings') || '{}')
);
let session = create(graph, progress);
let mode = 'title';
let subOrigin = 'title';
let resumeMode = 'play';
let dirRoute = '';
let dirPage = 0;
let slotRole = 'load';
let slotReturn = 'title';
let slotPage = 0;
let galleryData = null;
let galleryTab = 'misuzu';
let galleryPage = 0;
let cgIndex = 0;
let cgVariant = 0;
let chunkCache = {};
let curFrames = [];
let curFrame = null;
let fullText = '';
let shownText = '';
let typing = false;
let autoEnabled = false;
let typeTimer = null;
let autoTimer = null;
let opClock = null;
let opFromExtra = true;

const bgm = new Audio();
bgm.loop = true;
let curAudioTrack = '';

function saveSettings() {
  localStorage.setItem(PREFIX + 'settings', JSON.stringify(settings));
}

function clearReadingTimers() {
  if (typeTimer) { clearTimeout(typeTimer); typeTimer = null; }
  if (autoTimer) { clearTimeout(autoTimer); autoTimer = null; }
}

function hasAnySave() {
  for (let i = 1; i <= 30; i++) {
    if (localStorage.getItem(PREFIX + 'slot_' + i)) return true;
  }
  return false;
}

function syncAudio() {
  const st = resolveScreenState(mode, subOrigin);
  const badge = document.getElementById('audioBadge');
  let target = '';
  if (st === SCREEN_STATE.OP) {
    target = '/common/opening-bgm.opus';
  } else if (settings.sound && (st === SCREEN_STATE.TITLE || st === SCREEN_STATE.TITLE_SUB)) {
    target = '/common/title-bgm.opus';
  }
  badge.textContent = 'screenState=' + st + ' | BGM=' + (target ? target.split('/').pop() : '(empty/silent)');
  if (!target) {
    if (!bgm.paused) bgm.pause();
    bgm.removeAttribute('src');
    curAudioTrack = '';
    return;
  }
  if (curAudioTrack !== target) {
    curAudioTrack = target;
    bgm.src = target;
    bgm.loop = st !== SCREEN_STATE.OP;
    bgm.currentTime = 0;
    bgm.play().catch(() => {});
  }
}

function titleBg() {
  const st = resolveTitleStage(progress);
  if (st === 3) return '/common/ui/title4a.jpg';
  if (st === 2) return '/common/ui/title3a.jpg';
  if (st === 1) return '/common/ui/title2a.jpg';
  return '/common/ui/title1a.jpg';
}

function resolveTitleStartBtn(p) {
  const st = resolveTitleStage(p);
  if (st === 3) return '/common/ui/btn/selectstory_active.png';
  if (st === 2) return '/common/ui/btn/startair_active.png';
  if (st === 1) return '/common/ui/btn/selectstory_active.png';
  return '/common/ui/btn/newgame_active.png';
}

function formatDateLabel(raw) {
  const m = String(raw || '').match(/\\d+月\\d+日(?:（[^）]+）)?/);
  return m ? m[0] : '';
}

async function getChunk(file) {
  if (chunkCache[file]) return chunkCache[file];
  const r = await fetch('/common/story/' + file);
  const decoded = decodeChunk(await r.json());
  chunkCache[file] = decoded;
  return decoded;
}

function stopOp() {
  if (opClock) { opClock.stop(); opClock = null; }
}

function finishOpening() {
  stopOp();
  if (!opFromExtra) {
    subOrigin = 'game';
    advance(graph, session);
    renderLocation();
  } else {
    mode = 'galleryMenu';
    subOrigin = 'title';
    draw();
  }
}

function startOpening(fromExtra) {
  clearReadingTimers();
  autoEnabled = false;
  opFromExtra = !!fromExtra;
  mode = 'op';
  draw();
  const im = document.getElementById('opImg');
  stopOp();
  const opStartedAt = Date.now();
  opClock = makeOpeningClock(
    (fn, ms) => setTimeout(fn, ms),
    (id) => clearTimeout(id),
    () => (curAudioTrack === '/common/opening-bgm.opus' && !bgm.paused && bgm.currentTime > 0 ? bgm.currentTime * 1000 : Date.now() - opStartedAt),
    (src) => { if (im) im.src = src; },
    () => finishOpening()
  );
  opClock.reset();
  opClock.resume();
}

function scheduleAutoAdvance() {
  if (autoTimer) { clearTimeout(autoTimer); autoTimer = null; }
  if (!autoEnabled || mode !== 'play' || typing) return;
  autoTimer = setTimeout(async () => {
    autoTimer = null;
    if (!autoEnabled || mode !== 'play') return;
    advance(graph, session);
    await renderLocation();
  }, autoWait(settings.autoSpeed, fullText.length));
}

function startTextReveal(text) {
  clearReadingTimers();
  fullText = String(text || '');
  if (!settings.textSpeed || fullText.length === 0) {
    typing = false;
    shownText = fullText;
    updateDialogueText();
    scheduleAutoAdvance();
    return;
  }
  typing = true;
  let idx = 0;
  shownText = '';
  updateDialogueText();
  const step = () => {
    if (mode !== 'play' || !typing) return;
    idx = Math.min(fullText.length, idx + 2);
    shownText = fullText.slice(0, idx);
    updateDialogueText();
    if (idx < fullText.length) {
      typeTimer = setTimeout(step, settings.textSpeed);
    } else {
      typing = false;
      typeTimer = null;
      scheduleAutoAdvance();
    }
  };
  typeTimer = setTimeout(step, settings.textSpeed);
}

function updateDialogueText() {
  const el = document.getElementById('dlgText');
  if (el) el.textContent = shownText;
}

async function renderLocation() {
  clearReadingTimers();
  const loc = locate(graph, session);
  Object.assign(progress, session.progress || {});
  progress.dreamClear = hasAllDreamHeroines(progress);
  localStorage.setItem(PREFIX + 'progress', JSON.stringify(progress));
  if (loc.type === 'op') {
    startOpening(false);
    return;
  }
  if (loc.type === 'choice') {
    autoEnabled = false;
    mode = 'choice';
    curFrame = { options: loc.items };
    draw();
    return;
  }
  if (loc.type === 'end') {
    autoEnabled = false;
    mode = 'end';
    draw();
    return;
  }
  curFrames = await getChunk(loc.file);
  curFrame = Object.assign({ title: loc.title, route: loc.route }, curFrames[loc.index]);
  session.preview = (curFrame.text || '').slice(0, 80);
  mode = 'play';
  draw();
  startTextReveal(curFrame.text || '');
}

function draw() {
  syncAudio();
  const root = document.getElementById('app');
  if (mode === 'title') {
    root.innerHTML =
      '<div class="art"><img class="bg" src="' + titleBg() + '"/></div>' +
      '<div class="title-lower">' +
        '<div class="title-btn" data-act="scenario"><img src="' + resolveTitleStartBtn(progress) + '"/></div>' +
        '<div class="title-btn" data-act="cont"><img src="/common/ui/btn/load_active.png"/></div>' +
        '<div class="title-btn" data-act="galmenu"><img src="/common/ui/btn/gallery_active.png"/></div>' +
        '<div class="title-btn" data-act="cfg"><img src="/common/ui/btn/options_active.png"/></div>' +
      '</div>';
    return;
  }
  if (mode === 'scenario') {
    const rows = graph.routes.map((r, idx) => {
      const unlocked = isRouteUnlocked(progress, r.id);
      const slug = ROUTE_ICONS[r.id] || 'dream';
      return '<div class="scenario-btn" data-scen="' + idx + '" title="' + (unlocked ? r.title : routeUnlockHint(progress, r.id)) + '"><img src="/common/ui/btn/story_' + slug + '_' + (unlocked ? 'active' : 'disabled') + '.png"/></div>';
    }).join('');
    root.innerHTML = '<div class="panel"><div class="ptitle">篇章选择</div><div class="divider"></div>' +
      '<div class="scenario-list">' + rows + '</div>' +
      '<div class="mbtn mut" data-act="title">返回标题</div></div>';
    return;
  }
  if (mode === 'play' && curFrame) {
    const spHtml = (curFrame.art.sprites || []).map(sp =>
      '<img class="sp" src="' + sp.src + '" style="width:' + sp.width + 'px;height:' + sp.height + 'px;left:' + sp.left + 'px;top:' + sp.top + 'px;"/>'
    ).join('');
    root.innerHTML =
      '<div class="art" data-act="adv"><img class="bg" src="' + curFrame.art.background + '"/>' + spHtml + '</div>' +
      '<div class="dlg">' +
        '<div class="sp-row"><span class="sp-name">' + (curFrame.speaker || '') + '</span><span class="ch-name">' + formatDateLabel(curFrame.date) + '</span></div>' +
        '<div class="dlg-scroll" data-act="adv"><div class="dlg-text" id="dlgText" style="font-size:' + settings.fontSize + 'px;">' + shownText.replace(/</g,'&lt;') + '</div></div>' +
        '<div class="auto-slot">' + (autoEnabled ? '<div class="auto-badge" data-act="auto">AUTO</div>' : '') + '</div>' +
        '<div class="toolbar">' +
          '<button class="btn-sm" data-act="prev">上一句</button>' +
          '<button class="btn-sm" data-act="menu">菜单</button>' +
          '<button class="btn-sm" data-act="adv">下一句</button>' +
        '</div>' +
      '</div>';
    return;
  }
  if (mode === 'choice' && curFrame) {
    const btns = curFrame.options.map((o, i) => '<div class="choice-bar" data-pick="' + i + '">' + o.text + '</div>').join('');
    root.innerHTML = '<div class="panel"><div class="ptitle">选择下一步</div><div class="divider"></div><div class="list">' + btns + '</div><div class="pbtn" data-act="menu">打开菜单</div></div>';
    return;
  }
  if (mode === 'menu') {
    root.innerHTML = '<div class="panel"><div class="ptitle">阅读菜单</div><div class="divider"></div><div class="list">' +
      '<div class="mbtn" data-act="save">保存进度</div><div class="mbtn" data-act="load">读取进度</div>' +
      '<div class="mbtn" data-act="skip">下一章 ›</div>' +
      '<div class="mbtn" data-act="auto">自动播放：' + (autoEnabled ? '开启' : '关闭') + '</div>' +
      '<div class="mbtn" data-act="aspeed">自动速度：' + autoSpeeds[settings.autoSpeed] + '</div>' +
      '<div class="mbtn" data-act="tspeed">显示方式：' + (TEXT_SPEED_NAMES[settings.textSpeed] || '标准逐字') + '</div>' +
      '<div class="mbtn" data-act="font">字号：' + settings.fontSize + '</div>' +
      '<div class="mbtn pri" data-act="resume">返回游戏</div><div class="mbtn mut" data-act="title">返回标题</div></div></div>';
    return;
  }
  if (mode === 'directory') {
    const list = !dirRoute
      ? graph.routes.map(r => ({ label: r.title, route: r.id, iconKey: ROUTE_ICONS[r.id] || 'dream', unlocked: isRouteUnlocked(progress, r.id) }))
      : graph.chapters.filter(c => c.route === dirRoute).map(c => ({ label: c.title, node: c.node, unlocked: isRouteUnlocked(progress, dirRoute) }));
    const pages = Math.max(1, Math.ceil(list.length / 4));
    dirPage = Math.max(0, Math.min(pages - 1, dirPage));
    const slice = list.slice(dirPage * 4, dirPage * 4 + 4);
    root.innerHTML = '<div class="panel"><div class="ptitle">' + (dirRoute || '篇章目录') + '</div><div class="divider"></div><div class="psub">第 ' + (dirPage+1) + '/' + pages + ' 页</div>' +
      '<div class="list">' + slice.map((it, idx) =>
        it.iconKey
          ? '<div class="dir-card" data-dir="' + (dirPage*4+idx) + '"><img src="/common/ui/btn/story_' + it.iconKey + '_' + (it.unlocked ? 'active' : 'disabled') + '.png"/></div>'
          : '<div class="mbtn" data-dir="' + (dirPage*4+idx) + '">' + it.label + '</div>'
      ).join('') + '</div>' +
      '<div class="pager"><button class="pbtn" data-act="dprev">‹ 上页</button><button class="pbtn" data-act="dback">返回</button><button class="pbtn" data-act="dnext">下页 ›</button></div></div>';
    return;
  }
  if (mode === 'slots') {
    const start = slotPage * 5;
    let rows = '';
    for (let i = 0; i < 5; i++) {
      const idx = start + i;
      const d = JSON.parse(localStorage.getItem(PREFIX + 'slot_' + (idx + 1)) || 'null');
      rows += '<div class="mbtn" style="flex-direction:column;align-items:flex-start;height:54px;" data-slot="' + idx + '">' +
        '<div style="font-size:14px;font-weight:bold;">槽位 ' + (idx+1) + (d ? ' · ' + (d.title || '') : ' · 空') + '</div>' +
        '<div style="font-size:11px;color:#537499;">' + (d ? (d.preview || '').slice(0,22) : '空') + '</div></div>';
    }
    root.innerHTML = '<div class="panel"><div class="ptitle">' + (slotRole==='save'?'保存进度':'读取进度') + '</div><div class="divider"></div><div class="psub">第 ' + (slotPage+1) + '/6 页</div>' +
      '<div class="list">' + rows + '</div><div class="pager"><button class="pbtn" data-act="sprev">‹ 上页</button><button class="pbtn" data-act="sback">返回</button><button class="pbtn" data-act="snext">下页 ›</button></div></div>';
    return;
  }
  if (mode === 'galleryMenu') {
    root.innerHTML = '<div class="panel"><div class="ptitle">GALLERY</div><div class="divider"></div><div class="list">' +
      '<div class="mbtn" data-act="gal">CG 鉴赏</div>' +
      '<div class="mbtn" data-act="op">OP 动画</div>' +
      '<div class="mbtn" data-act="dir">章节选择</div>' +
      '<div class="mbtn mut" data-act="title">返回标题</div></div></div>';
    return;
  }
  if (mode === 'gallery' && galleryData) {
    const tab = galleryData.tabs.find(t => t.id === galleryTab) || galleryData.tabs[0];
    const groups = tab.groups || [];
    const pages = Math.max(1, Math.ceil(groups.length / 4));
    galleryPage = Math.max(0, Math.min(pages - 1, galleryPage));
    const slice = groups.slice(galleryPage*4, galleryPage*4+4);
    const tabsHtml = galleryData.tabs.map(t => '<span class="tab ' + (t.id===galleryTab?'act':'') + '" data-gtab="' + t.id + '">' + t.title + '</span>').join('');
    root.innerHTML = '<div class="panel"><div class="ptitle">CG 鉴赏</div><div class="divider"></div><div class="tabs">' + tabsHtml + '</div><div class="psub">第 ' + (galleryPage+1) + '/' + pages + ' 页</div>' +
      '<div class="ggrid">' + slice.map((g, i) => '<div class="gcard" data-cg="' + (galleryPage*4+i) + '"><img src="' + g.variants[0] + '"/><span>' + g.key + ' (' + g.variants.length + ')</span></div>').join('') + '</div>' +
      '<div class="pager"><button class="pbtn" data-act="gprev">‹ 上页</button><button class="pbtn" data-act="galmenu">返回</button><button class="pbtn" data-act="gnext">下页 ›</button></div></div>';
    return;
  }
  if (mode === 'cg' && galleryData) {
    const tab = galleryData.tabs.find(t => t.id === galleryTab);
    const g = tab.groups[cgIndex];
    const src = g.variants[cgVariant % g.variants.length];
    root.innerHTML = '<div class="panel" style="background:#0e1726;justify-content:center;"><img src="' + src + '" style="width:432px;height:286px;object-fit:contain;cursor:pointer;" data-act="cgnextv"/>' +
      '<div style="color:#c8e2ff;margin:16px 0;font-size:14px;">' + g.key + ' (' + ((cgVariant % g.variants.length)+1) + '/' + g.variants.length + ')</div>' +
      '<div class="pager"><button class="pbtn" data-act="cgp">‹ 上一组</button><button class="pbtn" data-act="gal">返回</button><button class="pbtn" data-act="cgn">下一组 ›</button></div></div>';
    return;
  }
  if (mode === 'config') {
    root.innerHTML = '<div class="panel"><div class="ptitle">系统设置</div><div class="divider"></div><div class="list">' +
      '<div class="mbtn" data-act="sound">标题音乐：' + (settings.sound?'开启':'关闭') + '</div>' +
      '<div class="mbtn" data-act="font">字号：' + settings.fontSize + ' (点击切换 24/26/28)</div>' +
      '<div class="mbtn" data-act="tspeed">显示方式：' + (TEXT_SPEED_NAMES[settings.textSpeed] || '标准逐字') + '</div>' +
      '<div class="mbtn" data-act="auto">自动播放：' + (autoEnabled ? '开启' : '关闭') + '</div>' +
      '<div class="mbtn" data-act="aspeed">自动速度：' + autoSpeeds[settings.autoSpeed] + '</div>' +
      '<div class="mbtn mut" data-act="title">返回标题</div></div></div>';
    return;
  }
  if (mode === 'op') {
    root.innerHTML = '<div class="op-screen" data-act="opstop"><div class="op-viewport"><img id="opImg" src="/common/opening/00/00.jpg"/></div><div style="color:#8cc4ff;margin-top:24px;font-size:15px;">点击跳过 OP</div></div>';
    return;
  }
  if (mode === 'end') {
    root.innerHTML = '<div class="panel" style="justify-content:center;"><div class="ptitle">篇章完结</div><div class="divider"></div><div class="mbtn pri" data-act="title">返回标题</div></div>';
  }
}

document.getElementById('app').addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act],[data-pick],[data-scen],[data-dir],[data-slot],[data-gtab],[data-cg]');
  if (!el) return;
  if (el.dataset.pick !== undefined) { choose(graph, session, Number(el.dataset.pick)); await renderLocation(); return; }
  if (el.dataset.scen !== undefined) {
    const r = graph.routes[Number(el.dataset.scen)];
    if (!r) return;
    if (!isRouteUnlocked(progress, r.id)) {
      const bar = document.getElementById('infoBar');
      if (bar) bar.textContent = r.title + '：' + routeUnlockHint(progress, r.id);
      return;
    }
    session = create(graph, progress);
    session.node = r.entry || graph.initial;
    session.index = 0;
    session.progression = 'story';
    subOrigin = 'game';
    await renderLocation();
    return;
  }
  if (el.dataset.dir !== undefined) {
    const i = Number(el.dataset.dir);
    if (!dirRoute) {
      const r = graph.routes[i];
      if (!r) return;
      if (!isRouteUnlocked(progress, r.id)) {
        const bar = document.getElementById('infoBar');
        if (bar) bar.textContent = r.title + '：' + routeUnlockHint(progress, r.id);
        return;
      }
      dirRoute = r.id;
      dirPage = 0;
      draw();
    } else {
      if (!isRouteUnlocked(progress, dirRoute)) return;
      const ch = graph.chapters.filter(c => c.route === dirRoute)[i];
      session = create(graph, progress); session.node = ch.node; session.progression = 'chapter'; subOrigin = 'game'; await renderLocation();
    }
    return;
  }
  if (el.dataset.slot !== undefined) {
    const idx = Number(el.dataset.slot);
    if (slotRole === 'save') {
      const p = Object.assign(checkpoint(session), { title: curFrame && curFrame.title || '' });
      localStorage.setItem(PREFIX + 'slot_' + (idx + 1), JSON.stringify(p));
      mode = 'menu'; draw();
    } else {
      const raw = JSON.parse(localStorage.getItem(PREFIX + 'slot_' + (idx + 1)) || 'null');
      if (raw) { session = restore(graph, raw); subOrigin = 'game'; await renderLocation(); }
    }
    return;
  }
  if (el.dataset.gtab) { galleryTab = el.dataset.gtab; galleryPage = 0; draw(); return; }
  if (el.dataset.cg !== undefined) { cgIndex = Number(el.dataset.cg); cgVariant = 0; mode = 'cg'; draw(); return; }

  const act = el.dataset.act;
  if (act === 'scenario') { subOrigin = 'title'; mode = 'scenario'; draw(); }
  else if (act === 'cont') { slotRole = 'load'; slotReturn = 'title'; subOrigin = 'title'; mode = 'slots'; draw(); }
  else if (act === 'dir') { dirRoute = ''; dirPage = 0; subOrigin = 'title'; mode = 'directory'; draw(); }
  else if (act === 'galmenu') { subOrigin = 'title'; mode = 'galleryMenu'; draw(); }
  else if (act === 'gal') {
    if (!galleryData) galleryData = await (await fetch('/common/gallery.txt')).json();
    subOrigin = 'title'; mode = 'gallery'; draw();
  }
  else if (act === 'cfg') { subOrigin = 'title'; mode = 'config'; draw(); }
  else if (act === 'op') { startOpening(true); }
  else if (act === 'opstop') { finishOpening(); }
  else if (act === 'adv') {
    if (typing) {
      typing = false;
      if (typeTimer) { clearTimeout(typeTimer); typeTimer = null; }
      shownText = fullText;
      updateDialogueText();
      scheduleAutoAdvance();
      return;
    }
    advance(graph, session);
    await renderLocation();
  }
  else if (act === 'prev') { autoEnabled = false; previous(graph, session); await renderLocation(); }
  else if (act === 'auto') { autoEnabled = !autoEnabled; draw(); if (mode === 'play') scheduleAutoAdvance(); }
  else if (act === 'aspeed') { settings.autoSpeed = (settings.autoSpeed + 1) % autoSpeeds.length; saveSettings(); draw(); }
  else if (act === 'tspeed') { settings.textSpeed = TEXT_SPEEDS[(TEXT_SPEEDS.indexOf(settings.textSpeed) + 1) % TEXT_SPEEDS.length]; saveSettings(); draw(); }
  else if (act === 'menu') { clearReadingTimers(); resumeMode = mode; subOrigin = 'game'; mode = 'menu'; draw(); }
  else if (act === 'resume') { subOrigin = 'game'; mode = resumeMode; draw(); if (mode === 'play') scheduleAutoAdvance(); }
  else if (act === 'skip') { skipChapter(graph, session); await renderLocation(); }
  else if (act === 'save') { slotRole = 'save'; slotReturn = 'menu'; subOrigin = 'game'; mode = 'slots'; draw(); }
  else if (act === 'load') { slotRole = 'load'; slotReturn = 'menu'; subOrigin = 'game'; mode = 'slots'; draw(); }
  else if (act === 'sback') { mode = slotReturn; subOrigin = slotReturn === 'title' ? 'title' : 'game'; draw(); }
  else if (act === 'sprev') { if (slotPage > 0) { slotPage--; draw(); } }
  else if (act === 'snext') { if (slotPage < 5) { slotPage++; draw(); } }
  else if (act === 'dprev') { if (dirPage > 0) { dirPage--; draw(); } }
  else if (act === 'dnext') { dirPage++; draw(); }
  else if (act === 'dback') { if (dirRoute) { dirRoute=''; dirPage=0; draw(); } else { mode='galleryMenu'; draw(); } }
  else if (act === 'gprev') { if (galleryPage > 0) { galleryPage--; draw(); } }
  else if (act === 'gnext') { galleryPage++; draw(); }
  else if (act === 'cgnextv') { cgVariant++; draw(); }
  else if (act === 'cgp') { if (cgIndex > 0) { cgIndex--; cgVariant=0; draw(); } }
  else if (act === 'cgn') { cgIndex++; cgVariant=0; draw(); }
  else if (act === 'sound') { settings.sound = !settings.sound; saveSettings(); draw(); }
  else if (act === 'font') { const s=[24,26,28]; settings.fontSize=s[(s.indexOf(settings.fontSize)+1)%3]; saveSettings(); draw(); }
  else if (act === 'title') { clearReadingTimers(); autoEnabled = false; stopOp(); mode = 'title'; subOrigin = 'title'; draw(); }
});

draw();
</script>
</body>
</html>`;

function createServer() {
  return http.createServer((req, res) => {
    const urlPath = decodeURIComponent((req.url || '/').split('?')[0]);
    if (urlPath === '/' || urlPath === '/index.html') {
      res.writeHead(200, { 'Content-Type': MIME['.html'] });
      res.end(HTML);
      return;
    }
    const rel = urlPath.replace(/^\/+/, '');
    const full = path.resolve(SRC, rel);
    if (!full.startsWith(SRC + path.sep) || !fs.existsSync(full) || fs.statSync(full).isDirectory()) {
      res.writeHead(404);
      res.end('Not found');
      return;
    }
    const ext = path.extname(full).toLowerCase();
    res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
    fs.createReadStream(full).pipe(res);
  });
}

function tryListen(port) {
  const srv = createServer();
  srv.on('error', (err) => {
    if (err.code === 'EADDRINUSE') {
      tryListen(port + 1);
    } else {
      console.error(err);
      process.exit(1);
    }
  });
  srv.listen(port, '127.0.0.1', () => {
    console.log('PREVIEW_URL http://127.0.0.1:' + port + '/');
  });
}

tryListen(START_PORT);
