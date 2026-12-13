@echo off
cd /d "%~dp0"
if exist "server\windows_receiver.py" cd server
if not exist ".winlibs\soundcard\__init__.py" (
    python -m pip install --target .winlibs soundcard==0.4.6
    if errorlevel 1 goto done
)
python windows_receiver.py
:done
pause
