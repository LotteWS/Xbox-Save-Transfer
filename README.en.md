# Xbox Save Transfer

**Tool for downloading, modifying, and uploading Xbox saves.**

[简体中文](README.md) · [Deutsch](README.de.md)

![Xbox Save Transfer Mark 2 · Download, edit, back up, restore and upload Xbox cloud saves](images/mark2/en-cover.jpg)

**Successfully verified on a standard retail Xbox Series X:** A *Grand Theft Auto VI* (GTA VI) save was downloaded from Xbox cloud storage, modified using an external save editor, uploaded back to Xbox cloud storage, and successfully loaded in-game on the console. In the real-world test, the in-game bank balance was changed from **$94,061 to exactly $500,000**, and the new balance was confirmed in-game.

No Xbox jailbreak, modified console, or developer kit is required. Everything runs in a standard environment.

**⚠️ FREE DOWNLOAD: No DMs, follows, group memberships, payments, or activation codes required. Anyone imposing these requirements is not an official distribution channel.**

[**Download Mark 2 · Windows x64 installer**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe) · [**Portable ZIP**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip) · [Release notes](https://github.com/LotteWS/Xbox-Save-Transfer/releases/tag/Mark2) · [Source code](https://github.com/LotteWS/Xbox-Save-Transfer/archive/refs/tags/Mark2.zip)

## Features

### Download individual saves

The GTA VI list below has 18 cloud entries, including manual saves, an autosave and game settings. To download just the autosave, check **Autosave** and click **Download selected**.

![The GTA VI picker with only Autosave selected](images/mark2/en-picker.jpg)

### View cloud saves and local backups in the library

The counts appear under each cover. In this library, Forza Horizon 4 has 225 cloud entries and GTA VI has 18. Both games have one local backup.

Open **Library** to sort by backup, download or upload date. Select the heart on a game's page to add it to your **To-do list**. **History** on the home page shows the latest action for each game.

![Cloud saves, local backup counts and the to-do list in the game library](images/mark2/en-library.jpg)

### Edit and replace files in a local copy

This GTA VI autosave contains two files, `Save Game Data` and `Save Game Header`. You can replace either file individually. To work in an external editor, open the edit folder, save your changes and click **Refresh changes**.

![The two files in the downloaded GTA VI autosave](images/mark2/en-files.jpg)

### Experimental features

- Delete selected cloud saves or clear all saves for one game.
- Create empty containers or delete selected containers.
- Browse the save folder structure.
- Upload a file, a container folder, or a batch of containers.
- Upload a local file outside a container by file ID.
- Undo the last ten deletions, one at a time.

## Verification

**GTA VI (Xbox Series X): verified on a real retail console.** A modified GTA VI Xbox save was successfully uploaded back to the cloud and loaded in-game.

![Retail Xbox Series X verification: GTA VI in-game bank balance at $500,000](images/gta-vi-xbox-series-x-500000.webp)

**Other Xbox games have not been tested on real hardware, but compatibility is possible, with no theoretical obstacle to using the same approach.** This tool uses a general Xbox cloud save transfer workflow rather than an implementation specific to GTA VI game data. Actual compatibility depends on each game's cloud storage behavior, account permissions, and save structure.

## Download and use

### Choose a package

- [**Installer**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-setup.exe) — Run `Xbox-Save-Transfer-Mark2-setup.exe`, choose a folder and optionally create a desktop shortcut. You can also launch the app from the Start menu.
- [**Portable ZIP**](https://github.com/LotteWS/Xbox-Save-Transfer/releases/download/Mark2/Xbox-Save-Transfer-Mark2-Portable-x64.zip) — Extract all of `Xbox-Save-Transfer-Mark2-Portable-x64.zip` and run `Xbox-Save-Transfer.exe` inside the extracted folder.

**Requirements:** Windows 10/11 x64, the Windows Xbox app, and Microsoft Edge WebView2 Runtime. No Python installation is needed for the portable version.

### First launch and game list

Sign in to the Xbox app on Windows. Open Xbox Save Transfer and select the profile picture in the upper right to check the account. On first launch, **Fetched** contains a single card. Click **Fetch now** to load your games.

![Click Fetch now under Fetched on the first launch](images/mark2/en-start.jpg)

Select a cover under **Fetched**, check the saves you want and click **Download selected**. After the download, open the local copy under **Actions**. **History** shows the latest action for each game.

![Home with game covers under Fetched and local copies under Actions](images/mark2/en-home.jpg)

You can also open a game in **Library** and click **Select saves**. The game's page also lets you browse and import backups.

![Select saves or open backups from the GTA VI page](images/mark2/en-detail.jpg)

### Add another save and check the result

Click **Back to list** during the same download session. **Autosave** stays checked and marked **Downloaded**, with its checkbox disabled. Select **Manual save 15**. The button reads **Download selected (1)** because only the newly selected save will be downloaded.

![Autosave is locked and Manual save 15 is the only new selection](images/mark2/en-append.jpg)

Both saves go into the same batch. Select a slot on the left to see its files. On the right you can save a backup, open the folder or export a ZIP.

![Manual save 15 and Autosave in the same download](images/mark2/en-batch.jpg)

Select the bell in the upper right and open a notification. This download requested one container, bringing the total to two. Click **Copy diagnostics** to include the details in a bug report.

![Download result with the game, container count, file and Copy diagnostics button](images/mark2/en-inbox.jpg)

### Edit the local copy or replace a file

Click **Edit save** and choose a file. The built-in editor supports UTF-8 text and binary files up to 2 MiB. Binary files open in a hexadecimal view. Click **Save copy** to keep your changes. To use another editor, click **Open edit folder**, save the file there and click **Refresh changes**.

If you have an edited file, click **Place file**. Choose a file, folder, ZIP or **Batch files**. Select the source on the left and check **Target save** and **Target file** on the right. Once you have checked that the file is suitable for the slot, select **Place file → Confirm replacement** to update the local working copy.

![Source files on the left and separate target save and file selectors on the right](images/mark2/en-replace.jpg)

### Preview and upload changes

Before uploading, ensure the relevant game is fully closed on both the console and PC (an active game session will be disconnected immediately, which may cause temporary autosaves or unsaved progress to be lost), and allow normal cloud synchronization to finish. Keep the original backup. After an interrupted upload, use **Check last upload (read-only)** before attempting another submission.

Click **Send changes**, check the saves to upload and select **Preview changes**. In this example, only `Save Game Data` in the GTA VI autosave has changed. Check the game, account, slot and files before clicking **Confirm Send**. The app checks the cloud version and backs up the originals before writing. It then downloads the data again for verification.

![Upload preview listing the changed file and its size in the autosave](images/mark2/en-send.jpg)

Slots are written one at a time. If a transfer is interrupted, go to **More options → Check last write without modifying it** in Mark 2 to review the result for each slot.

### Back up, export and restore

Open a local batch and click **Save backup**. **Recent backups** shows the latest batch for each game, newest first. **All backups** lists every batch. **Export ZIP** saves a complete batch. To move it to another PC, sign in to the same account, open the game and choose **Import ZIP** or **Import folder** under **Backups**. Mark 2 makes a separate copy when importing a Mark 1 backup.

![Recent backups by game and date](images/mark2/en-backups.jpg)

In the current batch, open **More options → Restore from another backup**. Choose a backup and the target slots, then click **Preview restore**. Review the files and click **Confirm Restore** to write the listed files back to the cloud. After an upload, open the verified batch to use **Undo last upload**.

![Restore preview showing the autosave file that the backup will replace](images/mark2/en-restore.jpg)

### Change the backup folder

Go to **Settings → Games & saves → Backups and storage** and click **Change folder**. New batches use the new folder. Existing backups remain accessible from the list. Additional downloads for the current batch stay in its original folder.

![Change or open the backup folder in Backups and storage](images/mark2/en-storage.jpg)

### Open local saves

Under **Save tools → Edit local saves**, open a file, folder or ZIP. Choose a file to edit and save the result under a new name.

![Edit local saves and manage backups in Save tools](images/mark2/en-tools.jpg)

### Choose a language or add a translation

Go to **Settings → App → Language & region** and choose 简体中文, Deutsch or English. Click **Add a language** at the end of the list to open a template. Save it in the folder specified on the first line and restart the app to select the new language.

![Add a language at the bottom of the language list](images/mark2/en-language.jpg)

The default data folder is `%LOCALAPPDATA%\Xbox-Save-Transfer`. Keep backups private. They contain personal game data and account identifiers.

## Source and license

Use 64-bit Python 3.10 and run these commands from the project root. To build the installer, install [Inno Setup 7](https://jrsoftware.org/inno-setup/downloads) and add `ISCC.exe` to PATH. For the portable ZIP alone, append `--portable-only` to the last command.

```powershell
python -m pip install -r requirements-dev.txt
python main.py
python tools/build.py
```

Build output is in `dist\Mark 2`. This project is distributed under [GPL-3.0](LICENSE).

Copyright notices and licenses for bundled dependencies are available in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) and `licenses/`.

### Free Software & Distribution Safety

**Xbox Save Transfer is completely free. There is no paid edition, paid activation code, or authorized paid activation service.**

**You do not need to send anyone a private message, follow any particular social media account, join any chat group or server, or complete any additional task to download this software. Official releases are freely and directly available from this project's GitHub repository and Releases page.**

**Anyone claiming that you must “DM for download,” “follow to get access,” “join a group to download,” “pay to unlock,” “purchase the installer,” or use an “exclusive private channel” is not an official distribution channel of this project.**

This project does not endorse impersonation, fraudulent paid licenses, activation fees, or modified releases containing viruses, trojans, credential stealers, or other malicious software.

**Do not pay anyone claiming to be an authorized software reseller, support representative, or insider. Never share your Microsoft account credentials, passwords, or verification codes with such individuals.**

Download official releases only from this project's GitHub repository. Beware of misleading promoters, paid download sites, resold archives, fake official websites, and untrusted installers.

This project is licensed under [GPL-3.0](LICENSE). This notice does not alter the rights granted by that license. Xbox Save Transfer is not an official Microsoft product.

### Code reuse and attribution

**You don’t need to add credit to an existing version if you leave it unchanged or update only unrelated features.**

When you add or modify code from this project, attribution is required only if **at least one** of these conditions applies:

- The code comes from **Mark 2 or later**.
- You add or modify the code **on or after 1 January 2027**, even if it comes from Mark 1.

Link to [Xbox Save Transfer by LotteWS](https://github.com/LotteWS/Xbox-Save-Transfer) on the page or in the section where the feature is used. To fit the design of your interface, you may place the credit anywhere on that page. A small, readable link in a corner or footer is enough. See [NOTICE](NOTICE).
