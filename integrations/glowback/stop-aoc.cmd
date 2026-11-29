@echo off
cd /d "%~dp0"
if exist glowback.py py -3 glowback.py --stop
