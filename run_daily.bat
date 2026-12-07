@echo off
rem Runs once a day from Windows Task Scheduler: make the next nursing Short and upload it.
cd /d "%~dp0"
"C:\Python313\python.exe" nursing_main.py --schedule >> nursing_task_output.txt 2>&1
