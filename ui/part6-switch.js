async function openSetting(id, sub = '') {
  if (sub === 'storage') {
    const res = await run('drives');
    if (!res) return;
    disks = res.value
  }
  settings(id, sub)
}

function settingsBack() {
  if (dropChoice) {
    shutChoice();
    return
  }
  if (settingSub) {
    settings(section);
    return
  }
  closeModal()
}

function shutChoice() {
  dropChoice = '';
  for (const m of $$('.selectSetting .menu')) m.hidden = true
}
document.addEventListener('pointerdown', e => {
  if (dropChoice && !e.target.closest('.selectSetting')) shutChoice()
});
async function settingAction(a, d, n) {
  if (a === 'profile') {
    profileExpanded = false;
    popup(n, profileMenu(), 'profile', 'right');
    return true
  }
  if (a === 'profileSection') {
    profileExpanded = !profileExpanded;
    el('popup').innerHTML = profileMenu();
    hydrate(el('popup'));
    return true
  }
  if (a === 'settings') {
    await openSetting(d.id, d.sub);
    return true
  }
  if (a === 'storageSettings' || a === 'systemNotices') {
    await openSetting('system', a === 'systemNotices' ? 'notices' : 'storage');
    return true
  }
  if (a === 'settingRow') {
    const links = {
      sync: 'connect',
      verify: 'verify',
      activity: 'history',
      box: 'backups',
      metadata: 'add',
      local: 'localMenu',
      location: 'open'
    };
    if (d.id === 'box') await go({
      id: 'backups'
    });
    else if (links[d.id]) await action(links[d.id], {
      kind: 'root'
    }, n);
    else await openSetting(section, d.id);
    return true
  }
  if (a === 'profileToast' || a === 'togglePref') {
    const key = a === 'profileToast' ? 'notifications' : d.name,
      val = a === 'profileToast' ? S.prefs.notifications === false : d.value === 'true';
    if (await run('preferences', {
        name: key,
        value: val
      })) {
      render(main.scrollTop);
      if (a === 'togglePref') settings(section, settingSub)
    }
    return true
  }
  if (a === 'dropSetting') {
    if (dropChoice === d.name) {
      shutChoice();
      return true
    }
    shutChoice();
    dropChoice = d.name;
    const m = n.nextElementSibling;
    m.hidden = false;
    requestAnimationFrame(() => {
      if (m.isConnected) {
        const delta = m.getBoundingClientRect().bottom - $('.settingContent').getBoundingClientRect().bottom +
          8;
        if (delta > 0) $('.settingContent').scrollBy({
          top: delta,
          behavior: 'smooth'
        })
      }
    });
    return true
  }
  if (a === 'changeChoice') {
    shutChoice();
    if (d.name === 'language' && d.value === 'add') {
      await run('languageTemplate');
      return true
    }
    if (d.name === 'drive') {
      if (!S.root.toLowerCase().startsWith(d.value.toLowerCase()) && await run('drive', {
          drive: d.value
        })) settings(section, settingSub);
      return true
    }
    if (await run('preferences', {
        name: d.name,
        value: d.value
      })) {
      if (d.name === 'language') {
        filters = {};
        closePopup()
      }
      render(main.scrollTop);
      settings(section, settingSub)
    }
    return true
  }
  if (a === 'pickRoot') {
    const res = await run('root');
    if (res?.value) {
      render(main.scrollTop);
      await openSetting('system', 'storage')
    }
    return true
  }
  if (a === 'languageDirectory') {
    await run('languageDirectory');
    return true
  }
  if (a === 'retryArt') {
    if (await run('retryArt')) {
      cache.clear();
      artMiss.clear();
      artReported.clear();
      closeModal();
      render(main.scrollTop)
    }
    return true
  }
  if (a === 'openInbox') {
    closeModal();
    popup($('[data-act=notify]'), inbox(), 'notify');
    return true
  }
  return false
}
