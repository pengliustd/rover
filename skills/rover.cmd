@echo off
setlocal
set "PY=%~dp0..\..\pengskills\runtime\python\python.exe"
if exist "%PY%" (
  "%PY%" -X utf8 -B "%~dp0rover.py" %*
) else (
  python -X utf8 -B "%~dp0rover.py" %*
)
