'use strict';
const $ = s => document.querySelector(s),
  $$ = s => [...document.querySelectorAll(s)];
const el = id => document.getElementById(id);
const esc = v => String(v ?? '').replace(/[&<>"']/g, c => ({
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
} [c]));
const icons = {
  home: 'e80f',
  hfill: 'ea8a',
  box: 'e7b8',
  bag: 'e719',
  friends: 'e716',
  folder: 'e8b7',
  down: 'e896',
  more: 'e712',
  user: 'e77b',
  add: 'e710',
  personadd: 'e8fa',
  chat: 'e8f2',
  head: 'e95b',
  history: 'e81c',
  refresh: 'e72c',
  search: 'e721',
  back: 'e76b',
  next: 'e76c',
  up: 'e70e',
  drop: 'e70d',
  close: 'e8bb',
  left: 'e72b',
  arrow: 'e72a',
  mini: 'e921',
  max: 'e922',
  restore: 'e923',
  bell: 'ea8f',
  collapse: 'e89f',
  expand: 'e8a0',
  check: 'e73e',
  star: 'e734',
  favorite: 'eb51',
  heart: 'eb52',
  heartOn: 'eb51',
  settings: 'e713',
  list: 'e8fd',
  play: 'e768',
  edit: 'e70f',
  copy: 'e8c8',
  export: 'e72d',
  import: 'e8b5',
  upload: 'e898',
  save: 'e74e',
  rollback: 'e7a7',
  lock: 'e72e',
  warn: 'e7ba',
  info: 'e946',
  eye: 'e7b3',
  hide: 'ed1a',
  drive: 'eda2',
  desktop: 'e7f4',
  game: 'e7fc',
  tag: 'e8ec',
  delete: 'e74d',
  world: 'e774',
  pin: 'e718',
  help: 'e897',
  external: 'e8a7',
  pause: 'e769',
  right: 'e76c',
  task: 'e9f9',
  arrowSort: 'e74b',
  cloud: 'e753',
  clear: 'e711',
  menu: 'e700'
};
const outlines = {
  library: 'M2.5 4.5h2.8v11H2.5zM7.5 4.5h2.8v11H7.5zM12.3 5.2l2.4-.7 3 10.3-2.5.7z',
  filter: 'M3.5 5.5h13M5.5 10h9M7.8 14.5h4.4',
  sort: 'M5.5 16V3.5m-2.2 2.3 2.2-2.3 2.3 2.3M10 8h2.3M10 12h4.5M10 16h7',
  sortReverse: 'M5.5 3.5V16m-2.2-2.4 2.2 2.4 2.3-2.4M10 3.5h7M10 7.5h4.5M10 11.5h2.3',
  grid: 'M5.5 2.8h9a2.7 2.7 0 0 1 2.7 2.7v9a2.7 2.7 0 0 1-2.7 2.7h-9a2.7 2.7 0 0 1-2.7-2.7v-9a2.7 2.7 0 0 1 2.7-2.7M10 3v14M3 10h14',
  chevron: 'M4.5 7.3 10 12.8l5.5-5.5',
  collapse: 'M6 2.5v15M2 2.5h16a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H2A1.5 1.5 0 0 1 .5 16V4A1.5 1.5 0 0 1 2 2.5M16.5 10h-7m3-3-3 3 3 3',
  expand: 'M6 2.5v15M2 2.5h16a1.5 1.5 0 0 1 1.5 1.5v12a1.5 1.5 0 0 1-1.5 1.5H2A1.5 1.5 0 0 1 .5 16V4A1.5 1.5 0 0 1 2 2.5M9.5 10h7m-3-3 3 3-3 3',
  back: 'M13.5 2.5 6 10l7.5 7.5',
  next: 'M6.5 2.5 14 10l-7.5 7.5',
  bell: 'M7.5 16.5a2.5 2.5 0 0 0 5 0M3.5 8a6.5 6.5 0 0 1 13 0v3.5l1.9 3.6q.5 1.2-.8 1.2H2.4q-1.3 0-.8-1.2l1.9-3.6Z',
  search: 'M13.5 13.5l5 5M15 8A7 7 0 1 1 1 8a7 7 0 1 1 14 0'
};
const ic = k => outlines[k] ?
  '<svg width="20" height="20" class="ico outline" viewBox="0 0 20 20" aria-hidden="true"><path d="' + outlines[k] +
  '" stroke="currentColor" stroke-width="1.1" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>' :
  '<i class="ico" aria-hidden="true">&#x' + (icons[k] || icons.info) + ';</i>';
const tip = t => ' data-tip="' + esc(t) + '" aria-label="' + esc(t) + '"';
const data = d => Object.entries(d).map(([k, v]) => ' data-' + k + '="' + esc(v) + '"').join('');
const btn = (a, c, cls = '', d = {}, help = '', off = false) => '<button data-act="' + a + '" class="' + cls + '"' +
  data(d) + (help ? tip(help) : '') + (off ? ' disabled' : '') + '>' + c + '</button>';
const tool = (a, i, t, d = {}, off = false) => btn(a, ic(i), 'tool', d, t, off);
const main = el('main'),
  logo = $('.logo').innerHTML;
const avatar = () => '<span class="avatar">' + (S.avatar ?
  '<img alt="" src="' + esc(S.avatar) + '">' : esc((S.alias || 'W').slice(0, 1).toUpperCase())) + '</span>';
let S = {
    games: [],
    events: [],
    prefs: {}
  },
  route = {
    id: 'home'
  },
  past = [],
  future = [],
  ready = false,
  working = false,
  toastId, tipId, tipNode;
let focused = '',
  sideQuery = '',
  chosen = new Set(),
  uploads = new Set(),
  dialogState = null,
  popupState = '',
  formBusy = false;
const api = () => window.pywebview.api;
let translations = {},
  locale = "zh-CN";
const tr = key => Object.hasOwn(translations, key) ? translations[key] : key;
const quantity = (n, unit) => {
  const one = '1' + unit;
  return n === 1 && Object.hasOwn(translations, one) ? tr(one) : n + tr(unit)
};
const gm = k => S.games.find(g => g.key === k);
const current = () => gm(S.activeKey);
const visibleGames = () => S.games.filter(g => !g.hidden || S.prefs.showHidden);
const sortedRecent = () => visibleGames().sort((a, b) => b.last.localeCompare(a.last));
const historyGames = () => visibleGames().filter(g => g.historyAction).sort((a, b) => b.historySeq - a.historySeq);
const date = (t, clock = false) => {
  const d = new Date(t);
  return t && !isNaN(d) ? d.toLocaleDateString(locale) + (clock ? ' ' + d.toLocaleTimeString(locale, {
    hour12: false
  }) : '') : '—'
};
const ago = t => {
  const n = (Date.now() - new Date(t)) / 86400000;
  if (!t || !isFinite(n)) return tr("尚未打开");
  if (n < 1) return tr("今天");
  if (n < 31) return quantity(Math.floor(n), " 天前");
  if (n < 365) return quantity(Math.floor(n / 30), " 个月前");
  return quantity(Math.floor(n / 365), " 年前")
};

function unit(n) {
  if (n == null) return '—';
  let i = 0;
  while (n >= 1024 && i < 4) {
    n /= 1024;
    i++
  }
  return n.toFixed(i ? 1 : 0) + ' ' + ['B', 'KB', 'MB', 'GB', 'TB'][i]
}

function toast(t, ttl = 3000) {
  clearTimeout(toastId);
  el('toast').textContent = t;
  el('toast').hidden = false;
  toastId = setTimeout(() => el('toast').hidden = true, ttl)
}

function hideTip() {
  clearTimeout(tipId);
  tipNode = null;
  el('tip').hidden = true
}
document.addEventListener('pointerover', e => {
  const n = e.target.closest('[data-tip]');
  if (n === tipNode) return;
  hideTip();
  if (!n || n.disabled) return;
  tipNode = n;
  tipId = setTimeout(() => {
    if (!n.isConnected || !n.matches(':hover')) return;
    const t = el('tip'),
      b = n.getBoundingClientRect();
    t.textContent = n.dataset.tip;
    t.hidden = false;
    const y = b.top < 60 ? b.bottom + 7 : b.top - t.offsetHeight - 8;
    t.style.top = y + 'px';
    t.style.left = Math.max(8, Math.min(innerWidth - t.offsetWidth - 8, (b.left + b.right - t.offsetWidth) /
      2)) + 'px'
  }, 300)
});
document.addEventListener('pointerout', e => {
  if (tipNode && !tipNode.contains(e.relatedTarget)) hideTip()
});
window.addEventListener('blur', hideTip);

function compactRail() {
  return innerWidth < 1065 || !!S.prefs.collapsed
}

function layout(w, compact) {

  const rail = compact ? 83 : Math.max(352, Math.min(400, w * .1 + 208));
  const available = w - rail,
    pad = available / 30 + 8.25,
    area = available - 2 * pad;
  const count = available < 560 ? 2 : available < 760 ? 3 : available < 960 ? 4 : available < 1284 ? 5 : available <
    1640 ? 6 : 7 + Math.floor((available - 1640) / 277);
  const cols = available < 560 ? 2 : available < 760 ? 3 : available < 960 ? 4 : available < 1183 ? 5 : available <
    1379 ? 6 : Math.min(8, 7 + Math.floor((available - 1379) / 197));
  const gridMin = cols <= 3 ? 0 : available < 985 ? 163.2 : 168;
  const gap = Math.max(16, Math.min(24, (area - gridMin * cols) / (cols - 1)));
  const sq = available < 776 ? 163.2 + (available - 776) * .105 :
    available < 968 ? 163.2 : available < 1296 ? 163.2 + (available - 968) * .065 :
    available < 1358 ? 184.52 + (available - 1296) * .15 : 193.8 + (available - 1358) * .025;
  const resume = Math.min(sq, (area + 16) / count - 16);
  const promo = Math.round(available < 776 ? Math.min(area, 432 + (available - 776) * .266) : sq * 3 + 31.65);
  const wide = Math.round((area + 16) / (area < 900 ? 2.35 : area < 1190 ? 3.35 : 4.4) - 16);
  return {
    count,
    cols,
    pixels: {
      left: pad,
      resume,
      promo,
      wide,
      gap,
      available
    }
  }
}

function resize() {
  const compact = compactRail(),
    body = document.body;
  const changed = compact !== body.classList.contains('collapsed');
  body.classList.toggle('collapsed', compact);
  body.classList.toggle('automatic', innerWidth < 1065);
  const {
    count,
    cols,
    pixels
  } = layout(innerWidth, compact);
  body.classList.toggle('underCard', pixels.available < 968);
  body.classList.toggle('tight', pixels.available < 776);
  body.style.setProperty('--cap', count);
  body.style.setProperty('--cols', cols);
  for (const [k, v] of Object.entries(pixels)) body.style.setProperty('--' + k, v + 'px');
  if (changed) {
    $$('#side .navlink,#side .sideaction,#side .sideitem').forEach(n => {
      if (compact) {
        n.dataset.tip = n.querySelector('.sidecaption .truncate,.sidecaption:not(.grow)')?.textContent || '';
        n.setAttribute('aria-label', n.dataset.tip)
      } else {
        delete n.dataset.tip;
        n.removeAttribute('aria-label')
      }
    })
  }
}

function prefs() {
  document.body.classList.toggle('reduced', S.prefs.motion === 'off' || (S.prefs.motion !== 'on' && matchMedia(
    '(prefers-reduced-motion:reduce)').matches));
  resize();
}
let resizeEnd;
window.addEventListener('resize', () => {
  clearTimeout(resizeEnd);
  document.body.classList.add('resizing');
  resize();
  hideTip();
  resizeEnd = setTimeout(() => document.body.classList.remove('resizing'), 110);
  if (popupState) placePopup()
});
window.syncFrame = max => {
  S.maximized = max;
  let n = $('#caption [data-act=maximize]');
  if (n) {
    n.innerHTML = ic(max ? 'restore' : 'max');
    n.dataset.tip = max ? tr("还原") : tr("最大化")
  }
};

function frame() {
  el('edges').hidden = !!S.maximized;
  const search = tr("搜索游戏、存档等");
  el('query').placeholder = search;
  el('query').setAttribute("aria-label", search);
  $('.logo').setAttribute("aria-label", tr("Xbox Save Transfer 主页"));
  el('clearquery').setAttribute("aria-label", tr("清除筛选条件"));
  $$('#start .tool').forEach(n => n.remove());
  el('start').insertAdjacentHTML('beforeend', tool('collapse', S.prefs.collapsed ? 'expand' : 'collapse', S.prefs
      .collapsed ? tr("展开") : tr("收起")) +
    tool('back', 'back', tr("后退"), {}, !past.length) + tool('forward', 'next', tr("前进"), {}, !future.length));
  el('end').innerHTML = tool('notify', 'bell', tr("通知")) + btn('profile', avatar(), 'tool', {}, tr("个人资料和设置")) +
    '<div class="sep"></div><div id="caption">' +
    btn('minimize', ic('mini'), '', {}, tr("最小化")) + btn('maximize', ic(S.maximized ? 'restore' : 'max'), '', {}, S
      .maximized ? tr("还原") : tr("最大化")) + btn('close', ic('close'), '', {}, tr("关闭")) + '</div>';
  badge()
}

function shell() {
  frame();
  prefs();
  const nav = [
    ['home', tr("主页"), route.id === 'home' ? 'hfill' : 'home'],
    ['library', tr("库"), 'library'],
    ['backups', tr("备份"), 'box'],
    ['tools', tr("存档工具"), 'bag']
  ];
  el('side').innerHTML = '<div class="surface" id="nav">' + nav.map(([id, t, i]) => btn('nav', ic(i) +
      '<span class="sidecaption">' + t + '</span>', 'navlink' + (id === route.id ? ' active' : ''), {
        page: id
      }, compactRail() ? t : '')).join('') +
    '</div><div class="surface" id="friends"><div class="sidehead">' + ic('friends') +
    "<strong class=\"sidecaption\">" + esc(tr("历史记录")) + "</strong><span class=\"grow\"></span>" +
    tool('add', 'personadd', tr("添加游戏信息")) + tool('history', 'chat', tr("操作记录")) + tool('connect', 'refresh', tr(
      "刷新游戏库")) + '</div><label class="search">' + ic('search') +
    "<input id=\"sidequery\" autocomplete=\"off\" placeholder=\"" + esc(tr("搜索游戏或备份")) + "\" value=\"" + esc(
      sideQuery) + '"></label><div id="sideItems"></div></div>' +
    '<div class="surface" id="queue">' + btn('nav', ic('down') + "<span class=\"sidecaption\">" + esc(tr("队列")) +
      "</span>", 'sideaction' + (route.id === 'queue' ? ' active' : ''), {
        page: 'queue'
      }, compactRail() ? tr("队列") : '') + '</div>';
  el('sidequery').oninput = e => {
    sideQuery = e.target.value;
    sideItems()
  };
  sideItems();
}

function sideItems() {
  const list = sideQuery.trim() ? visibleGames().filter(g => findGame(g, sideQuery)) : historyGames();
  el('sideItems').innerHTML = list.map(g => btn('game', '<span class="avatar">' + art(g) +
    '</span><span class="grow sidecaption"><span class="truncate">' + esc(g.name) +
    '</span><small class="truncate">' + esc(historyLabel(g, true)) + '</small></span>', 'sideitem', {
      key: g.key
    }, compactRail() ? g.name : '')).join('');
  hydrate(el('sideItems'))
}
const findGame = (g, q) => (g.name + ' ' + g.id + ' ' + g.publisher + ' ' + g.genre).toLowerCase().includes(q.trim()
  .toLowerCase());
const cache = new Map(),
  requests = [],
  artMiss = new Set(),
  artReported = new Set();
let fetching = 0,
  artTimer;

function missingArt(n, id) {
  if (!n.isConnected || !gm(id)) return;
  n.innerHTML = '<span class="letter">' + esc(gm(id).name.slice(0, 2)) + '</span>';
  if (artReported.has(id)) return;
  artMiss.add(id);
  clearTimeout(artTimer);
  artTimer = setTimeout(reportArt, 1200)
}
async function reportArt() {
  if (!artMiss.size) return;
  if (working || fetching || requests.length) {
    artTimer = setTimeout(reportArt, 900);
    return
  }
  let keys = [...artMiss].filter(k => gm(k));
  artMiss.clear();
  keys.forEach(k => artReported.add(k));
  if (keys.length) await run('artMiss', {
    keys
  })
}

function art(g, role = 'tile') {
  if (!g) return '<div class="art"></div>';
  return '<div class="art" data-art="' + g.key + '" data-role="' + role + '"><span class="placeholder"></span></div>'
}

function hydrate(root = document) {
  root.querySelectorAll('.art[data-art]:not([data-request])').forEach(n => {
    n.dataset.request = '1';
    observer.observe(n)
  })
}
const observer = new IntersectionObserver(entries => {
  for (let row of entries)
    if (row.isIntersecting) {
      observer.unobserve(row.target);
      if (S.env === 'xbox') requests.push(row.target)
    }
  pump()
}, {
  rootMargin: '240px'
});
async function pump() {
  while (fetching < 5 && requests.length) {
    const n = requests.shift();
    if (!n.isConnected) continue;
    fetching++;
    const id = n.dataset.art,
      role = n.dataset.role,
      k = id + role;
    try {
      if (!cache.has(k)) {
        if (cache.size > 230) cache.delete(cache.keys().next().value);
        cache.set(k, api().cover(id, role))
      }
      const url = await cache.get(k);
      if (!n.isConnected) continue;
      if (url && url.startsWith('data:image/')) {
        const image = new Image();
        image.alt = '';
        image.onload = () => {
          n.classList.add('loaded');
          if (n.parentElement?.classList.contains('heroimg')) tint(n, image)
        };
        image.onerror = () => missingArt(n, id);
        image.src = url;
        n.append(image)
      } else missingArt(n, id)
    } catch {
      cache.delete(k);
      missingArt(n, id)
    } finally {
      fetching--;
      queueMicrotask(pump)
    }
  }
}

function ribbon(markup, count, dots = false, shelf = '') {
  const arrows = btn('slide', ic('back'), 'arrow prev', {
    dir: -1
  }, tr("上一页")) + btn('slide', ic('next'), 'arrow next', {
    dir: 1
  }, tr("下一页"));
  return '<div class="ribbon"' + (shelf ? data({shelf}) : '') + '><div class="track">' + markup + '</div>' + arrows + '</div>' + (dots ?
    '<div class="dots"></div>' : '')
}

function stops(t) {
  const max = Math.max(0, t.scrollWidth - t.clientWidth);
  if (max < 2 || t.children.length < 2) return [0];
  const gap = parseFloat(getComputedStyle(t).columnGap) || 0;
  const step = parseFloat(getComputedStyle(t.firstElementChild).width) + gap;
  if (!step) return [0];
  const visible = Math.max(1, Math.floor((t.parentElement.clientWidth + gap + 1) / step));
  const overlap = t.parentElement.dataset.shelf ? 1 : 0;
  const stride = Math.max(1, visible - overlap) * step;
  const positions = [0];
  for (let x = stride; x < max - 2; x += stride) positions.push(Math.round(x));
  positions.push(max);
  return positions
}

function stopTrack(t) {
  cancelAnimationFrame(t.tick);
  t.glide = null
}

function rollTrack(t, amount) {
  const max = t.scrollWidth - t.clientWidth;
  const clamp = x => Math.min(max, Math.max(0, x));
  if (document.body.classList.contains('reduced')) {
    stopTrack(t);
    t.scrollTo({left: clamp(t.scrollLeft + amount), behavior: 'instant'});
    return
  }
  const now = performance.now(), dir = Math.sign(amount);
  let g = t.glide;
  if (!g || g.dir !== dir || Math.abs(t.scrollLeft - g.x) > 1) {
    stopTrack(t);
    g = t.glide = {x: t.scrollLeft, goal: t.scrollLeft, speed: 0, gain: 1, dir, at: now, last: -Infinity};
    t.tick = requestAnimationFrame(frame)
  }
  const gap = now - g.last;
  g.last = now;
  const fine = Math.abs(amount) < 40;
  g.gain = fine || gap >= 160 ? 1 : Math.min(1.75, g.gain + .32 * (1 - gap / 160));
  g.rate = fine ? .048 : .027;
  g.goal = clamp(g.goal + amount * g.gain);

  function frame(ms) {
    if (!t.isConnected || t.glide !== g) return;
    const dt = Math.max(0, ms - g.at);
    g.at += dt;
    g.goal = Math.min(g.goal, Math.max(0, t.scrollWidth - t.clientWidth));
    const offset = g.x - g.goal, decay = Math.exp(-g.rate * dt);
    const slope = g.speed + g.rate * offset;
    g.x = g.goal + (offset + slope * dt) * decay;
    g.speed = (g.speed - g.rate * slope * dt) * decay;
    const done = (g.goal - g.x) * g.dir <= .25 || document.body.classList.contains('reduced');
    t.scrollTo({left: done ? g.goal : g.x, behavior: 'instant'});
    if (done) t.glide = null;
    else t.tick = requestAnimationFrame(frame)
  }
}

function swipeTrack(t) {
  let drag = null, suppress = false;
  const limit = () => t.scrollWidth - t.clientWidth;
  t.addEventListener('wheel', e => {
    if (e.ctrlKey || e.metaKey || drag || limit() < 2) return;
    const unit = e.deltaMode === 1 ? 20 : e.deltaMode === 2 ? t.clientWidth : 1;
    const amount = Math.abs(e.deltaX) > Math.abs(e.deltaY) ? e.deltaX : e.deltaY;
    if (!amount) return;
    if (amount < 0 ? t.scrollLeft <= 1 : t.scrollLeft >= limit() - 1) {
      if (t.glide && Math.sign(amount) !== t.glide.dir) stopTrack(t);
      return
    }
    e.preventDefault();
    rollTrack(t, amount * unit);
    hideTip()
  }, {passive: false});
  t.ondragstart = e => e.preventDefault();
  t.onpointerdown = e => {
    suppress = false;
    if (e.button || !e.isPrimary || limit() < 2) return;
    stopTrack(t);
    drag = {id: e.pointerId, x: e.clientX, y: e.clientY, left: t.scrollLeft}
  };
  t.onpointermove = e => {
    if (drag?.id !== e.pointerId) return;
    if (!e.buttons) return finish();
    const dx = e.clientX - drag.x;
    if (!suppress) {
      if (Math.abs(dx) < 6 || Math.abs(dx) < Math.abs(e.clientY - drag.y)) return;
      t.setPointerCapture(e.pointerId);
      t.classList.add('dragging');
      suppress = true;
      hideTip()
    }
    t.scrollTo({left: drag.left - dx, behavior: 'instant'})
  };
  function finish() {
    t.classList.remove('dragging');
    drag = null
  }
  t.onpointerup = t.onlostpointercapture = t.onpointercancel = finish;
  t.addEventListener('click', e => {
    if (suppress && e.detail !== 0) {
      e.preventDefault();
      e.stopPropagation()
    }
    suppress = false
  }, true)
}

function nearest(t, positions) {
  return positions.reduce((best, x, i) => Math.abs(x - t.scrollLeft) < Math.abs(positions[best] - t.scrollLeft) ?
    i : best, 0)
}

function stepTrack(t, dir) {
  const positions = stops(t);
  const goal = dir > 0 ? positions.find(x => x > t.scrollLeft + 1) :
    positions.slice().reverse().find(x => x < t.scrollLeft - 1);
  if (goal !== undefined) slide(t, goal)
}

function setupTracks() {
  $$('.track').forEach(t => {
    const host = t.parentNode,
      dots = host.nextElementSibling?.classList.contains('dots') ? host.nextElementSibling : null;

    function update() {
      const max = t.scrollWidth - t.clientWidth;
      host.querySelector('.prev').hidden = t.scrollLeft < 2;
      host.querySelector('.next').hidden = t.scrollLeft > max - 2;
      if (dots) {
        const positions = stops(t),
          current = nearest(t, positions),
          signature = positions.join('|');
        dots.classList.toggle('single', !!host.dataset.shelf && positions.length === 1);
        if (dots.dataset.stops !== signature) {
          dots.dataset.stops = signature;
          dots.innerHTML = positions.map((pos, i) => btn('dot', '', '', {
            pos
          }, tr("第 ") + (i + 1) + tr(" 页"))).join('')
        }
        Array.from(dots.children).forEach((n, i) => n.classList.toggle('active', i === current))
      }
    }
    if (host.dataset.shelf) swipeTrack(t);
    t.onscroll = update;
    update();
    let ro = new ResizeObserver(() => {
      if (t.isConnected) update();
      else ro.disconnect()
    });
    ro.observe(t)
  })
}

function carouselProgress(x) {
  let lo = 0,
    hi = 1;
  for (let n = 0; n < 16; n++) {
    const t = (lo + hi) / 2;
    const time = 3 * .38 * t * (1 - t) ** 2 + 3 * .01 * t * t * (1 - t) + t * t * t;
    if (time < x) lo = t;
    else hi = t
  }
  return hi * hi * (3 - 2 * hi)
}

function slide(t, target) {
  const first = t.scrollLeft,
    delta = Math.max(0, Math.min(t.scrollWidth - t.clientWidth, target)) - first,
    at = performance.now() + 40;
  stopTrack(t);

  function tick(ms) {
    if (!t.isConnected) return;
    const f = Math.max(0, Math.min(1, (ms - at) / 590));
    t.scrollTo({
      left: first + delta * carouselProgress(f),
      behavior: 'instant'
    });
    if (f < 1) t.tick = requestAnimationFrame(tick)
  }
  if (document.body.classList.contains('reduced')) t.scrollTo({
    left: target,
    behavior: 'instant'
  });
  else t.tick = requestAnimationFrame(tick)
}

function historyLabel(g, last = false) {
  const labels = {
    delete: [tr("已删除云存档"), tr("上次删除云存档")],
    clear: [tr("已清空云存档"), tr("上次清空云存档")],
    create: [tr("已创建容器"), tr("上次创建容器")],
    drop: [tr("已删除容器"), tr("上次删除容器")],
    undo: [tr("已撤销删除"), tr("上次撤销删除")],
    download: [tr("已下载"), tr("上次下载")],
    save: [tr("已保存"), tr("上次保存")],
    backup: [tr("已备份"), tr("上次备份")],
    upload: [tr("已上传"), tr("上次上传")],
    restore: [tr("已恢复"), tr("上次恢复")],
    export: [tr("已导出"), tr("上次导出")],
    import: [tr("已导入"), tr("上次导入")],
    place: [tr("已放入文件"), tr("上次放入文件")],
    replace: [tr("已替换文件"), tr("上次替换文件")],
    reset: [tr("已还原文件"), tr("上次还原文件")],
    check: [tr("已核对"), tr("上次核对")]
  };
  const label = labels[g.historyAction];
  return label ? label[Number(last)] + ' · ' + ago(g.historyAt) : gameSource(g)
}

function emptyTile(type, label, icon, action = '') {
  const content = '<span class="tileGlyph"><span class="tilePrompt">' + ic(icon) +
    '<strong>' + esc(label) + '</strong></span></span>';
  return action ? btn(action, content, type + ' emptyTile', {}, label) :
    '<div class="' + type + ' emptyTile">' + content + '</div>'
}

function historyRow() {
  const games = historyGames();
  const cards = games.map(g => btn('game', art(g, 'hero') + '<div class="wideText"><div class="truncate">' +
    esc(g.name) + '</div><small class="truncate">' + esc(historyLabel(g)) + '</small></div>', 'wideCard', {
      key: g.key
    })).join('');
  return ribbon(cards || emptyTile('wideCard', tr("暂无"), 'history'), games.length, false, 'history')
}

function resumeRow(games) {
  if (!games.length) return emptyTile('resumeCard', S.acquired ? tr("重新获取") : tr("现在获取"),
    'cloud', 'connect');
  return games.map(g => btn('downloadOnly', art(g) + '<div class="cardText"><strong class="truncate">' +
    esc(g.name) + '</strong><small class="truncate" data-cloud-only="1" data-count-key="' + g.key + '">' + esc(cloudLabel(g)) + '</small></div>',
    'resumeCard', {key: g.key}, g.name + ' · ' + tr("选择存档"))).join('')
}

function homePage() {
  const byKey = new Map(visibleGames().map(g => [g.key, g]));
  const acquired = (S.acquiredKeys || []).map(k => byKey.get(k)).filter(Boolean);
  const local = visibleGames().filter(g => g.operationUid).sort((a, b) =>
    b.operationAt.localeCompare(a.operationAt) || b.operationUid.localeCompare(a.operationUid));
  const operations = local.map(g => btn('operate', art(g, 'hero') + '<div class="cardText">' +
    '<strong class="truncate">' + esc(g.name) + '</strong><small class="truncate">' +
    esc(g.publisher || g.devices.join(' · ')) + '</small></div>', 'promocard', {
      key: g.key, uid: g.operationUid
    })).join('');
  return '<section class="page home"><h1>' + esc(tr("已获取")) + '</h1>' +
    ribbon(resumeRow(acquired), acquired.length, false, 'acquired') +
    '<h2 class="block">' + esc(tr("操作")) + '</h2>' +
    ribbon(operations || emptyTile('promocard', tr("等待下载至本地"), 'down'), local.length, true, 'operations') +
    '<div id="updateHost">' + updateBanner() + '</div>' +
    '<h2 class="block">' + esc(tr("历史记录")) + '</h2>' + historyRow() + '</section>'
}

function render(scroll = 0) {
  const offsets = new Map($$('[data-shelf] .track').map(t =>
    [t.parentElement.dataset.shelf, t.scrollLeft]));
  shell();
  main.classList.toggle('onGame', route.id === 'game');
  main.innerHTML = route.id === 'home' ? homePage() : pageFor(route);
  hydrate(main);
  setupTracks();
  for (const track of $$('[data-shelf] .track')) {
    const offset = offsets.get(track.parentElement.dataset.shelf);
    if (offset) track.scrollTo({left: offset, behavior: 'instant'})
  }
  main.scrollTop = scroll
}

function closePopup() {
  popupState = '';
  el('popup').replaceChildren();
  $$('.popactive').forEach(n => n.classList.remove('popactive'));
  hideTip()
}

function closeModal() {
  dialogState = null;
  el('modal').replaceChildren();
  hideTip()
}
const chosenByRound = new Map();

function acceptState(next) {
  if (!next) return;
  if (S.env !== next.env || S.user !== next.user) chosenByRound.clear();
  if (next.round?.token !== S.round?.token || next.activeKey !== S.activeKey) {
    if (next.activeKey === S.activeKey) chosenByRound.delete(S.round?.token);
    chosen = chosenByRound.get(next.round?.token) || new Set();
    if (next.round?.token) chosenByRound.set(next.round?.token, chosen)
  }
  if (next.round?.active?.uid !== S.round?.active?.uid) uploads.clear();

  const saved = next.games.find(g => g.key === next.activeKey);
  if (saved?.backups && !gm(saved.key)?.backups) {
    for (const role of ['tile', 'hero', 'poster']) cache.delete(saved.key + role)
  }
  S = next;
  for (const s of S.round?.current?.slots || []) chosen.delete(s.id)
}
async function run(op, args = {}) {
  if (working) {
    toast(tr("请等待当前任务完成"));
    return
  }
  working = true;
  const signal = setTimeout(() => busyPanel(op), 440);
  try {
    let output = await api().run(op, {
      game: S.activeKey,
      batch: S.round?.active?.uid,
      ...args
    });
    if (output.strings) translations = output.strings;
    if (output.state?.languages) {
      try {
        locale = Intl.getCanonicalLocales(output.state.languages.locale)[0] || 'zh-CN'
      } catch {
        locale = 'zh-CN'
      }
      document.documentElement.lang = locale
    }
    acceptState(output.state);
    if (output.displayFault) {
      showError({
        ...output.displayFault,
        message: tr(output.displayFault.message)
      });
      return
    }
    if (output.notice) {
      badge();
      if (output.ok && S.prefs.notifications !== false) toast(output.notice.title + '　' + output.notice.body,
        3800);
      if (popupState === 'notify') el('popup').innerHTML = inbox()
    }
    if (!output.ok) {
      showError({
        ...output.error,
        seq: output.notice?.seq
      });
      return
    }
    return output
  } catch (e) {
    showError({
      message: tr("本地服务未响应"),
      detail: String(e)
    })
  } finally {
    clearTimeout(signal);
    endBusy();
    working = false
  }
}

function showError(e) {
  errorPanel(e)
}
async function start() {
  if (ready || !window.pywebview?.api) return;
  ready = true;
  el('search').querySelector('[data-icon]').outerHTML = ic('search');
  if (!await run('state')) return;
  render();
  checkUpdates();
  if (S.env === 'xbox' && !S.verified && S.prefs.autoConnect !== false) {
    await run('profile', {startup: true});
    render()
  }
}
window.addEventListener('pywebviewready', start);
if (window.pywebview?.api) start();
