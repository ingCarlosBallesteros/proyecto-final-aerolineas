@echo off
cd /d "%~dp0"
py -3 -B main.py --open
if errorlevel 1 pause
