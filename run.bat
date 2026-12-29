@echo off
REM AgentShield - Windows launcher (cmd.exe)
REM Usage:  run.bat run     (or: setup ^| data ^| llm ^| eval ^| test ^| reset)

setlocal
cd /d "%~dp0"

set PYTHONPATH=backend
set PYEXE=python
where py >nul 2>nul && set PYEXE=py

if /I "%1"=="setup" goto setup
if /I "%1"=="data"  goto data
if /I "%1"=="llm"   goto llm
if /I "%1"=="eval"  goto eval
if /I "%1"=="test"  goto test
if /I "%1"=="reset" goto reset
if /I "%1"=="help"  goto help
goto run

:setup
echo Installing dependencies...
%PYEXE% -m pip install -r requirements.txt
goto data

:data
echo Generating the synthetic world (seed 20261208)...
%PYEXE% data\generator\generate.py
%PYEXE% data\generator\stress.py
goto end

:run
if not exist "data\corpus\manifest.json" call :data_silent
echo.
echo   AgentShield console -^>  http://127.0.0.1:8000
echo   press Ctrl+C to stop
echo.
%PYEXE% -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
goto end

:data_silent
%PYEXE% data\generator\generate.py >nul 2>nul
%PYEXE% data\generator\stress.py >nul 2>nul
exit /b 0

:llm
if not exist "data\corpus\manifest.json" call :data_silent
set AGENTSHIELD_PLANNER=llm
echo.
echo   AgentShield console (LIVE LLM) -^>  http://127.0.0.1:8000
echo   needs one of: GROQ_API_KEY / GEMINI_API_KEY / OPENAI_API_KEY
echo.
%PYEXE% -m uvicorn agentshield.api.app:app --host 127.0.0.1 --port 8000
goto end

:eval
%PYEXE% -m agentshield.cli eval
goto end

:test
%PYEXE% -m pytest -q
goto end

:reset
echo Restoring generated files under data\ (results.json, zones)...
git checkout -- data/corpus/results.json data/zones
git status --short -- data
echo Done. Anything still listed above is a real change, not a regenerated file.
goto end

:help
echo usage: run.bat [setup ^| data ^| run ^| llm ^| eval ^| test ^| reset]

:end
endlocal
