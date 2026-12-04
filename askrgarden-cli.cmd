@echo off
rem AskrGarden command line from a source checkout: the same program as the released askrgarden-cli.
setlocal
set "PYTHONPATH=%~dp0;%PYTHONPATH%"
set "PY=%~dp0.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=py -3"
%PY% -c "import sys; from treegen.desktop import cli_main; sys.exit(cli_main())" %*
