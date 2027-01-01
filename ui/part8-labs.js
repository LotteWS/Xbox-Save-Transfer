outlines.flask = 'M7 2h6M8 2v6l-5.4 8.1c-.6.9 0 1.9 1.1 1.9h12.6c1.1 0 1.7-1 1.1-1.9L12 8V2M5.5 12h9M8 15h.25M11.4 13.8h.25';
const labTitles = () => ({
  master: tr("实验性功能总开关"),
  remove: tr("删除云存档"),
  create: tr("创建容器"),
  drop: tr("删除容器"),
  file: tr("在指定容器上传任意内容"),
  outside: tr("向容器外部自选路径上传文件"),
  undo: tr("撤掉删除")
});
const labDescriptions = () => ({
  master: tr("开启后，可在下方选择要使用的功能，并从游戏操作页的烧杯图标进入“实验性选项”。"),
  remove: tr("可删除选中的云存档，或清空当前游戏的全部云存档。已在 Xbox One 版 GTA V 中测试成功。"),
  create: tr("无需上传存档即可创建容器。已通过初步测试，尚未测试游戏原有命名格式以外的容器名。"),
  drop: tr("删除指定容器。测试中容器从列表消失后，仍能读取里面的存档数据，原因尚未排查。"),
  file: tr("可上传单个文件、容器文件夹或含多个容器的母文件夹。容器不存在时，按输入的名称创建后上传。已成功上传 TXT 文件，其他格式尚未测试。"),
  outside: tr("从本地选择文件，直接上传到容器外。已验证上传后能按文件标识读回，存档列表中不会显示。仅支持上传本地文件，无法直接请求创建文件。"),
  undo: tr("随总开关自动开启。每次删除前在本地保存一份副本，清空整款游戏计为一次。可逐次撤销最近十次删除，第十一次会覆盖最早的副本。")
});
let labSession = null;
let labScroll = 0;
function labSettings(label) {
  const flags = S.experiments || {};
  const desc = labDescriptions();
  for (const k of ['file','outside']) desc[k] += ' ' + structureHelp();
  const unavailable = !S.languages.confirmations;
  const message = unavailable ? '<p class="warning">' + esc(tr("请在当前语言文件中补译风险声明、“我确定”、“我”和各项确认句，然后保存并重启应用。")) + '</p>' : '';
  return '<h1 id="dialogtitle">' + esc(label) + '</h1><p class="labRisk">' +
    esc(tr("这些操作可能导致存档损坏或丢失。请先弄清每项操作的作用，使用后果由你自行承担。")) +
    '</p>' + message + '<div class="rowGroup">' + Object.entries(labTitles()).map(([id, title]) => {
      const locked = unavailable || id === 'undo' || (id !== 'master' && !flags.master);
      return '<button class="settingRow experiment" role="checkbox" aria-checked="' + Boolean(flags[id]) +
        '" data-act="labToggle" data-id="' + id + '"' + (locked ? ' disabled' : '') + '><span class="grow">' +
        '<strong>' + esc(title) + '</strong><small>' + esc(desc[id]) +
        '</small></span><span class="crossBox" aria-hidden="true"></span></button>'
    }).join('') + '</div>'
}
function labReturnSettings(id) {
  settings('labs');
  $('.settingContent').scrollTop = labScroll;
  $('.experiment[data-id="' + id + '"]')?.focus({preventScroll:true})
}
function labChallenge(id) {
  const phrase = id === 'master' ? tr("我明白此页面的功能都是具有数据丢失与损坏风险的实验性操作，使用这些操作是风险自负的") : tr("我确定");
  const title = labTitles()[id];
  const question = tr("是否确认开启“{0}”？").replace('{0}', () => title);
  const renderText = '<p>' + esc(question) + '</p>' + phraseField(phrase, id === 'master' ? 3 : 1);
  dialog('labChallenge', tr("开启实验性功能"), '<div class="body">' + renderText +
    actions(btn('labBackSettings', esc(tr("取消")), 'secondary', {id}) +
      btn('labEnable', esc(tr("确认")), 'primary', {id}, '', true)) + '</div>', 'confirm labPrompt', '', 'labBackSettings');
  $('.labPrompt header button:last-child').dataset.id = id;
  bindPhrase(phrase)
}
function phraseField(phrase, rows) {
  return '<label for="labTyping">' + esc(tr("请手动输入以下文字")) +
    '</label><div class="labPhrase" id="labPhrase" draggable="false">' + esc(phrase) +
    '</div><textarea rows="' + (rows) + '" id="labTyping" class="labInput" autocomplete="off" autocapitalize="off" aria-describedby="labPhrase" spellcheck="false"></textarea>';
}
function bindPhrase(phrase) {
  const field = el('labTyping'), ok = $('.labPrompt .actions button:last-child');
  const stop = e => e.preventDefault();
  for (const type of ['paste','drop','dragover','contextmenu']) field.addEventListener(type, stop);
  for (const type of ['copy','cut','selectstart','dragstart','contextmenu']) el('labPhrase').addEventListener(type, stop);
  field.onkeydown = e => {
    if (((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'v') || (e.shiftKey && e.key === 'Insert')) stop(e);
    if (e.key === 'Enter' && !e.isComposing && e.keyCode !== 229) stop(e)
  };
  field.onbeforeinput = e => {
    if (e.inputType && !/^(insertText|insertCompositionText|insertFromComposition|delete\w+)$/.test(e.inputType)) stop(e)
  };
  field.oninput = e => {
    if (/Paste|Drop|Replacement|Yank/i.test(e.inputType || '')) field.value = '';
    ok.disabled = field.value !== phrase
  };
  field.focus()
}

function withFlask(original, source) {
  if (!S.experiments?.master || !current()?.ready || !S.verified) return original;
  return '<span class="labSplit">' + original + btn('labOpen', ic('flask'), 'labFlask', {source}, tr("实验性功能")) + '</span>'
}
function labExit() {
  const source = labSession?.source;
  labSession = null;
  if (source === 'batch' && S.round?.active) batchDialog();
  else closeModal()
}
const structureHelp = () => tr("请先查看存档目录结构，再按实际结构准备上传文件。各游戏的存档结构不同，软件无法逐一提供模板。");
function labMenu() {
  const names = labTitles();
  const info = labSession.info;
  const items = [
    ['remove',tr("删除指定云存档"),'save',!info.slots.some(x => x.size !== 0)],
    ['clear',tr("清空所有云存档"),'cloud',!info.slots.length],
    ['create',names.create,'add'],
    ['drop',names.drop,'box',!info.slots.length],
    ['structure',tr("查看存档目录结构"),'folder'],
    ['file',names.file,'upload'],
    ['outside',names.outside,'folder'],
    ['undo',tr("撤销上次删除的内容"),'rollback',!info.undo]
  ];
  const html = items.filter(([key]) => key === 'structure' ? (S.experiments.file || S.experiments.outside) : S.experiments[key === 'clear' ? 'remove' : key]).map(([key,title,icon,disabled]) =>
    btn('labChoose', ic(icon) + '<span class="grow">' + esc(title) + (key === 'undo' ?
      '<small>' + esc(info.undo ? date(info.undo.time,true) + ' · ' + quantity(info.undo.count," 个容器") : tr("此游戏暂无可撤销的删除")) + '</small>' : '') +
      '</span>' + ic('next'), 'labItem', {key}, '', disabled)).join('');
  dialog('labs', tr("实验性选项"), '<div class="body"><p class="labGame">' + esc(current().name) +
    ' · ' + esc(quantity(info.slots.length, " 个容器")) + '</p>' + html + '</div>', 'confirm labPanel', 'labExit', 'labExit')
}

function labInput(id,label,value = '',readOnly = false) {
  return '<label class="labField"><span>' + esc(label) + '</span><input type="text" id="' + id +
    '" class="labInput" value="' + esc(value) + '" autocomplete="off" spellcheck="false"' + (readOnly ? ' readonly' : '') + '></label>'
}
function labForm(key) {
  const t = labTitles();
  const title = ({remove:tr("删除指定云存档"), clear:tr("清空所有云存档"), undo:tr("撤销上次删除的内容")})[key] || t[key];
  const info = labSession.info;
  const slots = key === 'remove' ? info.slots.filter(x => x.size !== 0) : info.slots;
  let html = '<p class="labGame">' + esc(current().name) + '</p>';
  if (key === 'undo' || key === 'clear') {
    const names = key === 'undo' ? info.undo.names : slots.map(v => v.id);
    html += '<p>' + esc(key === 'undo' ? tr("将从本地删除副本恢复以下容器。") : tr("将删除此游戏的所有云存档，包括下列容器中的全部文件。")) +
      '</p><div class="labList scroll">' + names.map(n => '<div class="labLine">' + esc(n) + '</div>').join('') + '</div>'
  } else if (key === 'remove' || key === 'drop') {
    html += '<p>' + esc(key === 'drop' ? tr("请选择要删除的容器。") : tr("请选择要删除的云存档。")) + '</p><div class="labList scroll">' +
      slots.map(x => '<label class="labLine">' + checkbox(x.id,false,false,x.id) +
        '<span class="grow">' + esc(x.label) + '<small>' + slotInfo(x) + '</small></span></label>').join('') + '</div>'
  } else {
    const selection = labSession.file;
    if (['file','outside'].includes(key)) html += '<p>' + esc(structureHelp()) + '</p>';
    if (key === 'file' || key === 'outside') {
      html += '<div class="labSources">' + (key === 'file' ?
        btn('labPick',ic('folder') + esc(tr("母文件夹")),'neutral',{mode:'parent'}) +
        btn('labPick',ic('box') + esc(tr("容器文件夹")),'neutral',{mode:'folder'}) : '') +
        btn('labPick',ic('folder') + esc(tr("选择本地文件")),'neutral',{mode:'file'}) + '</div>';
      if (key === 'file' && !selection) html += '<p>' +
        esc(tr("批量上传时选择母文件夹，子文件夹名用作容器名。上传一个容器时，直接选择它的文件夹。")) + '</p>';
      if (selection) {
        html += '<div class="labPath">' + esc(selection.path) + ' · ' + esc(quantity(selection.count," 个文件")) + '</div>';
        if (selection.skipped) html += '<p>' + esc(tr("跳过母目录散放的文件或系统文件，共 {0} 个。").replace('{0}',selection.skipped)) + '</p>'
      }
    }
    if (key !== 'outside' && selection?.mode !== 'parent') {
      html += labInput('labContainer',tr("容器名称"),labSession.container);
      if (key === 'file' && slots.length) {
        html += '<div class="labList suggestions scroll">' + slots.map(x => btn('labUse',esc(x.base),'labLine',{name:x.base})).join('') + '</div>'
      }
      if (key === 'file' && selection?.mode === 'file') html += labInput('labFilename',tr("容器内的文件名"),labSession.filename)
    }
    if (key === 'outside') {
      html += labInput('labTarget',tr("容器外的文件路径"),labSession.target) +
        '<p>' + esc(tr("可使用自动生成的路径，也可以输入自己的 UUID。请保存文件标识，之后可凭它读取文件。")) + '</p>'
    }
  }
  const removing = ['remove','drop','clear'].includes(key);
  if (removing) html += '<p>' + esc(tr("删除前会在本地保存一份副本。")) + '</p>';
  const verb = removing ? tr("确认删除") : key === 'undo' ? tr("确认恢复") : key === 'create' ? tr("确认创建") : key === 'file' ? tr("预览上传") : tr("确认上传");
  dialog('labForm',title,'<div class="body">' + html + actions(btn('labMenu',esc(tr("取消")),'secondary') +
    btn(key === 'file' ? 'labNext' : 'labSubmit',esc(verb),removing ? 'primary labDanger' : 'primary',{key})) + '</div>','confirm labPanel','labMenu','labExit');
  const refresh = () => {
    const submit = $('[data-act=labSubmit],[data-act=labNext]');
    submit.disabled = Boolean((['remove','drop'].includes(key) && !$('.labList input:checked')) ||
      (['file','outside'].includes(key) && !labSession.file) ||
      $$('.labField input').some(field => !field.value.trim()))
  };
  for (const input of $$('.labPanel input')) input.oninput = refresh;
  refresh()
}
function labRemember() {
  labSession.container = el('labContainer')?.value || '';
  labSession.filename = el('labFilename')?.value || '';
  labSession.target = el('labTarget')?.value || labSession.target
}
async function labDirectory(token,phrase) {
  const r = await run('labDirectory',{token,confirmed:true,phrase});
  if (!r) return;
  const tree = r.value.map(folder => '<details open><summary>' + ic('folder') + '<span class="grow">' +
    esc(folder.name) + '</span><small>' + esc(quantity(folder.files.length, " 个文件")) + '</small></summary>' +
    folder.files.map(file => '<div class="labLine">' + ic('save') + '<span class="grow">' + esc(file.name) +
      '</span><small>' + esc(file.size == null ? '' : unit(file.size)) + '</small></div>').join('') +
    '</details>').join('');
  dialog('labDirectory',tr("查看存档目录结构"),'<div class="body"><p>' + esc(current().name) + '</p>' +
    (tree ? '<div class="labTree scroll">' + tree + '</div>' : '<p>' + esc(tr("此游戏还没有云存档，可直接上传本地文件或文件夹。")) + '</p>') +
    actions(btn('labMenu',esc(tr("返回")),'primary')) + '</div>','confirm labPanel','labMenu','labExit');
}
async function labAction(a,d,n) {
  if (a === 'labToggle' || a === 'labEnable') {
    if (a === 'labToggle') {
      labScroll = $('.settingContent').scrollTop;
      if (!S.experiments[d.id]) return labChallenge(d.id)
    }
    const r = await run('labToggle',{id:d.id, enabled:a==='labEnable', phrase:el('labTyping')?.value || ''});
    if (r) {
      render(main.scrollTop);
      labReturnSettings(d.id)
    }
    return
  }
  if (a === 'labBackSettings') return labReturnSettings(d.id);
  if (a === 'labOpen') {
    const r = await run('labList');
    if (r) {
      labSession = {source:d.source, info:r.value};
      labMenu()
    }
    return
  }
  if (a === 'labExit') return labExit();
  if (a === 'labMenu') return labMenu();
  if (a === 'labChoose' && d.key === 'structure') return labAction('labSubmit',d,n);
  if (a === 'labChoose') {
    Object.assign(labSession,{key:d.key,file:null,container:'',filename:'',target:labSession.info.path});
    return labForm(d.key)
  }
  if (a === 'labUse') {
    el('labContainer').value = d.name;
    el('labContainer').oninput();
    el('labContainer').focus();
    return
  }
  if (a === 'labPick') {
    labRemember();
    const r = await run('labPick',{key:labSession.key, token:labSession.info.token, mode:d.mode});
    if (r?.value) {
      labSession.file = r.value;
      labSession.filename = r.value.name;
      if (d.mode === 'folder') labSession.container = r.value.name;
      if (d.mode === 'parent') labSession.container = '';
      labForm(labSession.key)
    }
    return
  }
  if (a === 'labNext') {
    labRemember();
    const r = await run('labPreview',{key:'file',token:labSession.info.token,
      container:labSession.container,filename:labSession.filename,file:labSession.file.token});
    if (!r) return;
    labSession.plan = r.value.id;
    labSession.targets = r.value.targets.map(x => x.base);
    const content = r.value.targets.map(item =>
      '<section><strong>' + esc(item.base) + '<small>' +
      esc(item.create ? tr("新建容器") : tr("已有容器")) + '</small></strong>' + item.files.map(file =>
        '<div class="labLine"><span class="grow">' + esc(file.source === file.name ? file.name : file.source + ' → ' + file.name) +
        '</span><small>' + esc(unit(file.size)) + '</small><b>' +
        esc(file.replace ? tr("替换") : tr("新增")) + '</b></div>').join('') + '</section>').join('');
    dialog('labPreview',tr("确认上传位置"),'<div class="body"><p>' + esc(current().name) + ' · ' +
      esc(quantity(r.value.targets.length," 个容器")) + ' · ' + esc(quantity(labSession.file.count," 个文件")) +
      '</p><div class="labTree scroll">' + content + '</div><p>' +
      esc(tr("容器不存在时将自动创建。同名文件会被替换，其余文件保留。")) + '</p>' +
      actions(btn('labRevise',esc(tr("返回")),'secondary') + btn('labSubmit',esc(tr("确认上传")),'primary',{key:'file'})) +
      '</div>','confirm labPanel','labRevise','labExit');
    return
  }
  if (a === 'labRevise') return labForm('file');
  if (a === 'labSubmit') {
    const key = d.key;
    if (key !== 'file' && key !== 'structure') labRemember();
    const names = $$('.labList input:checked').map(x => x.value);
    const payload = {key,token:labSession.info.token,names,container:labSession.container,plan:labSession.plan,
      file:labSession.file?.token,filename:labSession.filename,target:labSession.target};
    const targets = key === 'structure' ? [tr("查看存档目录结构")] :
      key === 'clear' ? labSession.info.slots.map(x => x.id) :
      key === 'create' ? [payload.container] : key === 'undo' ? labSession.info.undo.names :
      key === 'file' ? labSession.targets : key === 'outside' ? [labSession.file.name,payload.target] : names;
    const phrase = S.languages.finalPhrases[key];
    labSession.pending = {node:$('.dialog'),state:dialogState,payload,focus:n};
    const details = targets.map(t => '<div class="labLine">' + esc(t) + '</div>').join('');
    const controls = btn('labReturn', esc(tr("返回")), 'secondary') +
      btn('labCommit',esc(tr("确认")),['clear','drop','remove'].includes(key) ? 'primary labDanger' : 'primary',{},'',true);
    dialog('labFinal',tr("确认操作"),'<div class="body"><p>' + esc(current().name) +
      '</p><div class="labList scroll labTargets">' + details + '</div>' + phraseField(phrase,2) + actions(controls) +
      '</div>','confirm labPanel labPrompt','','labReturn');
    bindPhrase(phrase);
    return
  }
  if (a === 'labReturn') {
    const pending = labSession.pending;
    labSession.pending = null;
    el('modal').replaceChildren(pending.node);
    dialogState = pending.state;
    pending.focus.focus({preventScroll:true});
    return
  }
  if (a === 'labCommit') {
    const payload = labSession.pending.payload;
    const phrase = el('labTyping').value;
    if (phrase !== S.languages.finalPhrases[payload.key]) return;
    labSession.pending = null;
    if (payload.key === 'structure') return labDirectory(payload.token,phrase);
    const result = await run('labDo',{...payload,confirmed:true,phrase});
    render(main.scrollTop);
    if (!result) return;
    const v = result.value;
    const details = v.names.map(k => '<div class="labLine">' + esc(k) + '</div>').join('');
    confirmDialog('labDone',tr(v.title), '<p>' + esc(current().name) + '</p><div class="labList scroll labResult">' + details + '</div>' +
      (v.path ? labInput('labReceipt',tr("文件标识"),v.path,true) : ''),
      btn('labExit',esc(tr("完成")),'primary'),'labExit')
  }
}
