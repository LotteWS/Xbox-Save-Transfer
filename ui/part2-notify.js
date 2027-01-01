let busyInterval;

function busyPanel(op) {
  const verbs = {
    labList: tr("正在读取云存档列表"),
    labDo: tr("实验性操作"),
    updateDownload: tr("正在下载更新"),
    profile: tr("检查 Windows Xbox 账号"),
    connect: tr("正在读取账号与游戏库"),
    scan: tr("正在列举云存档"),
    download: tr("正在下载存档"),
    backup: tr("正在创建备份"),
    send: tr("正在传输并校验"),
    check: tr("正在进行只读核对"),
    preview: tr("正在核对更改"),
    edit: tr("正在保存副本")
  };
  const holder = el('busy');
  holder.hidden = false;
  holder.innerHTML = '<div role="status" class="busypanel"><div class="spinner"></div><div><strong>' + esc(verbs[
    op] || tr("正在处理")) + '</strong><small></small></div></div>';
  const poll = async () => {
    try {
      let progress = await api().progress();
      let n = holder.querySelector('small');
      if (n) n.textContent = (progress.stage || tr("请稍候")) + ' · ' + progress.seconds + tr(" 秒")
    } catch {}
  };
  poll();
  busyInterval = setInterval(poll, 440)
}

function endBusy() {
  clearInterval(busyInterval);
  el('busy').replaceChildren();
  el('busy').hidden = true
}

function badge() {
  const b = $('[data-act=notify]');
  if (!b) return;
  const unread = (S.notifications || []).filter(t => t.unread).length;
  b.querySelector('.unread')?.remove();
  b.setAttribute('aria-label', tr("通知") + (unread ? '，' + unread + tr(" 条未读") : ''));
  if (unread) b.insertAdjacentHTML('beforeend', '<span class="unread">' + (unread > 99 ? '99+' : unread) +
    '</span>')
}

function inbox() {
  const messages = S.notifications || [];
  return "<div class=\"row notifyHead\"><strong class=\"grow\">" + esc(tr("通知")) + "</strong>" + btn('readAll', ic(
      'eye'), 'square', {}, tr("全部标记为已读"), !messages.some(x => x.unread)) + btn('systemNotices', ic('settings'),
      'square', {}, tr("通知设置")) + '</div>' +
    (!messages.length ? blank(tr("暂无通知"), tr("操作结果将显示在这里。"), '', 'bell') : "<div class=\"noteGroup\">" + esc(tr(
        "最近")) + "</div>" +
      messages.map(x => btn('showNotice', '<div class="noteBadge ' + x.status + '">' + ic(x.status === 'success' ?
          'check' : 'warn') + '</div><div class="grow"><div class="row"><strong class="grow truncate">' + esc(x
          .title) + '</strong><small>' + ago(x.when_utc) + '</small></div><div class="msg">' + esc(x.body) +
        '</div></div>' + (x.unread ? '<span class="dot"></span>' : ''), 'note', {
          seq: x.seq
        })).join(''))
}

function dialog(id, title, body, cls = 'confirm', back = '', close = 'dismiss') {
  closePopup();
  hideTip();
  dialogState = id;
  el('modal').innerHTML = '<section class="dialog ' + cls +
    '" role="dialog" aria-modal="true" aria-labelledby="dialogtitle" tabindex="-1"><header>' + (back ? btn(back, ic(
      'left'), 'square', {}, tr("返回")) : '') + '<h2 class="grow truncate" id="dialogtitle">' + esc(title) +
    '</h2>' + btn(close, ic('close'), 'square', {}, tr("关闭")) + '</header>' + body + '</section>';
  hydrate(el('modal'));
  $('.dialog').focus({
    preventScroll: true
  })
}
const actions = (content) => '<div class="actions">' + content + '</div>';

function confirmDialog(id, title, html, controls, close = 'dismiss') {
  dialog(id, title, '<div class="body">' + html + actions(controls) + '</div>', 'confirm', '', close)
}

function closeDialog() {
  if (working) return;
  const action = $('#modal header button:last-child')?.dataset.act;
  if (action && action !== 'dismiss') {
    $('#modal header button:last-child').click();
    return
  }
  if (dialogState === 'preview') run('discard');
  if (dialogState === 'edit' && dirtyEditor()) return discardPrompt();
  closeModal()
}

function showRecord(x) {
  if (!x) return;
  confirmDialog('record', x.title, '<p>' + esc(date(x.when_utc, true)) + '</p><p>' + esc(x.body) +
    '</p><div class="details">' + esc(x.diagnostics) + '</div>', btn('copyNotice', tr("复制诊断信息"), 'neutral', {
      seq: x.seq
    }) + btn('dismiss', tr("完成"), 'primary'))
}

function errorPanel(e) {
  const x = S.notifications?.find(v => v.seq === e.seq);
  const content = '<p>' + esc(e.message) + "</p><details open><summary>" + esc(tr("详细信息")) +
    "</summary><div class=\"details\">" + esc(e.code || '') + '\n' + esc(e.detail) + '</div></details>';
  const resume = (typeof editSession !== 'undefined' && editSession) ? 'resumeEdit' : 'dismiss';
  const followup = resume !== 'dismiss' ? '' : e.code === 'display' ? btn('reloadStatus', tr("刷新状态"), 'neutral') : e
    .code === 'uncertain' && S.round?.canCheck ? btn('check', tr("只读核对"), 'neutral') : S.env === 'xbox' && !S
    .verified && ['profile', 'profile_timeout', 'http_401', 'account'].includes(e.code) ? btn('verify', tr("连接账号"),
      'neutral') : '';
  confirmDialog('error', x?.title || tr("操作未完成"), content, (x ? btn('copyNotice', tr("复制诊断信息"), 'neutral', {
    seq: x.seq
  }) : '') + followup + btn(resume, resume === 'resumeEdit' ? tr("返回编辑") : tr("关闭"), 'primary'), resume)
}
window.warnBusy = () => toast(tr("任务仍在进行，完成前请勿退出。"));
let beforeExit = null;

function cancelExit() {
  if (!beforeExit) return;
  const {
    nodes,
    state,
    focus
  } = beforeExit;
  beforeExit = null;
  el('modal').replaceChildren(...nodes);
  dialogState = state;
  if (focus?.isConnected) focus.focus({
    preventScroll: true
  })
}
window.requestClose = async () => {
  if (working) {
    window.warnBusy();
    return
  }
  if (dialogState === 'exit') return;
  const dirty = dirtyEditor();
  if (!dirty && !S.prefs.confirmExit) {
    if (await api().frame('close') === 'busy') window.warnBusy();
    return
  }
  beforeExit = {
    nodes: [...el('modal').childNodes],
    state: dialogState,
    focus: document.activeElement
  };
  const text = dirty ? tr("有未保存的更改") + ' · ' + editSession.name : tr("本地备份和操作记录将保留在当前设备。");
  confirmDialog('exit', tr("退出 Xbox Save Transfer？"), '<p>' + esc(text) + '</p>', btn('cancelExit', dirty ? tr(
    "继续编辑") : tr("取消"), 'secondary') + btn('exit', dirty ? tr("放弃更改并退出") : tr("退出"), dirty ? 'danger' :
    'primary'), 'cancelExit')
};
let errorPending = false;
async function captureFailure(reason, where) {
  if (errorPending || !window.pywebview?.api) return;
  errorPending = true;
  try {
    const kind = String(reason?.name || 'Error').replace(/[^a-zA-Z0-9_$]/g, '').slice(0, 60);
    while (working) await new Promise(resolve => setTimeout(resolve, 100));
    await run('clientError', {
      kind,
      where
    })
  } catch {
    toast(tr("界面操作未完成。"))
  } finally {
    errorPending = false
  }
}
window.addEventListener('unhandledrejection', e => captureFailure(e.reason, route.id + ' / ' + (dialogState ||
  'page')));
window.addEventListener('error', e => {
  if (e.error) captureFailure(e.error, route.id + ' / ' + (dialogState || 'page') + ' / ' + e.lineno)
});
document.addEventListener('keydown', e => {
  if (e.key !== 'Tab' || !dialogState) return;
  const nodes = [...el('modal').querySelectorAll(
    'button:not(:disabled),input:not(:disabled),textarea,select,summary,[tabindex="0"]')].filter(n => n
    .offsetWidth);
  if (!nodes.length) return;
  const i = nodes.indexOf(document.activeElement);
  if (e.shiftKey && i <= 0) {
    nodes.at(-1).focus();
    e.preventDefault()
  } else if (!e.shiftKey && (i === nodes.length - 1 || i === -1)) {
    nodes[0].focus();
    e.preventDefault()
  }
});
