$ErrorActionPreference = 'Stop'
Set-Location C:\src
& python -m maturin build --release --locked --interpreter C:\Python\python.exe --out C:\wheels
if ($LASTEXITCODE -ne 0) { throw "Source wheel build failed: $LASTEXITCODE" }
$wheels = @(Get-ChildItem C:\wheels\*.whl)
if ($wheels.Count -ne 1) { throw 'Expected exactly one freshly built wheel' }
& python -m pip install --only-binary=:all: $wheels[0].FullName
if ($LASTEXITCODE -ne 0) { throw "Wheel/dependency installation failed: $LASTEXITCODE" }
& python -m pip freeze --all | Set-Content C:\validation\requirements-resolved.txt
if ($LASTEXITCODE -ne 0) { throw "Cannot record installed dependencies: $LASTEXITCODE" }
