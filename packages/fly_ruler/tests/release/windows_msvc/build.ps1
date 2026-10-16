param(
    [string]$SourceDirectory = 'C:\src',
    [string]$WheelDirectory = 'C:\wheels'
)
$ErrorActionPreference = 'Stop'
Set-Location $SourceDirectory
& python -m maturin build --release --locked --interpreter C:\Python\python.exe --out $WheelDirectory
if ($LASTEXITCODE -ne 0) { throw "Source wheel build failed: $LASTEXITCODE" }
$wheels = @(Get-ChildItem (Join-Path $WheelDirectory '*.whl'))
if ($wheels.Count -ne 1) { throw 'Expected exactly one freshly built wheel' }
& python -m pip install --only-binary=:all: --force-reinstall $wheels[0].FullName
if ($LASTEXITCODE -ne 0) { throw "Wheel/dependency installation failed: $LASTEXITCODE" }
& python -m pip freeze --all | Set-Content C:\validation\requirements-resolved.txt
if ($LASTEXITCODE -ne 0) { throw "Cannot record installed dependencies: $LASTEXITCODE" }
