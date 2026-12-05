"""Collect license texts of actual runtime and build dependencies."""
import importlib.metadata as md
import re
import shutil
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
RUNTIME=['pywebview','pythonnet','clr-loader','proxy-tools','bottle','httpx','httpcore','anyio','idna','certifi','h11','cffi','pycparser','typing_extensions','exceptiongroup','setuptools']
BUILD=['pyinstaller','pyinstaller-hooks-contrib','altgraph','pefile','packaging','pywin32-ctypes']
for category,names in [('runtime',RUNTIME),('build',BUILD)]:
    for name in names:
        d=md.distribution(name);target=ROOT/'licenses'/category/(d.metadata['Name']+'-'+d.version)
        target.mkdir(parents=True,exist_ok=True);found=[]
        for f in d.files or []:
            p=Path(d.locate_file(f))
            if p.is_file() and re.search('(?i)license|licence|copying|notice',p.name) and p.suffix not in ('.py','.pyc'):
                dest=target/p.name
                if dest.exists() and dest.read_bytes()!=p.read_bytes():dest=target/(str(len(found))+'-'+p.name)
                shutil.copyfile(p,dest);found.append(dest)
        text=d.metadata.get('License','')
        if '\n' in text:
            dest=target/'METADATA-LICENSE.txt';dest.write_text(text,encoding='utf-8');found.append(dest)
        if not found and not list(target.glob('UPSTREAM-LICENSE*')):raise SystemExit('Missing full license: '+name)
    desired={d.metadata['Name']+'-'+d.version for d in (md.distribution(n) for n in names)}
    for child in (ROOT/'licenses'/category).iterdir():
        if child.is_dir() and child.name not in desired:
            resolved=child.resolve()
            if not resolved.is_relative_to((ROOT/'licenses'/category).resolve()):raise SystemExit('Invalid license path')
            shutil.rmtree(resolved)
shutil.copyfile(Path(sys.base_prefix)/'LICENSE.txt',ROOT/'licenses/Python-LICENSE.txt')
print('Collected required runtime and build license texts')
