[Setup]
AppName=PDY Movie Studio
AppVersion=0.1.1
DefaultDirName={localappdata}\Programs\PDY Movie Studio
DefaultGroupName=PDY Movie Studio
OutputDir=.
OutputBaseFilename=PDY-Movie-Studio-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\api\pdy-api.exe

[Tasks]
Name: "keepdata"; Description: "Keep existing PDY data and update the app"; Flags: exclusive
Name: "erasedata"; Description: "Erase existing PDY app/data and start fresh"; Flags: exclusive

[Files]
Source: "..\apps\api\dist\pdy-api.exe"; DestDir: "{app}\api"; Flags: ignoreversion
Source: "..\apps\web\.next\standalone\*"; DestDir: "{app}\web"; Flags: recursesubdirs ignoreversion
Source: "..\apps\web\.next\static\*"; DestDir: "{app}\web\.next\static"; Flags: recursesubdirs ignoreversion
Source: "..\apps\web\public\*"; DestDir: "{app}\web\public"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\Wan2.2\*"; DestDir: "{app}\Wan2.2"; Flags: recursesubdirs ignoreversion
Source: "pdy_generate.py"; DestDir: "{app}\Wan2.2"; Flags: ignoreversion
Source: "..\third_party\BeatThis\*"; DestDir: "{app}\BeatThis"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\MuseTalk\*"; DestDir: "{app}\MuseTalk"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\LivePortrait\*"; DestDir: "{app}\LivePortrait"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\FaceFusion\*"; DestDir: "{app}\FaceFusion"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\OpenVoice\*"; DestDir: "{app}\OpenVoice"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\OpenCut\*"; DestDir: "{app}\OpenCut"; Flags: recursesubdirs ignoreversion
Source: "bootstrap.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "launch.ps1"; DestDir: "{app}"; Flags: ignoreversion
Source: "requirements-windows.txt"; DestDir: "{app}"; Flags: ignoreversion

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\bootstrap.ps1"""; Description: "Install the AI tools (large download)"; Flags: runascurrentuser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; Description: "Start PDY Movie Studio"; Flags: runascurrentuser nowait skipifsilent

[Icons]
Name: "{autoprograms}\PDY Movie Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\api\pdy-api.exe"
Name: "{autodesktop}\PDY Movie Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\api\pdy-api.exe"

[Code]
procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and IsTaskSelected('erasedata') then
  begin
    DelTree(ExpandConstant('{localappdata}\Programs\PDY Movie Studio'), True, True, False);
    DelTree(ExpandConstant('{localappdata}\PDY Movie Studio'), True, True, False);
  end;
end;
