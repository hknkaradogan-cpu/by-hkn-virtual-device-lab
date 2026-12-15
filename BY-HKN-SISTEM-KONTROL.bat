@echo off
title BY-HKN Sistem Kontrolu
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\byhkn-system-check.ps1"
