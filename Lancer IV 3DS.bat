@echo off
chcp 65001 >nul
title IV 3DS
cd /d "%~dp0"

rem Si le dossier "IronMON FR" n'est pas sur ton Bureau, ecris son chemin complet apres le signe =
rem Exemple : set "IRONMON=D:\Jeux\IronMON FR"
set "IRONMON="

for %%D in ("%USERPROFILE%\OneDrive\Bureau" "%USERPROFILE%\OneDrive\Desktop" "%USERPROFILE%\Desktop") do (
  for %%S in ("IronMON-FR\IronMON FR" "IronMON FR") do (
    if not defined IRONMON if exist "%%~D\%%~S\Emulateur3DS" set "IRONMON=%%~D\%%~S"
  )
)
if not defined IRONMON goto introuvable
if not exist "%IRONMON%\Python\python.exe" goto introuvable

"%IRONMON%\Python\python.exe" -B iv_3ds_obs.py "%IRONMON%\Emulateur3DS"
echo.
pause
exit /b

:introuvable
echo Dossier "IronMON FR" introuvable.
echo Fais un clic droit sur ce fichier, puis Modifier, et indique son chemin a la ligne IRONMON.
pause
