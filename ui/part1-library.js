let libTab = 'all',
  subTab = 'all',
  filters = {},
  recentPlatform = 'all',
  orderReverse = false;
const tabSet = (items, selected, action, cls = 'tabs', more = '') => '<div class="' + cls + '">' + items.map(([key,
  label
]) => btn(action, esc(label), 'tab' + (selected === key ? ' active' : ''), {
  id: key
})).join('') + more + '</div>';
const circle = (items, selected, action, more = btn('add', ic('add'), 'add', {}, tr("添加游戏信息"))) =>
  '<div class="circlebar">' + tabSet(items, selected, action) + more + '</div>';
const blank = (title, body, buttons = '', icon = 'box') => '<div class="blank"><span class="bigicon">' + ic(icon) +
  '</span><strong>' + esc(title) + '</strong><p>' + esc(body) + '</p><div class="row">' + buttons + '</div></div>';
const orderLabels = () => ({
  name: tr("按字母顺序"),
  time: tr("上次玩的时间"),
  size: tr("备份数量"),
  backupDate: tr("备份日期"),
  downloadDate: tr("下载日期"),
  uploadDate: tr("上传日期"),
  release: tr("发布日期"),
  added: tr("最近添加")
});
const gameSource = g => g.ready ? g.devices.includes('XboxSeries') ? 'Xbox Series X|S' : g.devices.includes(
  'XboxOne') ? 'Xbox One' : tr("Xbox 网络") : g.devices.join(' · ') || tr("元数据待补全");
const cloudLabel = g => g.cloudMissing ? tr("未找到云存档") : g.cloudCount != null ? tr("云存档：") + g.cloudCount :
  !g.ready ? tr("缺少 ") + g.missing : g.cloudError ? tr("云存档查询失败") : tr("云存档待查询");
const gameSubtitle = g => g.cloudCount === 0 && !g.backups ? tr("无存档") :
  cloudLabel(g) + ' · ' + tr("本地备份：") + g.backups;
const gameCounts = g => '<small class="saveCounts" data-count-key="' + g.key + '">' +
  esc(gameSubtitle(g)) + '</small>';

function gridCard(g, action, source, description, params = {}) {
  return btn(action, art(g) + '<div class="meta"><div class="source truncate">' + esc(source) +
    '</div><strong>' + esc(g.name) + '</strong>' + description +
    '</div>', 'gameCard', {key: g.key, ...params})
}

function gameCard(g) {
  return gridCard(g, 'game', gameSource(g), gameCounts(g))
}

let catalogJob = 0;
async function countCloudSaves() {
  const job = ++catalogJob, request = S.acquired;
  if (!request || !api().catalog || !S.verified) return;
  const pending = S.acquiredKeys.filter(k => gm(k)?.ready);
  const active = () => job === catalogJob && request === S.acquired && S.verified;
  const errors = {};
  async function worker() {
    while (pending.length && active()) {
      const key = pending.shift();
      let result;
      try {
        result = await api().catalog(key, request)
      } catch {
        result = {cloudCount: null, cloudError: 'catalog'}
      }
      if (!result || !active()) return;
      const game = gm(key);
      if (!game || (game.cloudChecked && game.cloudChecked > result.cloudChecked)) continue;
      Object.assign(game, result);
      if (game.cloudError) errors[key] = game.cloudError;
      updateCounts(game)
    }
  }
  await Promise.all([worker(), worker()]);
  if (Object.keys(errors).length && active()) {
    while (working && active()) await new Promise(done => setTimeout(done, 200));
    if (active()) await run('countReport', {request, errors})
  }
}

function updateCounts(g) {

  if (S.prefs.hideNoSaves && (route.id === 'library' || route.id === 'search') && !popupState) {
    render(main.scrollTop);
    return
  }
  for (const el of $$('[data-count-key="' + g.key + '"]')) {
    const text = el.dataset.cloudOnly ? cloudLabel(g) : gameSubtitle(g);
    el.textContent = text;
    if (el.dataset.tip) el.dataset.tip = text
  }
}
const hideEmpty = g => !S.prefs.hideNoSaves || (!g.cloudMissing && g.cloudCount !== 0) || g.backups > 0;
function hideEmptyButton() {
  const title = tr("隐藏无存档的游戏");
  return '<span class="grow"></span><button class="pill hideEmpty' + (S.prefs.hideNoSaves ? ' selected' : '') +
    '" data-act="hideEmpty" aria-pressed="' + !!S.prefs.hideNoSaves + '"' + tip(title) + '>' +
    ic(S.prefs.hideNoSaves ? 'check' : 'eye') + '<span>' + esc(title) + '</span></button>'
}

function listRow(g) {
  return btn('game', '<div class="row">' + art(g) + '<span class="grow"><strong class="truncate">' + esc(g.name) +
    '</strong><small class="truncate">' + esc(gameSource(g)) + '</small></span></div><span class="truncate">' +
    esc(g.publisher || '—') + '</span><span>' + ago(g.last) + '</span><span>' + gameCounts(g) +
    '</span><span class="play">' + ic('play') + '</span>', 'listrow', {
      key: g.key
    })
}

function gameRows(games, forceGrid = false) {
  if (!games.length) return blank(tr("未找到游戏"), tr("检查搜索词、筛选条件或当前账号。"), btn('clearFilters', tr("清除筛选条件"), 'neutral'),
    'search');
  if (S.prefs.view === 'list' && !forceGrid) return "<div class=\"cols\"><span>" + esc(tr("标题")) + "</span><span>" +
    esc(tr("发行商")) + "</span><span>" + esc(tr("上次游玩")) + "</span><span>" + esc(tr("存档")) +
    "</span><span></span></div>" + games.map(listRow).join('');
  return '<div class="gamegrid">' + games.map(gameCard).join('') + '</div>'
}
const menuEntry = (action, label, d = {}, right = '', icon = '', off = false, cls = '') => btn(action, (icon ? ic(
  icon) : '') + '<span class="grow">' + esc(label) + '</span>' + right, 'menuitem ' + cls, d, '', off);
const hr = '<div class="menuline"></div>';
let popupAnchor = null;

function popup(node, content, type = '', align = 'left', point = null) {
  if (popupState === type && !point) {
    closePopup();
    return
  }
  closePopup();
  popupState = type;
  const menu = el('popup');
  menu.className = type;
  menu.innerHTML = content;
  if (node) node.classList.add('popactive');
  popupAnchor = {
    node,
    type,
    align,
    point
  };
  placePopup();
  hydrate(menu)
}

function placePopup() {
  if (!popupAnchor) return;
  const {
    node,
    type,
    align,
    point
  } = popupAnchor, menu = el('popup');
  if (!node?.isConnected && !point) {
    closePopup();
    return
  }
  const a = node?.getBoundingClientRect(),
    w = menu.offsetWidth,
    h = menu.offsetHeight;
  let x = point ? point.x : align === 'right' ? a.right - w : align === 'center' ? a.left + a.width / 2 - w / 2 : a
    .left;
  let y = point ? point.y : a.bottom + 8;
  if (type === 'profile') {
    x = innerWidth - w - 12;
    y = 50
  }
  if (type === 'notify') {
    x = a.left + a.width / 2 - w / 2;
    y = 51
  }
  if (type === 'viewmenu') x = a.left + a.width / 2 - w / 2 - 4;
  if (type === 'searchmenu') {
    x = a.left + (a.width - w) / 2;
    y = 60
  }
  if (y + h > innerHeight - 12) y = Math.max(8, point ? innerHeight - h - 12 : a.top - h - 8);
  Object.assign(menu.style, {
    left: Math.round(Math.max(8, Math.min(innerWidth - w - 8, x))) + 'px',
    top: Math.round(y) + 'px'
  });
}

function entries(items, value, a, ico = false) {
  return Object.entries(items).map(([k, v]) => menuEntry(a, v, {
    id: k
  }, value === k ? ic('check') : '', ico ? k : '')).join('')
}

function filterGroups() {
  return {
    device: {
      title: tr("平台"),
      values: [...new Set(S.games.flatMap(g => g.devices))].sort()
    },
    storage: {
      title: tr("存储信息"),
      values: [tr("云存储标识完整"), tr("待补充元数据"), tr("已有本地备份"), tr("暂无本地备份")]
    },
    source: {
      title: tr("来源"),
      values: [tr("Xbox 主机"), tr("电脑"), tr("待办清单")]
    },
    genre: {
      title: tr("类型"),
      values: [...new Set(S.games.flatMap(g => g.genre?.split(' · ') || []).filter(Boolean))]
    },
    publisher: {
      title: tr("发行商"),
      values: [...new Set(S.games.map(g => g.publisher).filter(Boolean))].sort()
    }
  }
}

function membership(g, key, val) {
  if (key === 'device') return g.devices.includes(val);
  if (key === 'storage') return ({
    [tr("云存储标识完整")]: g.ready,
    [tr("待补充元数据")]: !g.ready,
    [tr("已有本地备份")]: g.backups > 0,
    [tr("暂无本地备份")]: !g.backups
  })[val];
  if (key === 'source') return val === tr("待办清单") ? g.favorite : val === tr("Xbox 主机") ? g.devices.some(v => v
    .startsWith('Xbox')) : g.devices.some(v => v === 'PC' || v === 'Win32');
  if (key === 'genre') return g.genre.split(' · ').includes(val);
  return val === g.publisher
}

function filtered() {
  let games = route.id === 'search' ? visibleGames().filter(g => findGame(g, route.q || '')) : libTab === 'all' &&
    subTab === 'hidden' ? S.games.filter(g => g.hidden) : visibleGames();
  if (route.id !== 'search' && libTab === 'all' && subTab !== 'all') {
    if (subTab === 'ready') games = games.filter(g => g.ready);
    if (subTab === 'backed') games = games.filter(g => g.backups);
    if (subTab === 'pc') games = games.filter(g => membership(g, 'source', tr("电脑")))
  }
  return games.filter(hideEmpty).filter(g => Object.entries(filters).every(([k, v]) => !v.length || v.some(x => membership(g, k, x))))
}

function filterMenu(group) {
  const groups = filterGroups(),
    sel = Object.entries(filters).flatMap(([k, vs]) => vs.map(v => [k, v]));
  const choice = ([k, val]) => btn('chooseFilter', esc(val), 'pill' + (filters[k]?.includes(val) ? ' selected' :
    ''), {
      id: k,
      value: val
    });
  return '<div class="filterbody"><div class="scroll">' + (group ?
      '<h3 class="row">' + btn('filterGroup', ic('back'), 'square', {
        id: ''
      }, tr("返回")) + esc(groups[group].title) + '</h3>' + groups[group].values.map(v => choice([group, v])).join(
      '') :
      "<h3>" + esc(tr("筛选器")) + "</h3>" + Object.entries(groups).map(([key, g]) => menuEntry('filterGroup', g
      .title, {
        id: key
      }, ic('next'))).join('')) +
    '</div><div><h3 class="row"><span class="grow">' + esc(quantity(filtered().length, " 款游戏")) + "</span>" + btn(
      'closepopup', ic('close'), 'square', {}, tr("关闭")) + '</h3>' +
    (sel.length ? '<div class="grow scroll">' + sel.map(choice).join('') + '</div>' :
      "<div class=\"blank\"><strong>" + esc(tr("选择要套用的筛选标签")) + "</strong><p>" + esc(tr("套用筛选标签将缩小结果范围")) +
      "</p></div>") +
    btn('clearFilters', tr("清空筛选器"), 'neutral') + '</div></div>'
}

function sorted(games) {
  const k = S.prefs.order || 'time',
    cmp = new Intl.Collator(locale, {
      numeric: true,
      sensitivity: 'base'
    });
  const factor = orderReverse ? -1 : 1;
  return games.sort((a, b) => {
    if (k === 'name') return factor * cmp.compare(a.name, b.name);
    if (k === 'size') return factor * (b.backups - a.backups);
    const field = {time: 'last', release: 'released', added: 'seen'}[k] || k;
    const first = a[field] || '', second = b[field] || '';
    if (!first || !second) return Number(!first) - Number(!second);
    return factor * second.localeCompare(first)
  })
}

function libraryControls() {
  const games = sorted(filtered());
  return '<div class="bar">' + btn('filters', ic('filter'), 'iconbtn' + (Object.values(filters).some(v => v
      .length) ? ' selected' : ''), {}, tr("筛选器")) +
    btn('order', ic(orderReverse ? 'sortReverse' : 'sort') + esc(orderLabels()[S.prefs.order || 'time']) +
      ic('chevron'), 'pill sort') +
    hideEmptyButton() + '<span class="count">' + esc(quantity(games.length, " 款游戏")) + "</span>" + btn('viewMenu', ic(S.prefs.view ===
      'list' ? 'list' : 'grid') + ic('chevron'), 'viewbtn', {}, tr("查看方式")) + '</div>' + gameRows(games)
}

function recentRows() {
  let games = sortedRecent().filter(g => g.last && isFinite(Date.parse(g.last))).filter(hideEmpty).filter(g => recentPlatform === 'all' || membership(g, 'source', recentPlatform ===
    'pc' ? tr("电脑") : tr("Xbox 主机")));
  let out = "<div class=\"bar\"><span class=\"muted\">" + esc(tr("上次游玩: ")) + "</span>" + btn('recentMenu', ({
      all: tr("全部"),
      pc: tr("电脑"),
      console: tr("Xbox 主机")
    })[recentPlatform] + ic('drop'), 'pill') +
    hideEmptyButton() + '<span class="count">' + esc(quantity(games.length, " 款游戏")) + "</span></div>";
  let last = '';
  for (let g of games) {
    const when = g.last,
      days = (Date.now() - new Date(when)) / 86400000;
    let group = days < 1 ? tr("今天") : days < 7 ? tr("最近 7 天") : days < 31 ? tr("最近 30 天") : days < 62 ? tr("上个月") :
      tr("更早");
    if (last !== group) {
      last = group;
      out += '<div class="groupLabel">' + group + '</div>'
    }
    out += btn('game', '<div class="row">' + art(g) + '<span class="grow"><strong class="truncate">' + esc(g.name) +
      '</strong><span class="truncate">' + date(when) + '</span></span></div>' +
      '<span>' + gameCounts(g) + "</span><span class=\"row\">" + ic(
        gameSource(g).startsWith('Xbox') ? 'game' : 'desktop') + esc(gameSource(g)) +
      '</span><span class="play">' + ic('play') + '</span>', 'recentrow', {
        key: g.key
      })
  }
  return out
}

function libraryPage() {
  let header = circle([
    ['all', tr("全部游戏")],
    ['recent', tr("最近玩过的游戏")],
    ['later', tr("待办清单")]
  ], libTab, 'libtab');
  if (!S.games.length) return '<section class="page">' + header + blank(tr("还没有游戏"), tr("点击“现在获取”以加载游戏列表。"), btn(
    'connect', tr("现在获取"), 'primary')) + '</section>';
  let fav = visibleGames().filter(g => g.favorite);
  return '<section class="page">' + header +
    (libTab === 'all' ? tabSet([
      ['all', tr("全部")],
      ['ready', tr("云存档")],
      ['backed', tr("已备份")],
      ['pc', tr("电脑")],
      ['hidden', tr("隐藏的游戏")]
    ], subTab, 'sublib', 'pills') : '') +
    (libTab === 'recent' ? recentRows() : libTab === 'later' ? (fav.length ? gameRows(fav, true) : blank(tr(
      "待办清单为空"), tr("在游戏详情页选择心形按钮即可添加。"), '', 'heart')) : libraryControls()) + '</section>'
}

function pageFor(r) {
  if (r.id === 'library') return libraryPage();
  if (r.id === 'search') return '<section class="page"><h1 style="margin-bottom:32px">' + esc(r.q) + esc(tr(
    " 的搜索结果")) + "</h1>" + libraryControls() + '</section>';
  return contentPage(r)
}

function recordRoute() {
  return {
    ...route,
    scroll: main.scrollTop,
    libTab,
    subTab,
    focusKey: document.activeElement?.dataset.key || ''
  }
}
async function go(r, track = true) {
  if (working) return;
  const prev = recordRoute();
  if (r.key && S.activeKey !== r.key && !await run('select', {
      key: r.key
    })) return;
  if (track) {
    past.push(prev);
    future = []
  }
  closePopup();
  closeModal();
  route = r;
  libTab = r.libTab || libTab;
  subTab = r.subTab || subTab;
  el('query').value = r.q || '';
  el('clearquery').hidden = !r.q;
  render(r.scroll || 0);
  if (r.focusKey) {
    let n = main.querySelector('[data-key="' + r.focusKey + '"]');
    n?.focus({
      preventScroll: true
    })
  }
}
async function travel(forward) {
  const src = forward ? future : past,
    dst = forward ? past : future;
  if (!src.length || working) return;
  dst.push(recordRoute());
  await go(src.pop(), false)
}
async function savePref(name, value) {
  if (await run('preferences', {
      name,
      value
    })) {
    prefs();
    frame()
  }
}

function suggestions() {
  const q = el('query').value.trim();
  el('clearquery').hidden = !q;
  const rows = (q ? visibleGames().filter(g => findGame(g, q)) : historyGames()).slice(0, 5);
  if (popupState) closePopup();
  popup(el('search'), '<h3>' + (q ? tr("游戏") : tr("历史记录")) + '</h3>' + rows.map(g => btn('game', art(g) +
    '<div class="grow"><strong class="truncate">' + esc(g.name) + '</strong><small class="truncate">' + esc(q ? g.publisher || gameSource(g) : historyLabel(g, true)) + '</small></div>', 'itemrow', {
      key: g.key
    })).join('') + (q ? menuEntry('fullsearch', tr("查看所有结果"), {}, ic('next')) : rows.length ? '' :
      '<small class="emptyHistory">' + esc(tr("暂无")) + '</small>'), 'searchmenu')
}
el('query').onfocus = suggestions;
el('query').oninput = suggestions;
el('query').onkeydown = e => {
  if (e.key === 'Enter' && el('query').value.trim()) {
    el('query').blur();
    go({
      id: 'search',
      q: el('query').value.trim()
    })
  } else if (e.key === 'ArrowDown') {
    e.preventDefault();
    $('#popup button')?.focus()
  }
};
document.addEventListener('pointerdown', e => {
  if (!e.target.closest('#popup,#search,.popactive')) closePopup();
  hideTip();
});
const inCaption = e => e.target.closest('#title') && !e.target.closest('button,label,input') && e.button === 0;
let dragStart = null;
document.addEventListener('pointerdown', e => {
  if (inCaption(e)) dragStart = {
    x: e.clientX,
    y: e.clientY
  }
});
document.addEventListener('pointermove', e => {
  if (!dragStart) return;
  if (!(e.buttons & 1)) {
    dragStart = null;
    return
  }
  if (Math.hypot(e.clientX - dragStart.x, e.clientY - dragStart.y) >= 3) {
    dragStart = null;
    api().frame('move')
  }
});
document.addEventListener('pointerup', () => dragStart = null);
document.addEventListener('dblclick', e => {
  if (inCaption(e)) api().frame('maximize')
});
document.addEventListener('contextmenu', e => {
  e.preventDefault();
  const n = e.target.closest('[data-act=game]');
  if (!n || !gm(n.dataset.key)) return;
  const g = gm(n.dataset.key),
    d = {
      key: g.key
    };
  popup(n, '<div class="menu">' + menuEntry('game', tr("打开"), d) + menuEntry('gamehistory', tr("管理备份"), d) +
    hr +
    menuEntry('toggleFav', g.favorite ? tr("移出待办清单") : tr("加入待办清单"), d) + menuEntry('hideGame', g.hidden ? tr(
      "取消隐藏") : tr("隐藏"), d) + '</div>', 'context', 'left', {
      x: e.clientX,
      y: e.clientY
    })
});
document.addEventListener('click', async e => {
  const n = e.target.closest('button[data-act]');
  if (!n || n.disabled) return;
  const d = n.dataset,
    a = d.act;
  if (a === 'minimize' || a === 'maximize' || a === 'close') {
    if (a === 'close') {
      await window.requestClose();
      return
    }
    if (await api().frame(a) === 'busy') window.warnBusy();
    return
  }
  if (working) return;
  if (n.closest('#popup') && !['filterGroup', 'chooseFilter', 'profileSection', 'readAll'].includes(a))
    closePopup();
  if (a === 'closepopup') return;
  if (a === 'collapse') {
    await savePref('collapsed', !S.prefs.collapsed);
    if (route.id === 'home') render(main.scrollTop);
    else shell();
    return
  }
  if (a === 'home' || a === 'nav') {
    if (d.page === 'library' && route.id !== 'library') libTab = 'all';
    await go({
      id: d.page || 'home'
    });
    return
  }
  if (a === 'back' || a === 'forward') {
    await travel(a === 'forward');
    return
  }
  if (a === 'game') {
    await go({
      id: 'game',
      key: d.key,
      tab: 'detail'
    });
    return
  }
  if (a === 'gamehistory') {
    await go({
      id: 'game',
      key: d.key,
      tab: 'archive'
    });
    return
  }
  if (a === 'toggleFav' || a === 'hideGame') {
    const g = gm(d.key),
      flag = a === 'toggleFav' ? 'favorite' : 'hidden';
    if (await run('tag', {
        key: g.key,
        flag,
        value: !g[flag]
      })) render(main.scrollTop);
    return
  }
  if (a === 'libtab' || a === 'sublib') {
    if (a === 'libtab') libTab = d.id;
    else subTab = d.id;
    render();
    return
  }
  if (a === 'slide') {
    stepTrack(n.parentNode.firstElementChild, Number(d.dir));
    return
  }
  if (a === 'dot') {
    slide(n.parentNode.previousElementSibling.firstElementChild, Number(d.pos));
    return
  }
  if (a === 'hideEmpty') {
    await savePref('hideNoSaves', !S.prefs.hideNoSaves);
    render(main.scrollTop);
    return
  }
  if (a === 'order') {
    popup(n, "<div class=\"menu sortmenu\"><div class=\"menuhead row\"><span class=\"grow\">" + esc(tr(
      "排序依据")) + "</span>" + btn('reverse', ic(orderReverse ? 'sortReverse' : 'sort'), 'square', {},
      tr("反转排序")) + '</div>' + entries(
      orderLabels(), S.prefs.order || 'time', 'setorder') + '</div>', 'sortbox');
    return
  }
  if (a === 'reverse') {
    orderReverse = !orderReverse;
    render();
    return
  }
  if (a === 'viewMenu') {
    popup(n, "<div class=\"menu\"><div class=\"menuhead row\">" + esc(tr("查看方式")) + "</div>" + entries({
      grid: tr("网格视图"),
      list: tr("列表视图")
    }, S.prefs.view || 'grid', 'setview', true) + '</div>', 'viewmenu', 'right');
    return
  }
  if (a === 'setorder' || a === 'setview') {
    await savePref(a === 'setorder' ? 'order' : 'view', d.id);
    render();
    return
  }
  if (a === 'recentMenu') {
    popup(n, "<div class=\"menu sortmenu\"><div class=\"menuhead row\">" + esc(tr("上次游玩:")) + "</div>" +
      entries({
        all: tr("全部"),
        pc: tr("电脑"),
        console: tr("Xbox 主机")
      }, recentPlatform, 'setrecent') + '</div>', 'recent');
    return
  }
  if (a === 'setrecent') {
    recentPlatform = d.id;
    render();
    return
  }
  if (a === 'filters') {
    popup(n, filterMenu(''), 'filters');
    return
  }
  if (a === 'filterGroup') {
    el('popup').innerHTML = filterMenu(d.id);
    return
  }
  if (a === 'chooseFilter') {
    let list = filters[d.id] ??= [];
    let j = list.indexOf(d.value);
    j < 0 ? list.push(d.value) : list.splice(j, 1);
    el('popup').innerHTML = filterMenu(d.id);
    let selected = d.id;
    render(main.scrollTop);
    return
  }
  if (a === 'clearFilters') {
    filters = {};
    render();
    return
  }
  if (a === 'clearquery') {
    el('query').value = '';
    el('query').focus();
    suggestions();
    return
  }
  if (a === 'fullsearch') {
    go({
      id: 'search',
      q: el('query').value
    });
    return
  }
  await action(a, d, n, e)
});
window.addEventListener('keydown', e => {
  if (e.key === 'Escape') {
    if (working) return;
    if (popupState) closePopup();
    else if (dialogState === 'settings') settingsBack();
    else if (dialogState) closeDialog();
    else if (document.activeElement === el('query')) el('query').blur();
    else if (past.length) travel(false);
    return
  }
  if (e.altKey && ['ArrowLeft', 'ArrowRight'].includes(e.key)) {
    if (!dialogState) travel(e.key === 'ArrowRight');
    return
  }
  if (e.ctrlKey && e.key.toLowerCase() === 'f') {
    e.preventDefault();
    if (dialogState) $('#modal input[type=search]')?.focus();
    else el('query').focus();
    return
  }
  if (e.target.matches('input,textarea,select') || !['ArrowLeft', 'ArrowRight', 'ArrowDown', 'ArrowUp']
    .includes(e.key)) return;
  let node = e.target.closest('button');
  if (!node) return;
  let b = node.getBoundingClientRect(),
    scope = node.closest('#popup,#modal,.gamegrid,.track,#nav,.tabs,.pills') || main;
  let horiz = e.key.endsWith('Left') || e.key.endsWith('Right'),
    sign = ['ArrowLeft', 'ArrowUp'].includes(e.key) ? -1 : 1,
    best = null,
    min = 1e10;
  for (let k of scope.querySelectorAll('button:not(:disabled)')) {
    let z = k.getBoundingClientRect();
    if (!z.width) continue;
    let dx = z.left + z.width / 2 - (b.left + b.width / 2),
      dy = z.top + z.height / 2 - (b.top + b.height / 2);
    let straight = sign * (horiz ? dx : dy),
      cross = Math.abs(horiz ? dy : dx);
    if (straight > 1 && straight + cross * 3 < min) {
      min = straight + cross * 3;
      best = k
    }
  }
  if (best) {
    e.preventDefault();
    best.focus()
  }
});
