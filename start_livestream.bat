@echo off
chcp 65001 >nul
title AI LIVESTREAM IDOL DANCE & OFF-SCREEN MC STUDIO
cd /d "%~dp0"

echo ============================================================================
echo   HE THONG AI LIVESTREAM IDOL DANCE ^& OFF-SCREEN MC KHUAY DONG PHONG LIVE
echo   Toi uu hoa cho Intel Core i5-10400 + NVIDIA GeForce GTX 1060 6GB
echo ============================================================================
echo.
echo [1/2] Dang khoi dong May chu Dieu phoi trung tam tai http://127.0.0.1:8000 ...
echo [2/2] Dang mo giao dien Ban Dao Dien ^& Thiet Ke Phong Live (/studio)...
echo.

start "" "http://127.0.0.1:8000/studio"
python main.py
pause
