@echo off
echo Building My Winter Editor...
pip install pyinstaller
rd /s /q build dist
python -m PyInstaller --onefile --noconsole --add-data "map_mwc.png;." --name "mweditor" mweditor.py
echo Build Complete! Check dist/mweditor.exe
pause
