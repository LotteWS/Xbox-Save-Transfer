outlines.heart = 'M10 17 3 10A4.7 4.7 0 0 1 10 3.9 4.7 4.7 0 0 1 17 10Z';
const batchKinds = () => ({
  download: tr("自选下载"),
  backup: tr("手动备份"),
  readback: tr("上传后回读"),
  before: tr("写入前的云备份"),
  restored: tr("恢复后回读"),
  import: tr("导入备份"),
  draft: tr("操作前的本地副本")
});
const kind = b => batchKinds()[b?.kind] || tr("存档批次");
const batchTitle = b => kind(b) + ' · ' + date(b?.updated || b?.time, true);
const batchCount = b => quantity(b?.count ?? b?.slots?.length ?? 0, " 个容器");
const downloaded = () => new Set(S.round?.current?.slots.map(s => s.id) || []);
const remaining = () => S.round?.slots.filter(s => !s.error && !downloaded().has(s.id)) || [];
const selectedFiles = () => S.round?.active?.slots.filter(s => s.changed && s.writable) || [];
const currentLabel = () => S.round?.viewing ? tr("已打开的历史批次") : tr("本次下载");
const ctx = () => S.verified ? tr("Xbox 已连接") : tr("离线游戏库");

function tint(node, image) {
  const canvas = document.createElement('canvas');
  canvas.width = 16;
  canvas.height = 8;
  const c = canvas.getContext('2d');
  c.drawImage(image, 0, 0, 16, 8);
  const values = c.getImageData(0, 0, 16, 8).data;
  let rgb = [0, 0, 0],
    weight = 0;
  for (let i = 0; i < 128; i++) {
    let w = 1 + (i % 16 < 6 ? 2 : 0) + (i >= 80 ? 2 : 0);
    for (let j = 0; j < 3; j++) rgb[j] += w * values[i * 4 + j];
    weight += w
  }
  const norm = Math.max(weight * 100, ...rgb);
  node.closest('.gamePage')?.style.setProperty('--tone', 'rgb(' + rgb.map(v => Math.round(27 + v / norm * 37)).join(
    ' ') + ')')
}

function contentPage(r) {
  if (r.id === 'game' && current() && r.key === S.activeKey) return gamePage(r);
  if (r.id === 'queue') return queuePage();
  if (r.id === 'tools') return toolsPage();
  if (r.id === 'backups') return backupsPage();
  return '<section class="page">' + blank(tr("找不到游戏"), tr("请在当前账号的游戏库中重新选择。"), btn('nav', tr("打开游戏库"), 'primary', {
    page: 'library'
  })) + '</section>'
}
const infoSection = (title, items) => '<div class="facts"><div><strong>' + esc(title) + '</strong><p>' + esc(
  items) + '</p></div></div>';

function moreInfo(g, r) {
  const col = rows => '<div class="facts">' + rows.filter(([, value]) => value).map(([name, value]) =>
    '<div><strong>' + esc(name) + '</strong><p>' + esc(value) + '</p></div>').join('') + '</div>';
  return "<h2>" + esc(tr("附加信息")) + "</h2><div class=\"infogrid\">" +
    col([
      [tr("游戏"), g.name],
      [tr("发行商"), g.publisher],
      [tr("类型"), g.genre],
      [tr("平台"), g.devices.join(' · ')],
      [tr("上次游玩"), date(g.last, true)],
      [tr("发布日期"), date(g.released)],
      [tr("描述"), g.description]
    ]) +
    col([
      [tr("游戏 ID"), g.id],
      [tr("服务配置 ID"), r.scid || tr("未提供")],
      [tr("包系列名称"), r.pfn || tr("未提供")],
      [tr("信息来源"), g.source === 'metadata' ? tr("导入的游戏信息") : tr("Xbox 游戏记录")],
      [tr("云存档列表"), r.fetched ? date(r.fetched, true) + ' · ' + quantity(r.slots.length, " 个容器") : tr("未刷新")]
    ]) +
    col([
      [tr("账号"), S.alias + ' · ' + ctx()],
      [tr("本地批次"), g.backups + tr(" 个")],
      [tr("当前批次"), r.active?.path],
      [tr("备份根目录"), S.root],
      [tr("图片"), tr("按游戏标识查询游戏目录，独立缓存。")]
    ]) + '</div>'
}

function archiveRows(items, select = 'viewBatch') {
  return items.map(b => btn(select, '<span class="badge">' + ic(b.kind === 'download' ? 'down' : b.kind ===
      'readback' ? 'check' : 'box') + '</span><span class="grow"><strong class="truncate">' + esc(batchTitle(
    b)) + '</strong><small class="truncate">' + esc(b.folder) + '</small></span><span>' + batchCount(b) +
    '</span>' + ic('next'), 'archiveRow', {
      uid: b.uid
    }, b.folder)).join('')
}

function importButtons() {
  return btn('importFolder', ic('folder') + tr("导入目录"), 'neutral') + btn('import', ic('import') + tr("导入 ZIP"),
    'neutral')
}

function galleryCard(g, act, role, title, caption, icon, data = {}) {
  return btn(act, art(g, role) + '<span class="playbadge">' + ic(icon) +
    '</span><div class="cardText"><strong class="truncate">' + esc(title) + '</strong><small class="truncate">' +
    esc(caption) + '</small></div>', 'wideCard', data)
}

function storageView(g, r) {
  const open = r.current;
  const cards = [galleryCard(g, 'picker', 'hero', tr("云存档"), r.token ? tr("已列出 ") + quantity(r.slots.length, " 个容器") :
      tr("选择要下载的存档"), 'cloud'),
    galleryCard(g, open ? 'viewCurrent' : 'localMenu', 'tile', open ? tr("本次下载") : tr("打开本机存档"), open ?
      batchCount(open) + ' · ' + date(open.time, true) : tr("选择文件、文件夹或 ZIP"), 'folder'),
    galleryCard(g, 'archive', 'poster', tr("备份"), quantity(g.backups, " 个批次"), 'box')
  ];
  if (r.previous) cards.push(galleryCard(g, 'viewPrevious', 'hero', tr("上次下载"), batchTitle(r.previous), 'history'));
  if (r.canCheck) cards.push(galleryCard(g, 'check', 'tile', tr("只读核对"), tr("检查上一次写入的结果"), 'check'));
  return "<h2>" + esc(tr("存档库")) + "</h2>" + ribbon(cards.join(''), cards.length) +
    (r.warning ? '<div class="warning">' + esc(r.warning) + '</div>' : '') +
    "<div class=\"row sectionTitle\"><h2 class=\"grow\">" + esc(tr("最近备份")) + "</h2>" + btn('archive', tr("查看全部 ") +
      ic('next'), 'secondary') + '</div>' +
    (r.batches.length ? archiveRows(r.batches.slice(0, 4)) : blank(tr("暂无备份"), tr("下载存档或导入此游戏的备份后，可在此查看。"),
      importButtons()))
}

function archiveView(g, r) {
  return "<div class=\"row sectionTitle\"><h2 class=\"grow\">" + esc(tr("所有备份")) + "</h2>" + btn('open', ic(
      'folder'), 'iconbtn', {
      kind: 'game'
    }, tr("打开游戏目录")) + importButtons() + '</div>' +
    (r.batches.length ? archiveRows(r.batches) : blank(tr("暂无备份"), tr("此账号下的这个游戏还没有本地批次。"), btn('picker', tr(
      "选择云存档"), 'primary')))
}

function gamePage(view) {
  const g = current(),
    r = S.round,
    tab = view.tab || 'detail';
  const meta = [g.publisher, g.genre, gameSource(g)].filter(Boolean).join('　·　');
  const button = S.verified ? (g.ready ? tr("选择存档") : tr("补充信息")) : tr("连接账号");
  return '<section class="gamePage"><div class="heroimg">' + art(g, 'hero') +
    '</div><div class="gameInner"><div class="gameHead"><div class="grow"><h1 class="gameTitle">' + esc(g.name) +
    '</h1>' +
    '<div class="tags truncate">' + esc(meta) + '</div><span class="ownTag' + (!g.ready || !S.verified ?
      ' missing' : '') + '">' + ic(g.ready && S.verified ? 'check' : 'info') +
    esc(!g.ready ? tr("缺少 ") + g.missing : ctx()) + '</span><div class="row mainActions">' +
    withFlask(btn(!S.verified ? 'verify' : !g.ready ? 'add' : 'picker', button, 'primary'), 'game') +
    btn('toggleFav', ic(g.favorite ? 'heartOn' : 'heart'), 'neutral' + (g.favorite ? ' heartOn' : ''), {
      key: g.key
    }, g.favorite ? tr("移出待办清单") : tr("加入待办清单")) +
    btn('archive', ic('box'), 'neutral', {}, tr("管理备份")) + '</div></div>' +
    '<div class="row identitycard">' + avatar() + '<div class="grow"><strong class="truncate">' + esc(S.alias || tr(
      "未连接")) + '</strong><div>' + esc(ctx()) + '</div><div>' + esc(quantity(g.backups, " 个批次")) +
    "</div><small class=\"truncate\">ID " + esc(g.id) + '</small></div></div></div>' +
    tabSet([
      ['detail', tr("存档管理")],
      ['more', tr("更多")]
    ], tab === 'archive' ? 'detail' : tab, 'gametab', 'pills gameTabs') +
    (tab === 'more' ? moreInfo(g, r) : tab === 'archive' ? archiveView(g, r) : storageView(g, r)) +
    '</div></section>'
}
async function gameAction(a, d, n, e) {
  if (a === 'gametab' || a === 'archive') {
    const tab = a === 'archive' ? 'archive' : d.id;
    if (tab === 'archive') await go({
      id: 'game',
      key: S.activeKey,
      tab,
      scroll: Math.max(main.scrollTop, Math.min(260, innerHeight * .25))
    });
    else {
      route.tab = tab;
      render(main.scrollTop)
    }
    return true
  }
  return await transferAction(a, d, n, e)
}
