@echo off
title Yogi Associates website
cd /d "%~dp0"
set PY=python
where python >nul 2>nul || set PY=py -3
start "" /min cmd /c "timeout /t 2 >nul & start http://localhost:8080"
%PY% server.py 8080
pause
