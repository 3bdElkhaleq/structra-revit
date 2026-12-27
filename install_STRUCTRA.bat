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
if "%errorlevel%"=="2" (
  echo تحذير: pyRevit مش موجود — مفيش أي ملف اتنسخ. سطّب pyRevit وشغّل الملف تاني.
) else (
  echo خلص التثبيت. شوف install_log.txt لو فيه أي رسالة.
)
pause
