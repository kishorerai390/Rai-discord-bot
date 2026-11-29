@echo off
title Rem Launcher 🎧💜
echo ========================================================
echo        Starting Lavalink v4.2.2 Audio Server...
echo ========================================================
if exist "%~dp0lavalink\Lavalink.jar" (
    start "Lavalink Server" /d "%~dp0lavalink" java -jar Lavalink.jar
    echo Waiting for Lavalink to initialize...
    timeout /t 5 /nobreak >nul
) else (
    echo [Rem Launcher] Local Lavalink.jar not found; using configured remote nodes.
)

:bot_loop
echo ========================================================
echo        Starting Rem Bot (Anime Music Companion)...
echo ========================================================
python main.py
set EXIT_CODE=%ERRORLEVEL%

if %EXIT_CODE% EQU 42 (
    echo.
    echo ========================================================
    echo  [Rem AutoUpdater] Code update / restart requested (Code 42)
    echo  Pulling latest updates from GitHub...
    echo ========================================================
    git pull origin main
    echo Checking Python dependencies...
    pip install -r requirements.txt --quiet
    echo Restarting Rem Bot...
    timeout /t 2 /nobreak >nul
    goto bot_loop
)

if %EXIT_CODE% NEQ 0 (
    echo.
    echo [Rem Launcher] Process exited with error code %EXIT_CODE%.
    pause
)
