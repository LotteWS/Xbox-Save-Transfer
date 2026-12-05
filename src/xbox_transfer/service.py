import base64
import json
import os
import shutil
import threading
import uuid
from datetime import datetime
from pathlib import Path
import httpx
from .backup import backup,verify
from .common import ToolError,read_json,write_json,target_metadata
from .discovery import discover
from .native_bridge import NativeBroker,NativeIdentity,NativeRoutingTransport
from .storage import Storage
from .transport import Audit,Transport
from . import workspaces,uploads


class ProgressAudit(Audit):
    def __init__(self,service):super().__init__(environment='microsoft-live',strategy='native');self.service=service
    def emit(self,**fields):
        if fields.get('stage') not in (None,'TargetContext'):self.service.stage(fields['stage'])


class Service:
    def __init__(self,root):
        self.root=Path(root).resolve();self.root.mkdir(parents=True,exist_ok=True)
        path=self.root/'settings.json';self.settings=read_json(path) if path.exists() else {}
        self.lock=threading.RLock();self.job={'status':'idle'};self.account=None;self.games=[];self.game=None
        self.current=None;self.current_target=None;self.inventory=[];self.window=None;self.plans={};self.last_journal=self.settings.get('lastJournal');self.warning=None
        if self.settings.get('current'):
            try:self.set_current(Path(self.settings['current']),persist=False)
            except (OSError,ValueError,ToolError):self.warning='workspace_invalid'

    def persist(self):write_json(self.root/'settings.json',self.settings)
    def backup_root(self):return Path(self.settings.get('backupRoot') or self.root/'backups').resolve()
    def new_folder(self,kind,target=None):
        target=target or self.game
        group=workspaces.safe_name(target['name'])[:48]+'-'+target['title_id'] if target else 'imports'
        folder=self.backup_root()/group/(datetime.now().strftime('%Y-%m-%d_%H-%M-%S_%f')+'-'+kind)
        folder.parent.mkdir(parents=True,exist_ok=True)
        return folder
    def stage(self,value):
        with self.lock:self.job['stage']=value
    def start(self,kind,fn):
        with self.lock:
            if self.job.get('status')=='running':raise ToolError('busy')
            self.job={'id':uuid.uuid4().hex,'kind':kind,'status':'running','stage':'starting'}
        def worker():
            try:
                result=fn()
                with self.lock:self.job.update(status='done',stage='done',result=result)
            except Exception as exc:
                message=str(exc) if isinstance(exc,ToolError) else type(exc).__name__
                with self.lock:self.job.update(status='error',message=message,lastJournal=self.last_journal)
        threading.Thread(target=worker,daemon=True).start()
        return {'ok':True}
    def require_idle(self):
        if self.job.get('status')=='running':raise ToolError('busy')

    def state(self):
        with self.lock:
            return {'version':'1.0.0','account':self.account,'games':self.games,'selectedGame':self.game,
                    'job':dict(self.job),'workspace':str(self.current) if self.current else None,
                    'workspaceTarget':self.current_target,
                    'containers':self.inventory,'backupRoot':str(self.backup_root()),'lastExport':self.settings.get('lastExport'),
                    'lastJournal':self.last_journal,'warning':self.warning}

    def connect(self):
        self.stage('account');self.account=None;self.games=[];self.game=None;self.plans.clear()
        broker=NativeBroker()
        try:
            self.account={'xuid':broker.state['xuid'],'gamertag':broker.state.get('gamertag') or 'Xbox','verified':True}
            self.stage('games');self.games=discover(broker)
            if self.current:
                current=verify(self.current)['target']
                match=next((g for g in self.games if g['ready'] and uploads.same_target(g['target'],current)),None)
                if match:self.game=match['target']
            return {'count':len(self.games),'ready':sum(g['ready'] for g in self.games)}
        finally:broker.close()

    def select_game(self,identifier):
        self.require_idle();game=next((g for g in self.games if g['id']==identifier),None)
        if not self.account or not game or not game['ready']:raise ToolError('Select a game with cloud storage metadata')
        self.game=game['target'];self.plans.clear()
        return {'ok':True}

    def import_metadata(self,path):
        self.require_idle()
        if not self.account:raise ToolError('Connect and verify the Xbox account first')
        if Path(path).stat().st_size>1024*1024:raise ToolError('Metadata file is too large')
        target=target_metadata(read_json(path))
        if target['xuid'] and target['xuid']!=self.account['xuid']:raise ToolError('Metadata belongs to another Xbox account')
        target['xuid']=self.account['xuid']
        item={'id':target['title_id'],'name':target['name'],'devices':[],'ready':True,'target':target,'manual':True}
        self.games=[g for g in self.games if g['id']!=item['id']]+[item];self.game=target;self.plans.clear()
        return {'ok':True}

    def connection(self,target=None):
        target=target or self.game
        if not self.account or not target:raise ToolError('Connect an Xbox account and select a game first')
        if target['xuid']!=self.account['xuid']:raise ToolError('The game belongs to another account')
        self.stage('account');broker=NativeBroker(target);audit=ProgressAudit(self)
        client=httpx.Client(transport=NativeRoutingTransport(broker),timeout=40,trust_env=False,
            event_hooks={'request':[audit.request_hook],'response':[audit.response_hook]})
        http=Transport(audit,client=client)
        try:return Storage(http,NativeIdentity(broker),target),http
        except Exception:http.close();raise

    def set_current(self,path,persist=True):
        path=Path(path).resolve();_,b=workspaces.load(path);inventory=workspaces.describe(path)
        with self.lock:
            self.current=path;self.current_target=b['target'];self.inventory=inventory;self.plans.clear();self.warning=None
            self.settings['current']=str(path)
            if persist:self.persist()

    def download(self):
        target=dict(self.game or {});folder=self.new_folder('download',target)
        storage,http=self.connection(target)
        try:
            result=backup(storage,folder);workspaces.create(folder);self.set_current(folder)
            return {'path':str(folder),'count':len(result['containers'])}
        finally:http.close()

    def import_workspace(self,path):
        path=Path(path).resolve()
        if path.is_file() and path.suffix.lower()=='.zip':root=workspaces.import_zip(path,self.new_folder('import'))
        else:
            root=path.parent if path.is_file() else path
            destination=self.new_folder('import')
            root=workspaces.copy_workspace(root,destination)
        self.set_current(root)
        target=verify(root)['target']
        if self.account and self.account['xuid']==target['xuid']:
            match=next((g for g in self.games if g['ready'] and uploads.same_target(g['target'],target)),None)
            if match:self.game=match['target']
        return {'path':str(root),'count':len(self.inventory)}

    def refresh_files(self):
        if not self.current:raise ToolError('Open or download a backup first')
        self.inventory=workspaces.describe(self.current);return {'count':sum(c['changed'] for c in self.inventory)}

    def replace_file(self,container_name,file_name,path):
        self.require_idle()
        if not self.current:raise ToolError('Open a backup first')
        w,b=workspaces.load(self.current)
        container=next((c for c in w['containers'] if c['name']==container_name),None)
        file=next((f for f in container['files'] if f['name']==file_name),None) if container else None
        if not file:raise ToolError('Unknown selected file')
        destination=workspaces.safe_file(self.current,file['path'])
        if Path(path).resolve()==destination:return {'ok':True}
        temp=destination.with_name(destination.name+'.'+uuid.uuid4().hex+'.tmp')
        try:shutil.copyfile(path,temp);os.replace(temp,destination)
        finally:temp.unlink(missing_ok=True)
        self.refresh_files();self.plans.clear();return {'ok':True}

    def export(self,destination=None):
        if not self.current:raise ToolError('Open a backup first')
        if destination is None:
            folder=self.new_folder('local-backup',self.current_target);folder.mkdir(exist_ok=False)
            destination=folder/(folder.name+'.zip')
        path=workspaces.export_zip(self.current,destination)
        self.settings['lastExport']=str(path);self.persist()
        return {'path':str(path)}

    def preview_upload(self,containers,mode):
        self.require_idle()
        if not self.current or not self.account or not self.game:raise ToolError('Connect an Xbox account, select its game, and open a backup')
        target=verify(self.current)['target']
        if not uploads.same_target(target,self.game):raise ToolError('The open backup belongs to another account or game')
        folder=self.root/'uploads'/uuid.uuid4().hex;plan=uploads.prepare(self.current,containers,mode,folder)
        self.plans[plan['id']]=folder
        return {'id':plan['id'],'target':plan['target'],'mode':mode,'containers':[{'name':c['name'],'displayName':c['displayName'],
            'files':[{'name':a['name'],'size':a['size'],'sha256':a['sha256']} for a in c['changes']]} for c in plan['containers']]}

    def upload(self,identifier):
        directory=self.plans.pop(identifier,None)
        if not directory:raise ToolError('This upload preview has expired; preview again')
        plan,_=uploads.validate_plan(directory)
        if not self.game or not uploads.same_target(plan['target'],self.game):raise ToolError('Selected account or game changed after preview')
        storage,http=self.connection(plan['target']);self.last_journal=str(directory);self.settings['lastJournal']=str(directory);self.persist()
        try:
            result=uploads.execute(storage,directory,self.new_folder('after-upload',plan['target']),self.stage)
            warning=result.get('warning')
            if result.get('after'):
                try:workspaces.create(result['after']);self.set_current(result['after'])
                except Exception:warning='refresh_failed'
            return {'cloud_verified':result['cloud_verified'],'path':str(self.current),'before':result['before'],
                    'warning':warning,'lockWarning':result.get('lock_release_failed',False),'count':len(result['containers'])}
        finally:http.close()

    def check_last_upload(self):
        if not self.last_journal:raise ToolError('No previous upload is available to check')
        journal=read_json(Path(self.last_journal)/'journal.json');storage,http=self.connection(journal['target'])
        try:return uploads.reconcile(storage,self.last_journal)
        finally:http.close()
