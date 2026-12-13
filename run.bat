@echo off
cd /d "%~dp0"
python -m pip install -r requirements.txt
set "PATH=%PATH%;C:\Program Files\LibreOffice\program"
start "" http://127.0.0.1:8080
python app.py
pause
