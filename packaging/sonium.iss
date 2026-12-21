; iscc /DVersion=0.1.0 packaging\sonium.iss   (after PyInstaller)
#ifndef Version
  #define Version "0.1.0"
#endif

[Setup]
AppId={{F7E5174E-C58F-462B-B2F5-A90C72A07780}
AppName=Sonium
AppVersion={#Version}
AppPublisher=Murat Emre Biçici
DefaultDirName={autopf}\Sonium
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0.17763
LicenseFile=..\LICENSE
OutputDir=..\dist
OutputBaseFilename=Sonium-{#Version}-setup
SetupIconFile=sonium.ico
UninstallDisplayIcon={app}\Sonium.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "tr"; MessagesFile: "compiler:Languages\Turkish.isl"

[InstallDelete]
Type: filesandordirs; Name: "{app}\_internal"

[Files]
Source: "..\dist\Sonium\*"; DestDir: "{app}"; Flags: recursesubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Sonium"; Filename: "{app}\Sonium.exe"

[Run]
Filename: "{app}\Sonium.exe"; Description: "{cm:LaunchProgram,Sonium}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\Sonium.exe"; Parameters: "--quit"; RunOnceId: "Quit"; Flags: skipifdoesntexist

[UninstallDelete]
; The settings stay, the copies of the program icons go
Type: filesandordirs; Name: "{localappdata}\ium\sonium\icons"
Type: files; Name: "{localappdata}\ium\modules\sonium.json"

[Code]
procedure CurUninstallStepChanged(Step: TUninstallStep);
begin
  if Step = usPostUninstall then
    RegDeleteValue(HKCU, 'Software\Microsoft\Windows\CurrentVersion\Run', 'Sonium');
end;

function PrepareToInstall(var NeedsRestart: Boolean): String;
var
  Code: Integer;
begin
  if FileExists(ExpandConstant('{app}\Sonium.exe')) then
  begin
    Exec(ExpandConstant('{app}\Sonium.exe'), '--quit', '', SW_HIDE, ewWaitUntilTerminated, Code);
    Sleep(1500);
  end;
  Result := '';
end;
