@echo off
setlocal
chcp 65001 >nul
where py.exe >nul 2>&1
if errorlevel 1 goto usepython
py -3 -X utf8 "%~dp0google-flow\scripts\integration.py" uninstall
goto done
:usepython
python -X utf8 "%~dp0google-flow\scripts\integration.py" uninstall
:done
set "RESULT=%ERRORLEVEL%"
if not "%RESULT%"=="0" echo Google Flow uninstall failed. Check Python 3.9+ and the message above.
if not defined CI pause
exit /b %RESULT%
