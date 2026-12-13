@echo off
cd /d "%~dp0server"
if not exist ".winlibs\soundcard\__init__.py" (
    python -m pip install --target .winlibs soundcard==0.4.6
    if errorlevel 1 goto done
)
python windows_server.py
:done
pause
