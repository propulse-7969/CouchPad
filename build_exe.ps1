param([string]$Python = "$PSScriptRoot\.venv\Scripts\python.exe", [string]$DistPath = "$PSScriptRoot\dist")
$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    if (-not (Test-Path -LiteralPath $Python)) { throw "Create .venv and install requirements-build.txt first." }
    # Windows PowerShell 5 treats redirected native stderr as PowerShell errors.
    # PyInstaller logs progress to stderr; use its actual exit code for failure.
    # Version shown in the exe's Properties -> Details, from server/__init__.py.
    $versionFile = Join-Path $PSScriptRoot 'build\version_info.txt'
    & $Python tools\version_info.py $versionFile
    if ($LASTEXITCODE -ne 0) { throw "Could not write the version resource." }
    $ErrorActionPreference = 'Continue'
    & $Python -m PyInstaller --noconfirm --distpath $DistPath --version-file $versionFile --onefile --windowed --name CouchPad --icon static\couchpad.ico --add-data 'static:static' --collect-all vgamepad --collect-submodules pynput --hidden-import uvicorn.protocols.http.h11_impl --hidden-import uvicorn.protocols.websockets.websockets_sansio_impl --hidden-import uvicorn.lifespan.on --exclude-module pytest --exclude-module PIL --exclude-module numpy couchpad_tray.py
    $buildExitCode = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($buildExitCode -ne 0) { throw "Executable build failed." }
    Write-Host "Ready: $DistPath\CouchPad.exe"
} finally {
    Pop-Location
}
