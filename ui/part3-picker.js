let downloadOnly = false,
  pickQuery = '',
  pickUid = '',
  pickScroll = 0,
  activeSlot = '',
  fileFilter = '';
const checkbox = (id, checked, disabled = false, aria = '') => '<input type="checkbox" value="' + esc(id) + '" ' + (
  checked ? 'checked ' : '') + (disabled ? 'disabled ' : '') + 'aria-label="' + esc(aria || id) + '">';
const searchField = (id, placeholder, value = '') => '<label class="search">' + ic('search') +
  '<input type="search" autocomplete="off" id="' + id + '" placeholder="' + esc(placeholder) + '" aria-label="' +
  esc(placeholder) + '" value="' + esc(value) + '"></label>';
const fuzzy = (s, q) => (s.id + ' ' + s.label + ' ' + (s.originalLabel || '') + ' ' + (s.files || []).map(f => f
  .name).join(' ')).toLowerCase().includes(q.trim().toLowerCase());
const slotInfo = s => esc([s.id === s.label ? '' : s.id, s.originalLabel, s.time ? date(s.time, true) : '', s
  .size != null ? unit(s.size) : ''
].filter(Boolean).join(' · '));

function twoColumn(title, left, right, id, back = '') {
  dialog(id, title, '<div class="twocol"><div class="pickList">' + left + '</div><div class="pickSide scroll">' +
    right + '</div></div>', 'dialog-picker', back)
}

function slotPart(s, status = '') {
  return '<span class="badge">' + ic(s.error ? 'warn' : s.changed ? 'edit' : 'save') +
    '</span><span class="grow"><strong>' + esc(s.label) + '</strong><small>' + slotInfo(s) + '</small>' +
    (s.error ? '<small>' + esc(s.error) + '</small>' : !s.writable ? "<small>" + esc(tr("仅可下载")) + "</small>" :
    '') + '</span>' + (status ? '<span class="status">' + esc(status) + '</span>' : '')
}

function fillPicker(keep = true) {
  const r = S.round,
    done = downloaded(),
    host = el('pickRows');
  const rows = r.slots.filter(s => fuzzy(s, pickQuery)),
    enabled = rows.filter(s => !done.has(s.id) && !s.error);
  const scroll = keep ? host.scrollTop : pickScroll;
  const number = enabled.reduce((sum, s) => sum + Number(chosen.has(s.id)), 0);
  const all = el('allSlots').querySelector('input');
  all.disabled = !enabled.length;
  all.checked = !!rows.length && rows.every(s => done.has(s.id) || chosen.has(s.id));
  all.indeterminate = number > 0 && number < enabled.length;
  el('rowCount').textContent = (pickQuery ? tr("匹配 ") : tr("共 ")) + rows.length + tr(" 个");
  host.innerHTML = rows.map(s => '<label class="pickrow"' + tip(s.error || s.id) + '>' + slotPart(s, done.has(s
      .id) ? tr("已下载") : '') + checkbox(s.id, done.has(s.id) || chosen.has(s.id), done.has(s.id) || !!s.error, s
      .label) + '</label>').join('') ||
    '<div class="emptySlots">' + (r.token ? (pickQuery ? tr("没有匹配结果。") : tr("此游戏没有返回存档。")) : tr("点击刷新列表。")) +
    '</div>';
  host.scrollTop = scroll;
  el('selectionCount').textContent = tr("已下载 ") + done.size + tr(" 个 · 新增选择 ") + chosen.size + tr(" 个");
  const dl = $('[data-act=download]');
  dl.disabled = !chosen.size;
  dl.textContent = chosen.size ? tr("下载所选 (") + chosen.size + ')' : tr("下载所选");
  $('[data-act=clearPick]').disabled = !chosen.size;
  all.onchange = () => {
    for (const s of enabled) all.checked ? chosen.add(s.id) : chosen.delete(s.id);
    fillPicker();
    all.focus({
      preventScroll: true
    })
  };
  host.onchange = e => {
    if (!e.target.matches('input:enabled')) return;
    const k = e.target.value;
    if (!enabled.some(s => s.id === k)) return;
    e.target.checked ? chosen.add(k) : chosen.delete(k);
    fillPicker();
    [...host.querySelectorAll('input')].find(c => c.value === k)?.focus({
      preventScroll: true
    })
  };
  host.onscroll = () => pickScroll = host.scrollTop
}

function picker() {
  const r = S.round,
    g = current();
  if (pickUid !== r.token) {
    pickScroll = 0;
    pickQuery = '';
    pickUid = r.token
  }
  const left = searchField('slotSearch', tr("搜索"), pickQuery) +
    "<div class=\"row pickHead\"><strong class=\"grow\">" + esc(tr("选择存档")) +
    "</strong><small id=\"rowCount\"></small><label id=\"allSlots\" class=\"row\">" + esc(tr("全选")) + checkbox(
      'all', false, false, tr("全选")) + '</label></div><div id="pickRows" class="scroll"></div>';
  const right = '<h3 class="truncate"' + tip(g.name) + '>' + esc(g.name) +
    '</h3><div class="info" id="selectionCount"></div>' +
    btn('download', tr("下载所选"), 'primary', {}, '', true) +
    actions(btn('rescan', ic('refresh') + tr("刷新列表"), 'neutral') + btn('clearPick', tr("清除选择"), 'neutral', {}, '',
      true)) +
    "<div class=\"line\"></div><h3>" + esc(tr("本次下载")) + "</h3><div class=\"info\">" + (r.current ? batchCount(r
      .current) + ' · ' + date(r.current.time, true) : tr("尚未下载")) + '</div>' +
    (downloadOnly ? '' : actions(btn('viewCurrent', tr("查看已下载"), 'neutral', {}, '', !r.current) + btn('open', tr("打开目录"), 'neutral', {
      kind: 'batch',
      uid: r.current?.uid || ''
    }, '', !r.current)) +
    btn('viewPrevious', ic('history') + tr("查看上次下载"), 'secondary') +
    btn('localMenu', tr("打开本机存档"), 'secondary')) +
    '<div class="info">' + esc(S.alias) + ' · ' + esc(ctx()) + '<br>' + esc(r.fetched ? tr("刷新于 ") + date(r.fetched,
      true) : '') + '</div>';
  twoColumn(tr("选择存档"), left, right, 'picker');
  el('slotSearch').oninput = e => {
    pickQuery = e.target.value;
    pickScroll = 0;
    fillPicker(false)
  };
  fillPicker(false)
}
async function openPicker(refresh = false, only = false) {
  downloadOnly = only;
  if (!S.verified) {
    const key = S.activeKey;
    if (!await run('profile')) return;
    if (S.activeKey !== key) return resetBrowser();
    render(main.scrollTop)
  }
  if (!current().ready) {
    if (downloadOnly) {
      confirmDialog('missing', tr("补充游戏信息"), '<p>' + esc(tr("缺少有效的 SCID 或包系列名称。请先在库中补充游戏信息。")) +
        '</p>', btn('dismiss', tr("关闭"), 'primary'));
      return
    }
    confirmDialog('missing', tr("补充游戏信息"), "<p>" + esc(tr("缺少有效的 SCID 或包系列名称。可以导入此游戏的元数据 JSON，或直接打开本地文件。")) +
      "</p>", btn('localMenu', tr("本机存档"), 'neutral') + btn('add', tr("选择 JSON"), 'primary'));
    return
  }
  if (S.round.viewing && !await run('view', {
      uid: ''
    })) return;
  if ((!S.round.token || refresh) && !await run('scan')) return;
  render(main.scrollTop);
  picker()
}
async function showBatch(uid = '') {
  if (!await run('view', {
      uid
    })) return;
  render(main.scrollTop);
  activeSlot = '';
  fileFilter = '';
  batchDialog()
}

function batchDialog() {
  const r = S.round,
    b = r.active;
  if (!b) return confirmDialog('lost', tr("无法打开此批次"), '<p>' + esc(r.warning || tr("未找到存档文件，请检查备份目录。")) + '</p>',
    btn('picker', tr("返回列表"), 'primary'));
  const left = searchField('batchSearch', tr("搜索存档或文件"), fileFilter) +
    '<div class="row pickHead"><strong class="grow">' + esc(batchCount(b)) + '</strong>' + btn('batchRefresh', ic(
      'refresh') + tr("刷新更改"), '') + '</div><div class="scroll" id="batchRows"></div>';
  const right = '<h3>' + esc(kind(b)) + '</h3><div class="info">' + esc(batchCount(b)) + ' · ' + date(b.time,
    true) + '</div>' +
    btn('slotFiles', ic('edit') + tr("编辑存档"), 'primary') +
    actions(btn('open', tr("打开目录"), 'neutral', {
      kind: 'editable',
      uid: b.uid
    }) + btn('backup', tr("保存备份"), 'neutral')) +
    (r.lastExport ? btn('open', tr("打开备份目录"), 'secondary', {
      kind: 'batch',
      uid: r.lastExport
    }) : '') +
    actions(btn('export', ic('export') + tr("导出 ZIP"), 'neutral') + btn('sources', ic('import') + tr("放入文件"),
      'neutral')) +
    '<div class="line"></div>' + (r.restore && !selectedFiles().length ? '' : btn('uploadList', tr("发送更改 (") +
      selectedFiles().length + ')', 'neutral')) +
    (r.restore ? btn('undo', ic('rollback') + tr("恢复上次发送前的备份"), 'secondary') : '') +
    actions(btn('picker', tr("返回列表"), 'secondary') +
      withFlask(btn('batchOptions', tr("更多选项"), 'secondary'), 'batch')) +
    '<div class="path">' + esc(b.path) + '</div>';
  twoColumn(currentLabel() + '　' + current().name, left, right, 'batch', 'picker');
  el('batchSearch').oninput = e => {
    fileFilter = e.target.value;
    fillBatch()
  };
  fillBatch()
}

function fillBatch() {
  const rows = S.round.active.slots.filter(s => fuzzy(s, fileFilter));
  if (!rows.some(s => s.id === activeSlot)) activeSlot = rows[0]?.id || '';
  const host = el('batchRows'),
    top = host.scrollTop;
  host.innerHTML = rows.map(s => btn('chooseSlot', slotPart(s, s.changed ? tr("有更改") : quantity(s.files.length, " 个文件")) + ic('next'), 'pickrow' + (activeSlot === s.id ? ' active' : ''), {
      id: s.id
    }, s.id)).join('') || "<div class=\"emptySlots\">" + esc(tr("没有匹配结果。")) + "</div>";
  host.scrollTop = top;
  $('[data-act=slotFiles]').disabled = !activeSlot
}
async function transferAction(a, d, n, e) {
  if (a === 'downloadOnly' || a === 'operate' || a === 'backupBatch') {
    if (S.activeKey !== d.key && !await run('select', {key: d.key})) return true;
    if (a === 'downloadOnly') await openPicker(false, true);
    else await showBatch(d.uid);
    return true
  }
  if (a === 'picker') {
    await openPicker();
    return true
  }
  if (a === 'rescan') {
    await openPicker(true, downloadOnly);
    return true
  }
  if (a === 'clearPick') {
    chosen.clear();
    fillPicker();
    return true
  }
  if (a === 'download') {
    const names = S.round.slots.filter(s => chosen.has(s.id) && !s.error && !downloaded().has(s.id)).map(s => s
      .id);
    if (names.length && await run('download', {
        token: S.round.token,
        names
      })) {
      chosen.clear();
      render(main.scrollTop);
      if (downloadOnly) {
        closeModal();
        return true
      }
      activeSlot = names[0];
      fileFilter = '';
      batchDialog()
    }
    return true
  }
  if (a === 'viewCurrent') {
    await showBatch();
    return true
  }
  if (a === 'viewPrevious') {
    if (S.round.previous) await showBatch(S.round.previous.uid);
    else confirmDialog('previous', tr("上次下载"), "<p>" + esc(tr("当前游戏尚无上次下载记录。")) + "</p>", btn('picker', tr(
      "返回列表"), 'primary'));
    return true
  }
  if (a === 'viewBatch') {
    await showBatch(d.uid);
    return true
  }
  if (a === 'batch') {
    batchDialog();
    return true
  }
  if (a === 'batchRefresh') {
    if (await run('state')) batchDialog();
    return true
  }
  if (a === 'backup' || a === 'export' || a === 'import' || a === 'importFolder') {
    const res = await run(a);
    if (res?.value) {
      render(main.scrollTop);
      batchDialog()
    }
    return true
  }
  if (a === 'chooseSlot') {
    activeSlot = d.id;
    filesDialog();
    return true
  }
  if (a === 'slotFiles') {
    filesDialog();
    return true
  }
  if (typeof editAction === 'function' && await editAction(a, d, n, e)) return true;
  if (await sourceAction(a, d, n, e)) return true;
  if (typeof sendAction === 'function' && await sendAction(a, d, n, e)) return true;
  return false
}
