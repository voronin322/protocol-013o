@echo off
setlocal
cd /d "%~dp0"

echo === Building Protocol013 v2.2.0 (PyInstaller --onedir) ===

set PYTHON=.venv\Scripts\python.exe
if not exist "%PYTHON%" (
    echo Creating .venv...
    python -m venv .venv
    if errorlevel 1 exit /b 1
    .venv\Scripts\pip.exe install -r requirements.txt
    if errorlevel 1 exit /b 1
)

echo Cleaning previous build artifacts...
if exist build rmdir /s /q build
if exist dist\Protocol013 rmdir /s /q dist\Protocol013

echo Running PyInstaller...
"%PYTHON%" -m PyInstaller ^
    --noconfirm ^
    --clean ^
    --onedir ^
    --windowed ^
    --name Protocol013 ^
    --icon app\assets\icon.ico ^
    --add-data "app\assets;app\assets" ^
    --hidden-import win32com ^
    --hidden-import win32com.client ^
    --hidden-import pythoncom ^
    --hidden-import pywintypes ^
    --exclude-module PySide6.QtWebEngineCore ^
    --exclude-module PySide6.QtWebEngineWidgets ^
    --exclude-module PySide6.QtWebEngineQuick ^
    --exclude-module PySide6.QtQml ^
    --exclude-module PySide6.QtQuick ^
    --exclude-module PySide6.Qt3DCore ^
    --exclude-module PySide6.Qt3DRender ^
    --exclude-module PySide6.QtMultimedia ^
    --exclude-module PySide6.QtPdf ^
    --exclude-module PySide6.QtNetwork ^
    --exclude-module PySide6.QtSql ^
    --exclude-module PySide6.QtCharts ^
    --exclude-module PySide6.QtDataVisualization ^
    --exclude-module pymupdf ^
    --exclude-module fitz ^
    --exclude-module numpy ^
    --exclude-module onnxruntime ^
    app\main.py

if errorlevel 1 (
    echo ERROR: PyInstaller build failed!
    exit /b 1
)

echo Copying templates\ and snippets\ next to EXE...
xcopy /e /i /y templates dist\Protocol013\templates >nul
if errorlevel 1 exit /b 1
xcopy /e /i /y snippets dist\Protocol013\snippets >nul
if errorlevel 1 exit /b 1

set ISCC=%LOCALAPPDATA%\Programs\Inno Setup 6\ISCC.exe
if not exist "%ISCC%" set ISCC=C:\Program Files (x86)\Inno Setup 6\ISCC.exe
if exist "%ISCC%" (
    echo Building Setup.exe with Inno Setup 6...
    "%ISCC%" installer.iss
    if errorlevel 1 (
        echo ERROR: Inno Setup failed!
        exit /b 1
    )
    echo Setup.exe built in dist_installer\
) else (
    echo Inno Setup 6 not found, skipping Setup.exe build.
)

echo.
echo === Build succeeded! ===
echo EXE:       dist\Protocol013\Protocol013.exe
echo Templates: dist\Protocol013\templates\
echo Snippets:  dist\Protocol013\snippets\
endlocal
