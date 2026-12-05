@echo off
setlocal
cd /d "%~dp0"

set "BUNDLED_PY=C:\Users\Administrator\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"

if exist "%BUNDLED_PY%" (
    "%BUNDLED_PY%" virtual_piano.py
    goto :done
)

where py >nul 2>nul
if %errorlevel%==0 (
    py -3 virtual_piano.py
    goto :done
)

python virtual_piano.py

:done
if errorlevel 1 (
    echo.
    echo The piano could not start.  See the message above.
    pause
)
endlocal
