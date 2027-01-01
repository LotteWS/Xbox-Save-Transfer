# Xbox Save Transfer · Mark 3

[Source code](https://github.com/LotteWS/Xbox-Save-Transfer/tree/Mark3) · [GNU GPL v3](LICENSE)

## Components

| Component | Use |
| --- | --- |
| Python | Windows runtime |
| pywebview, pythonnet, clr_loader, pywin32 | Desktop window, Windows integration and dialogs |
| Microsoft Edge WebView2 | Web rendering |
| Pillow | Game artwork and avatar processing |
| httpx, httpcore, h11, anyio, certifi, idna | Network requests and TLS |
| bottle, proxy_tools, cffi, pycparser, exceptiongroup, typing_extensions, setuptools, packaging | Runtime dependencies |
| PyInstaller, pyinstaller-hooks-contrib, altgraph, pefile, pywin32-ctypes | Windows packaging |
| tree-sitter, tree-sitter-javascript | JavaScript processing during packaging |
| Inno Setup | Windows installer |

The Windows packages include the interpreter license, dependency notices and a component version list in `licenses/`. The WebView2 redistributable terms and notices are available in [Microsoft-WebView2-LICENSE.txt](licenses/Microsoft-WebView2-LICENSE.txt) and [Microsoft-WebView2-NOTICE.txt](licenses/Microsoft-WebView2-NOTICE.txt). The JavaScript components of pywebview are listed in [WebView-JavaScript.txt](licenses/WebView-JavaScript.txt).

Xbox and Microsoft are trademarks of the Microsoft group of companies. Game names, logos and artwork belong to their respective owners.
