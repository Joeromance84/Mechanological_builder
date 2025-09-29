@echo off
setlocal

cd /d %~dp0\..
if exist .env (
  for /f "usebackq tokens=*" %%a in (".env") do (
    set "%%a"
  )
)

where python >nul 2>&1
if errorlevel 1 (
  echo Python not found in PATH.
  pause
  exit /b 1
)

echo Installing package (editable)...
python -m pip install -e .

echo Starting server on http://127.0.0.1:8000
python -m uvicorn mb.main:app --host 0.0.0.0 --port 8000 --reload

endlocal
