param(
    [Parameter(Mandatory=$true)][string]$PythonVersion,
    [Parameter(Mandatory=$true)][string]$RustToolchain,
    [Parameter(Mandatory=$true)][string]$W64devkitVersion,
    [string]$W64devkitInstaller = '',
    [ValidateSet('all', 'native-tools')][string]$Phase = 'all'
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# Python artifact paths include content identities and can exceed MAX_PATH.
# This is the same system setting as the Python installer's path-limit action;
# MSVC still needs the separate short CMake workspace.
Set-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem' -Name LongPathsEnabled -Value 1 -Type DWord

if ($Phase -eq 'all') {
    Invoke-WebRequest 'https://aka.ms/vs/17/release/vs_buildtools.exe' -OutFile C:\vs_buildtools.exe
    $installer = Start-Process C:\vs_buildtools.exe -Wait -PassThru -ArgumentList @(
        '--quiet', '--wait', '--norestart', '--nocache', '--installPath', 'C:\BuildTools',
        '--add', 'Microsoft.VisualStudio.Component.VC.Tools.x86.x64',
        '--add', 'Microsoft.VisualStudio.Component.Windows11SDK.22621'
    )
    if ($installer.ExitCode -notin @(0, 3010)) { throw "Build Tools exit code $($installer.ExitCode)" }
    Remove-Item C:\vs_buildtools.exe

    Invoke-WebRequest "https://www.python.org/ftp/python/$PythonVersion/python-$PythonVersion-amd64.exe" -OutFile C:\python-install.exe
    $installer = Start-Process C:\python-install.exe -Wait -PassThru -ArgumentList @(
        '/quiet', 'InstallAllUsers=1', 'TargetDir=C:\Python', 'Include_test=0', 'PrependPath=0'
    )
    if ($installer.ExitCode -notin @(0, 3010)) { throw "Python installer exit code $($installer.ExitCode)" }
    Remove-Item C:\python-install.exe

    Invoke-WebRequest 'https://static.rust-lang.org/rustup/dist/x86_64-pc-windows-msvc/rustup-init.exe' -OutFile C:\rustup-init.exe
    & C:\rustup-init.exe -y --profile minimal --default-host x86_64-pc-windows-msvc --default-toolchain $RustToolchain
    if ($LASTEXITCODE -ne 0) { throw "rustup failed: $LASTEXITCODE" }
    Remove-Item C:\rustup-init.exe
}

# llvm-objcopy's binary input produces ELF, not the COFF object required here.
# Use only GNU binutils from this fixed distribution; its GCC is never on PATH.
if ($W64devkitInstaller) {
    Copy-Item $W64devkitInstaller C:\binutils-install.exe -Force
} else {
    Invoke-WebRequest "https://github.com/skeeto/w64devkit/releases/download/v$W64devkitVersion/w64devkit-x64-$W64devkitVersion.7z.exe" -OutFile C:\binutils-install.exe
}
$extractor = Start-Process C:\binutils-install.exe -Wait -PassThru -ArgumentList @('-y', '-oC:\binutils')
if ($extractor.ExitCode -ne 0) { throw "binutils extraction failed: $($extractor.ExitCode)" }
Remove-Item C:\binutils-install.exe
if (-not (Test-Path C:\binutils\w64devkit\bin\objcopy.exe)) { throw 'GNU objcopy is missing' }

& C:\Python\python.exe -m pip install 'maturin>=1.15,<2' 'cmake>=3.20' ninja
if ($LASTEXITCODE -ne 0) { throw "Build tooling installation failed: $LASTEXITCODE" }
