@echo off
setlocal
cd /d %~dp0
set PLATFORM=%1
if "%PLATFORM%"=="" set PLATFORM=android
set TAG=%2
if "%TAG%"=="" set TAG=@mmt
if not exist reports mkdir reports
if not exist reports\allure-results mkdir reports\allure-results
if not exist screenshots\passed mkdir screenshots\passed
if not exist screenshots\failed mkdir screenshots\failed
if not exist logs mkdir logs
if not exist logs\error mkdir logs\error

set BEHAVE=behave
if exist ".venv\Scripts\behave.exe" set BEHAVE=.venv\Scripts\behave.exe
%BEHAVE% -t %TAG% -D platform=%PLATFORM% ^
  -f json.pretty -o reports/cucumber.json ^
  -f allure_behave.formatter:AllureFormatter -o reports/allure-results ^
  -f pretty
set EXITCODE=%ERRORLEVEL%
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" tools\make_reports.py
) else (
  python tools\make_reports.py
)
echo Reports: %cd%\reports
echo Extent Report: %cd%\reports\extent-report.html
echo Cucumber Report: %cd%\reports\cucumber-report.html
echo Logs: %cd%\logs\app.log  Errors: %cd%\logs\error\error.log
echo Screenshots: %cd%\screenshots\passed  %cd%\screenshots\failed
exit /b %EXITCODE%
