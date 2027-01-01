#ifndef Payload
#define Payload "..\dist\Mark 3\Xbox-Save-Transfer"
#endif

[Setup]
AppId=LotteWS.Xbox-Save-Transfer
AppName=Xbox Save Transfer
AppVersion=Mark 3
AppVerName=Xbox Save Transfer Mark 3
AppPublisher=LotteWS
AppPublisherURL=https://github.com/LotteWS/Xbox-Save-Transfer
AppSupportURL=https://github.com/LotteWS/Xbox-Save-Transfer/issues
AppUpdatesURL=https://github.com/LotteWS/Xbox-Save-Transfer/releases
VersionInfoVersion=3.0.0.0
VersionInfoProductVersion=3.0.0.0
VersionInfoDescription=Xbox Save Transfer Mark 3
VersionInfoCompany=LotteWS
DefaultDirName={localappdata}\Programs\Xbox-Save-Transfer
DefaultGroupName=Xbox Save Transfer
PrivilegesRequired=lowest
MinVersion=10.0
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
DisableDirPage=no
DisableProgramGroupPage=yes
AllowNoIcons=yes
DisableWelcomePage=no
WizardStyle=modern dynamic
LanguageDetectionMethod=uilanguage
ShowLanguageDialog=auto
UninstallDisplayIcon={app}\Xbox-Save-Transfer.exe
SetupIconFile=..\ui\app.ico
OutputDir=..\dist\Mark 3
OutputBaseFilename=Xbox-Save-Transfer-Mark3-setup
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"
Name: "chinesesimplified"; MessagesFile: "compiler:Languages\ChineseSimplified.isl"
Name: "german"; MessagesFile: "compiler:Languages\German.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#Payload}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\Xbox Save Transfer"; Filename: "{app}\Xbox-Save-Transfer.exe"; WorkingDir: "{app}"
Name: "{userdesktop}\Xbox Save Transfer"; Filename: "{app}\Xbox-Save-Transfer.exe"; WorkingDir: "{app}"; Tasks: desktopicon

[Run]
Filename: "{app}\Xbox-Save-Transfer.exe"; Description: "{cm:LaunchProgram,Xbox Save Transfer}"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
