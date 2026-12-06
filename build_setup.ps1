# Build dist\CouchPadSetup.exe: the CouchPad tray app plus the ViGEmBus driver installer.
# Needs .venv with requirements-build.txt, Inno Setup 6.7+ (winget install JRSoftware.InnoSetup),
# and the official ViGEmBus setup (ViGEmBus_<version>_x64_x86_arm64.exe) in the project root.
param(
    [string]$Python = "$PSScriptRoot\.venv\Scripts\python.exe",
    [string]$Iscc,
    [string]$DriverSetup = 'ViGEmBus_1.22.0_x64_x86_arm64.exe'
)
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath $Python)) { throw "Create .venv and install requirements-build.txt first." }
    if (-not $Iscc) {
        $Iscc = @("$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe", "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
                  "$env:ProgramFiles\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    }
    if (-not $Iscc) { throw "Inno Setup 6 not found. Install it with: winget install JRSoftware.InnoSetup" }

    # Only ever ship the genuine driver installer.
    $driver = Join-Path $PSScriptRoot $DriverSetup
    if (-not (Test-Path -LiteralPath $driver)) { throw "Put $DriverSetup (from github.com/nefarius/ViGEmBus/releases) in $PSScriptRoot." }
    $signature = Get-AuthenticodeSignature -LiteralPath $driver
    if ($signature.Status -ne 'Valid' -or $signature.SignerCertificate.Subject -notmatch 'O=Nefarius Software Solutions') {
        throw "$DriverSetup is not validly signed by Nefarius Software Solutions ($($signature.Status)). Download it again."
    }

    $version = (& $Python -c "import server; print(server.__version__)").Trim()
    $fileVersion = (& $Python -c "from server.version import windows_tuple as w; import server; print('.'.join(map(str, w(server.__version__))))").Trim()
    Write-Host "Building CouchPad $version setup"

    # The app goes to a staging folder, so this works even while CouchPad runs from dist\.
    $stage = Join-Path $PSScriptRoot 'build\stage'
    & "$PSScriptRoot\build_exe.ps1" -Python $Python -DistPath $stage

    $art = Join-Path $PSScriptRoot 'build\installer-art'
    & $Python tools\make_installer_art.py $art
    if ($LASTEXITCODE -ne 0) { throw "Installer artwork failed." }

    $ErrorActionPreference = 'Continue'
    & $Iscc /Qp "/DAppVersion=$version" "/DFileVersion=$fileVersion" "/DRoot=$PSScriptRoot" "/DSourceExe=$stage\CouchPad.exe" `
        "/DDriverSetup=$DriverSetup" "/DArtDir=$art" installer\CouchPad.iss
    $code = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($code -ne 0) { throw "Installer build failed (ISCC exit code $code)." }
    Write-Host "Ready: $PSScriptRoot\dist\CouchPadSetup.exe"
} finally {
    Pop-Location
}
