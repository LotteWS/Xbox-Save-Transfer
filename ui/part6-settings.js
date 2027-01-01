let section = 'account',
  settingSub = '',
  disks = [],
  dropChoice = '',
  profileExpanded = false;
const sections = () => ({
  account: tr("帐户"),
  devices: tr("设备与连接"),
  system: tr("系统"),
  games: tr("游戏与存档"),
  app: tr("应用"),
  ease: tr("辅助功能"),
  labs: tr("实验性功能")
});
const toggle = value => '<span class="toggle' + (value ? ' on' : '') + '" aria-hidden="true"></span>';
const toggler = (name, label, defaultOn = false) => btn('togglePref', '<span class="grow">' + esc(label) +
  '</span>' + toggle(S.prefs[name] ?? defaultOn), 'long', {
    name,
    value: !(S.prefs[name] ?? defaultOn)
  });
const option = (label, action, params = {}, icon = 'next') => btn(action, '<span class="grow">' + esc(label) +
  '</span>' + ic(icon), 'long', params);
const groupBox = (label, description, body = '') => '<section class="settingBox">' + (label ? '<strong>' + esc(
  label) + '</strong>' : '') + (description ? '<p>' + esc(description) + '</p>' : '') + body + '</section>';

function profileMenu() {
  let game = sortedRecent()[0],
    quantity = S.games.reduce((n, g) => n + g.backups, 0);
  return '<div class="profileCover">' + (game ? art(game, 'hero') : '') + '</div>' + btn('settings', avatar() +
      '<span class="grow truncate">' + esc(S.alias || tr("未连接")) + '</span>', 'profileHero', {
        id: 'account'
      }) +
    menuEntry('profileSection', ctx(), {}, ic('drop'), '', false, 'profileState' + (profileExpanded ? ' active' :
      '')) +
    (profileExpanded ? '<div class="modeChoices">' + menuEntry('connect', tr("刷新账号与游戏库")) + '</div>' : '') +
    '<div class="profileNumbers">' + btn('nav', '<strong class="row">' + ic('library') + S.games.length +
      "</strong><small>" + esc(tr("游戏")) + "</small>", '', {
        page: 'library'
      }) +
    btn('nav', '<strong class="row">' + ic('box') + quantity + "</strong><small>" + esc(tr("备份")) + "</small>",
    '', {
      page: 'backups'
    }) +
    btn('history', '<strong class="row">' + ic('task') + S.notifications.filter(x => queueKinds.has(x.operation))
      .length + "</strong><small>" + esc(tr("操作记录")) + "</small>") + '</div>' +
    menuEntry('settings', tr("设备与连接"), {
      id: 'devices'
    }, ic('next')) + menuEntry('settings', tr("设置"), {
      id: 'account'
    }) +
    menuEntry('connect', tr("刷新游戏库")) + menuEntry('open', tr("打开备份目录"), {
      kind: 'root'
    }, ic('external')) +
    menuEntry('settings', tr("帮助和反馈"), {
      id: 'help'
    }, ic('next')) + hr +
    menuEntry('profileToast', tr("操作结果提示"), {}, toggle(S.prefs.notifications !== false))
}

function sectionChoices() {
  return {
    account: [
      ['profile', 'user', tr("查看个人资料")],
      ['sync', 'refresh', tr("重新读取账号与游戏")],
      ['privacy', 'lock', tr("隐私和安全")],
      ['activity', 'history', tr("操作记录")],
      ['box', 'box', tr("管理备份")],
      ['location', 'folder', tr("打开备份目录")],
      ['support', 'help', tr("帮助和反馈")]
    ],
    devices: [
      ['connection', 'game', tr("Xbox 连接")],
      ['storage', 'drive', tr("本机存储")],
      ['verify', 'refresh', tr("检查账号")]
    ],
    system: [
      ['notices', 'bell', tr("通知")],
      ['screen', 'desktop', tr("显示")],
      ['storage', 'drive', tr("存档和存储")],
      ['art', 'grid', tr("游戏图片")],
      ['language', 'world', tr("语言和区域")],
      ['boot', 'bag', tr("应用启动")],
      ['about', 'info', tr("关于")]
    ],
    games: [
      ['library', 'library', tr("游戏库")],
      ['storage', 'drive', tr("备份和存储")],
      ['metadata', 'add', tr("添加游戏信息")],
      ['local', 'edit', tr("本机文件")],
      ['write', 'upload', tr("发送与恢复")]
    ],
    app: [
      ['boot', 'bag', tr("启动和退出")],
      ['language', 'world', tr("语言和区域")],
      ['notices', 'bell', tr("操作提示")],
      ['about', 'info', tr("关于")]
    ],
    ease: [
      ['motion', 'play', tr("动画效果")],
      ['keys', 'desktop', tr("键盘导航")],
      ['notices', 'bell', tr("操作提示")]
    ],
    help: [
      ['guide', 'help', tr("使用帮助")],
      ['feedback', 'chat', tr("反馈问题")],
      ['about', 'info', tr("关于")]
    ]
  }
}

function choice(name, items, selected) {
  const active = items.find(t => t.id === selected);
  return '<div class="selectSetting">' + btn('dropSetting', '<span class="grow">' + esc(active?.label || '—') + (
      active?.sub ? '<small>' + esc(active.sub) + '</small>' : '') + '</span>' + ic('drop'), 'choice', {
      name
    }) +
    '<div class="menu scroll" hidden>' + items.map(t => menuEntry('changeChoice', t.label, {
      name,
      value: t.id
    }, selected === t.id ? ic('check') : '', t.icon || '', false, selected === t.id ? 'selected' : '')).join('') +
    '</div></div>'
}

function diskBlock() {
  const drive = disks.find(t => S.root.toLowerCase().startsWith(t.root.toLowerCase()));
  const items = disks.map(t => ({
    id: t.root,
    label: '(' + t.root.slice(0, 2) + ')',
    sub: unit(t.free) + tr(" 剩余磁盘空间")
  }));
  return groupBox(tr("存档备份"), tr("更改此应用保存新存档和备份的位置。"), choice('drive', items, drive?.root) +
      '<div class="row"><span class="directory grow">' + esc(S.root) + '</span>' + btn('pickRoot', tr("更改文件夹"),
        'neutral') + '</div>' +
      option(tr("打开备份目录"), 'open', {
        kind: 'root'
      }, 'external')) +
    groupBox(tr("已有备份"), tr("更改目录后仍能从列表打开原有的备份。正在追加下载的批次继续使用原目录。"), option(tr("按游戏查看备份"), 'nav', {
      page: 'backups'
    })) +
    groupBox(tr("存储环境"), ctx() + ' · ' + (S.alias || '—'))
}

function languageBlock() {
  const languages = S.languages;
  const items = languages.choices.map(c => ({
    id: c.code,
    label: c.name
  }));
  items.push({
    id: 'add',
    label: tr("添加语言"),
    icon: 'add'
  });
  return groupBox(tr("语言"), tr("Xbox Save Transfer 中使用的显示语言。"), choice('language', items, languages.current)) +
    groupBox(tr("自定义语言"), tr("选择“添加语言”打开模板。保存文件后重新启动应用，新语言会出现在列表中。"),
      '<div class="row directory"><span class="grow">' + esc(languages.directory) + '</span></div>' + option(tr(
        "打开语言目录"), 'languageDirectory', {}, 'external')) +
    (languages.invalid.length ? groupBox(tr("语言文件未载入"), languages.invalid.join(' · ')) : '')
}

function preferencePage(key) {
  const s = S.prefs;
  switch (key) {
    case 'profile':
      return groupBox(tr("当前帐户"), S.alias || tr("未连接"), option(tr("刷新游戏库"), 'connect')) +
        groupBox(tr("存储环境"), ctx(), option(tr("检查账号"), 'verify'));
    case 'connection':
      return groupBox(tr("Xbox 连接"), ctx(), option(tr("检查账号和游戏库"), 'connect')) + groupBox(tr("游戏信息"), tr(
        "游戏库按账号保留已获取的游戏。再次获取会更新游戏信息。"));
    case 'privacy':
      return groupBox(tr("本机数据"), tr("游戏信息、存档副本与通知保存在此电脑。图片查询不发送存档内容。")) +
        groupBox(tr("反馈"), tr("在通知详情中复制诊断信息。发送给他人前请检查其中的游戏名、容器名和文件名。"));
    case 'notices':
      return groupBox(tr("通知"), tr("任务结果保存在右上角的通知中。关闭提示后仍可查看记录。"), toggler('notifications', tr("显示操作结果提示"), true)) +
        groupBox(tr("传输记录"), '', option(tr("打开队列"), 'history'));
    case 'library':
    case 'screen':
      return groupBox(tr("游戏库"), '', toggler('showHidden', tr("显示隐藏的游戏")) + toggler('collapsed', tr("收起侧边栏"))) +
        groupBox(tr("查看方式"), '', choice('view', [{
          id: 'grid',
          label: tr("网格视图")
        }, {
          id: 'list',
          label: tr("列表视图")
        }], s.view || 'grid'));
    case 'storage':
      return diskBlock();
    case 'art':
      return groupBox(tr("图片来源"), tr(
          "根据 Xbox 游戏历史中的游戏标识查询微软目录。缺图的 Win32 游戏会按公开游戏名依次查询 Steam 和 Lutris，只采用唯一同名的 Windows 条目。")) +
        groupBox(tr("图片缓存"), tr("头像和列表图片仅在内存中使用。有本地备份的游戏会缓存封面，更新时覆盖旧图。"), option(tr("重新获取缺失图片"), 'retryArt'));
    case 'language':
      return languageBlock();
    case 'boot':
      return groupBox(tr("启动行为"), '', toggler('autoConnect', tr("启动时自动验证 Xbox 账号"), true) + toggler(
        'confirmExit', tr("退出前询问")));
    case 'motion':
      return groupBox(tr("动画效果"), '', choice('motion', [{
        id: 'auto',
        label: tr("跟随系统")
      }, {
        id: 'on',
        label: tr("打开")
      }, {
        id: 'off',
        label: tr("关闭")
      }], s.motion || 'auto'));
    case 'keys':
      return groupBox(tr("键盘导航"), tr("Tab / Shift + Tab · 切换焦点")) + groupBox(tr("搜索"), 'Ctrl + F') + groupBox(tr(
        "后退和前进"), 'Alt + ← / →') + groupBox(tr("返回或关闭"), 'Esc') + groupBox(tr("保存文件"), 'Ctrl + S');
    case 'write':
      return groupBox(tr("发送更改"), tr("选择存档后可编辑本地副本。预览确认后只发送所选的更改，写入前生成备份，完成后进行回读核对。")) + groupBox(tr("恢复备份"), tr(
        "在回读批次中选择恢复上次发送前的备份，或从更多选项中选择其他备份。"));
    case 'guide':
      return groupBox(tr("选择游戏"), tr("在主页点击“现在获取”，选择游戏和存档并下载，再从“操作”打开本地批次。")) + groupBox(tr("本机编辑"), tr(
        "可直接选择本机文件、文件夹和 ZIP，编辑后另存为新文件。")) + groupBox(tr("文件格式"), tr(
        "支持通用文本和十六进制编辑。游戏专用的格式、校验和及其他文件依赖需要由相应的游戏工具处理。"));
    case 'feedback':
      return groupBox(tr("反馈问题"), tr("打开右上角通知，选中发生问题的记录并复制诊断信息。请核对内容后再自行分享。"), option(tr("打开通知"), 'openInbox')) +
        groupBox(tr("版本"), 'Xbox Save Transfer ' + S.version);
    case 'about':
      return groupBox('Xbox Save Transfer', S.version) + groupBox(tr("Xbox 存档库"), 'Windows · ' + S.architecture +
        ' · ' + ctx()) + groupBox(tr("Windows 连接组件"), 'LotteWS / Xbox-Save-Transfer') + groupBox(tr("第三方许可"),
        'GPL-3.0 · ' + 'THIRD-PARTY-NOTICES.md');
    default:
      return ''
  }
}

function settings(id = 'account', sub = '') {
  section = id;
  settingSub = sub;
  dropChoice = '';
  const items = sectionChoices()[id] || [],
    label = sections()[id] || tr("帮助和反馈"),
    choice = items.find(v => v[0] === sub);
  const rail = '<div class="settingRail"><div class="row settingUser">' + avatar() + '<strong class="truncate">' +
    esc(S.alias || tr("未连接")) + '</strong></div>' +
    Object.entries(sections()).map(([k, name]) => btn('settings', esc(name), k === id ? 'active' : '', {
      id: k
    })).join('') +
    '<span class="grow"></span>' + btn('settings', ic('external') + tr("帮助"), '', {
      id: 'help',
      sub: 'guide'
    }) + btn('settings', ic('chat') + tr("反馈"), '', {
      id: 'help',
      sub: 'feedback'
    }) + '</div>';
  const content = id === 'labs' ? labSettings(label) : sub ? '<div class="crumb">' + btn('settings', ic('left'), 'square', {
      id
    }, tr("返回")) + btn('settings', esc(label), '', {
      id
    }) + ic('next') + '<span>' + esc(choice?.[2] || sub) + '</span></div><div class="subContent">' + preferencePage(
      sub) + '</div>' :
    '<h1 id="dialogtitle">' + esc(label) + '</h1><div class="rowGroup">' + items.map(([key, icon, title]) => btn(
      'settingRow', ic(icon) + '<span class="grow">' + esc(title) + '</span>' + ic(key === 'location' ?
        'external' : 'next'), 'settingRow', {
        id: key
      })).join('') + '</div>';
  closePopup();
  hideTip();
  dialogState = 'settings';
  el('modal').innerHTML = '<section class="dialog settings" role="dialog" aria-modal="true" aria-label="' + esc(
      label) + '" tabindex="-1">' + rail +
    '<div class="settingContent scroll' + (sub ? ' subSettings' : '') + '">' + content + '</div>' + btn('dismiss',
      ic('close'), 'square closeSetting', {}, tr("关闭")) + '</section>';
  $('.settings').focus({
    preventScroll: true
  })
}
