@echo off
setlocal
cd /d "%~dp0"

echo Instalando dependencias...
python -m pip install -r requirements.txt
python -m pip install -r requirements-dev.txt

echo.
echo Limpando build anterior...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist

echo.
echo Gerando executavel...
pyinstaller --clean --noconfirm ConsultaEmpresas.spec

echo.
echo Preparando pastas padrao...
if not exist "dist\ConsultaEmpresas\data" mkdir "dist\ConsultaEmpresas\data"
if not exist "dist\ConsultaEmpresas\pdfs" mkdir "dist\ConsultaEmpresas\pdfs"
if not exist "dist\ConsultaEmpresas\backups" mkdir "dist\ConsultaEmpresas\backups"
if not exist "dist\ConsultaEmpresas\icon" mkdir "dist\ConsultaEmpresas\icon"

if exist data xcopy "data" "dist\ConsultaEmpresas\data\" /E /I /Y >nul
if exist "icon\icon.ico" copy /Y "icon\icon.ico" "dist\ConsultaEmpresas\icon\icon.ico" >nul

echo.
echo Finalizado.
echo O executavel fica em dist\ConsultaEmpresas\ConsultaEmpresas.exe.
echo O icone usado e icon\icon.ico.
echo As pastas data, pdfs, backups e icon ficam ao lado do executavel.
pause
endlocal
