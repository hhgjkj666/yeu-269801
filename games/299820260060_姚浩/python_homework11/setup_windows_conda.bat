@echo off
setlocal
cd /d "%~dp0"
echo ============================================================
echo  Lumen Drift - Windows 10 conda environment setup
echo ============================================================
echo.

where conda >nul 2>nul
if errorlevel 1 (
    echo [ERROR] conda was not found in PATH.
    echo Open an Anaconda Prompt in this folder and run this script again.
    echo.
    pause
    exit /b 1
)

echo Checking for the lumen-drift environment...
call conda env list | findstr /I /C:"lumen-drift" >nul
if errorlevel 1 (
    echo Creating environment from environment.yml...
    call conda env create -f environment.yml
) else (
    echo Updating existing environment from environment.yml...
    call conda env update -n lumen-drift -f environment.yml --prune
)
if errorlevel 1 (
    echo.
    echo [ERROR] Environment setup failed. Check your network connection,
    echo or use an existing conda environment with pygame 2.6.1.
    echo.
    pause
    exit /b 1
)

echo.
echo Verifying pygame...
call conda run -n lumen-drift python -c "import pygame; print('pygame', pygame.version.ver)"
if errorlevel 1 (
    echo.
    echo [ERROR] pygame could not be imported in lumen-drift.
    echo Try:
    echo     conda activate lumen-drift
    echo     python -m pip install pygame==2.6.1
    echo.
    pause
    exit /b 1
)

echo.
echo ============================================================
echo  Environment ready: lumen-drift
echo.
echo  In VS Code:
echo    1. Open this folder.
echo    2. Python: Select Interpreter -> lumen-drift
echo    3. Open main.py and press F5.
echo.
echo  Or double-click run_windows.bat.
echo ============================================================
echo.
pause
