; CouchPad setup: the tray app, Start-menu entry, firewall rule, and the ViGEmBus driver (installed only if missing).
; Build with build_setup.ps1, which passes the defines below. Requires Inno Setup 6.7+.

#ifndef AppVersion
  #define AppVersion "0.0.0"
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

[Setup]
AppId={{8C5D3B9E-4F2A-4E7B-9C1D-6A2F0E3B7C41}
AppName=CouchPad
AppVersion={#AppVersion}
AppVerName=CouchPad {#AppVersion}
AppPublisher=CouchPad
AppComments=Use your phone as a game controller, media remote and touchpad for this PC.
VersionInfoVersion={#AppVersion}
VersionInfoDescription=CouchPad Setup
DefaultDirName={autopf}\CouchPad
DisableProgramGroupPage=yes
; Installing the driver and the firewall rule need administrator rights, once, at the start.
PrivilegesRequired=admin
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir={#Root}\dist
OutputBaseFilename=CouchPadSetup
SetupIconFile={#Root}\static\couchpad.ico
UninstallDisplayIcon={app}\CouchPad.exe
UninstallDisplayName=CouchPad
WizardStyle=modern dark
WizardImageFile={#ArtDir}\wizard-large-100.bmp,{#ArtDir}\wizard-large-150.bmp,{#ArtDir}\wizard-large-200.bmp
WizardSmallImageFile={#ArtDir}\wizard-small-100.bmp,{#ArtDir}\wizard-small-150.bmp,{#ArtDir}\wizard-small-200.bmp
Compression=lzma2/max
SolidCompression=yes
; Ask the user to exit a running CouchPad before files are replaced (matches the tray app's single-instance mutex).
AppMutex=Local\CouchPad.Tray
CloseApplications=yes
RestartApplications=no

[Messages]
WelcomeLabel2=This will install CouchPad {#AppVersion}: use your phone as a game controller, media remote and touchpad for this PC.%n%nSetup also installs the ViGEmBus driver (by Nefarius Software Solutions) if it is missing, so Windows and your games see an Xbox controller.
FinishedLabel=CouchPad is installed.%n%nTo connect: turn on Mobile hotspot on this PC, join it from your phone, then scan the QR code in the CouchPad window. The window walks you through each step.

[Tasks]
Name: desktopicon; Description: "Create a desktop shortcut"; GroupDescription: "Shortcuts:"

[Files]
Source: "{#SourceExe}"; DestDir: "{app}"; Flags: ignoreversion
; Extracted and run only when the driver is missing (see [Code]).
Source: "{#Root}\{#DriverSetup}"; Flags: dontcopy

[Icons]
Name: "{autoprograms}\CouchPad"; Filename: "{app}\CouchPad.exe"; Comment: "Phone controller, media remote and touchpad"
Name: "{autodesktop}\CouchPad"; Filename: "{app}\CouchPad.exe"; Tasks: desktopicon

[Run]
; Phones on the laptop's hotspot arrive on a network Windows treats as Public, so allow both profiles.
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CouchPad"""; Flags: runhidden waituntilterminated
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall add rule name=""CouchPad"" dir=in action=allow program=""{app}\CouchPad.exe"" enable=yes profile=private,public"; StatusMsg: "Allowing CouchPad through Windows Firewall..."; Flags: runhidden waituntilterminated
Filename: "{app}\CouchPad.exe"; Description: "Start CouchPad"; Flags: nowait postinstall skipifsilent runasoriginaluser

[UninstallRun]
Filename: "{sys}\netsh.exe"; Parameters: "advfirewall firewall delete rule name=""CouchPad"""; Flags: runhidden waituntilterminated; RunOnceId: "RemoveFirewallRule"

[Code]
var
  RestartAfterDriver: Boolean;

function DriverInstalled: Boolean;
begin
  Result := RegKeyExists(HKLM, 'SYSTEM\CurrentControlSet\Services\ViGEmBus');
end;

{ Install ViGEmBus with a progress bar only (no clicks). The driver stays installed on uninstall:
  other apps may use it, and removing a driver while a game holds a virtual pad is risky. }
procedure InstallDriver;
var
  Code: Integer;
begin
  if DriverInstalled then
    Exit;
  WizardForm.StatusLabel.Caption := 'Installing the ViGEmBus controller driver...';
  ExtractTemporaryFile('{#DriverSetup}');
  if not Exec(ExpandConstant('{tmp}\{#DriverSetup}'), '/passive /norestart', '', SW_SHOW, ewWaitUntilTerminated, Code) then
    SuppressibleMsgBox('The controller driver setup could not be started: ' + SysErrorMessage(Code) + #13#10#13#10 +
      'CouchPad will still install. Run setup again to retry the driver.', mbError, MB_OK, IDOK)
  else if (Code = 3010) or (Code = 1641) then
    RestartAfterDriver := True
  else if Code <> 0 then
    SuppressibleMsgBox(Format('The controller driver setup ended with code %d.', [Code]) + #13#10#13#10 +
      'CouchPad will still install. Run setup again to retry the driver.', mbError, MB_OK, IDOK);
end;

procedure CurStepChanged(CurStep: TSetupStep);
begin
  if CurStep = ssPostInstall then
    InstallDriver;
end;

function NeedRestart: Boolean;
begin
  Result := RestartAfterDriver;
end;
