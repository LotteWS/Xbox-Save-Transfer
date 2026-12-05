from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
import hashlib,json,shutil
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'release';OUT.mkdir(exist_ok=True)
VERSION='1.0.0';NAME='Xbox-Save-Transfer'
FILES=('README.md','README.en.md','README.de.md','LICENSE','THIRD-PARTY-NOTICES.md')
runtime=ROOT/'dist'/NAME
if not (runtime/(NAME+'.exe')).is_file():raise SystemExit('Build the executable first')
for name in FILES:shutil.copyfile(ROOT/name,runtime/name)
shutil.copytree(ROOT/'licenses',runtime/'licenses',dirs_exist_ok=True)
(runtime/'scripts').mkdir(exist_ok=True)
for name in ('native_storage_broker.ps1','launch_xbox_app_broker.ps1'):shutil.copyfile(ROOT/'scripts'/name,runtime/'scripts'/name)
records=[]
for kind,root in (('source',ROOT),('Windows-x64',runtime)):
    target=OUT/f'{NAME}-{VERSION}-{kind}.zip'
    if kind=='source':
        members=[ROOT/n for n in (*FILES,'requirements-lock.txt','Xbox-Save-Transfer.spec','.gitignore')]
        members += [p for folder in ('src','ui','scripts','licenses') for p in (ROOT/folder).rglob('*') if p.is_file()]
    else:members=[p for p in runtime.rglob('*') if p.is_file()]
    members=[p for p in members if not (set(p.relative_to(root).parts)&{'__pycache__','.git','.venv','workspace','data','logs'}) and p.suffix not in ('.pyc','.dpapi')]
    with ZipFile(target,'w',ZIP_DEFLATED) as z:
        for p in sorted(members):z.write(p,NAME+'/'+p.relative_to(root).as_posix())
    with ZipFile(target) as z:
        if z.testzip():raise SystemExit('ZIP validation failed')
        if any(n.endswith('.zip') and n!=NAME+'/_internal/base_library.zip' for n in z.namelist()):raise SystemExit('Unexpected nested ZIP')
    records.append({'file':target.name,'bytes':target.stat().st_size,'sha256':hashlib.sha256(target.read_bytes()).hexdigest()})
print(json.dumps(records,indent=2))
