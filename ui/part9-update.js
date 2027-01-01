let pendingUpdate = null;

function updateBanner() {
  if (!pendingUpdate) return '';
  const brand = logo.replaceAll('ws-cut','update-mark');
  const line = tr("有可用更新 · {0}").replace('{0}', pendingUpdate.version);
  return '<aside class="updateBar" aria-live="polite"><div class="updateInfo grow"><div class="row">' +
    brand + '<span>Xbox Save Transfer</span></div><strong>' + esc(line) +
    '</strong></div><div class="row updateActions">' +
    btn('updateVisit',esc(tr("前往")),'updateVisit',{},tr("前往发布页面")) +
    btn('updateDownload',ic('down') + esc(tr("直接下载")),'updateDownload',{},pendingUpdate.filename) +
    btn('updateDismiss',ic('close'),'updateDismiss',{},tr("关闭")) + '</div></aside>'
}

async function checkUpdates() {
  if (!api().check_update) return;
  try {
    pendingUpdate = await api().check_update();
    if (el('updateHost') && pendingUpdate) el('updateHost').innerHTML = updateBanner()
  } catch {
    pendingUpdate = null
  }
}

async function updateAction(a) {
  if (!pendingUpdate) return;
  if (a === 'updateDismiss') {
    pendingUpdate = null;
    el('updateHost')?.replaceChildren()
  } else if (a === 'updateVisit' || a === 'updateDownload') {
    await run(a, {tag:pendingUpdate.tag})
  }
}
