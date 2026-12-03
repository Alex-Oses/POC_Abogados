@echo off
rem Portátil Windows sin Docker: PostgreSQL portátil + backend + navegador. Doble clic.
rem Sin modelo de OCR a la fuerza: arrancar_sin_docker.bat mock
chcp 65001 >nul
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0arrancar_sin_docker.ps1" %*
pause
