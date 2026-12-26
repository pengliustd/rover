@echo off
setlocal
set "PY=%~dp0runtime\python\python.exe"
if exist "%PY%" goto run
set "SEED=%ROVER_BOOTSTRAP_PYTHON%"
if not defined SEED if exist "%~dp0..\..\pengskills\runtime\python\python.exe" set "SEED=%~dp0..\..\pengskills\runtime\python\python.exe"
set "PY_ARGS="
if not defined SEED for %%I in (py.exe) do set "SEED=%%~$PATH:I"
if /i "%SEED:~-7%"=="\py.exe" set "PY_ARGS=-3"
if not defined SEED set "SEED=python"
"%SEED%" %PY_ARGS% -ISB -X utf8 "%~dp0runtime\bootstrap.py"
if errorlevel 1 goto failed
if not exist "%PY%" goto failed

:run
"%PY%" -IB -X utf8 "%~dp0rover.py" %*
exit /b %errorlevel%

:failed
echo Set ROVER_BOOTSTRAP_PYTHON to a full Windows CPython 3.10+ python.exe path and retry. 1>&2
exit /b 1
