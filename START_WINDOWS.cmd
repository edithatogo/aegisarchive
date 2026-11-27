@echo off
setlocal
if defined AEGIS_PYTHON (
  "%AEGIS_PYTHON%" -I -B "%~dp0workbench.py" doctor
) else if exist "%~dp0runtime\python\python.exe" (
  "%~dp0runtime\python\python.exe" -I -B "%~dp0workbench.py" doctor
) else (
  echo Set AEGIS_PYTHON to an approved Python interpreter or prepare runtime\python first.
  exit /b 2
)
