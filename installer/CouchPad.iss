; CouchPad setup, installed per user so updates never need administrator rights.
;
; One elevated step, run only when needed (one UAC prompt, normally on the first install only):
;   - remove an old all-users install (CouchPad 1.0.0 test builds lived in Program Files)
;   - install the ViGEmBus driver if missing
;   - add or repair the Windows Firewall rule for this user's CouchPad.exe
;
; Silent update (what the in-app updater runs):
;   CouchPadSetup.exe /VERYSILENT /SUPPRESSMSGBOXES /NORESTART
; waits for the running app to exit, replaces it, and relaunches it with --updated.
;
; Build with build_setup.ps1, which passes the defines below. Requires Inno Setup 6.7+.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
; Windows file properties only take numbers (1.3.0-beta.1 -> 1.3.0.0); AppVersion keeps the full text.
#ifndef FileVersion
  #define FileVersion "0.0.0.0"
#endif
#ifndef Root
  #define Root ".."
#endif
#ifndef SourceExe
  #define SourceExe Root + "\dist\CouchPad.exe"
#endif
#ifndef DriverSetup
  #define DriverSetup "ViGEmBus_1.22.0_x64_x86_arm64.exe"
#endif
#ifndef ArtDir
  #define ArtDir Root + "\build\installer-art"
#endif
#define AppGuid "{8C5D3B9E-4F2A-4E7B-9C1D-6A2F0E3B7C41}"

[Setup]
AppId={{#AppGuid}
AppName=CouchPad
AppVersion={#AppVersion}
AppVerName=CouchPad {#AppVersion}
AppPublisher=CouchPad
AppPublisherURL=https://github.com/propulse-7969/CouchPad
AppSupportURL=https://github.com/propulse-7969/CouchPad/issues
AppUpdatesURL=https://github.com/propulse-7969/CouchPad/releases
AppComments=Use your phone as a game controller, media remote and touchpad for this PC.
VersionInfoVersion={#FileVersion}
VersionInfoProductTextVersion={#AppVersion}
VersionInfoDescription=CouchPad Setup
; Per user: %LOCALAPPDATA%\Programs\CouchPad, no admin rights for the app itself or its updates.
PrivilegesRequired=lowest
DefaultDirName={localappdata}\Programs\CouchPad
DisableDirPage=yes
DisableProgramGroupPage=yes
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Root}\dist
OutputBaseFilename=CouchPadSetup
SetupIconFile={#Root}\static\couchpad.ico
UninstallDisplayIcon={app}\CouchPad.exe
UninstallDisplayName=CouchPad
LicenseFile={#Root}\LICENSE
WizardStyle=modern dark
WizardImageFile={#ArtDir}\wizard-large-100.bmp,{#ArtDir}\wizard-large-150.bmp,{#ArtDir}\wizard-large-200.bmp
WizardSmallImageFile={#ArtDir}\wizard-small-100.bmp,{#ArtDir}\wizard-small-150.bmp,{#ArtDir}\wizard-small-200.bmp
Compression=lzma2/max
SolidCompression=yes
; The running app is handled in InitializeSetup (waits in silent updates, asks otherwise).
CloseApplications=no

[Messages]
WelcomeLabel2=This will install CouchPad {#AppVersion}: use your phone as a game controller, media remote and touchpad for this PC.%n%nSetup also installs the ViGEmBus driver (by Nefarius Software Solutions) if it is missing, so Windows and your games see an Xbox controller. Windows will ask for permission once for the driver and firewall.
FinishedLabel=CouchPad is installed.%n%nTo connect: turn on Mobile hotspot on this PC, join it from your phone, then scan the QR code in the CouchPad window. The window walks you through each step.

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; Flags: ignoreversion
Source: "{#Root}\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "{#Root}\THIRD_PARTY_NOTICES.md"; DestDir: "{app}"; DestName: "THIRD_PARTY_NOTICES.txt"; Flags: ignoreversion
; Extracted and run only when the driver is missing (see [Code]).
Source: "{#Root}\{#DriverSetup}"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\CouchPad"; Filename: "{app}\CouchPad.exe"; Comment: "Phone controller, media remote and touchpad"
Name: "{autodesktop}\CouchPad"; Filename: "{app}\CouchPad.exe"; Tasks: desktopicon

[Run]
; Interactive install: offer to start it. Silent update: always relaunch, telling the app it was updated.
; Both are postinstall so they run after the elevated step (driver, firewall) in CurStepChanged.
Filename: "{app}\CouchPad.exe"; Description: "Start CouchPad"; Flags: nowait postinstall skipifsilent
Filename: "{app}\CouchPad.exe"; Parameters: "--updated"; Flags: nowait postinstall; Check: WizardSilent

[Code]
const
  Mutex = 'Local\CouchPad.Tray';
  OldUninstallKey = 'Software\Microsoft\Windows\CurrentVersion\Uninstall\{#AppGuid}_is1';

var
  RestartAfterDriver: Boolean;

{ ---------- The running app ---------- }

function InitializeSetup: Boolean;
var
  Waited: Integer;
begin
  Result := True;
  Waited := 0;
  while CheckForMutexes(Mutex) do
  begin
    if WizardSilent then
    begin
      { The updater exits CouchPad right after starting us; give it time to release the controller. }
      if Waited >= 30000 then
      begin
        Log('CouchPad is still running after 30 s; giving up.');
        Result := False;
        Exit;
      end;
      Sleep(250);
      Waited := Waited + 250;
    end
    else if MsgBox('CouchPad is running.' + #13#10#13#10 +
                   'Right-click its tray icon, choose Exit CouchPad, then click Retry.',
                   mbInformation, MB_RETRYCANCEL) = IDCANCEL then
    begin
      Result := False;
      Exit;
    end;
  end;
end;

{ ---------- What needs administrator rights ---------- }

function DriverInstalled: Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

function OldAllUsersUninstaller: String;
begin
  Result := '';
  if RegQueryStringValue(HKLM64, OldUninstallKey, 'UninstallString', Result) then
    Result := RemoveQuotes(Result);
end;

{ True when a rule named CouchPad already allows this exact exe (reading rules needs no admin). }
function FirewallRuleCurrent: Boolean;
var
  Output: TExecOutput;
  Code, I: Integer;
  Text: String;
begin
  Result := False;
  if not ExecAndCaptureOutput(ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall show rule name=CouchPad verbose',
                              '', SW_HIDE, ewWaitUntilTerminated, Code, Output) or (Code <> 0) then
    Exit;
  Text := '';
  for I := 0 to GetArrayLength(Output.StdOut) - 1 do
    Text := Text + Output.StdOut[I] + #10;
  Result := Pos(Lowercase(ExpandConstant('{app}\CouchPad.exe')), Lowercase(Text)) > 0;
end;

{ Write one batch file with every elevated task, so the user sees a single UAC prompt. }
procedure RunElevatedStep;
var
  Script, ResultFile, Old, Driver, Line: String;
  Code: Integer;
  Lines: TArrayOfString;
begin
  Old := OldAllUsersUninstaller;
  if (Old = '') and DriverInstalled and FirewallRuleCurrent then
  begin
    Log('Elevated step not needed: driver present, firewall rule current, no old install.');
    Exit;  { nothing to do: the normal case for updates }
  end;
  { Keep the argument list on this line: Inno reads a line starting with '[' as a new section. }
  Log(Format('Elevated step needed: old install=%s, driver installed=%d, firewall rule current=%d', [Old, Ord(DriverInstalled), Ord(FirewallRuleCurrent)]));

  Script := ExpandConstant('{tmp}\couchpad-admin.cmd');
  ResultFile := ExpandConstant('{tmp}\couchpad-admin.result');
  Line := '@echo off' + #13#10 + 'setlocal' + #13#10 + 'set DRIVER=0' + #13#10;
  if Old <> '' then
    { Inno uninstallers relaunch from a temp copy and return at once; wait until the old install is
      really gone, or its firewall-rule cleanup could delete the rule added below. }
    Line := Line + '"' + Old + '" /VERYSILENT /SUPPRESSMSGBOXES /NORESTART' + #13#10 +
      'set /a WAITED=0' + #13#10 +
      ':waitold' + #13#10 +
      'reg query "HKLM\' + OldUninstallKey + '" /reg:64 >nul 2>&1 || goto oldgone' + #13#10 +
      'set /a WAITED+=1' + #13#10 +
      'if %WAITED% geq 60 goto oldgone' + #13#10 +
      'ping -n 2 127.0.0.1 >nul' + #13#10 +
      'goto waitold' + #13#10 +
      ':oldgone' + #13#10;
  if not DriverInstalled then
  begin
    ExtractTemporaryFile('{#DriverSetup}');
    Driver := ExpandConstant('{tmp}\{#DriverSetup}');
    Line := Line + '"' + Driver + '" /passive /norestart' + #13#10 + 'set DRIVER=%ERRORLEVEL%' + #13#10;
  end;
  Line := Line +
    'netsh advfirewall firewall delete rule name=CouchPad >nul 2>&1' + #13#10 +
    'netsh advfirewall firewall add rule name=CouchPad dir=in action=allow program="' +
      ExpandConstant('{app}\CouchPad.exe') + '" enable=yes profile=private,public >nul' + #13#10 +
    'echo %DRIVER%> "' + ResultFile + '"' + #13#10;
  SaveStringToFile(Script, Line, False);

  WizardForm.StatusLabel.Caption := 'Installing the controller driver and firewall rule...';
  if not ShellExec('runas', ExpandConstant('{cmd}'), '/c "' + Script + '"', '', SW_HIDE, ewWaitUntilTerminated, Code) then
  begin
    SuppressibleMsgBox('Windows permission was not granted, so the controller driver and firewall rule were not set up.' + #13#10#13#10 +
      'CouchPad is installed; run setup again to finish this step.', mbError, MB_OK, IDOK);
    Exit;
  end;

  if LoadStringsFromFile(ResultFile, Lines) and (GetArrayLength(Lines) > 0) then
  begin
    Code := StrToIntDef(Trim(Lines[0]), 0);
    if (Code = 3010) or (Code = 1641) then
      RestartAfterDriver := True
    else if Code <> 0 then
      SuppressibleMsgBox(Format('The controller driver setup ended with code %d.', [Code]) + #13#10#13#10 +
        'CouchPad is installed; run setup again to retry the driver.', mbError, MB_OK, IDOK);
  end;
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    RunElevatedStep;
end;

function NeedRestart: Boolean;
begin
  Result := RestartAfterDriver;
end;

{ ---------- Uninstall ---------- }

{ The driver stays (other apps may use it). The firewall rule needs admin to remove, so ask once. }
procedure CurUninstallStepChanged(CurUninstallStep: TUninstallStep);
var
  Code: Integer;
begin
  if CurUninstallStep = usPostUninstall then
    ShellExec('runas', ExpandConstant('{sys}\netsh.exe'), 'advfirewall firewall delete rule name=CouchPad',
              '', SW_HIDE, ewWaitUntilTerminated, Code);
end;
