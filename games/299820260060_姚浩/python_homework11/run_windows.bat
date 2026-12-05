@echo off
setlocal
cd /d "%~dp0"

rem Prefer the prepared conda environment used for the Windows 10 demo.
where conda >nul 2>nul
if not errorlevel 1 (
    conda run -n lumen-drift python -c "import pygame" >nul 2>nul
    if not errorlevel 1 (
        echo Starting Lumen Drift with conda environment: lumen-drift
        conda run -n lumen-drift python main.py
        if errorlevel 1 pause
        exit /b
    )
)

rem Fallback: a currently activated Python that already has pygame.
where python >nul 2>nul
if errorlevel 1 (
    echo Python was not found.
    echo Open VS Code and select a conda environment, or run setup_windows_conda.bat.
    pause
    exit /b 1
)
python -c "import pygame" >nul 2>nul
if errorlevel 1 (
    echo pygame is not available in this Python.
    echo Run setup_windows_conda.bat, or activate the lumen-drift conda env first.
    pause
    exit /b 1
)
python main.py
if errorlevel 1 pause
