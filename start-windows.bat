@echo off
cd /d %~dp0
set PYTHONPATH=src
python pack_entry.py
pause
