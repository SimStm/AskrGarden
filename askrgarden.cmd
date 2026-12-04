@echo off
rem AskrGarden editor from a source checkout: its own window; the server stops when the window is closed.
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
if exist "%~dp0.venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" -m treegen.desktop %*
) else (
  start "" pyw -3 -m treegen.desktop %*
)
