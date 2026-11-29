@echo off
cd /d "%~dp0"
if not exist glowback.py (
  py -3 build.py
  if errorlevel 1 goto done
)
py -3 glowback.py --device 05F6:AC37 --screen AG276UZD --openrgb off --mode average --fps 30
:done
pause
