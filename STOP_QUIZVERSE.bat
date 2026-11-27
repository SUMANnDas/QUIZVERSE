@echo off
title QUIZVERSE - Stop Services
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\stop_local.ps1"
