@echo off
rem Creates a desktop shortcut with the ESP on Fire icon that runs start.bat
set "ESP_ON_FIRE=%~dp0"
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoProfile -Command "$d = $env:ESP_ON_FIRE; $s = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'ESP on Fire.lnk')); $s.TargetPath = Join-Path $d 'start.bat'; $s.WorkingDirectory = $d; $s.WindowStyle = 7; $s.IconLocation = (Join-Path $d 'assets\esp_on_fire.ico') + ',0'; $s.Save()" && echo Shortcut created on the desktop.
pause
