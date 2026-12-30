@echo off
cd /d "%~dp0"
set PYTHONPATH=%CD%
if not exist "frontend\dist\index.html" (
    echo Building React UI...
    pushd frontend
    call npm run build
    popd
)
".venv\Scripts\python.exe" desktop.py %*
