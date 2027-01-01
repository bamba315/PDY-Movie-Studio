[Setup]
AppName=PDY Movie Studio
AppVersion=0.1.0
DefaultDirName={localappdata}\Programs\PDY Movie Studio
DefaultGroupName=PDY Movie Studio
OutputDir=.
OutputBaseFilename=PDY-Movie-Studio-Setup
Compression=lzma2
SolidCompression=yes
PrivilegesRequired=lowest
UninstallDisplayIcon={app}\api\pdy-api.exe

[Files]
Source: "..\apps\api\dist\pdy-api.exe"; DestDir: "{app}\api"; Flags: ignoreversion
Source: "..\apps\web\.next\standalone\*"; DestDir: "{app}\web"; Flags: recursesubdirs ignoreversion
Source: "..\apps\web\.next\static\*"; DestDir: "{app}\web\.next\static"; Flags: recursesubdirs ignoreversion
Source: "..\apps\web\public\*"; DestDir: "{app}\web\public"; Flags: recursesubdirs ignoreversion
Source: "..\third_party\Wan2.2\*"; DestDir: "{app}\Wan2.2"; Flags: recursesubdirs ignoreversion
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
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\bootstrap.ps1"""; Description: "Install Python, Node.js, PyTorch CUDA and Wan2.2 dependencies"; Flags: runascurrentuser waituntilterminated
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; Description: "Start PDY Movie Studio"; Flags: runascurrentuser nowait skipifsilent

[Icons]
Name: "{autoprograms}\PDY Movie Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\api\pdy-api.exe"
Name: "{autodesktop}\PDY Movie Studio"; Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{app}\launch.ps1"""; WorkingDir: "{app}"; IconFilename: "{app}\api\pdy-api.exe"

[Code]
var
  ExistingPage: TInputOptionWizardPage;
  ExistingFound: Boolean;

procedure InitializeWizard();
begin
  ExistingFound :=
    DirExists(ExpandConstant('{localappdata}\Programs\PDY Movie Studio')) or
    DirExists(ExpandConstant('{localappdata}\PDY Movie Studio'));

  if ExistingFound then
  begin
    ExistingPage := CreateInputOptionPage(
      wpSelectTasks,
      'Existing installation',
      'Choose how to handle existing PDY files',
      'An existing PDY Movie Studio installation was found. Keep existing data and update the app, or erase all existing PDY app/data files and start fresh.',
      False,
      ['Keep existing data and update app',
       'Erase existing PDY app/data and start fresh']
    );
    ExistingPage.SelectedValueIndex := 0;
  end;
end;

function ShouldSkipPage(PageID: Integer): Boolean;
begin
  if ExistingPage = nil then
    Result := False
  else
    Result := (PageID = ExistingPage.ID) and not ExistingFound;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if (CurStep = ssInstall) and (ExistingPage <> nil) and
     (ExistingPage.SelectedValueIndex = 1) then
  begin
    DelTree(ExpandConstant('{localappdata}\Programs\PDY Movie Studio'), True, True, False);
    DelTree(ExpandConstant('{localappdata}\PDY Movie Studio'), True, True, False);
  end;
end;
