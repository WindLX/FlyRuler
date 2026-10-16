@echo off
call C:\BuildTools\Common7\Tools\VsDevCmd.bat -arch=x64 -host_arch=x64
if errorlevel 1 exit /b %errorlevel%
set "PATH=C:\Python;C:\Python\Scripts;%USERPROFILE%\.cargo\bin;%PATH%"
set "CC=cl"
set "CXX=cl"
set "CMAKE_GENERATOR=Ninja"
set "PYTHONNOUSERSITE=1"
set "PYTHONPATH="
set "FLYRULER_COFF_OBJCOPY=C:\binutils\w64devkit\bin\objcopy.exe"
%*
exit /b %errorlevel%
