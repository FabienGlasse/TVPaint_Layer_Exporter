@echo off
setlocal EnableExtensions DisableDelayedExpansion
set "TVPE_TEST_APP=%~1"
if not defined TVPE_TEST_APP set "TVPE_TEST_APP=%LOCALAPPDATA%\TVPaintLayerExporter"
set "TVPE_TEST_PYTHON=%TVPE_TEST_APP%\venv\Scripts\python.exe"
echo TVPAINT / LAYER EXPORTER
echo Configuration compatibility checks
echo.
if not exist "%TVPE_TEST_PYTHON%" (
    echo Install the exporter first, or drag its installation folder onto this file.
    pause
    exit /b 2
)
echo Save your work and open scene\Forest_Shot_010.tvpp in TVPaint 12.1.0.
echo Leave only that TVPaint instance open and idle during the test.
echo Results are saved locally in the Results folder beside this script.
echo.
choice /C YN /N /M "Run checks? [Y/N] "
if errorlevel 2 exit /b 2
"%TVPE_TEST_PYTHON%" -I "%~dp0check_configuration.py" --app "%TVPE_TEST_APP%" --expected-version 12.1.0
set "TVPE_TEST_EXIT=%ERRORLEVEL%"
echo.
echo Keep the complete Results folder for review.
pause
exit /b %TVPE_TEST_EXIT%
