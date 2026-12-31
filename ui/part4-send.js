let pendingPlan = null,
  restoreChoice = '',
  restoreSlots = [];

function fileNames(s) {
  return s.files.filter(f => f.changed).map(f => f.name + ' (' + unit(f.size) + ')').join('、')
}

function changeList(slots, restore = false) {
  return slots.map(s => '<label class="pickrow">' +
    '<span class="badge">' + ic(restore ? 'rollback' : 'upload') + '</span><span class="grow"><strong>' + esc(s
      .label) + '</strong><small>' + esc(s.id) + '</small><small>' + esc(restore ? s.files.map(f => f.name).join(
      ' · ') : fileNames(s)) + '</small></span>' +
    checkbox(s.id, uploads.has(s.id), false, s.label) + '</label>').join('')
}

function transferSummary(rows, restore = false) {
  const list = changeList(rows, restore),
    r = S.round;
  let title = restore ? tr("从备份恢复") : tr("发送更改");
  const total = rows.length;
  const left = '<div class="row pickHead"><strong class="grow">' + (restore ? tr("选择要恢复的存档") : tr("已修改的存档")) +
    "</strong><label class=\"row\" id=\"uploadAll\">" + esc(tr("全选")) + checkbox('all', true, !total, tr("全选")) +
    '</label></div>' +
    '<div id="uploadRows" class="scroll">' + (list || '<div class="emptySlots">' + (restore ? tr(
      "该备份和当前批次没有可恢复的共同容器。") : tr("没有需要发送的更改。")) + '</div>') + '</div>';
  const off = !total || !S.verified;
  const buttons = restore ? btn('restoreSelect', tr("重新选择备份"), 'neutral') : btn('sources', ic('import') + tr(
    "放入文件"), 'neutral');
  const right = '<h3 class="truncate">' + esc(current().name) + '</h3><div class="info">' + esc(S.alias) + ' · ' +
    esc(ctx()) + '</div>' +
    btn('preview', restore ? tr("预览恢复") : tr("预览发送"), 'primary', {
      mode: restore ? 'restore' : 'upload'
    }, '', off) + buttons +
    (r.restore && !restore ? btn('undo', ic('rollback') + tr("恢复上次发送前的备份"), 'neutral') : '') +
    btn('batch', tr("返回存档列表"), 'secondary') +
    '<div class="info">' + (restore ? tr("先比较备份与本批次的原始版本，确认后只写入预览中列出的差异。") : tr(
      "预览只列出已修改且勾选的文件。确认后将先备份要写入的容器，提交后回读校验。")) + '</div>' +
    (r.active.slots.some(s => s.changed && !s.writable) ? "<div class=\"warning\">" + esc(tr("只读容器的本地修改不参与发送。")) +
      "</div>" : '') +
    (!S.verified ? "<div class=\"warning\">" + esc(tr("请先重新连接当前 Xbox 账号。")) + "</div>" : '');
  twoColumn(title, left, right, 'uploadList', 'batch');
  const all = el('uploadAll').querySelector('input'),
    preview = $('#modal [data-act=preview]');

  function update() {
    all.checked = !!total && uploads.size === total;
    all.indeterminate = !!uploads.size && !all.checked;
    preview.disabled = off || !uploads.size;
    preview.textContent = (restore ? tr("预览恢复") : tr("预览发送")) + ' (' + uploads.size + ')'
  }
  el('uploadRows').onchange = e => {
    if (!e.target.matches('input')) return;
    e.target.checked ? uploads.add(e.target.value) : uploads.delete(e.target.value);
    update()
  };
  all.onchange = () => {
    uploads.clear();
    for (const c of $$('#uploadRows input')) {
      c.checked = all.checked;
      if (c.checked) uploads.add(c.value)
    }
    update()
  };
  update()
}
async function uploadList() {
  if (!await run('state')) return;
  if (!S.round?.active) {
    batchDialog();
    return
  }
  restoreChoice = '';
  const rows = selectedFiles();
  uploads = new Set(rows.map(s => s.id));
  transferSummary(rows)
}

function moreActions() {
  const r = S.round;
  dialog('batchOptions', tr("更多选项"), '<div class="body">' +
    menuEntry('restoreSelect', tr("从其他备份恢复"), {}, ic('next'), 'rollback', r.batches.length < 2) +
    menuEntry('check', tr("只读核对上一次写入"), {}, ic('next'), 'check', !r.canCheck) + hr +
    menuEntry('import', tr("导入 Xbox Save Transfer 备份 ZIP"), {}, ic('next'), 'import') +
    menuEntry('importFolder', tr("导入 Xbox Save Transfer 备份文件夹"), {}, ic('next'), 'folder') +
    menuEntry('open', tr("打开游戏备份目录"), {
      kind: 'game'
    }, ic('next'), 'box') + hr +
    menuEntry('localMenu', tr("只编辑本机文件"), {}, ic('next'), 'edit') +
    actions(btn('batch', tr("返回"), 'neutral')) + '</div>', 'confirm', 'batch')
}

function restoreSelect() {
  const list = S.round.batches.filter(b => b.uid !== S.round.active.uid);
  dialog('restoreSelect', tr("选择备份"), "<div class=\"body\"><p>" + esc(tr("当前目标为 ")) + esc(batchTitle(S.round
      .active)) + esc(tr("。只能选择同一账号、游戏和存储环境的备份。")) + "</p><p>" + esc(tr(
      "手动备份、导入包和本地副本使用其可编辑文件。云下载、回读和写入前备份使用原始文件。")) + "</p>" +
    archiveRows(list, 'chooseRestore') + actions(btn('batch', tr("取消"), 'neutral')) + '</div>', 'restoreDialog',
    'batch')
}

function review(plan, mode) {
  pendingPlan = {
    plan,
    mode
  };
  const restore = plan.mode === 'restore',
    game = current();
  const groups = plan.containers.map(c => '<div class="localNote"><strong>' + esc(c.label) + '</strong><small>　' +
    esc(c.name) + '</small>' +
    c.files.map(f => '<div class="row change"><span class="grow">' + esc(f.name) + '</span><small>' + unit(f
      .size) + '</small></div>').join('') +
    '<details><summary>SHA-256</summary>' + c.files.map(f => '<div class="path">' + esc(f.name) + ' · ' + esc(f
      .sha) + '</div>').join('') + '</details></div>').join('');
  const target = tr("Xbox 云存档");
  const verb = restore ? tr("恢复") : tr("发送");
  dialog('preview', tr("确认") + verb + ' ' + quantity(plan.containers.length, " 个存档？"), '<div class="body"><p>' + esc(game
      .name) + ' · ' + esc(S.alias) + ' · ' + target + '</p>' +
    '<div class="changes scroll">' + groups + '</div><div class="warning">' +
    (restore ? tr("将用备份里的文件替换所列云端内容。") : tr("将向") + target + tr("写入所列文件。")) +
    tr("写入前会检查版本并创建备份。") + (S.env === 'xbox' ? tr("请先退出正在运行的游戏。") : '') + '</div>' +
    actions(btn('cancelPreview', tr("取消"), 'secondary') + btn('send', tr("确认") + verb, 'primary', {
      token: plan.id
    })) + '</div>', 'previewDialog', 'cancelPreview', 'cancelPreview')
}
async function preview(mode) {
  const res = await run('preview', {
    names: [...uploads],
    mode,
    backup: mode === 'restore' ? restoreChoice : ''
  });
  if (res) review(res.value, mode)
}
async function sendAction(a, d) {
  if (a === 'uploadList') {
    await uploadList();
    return true
  }
  if (a === 'batchOptions') {
    moreActions();
    return true
  }
  if (a === 'restoreSelect') {
    restoreSelect();
    return true
  }
  if (a === 'chooseRestore') {
    const r = await run('restoreTargets', {
      uid: d.uid
    });
    if (r) {
      restoreChoice = d.uid;
      restoreSlots = S.round.active.slots.filter(s => s.writable && r.value.includes(s.id));
      uploads = new Set(restoreSlots.map(s => s.id));
      transferSummary(restoreSlots, true)
    }
    return true
  }
  if (a === 'preview') {
    await preview(d.mode);
    return true
  }
  if (a === 'undo') {
    await preview('undo');
    return true
  }
  if (a === 'cancelPreview') {
    if (!pendingPlan) return true;
    const mode = pendingPlan.mode;
    pendingPlan = null;
    if (await run('discard')) {
      if (mode === 'undo') batchDialog();
      else transferSummary(mode === 'restore' ? restoreSlots : selectedFiles(), mode === 'restore')
    }
    return true
  }
  if (a === 'send') {
    if (!pendingPlan || pendingPlan.plan.id !== d.token) return true;
    pendingPlan = null;
    const res = await run('send', {
      token: d.token,
      confirmed: true
    });
    render(main.scrollTop);
    if (res) batchDialog();
    return true
  }
  if (a === 'check') {
    const r = await run('check');
    if (r) render(main.scrollTop);
    if (r) confirmDialog('check', tr("只读核对"), '<div class="details">' + esc(Object.entries(r.value).map(([id,
      result
    ]) => id + ' · ' + result).join('\n')) + '</div>', btn(S.round.active ? 'batch' : 'dismiss', tr("完成"),
      'primary'));
    return true
  }
  return false
}
