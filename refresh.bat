@echo off
rem Refresh Wowhead stat priorities and install them into WoW Forever.
set "ADDONS=C:\Program Files (x86)\World of Warcraft\_forever_\Interface\AddOns"
cd /d "%~dp0"
python tools\statprio.py refresh --install "%ADDONS%"
echo.
echo Done. Type /reload in game.
pause
