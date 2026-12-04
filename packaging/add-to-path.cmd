@echo off
rem Puts askrgarden-cli on the PATH for your user (Windows zip), so any new terminal can run askrgarden-cli.
rem   add-to-path.cmd            add this folder to your user PATH
rem   add-to-path.cmd /remove    take it out again
rem Only your user's PATH changes; no administrator rights are needed. The installer has the same option built in.
rem The PATH is read and written raw, so entries built from other variables stay as they were; the two last
rem SetEnvironmentVariable calls only tell Windows that the environment changed.
setlocal
set "DIR=%~dp0"
if "%DIR:~-1%"=="\" set "DIR=%DIR:~0,-1%"
set "MODE=add"
if /i "%~1"=="/remove" set "MODE=remove"
powershell -NoProfile -ExecutionPolicy Bypass -Command ^
  "$d = $env:DIR; $k = Get-Item 'HKCU:\Environment';" ^
  "$old = [string]$k.GetValue('Path', '', 'DoNotExpandEnvironmentNames');" ^
  "$keep = @($old -split ';' | Where-Object { $_ -and ($_.TrimEnd('\') -ne $d.TrimEnd('\')) });" ^
  "if ($env:MODE -eq 'add') { $keep += $d };" ^
  "Set-ItemProperty 'HKCU:\Environment' -Name Path -Value ($keep -join ';') -Type ExpandString;" ^
  "[Environment]::SetEnvironmentVariable('ASKRGARDEN_PATH_SET', '1', 'User');" ^
  "[Environment]::SetEnvironmentVariable('ASKRGARDEN_PATH_SET', $null, 'User');" ^
  "if ($env:MODE -eq 'add') { Write-Host ('askrgarden-cli is on the PATH (' + $d + '). Open a new terminal and run: askrgarden-cli --version') }" ^
  "else { Write-Host 'askrgarden-cli was taken off the PATH. Open a new terminal for it to apply.' }"
if errorlevel 1 exit /b 1
rem Double-clicked from Explorer: keep the window open to read the message (not in scripts that set
rem ASKRGARDEN_NO_PAUSE).
if not defined ASKRGARDEN_NO_PAUSE echo %CMDCMDLINE% | find /i "/c" >nul && pause
