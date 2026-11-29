@echo off
rem Driftwatch from source: double-click this file. It starts the window with the Python on this PC.
rem No Python? Download Driftwatch.exe from the Releases page instead; it needs nothing installed.
setlocal
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw -3 "%~dp0driftwatch_gui.py" %* & exit /b 0)
where pythonw >nul 2>nul && (start "" pythonw "%~dp0driftwatch_gui.py" %* & exit /b 0)
where py >nul 2>nul && (start "" py -3 "%~dp0driftwatch_gui.py" %* & exit /b 0)
echo Driftwatch needs Python 3.10 or newer, from python.org (it includes Tk, which the window uses).
echo.
echo   Install it with:   winget install Python.Python.3.13
echo   or download Driftwatch.exe from https://github.com/jamesccupps/Driftwatch/releases/latest
echo   which needs nothing installed.
echo.
choice /c YN /m "Open the download page now"
if errorlevel 2 exit /b 1
start "" https://github.com/jamesccupps/Driftwatch/releases/latest
exit /b 1
