import argparse
import ctypes
import json
import mimetypes
import os
import secrets
import sys
import threading
from http.cookies import SimpleCookie
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit,parse_qs
from .common import ToolError,safe_file
from .service import Service
from .settings import cache_root

ROOT=Path(sys._MEIPASS) if getattr(sys,'frozen',False) else Path(__file__).resolve().parents[2]


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def send(self,data=None,*,raw=None,ctype='application/json; charset=utf-8',status=200):
        if raw is None:raw=json.dumps(data,ensure_ascii=False).encode('utf-8')
        try:
            self.send_response(status)
            for k,v in {'Content-Type':ctype,'Content-Length':str(len(raw)),'Cache-Control':'no-store','X-Content-Type-Options':'nosniff',
                'Referrer-Policy':'no-referrer','Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(raw)
        except (BrokenPipeError,ConnectionResetError,ConnectionAbortedError):pass
    def authorized(self):
        if self.headers.get('Host')!=self.server.host or self.headers.get('Origin') not in (None,'http://'+self.server.host):return False
        cookie=SimpleCookie()
        try:cookie.load(self.headers.get('Cookie',''))
        except Exception:return False
        return self.server.cookie in cookie and secrets.compare_digest(cookie[self.server.cookie].value,self.server.secret)
    def do_GET(self):
        u=urlsplit(self.path);q=parse_qs(u.query)
        if u.path=='/' and secrets.compare_digest(q.get('session',[''])[0],self.server.secret) and self.headers.get('Host')==self.server.host:
            self.send_response(303);self.send_header('Location','/');self.send_header('Content-Length','0')
            self.send_header('Set-Cookie',f'{self.server.cookie}={self.server.secret}; HttpOnly; SameSite=Strict; Path=/');self.end_headers();return
        if not self.authorized():return self.send({'error':'forbidden'},status=403)
        try:
            if u.path=='/api/state':return self.send(self.server.service.state())
            if u.path=='/api/job':return self.send(dict(self.server.service.job))
            p=safe_file(ROOT/'ui',u.path.lstrip('/') or 'index.html')
            if not p.is_file():return self.send({'error':'not_found'},status=404)
            ctype=mimetypes.guess_type(p.name)[0] or 'application/octet-stream'
            return self.send(raw=p.read_bytes(),ctype=ctype)
        except (ToolError,OSError,ValueError) as e:return self.send({'error':str(e)},status=400)
    def do_POST(self):
        if not self.authorized():return self.send({'error':'forbidden'},status=403)
        service=self.server.service
        try:
            length=int(self.headers.get('Content-Length','0'))
            if not 0<length<=1024*1024:raise ToolError('Invalid request size')
            data=json.loads(self.rfile.read(length));route=urlsplit(self.path).path
            if route=='/api/connect':return self.send(service.start('connect',service.connect))
            if route=='/api/select':return self.send(service.select_game(str(data['id'])))
            if route=='/api/download':return self.send(service.start('download',service.download))
            if route=='/api/refresh':return self.send(service.start('refresh',service.refresh_files))
            if route=='/api/export':return self.send(service.start('export',service.export))
            if route=='/api/preview':return self.send(service.preview_upload(data['containers'],data['mode']))
            if route=='/api/upload':return self.send(service.start('upload',lambda:service.upload(data['id'])))
            if route=='/api/check-upload':return self.send(service.start('check',service.check_last_upload))
            return self.send({'error':'not_found'},status=404)
        except Exception as e:return self.send({'error':str(e) if isinstance(e,(ToolError,ValueError)) else type(e).__name__},status=400)


class DesktopAPI:
    def __init__(self,service):self._service=service;self._window=None
    def open_xbox(self):os.startfile('xbox:');return {'ok':True}
    def open_licenses(self):
        root=Path(sys.executable).parent if getattr(sys,'frozen',False) else ROOT
        os.startfile(str(root/'licenses'));return {'ok':True}
    def _dialog(self,kind,**kwargs):
        self._service.require_idle()
        return self._window.create_file_dialog(kind,allow_multiple=False,**kwargs)
    def import_backup(self,folder=False):
        import webview
        choices=self._dialog(webview.FileDialog.FOLDER if folder else webview.FileDialog.OPEN,
            **({} if folder else {'file_types':('Xbox backup (*.zip;*.json)','All files (*.*)')}))
        if not choices:return {'cancelled':True}
        return self._service.start('import',lambda:self._service.import_workspace(choices[0]))
    def import_metadata(self):
        import webview
        choices=self._dialog(webview.FileDialog.OPEN,file_types=('Game metadata (*.json)',))
        if not choices:return {'cancelled':True}
        return self._service.import_metadata(choices[0])
    def choose_backups(self):
        import webview
        choices=self._dialog(webview.FileDialog.FOLDER)
        if not choices:return {'cancelled':True}
        path=Path(choices[0]).resolve();path.mkdir(parents=True,exist_ok=True)
        self._service.settings['backupRoot']=str(path);self._service.persist()
        return {'path':str(path)}
    def open_folder(self,kind):
        s=self._service
        if kind=='workspace':path=s.current
        elif kind=='editable':path=s.current/'editable' if s.current else None
        elif kind=='backups':path=s.backup_root();path.mkdir(parents=True,exist_ok=True)
        elif kind=='export':path=Path(s.settings['lastExport']).parent if s.settings.get('lastExport') else None
        elif kind=='recovery':path=Path(s.last_journal)/'before-upload' if s.last_journal else None
        else:raise ToolError('Unknown folder')
        if not path or not path.is_dir():raise ToolError('The requested folder does not exist')
        os.startfile(str(path));return {'path':str(path)}
    def replace_file(self,container,name):
        import webview
        choices=self._dialog(webview.FileDialog.OPEN)
        if not choices:return {'cancelled':True}
        return self._service.replace_file(container,name,choices[0])


def create_server(service):
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True;server.service=service
    server.host='127.0.0.1:'+str(server.server_port);server.secret=secrets.token_urlsafe(32);server.cookie='xst_'+str(server.server_port)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    return server,'http://'+server.host+'/?session='+server.secret


def main():
    parser=argparse.ArgumentParser(prog='Xbox-Save-Transfer');parser.add_argument('--data-dir',type=Path);parser.add_argument('--hidden',action='store_true')
    args=parser.parse_args()
    if args.data_dir:os.environ['XST_DATA_DIR']=str(args.data_dir.resolve())
    service=Service(cache_root());server,url=create_server(service)
    try:
        import webview
        if os.name=='nt':ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID('LotteWS.XboxSaveTransfer')
        api=DesktopAPI(service);api._window=webview.create_window('Xbox Save Transfer',url,js_api=api,width=1280,height=900,
            min_size=(1000,700),background_color='#ffffff',text_select=True,hidden=args.hidden)
        service.window=api._window
        api._window.events.closing+=lambda:service.job.get('status')!='running'
        webview.start(gui='edgechromium',private_mode=True,icon=str(ROOT/'ui/app.ico'))
    finally:server.shutdown()


if __name__=='__main__':main()
