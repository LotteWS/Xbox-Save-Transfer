# Xbox Save Transfer

**Tool for downloading, modifying, and uploading Xbox saves.**

**Successfully verified on a standard retail Xbox Series X:** A *Grand Theft Auto VI* (GTA VI) save was downloaded from Xbox cloud storage, modified using an external save editor, uploaded back to Xbox cloud storage, and successfully loaded in-game on the console. In the real-world test, the in-game bank balance was changed from **$94,061 to exactly $500,000**, and the new balance was confirmed in-game.

No Xbox jailbreak, modified console, or developer kit is required. Everything runs in a standard environment.

[简体中文](README.md) · [Deutsch](README.de.md)

**⚠️ FREE DOWNLOAD: No DMs, follows, group memberships, payments, or activation codes required. Anyone imposing these requirements is not an official distribution channel.**

## Features

- **Account and game list:** Discover games through the current Windows Xbox app account session, select a save, or import genuine game metadata.
- **Download and preserve original backups:** Save cloud data in separate backup directories organized by game and time.
- **Use an external editor:** Open local copies in `editable/`, refresh after editing, or replace files individually in the interface without changing the original backups.
- **Upload modified saves:** Select a target game, retrieve its cloud saves, expand the save files, and choose local files to replace them with.
- **Backup and recovery:** Import and export backup ZIP files, restore original backups to the corresponding cloud storage, and perform a read-only check after interrupted uploads.

## Verification

**GTA VI (Xbox Series X): verified on a real retail console.** A modified GTA VI Xbox save was successfully uploaded back to the cloud and loaded in-game.

![Retail Xbox Series X verification: GTA VI in-game bank balance at $500,000](images/gta-vi-xbox-series-x-500000.webp)

**Other Xbox games have not been tested on real hardware, but compatibility is possible, with no theoretical obstacle to using the same approach.** This tool uses a general Xbox cloud save transfer workflow rather than an implementation specific to GTA VI game data. Actual compatibility depends on each game's cloud storage behavior, account permissions, and save structure.

## Download and use

1. Download `Xbox-Save-Transfer-Mark_1-Windows-x64.zip`, extract the complete folder, and run `Xbox-Save-Transfer.exe`.
2. Sign in to your account in the Windows Xbox app. In the tool, click **Read account and game list**, confirm the account, and select a game.
3. Click **Download cloud saves**, then open the **Editable files folder**.
4. Modify the local files with an external save editor, then click **Refresh local files** (or replace the corresponding files directly in the tool).
5. Select the target container, click **Preview and upload selected saves**, and confirm the account, game, and files before uploading.

Before uploading, ensure the relevant game is fully closed on both the console and PC (an active game session will be disconnected immediately, which may cause temporary autosaves or unsaved progress to be lost), and allow normal cloud synchronization to finish. Keep the original backup. After an interrupted upload, use **Check last upload (read-only)** before attempting another submission.

**Requirements:** Windows 10/11 x64, the Windows Xbox app, and Microsoft Edge WebView2 Runtime. No Python installation is needed for the portable version.

## Source and license

Build from source with Python 3.10 x64 using `scripts/build.ps1`. This project is distributed under [GPL-3.0](LICENSE).

Copyright notices and licenses for bundled dependencies are available in [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md) and `licenses/`.

### Free Software & Distribution Safety

**Xbox Save Transfer is completely free. There is no paid edition, paid activation code, or authorized paid activation service.**

**You do not need to send anyone a private message, follow any particular social media account, join any chat group or server, or complete any additional task to download this software. Official releases are freely and directly available from this project's GitHub repository and Releases page.**

**Anyone claiming that you must “DM for download,” “follow to get access,” “join a group to download,” “pay to unlock,” “purchase the installer,” or use an “exclusive private channel” is not an official distribution channel of this project.**

This project does not endorse impersonation, fraudulent paid licenses, activation fees, or modified releases containing viruses, trojans, credential stealers, or other malicious software.

**Do not pay anyone claiming to be an authorized software reseller, support representative, or insider. Never share your Microsoft account credentials, passwords, or verification codes with such individuals.**

Download official releases only from this project's GitHub repository. Beware of misleading promoters, paid download sites, resold archives, fake official websites, and untrusted installers.

This project is licensed under [GPL-3.0](LICENSE). This notice does not alter the rights granted by that license. Xbox Save Transfer is not an official Microsoft product.
