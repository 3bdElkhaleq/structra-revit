@echo off
REM تثبيت STRUCTRA + PyRebar في مجلد إضافات pyRevit
cd /d "%~dp0"
where python >nul 2>nul
if %errorlevel%==0 (
  python "%~dp0install_STRUCTRA.py"
) else (
  py -3 "%~dp0install_STRUCTRA.py"
)
echo.
echo خلص. شوف install_log.txt لو فيه أي رسالة.
pause
