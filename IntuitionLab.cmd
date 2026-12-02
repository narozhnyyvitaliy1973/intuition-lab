@echo off
rem Double-click to start Intuition Lab with the real ESP32 (address in .env.local).
rem For the software simulation run:  IntuitionLab.cmd -Simulated
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\start.ps1" %*
