function resetBrowser() {
  chosen.clear();
  uploads.clear();
  cache.clear();
  artMiss.clear();
  artReported.clear();
  requests.length = 0;
  filters = {};
  sideQuery = '';
  route = {
    id: 'home'
  };
  past = [];
  future = [];
  libTab = 'all';
  subTab = 'all';
  el('query').value = '';
  el('clearquery').hidden = true;
  closePopup();
  closeModal();
  render()
}
async function action(a, d, n, e) {
  if (a === 'reloadStatus') {
    if (await run('state')) {
      closeModal();
      render(main.scrollTop)
    }
    return
  }
  if (a === 'notify') {
    popup(n, inbox(), 'notify');
    return
  }
  if (a === 'readAll') {
    if (await run('seen')) {
      el('popup').innerHTML = inbox();
      badge()
    }
    return
  }
  if (a === 'showNotice') {
    const item = S.notifications.find(x => x.seq === Number(d.seq));
    if (item && await run('seen', {
        seq: item.seq
      })) {
      if (route.id === 'queue') render(main.scrollTop);
      else badge();
      showRecord(item)
    }
    return
  }
  if (a === 'copyNotice') {
    if (await run('copyNotice', {
        seq: Number(d.seq)
      })) toast(tr("已复制脱敏诊断信息"));
    return
  }
  if (a === 'dismiss') {
    closeDialog();
    return
  }
  if (a === 'cancelExit') {
    cancelExit();
    return
  }
  if (a === 'exit') {
    if (await api().frame('close') === 'busy') window.warnBusy();
    return
  }
  if (a === 'add') {
    const res = await run('metadata');
    if (res?.value) await go({
      id: 'game',
      key: S.activeKey,
      tab: 'detail'
    });
    return
  }
  if (a === 'connect' || a === 'verify') {
    const u = S.user;
    ++catalogJob;
    const res = await run(a === 'verify' ? 'profile' : 'connect');
    if (res) {
      cache.clear();
      artReported.clear();
      if (u !== S.user) resetBrowser();
      else {
        closeModal();
        render(main.scrollTop)
      }
      if (a === 'connect') countCloudSaves()
    } else if (u !== S.user) resetBrowser();
    return
  }
  if (a === 'open') {
    await run('open', {
      kind: d.kind,
      uid: d.uid
    });
    return
  }
  if (a === 'history') {
    await go({
      id: 'queue'
    });
    return
  }
  if (a.startsWith('lab')) return labAction(a, d, n);
  if (a.startsWith('update')) return updateAction(a, d, n);
  if (typeof gameAction === 'function' && await gameAction(a, d, n, e)) return;
  if (typeof settingAction === 'function' && await settingAction(a, d, n, e)) return;
  if (typeof utilityAction === 'function' && await utilityAction(a, d, n, e)) return;
  throw new Error(tr("无法识别操作 ") + a)
}
