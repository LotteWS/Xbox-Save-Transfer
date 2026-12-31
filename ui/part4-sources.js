let sourceMode = '',
  sourceRows = [],
  sourceKey = '',
  targetSlot = '',
  targetIndex = 0,
  placePlan = null,
  sourceQuery = '';
const sourceItems = () => sourceRows.find(x => x.key === sourceKey);
const sourceButtons = () => actions(btn('chooseSource', ic('folder') + tr("选择文件"), 'neutral', {
      kind: 'file'
    }) +
    (sourceMode === 'place' ? btn('chooseSource', tr("本批次文件"), 'neutral', {
      kind: 'batch'
    }) : '')) +
  actions(btn('chooseSource', tr("选择文件夹"), 'neutral', {
    kind: 'folder'
  }) + btn('chooseSource', tr("选择 ZIP"), 'neutral', {
    kind: 'zip'
  }));

function localMenu(mode = 'local', index = 0) {
  sourceMode = mode;
  sourceRows = [];
  sourceKey = '';
  sourceQuery = '';
  placePlan = null;
  targetSlot = mode === 'place' ? (slotAt(activeSlot)?.id || S.round.active.slots[0].id) : '';
  targetIndex = index;
  localFiles()
}

function localFiles() {
  const place = sourceMode === 'place',
    row = sourceItems();
  let list = sourceRows.filter(s => s.label.toLowerCase().includes(sourceQuery.toLowerCase()));
  const left = searchField('sourceQuery', tr("搜索文件"), sourceQuery) +
    "<div class=\"row pickHead\"><strong class=\"grow\">" + esc(tr("来源文件")) + "</strong><span>" + esc(quantity(sourceRows.length, " 个文件")) + "</span></div><div class=\"scroll\" id=\"sourceList\"></div>";
  const right = '<h3>' + (place ? tr("放入本地副本") : tr("本机文件")) + '</h3><div class="info">' + (place ? esc(current()
      .name) : tr("只在本机编辑，保存时另存为新文件。")) + '</div>' +
    sourceButtons() + '<div class="line"></div><div class="folderInfo truncate" id="selectedSource"></div>' +
    (place ? "<label class=\"selectLabel\">" + esc(tr("目标存档")) + "<select id=\"slotTarget\">" + S.round.active.slots
      .map(s => '<option value="' + esc(s.id) + '"' + (targetSlot === s.id ? ' selected' : '') + '>' + esc(s.label +
        ' · ' + s.id) + '</option>').join('') + '</select></label>' +
      "<label class=\"selectLabel\">" + esc(tr("目标文件")) + "<select id=\"fileTarget\"></select></label>" : '') +
    btn(place ? 'preparePlace' : 'localRead', place ? tr("放入") : tr("打开编辑器"), 'primary', {}, '', !row) +
    (!place ? "<div class=\"info\">" + esc(tr("内置编辑器支持 2 MiB 以内的文本或二进制文件。ZIP 中的文件逐项打开。")) + "</div>" :
      "<div class=\"info\">" + esc(tr("按原始字节替换所选文件。请核对游戏、文件格式与目标槽。")) + "</div>");
  twoColumn(place ? tr("选择替换文件") : tr("打开本机存档"), left, right, place ? 'sources' : 'local', place ? 'batch' : '');
  const host = el('sourceList'),
    box = el('sourceQuery');

  function refresh() {
    const row = sourceItems();
    el('selectedSource').textContent = row ? row.label + ' · ' + unit(row.size) : tr("尚未选择文件");
    const btn = $('#modal .pickSide .primary');
    btn.disabled = !row || !list.includes(row) || (!place && !row.editable);
    if (place) {
      const files = slotAt(targetSlot).files;
      if (targetIndex >= files.length) targetIndex = 0;
      el('fileTarget').innerHTML = files.map((f, i) => '<option value="' + i + '"' + (i === targetIndex ?
        ' selected' : '') + '>' + esc(f.name) + ' · ' + unit(f.size) + '</option>').join('')
    }
  }

  function rows() {
    const top = host.scrollTop;
    host.innerHTML = list.map(s => btn('chooseMember', '<span class="badge">' + ic('save') +
      '</span><span class="grow"><strong>' + esc(s.name) + '</strong><small>' + esc(s.label) +
      '</small><small>' + unit(s.size) + '</small></span>' + ic(sourceKey === s.key ? 'check' : 'next'),
      'pickrow' + (s.key === sourceKey ? ' active' : ''), {
        source: s.key
      }, s.label)).join('') || '<div class="emptySlots">' + (sourceRows.length ? tr("未找到文件。") : tr(
      "选择存档文件、文件夹或 ZIP。")) + '</div>';
    host.scrollTop = top;
    refresh()
  }
  box.oninput = () => {
    sourceQuery = box.value;
    list = sourceRows.filter(s => s.label.toLowerCase().includes(sourceQuery.toLowerCase()));
    rows()
  };
  host.onclick = e => {
    const n = e.target.closest('button');
    if (!n) return;
    e.stopPropagation();
    sourceKey = n.dataset.source;
    if (place) matchTarget();
    rows();
    host.querySelector('button.active')?.focus({
      preventScroll: true
    })
  };
  if (place) {
    el('slotTarget').onchange = e => {
      targetSlot = e.target.value;
      targetIndex = 0;
      matchTarget();
      refresh()
    };
    el('fileTarget').onchange = e => targetIndex = Number(e.target.value)
  }
  rows()
}

function matchTarget() {
  const source = sourceItems();
  if (!source || sourceMode !== 'place') return;
  const files = slotAt(targetSlot).files;
  const i = files.findIndex(f => f.name.toLowerCase() === source.name.toLowerCase());
  if (i !== -1) targetIndex = i
}
async function sourceAction(a, d) {
  if (a === 'sources' || a === 'localMenu') {
    localMenu(a === 'sources' ? 'place' : 'local', Number(d.index || 0));
    return true
  }
  if (a === 'chooseSource') {
    const result = await run('chooseSource', {
      kind: d.kind
    });
    if (result?.value) {
      sourceRows = result.value;
      sourceKey = sourceRows[0].key;
      sourceQuery = '';
      matchTarget();
      localFiles()
    }
    return true
  }
  if (a === 'localRead') {
    const source = sourceItems();
    const r = await run('localRead', {
      source: source.key
    });
    if (r) {
      const doc = r.value,
        initial = doc.text.replace(/\r\n?/g, '\n');
      editSession = {
        mode: 'local',
        doc,
        initial,
        buffer: initial,
        source: source.key,
        label: source.label,
        name: source.name
      };
      editor()
    }
    return true
  }
  if (a === 'preparePlace') {
    const source = sourceItems(),
      s = slotAt(targetSlot),
      name = s.files[targetIndex].name;
    const r = await run('preparePlace', {
      source: source.key,
      container: s.id,
      name
    });
    if (r) {
      placePlan = r.value;
      confirmDialog('place', tr("替换本地文件？"), '<p>' + esc(current().name) + ' · ' + esc(s.label) + '<br>' + esc(s
          .id) + '</p>' +
        '<div class="details">' + esc(source.label) + '　' + unit(source.size) + '<br>↓<br>' + esc(name) + '　' +
        unit(placePlan.prior) + '</div>' +
        "<p class=\"afterHint\">" + esc(tr("将覆盖这个文件的本地编辑副本。原始备份保留，云端不会发生变化。")) + "</p>",
        btn('cancelPlace', tr("取消"), 'secondary') + btn('place', tr("确认放入"), 'primary', {
          token: placePlan.token
        }), 'cancelPlace')
    }
    return true
  }
  if (a === 'cancelPlace') {
    placePlan = null;
    if (await run('cancelPlace')) localFiles();
    return true
  }
  if (a === 'place') {
    if (placePlan?.token !== d.token) return true;
    placePlan = null;
    const r = await run('place', {
      token: d.token,
      confirmed: true
    });
    if (r) {
      activeSlot = targetSlot;
      render(main.scrollTop);
      filesDialog()
    }
    return true
  }
  return false
}
