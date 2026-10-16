$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$report = 'C:\report'
New-Item -ItemType Directory -Force $report | Out-Null
Start-Transcript -Path "$report\bootstrap.log" -Append
$stage = 'prepare'
$succeeded = $false
try {
    New-Item -ItemType Directory -Force C:\validation | Out-Null
    Copy-Item C:\OEM\validation\* C:\validation -Recurse -Force
    Copy-Item C:\OEM\snapshot.json "$report\snapshot.json"
    Expand-Archive C:\OEM\source.zip -DestinationPath C:\src -Force
    $stage = 'install'
    $installOptions = @{}
    if (Test-Path C:\OEM\binutils-installer.exe) {
        $installOptions.W64devkitInstaller = 'C:\OEM\binutils-installer.exe'
    }
    & C:\validation\install.ps1 -PythonVersion '3.12.10' -RustToolchain '1.97.1' -W64devkitVersion '2.5.0' @installOptions
    $stage = 'wheel'
    & cmd.exe /S /C 'C:\validation\entrypoint.cmd powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File C:\validation\build.ps1 > C:\report\wheel.log 2>&1'
    if ($LASTEXITCODE -ne 0) { throw "Wheel stage failed: $LASTEXITCODE" }
    $stage = 'acceptance'
    & cmd.exe /S /C 'C:\validation\entrypoint.cmd C:\Python\python.exe C:\validation\acceptance.py --output C:\report\native > C:\report\native.log 2>&1'
    if ($LASTEXITCODE -ne 0) { throw "Acceptance failed: $LASTEXITCODE" }
    $stage = 'state-space'
    & cmd.exe /S /C 'C:\validation\entrypoint.cmd C:\Python\python.exe C:\validation\state_space_acceptance.py --output C:\report\state-space > C:\report\state-space.log 2>&1'
    if ($LASTEXITCODE -ne 0) { throw "State-space acceptance failed: $LASTEXITCODE" }
    @{ status = 'passed'; stage = $stage } | ConvertTo-Json | Set-Content "$report\vm-status.json"
    $succeeded = $true
} catch {
    @{ status = 'failed'; stage = $stage; error = $_.ToString() } | ConvertTo-Json | Set-Content "$report\vm-status.json"
    Write-Output $_
} finally {
    Stop-Transcript
    Copy-Item $report '\\host.lan\Data\' -Recurse -Force
}
if (-not $succeeded) { exit 1 }
