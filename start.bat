@echo off
rem Double-click to start BuildRight. The first run sets things up and needs the internet.
cd /d "%~dp0backend"
rem Remove files left from earlier versions, which this one replaces.
for %%F in (app\engine.py app\geometry.py app\models.py app\rules.py app\page.html app\tn_2019.yaml tests\test_core.py app\static\assets\ModelView3D-wh9xGjzB.js app\static\assets\index-BajZhsPp.css app\static\assets\index-BkFnUFfY.js) do if exist "%%F" del /q "%%F"
where py >nul 2>nul && (set "PY=py -3") || (set "PY=python")
%PY% -c "import sys; sys.exit(sys.version_info < (3, 11))" >nul 2>nul
if errorlevel 1 (
  echo BuildRight needs Python 3.11 or newer. Get it from https://www.python.org/downloads/
  echo Tick "Add python.exe to PATH" while installing, then start this again.
  pause
  exit /b 1
)
if not exist ".venv\ready.txt" (
  echo Setting up BuildRight. This takes a few minutes the first time.
  %PY% -m venv .venv || goto failed
  ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt || goto failed
  echo ok> ".venv\ready.txt"
)
echo.
echo BuildRight is at http://127.0.0.1:8000
echo Keep this window open while you use it. Close it to stop.
start "" /b cmd /c "timeout /t 4 >nul & start http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn app.main:app --port 8000 --log-level warning
pause
exit /b
:failed
echo Setup did not finish. Check the internet connection and start this again.
pause
