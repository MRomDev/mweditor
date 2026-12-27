@echo off
rem Builds dist\mweditor\ (mweditor.exe + _internal); every build gets the next build number (see build.py)
echo Building My Winter Editor...
set PY=python
if exist .venv\Scripts\python.exe set PY=.venv\Scripts\python.exe
%PY% -m pip install --quiet pyinstaller
%PY% build.py
pause
