let queueFold = false,
  backTab = 'recent',
  toolsTab = 'browse';
const queueKinds = new Set(['scan', 'download', 'backup', 'export', 'send', 'place', 'edit', 'localSave', 'check',
  'importFolder', 'import', 'connect', 'labDo', 'updateDownload'
]);

function queuePage() {
  const rows = S.notifications.filter(m => queueKinds.has(m.operation));
  const label = rows.length ? tr("最近完成的操作 (") + rows.length + ')' : tr("最近完成的操作");
  return "<section class=\"queuePage page\"><h1>" + esc(tr("队列")) + "</h1><div class=\"queueState\"><strong>" + esc(
      tr("当前没有排队的操作")) + "</strong><p>" + esc(tr("传输时将显示进度，完成后可在这里检查结果。")) + "</p></div>" +
    '<div class="queueHeader row">' + btn('queueFold', label + ic('drop'), queueFold ? '' : 'expanded') +
    '<span class="grow"></span>' +
    (!queueFold && rows.length ? btn('readQueue', tr("全部已读"), 'neutral', {}, '', !rows.some(x => x.unread)) : '') +
    '</div>' +
    '<div class="queueItems' + (queueFold ? ' closed' : '') + '"><div>' +
    rows.map(x => btn('showNotice', (gm(x.game) ? art(gm(x.game)) : '<div class="badge">' + ic(x.status ===
        'success' ? 'check' : 'warn') + '</div>') +
      '<span class="grow"><strong class="truncate">' + esc(x.title) + '</strong><small class="truncate">' + esc(x
        .body) + '</small></span><small>' + esc(date(x.when_utc, true)) + '</small>' + (x.unread ?
        '<span class="dot"></span>' : ''), 'archiveRow', {
        seq: x.seq
      })).join('') + '</div></div></section>'
}

function featureCard(g, a, title, subtitle, params = {}, icon = '') {
  return btn(a, (g ? art(g, 'hero') : '<span class="tileGlyph">' + ic(icon) + '</span>') +
    '<div class="cardText"><strong class="truncate">' + esc(title) + '</strong><small class="truncate">' + esc(
      subtitle) + '</small></div>', 'promocard', params)
}

function backupsPage() {
  const tabs = tabSet([
    ['recent', tr("最近备份")],
    ['all', tr("所有备份")]
  ], backTab, 'backTab', 'tabs', '<span class="grow"></span>' + btn('open', tr("打开备份目录"), 'primary', {
    kind: 'root'
  }));
  const header = '<section class="page shelf backups">' + tabs;
  const items = S.backupItems || [];
  if (!items.length) return header + blank(tr("还没有备份"), tr("在游戏页选择存档，下载的批次会按账号和游戏出现在这里。"),
    btn('nav', tr("查看游戏库"), 'primary', {page: 'library'})) + '</section>';
  const seen = new Set(), cards = [];
  for (const batch of items) {
    if (backTab === 'recent' && seen.has(batch.key)) continue;
    const game = gm(batch.key);
    if (!game) continue;
    seen.add(batch.key);
    cards.push(gridCard(game, 'backupBatch', kind(batch) + ' · ' + batchCount(batch),
      '<small class="backupTime">' + esc(date(batch.updated, true)) + '</small>', {uid: batch.uid}))
  }
  return header + '<div class="gamegrid">' + cards.join('') + '</div></section>'
}

function toolsPage() {
  const tabs = tabSet([
    ['browse', tr("浏览")],
    ['storage', tr("存储")],
    ['later', tr("待办清单")]
  ], toolsTab, 'toolsTab', 'tabs', '<span class="grow"></span>' + btn('add', ic('grid') + tr("　添加"),
  'addMeta', {}, tr("添加游戏信息")));
  const header = '<section class="page shelf">' + tabs;
  if (toolsTab === 'storage') {
    const choices = [
      ['open', 'folder', tr("打开备份目录"), S.root, {
        kind: 'root'
      }],
      ['storageSettings', 'drive', tr("存档和存储"), tr("管理用于新备份的路径"), {}],
      ['history', 'history', tr("操作记录"), tr("查看操作结果和诊断"), {}]
    ];
    return header + choices.map(([a, icon, title, caption, data]) => btn(a, '<span class="badge">' + ic(icon) +
      '</span><span class="grow"><strong class="truncate">' + esc(title) + '</strong><small class="truncate">' +
      esc(caption) + '</small></span>' + ic('next'), 'archiveRow', data)).join('') + '</section>'
  }
  if (toolsTab === 'later') {
    const fav = visibleGames().filter(g => g.favorite);
    return header + (fav.length ? gameRows(fav, true) : blank(tr("待办清单为空"), tr("在游戏详情页选择心形按钮即可添加。"), '', 'heart')) +
      '</section>'
  }
  const list = sortedRecent(),
    rows = [
      ['localMenu', tr("编辑本机存档"), tr("打开文件、文件夹或 ZIP"), 'edit', {}],
      ['nav', tr("管理备份"), tr("按游戏查看历史批次"), 'box', {
        page: 'backups'
      }],
      ['history', tr("操作记录"), tr("回顾传输结果"), 'history', {}],
      ['connect', tr("刷新游戏库"), tr("读取账号和游戏信息"), 'refresh', {}],
      ['storageSettings', tr("存档和存储"), tr("选择备份目录"), 'folder', {}],
      ['nav', tr("选择云存档"), tr("选择游戏以查看存档"), 'cloud', {
        page: 'library'
      }]
    ];
  const cards = rows.map(([a, t, cap, icon, data], i) => featureCard(list[i], a, t, cap, data, icon)).join('');
  return header + ribbon(cards, rows.length, true) + '<h2 class="block">' + esc(tr("历史记录")) +
    '</h2>' + historyRow() + '</section>'
}
async function utilityAction(a, d) {
  if (a === 'queueFold') {
    queueFold = !queueFold;
    $('.queueItems').classList.toggle('closed', queueFold);
    $('.queueHeader button').classList.toggle('expanded', !queueFold);
    let n = $('.queueHeader [data-act=readQueue]');
    if (n) n.hidden = queueFold;
    return true
  }
  if (a === 'readQueue') {
    if (await run('seenQueue', {
        seqs: S.notifications.filter(x => queueKinds.has(x.operation)).map(x => x.seq)
      })) render(main.scrollTop);
    return true
  }
  if (a === 'backTab') {
    backTab = d.id;
    render();
    return true
  }
  if (a === 'toolsTab') {
    toolsTab = d.id;
    render();
    return true
  }
  return false
}
