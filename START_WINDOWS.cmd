@echo off
setlocal
if defined AEGIS_PYTHON (
  "%AEGIS_PYTHON%" -I -B "%~dp0workbench.py" doctor
) else if exist "%~dp0..\runtime\python\python.exe" (
  "%~dp0..\runtime\python\python.exe" -I -B "%~dp0workbench.py" doctor
) else if exist "%~dp0.venv\Scripts\python.exe" (
  "%~dp0.venv\Scripts\python.exe" -I -B "%~dp0workbench.py" doctor
) else (
  echo Set AEGIS_PYTHON to a qualified Python 3.15 interpreter or prepare ..\runtime\python beside the application.
  exit /b 2
)
