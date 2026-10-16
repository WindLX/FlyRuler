# escape=`
ARG WINDOWS_IMAGE=mcr.microsoft.com/dotnet/framework/runtime:4.8-windowsservercore-ltsc2022
FROM ${WINDOWS_IMAGE}

SHELL ["powershell", "-NoLogo", "-NoProfile", "-ExecutionPolicy", "Bypass", "-Command", "$ErrorActionPreference = 'Stop'; $ProgressPreference = 'SilentlyContinue';"]
ARG PYTHON_VERSION=3.12.10
ARG RUST_TOOLCHAIN=1.97.1
ARG W64DEVKIT_VERSION=2.5.0
COPY ["tests/release/windows_msvc/", "C:/validation/"]
RUN C:\validation\install.ps1 -PythonVersion $env:PYTHON_VERSION -RustToolchain $env:RUST_TOOLCHAIN -W64devkitVersion $env:W64DEVKIT_VERSION

# The context is packages/fly_ruler, not the aircraft workspace. COPY only the
# package sources; never mount the host checkout or reuse a host native module.
COPY ["pyproject.toml", "README.md", "LICENSE", "C:/src/"]
COPY ["rust/", "C:/src/rust/"]
COPY ["python/", "C:/src/python/"]
RUN cmd /S /C C:\validation\entrypoint.cmd powershell -NoLogo -NoProfile -ExecutionPolicy Bypass -File C:\validation\build.ps1; `
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

WORKDIR C:/validation
ENTRYPOINT ["cmd", "/S", "/C", "C:\\validation\\entrypoint.cmd"]
CMD ["C:\\Python\\python.exe", "C:\\validation\\acceptance.py", "--output", "C:\\report"]
