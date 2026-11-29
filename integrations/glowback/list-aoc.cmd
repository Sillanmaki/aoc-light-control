@echo off
cd /d "%~dp0"
if not exist glowback.py (
  py -3 build.py
  if errorlevel 1 goto done
)
py -3 glowback.py --list --device 05F6:AC37 --screen AG276UZD --openrgb off
:done
pause
