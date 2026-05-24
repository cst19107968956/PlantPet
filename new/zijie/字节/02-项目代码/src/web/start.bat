@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [PlantPet] 正在启动服务...
echo 访问地址: http://127.0.0.1:5010
echo.

:: ---------------------------------------------------------------
:: 自动查找虚拟环境（向上回溯 4 层到 zijie 目录）
:: ---------------------------------------------------------------
set "PYTHON=..\..\..\..\.venv\Scripts\python.exe"
if not exist "%PYTHON%" (
    set "PYTHON=python"
    echo [警告] 未找到 .venv，尝试使用系统 python...
)

"%PYTHON%" app.py
pause
