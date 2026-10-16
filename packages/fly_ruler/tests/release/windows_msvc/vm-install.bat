@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File C:\OEM\vm-bootstrap.ps1
exit /b %errorlevel%
