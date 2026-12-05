@echo off
rem One-time setup: keeps WoW Forever stat priorities fresh automatically.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0tools\setup-autorefresh.ps1"
pause
