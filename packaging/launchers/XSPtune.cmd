@echo off
rem XSPtune launcher for Windows: opens XSPtune if it is installed; otherwise installs it, showing every
rem step: uv (official installer from astral.sh) if missing, then XSPtune from the package that comes with
rem this launcher (@WHEEL@, SHA-256 checked) with Python and Qt downloaded by uv, into the user's folder.
rem Adds XSPtune to the Start menu. Uninstall from XSPtune: Help > Uninstall XSPtune.
setlocal
set "WHEEL=%~dp0@WHEEL@"
set "SOURCE=%WHEEL%[gui]"
if defined XSPTUNE_SOURCE set "SOURCE=%XSPTUNE_SOURCE%"
set "BIN=%USERPROFILE%\.local\bin"
set "PATH=%BIN%;%PATH%"

if exist "%BIN%\xsptune-gui.exe" (
  start "" "%BIN%\xsptune-gui.exe"
  exit /b 0
)

echo.
echo   XSPtune @VERSION@ - first start
echo.
echo   XSPtune is not installed yet. This window installs it from official sources:
echo     1. uv, the Python installer from astral.sh (only if it is missing);
echo     2. XSPtune, which comes with this download, with Python 3.15 and Qt, downloaded by uv
echo        (about 200 MB, only this once).
echo   Everything goes into your user folder. No administrator rights are needed.
echo.
echo   Press any key to continue, or close this window to cancel.
pause >nul

where uv >nul 2>nul
if errorlevel 1 (
  echo.
  echo   ^> Installing uv: irm https://astral.sh/uv/install.ps1 ^| iex
  powershell -NoProfile -ExecutionPolicy ByPass -Command "$env:UV_NO_MODIFY_PATH=1; irm https://astral.sh/uv/install.ps1 | iex"
  if errorlevel 1 goto fail
)

if defined XSPTUNE_SOURCE goto verified
if not exist "%WHEEL%" goto damaged
set "GOT="
for /f "usebackq delims=" %%h in (`powershell -NoProfile -Command "(Get-FileHash -Algorithm SHA256 -LiteralPath $env:WHEEL).Hash.ToLower()"`) do set "GOT=%%h"
if /i not "%GOT%"=="@WHEEL_SHA256@" goto damaged
:verified

echo.
echo   ^> uv tool install --python 3.15 "%SOURCE%"
uv tool install --force --python 3.15 "%SOURCE%"
if errorlevel 1 goto fail
if not exist "%BIN%\xsptune-gui.exe" goto fail

if not exist "%LOCALAPPDATA%\XSPtune" mkdir "%LOCALAPPDATA%\XSPtune"
copy /y "%~dp0xsptune.ico" "%LOCALAPPDATA%\XSPtune\xsptune.ico" >nul
powershell -NoProfile -Command "$s = (New-Object -ComObject WScript.Shell).CreateShortcut([Environment]::GetFolderPath('Programs') + '\XSPtune.lnk'); $s.TargetPath = $env:BIN + '\xsptune-gui.exe'; $s.IconLocation = $env:LOCALAPPDATA + '\XSPtune\xsptune.ico'; $s.Save()"

echo.
echo   XSPtune is installed and is in the Start menu. Opening it...
start "" "%BIN%\xsptune-gui.exe"
timeout /t 5 >nul
exit /b 0

:damaged
echo.
echo   XSPtune's package in this download is missing, damaged or was changed. Download the launcher again.
pause
exit /b 1

:fail
echo.
echo   XSPtune could not be installed. Nothing else was changed.
pause
exit /b 1
