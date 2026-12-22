@echo off
rem Refaz o "Sueli Dias Advocacia.exe" (so precisa se mudar o sueli_dias.py ou o icone; mexer no index.html NAO precisa)
cd /d "%~dp0"
if not exist _ambiente\Scripts\python.exe python -m venv _ambiente
_ambiente\Scripts\python.exe -m pip install -q -r requirements.txt
_ambiente\Scripts\python.exe -m PyInstaller --noconfirm --onefile --windowed --add-data "..\whatsapp.js;." --collect-all pypdfium2 --collect-all pypdfium2_raw --hidden-import win32com.client --hidden-import pythoncom --name "Sueli Dias Advocacia" --icon "%~dp0icone.ico" --distpath _saida --workpath _trabalho --specpath _trabalho sueli_dias.py
copy /y "_saida\Sueli Dias Advocacia.exe" ".."
rmdir /s /q _saida _trabalho
echo PRONTO
pause
