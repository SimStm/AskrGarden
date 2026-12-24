@echo off
rem Builds askrgarden_preview.dll (thumbnails of .askrgarden files in Explorer) with the Visual C++ tools.
rem   packaging\preview\build.cmd [output folder]      default: build\preview
setlocal
set "HERE=%~dp0"
set "OUT=%~1"
if "%OUT%"=="" set "OUT=%HERE%..\..\build\preview"
if not exist "%OUT%" mkdir "%OUT%"
where cl >nul 2>nul && goto compile
set "WHERE=%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe"
if not exist "%WHERE%" echo Visual C++ tools not found& exit /b 1
for /f "usebackq tokens=*" %%i in (`"%WHERE%" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "VS=%%i"
if not defined VS echo Visual C++ tools not found& exit /b 1
call "%VS%\VC\Auxiliary\Build\vcvars64.bat" >nul || exit /b 1
:compile
cl /nologo /std:c++17 /EHsc /O2 /W4 /WX /MT /LD /DUNICODE /D_UNICODE /Fo"%OUT%\\" /Fe"%OUT%\askrgarden_preview.dll" ^
  "%HERE%askrgarden_preview.cpp" /link /DEF:"%HERE%askrgarden_preview.def" /DYNAMICBASE /NXCOMPAT /guard:cf ^
  shlwapi.lib crypt32.lib ole32.lib gdi32.lib windowscodecs.lib user32.lib
