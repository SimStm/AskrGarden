; Windows installer of AskrGarden (Inno Setup 6), made by the release workflow from the PyInstaller folder:
;
;   iscc /DAppVersion=1.1.0 /DSourceDir=dist\askrgarden /DPreviewDir=build\preview /DOutputDir=release packaging\askrgarden.iss
;
; It installs for the current user by default (no administrator needed; the first page offers "all users"),
; adds AskrGarden to the Start menu (and, if ticked, the desktop), puts askrgarden-cli on the PATH (ticked by
; default: the user PATH, or the system PATH for an all-users install; the uninstaller takes it out again),
; ties .askrgarden files to it (ticked by default: double click, icon and, with PreviewDir, their picture in Explorer), and
; registers an uninstaller. A newer version installs over the old one (same AppId). Trees, exports and settings live outside the program folder and are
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

; The class of packaging/preview/askrgarden_preview.cpp; the first brace is doubled, as Inno Setup asks.
#define PreviewId "{{B4C2F6D8-5E1A-4C37-8F0B-6D92A1E7C345}"

[Setup]
; Never change AppId: Windows uses it to find the installed AskrGarden on upgrade and uninstall.
AppId={{14E7BF3B-0D26-4F17-A09C-F9D649E257AB}
AppName=AskrGarden
AppVersion={#AppVersion}
AppVerName=AskrGarden {#AppVersion}
AppPublisher=AskrGarden
AppPublisherURL=https://github.com/SimStm/AskrGarden
AppSupportURL=https://github.com/SimStm/AskrGarden/issues
AppUpdatesURL=https://github.com/SimStm/AskrGarden/releases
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
; the PATH task: running programs and new terminals see the change without signing out
ChangesEnvironment=yes
; the .askrgarden file type: Explorer reloads icons and thumbnails
ChangesAssociations=yes

[Languages]
Name: "en"; MessagesFile: "compiler:Default.isl"
Name: "ptbr"; MessagesFile: "compiler:Languages\BrazilianPortuguese.isl"

[CustomMessages]
en.CommandLine=Command line:
ptbr.CommandLine=Linha de comando:
en.AddToPath=Add askrgarden-cli to the PATH (use it from any terminal)
ptbr.AddToPath=Colocar o askrgarden-cli no PATH (usar de qualquer terminal)
en.ProjectFile=AskrGarden project
ptbr.ProjectFile=Projeto do AskrGarden
en.Files=Project files:
ptbr.Files=Arquivos de projeto:
en.Associate=Open .askrgarden files with AskrGarden and show their picture in Explorer
ptbr.Associate=Abrir arquivos .askrgarden com o AskrGarden e mostrar a imagem deles no Explorer

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "addtopath"; Description: "{cm:AddToPath}"; GroupDescription: "{cm:CommandLine}"
Name: "associate"; Description: "{cm:Associate}"; GroupDescription: "{cm:Files}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
#ifdef PreviewDir
; Explorer may hold the previous one: it is then replaced at the next restart.
Source: "{#PreviewDir}\askrgarden_preview.dll"; DestDir: "{app}"; Flags: ignoreversion restartreplace uninsrestartdelete

[Registry]
; The preview handler (packaging/preview) runs in Windows' isolated process; per user or for all, as the install.
Root: HKA; Subkey: "Software\Classes\CLSID\{#PreviewId}"; ValueType: string; ValueData: "AskrGarden thumbnails"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\CLSID\{#PreviewId}\InprocServer32"; ValueType: string; ValueData: "{app}\askrgarden_preview.dll"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\CLSID\{#PreviewId}\InprocServer32"; ValueType: string; ValueName: "ThreadingModel"; ValueData: "Apartment"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AskrGarden.Project\ShellEx\{{e357fccd-a995-4576-b01f-234630154e96}"; ValueType: string; ValueData: "{#PreviewId}"; Flags: uninsdeletekey; Tasks: associate
#endif

[Registry]
Root: HKA; Subkey: "Software\Classes\.askrgarden"; ValueType: string; ValueData: "AskrGarden.Project"; Flags: uninsdeletevalue; Tasks: associate
Root: HKA; Subkey: "Software\Classes\.askrgarden\OpenWithProgids"; ValueType: string; ValueName: "AskrGarden.Project"; ValueData: ""; Flags: uninsdeletevalue uninsdeletekeyifempty; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AskrGarden.Project"; ValueType: string; ValueData: "{cm:ProjectFile}"; Flags: uninsdeletekey; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AskrGarden.Project\DefaultIcon"; ValueType: string; ValueData: "{app}\askrgarden.exe,0"; Tasks: associate
Root: HKA; Subkey: "Software\Classes\AskrGarden.Project\shell\open\command"; ValueType: string; ValueData: """{app}\askrgarden.exe"" ""%1"""; Tasks: associate

[InstallDelete]
; An upgrade replaces the bundled files instead of mixing two versions' libraries.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\AskrGarden"; Filename: "{app}\askrgarden.exe"
Name: "{autodesktop}\AskrGarden"; Filename: "{app}\askrgarden.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\askrgarden.exe"; Description: "{cm:LaunchProgram,AskrGarden}"; Flags: nowait postinstall skipifsilent

[Code]
// The PATH entry is the install folder ({app}), in the user's environment for a per-user install and in the
// system's for an all-users one. It is added once, kept on upgrade while the task stays ticked, and removed when
// the task is unticked on upgrade or AskrGarden is uninstalled.
function EnvRoot: Integer;
begin
  if IsAdminInstallMode then Result := HKEY_LOCAL_MACHINE else Result := HKEY_CURRENT_USER;
end;

function EnvKey: String;
begin
  if IsAdminInstallMode then
    Result := 'SYSTEM\CurrentControlSet\Control\Session Manager\Environment'
  else
    Result := 'Environment';
end;

function SameDir(A, B: String): Boolean;
begin
  Result := CompareText(RemoveBackslashUnlessRoot(Trim(A)), RemoveBackslashUnlessRoot(Trim(B))) = 0;
end;

// The PATH without Dir; Found says whether Dir was in it.
function PathWithout(Paths, Dir: String; var Found: Boolean): String;
var
  Rest, Item: String;
  P: Integer;
begin
  Result := '';
  Found := False;
  Rest := Paths + ';';
  while Rest <> '' do begin
    P := Pos(';', Rest);
    Item := Copy(Rest, 1, P - 1);
    Delete(Rest, 1, P);
    if Item <> '' then begin
      if SameDir(Item, Dir) then
        Found := True
      else begin
        if Result <> '' then Result := Result + ';';
        Result := Result + Item;
      end;
    end;
  end;
end;

procedure AddToPath(Dir: String);
var
  Paths: String;
  Found: Boolean;
begin
  if not RegQueryStringValue(EnvRoot, EnvKey, 'Path', Paths) then Paths := '';
  PathWithout(Paths, Dir, Found);
  if Found then exit;
  if (Paths <> '') and (Paths[Length(Paths)] <> ';') then Paths := Paths + ';';
  RegWriteExpandStringValue(EnvRoot, EnvKey, 'Path', Paths + Dir);
end;

procedure RemoveFromPath(Dir: String);
var
  Paths, Kept: String;
  Found: Boolean;
begin
  if not RegQueryStringValue(EnvRoot, EnvKey, 'Path', Paths) then exit;
  Kept := PathWithout(Paths, Dir, Found);
  if Found then RegWriteExpandStringValue(EnvRoot, EnvKey, 'Path', Kept);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then begin
    if WizardIsTaskSelected('addtopath') then
      AddToPath(ExpandConstant('{app}'))
    else
      RemoveFromPath(ExpandConstant('{app}'));
  end;
end;

procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
begin
  if CurUninstallStep = usPostUninstall then RemoveFromPath(ExpandConstant('{app}'));
end;
