let editSession = null;
const slotAt = id => S.round?.active?.slots.find(s => s.id === id);

function filesDialog() {
  const slot = slotAt(activeSlot);
  if (!slot) {
    batchDialog();
    return
  }
  const rows = slot.files.map((f, i) => '<div class="fileLine"><span class="badge">' + ic(f.changed ? 'edit' :
      'save') + '</span><div class="grow"><strong>' + esc(f.name) + '</strong>' +
    '<small>' + unit(f.size) + (f.changed ? tr(" · 已更改") : '') + '</small></div>' +
    btn('read', ic('edit') + tr("编辑"), 'neutral', {
      index: i
    }, tr("编辑 ") + f.name, f.size > 2097152) +
    btn('sources', ic('import'), 'square', {
      index: i
    }, tr("替换 ") + f.name) +
    btn('askReset', ic('rollback'), 'square', {
      index: i
    }, tr("恢复原文件"), !f.changed) + '</div>').join('');
  dialog('files', slot.label, '<div class="body"><p>' + esc(slot.id) + ' · ' + esc(currentLabel()) + ' · ' + esc(
      current().name) + '</p>' +
    '<div class="fileList">' + rows + "</div><div class=\"localNote\">" + esc(tr(
      "编辑和替换仅改变本地副本。大于 2 MiB 的文件可在 editable 目录里用外部编辑器修改。")) +
    (!slot.writable ? "<br>" + esc(tr("此容器缺少可写版本或不属于 savedGame，无法发送。")) : '') + '</div>' +
    actions(btn('batch', tr("返回"), 'secondary') + btn('editableFolder', ic('folder') + tr("打开编辑目录"), 'neutral') +
      btn('refreshFiles', ic('refresh') + tr("刷新更改"), 'neutral') + btn('uploadList', tr("发送更改 (") +
      selectedFiles().length + ')', 'primary')) + '</div>', 'fileDialog', 'batch')
}

function editor() {
  const s = editSession,
    local = s.mode === 'local';
  dialog('edit', s.name, '<div class="body"><div class="row"><div class="grow truncate">' + esc(local ? tr(
      "本机文件 · ") + s.label : current().name + ' · ' + s.label) + '</div><small>' +
    (s.doc.format === 'hex' ? 'HEX' : s.doc.format === 'crlf' ? 'UTF-8 · CRLF' : 'UTF-8 · LF') + ' · ' + unit(s
      .doc.size) + '</small></div>' +
    "<textarea aria-label=\"" + esc(tr("文件内容")) +
    "\" spellcheck=\"false\" autocapitalize=\"off\" autocomplete=\"off\" wrap=\"soft\" id=\"editor\"></textarea>" +
    '<div class="row actions"><small id="editHint" class="grow"></small>' + btn('leaveEdit', tr("关闭文件"),
      'secondary') +
    (!local ? btn('editSend', tr("发送更改"), 'neutral') : '') + btn('saveEdit', ic('save') + (local ? tr("另存为") : tr(
      "保存副本")), 'primary') + '</div></div>', 'editor', 'leaveEdit', 'leaveEdit');
  const field = el('editor');
  field.value = s.buffer;
  field.oninput = () => {
    s.buffer = field.value;
    updateEditor()
  };
  field.onkeydown = e => {
    if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 's') {
      e.preventDefault();
      if (!working) saveEdit(false)
    }
  };
  updateEditor();
  field.focus()
}

function updateEditor() {
  const dirty = dirtyEditor(),
    local = editSession.mode === 'local';
  el('editHint').textContent = dirty ? tr("有未保存的更改") : local ? tr("另存为新文件，来源文件保持不变。") : tr("修改后请先保存本地副本。");
  $('[data-act=saveEdit]').disabled = !local && !dirty
}
const dirtyEditor = () => !!editSession && editSession.buffer !== editSession.initial;

function discardPrompt() {
  confirmDialog('leave', tr("放弃尚未保存的更改？"), '<p>' + esc(editSession.name) + '</p>', btn('resumeEdit', tr("继续编辑"),
    'neutral') + btn('dropEdit', tr("放弃更改"), 'danger'), 'resumeEdit')
}

function leaveEdit() {
  const local = editSession?.mode === 'local';
  editSession = null;
  if (local) return localFiles();
  filesDialog()
}
async function saveEdit(send) {
  const s = editSession;
  if (!s) return;
  if (send && !dirtyEditor()) {
    editSession = null;
    await uploadList();
    return
  }
  if (!dirtyEditor() && s.mode !== 'local') return;
  const result = await run(s.mode === 'local' ? 'localSave' : 'edit', {
    container: s.container,
    name: s.name,
    source: s.source,
    document: {
      ...s.doc,
      text: s.buffer
    }
  });
  if (!result?.value) return;
  s.initial = s.buffer;
  if (s.mode === 'local') {
    editSession = null;
    localFiles();
    return
  }
  editSession = null;
  render(main.scrollTop);
  if (send) await uploadList();
  else filesDialog()
}
async function editAction(a, d) {
  if (a === 'read') {
    const s = slotAt(activeSlot),
      f = s.files[Number(d.index)];
    const res = await run('read', {
      container: s.id,
      name: f.name
    });
    if (res) {
      const doc = res.value,
        initial = doc.text.replace(/\r\n?/g, '\n');
      editSession = {
        mode: 'cloud',
        doc,
        initial,
        buffer: initial,
        container: s.id,
        label: s.label,
        name: f.name
      };
      editor()
    }
    return true
  }
  if (a === 'askReset') {
    const f = slotAt(activeSlot).files[Number(d.index)];
    confirmDialog('reset', tr("还原本地文件？"), '<p>' + esc(f.name) + "</p><p>" + esc(tr(
      "将用下载时的原文件替换这个编辑副本，云端不会发生变化。")) + "</p>",
      btn('slotFiles', tr("取消"), 'secondary') + btn('reset', tr("还原"), 'primary', {
        index: d.index
      }), 'slotFiles');
    return true
  }
  if (a === 'reset') {
    const f = slotAt(activeSlot).files[Number(d.index)];
    if (await run('reset', {
        container: activeSlot,
        name: f.name
      })) filesDialog();
    return true
  }
  if (a === 'editableFolder') {
    await run('editDirectory', {
      container: activeSlot
    });
    return true
  }
  if (a === 'refreshFiles') {
    if (await run('state')) filesDialog();
    return true
  }
  if (a === 'saveEdit' || a === 'editSend') {
    await saveEdit(a === 'editSend');
    return true
  }
  if (a === 'leaveEdit') {
    if (dirtyEditor()) discardPrompt();
    else leaveEdit();
    return true
  }
  if (a === 'dropEdit') {
    leaveEdit();
    return true
  }
  if (a === 'resumeEdit') {
    editor();
    return true
  }
  return false
}
