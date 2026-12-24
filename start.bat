@echo off
rem Without options: icon next to the clock. With options, for example --test: console program.
setlocal
rem Do not run programs or Python modules that happen to lie in this folder
set "NoDefaultCurrentDirectoryInExePath=1"
set "PYTHONSAFEPATH=1"
cd /d "%SystemRoot%"
if not "%~1"=="" goto console
where /q pyw || goto console_tray
start "" pyw "%~dp0esp_on_fire.py" --tray
exit /b
:console_tray
py "%~dp0esp_on_fire.py" --tray
if errorlevel 1 pause
exit /b
:console
py "%~dp0esp_on_fire.py" %*
pause
