@echo off
REM ============================================================
REM  Chess Trainer v2 - build script (Windows, NO admin rights needed)
REM  Produces:  dist\ChessTrainer\ChessTrainer.exe
REM             ChessTrainer-v2-win64.zip   (this is what you upload/share)
REM ============================================================
setlocal
cd /d "%~dp0"

where py >nul 2>nul
if errorlevel 1 (
  echo Python was not found.
  echo Install it from https://www.python.org/downloads/  and choose
  echo "Install for current user" - no admin needed. Keep "tcl/tk" ticked.
  echo Then run this file again.
  pause
  exit /b 1
)

echo [1/3] Installing PyInstaller for the current user only...
py -m pip install --user --upgrade pyinstaller
if errorlevel 1 ( echo pip failed - check your internet connection. & pause & exit /b 1 )

echo [2/3] Building ChessTrainer.exe ...
py -m PyInstaller --noconfirm --clean --onedir --windowed --name ChessTrainer main.py
if errorlevel 1 ( echo Build failed. & pause & exit /b 1 )

echo [3/3] Creating ChessTrainer-v2-win64.zip ...
if exist ChessTrainer-v2-win64.zip del ChessTrainer-v2-win64.zip
powershell -NoProfile -Command "Compress-Archive -Path 'dist\ChessTrainer' -DestinationPath 'ChessTrainer-v2-win64.zip' -Force"

echo.
echo Done!  Test it:  dist\ChessTrainer\ChessTrainer.exe
echo Share it:        ChessTrainer-v2-win64.zip
pause
