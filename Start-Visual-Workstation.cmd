@echo off
cd /d "%~dp0"
echo Guided Probe - SIMULATION ONLY
echo Open http://127.0.0.1:8765 after the server starts.
python software\visual_app.py --demo
pause
