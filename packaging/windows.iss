; HISTORICAL / UNMAINTAINED: Linux and Windows versions will no longer be updated going forward.
; VideoShadows is maintained for macOS on Apple silicon (arm64) only.
#define AppVersion GetEnv('VIDEOSHADOWS_VERSION')
[Setup]
AppName=VideoShadows
AppVersion={#AppVersion}
AppId={{D61B3284-5C3E-40CC-9CAC-298B83E6DBA0}
DefaultDirName={localappdata}\Programs\VideoShadows
DefaultGroupName=VideoShadows
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=VideoShadows-{#AppVersion}-Windows-Setup
Compression=lzma2
SolidCompression=yes
UninstallDisplayIcon={app}\VideoShadows.exe
[Files]
Source: "..\dist\VideoShadows\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{group}\VideoShadows"; Filename: "{app}\VideoShadows.exe"
Name: "{userdesktop}\VideoShadows"; Filename: "{app}\VideoShadows.exe"; Tasks: desktopicon
[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; Flags: unchecked
[Run]
Filename: "{app}\VideoShadows.exe"; Description: "Launch VideoShadows"; Flags: nowait postinstall skipifsilent
