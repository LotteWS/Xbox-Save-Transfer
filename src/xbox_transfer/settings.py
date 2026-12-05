import os
from pathlib import Path

def cache_root():
    if os.environ.get('XST_DATA_DIR'):return Path(os.environ['XST_DATA_DIR']).resolve()
    return Path(os.environ.get('LOCALAPPDATA', str(Path.home()))) / 'Xbox-Save-Transfer'
