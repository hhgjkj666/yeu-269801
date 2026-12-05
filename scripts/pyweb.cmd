@echo off
rem ---------------------------------------------------------------
rem Python launcher for web builds.
rem .venv-web\Scripts\python.exe fails silently (exit 5, no output)
rem on this machine, but its site-packages is fine. So use the 3.10
rem base interpreter with PYTHONPATH pointing at the venv packages.
rem NOTE: keep this file pure ASCII - cmd mis-parses UTF-8 comments.
rem ---------------------------------------------------------------
set "PYTHONPATH=%~dp0..\.venv-web\Lib\site-packages"
"E:\code\origian\python310\python.exe" %*
exit /b %ERRORLEVEL%
