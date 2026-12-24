@echo off
setlocal
rem Do not run programs or Python modules that happen to lie in this folder
set "NoDefaultCurrentDirectoryInExePath=1"
set "PYTHONSAFEPATH=1"
py "%~dp0esp_on_fire.py" %*
pause
