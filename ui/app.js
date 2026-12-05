'use strict';
const $=s=>document.querySelector(s);
const escapeHTML=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const copy={
 subtitle:['选择游戏 · 云存档备份与上传','Spiel wählen · Cloud-Backups und Upload','Choose a game · Cloud save backup and upload'],
 about:['关于','Über','About'],accountHeading:['连接账号','Konto verbinden','Connect account'],accountTitle:['Windows Xbox 账号','Windows-Xbox-Konto','Windows Xbox account'],
 accountHelp:['先在 Xbox 应用中登录或切换账号，再读取当前账号。工具不会索取密码。','Zuerst in der Xbox-App anmelden oder das Konto wechseln, dann das aktuelle Konto laden. Das Tool fragt nicht nach deinem Passwort.','Sign in or switch accounts in the Xbox app, then read the current account. This tool does not ask for your password.'],
 connect:['读取账号与游戏列表','Konto und Spiele laden','Read account and games'],openXbox:['打开 Xbox 应用登录 / 切换账号','Xbox-App: anmelden / Konto wechseln','Open Xbox app to sign in / switch account'],
 notConnected:['尚未连接当前工具','Noch nicht mit diesem Tool verbunden','Not connected to this tool yet'],verified:['已通过微软服务器验证','Vom Microsoft-Server bestätigt','Verified by Microsoft server'],
 gamesHeading:['选择游戏','Spiel auswählen','Select game'],chooseGame:['你的游戏','Deine Spiele','Your games'],search:['搜索游戏名称或 Title ID','Nach Spielname oder Title-ID suchen','Search game name or Title ID'],
 gamesEmpty:['连接账号后显示微软返回的游戏记录。','Nach dem Verbinden erscheinen die von Microsoft gelieferten Spiele.','Connect to see game history returned by Microsoft.'],noMatches:['没有匹配的游戏','Keine passenden Spiele','No matching games'],missingMetadata:['缺少云存储参数，可导入游戏信息','Cloud-Speicherparameter fehlen; Spielinformationen importieren','Cloud metadata missing; import game information'],
 importMetadata:['导入游戏信息 JSON','Spielinformationen als JSON importieren','Import game metadata JSON'],gamesCount:['游戏 / 可选择','Spiele / auswählbar','games / selectable'],
 backupRoot:['备份根目录','Backup-Stammordner','Backup root folder'],openHistory:['打开历史备份目录','Ordner mit früheren Backups öffnen','Open backup history folder'],chooseBackups:['更改备份根目录','Backup-Stammordner ändern','Change backup root folder'],
 transferHeading:['下载与上传','Download und Upload','Download and upload'],selectFirst:['请选择一个游戏','Bitte ein Spiel auswählen','Select a game'],download:['一键下载云存档','Cloud-Spielstände herunterladen','Download cloud saves'],
 keepOpen:['操作期间请保持程序开启，游戏应完全退出。','Das Tool während des Vorgangs geöffnet lassen. Das Spiel sollte vollständig beendet sein.','Keep the app open during the operation. The game should be fully closed.'],
 localFiles:['当前本地存档','Aktueller lokaler Spielstand','Current local saves'],importZip:['导入备份 ZIP','Backup-ZIP importieren','Import backup ZIP'],importFolder:['从备份目录导入','Backup-Ordner importieren','Import backup folder'],
 emptyTitle:['下载或导入一份备份','Backup herunterladen oder importieren','Download or import a backup'],emptyHelp:['每次获取单独保存到时间戳文件夹。这里仅显示当前批次。','Jeder Download erhält einen eigenen Zeitstempelordner. Hier erscheint nur der aktuelle Satz.','Each download gets a timestamped folder. Only the current batch is shown here.'],
 openWorkspace:['打开下载目录','Download-Ordner öffnen','Open download folder'],openEditable:['打开可编辑文件目录','Ordner mit bearbeitbaren Dateien öffnen','Open editable files folder'],refresh:['刷新本地文件','Lokale Dateien aktualisieren','Refresh local files'],export:['一键导出备份 ZIP','Backup-ZIP exportieren','Export backup ZIP'],
 editingHelp:['原始备份单独保留。请修改 editable 目录中的文件，或展开存档后使用“替换本地文件”；外部编辑后刷新，再预览上传。','Das Originalbackup bleibt separat. Dateien im Ordner editable bearbeiten oder unten lokal ersetzen. Nach externer Bearbeitung aktualisieren und den Upload prüfen.','The original backup is kept separately. Edit files in the editable folder or replace them below. Refresh after external edits, then preview the upload.'],
 selectAll:['全选当前存档','Aktuelle Spielstände auswählen','Select current saves'],files:['文件','Dateien','files'],changed:['已修改','geändert','changed'],unchanged:['未修改','unverändert','unchanged'],showFiles:['展开文件','Dateien anzeigen','Show files'],replaceFile:['替换本地文件','Lokale Datei ersetzen','Replace local file'],
 uploadHeading:['上传到 Xbox 云端','In die Xbox-Cloud hochladen','Upload to Xbox cloud'],editedMode:['上传已修改的文件','Geänderte Dateien hochladen','Upload edited files'],restoreMode:['还原这份原始备份（覆盖所选云端存档）','Originalbackup wiederherstellen (ausgewählte Cloud-Spielstände überschreiben)','Restore this original backup (overwrite selected cloud saves)'],
 previewUpload:['预览并上传所选存档','Ausgewählte Spielstände prüfen und hochladen','Preview and upload selected saves'],uploadHelp:['上传前会备份当前云端版本，并检查版本冲突；完成后回读校验文件。','Vor dem Upload wird die aktuelle Cloud-Version gesichert und auf Konflikte geprüft. Danach werden die Dateien zurückgelesen und geprüft.','The current cloud version is backed up and checked for conflicts before upload. Files are read back and verified afterward.'],
 mismatch:['当前备份与所选账号或游戏不一致，不能上传。','Das Backup gehört nicht zum ausgewählten Konto oder Spiel. Upload nicht möglich.','The open backup does not match the selected account or game. Upload is unavailable.'],
 recovery:['上次上传与恢复','Letzter Upload und Wiederherstellung','Last upload and recovery'],recoveryHelp:['上传中断时先核对云端结果；写入前的备份单独保留。','Nach einer Unterbrechung zuerst das Cloud-Ergebnis prüfen. Das Backup vor dem Upload bleibt erhalten.','After an interruption, check the cloud result first. The pre-upload backup is kept separately.'],
 checkUpload:['只读核对上次上传','Letzten Upload nur lesend prüfen','Check last upload (read-only)'],openRecovery:['打开写入前备份','Backup vor dem Upload öffnen','Open pre-upload backup'],openExport:['打开最近导出目录','Letzten Exportordner öffnen','Open last export folder'],
 free:['免费开源软件，无需付费激活。警惕收费转售与恶意改包。','Kostenlose Open-Source-Software, keine kostenpflichtige Aktivierung. Vorsicht vor kostenpflichtigem Weiterverkauf und manipulierten Paketen.','Free and open source. No paid activation. Beware of paid resellers and malicious repackaging.'],
 confirmTitle:['确认上传','Upload bestätigen','Confirm upload'],confirmHelp:['请核对账号、游戏和以下文件。确认后才会写入所选云端存档。','Konto, Spiel und Dateien prüfen. Erst nach der Bestätigung werden die ausgewählten Cloud-Spielstände geschrieben.','Check the account, game, and files below. Cloud saves are written only after confirmation.'],
 cancel:['取消','Abbrechen','Cancel'],confirmUpload:['确认写入 Xbox 云端','In die Xbox-Cloud schreiben','Confirm write to Xbox cloud'],close:['关闭','Schließen','Close'],licenses:['查看随附许可','Beigefügte Lizenzen öffnen','Open bundled licenses'],
 aboutDescription:['Windows Xbox 云存档下载、原始备份、文件替换与上传工具。可选择微软账号游戏记录中的具体游戏。','Windows-Tool zum Herunterladen, Sichern, Ersetzen und Hochladen von Xbox-Cloud-Spielständen. Das Spiel wird aus dem Microsoft-Spielverlauf gewählt.','Windows tool for Xbox cloud save download, raw backup, file replacement, and upload. Choose a game from Microsoft account game history.'],
 compatibility:['适用于采用 Xbox Connected Storage 且当前账号获准访问的游戏。不同游戏可能限制存储访问；本工具不负责游戏格式解密或跨账号签名。','Für Spiele mit Xbox Connected Storage, auf die das aktuelle Konto zugreifen darf. Spiele können den Zugriff einschränken. Keine Entschlüsselung von Spielformaten oder Signierung für andere Konten.','For games using Xbox Connected Storage that allow access for the current account. Games may restrict access. This tool does not decrypt game formats or resign saves for other accounts.'],
 aboutIndependence:['本项目独立运行，不包含 GTA6 存档编辑器。Xbox 是其权利人的商标，本项目并非微软官方产品。','Eigenständige Anwendung ohne GTA6-Spielstandeditor. Xbox ist eine Marke des jeweiligen Rechteinhabers; dies ist kein offizielles Microsoft-Produkt.','Runs independently and does not include a GTA6 save editor. Xbox is a trademark of its owner; this is not an official Microsoft product.'],
 desktopRequired:['此操作需要桌面程序。','Dieser Vorgang erfordert die Desktop-App.','This action requires the desktop app.'],failed:['操作未完成：','Vorgang nicht abgeschlossen:','Operation incomplete:'],
 selectContainers:['请至少选择一个存档容器。','Mindestens einen Spielstand auswählen.','Select at least one save container.'],connecting:['连接账号并读取游戏','Konto verbinden und Spiele lesen','Connecting account and reading games'],downloading:['正在下载存档','Spielstände werden heruntergeladen','Downloading saves'],uploading:['正在上传存档','Spielstände werden hochgeladen','Uploading saves'],processing:['正在处理本地文件','Lokale Dateien werden verarbeitet','Processing local files'],
 downloadDone:['下载完成，已打开当前批次：','Download abgeschlossen. Aktueller Satz:','Downloaded. Current batch:'],importDone:['备份已导入：','Backup importiert:','Backup imported:'],exportDone:['备份 ZIP 已保存：','Backup-ZIP gespeichert:','Backup ZIP saved:'],
 uploadDone:['上传完成，所选容器的文件已回读校验。','Upload abgeschlossen. Dateien der ausgewählten Container wurden zurückgelesen und geprüft.','Upload complete. Files in the selected containers were read back and verified.'],refreshWarning:['上传已验证，但本地引用刷新未完成；下次修改前请重新下载。','Upload bestätigt, lokale Referenz aber nicht erneuert. Vor weiteren Änderungen erneut herunterladen.','Upload verified, but the local reference refresh failed. Download again before further edits.'],
 lockWarning:['云端写入已完成，但释放锁未获确认。请勿立即重复上传。','Cloud-Schreibvorgang abgeschlossen, Freigabe der Sperre jedoch nicht bestätigt. Nicht sofort erneut hochladen.','Cloud write completed, but lock release was not confirmed. Do not immediately repeat the upload.'],
 checked:['云端内容与上次上传一致，回读校验通过。','Cloud-Inhalt entspricht dem letzten Upload; Rückleseprüfung erfolgreich.','Cloud contents match the last upload and passed readback verification.'],notChecked:['尚不能确认上次上传全部完成。请保留写入前备份，不要盲目重复上传。','Der letzte Upload konnte nicht vollständig bestätigt werden. Backup behalten und nicht ungeprüft erneut hochladen.','The last upload is not fully verified. Keep the pre-upload backup and do not blindly repeat it.'],
 refreshDone:['本地文件状态已刷新。','Lokaler Dateistatus aktualisiert.','Local file status refreshed.'],connectedDone:['账号与游戏列表已读取。请选择具体游戏。','Konto und Spiele geladen. Bitte ein Spiel wählen.','Account and games loaded. Select a game.'],workspaceInvalid:['上次工作目录缺失或未通过校验，请重新导入或下载。','Der letzte Arbeitsordner fehlt oder ist ungültig. Erneut importieren oder herunterladen.','The previous workspace is missing or invalid. Import or download again.'],
 starting:['准备操作','Vorgang vorbereiten','Preparing operation'],account:['验证 Xbox 应用账号','Xbox-App-Konto bestätigen','Verifying Xbox app account'],games:['读取游戏记录','Spielverlauf lesen','Reading game history'],
 ListContainers:['读取存档列表','Spielstandliste lesen','Reading save list'],ReadManifest:['读取文件清单','Dateiliste lesen','Reading file manifest'],DownloadAtom:['下载原始文件','Originaldateien herunterladen','Downloading raw files'],AcquireLock:['获取云端写入锁','Cloud-Schreibsperre anfordern','Acquiring cloud write lock'],IndependentBackupVerified:['写入前备份已验证','Backup vor dem Schreiben geprüft','Pre-upload backup verified'],
 GetBlobUri:['准备上传文件','Dateiupload vorbereiten','Preparing file upload'],UploadBlocks:['上传文件数据块','Dateiblöcke hochladen','Uploading file blocks'],CommitAtom:['提交新文件对象','Neue Dateiobjekte übernehmen','Committing new file objects'],BeforeUpdateSavedGame:['检查云端版本','Cloud-Version prüfen','Checking cloud version'],UpdateSavedGame:['更新存档文件引用','Spielstandreferenzen aktualisieren','Updating save file references'],CloudReadbackVerified:['回读校验通过','Rückleseprüfung erfolgreich','Readback verified'],ReleaseLock:['释放云端锁','Cloud-Sperre freigeben','Releasing cloud lock'],Preflight:['检查上传条件','Upload-Voraussetzungen prüfen','Checking upload conditions'],Complete:['操作完成','Vorgang abgeschlossen','Operation complete'],uploadMode:['操作模式','Modus','Mode']
};
let language=localStorage.getItem('xst-language')||'zh-CN';if(!['zh-CN','de','en'].includes(language))language='zh-CN';
const tr=key=>copy[key]?.[['zh-CN','de','en'].indexOf(language)]??key;
let state=null,pending=false,preview=null,lastJob='',selected=new Set(),workspaceKey=null;
function show(message,kind='success'){const el=$('#result');el.hidden=false;el.className='result'+(kind==='success'?'':' '+kind);el.textContent=message;}
async function api(route,body){
 const response=await fetch('/api/'+route,body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
 const value=await response.json();if(!response.ok)throw new Error(value.error||response.statusText);return value;
}
function run(fn){return async(...args)=>{if(pending)return;pending=true;renderBusy();try{await fn(...args);}catch(e){show(tr('failed')+' '+e.message,'error');}finally{pending=false;renderBusy();}};}
async function native(method,...args){if(!window.pywebview?.api?.[method])throw new Error(tr('desktopRequired'));return window.pywebview.api[method](...args);}
function sameTarget(a,b){return a&&b&&['xuid','title_id','scid','pfn'].every(k=>String(a[k])===String(b[k]));}
function size(bytes){return new Intl.NumberFormat(language,{maximumFractionDigits:2}).format(bytes>=1048576?bytes/1048576:bytes/1024)+(bytes>=1048576?' MB':' KB');}
function translate(){
 document.documentElement.lang=language;$('#language').value=language;
 document.querySelectorAll('[data-t]').forEach(e=>e.textContent=tr(e.dataset.t));
 document.querySelectorAll('[data-placeholder]').forEach(e=>e.placeholder=tr(e.dataset.placeholder));
 if(state)render();
}
function renderGames(){
 if(!state)return;const filter=$('#game-search').value.trim().toLowerCase();
 const games=state.games.filter(g=>(g.name+' '+g.id).toLowerCase().includes(filter));
 $('#games').innerHTML=games.map(g=>`<button class="game-item ${state.selectedGame?.title_id===g.id?'active':''}" data-game="${escapeHTML(g.id)}" ${!g.ready||state.job.status==='running'?'disabled':''}><strong>${escapeHTML(g.name)}</strong><small>${escapeHTML(g.devices.join(' · '))} · ${escapeHTML(g.id)}</small>${!g.ready?`<small>${tr('missingMetadata')}</small>`:''}</button>`).join('')||`<p class="hint">${tr(state.account?'noMatches':'gamesEmpty')}</p>`;
 $('#games-count').textContent=state.games.length?`${state.games.length} / ${state.games.filter(g=>g.ready).length} ${tr('gamesCount')}`:'';
}
function renderFiles(){
 if(workspaceKey!==state.workspace){selected=new Set(state.containers.map(c=>c.name));workspaceKey=state.workspace;}
 const has=!!state.workspace;$('#workspace-empty').hidden=has;$('#workspace-content').hidden=!has;
 $('#workspace-game').textContent=state.workspaceTarget?state.workspaceTarget.name+' · '+state.workspaceTarget.title_id:'';
 $('#workspace-path').textContent=state.workspace||'';
 $('#file-count').textContent=`${state.containers.reduce((n,c)=>n+c.files.length,0)} ${tr('files')} · ${state.containers.reduce((n,c)=>n+c.changed,0)} ${tr('changed')}`;
 $('#containers').innerHTML=state.containers.map(c=>`<article class="container"><div class="container-head"><label><input type="checkbox" data-container="${escapeHTML(c.name)}" ${selected.has(c.name)?'checked':''}><div><strong>${escapeHTML(c.displayName)}</strong><small>${escapeHTML(c.name)}</small>${c.savedAt?`<small>${escapeHTML(c.savedAt)}</small>`:''}</div></label><span class="badge ${c.changed?'changed':''}">${c.changed?c.changed+' '+tr('changed'):tr('unchanged')}</span></div><details><summary>${tr('showFiles')} · ${c.files.length}</summary>${c.files.map(f=>`<div class="file"><div><strong>${escapeHTML(f.name)}</strong><small>${size(f.size)} · ${f.changed?tr('changed'):tr('unchanged')}</small><small>${escapeHTML(f.path)}</small></div><button data-replace-container="${escapeHTML(c.name)}" data-replace-name="${escapeHTML(f.name)}">${tr('replaceFile')}</button></div>`).join('')}</details></article>`).join('');
 $('#select-all').checked=!!state.containers.length&&state.containers.every(c=>selected.has(c.name));
}
function renderBusy(){
 const busy=pending||state?.job.status==='running';
 document.querySelectorAll('[data-busy]').forEach(e=>e.disabled=!!busy);
 if(!state)return;
 $('#download').disabled=!!busy||!state.account||!state.selectedGame;
 $('#preview-upload').disabled=!!busy||!sameTarget(state.workspaceTarget,state.selectedGame)||!state.account||state.workspaceTarget?.xuid!==state.account.xuid||!selected.size;
 $('#refresh').disabled=$('#export').disabled=!!busy||!state.workspace;
 $('#import-metadata').disabled=!!busy||!state.account;
 $('#check-upload').disabled=!!busy||!state.lastJournal||!state.account;
 $('#open-recovery').disabled=!state.lastJournal;
 document.querySelectorAll('[data-replace-container],[data-container]').forEach(e=>e.disabled=!!busy);
}
function render(){
 $('#account').innerHTML=state.account?`<span class="verified"></span>${escapeHTML(state.account.gamertag)}<small>${tr('verified')} · XUID ${escapeHTML(state.account.xuid)}</small>`:tr('notConnected');
 $('#game-title').textContent=state.selectedGame?.name||tr('selectFirst');
 $('#game-meta').textContent=state.selectedGame?`Title ID ${state.selectedGame.title_id} · ${state.selectedGame.pfn}`:'';
 $('#backup-path').textContent=state.backupRoot;
 $('#upload-target').textContent=state.selectedGame?state.account?.gamertag+' → '+state.selectedGame.name:'';
 $('#upload-help').textContent=state.workspace&&state.selectedGame&&!sameTarget(state.workspaceTarget,state.selectedGame)?tr('mismatch'):tr('uploadHelp');
 $('#last-export').textContent=state.lastExport?tr('exportDone')+' '+state.lastExport:'';$('#open-export').hidden=!state.lastExport;
 renderGames();renderFiles();renderBusy();renderJob(state.job);
}
function renderJob(job){
 $('#job-panel').hidden=job.status!=='running';
 $('#job-title').textContent=tr(job.kind==='connect'?'connecting':job.kind==='download'?'downloading':job.kind==='upload'?'uploading':'processing');
 $('#job-stage').textContent=tr(job.stage||'starting');
}
async function refresh(){state=await api('state');render();}
async function poll(){
 try{
  const job=await api('job');if(state){state.job=job;renderBusy();renderJob(job);}
  const key=job.id+':'+job.status;
  if(job.id&&job.status!=='running'&&key!==lastJob){
   lastJob=key;await refresh();
   if(job.status==='error'){show(tr('failed')+' '+job.message,'error');return;}
   const result=job.result||{};
   if(job.kind==='connect')show(tr('connectedDone'));
   if(job.kind==='download'||job.kind==='import'){
    show(tr(job.kind==='download'?'downloadDone':'importDone')+'\n'+result.path);
    $('#workspace-heading').scrollIntoView({behavior:'smooth',block:'start'});
   }
   if(job.kind==='refresh')show(tr('refreshDone'));
   if(job.kind==='export')show(tr('exportDone')+'\n'+result.path);
   if(job.kind==='upload')show(tr(result.warning?'refreshWarning':result.lockWarning?'lockWarning':'uploadDone')+'\n'+(result.before||''),result.warning||result.lockWarning?'warning':'success');
   if(job.kind==='check')show(tr(result.cloud_verified?'checked':'notChecked'),result.cloud_verified?'success':'warning');
  }
 }catch(e){show(tr('failed')+' '+e.message,'error');}
}
$('#language').onchange=()=>{language=$('#language').value;localStorage.setItem('xst-language',language);translate();};
$('#connect').onclick=run(()=>api('connect',{}));
$('#open-xbox').onclick=run(()=>native('open_xbox'));
$('#game-search').oninput=renderGames;
$('#games').onclick=run(async e=>{const b=e.target.closest('[data-game]');if(b&&!b.disabled){await api('select',{id:b.dataset.game});await refresh();}});
$('#import-metadata').onclick=run(async()=>{await native('import_metadata');await refresh();});
$('#download').onclick=run(()=>api('download',{}));
$('#import-zip').onclick=run(()=>native('import_backup',false));$('#import-folder').onclick=run(()=>native('import_backup',true));
$('#refresh').onclick=run(()=>api('refresh',{}));$('#export').onclick=run(()=>api('export',{}));
for(const [id,kind]of [['open-history','backups'],['open-workspace','workspace'],['open-editable','editable'],['open-export','export'],['open-recovery','recovery']])$('#'+id).onclick=run(()=>native('open_folder',kind));
$('#choose-backups').onclick=run(async()=>{await native('choose_backups');await refresh();});
$('#select-all').onchange=()=>{selected=new Set($('#select-all').checked?state.containers.map(c=>c.name):[]);renderFiles();renderBusy();};
$('#containers').onchange=e=>{const c=e.target.closest('[data-container]');if(c){if(c.checked)selected.add(c.dataset.container);else selected.delete(c.dataset.container);renderBusy();}};
$('#containers').onclick=run(async e=>{const b=e.target.closest('[data-replace-container]');if(b){await native('replace_file',b.dataset.replaceContainer,b.dataset.replaceName);await refresh();}});
$('#preview-upload').onclick=run(async()=>{
 if(!selected.size)throw new Error(tr('selectContainers'));
 preview=await api('preview',{containers:[...selected],mode:$('input[name=mode]:checked').value});
 $('#plan-summary').innerHTML=`<div class="target-summary"><strong>${escapeHTML(state.account.gamertag)} · XUID ${escapeHTML(preview.target.xuid)}</strong><strong>${escapeHTML(preview.target.name)}</strong><p class="path">Title ID ${escapeHTML(preview.target.title_id)} · ${escapeHTML(preview.target.pfn)}</p><p>${tr('uploadMode')}: ${tr(preview.mode==='restore'?'restoreMode':'editedMode')}</p></div>${preview.containers.map(c=>`<article><strong>${escapeHTML(c.displayName)}</strong><p class="path">${escapeHTML(c.name)}</p><ul>${c.files.map(f=>`<li>${escapeHTML(f.name)} · ${size(f.size)}</li>`).join('')}</ul></article>`).join('')}`;
 $('#confirm-upload').showModal();
});
$('#cancel-upload').onclick=()=>{$('#confirm-upload').close();preview=null;};
$('#confirm-button').onclick=run(async()=>{if(!preview)return;const id=preview.id;preview=null;$('#confirm-upload').close();await api('upload',{id});});
$('#check-upload').onclick=run(()=>api('check-upload',{}));
$('#about-button').onclick=()=>$('#about').showModal();$('#close-about').onclick=()=>$('#about').close();
$('#licenses').onclick=run(()=>native('open_licenses'));
translate();run(async()=>{await refresh();if(state.warning==='workspace_invalid')show(tr('workspaceInvalid'),'warning');})();
setInterval(poll,700);
