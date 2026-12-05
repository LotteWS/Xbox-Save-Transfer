from pathlib import Path
import sys,struct
from PyInstaller.utils.hooks import collect_all,collect_data_files
assert sys.version_info[:2]==(3,10) and struct.calcsize('P')==8,'Python 3.10 x64 is required'
root=Path(SPECPATH)
data,binaries,hidden=collect_all('webview',include_py_files=False)
hidden=[n for n in hidden if not n.startswith('webview.__pyinstaller')]
a=Analysis([str(root/'scripts/desktop_entry.py')],pathex=[str(root/'src')],binaries=binaries,
    datas=data+collect_data_files('pythonnet')+collect_data_files('clr_loader')+[(str(root/'ui'),'ui')],
    hiddenimports=hidden+['xbox_transfer.service','xbox_transfer.uploads','xbox_transfer.discovery'],
    excludes=['pytest','_pytest','py','pygments','tkinter','PyQt5','PyQt6','PySide2','PySide6','cefpython3','playwright','PIL','cryptography','webview.__pyinstaller','PyInstaller'])
pyz=PYZ(a.pure)
exe=EXE(pyz,a.scripts,[],exclude_binaries=True,name='Xbox-Save-Transfer',console=False,upx=False,icon=str(root/'ui/app.ico'))
coll=COLLECT(exe,a.binaries,a.datas,strip=False,upx=False,name='Xbox-Save-Transfer')
