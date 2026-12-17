@echo off
setlocal
pushd "%~dp0" || exit /b 1
python -B start.py
if errorlevel 1 (
  echo Please install Python 3.12 or newer and add python to PATH.
  pause
)
popd
endlocal
