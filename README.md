# Xbox Save Transfer

**Xbox存档下载、修改、上传工具。**

[English](README.en.md) · [Deutsch](README.de.md)

![Xbox Save Transfer Mark 2 · Xbox 云存档下载、编辑、备份、恢复与上传](images/mark2/zh-cover.jpg)

**已在普通零售版 Xbox Series X 上验证成功：** 从 Xbox 云端获取《Grand Theft Auto VI》（GTA VI）存档，经外部编辑器修改后上传回 Xbox 云端，随后在主机游戏内成功读取修改结果。实测将游戏银行余额从 **$94,061 改为精准的 $500,000**，并在游戏中确认生效。

此工具无需破解 Xbox，也不需要开发者主机，一切操作均在常规环境下执行。

**⚠️ 免费下载：无需私信、关注、加群、付费或购买激活码。任何要求通过这些方式才能领取软件的账号，均非本项目官方渠道。**

[**下载 Mark 2 · Windows x64 安装版**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe)　·　[**便携版 ZIP**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip)　·　[版本介绍](https://github.com/LotteWS/Xbox-Save-Transfer/releases/tag/Mark2)　·　[下载源码](https://github.com/LotteWS/Xbox-Save-Transfer/archive/refs/tags/Mark2.zip)

## 功能

### 按存档位选择下载

《GTA VI》的这份云端列表里有 18 项，包括手动存档、自动存档和游戏设置。只想下载自动存档时，勾选 **自动存档**，点击 **下载所选**。

![《GTA VI》的 18 项云端数据中，只勾选自动存档](images/mark2/zh-picker.jpg)

### 在游戏库查看云存档与本地备份

游戏封面下方列出云存档和本地备份数量。图中的《极限竞速：地平线 4》有 225 项云端数据，《GTA VI》有 18 项，各自在本地保存了 1 份备份。

打开 **库**，按备份日期、下载日期或上传日期排列。在游戏详情页点击心形按钮，把游戏加入 **待办清单**。回到主页，**历史记录** 里每款游戏只显示最后一次操作。

![游戏库里的云存档数量、本地备份数量与待办清单](images/mark2/zh-library.jpg)

### 编辑本地副本与替换文件

《GTA VI》的这份自动存档里有两个文件，`Save Game Data` 和 `Save Game Header`。想替换哪一个，就选哪一个。也可以打开编辑目录，用自己顺手的编辑器处理，回来点 **刷新更改**。

![打开自动存档，分别查看数据文件和头文件](images/mark2/zh-files.jpg)

### 实验性功能

- 删除指定云存档或清空当前游戏。
- 创建空容器，删除指定容器。
- 查看容器和文件的目录结构。
- 上传单个文件、容器文件夹或整批容器。
- 在容器外按文件标识上传本地文件。
- 逐次撤销最近十次删除。

## 验证

**GTA VI（Xbox Series X）：已完成真实主机验证。** 修改后的 Xbox 版 GTA VI 存档已成功回传云端并在游戏中生效。

![Xbox Series X 实机验证：GTA VI 中银行余额达到 $500,000](images/gta-vi-xbox-series-x-500000.webp)

**其他 Xbox 游戏：尚未进行实机验证，但具备兼容使用的可能性，并无理论障碍。** 本工具采用通用的 Xbox 云端存档操作流程，并非针对 GTA VI 游戏数据专门编写。实际可用性取决于游戏的云存储方式、账号权限和存档结构。

## 下载与使用

### 选一个版本

- [**安装版**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe)　运行 `Xbox-Save-Transfer-Mark2-setup.exe`，选择安装位置，也可以勾选创建桌面快捷方式。以后从开始菜单打开。
- [**便携版**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip)　将 `Xbox-Save-Transfer-Mark2-Portable-x64.zip` 完整解压，打开文件夹里的 `Xbox-Save-Transfer.exe`。

**运行环境：** Windows 10/11 x64、Windows Xbox 应用、Microsoft Edge WebView2 Runtime。便携版无需安装 Python。

### 第一次打开，获取游戏列表

在 Windows 的 Xbox 应用登录账号。打开 Xbox Save Transfer，点击右上角的头像核对账号。第一次打开时，**已获取** 里只有一张 **现在获取** 卡片。点击它，读取当前账号的游戏列表。

![首次打开主页，点击已获取下方的现在获取](images/mark2/zh-start.jpg)

在 **已获取** 点击游戏封面，勾选需要的存档，点 **下载所选**。下载完成后，回到 **操作** 就能打开本地副本。下方的 **历史记录** 会显示每款游戏的最后一次操作。

![主页上方的已获取用来下载，下方的操作用来打开本地存档](images/mark2/zh-home.jpg)

也可以从 **库** 打开一款游戏，在详情页点击 **选择存档**。这里还能查看这款游戏的备份，或导入已有的存档批次。

![从 GTA VI 详情页选择存档或打开备份](images/mark2/zh-detail.jpg)

### 追加下载与查看结果

在本次下载中点击 **返回列表**。之前选过的 **自动存档** 保持勾选并标为 **已下载**，本轮无法重复勾选。再选 **手动存档 15**，按钮显示 **下载所选 (1)**，只会下载新选的这一项。

![返回列表时自动存档已经锁定，新增选择为手动存档 15](images/mark2/zh-append.jpg)

两次下载放在同一个批次里。点击左侧的存档位查看文件，右侧可以保存备份、打开目录或导出 ZIP。

![本次下载同时列出手动存档 15 和自动存档](images/mark2/zh-batch.jpg)

点右上角的铃铛，打开一条通知。这次追加下载的结果是“本次请求 1 个，当前批次共 2 个容器”。反馈问题时，可以点击 **复制诊断信息**。

![下载完成通知里有游戏名称、请求数量、文件和复制诊断信息按钮](images/mark2/zh-inbox.jpg)

### 编辑本地副本或放入已有文件

点击 **编辑存档**，选择文件。内置编辑器支持 2 MiB 以内的 UTF-8 文本和二进制文件，二进制文件以十六进制显示。编辑后点 **保存副本**。用外部编辑器时，点击 **打开编辑目录**，保存文件后回来点 **刷新更改**。

已有改好的文件时，点击 **放入文件**。可以选单个文件、文件夹、ZIP 或 **本批次文件**。先在左边选来源，再核对右边的 **目标存档** 和 **目标文件**。确认文件适用于该存档位后，点 **放入 → 确认放入**，替换本地编辑副本。

![左边选择来源文件，右边分别指定目标存档和目标文件](images/mark2/zh-replace.jpg)

### 预览并发送更改

上传前请确保主机和 PC 上的相关游戏均已退出（明确会被立即踢出游戏，可能导致临时自动存档或未存档进度丢失），并完成正常云同步。保留原始备份；上传中断时先使用 **「只读核对上次上传」**，不要直接重复提交。

点击 **发送更改**，勾选要上传的存档，点 **预览发送**。图中只有《GTA VI》自动存档的 `Save Game Data` 发生了变化。核对游戏、账号、存档位和文件，确认后点 **确认发送**。写入前会核对版本并备份云端原件，写入后会重新下载核对。

![发送预览列出自动存档中有变化的文件和大小](images/mark2/zh-send.jpg)

多个存档位依次写入。若传输中断，Mark 2 的核对入口在 **更多选项 → 只读核对上一次写入**，可以逐项查看结果。

### 备份、导出与恢复

打开本地存档，点击 **保存备份**。**最近备份** 按操作时间显示每款游戏的最新一份，**所有备份** 列出每个批次。点击 **导出 ZIP** 可以带走整个批次。在另一台电脑上，使用同一账号打开对应游戏，在游戏详情页点击 **备份**，选择 **导入 ZIP** 或 **导入目录**。导入 Mark 1 的备份时，会为 Mark 2 建立独立副本。

![按游戏查看最近备份和保存时间](images/mark2/zh-backups.jpg)

在当前批次里，选择 **更多选项 → 从其他备份恢复**，选中备份和要恢复的存档位，点击 **预览恢复**。核对列出的文件后，点 **确认恢复** 将备份中的内容写回云端。一次发送完成后，还可以在回读批次里选择 **恢复上次发送前的备份**。

![恢复预览列出将由备份替换的自动存档文件](images/mark2/zh-restore.jpg)

### 更改备份目录

在 **设置 → 游戏与存档 → 备份和存储** 点击 **更改文件夹**。新批次保存在新目录，原有备份仍能从列表打开。向当前批次追加下载时，文件仍放在原目录。

![在备份和存储中更改文件夹或打开备份目录](images/mark2/zh-storage.jpg)

### 打开本机存档

在 **存档工具 → 编辑本机存档** 中打开文件、文件夹或 ZIP。选择一个文件进行编辑，完成后另存为新文件。

![存档工具里的编辑本机存档和管理备份](images/mark2/zh-tools.jpg)

### 切换语言与添加翻译

在 **设置 → 应用 → 语言和区域** 选择简体中文、Deutsch 或 English。点击列表末尾的 **添加语言** 打开模板，按第一行给出的路径保存，重启后即可选择新语言。

![语言下拉列表末尾的添加语言入口](images/mark2/zh-language.jpg)

默认数据目录为 `%LOCALAPPDATA%\Xbox-Save-Transfer`。备份包含个人存档和账号标识，请妥善保管。

## 源码与许可

使用 Python 3.10 x64，在项目根目录执行以下命令。构建安装版还需 [Inno Setup 7](https://jrsoftware.org/inno-setup/downloads)，将 `ISCC.exe` 加入 PATH。只构建便携版时，在最后一条命令后加 `--portable-only`。

```powershell
python -m pip install -r requirements-dev.txt
python main.py
python tools/build.py
```

构建产物在 `dist\Mark 2`。本项目按 [GPL-3.0](LICENSE) 发布。

随附依赖的版权及许可见 [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) 和 `licenses/`。

### 免费软件与发行安全

**Xbox Save Transfer 完全免费，不存在付费版本、付费激活码或授权收费代理。**

**本软件无需私信任何人、关注任何特定账号、加入任何聊天群组或完成任何额外任务，即可直接从本项目的 GitHub 官方仓库及 Releases 页面免费下载。**

**任何以「私信领取」「关注后获取」「加群下载」「付费解锁」「购买安装包」「内部渠道」等名义设置下载门槛的个人或组织，均不是本项目的官方发行渠道。**

本项目不认可第三方冒充官方出售软件、虚构付费授权、收取激活费用，或以本项目名义传播携带病毒、木马、账号窃取程序及其他恶意代码的修改版本。

**请勿向所谓的「软件代理」「技术支持」「内部人员」支付费用，也不要将 Microsoft 账号、密码、验证码或其他登录凭据提供给这些人员。**

请仅通过官方 GitHub 仓库获取正式发行文件，警惕营销号、收费下载站、网盘转售、虚假官方网站及来源不明的安装程序。

本项目采用 [GPL-3.0](LICENSE) 许可证。上述声明不改变该许可证授予的权利。本程序非 Microsoft 官方产品。

### 代码复用与署名

**已有版本保持原样或只更新其他功能，均无需补署名。**

仅在新引入或改动来自本项目的代码时，符合以下任一条件才须署名：

- 引入或改动的代码来自 **Mark 2 或后续版本**。
- 引入或改动发生在 **2027 年 1 月 1 日或之后**，包括使用 Mark 1 代码的情况。

须在对应功能页面或板块内注明 [Xbox Save Transfer by LotteWS](https://github.com/LotteWS/Xbox-Save-Transfer) 并链接至本仓库。为兼顾界面美观，署名可放在该页面的任意位置，页脚或角落的一行小字也可以，只要清晰可读、链接可点击即可。详见 [NOTICE](NOTICE)。
