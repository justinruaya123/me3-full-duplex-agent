@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if exist "app\.ready" goto launch
if exist "app" (
  echo Incomplete app folder. Extract this ZIP into a fresh folder.
  goto failed
)
mkdir "app" || goto failed
echo Unpacking Beemo. This can take a minute...
"%SystemRoot%\System32\tar.exe" -xzf "runtime.tar.gz" -C "app"
if errorlevel 1 goto failed
type nul > "app\.ready" || goto failed
:launch
"app\.local\python\python.exe" -E -s "app\beemo\portable\run.py" %*
if not errorlevel 1 exit /b 0
:failed
if "%~1"=="" pause
exit /b 1
