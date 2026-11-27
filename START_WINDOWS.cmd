@echo off
setlocal
if defined AEGIS_PYTHON (
  "%AEGIS_PYTHON%" -I -B "%~dp0workbench.py" doctor
) else if exist "%~dp0..\runtime\python\python.exe" (
  "%~dp0..\runtime\python\python.exe" -I -B "%~dp0workbench.py" doctor
) else (
  echo Set AEGIS_PYTHON to an approved interpreter or prepare ..\runtime\python beside the application.
  exit /b 2
)
