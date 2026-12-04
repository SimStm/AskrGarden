; Windows installer of AskrGarden (Inno Setup 6), made by the release workflow from the PyInstaller folder:
;
;   iscc /DAppVersion=1.1.0 /DSourceDir=dist\askrgarden /DOutputDir=release packaging\askrgarden.iss
;
; It installs for the current user by default (no administrator needed; the first page offers "all users"),
; adds AskrGarden to the Start menu (and, if ticked, the desktop), and registers an uninstaller. A newer version
; installs over the old one (same AppId). Trees, exports and settings live outside the program folder and are
; never touched by install or uninstall. Design: knowledge/product/desktop-release.md.

#ifndef AppVersion
  #error Pass /DAppVersion=X.Y.Z
#endif
#ifndef SourceDir
  #define SourceDir "..\dist\askrgarden"
#endif
#ifndef OutputDir
  #define OutputDir "..\release"
#endif

[Setup]
; Never change AppId: Windows uses it to find the installed AskrGarden on upgrade and uninstall.
AppId={{14E7BF3B-0D26-4F17-A09C-F9D649E257AB}
AppName=AskrGarden
AppVersion={#AppVersion}
AppVerName=AskrGarden {#AppVersion}
AppPublisher=AskrGarden
AppPublisherURL=https://github.com/SimStm/TreeGenerator
AppSupportURL=https://github.com/SimStm/TreeGenerator/issues
AppUpdatesURL=https://github.com/SimStm/TreeGenerator/releases
VersionInfoVersion={#AppVersion}
DefaultDirName={autopf}\AskrGarden
DefaultGroupName=AskrGarden
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename=askrgarden-{#AppVersion}-windows-x64-setup
SetupIconFile=askrgarden.ico
UninstallDisplayIcon={app}\askrgarden.exe
UninstallDisplayName=AskrGarden
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[InstallDelete]
; An upgrade replaces the bundled files instead of mixing two versions' libraries.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\AskrGarden"; Filename: "{app}\askrgarden.exe"
Name: "{autodesktop}\AskrGarden"; Filename: "{app}\askrgarden.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\askrgarden.exe"; Description: "{cm:LaunchProgram,AskrGarden}"; Flags: nowait postinstall skipifsilent
