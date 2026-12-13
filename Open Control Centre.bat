@echo off
setlocal
title Actualic Control Centre
cd /d "%~dp0"
py -3.14 -B "%~dp0actualic_control_centre_terminal.py" %*
if errorlevel 1 pause
