; Установщик Prizma для Windows (Inno Setup 6)
#define AppVer "1.1.0"
[Setup]
AppId={{6E7C2B1A-4D3F-4B8E-9A61-PRIZMA000001}
AppName=Prizma
AppVersion={#AppVer}
AppPublisher=kultHERE
AppPublisherURL=https://github.com/m00nku1t/prizma
DefaultDirName={localappdata}\Programs\Prizma
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=out
OutputBaseFilename=Prizma-{#AppVer}-windows-x64-setup
SetupIconFile=Prizma.ico
UninstallDisplayIcon={app}\Prizma.exe
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
[Languages]
Name: "ru"; MessagesFile: "compiler:Languages\Russian.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"
[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
[Files]
Source: "dist\Prizma\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
[Icons]
Name: "{userprograms}\Prizma"; Filename: "{app}\Prizma.exe"
Name: "{userdesktop}\Prizma"; Filename: "{app}\Prizma.exe"; Tasks: desktopicon
[Run]
Filename: "{app}\Prizma.exe"; Description: "{cm:LaunchProgram,Prizma}"; Flags: nowait postinstall skipifsilent
