; Скрипт Inno Setup 6 для збірки Setup.exe (без прав адміністратора + тихе автооновлення)
#define MyAppName "Протокол 013/о"
#define MyAppShortcutName "Протокол 013-о"
#define MyAppVersion "2.3.0"
#define MyAppPublisher "Дмитро Воронін"
#define MyAppExeName "Protocol013.exe"

[Setup]
AppId={{8BEE9458-0130-4FEC-B33B-85B2FB092D22}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher={#MyAppPublisher}
AppCopyright=Copyright (C) 2027 Дмитро Воронін
DefaultDirName={localappdata}\Programs\Protocol013
DefaultGroupName={#MyAppShortcutName}
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
LicenseFile=LICENSE_UA.txt
SetupIconFile=app\assets\icon.ico
OutputDir=dist_installer
OutputBaseFilename=Protocol013_Setup_v{#MyAppVersion}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
DisableProgramGroupPage=yes
CloseApplications=force
RestartApplications=yes

[Languages]
Name: "ukrainian"; MessagesFile: "compiler:Languages\Ukrainian.isl"

[Tasks]
Name: "desktopicon"; Description: "Створити ярлик на робочому столі"; GroupDescription: "Додаткові значки:"

[Files]
Source: "dist\Protocol013\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{autoprograms}\{#MyAppShortcutName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"
Name: "{autodesktop}\{#MyAppShortcutName}"; Filename: "{app}\{#MyAppExeName}"; IconFilename: "{app}\{#MyAppExeName}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#MyAppExeName}"; Description: "Запустити {#MyAppName}"; Flags: nowait postinstall skipifsilent
